# -*- coding: utf-8 -*-
"""
llm.py — 現代語訳 / 語釈 的 LLM 适配层（Night 140: Switchyard 接线 + Fallback + Guardrail）。

约定:
- 绝不在代码/配置里写死任何 API key 或 token。
- key 由用户通过环境变量提供：
    KANBUN_LLM_API_KEY   必需。没有它 → 离线模式（語釈走词库 / modern 留占位）。
    KANBUN_LLM_BASE_URL  可选。默认: https://railways.astana.qzz.io/v1 (Switchyard 网关)。
    KANBUN_LLM_MODEL     可选。默认: yomir-llm (Yomir 专用 Switchyard 模型别名)。
- Fallback 备用路由: Switchyard 不通时回落 Kaggle gemini-3 (https://kaggle.astana.qzz.io/v1 / google/gemini-3.6-flash)。
- 成本 Guardrail: 单次输入字符上限、单次 max_tokens 上限、日累计调用上限。超限抛异常并记 error 日志。
"""
import datetime
import json
import logging
import os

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
DAILY_CUMULATIVE_MAX_CALLS = 500

# 内存级日累计计数器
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
            f"LLM Guardrail Error: Single call input length ({prompt_len} chars) "
            f"exceeds limit ({SINGLE_CALL_MAX_CHARS} chars)."
        )
        logger.error(msg)
        raise ValueError(msg)

    today_str = datetime.date.today().isoformat()
    if _daily_guardrail_state["date"] != today_str:
        _daily_guardrail_state["date"] = today_str
        _daily_guardrail_state["calls"] = 0

    if _daily_guardrail_state["calls"] >= DAILY_CUMULATIVE_MAX_CALLS:
        msg = (
            f"LLM Guardrail Error: Daily cumulative calls ({_daily_guardrail_state['calls']}) "
            f"reached limit ({DAILY_CUMULATIVE_MAX_CALLS})."
        )
        logger.error(msg)
        raise RuntimeError(msg)

    _daily_guardrail_state["calls"] += 1


MODERN_PROMPT_TEMPLATE = (
    "あなたは漢文教育の専門家です。次の漢文の白文と書き下し文を、"
    "現代日本語の自然な文に翻訳してください。\n"
    "要件:\n"
    "1. 訓読に依拠しつつ、現代語として自然な文にすること。\n"
    "2. 固有名詞・数詞は原文の漢字を保つこと。\n"
    "3. 出力は訳文のみ（前後に説明を付けない）。\n"
    "4. 原文が複数文の場合は、文の順序を保って訳す。\n\n"
    "白文:\n{hakubun}\n\n書き下し文:\n{kakikudashi}"
)

GLOSSARY_PROMPT_TEMPLATE = (
    "あなたは漢文教育の専門家です。次の漢文の白文から、初学者向けに重要な語"
    "5語程度を選び、語釈を作ってください。\n"
    "要件:\n"
    "1. 出力は JSON 配列のみとする。前書き・説明・コメント・markdown fence"
    "（```json など）を一切含めず、最初の文字は [、最後の文字は ] にすること。\n"
    "2. JSON 形式: [{{\"word\":\"…\",\"reading\":\"…\",\"meaning\":\"…\"}}]\n"
    "3. reading は現代仮名遣い。\n"
    "4. meaning は50字以内の簡明な説明（出典の故事成語の場合は故事名を添える）。\n"
    "5. 次の词库ヒットは参考にできる（そのまま採用してもよい）:\n{lexicon_hits}\n\n"
    "白文:\n{hakubun}\n\n書き下し文:\n{kakikudashi}"
)


def _has_key() -> bool:
    return bool(os.environ.get("KANBUN_LLM_API_KEY"))


def _chat_request(base_url: str, model: str, api_key: str, messages: list, timeout: int = 60) -> str:
    """底层的单次 HTTP POST 请求封装。"""
    import urllib.request

    url = base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.2,
        "max_tokens": SINGLE_CALL_MAX_TOKENS,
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
    return body["choices"][0]["message"]["content"]


