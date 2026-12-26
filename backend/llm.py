# -*- coding: utf-8 -*-
"""
llm.py — 現代語訳 / 語釈 的 LLM 适配层（Night 140: Switchyard 接线 + Fallback + Guardrail）。

约定:
- 绝不在代码/配置里写死任何 API key 或 token。
- key 由用户通过环境变量提供：
    KANBUN_LLM_API_KEY   必需。没有它 → 离线模式（語釈走词库 / modern 留占位）。
    KANBUN_LLM_BASE_URL  可选。默认: https://railways.astana.qzz.io/v1 (Switchyard 网关)。
    KANBUN_LLM_MODEL     可选。默认: yomir-llm (Yomir 专用 Switchyard 模型别名)。
    KANBUN_LLM_HENTAI_MODEL 可选。默认: kundoku (N171: hentai 模式专用强模型，
                         失败落回 KANBUN_LLM_MODEL 再走 fallback)。
-    KANBUN_LLM_GLOSSARY_MAX_TOKENS 可选。默认: 4096 (N174: 語釈专用
                         max_tokens，思考型强模型思考 token 不再挤爆 JSON)。
- Fallback 备用路由: Switchyard 不通时回落 Kaggle gemini-3 (https://kaggle.astana.qzz.io/v1 / google/gemini-3.6-flash)。
- 成本 Guardrail: 单次输入字符上限、单次 max_tokens 上限、日累计调用上限。超限抛异常并记 error 日志。
"""
import datetime
import json
import logging
import os
import threading
import time

from backend.glossary_lexicon import LEXICON_SOURCE, find_in_lexicon
from backend.glossary_lexicon_extra2 import find_in_lexicon2

logger = logging.getLogger("kanbun.llm")

MODERN_PLACEHOLDER = "LLM 未接続（準備中）"

# LLM 默认路由配置 (Night 140)
DEFAULT_BASE_URL = "https://railways.astana.qzz.io/v1"
DEFAULT_MODEL = "yomir-llm"

# Fallback 备用路由配置 (Kaggle gemini-3)
FALLBACK_BASE_URL = "https://kaggle.astana.qzz.io/v1"
FALLBACK_MODEL = "google/gemini-3.6-flash"

# 成本 Guardrail 阈值
SINGLE_CALL_MAX_CHARS = 4000
SINGLE_CALL_MAX_TOKENS = 1024
# N174: 語釈专用上限。kundoku 强模型思考 token 计入 max_tokens，1024 时
# JSON 写到一半被截断（2026-12-16 实测 char 214/66 两次破断）。
GLOSSARY_MAX_TOKENS = 4096
DAILY_CUMULATIVE_MAX_CALLS = 500


def _daily_max_calls() -> int:
    """N193: 日累计调用上限。env KANBUN_LLM_DAILY_MAX_CALLS 可覆盖
    （共通テスト冲刺期生产设 3000），默认 500，下限 1，非法值回落 500。"""
    try:
        return max(1, int(os.environ.get(
            "KANBUN_LLM_DAILY_MAX_CALLS", str(DAILY_CUMULATIVE_MAX_CALLS))))
    except ValueError:
        return DAILY_CUMULATIVE_MAX_CALLS

# N184: Guardrail 拒否メッセージの接頭辞。modern_translate / glossary は
# Guardrail 拒否を例外で外に出さずエラー項目に畳んで返すので、呼び出し元
# （main.py の配額精算）は結果にこの接頭辞が現れるかで拒否を判別する。
GUARDRAIL_ERR_PREFIX = "LLM Guardrail Error"
MODERN_LLM_FAILED_PREFIX = "LLM 呼び出し失敗"

# 内存级日累计计数器（N192: 锁保护，高并发下限额不被竞态突破）
import threading as _threading
_daily_guardrail_lock = _threading.Lock()
_daily_guardrail_state = {
    "date": "",
    "calls": 0,
}


def reset_daily_guardrail():
    """用于测试重置 Guardrail 计数。"""
    global _daily_guardrail_state
    _daily_guardrail_state["date"] = ""
    _daily_guardrail_state["calls"] = 0


def _check_and_update_guardrail(prompt_len: int):
    """单次输入长度与日累计次数 Guardrail 校验。"""
    global _daily_guardrail_state

    if prompt_len > SINGLE_CALL_MAX_CHARS:
        msg = (
            f"{GUARDRAIL_ERR_PREFIX}: Single call input length ({prompt_len} chars) "
            f"exceeds limit ({SINGLE_CALL_MAX_CHARS} chars)."
        )
        logger.error(msg)
        raise ValueError(msg)

    today_str = datetime.date.today().isoformat()
    with _daily_guardrail_lock:
        if _daily_guardrail_state["date"] != today_str:
            _daily_guardrail_state["date"] = today_str
            _daily_guardrail_state["calls"] = 0

        daily_max = _daily_max_calls()
        if _daily_guardrail_state["calls"] >= daily_max:
            msg = (
                f"{GUARDRAIL_ERR_PREFIX}: Daily cumulative calls ({_daily_guardrail_state['calls']}) "
                f"reached limit ({daily_max})."
            )
            logger.error(msg)
            raise RuntimeError(msg)

        _daily_guardrail_state["calls"] += 1


def guardrail_rejected(modern, glossary_items) -> bool:
    """N184: 現代語訳と語釈が両方とも Cost Guardrail に拒否されたかを判定。

    modern_translate は失敗時 "LLM 呼び出し失敗: <repr(e)>" を、glossary は
    source="llm-error"・meaning=repr(e) の項目を返す（どちらも例外を外に出さ
    ない）。片方でも成形していれば False——提供できたものがあるので配額は
    消費される。kana / hentai 経路は LLM 出力だけが成果物なので、両方とも
    拒否なら何も生産していないとみなす。
    """
    modern_rejected = (
        isinstance(modern, str)
        and modern.startswith(MODERN_LLM_FAILED_PREFIX)
        and GUARDRAIL_ERR_PREFIX in modern)
    glossary_rejected = (
        isinstance(glossary_items, list)
        and len(glossary_items) > 0
        and all(isinstance(h, dict)
                and h.get("source") == "llm-error"
                and GUARDRAIL_ERR_PREFIX in str(h.get("meaning", ""))
                for h in glossary_items))
    return modern_rejected and glossary_rejected