def _chat(messages, timeout=60):
    """LLM 调用入口：Cost Guardrail + Switchyard 主路由 + Kaggle gemini-3 Fallback。"""
    api_key = os.environ.get("KANBUN_LLM_API_KEY")
    if not api_key:
        raise ValueError("KANBUN_LLM_API_KEY is missing")

    prompt_len = sum(len(m.get("content", "")) for m in messages)
    _check_and_update_guardrail(prompt_len)

    # 1. 主路由 (Switchyard)
    base = os.environ.get("KANBUN_LLM_BASE_URL", DEFAULT_BASE_URL)
    model = os.environ.get("KANBUN_LLM_MODEL", DEFAULT_MODEL)

    try:
        return _chat_request(base, model, api_key, messages, timeout=timeout)
    except Exception as e:
        logger.warning(
            f"Switchyard LLM call failed ({base}, {model}): {e!r}. Falling back to Kaggle gemini-3..."
        )

        # 2. Fallback 备用路由 (Kaggle gemini-3)
        fb_base = os.environ.get("KANBUN_LLM_FALLBACK_BASE_URL", FALLBACK_BASE_URL)
        fb_model = os.environ.get("KANBUN_LLM_FALLBACK_MODEL", FALLBACK_MODEL)
        fb_api_key = os.environ.get("KANBUN_LLM_FALLBACK_API_KEY", api_key)

        try:
            return _chat_request(fb_base, fb_model, fb_api_key, messages, timeout=timeout)
        except Exception as fb_err:
            logger.error(
                f"Fallback Kaggle LLM call also failed ({fb_base}, {fb_model}): {fb_err!r}"
            )
            raise RuntimeError(
                f"Primary LLM ({model}) and Fallback LLM ({fb_model}) both failed. "
                f"Primary: {e!r}, Fallback: {fb_err!r}"
            )


def modern_translate(hakubun: str, kakikudashi: str) -> str:
    """現代語訳。无 key 时走离线 mock，返回占位字符串。"""
    if not _has_key():
        return MODERN_PLACEHOLDER
    try:
        prompt = MODERN_PROMPT_TEMPLATE.format(hakubun=hakubun, kakikudashi=kakikudashi)
        return _chat([{"role": "user", "content": prompt}]).strip()
    except Exception as e:
        return "LLM 呼び出し失敗: %r" % (e,)


def _extract_json(content: str):
    """LLM 返回文本を洗浄して JSON として parse する。

    LLM が前置説明・markdown fence・末尾追記を混入することがあるため、
    以下の順で洗浄してから json.loads を試みる:
    1. ```json … ``` / ``` … ``` fence を剥ぐ
    2. 最初の [ または { から最後の ] または } までの部分文字列を抽出
    3. json.loads — 失敗時は ValueError を送出（呼び出し元で catch）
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

    # 3. parse
    return json.loads(s)


def glossary(hakubun: str, kakikudashi: str = "") -> list:
    """語釈。无 key 时查 2071 条文语词库；查不到留空。"""
    if not _has_key():
        hits = find_in_lexicon2((hakubun or "") + " " + (kakikudashi or ""), max_hits=5)
        return hits
    try:
        hits = find_in_lexicon2((hakubun or "") + " " + (kakikudashi or ""), max_hits=5)
        lexicon_lines = "\n".join(
            "- {w}（{r}）: {m}".format(w=h["word"], r=h["reading"], m=h["meaning"]) for h in hits
        ) or "（なし）"
        prompt = GLOSSARY_PROMPT_TEMPLATE.format(
            hakubun=hakubun, kakikudashi=kakikudashi, lexicon_hits=lexicon_lines
        )
        content = _chat([{"role": "user", "content": prompt}]).strip()
        return _extract_json(content)
    except Exception as e:
        return [{"word": "(LLM 調用失敗)", "reading": "", "meaning": repr(e), "source": "llm-error"}]