# N169: kana 模式（訓読体/仮名文）两个模板共用的说明段——原文已是訓読体或
# 仮名文，没有白文/書き下し文之分，不做書き下し文转换；具体任务句由各模板
# 自己给（現代語訳模板＝译成现代语，語釈模板＝从原文选词）。
_KANA_MODE_CONTEXT = (
    "入力は漢文訓読体または仮名文（かなを主とする原文）で、白文と書き下し文の区別がない。"
    "書き下し文への変換は行わないこと。"
)
MODERN_PROMPT_TEMPLATE = (
    "あなたは漢文教育の専門家です。次の漢文の白文と書き下し文を、"
    "現代日本語の自然な文に翻訳してください。\n"
    "要件:\n"
    "1. 訓読に依拠しつつ、現代語として自然な文にすること。\n"
    "2. 固有名詞・数詞は原文の漢字を保つこと。\n"
    "3. 出力は訳文のみ（前後に説明を付けない）。\n"
    "4. 原文が複数文の場合は、文の順序を保って訳す。\n"
    "5. 通仮字に注意：「説」は「悦」（よろこぶ）に通じる。通仮字は文意に応じて取義して訳すこと。\n"
    "6. 否定の範囲に注意：「不必」は部分否定（必ずしも〜とは限らない）、「必不」は全部否定（必ず〜ない）。\n\n"
    "白文:\n{hakubun}\n\n書き下し文:\n{kakikudashi}"
)
# N169: kana 模式的現代語訳模板（{hakubun} 槽填原文、書き下し文槽不出现）
MODERN_PROMPT_TEMPLATE_KANA = (
    "あなたは漢文教育の専門家です。次の訓読体・仮名文の原文を、"
    "現代日本語の自然な文に翻訳してください。\n"
    "要件:\n"
    "1. 原文の語順と意味を保ちつつ、現代語として自然な文にすること。\n"
    "2. 固有名詞・数詞は原文の漢字を保つこと。\n"
    "3. 出力は訳文のみ（前後に説明を付けない）。\n"
    "4. 原文が複数文の場合は、文の順序を保って訳す。\n"
    "5. {kana_context}以下の原文をそのまま現代日本語の自然な文に訳すこと。\n"
    "6. 通仮字に注意：「説」は「悦」（よろこぶ）に通じる。通仮字は文意に応じて取義して訳すこと。\n\n"
    "原文:\n{hakubun}"
)
GLOSSARY_PROMPT_TEMPLATE = (
    "あなたは漢文教育の専門家です。次の漢文の白文から、初学者向けに重要な語"
    "5語程度を選び、語釈を作ってください。\n"
    "要件:\n"
    "1. 出力は JSON 配列のみとする。前書き・説明・コメント・markdown fence"
    "（```json など）を一切含めず、最初の文字は [、最後の文字は ] にすること。改行・インデントなしの1行（コンパクトJSON）で出力すること。\n"
    "2. JSON 形式: [{{\"word\":\"…\",\"reading\":\"…\",\"meaning\":\"…\"}}]\n"
    "3. reading は現代仮名遣いで、語幹のみ（み・す等）ではなく辞書形の完全な読み（見る・為す等）を書くこと。\n"
    "4. meaning は50字以内の簡明な説明（出典の故事成語の場合は故事名を添える）。\n"
    "5. 次の辞書ヒットは参考情報である。そのまま全面的に採用せず、原文の核心語（考点語）に対応する語釈を優先して選ぶこと:\n{lexicon_hits}\n\n"
    "白文:\n{hakubun}\n\n書き下し文:\n{kakikudashi}"
)
# N169: kana 模式的語釈模板（原文即訓読体，語釈从原文抽词）
GLOSSARY_PROMPT_TEMPLATE_KANA = (
    "あなたは漢文教育の専門家です。次の訓読体・仮名文の原文から、初学者向けに重要な語"
    "5語程度を選び、語釈を作ってください。\n"
    "要件:\n"
    "1. 出力は JSON 配列のみとする。前書き・説明・コメント・markdown fence"
    "（```json など）を一切含めず、最初の文字は [、最後の文字は ] にすること。改行・インデントなしの1行（コンパクトJSON）で出力すること。\n"
    "2. JSON 形式: [{{\"word\":\"…\",\"reading\":\"…\",\"meaning\":\"…\"}}]\n"
    "3. reading は現代仮名遣いで、語幹のみ（み・す等）ではなく辞書形の完全な読み（見る・為す等）を書くこと。\n"
    "4. meaning は50字以内の簡明な説明（出典の故事成語の場合は故事名を添える）。\n"
    "5. 次の辞書ヒットは参考情報である。そのまま全面的に採用せず、原文の核心語（考点語）に対応する語釈を優先して選ぶこと:\n{lexicon_hits}\n\n"
    "{kana_context}原文から語を選ぶこと。\n\n原文:\n{hakubun}"
)
# N170: hentai 模式（変体漢文/万葉仮名）两个模板共用的说明段——原文是日本式
# 汉文（古事记等変体漢文）或万葉仮名音写（万葉集歌等），不是純漢文白文，
# 不做書き下し文转换；万葉仮名须按音读解（汉字只表音、不表义）。
_HENTAI_MODE_CONTEXT = (
    "入力は変体漢文（日本式の漢文。古事記・風土記など）または万葉仮名"
    "（漢字を音だけに用いた表記。万葉集の歌など）で、純漢文の白文ではない。"
    "書き下し文への変換は行わないこと。"
    "万葉仮名の部分は漢字の意味ではなく音で読み解くこと。"
    "語釈に挙げられていない万葉仮名（助動詞・助詞の音写など。例：世武登＝せむと）も"
    "未解読のまま漢字表記で残さず、必ず音から現代日本語に訳すこと。"
)
# N170: hentai 模式的現代語訳模板（{hakubun} 槽填原文、書き下し文槽不出现）
MODERN_PROMPT_TEMPLATE_HENTAI = (
    "あなたは古代日本語・漢文教育の専門家です。次の変体漢文・万葉仮名の原文を、"
    "現代日本語の自然な文に翻訳してください。\n"
    "要件:\n"
    "1. 原文の意味を保ちつつ、現代語として自然な文にすること。\n"
    "2. 固有名詞・数詞は原文の漢字を保つこと。\n"
    "3. 出力は訳文のみ（前後に説明を付けない）。\n"
    "4. 原文が複数文の場合は、文の順序を保って訳す。\n"
    "5. {hentai_context}以下の原文をそのまま現代日本語の自然な文に訳すこと。\n"
    "6. 通仮字に注意：「説」は「悦」（よろこぶ）に通じる。通仮字は文意に応じて取義して訳すこと。\n\n"
    "原文:\n{hakubun}"
)
# N170: hentai 模式的語釈模板（原文即変体漢文/万葉仮名，語釈从原文抽词）
GLOSSARY_PROMPT_TEMPLATE_HENTAI = (
    "あなたは古代日本語・漢文教育の専門家です。次の変体漢文・万葉仮名の原文から、"
    "初学者向けに重要な語5語程度を選び、語釈を作ってください。\n"
    "要件:\n"
    "1. 出力は JSON 配列のみとする。前書き・説明・コメント・markdown fence"
    "（```json など）を一切含めず、最初の文字は [、最後の文字は ] にすること。改行・インデントなしの1行（コンパクトJSON）で出力すること。\n"
    "2. JSON 形式: [{{\"word\":\"…\",\"reading\":\"…\",\"meaning\":\"…\"}}]\n"
    "3. reading は現代仮名遣いで、語幹のみ（み・す等）ではなく辞書形の完全な読み（見る・為す等）を書くこと。\n"
    "4. meaning は50字以内の簡明な説明（出典の故事成語の場合は故事名を添える）。\n"
    "5. 次の辞書ヒットは参考情報である。そのまま全面的に採用せず、原文の核心語（考点語）に対応する語釈を優先して選ぶこと:\n{lexicon_hits}\n\n"
    "{hentai_context}原文から語を選ぶこと。\n\n原文:\n{hakubun}"
)


def _has_key() -> bool:
    return bool(os.environ.get("KANBUN_LLM_API_KEY"))


def _chat_request(base_url: str, model: str, api_key: str, messages: list, timeout: int = 60, max_tokens: int = SINGLE_CALL_MAX_TOKENS) -> str:
    """底层的单次 HTTP POST 请求封装。"""
    import urllib.request

    url = base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.2,
        "max_tokens": max_tokens,
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + api_key,
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Yomir/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = json.loads(r.read().decode("utf-8"))
    choice = body["choices"][0]
    if choice.get("finish_reason") == "length":
        logger.warning(
            "LLM output truncated (finish_reason=length, model=%s, max_tokens=%d)",
            model, max_tokens)
    return choice["message"]["content"]


def _hentai_model() -> str:
    """N171: hentai 模式专用模型（変体漢文/万葉仮名音读需强模型）。

    KANBUN_LLM_HENTAI_MODEL 可覆盖；默认 kundoku（Switchyard 强模型池）。
    """
    return os.environ.get("KANBUN_LLM_HENTAI_MODEL", "kundoku")


def _hentai_timeout() -> int:
    """N172: hentai 模式超时（秒）。kundoku 强模型思考慢，默认 120，
    KANBUN_LLM_HENTAI_TIMEOUT 可覆盖；非法值回落 120。"""
    try:
        return max(10, int(os.environ.get("KANBUN_LLM_HENTAI_TIMEOUT", "120")))
    except ValueError:
        return 120


def _glossary_max_tokens() -> int:
    """N174: 語釈专用 max_tokens。env KANBUN_LLM_GLOSSARY_MAX_TOKENS
    可覆盖，默认 4096，下限 256，非法值回落 4096。現代語訳仍 1024。"""
    try:
        return max(256, int(os.environ.get(
            "KANBUN_LLM_GLOSSARY_MAX_TOKENS", str(GLOSSARY_MAX_TOKENS))))
    except ValueError:
        return GLOSSARY_MAX_TOKENS


# N199: LLM 同時呼び出し上限（並発闸）。10 並発訓読=20 呼び出しが
# 無料池の RPM 硬頂に当たって 503→fallback 直列待ちの尾を作るため、
# アプリ側で同時数を絞って順番待ちさせる。env で調整可、既定 4。
_LLM_SEMAPHORE = None
_LLM_SEMAPHORE_LOCK = threading.Lock()

def _llm_semaphore():
    global _LLM_SEMAPHORE
    if _LLM_SEMAPHORE is None:
        with _LLM_SEMAPHORE_LOCK:
            if _LLM_SEMAPHORE is None:
                try:
                    n = max(1, int(os.environ.get("KANBUN_LLM_CONCURRENCY", "4")))
                except ValueError:
                    n = 4
                _LLM_SEMAPHORE = threading.BoundedSemaphore(n)
    return _LLM_SEMAPHORE


def _chat(messages, timeout=60, model_override=None, max_tokens=None):
    # 待ち時間は timeout 予算に含めない（予算は獲得後から）。
    # 待ち上限は timeout*3、超えたら降級に回す（無期限待ち防止）。
    sem = _llm_semaphore()
    if not sem.acquire(timeout=max(30, timeout * 3)):
        raise RuntimeError("LLM concurrency queue timeout")
    try:
        return _chat_inner(messages, timeout=timeout,
                           model_override=model_override, max_tokens=max_tokens)
    finally:
        sem.release()


def _chat_inner(messages, timeout=60, model_override=None, max_tokens=None):
    """LLM 调用入口：Cost Guardrail + Switchyard 主路由 + Kaggle gemini-3 Fallback。

    N171: model_override 非空时先试该模型（hentai 模式走 kundoku 强模型），
    失败再落回主路由 model，之后照旧走 fallback 路由。kanbun/kana 两模式
    不传 override，行为一字不变。
    N174: max_tokens 非空时透传给 _chat_request（語釈专用放宽）；
    为空时不传该 kwarg，現代語訳调用形状一字不变。
    """
    api_key = os.environ.get("KANBUN_LLM_API_KEY")
    if not api_key:
        raise ValueError("KANBUN_LLM_API_KEY is missing")

    prompt_len = sum(len(m.get("content", "")) for m in messages)
    _check_and_update_guardrail(prompt_len)
    # N198: timeout は試行ごとの上限ではなく _chat 全体の予算。
    # 従来は override→主→fallback の各試行が満額 timeout を持ち、
    # hentai 直列 2 呼び出しで最悪 720 秒「訓読中…」が続いた。
    _deadline = time.monotonic() + timeout
    def _req_kw():
        kw = {"timeout": max(1, round(_deadline - time.monotonic()))}
        if max_tokens:
            kw["max_tokens"] = max_tokens
        return kw

    # 1. 主路由 (Switchyard)
    base = os.environ.get("KANBUN_LLM_BASE_URL", DEFAULT_BASE_URL)
    model = os.environ.get("KANBUN_LLM_MODEL", DEFAULT_MODEL)

    if model_override and model_override != model:
        try:
            return _chat_request(base, model_override, api_key, messages, **_req_kw())
        except Exception as e:
            logger.warning(
                f"Hentai LLM call failed ({base}, {model_override}): {e!r}. "
                f"Falling back to primary model {model}..."
            )

    try:
        return _chat_request(base, model, api_key, messages, **_req_kw())
    except Exception as e:
        logger.warning(
            f"Switchyard LLM call failed ({base}, {model}): {e!r}. Falling back to Kaggle gemini-3..."
        )

        # 2. Fallback 备用路由 (Kaggle gemini-3)
        fb_base = os.environ.get("KANBUN_LLM_FALLBACK_BASE_URL", FALLBACK_BASE_URL)
        fb_model = os.environ.get("KANBUN_LLM_FALLBACK_MODEL", FALLBACK_MODEL)
        fb_api_key = os.environ.get("KANBUN_LLM_FALLBACK_API_KEY", api_key)

        try:
            return _chat_request(fb_base, fb_model, fb_api_key, messages, **_req_kw())
        except Exception as fb_err:
            logger.error(
                f"Fallback Kaggle LLM call also failed ({fb_base}, {fb_model}): {fb_err!r}"
            )
            raise RuntimeError(
                f"Primary LLM ({model}) and Fallback LLM ({fb_model}) both failed. "
                f"Primary: {e!r}, Fallback: {fb_err!r}"
            )



def sanitize_llm_text(text: str) -> str:
    """N183: LLM 出力洗浄——韓文漏出・U+FFFD・重複生成を除去する。"""
    if not text:
        return text
    import re as _re
    t = text.replace("\ufffd", "")
    # 先頭の韓文（ハングル）漏出ブロックを除去
    t = _re.sub(r"^[\uac00-\ud7a3\s.,，。、:：;；!?！？\-—…]+", "", t)
    # 本文中のハングル連続も除去
    t = _re.sub(r"[\uac00-\ud7a3]+", "", t)
    # 同一文の重複生成：前半と後半がほぼ同一なら後半（完全版）を残す
    lines = [ln for ln in t.split("\n") if ln.strip()]
    if len(lines) >= 2 and lines[0] in lines[-1] and len(lines[-1]) > len(lines[0]):
        t = "\n".join(lines[1:])
    return t.strip()

def modern_translate(hakubun: str, kakikudashi: str, input_mode: str = "kanbun", readings_hint: str = "", timeout_override: int = None) -> str:
    """現代語訳。无 key 时走离线 mock，返回占位字符串。

    N169: input_mode="kana" 时原文为訓読体或仮名文（かな混じり），没有白文/書き下し文
    之分，提示词改用 kana 模板（{hakubun} 槽填原文）。kanbun 模式行为与
    提示词一字不变。
    N170: input_mode="hentai" 时原文为変体漢文/万葉仮名，提示词改用 hentai
    模板（{hakubun} 槽填原文）。kanbun/kana 两模式行为与提示词一字不变。
    """
    if not _has_key():
        return MODERN_PLACEHOLDER
    try:
        if input_mode == "kana":
            prompt = MODERN_PROMPT_TEMPLATE_KANA.format(
                hakubun=hakubun, kana_context=_KANA_MODE_CONTEXT)
        elif input_mode == "hentai":
            prompt = MODERN_PROMPT_TEMPLATE_HENTAI.format(
                hakubun=hakubun, hentai_context=_HENTAI_MODE_CONTEXT)
        else:
            prompt = MODERN_PROMPT_TEMPLATE.format(hakubun=hakubun, kakikudashi=kakikudashi)
        if readings_hint:
            prompt += (
                "\n\n必須ルール（語釈で得た読み。万葉仮名は表音文字であり漢字の意味ではない）：\n"
                + readings_hint
                + "\n- 上記の読みに必ず従って意味を解釈し、自然で正確な現代日本語に訳すこと。"
                "\n- 読みが分かっている万葉仮名（例：可奈比沼＝かなひぬ、許藝乞菜＝こぎいでな 等）を"
                "そのまま未解読の漢字表記で残したり、漢字の字面から別義に直訳したりしないこと。"
            )
        override = _hentai_model() if input_mode == "hentai" else None
        kw = {}
        if override:
            kw["model_override"] = override
            kw["timeout"] = max(1, int(timeout_override)) if timeout_override is not None else _hentai_timeout()
        elif timeout_override is not None:
            kw["timeout"] = max(1, int(timeout_override))
        return sanitize_llm_text(_chat([{"role": "user", "content": prompt}], **kw))
    except Exception as e:
        # N193: 内部例外はログのみ。guardrail 拒否だけ接頭辞を残す
        # （N184 の配額返却判定が接頭辞を見るため）。
        logger.warning("modern_translate failed: %r", e)
        if GUARDRAIL_ERR_PREFIX in str(e):
            return "%s: %s" % (MODERN_LLM_FAILED_PREFIX, GUARDRAIL_ERR_PREFIX)
        return "%s（現代語訳を取得できませんでした）" % MODERN_LLM_FAILED_PREFIX


def _extract_json(content: str):
    """LLM 返回文本を洗浄して JSON として parse する。

    LLM が前置説明・markdown fence・末尾追記を混入することがあるため、
    以下の順で洗浄してから json.loads を試みる:
    1. ```json … ``` / ``` … ``` fence を剥ぐ
    2. 最初の [ または { から最後の ] または } までの部分文字列を抽出
    3. json.loads — 失敗時は末尾カンマ（,} / ,]）を除去して再試行（N173）
    4. それでも失敗時は ValueError を送出（呼び出し元で catch）
    """
    import re as _re
    s = content.strip()

    # 1. markdown fence 剥離（```json\n...\n``` or ```\n...\n```）
    fence = _re.match(r"^```(?:json)?\s*\n?(.*?)\n?```\s*$", s, _re.DOTALL)
    if fence:
        s = fence.group(1).strip()

    # 2. JSON 本体抽出：最初の [/{ から最後の ]/}
    start = -1
    end = -1
    for i, c in enumerate(s):
        if c in "[{":
            start = i
            break
    for i in range(len(s) - 1, -1, -1):
        if s[i] in "]}":
            end = i + 1
            break
    if start >= 0 and end > start:
        s = s[start:end]

    # 3. parse（N173: 末尾カンマだけの畸形は修復して再試行）
    try:
        return json.loads(s)
    except ValueError:
        repaired = _re.sub(r",\s*([}\]])", r"\1", s)
        if repaired == s:
            raise
        return json.loads(repaired)


def _salvage_glossary_entries(content: str) -> list:
    """截断 JSON 抢救（N174）：从破断的配列文本里捞已写完整的词条对象。

    思考型强模型 max_tokens 被思考吃掉时，输出会在 JSON 中途断掉；
    已闭合的 {...} 对象逐个 parse，只留带 word 的 dict，
    reading/meaning 缺失时补空串。捞不到返回空 list。
    """
    entries = []
    depth = 0
    start = -1
    in_str = False
    esc = False
    for i, c in enumerate(content):
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
            continue
        if c == '"':
            in_str = True
        elif c == "{":
            if depth == 0:
                start = i
            depth += 1
        elif c == "}":
            if depth > 0:
                depth -= 1
                if depth == 0 and start >= 0:
                    try:
                        obj = json.loads(content[start:i + 1])
                    except ValueError:
                        obj = None
                    if isinstance(obj, dict) and obj.get("word"):
                        entries.append({
                            "word": obj.get("word", ""),
                            "reading": obj.get("reading", ""),
                            "meaning": obj.get("meaning", ""),
                        })
                    start = -1
    return entries


def glossary(hakubun: str, kakikudashi: str = "", input_mode: str = "kanbun", timeout_override: int = None) -> list:
    """語釈。无 key 时查 2559 条文语词库；查不到留空。

    N169: input_mode="kana" 时原文为訓読体，提示词改用 kana 模板。
    kanbun 模式行为与提示词一字不变。
    N170: input_mode="hentai" 时原文为変体漢文/万葉仮名，提示词改用 hentai
    模板。kanbun/kana 两模式行为与提示词一字不变。
    N173: JSON parse 失败时重试一次并记录原文断片（全模式共通）。
    N174: 語釈专用 max_tokens（默认 4096）＋紧凑 JSON 提示词；两次
    parse 都失败时抢救已写完整的词条，捞不到才返回错误项目。
    N185: kana 模式（仮名混じり文）下，离线词库的单汉字词条只匹配独立的汉字
    （「取」←「竹取」型部分一致误命中收窄）；kanbun / hentai 模式与提示词不变。
    """
    # N185: 仮名混じり文は漢字の連なりを一語とみなす——kana モードだけ有効
    lex_kw = {"isolate_single_kanji": True} if input_mode == "kana" else {}
    if not _has_key():
        hits = find_in_lexicon2((hakubun or "") + " " + (kakikudashi or ""), max_hits=5, **lex_kw)
        return hits
    try:
        hits = find_in_lexicon2((hakubun or "") + " " + (kakikudashi or ""), max_hits=5, **lex_kw)
        lexicon_lines = "\n".join(
            "- {w}（{r}）: {m}".format(w=h["word"], r=h["reading"], m=h["meaning"]) for h in hits
        ) or "（なし）"
        if input_mode == "kana":
            prompt = GLOSSARY_PROMPT_TEMPLATE_KANA.format(
                hakubun=hakubun, lexicon_hits=lexicon_lines, kana_context=_KANA_MODE_CONTEXT)
        elif input_mode == "hentai":
            prompt = GLOSSARY_PROMPT_TEMPLATE_HENTAI.format(
                hakubun=hakubun, lexicon_hits=lexicon_lines, hentai_context=_HENTAI_MODE_CONTEXT)
        else:
            prompt = GLOSSARY_PROMPT_TEMPLATE.format(
                hakubun=hakubun, kakikudashi=kakikudashi, lexicon_hits=lexicon_lines
            )
        override = _hentai_model() if input_mode == "hentai" else None
        total_timeout = max(1, int(timeout_override)) if timeout_override is not None else (_hentai_timeout() if override else 60)
        kw = {"max_tokens": _glossary_max_tokens()}
        if override:
            kw["model_override"] = override
        # N173: 強モデルが稀に畸形 JSON を返す（2026-12-16 実測 char 83 で破断）。
        # parse 失敗時のみ 1 回だけ再試行し、原文断片をログに残す。
        # Round 7: 2 回の試行で総予算 total_timeout を共有し、残余 < 5s なら再試行しない。
        _retry_deadline = time.monotonic() + total_timeout
        last_err = None
        best_salvage = []
        for attempt in range(2):
            remaining = _retry_deadline - time.monotonic()
            if attempt > 0 and remaining < 5:
                logger.warning(
                    "glossary retry skipped (remaining=%.1fs < 5s, mode=%s)",
                    remaining, input_mode)
                break
            call_kw = dict(kw)
            if override or timeout_override is not None:
                call_kw["timeout"] = max(1, round(remaining))
            content = _chat([{"role": "user", "content": prompt}], **call_kw).strip()
            try:
                return _extract_json(content)
            except ValueError as e:
                last_err = e
                logger.warning(
                    "glossary JSON parse failed (attempt %d/2, mode=%s): %r; raw[:500]=%r",
                    attempt + 1, input_mode, e, content[:500])
                salvaged = _salvage_glossary_entries(content)
                if len(salvaged) > len(best_salvage):
                    best_salvage = salvaged
        if best_salvage:
            logger.warning(
                "glossary salvaged %d complete entries from truncated JSON (mode=%s)",
                len(best_salvage), input_mode)
            return best_salvage
        raise last_err
    except Exception as e:
        # N193: LLM 失敗で語釈欄を空にしない——計算済みの詞庫 hits に退化。
        # guardrail 拒否だけは llm-error 項目を返す（N184 の配額返却判定用）。
        # 内部例外はログのみ、meaning に repr を透传しない。
        logger.warning("glossary LLM failed, lexicon fallback: %r", e)
        if GUARDRAIL_ERR_PREFIX in str(e):
            return [{"word": "(LLM 調用失敗)", "reading": "",
                     "meaning": GUARDRAIL_ERR_PREFIX, "source": "llm-error"}]
        try:
            hits = find_in_lexicon2(
                (hakubun or "") + " " + (kakikudashi or ""), max_hits=5, **lex_kw)
        except Exception:
            hits = []
        if hits:
            # 失敗時の詞庫退化であることを呼び出し側（hentai note）へ伝える
            return [{**h, "source": "lexicon-fallback"} for h in hits]
        return [{"word": "(LLM 調用失敗)", "reading": "",
                 "meaning": "語釈を取得できませんでした", "source": "llm-error"}]
