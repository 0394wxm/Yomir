# -*- coding: utf-8 -*-
"""
kanbun-kakikudashi 后端。

端点清单（N54 更新；各端点的细节见对应夜的 REPORT_*.md）：
- GET  /health                  健康检查（engine_loaded / ocr available）
- POST /api/kundoku             白文 -> 返り点付き原文 / 書き下し文（UD-Kundoku 本地引擎）+ SQLite 落库
- GET  /api/history             最近 N 条训读历史（NIGHT7 翻回链）
- POST /api/ocr                 图片 -> 白文（NDL 古典籍 OCR-Lite，Night 2 接通）
- POST /api/ocr/batch           批量 OCR（同步，Night 6/D7）
- POST /api/ocr/batch/async     批量 OCR（后台作业 + 进度轮询，D7/Night 11）
- GET  /api/ocr/batch/{id}      作业进度快照
- POST /api/ocr/batch/{id}/cancel  取消作业
- GET  /api/export/epub         导出已落库训读结果为 EPUB 3（?ids= 或最近 limit 条，NIGHT52）
- POST /api/export/epub         客户端文本直接导出 EPUB（无需落库，NIGHT53）

其它:
- 現代語訳/語釈走 backend/llm.py 适配层：无 KANBUN_LLM_API_KEY 时 mock 返回占位。
  key 由用户以后经环境变量提供，代码里不写死、不从 ZCode 抓 token。
- OCR 引擎 backend/ocr_engine.py（NDL ndlkotenocr-lite CC BY 4.0），
  版面过滤 backend/ocr_layout.py（KANBUN_OCR_LAYOUT_FILTER，N43/45/46/48）。
"""
import collections
import logging
import os
import re
import sys
import threading
import time
import uuid

from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from typing import Optional

from datetime import datetime, timedelta, timezone
from fastapi import FastAPI, HTTPException, Query, UploadFile, Request, Response, Depends
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from backend import db, llm, auth
from backend.kundoku_rules import merge_proper_nouns, normalize_shinjitai, style_fix_with_hakubun
from backend.ocr_postfix import fix_kanji_confusions, postprocess_line
from backend.ocr_engine import get_engine, is_available
from backend.proper_nouns import parse_protected  # N190b: 专名表・切分前保护
from backend.auth import get_client_subject, count_effective_chars

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
logger = logging.getLogger("kanbun")
logging.basicConfig(level=logging.INFO)

# udkanbun.kaeriten 用的 Unicode 合字 -> 通用写法
KAERITEN_MAP = {
    "\u3191": "レ",              # ㆑ レ点
    "\u3192": "一", "\u3193": "二", "\u3194": "三", "\u3195": "四",  # 一二点
    "\u3196": "上", "\u3197": "中", "\u3198": "下",                  # 上下点
    "\u3199": "甲", "\u319A": "乙", "\u319B": "丙", "\u319C": "丁",  # 甲乙点
    "\u319D": "天", "\u319E": "地", "\u319F": "人",                  # 天地点
}

DISCLAIMER = "AIによる初稿です。原文と専門的判断でご確認ください。"


def _modern_and_glossary(hakubun, kakikudashi, input_mode=None):
    """N173: 現代語訳と語釈は互いに独立なので並行実行し、待ち時間を半減する。

    input_mode=None（kanbun / N84 尾段）時は従来通りキーワード引数なしで
    呼ぶ。kana / hentai 時は input_mode をそのまま渡す。
    """
    kw = {"input_mode": input_mode} if input_mode else {}
    if input_mode == "hentai":
        # N189: 万葉仮名は表音漢字を modern が固有名詞と誤読するため、
        # 語釈（読み）を先に取り、modern のプロンプトに読み情報を渡す。
        # Round 7: 直列 2 呼び出しが各 120s 満額消費するのを防ぐため全体予算を共有する。
        total_budget = llm._hentai_timeout()
        deadline = time.monotonic() + total_budget
        glossary_budget = max(10, int(total_budget * 0.55))
        glossary = llm.glossary(hakubun, kakikudashi, timeout_override=glossary_budget, **kw)
        readings = "、".join(
            "%s＝%s" % (g.get("word", ""), g.get("reading", ""))
            for g in glossary if g.get("word") and g.get("reading"))
        modern_budget = max(10, int(deadline - time.monotonic()))
        modern = llm.modern_translate(
            hakubun, kakikudashi, readings_hint=readings, timeout_override=modern_budget, **kw)
        return modern, glossary
    with ThreadPoolExecutor(max_workers=2) as pool:
        f_modern = pool.submit(llm.modern_translate, hakubun, kakikudashi, **kw)
        f_glossary = pool.submit(llm.glossary, hakubun, kakikudashi, **kw)
        return f_modern.result(), f_glossary.result()


def _settle_quota_after_llm(event_key, modern, glossary):
    """N184: kana / hentai 経路（LLM 出力だけが成果物）的配额精算。

    現代語訳・語釈两者都被 Cost Guardrail（N140：单发 4000 字／日累计 500 回）
    拒绝时，这条路径什么都没产出，退回预占。此前即使被拒也 commit，用户只拿到
    原文＋错误占位却被扣全额。只要有一项产出就照旧 commit。引擎路径（書き下し文
    已成立）不在范围——那边是转换成果的对价，维持 commit。
    """
    if llm.guardrail_rejected(modern, glossary):
        db.release_quota(event_key)
        return False
    db.commit_quota(event_key)
    return True

# NIGHT-D4: 分段计时开关。默认关闭（不改变生产路径的性能与行为）；
# 设 KANBUN_TIMING=1 后，每次 /api/kundoku 往 logger 打一行
# `TIMING <request> <总ms> = engine X | merge X | kaeriten X | translate X | style X | glossary X | db X`
_TIMING = os.environ.get("KANBUN_TIMING", "").strip() in ("1", "true", "yes", "on")

# NIGHT-D6: 桌面壳模式下后端兼顾托管前端。这里是 StaticFiles 的挂载点与
# index.html 的绝对路径；为 None 表示「纯 API 模式」。
# 之所以用模块级变量而不是在 _mount_web() 里再定义 @app.get("/")：Starlette
# 的路由按注册顺序匹配，本文件前面的 root() 会先命中，后注册的同路径永远不可达。
_WEB_DIST = None
_WEB_INDEX = None


def _web_index():
    from fastapi.responses import FileResponse
    return FileResponse(_WEB_INDEX)


def _now_ms():
    return time.perf_counter() * 1000.0


def _normalize_kaeriten(text: str) -> str:
    for k, v in KAERITEN_MAP.items():
        text = text.replace(k, v)
    return text


class KundokuRequest(BaseModel):
    text: str
    # NIGHT7: 纠错工作流——OCR 原始白文（纠错基线）与上一条请求 id（翻回链）
    ocr_hakubun: str = ""
    # D7 修正: 原为 `int = None`，pydantic v2 下 None 不满足 int，前端首次訓読
    # 必带 prev_request_id=null -> 422 "Input should be a valid integer"。
    # 前端 runKundoku() 在 lastRequestId 为 null 时就是发 null，所以旧代码
    # 「第一次点重新訓読」必然失败。这里允许 None。
    prev_request_id: Optional[int] = None


class KundokuResponse(BaseModel):
    hakubun: str
    kaeriten_text: str
    # raw 版保留 udkanbun 的合字（㆒㆓㆑…），前端做ルビ用（合字无歧义，
    # 不会把白文里的“一/上/中”等汉字误当返り点）
    kaeriten_text_raw: str = ""
    kakikudashi: str
    modern: str
    glossary: list
    disclaimer: str = DISCLAIMER
    engine: str = "udkundoku"
    # NIGHT3: 文本类型分流。kana（假名文学文本）不进 UD-Kundoku，
    # 只回显原文 + 提示，避免输出乱插助词的“書き下し文”。
    text_type: str = "kanbun"   # "kanbun" | "kana" | "hentai"（N170 変体漢文/万葉仮名）
    note: str = ""
    request_id: int = None      # NIGHT7: 落库后的请求 id（前端翻回链用）
    error: str = ""


# N161: Auth API 请求/响应 Pydantic 模型
class RegisterRequest(BaseModel):
    email: str
    password: str


class LoginRequest(BaseModel):
    email: str
    password: str


class VerifyRequest(BaseModel):
    token: str


class ResendRequest(BaseModel):
    email: str


class ForgotPasswordRequest(BaseModel):
    email: str


class ResetPasswordRequest(BaseModel):
    token: str
    password: str


def detect_text_type(text: str) -> str:
    """按假名比例分流：假名（平假名+片假名）占非标点字符 >30% 判为假名文学文本。

    阈值可经 KANBUN_KANA_RATIO 环境变量调整。漢文白文（kanbun.info 等）
    基本全汉字+句读点，比例接近 0；竹取物語等假名文远超 30%。
    """
    try:
        threshold = float(os.environ.get("KANBUN_KANA_RATIO", "0.3"))
    except ValueError:
        threshold = 0.3
    chars = [c for c in text if not c.isspace() and c not in "、。，．・「」『』（）！？―ー"]
    if not chars:
        return "kanbun"
    kana = sum(1 for c in chars if ("\u3041" <= c <= "\u309f") or ("\u30a0" <= c <= "\u30ff"))
    return "kana" if (kana / len(chars)) > threshold else "kanbun"


# N170：変体漢文/万葉仮名识别。背景：古事记等変体漢文（日语语序＋固有名词密集）
# 与万葉仮名歌（全汉字音写、假名占比为零）过不了 detect_text_type，进引擎后
# 書き下し文崩坏甚至现代语译编造。处置：规则特征打分（不调 LLM），命中时降级
# 为原文直出＋現代語訳＋語釈（照 N169 kana 路径形状），不硬生成返り点。
# 特征与权重（golden_8165 字频/行命中实测校准，详见 REPORT_NIGHT170.md）：
#  A. 万葉仮名音仮名字密度：强字（8165 字频 ≤8：幣2 賀5 岐8 碁0 袁0 麻5 沼1
#     零7 陀0 訶0 打3 摩4 宇6）每字 2 分；中字（字频 6~56：伊8 豆8 乞8 菜6
#     浦11 兒23 眞38 嶺21 波40 毛19 都37 留56 阿16 妙15 乾12 遲29 比37）
#     每字 0.5 分；合计按 30/max(有效字数,20) 归一（短行单强字不触发）。
#  B. 変体漢文固定搭配/语序标记（8165 行命中：成坐0 隱身0 處在0 成成0 神者0
#     詔之1 坐而1 身者3 於…成6 於…在5）：逐项权重见 _HENTAI_MARKERS。
#  C. 功能词异常：≥20 字全无乎矣焉哉且之/也密度 <3% 时 +1（弱信号，只做叠加）。
# 阈值 4.5：校准阳性 8.75~27.61、阴性 0~1.0；golden_4000 误报 0/4000、
# golden_8165 误报 1/8165（0.012%，零丁洋裏歎零丁）。宁漏检不变体、勿误降级
# 正常漢文——訓仮名为主的万葉歌（如持統「春過而夏來良之…」1.5 分）与近純漢文
# 体的風土記文会漏检，属已知边界（REPORT_NIGHT170.md 明示）。
_HENTAI_MANYO_STRONG = frozenset("幣賀岐碁袁麻沼零陀訶打摩宇")
_HENTAI_MANYO_MED = frozenset("伊豆乞菜浦兒眞嶺波毛都留阿妙乾遲比")
_HENTAI_MARKERS = (
    (re.compile(r"成坐"), 3.0),
    (re.compile(r"隱身"), 3.0),
    (re.compile(r"處在"), 3.0),
    (re.compile(r"成成"), 3.0),
    (re.compile(r"詔之"), 3.0),
    (re.compile(r"產巢"), 3.0),
    (re.compile(r"伊邪"), 3.0),
    (re.compile(r"邪那"), 3.0),
    (re.compile(r"神者"), 2.0),
    (re.compile(r"坐而"), 2.0),
    (re.compile(r"御中"), 2.0),
    (re.compile(r"柱神"), 2.0),
    (re.compile(r"身者"), 2.0),
    # 於+处所+成/在/生/坐：日式语序（純漢文作「成於/在於」，动词在於之前）
    (re.compile(r"於[^、，。]{1,4}(?:成|在|生|坐)"), 2.0),
)
_HENTAI_THRESHOLD = 4.5


def hentai_kanbun_score(text: str) -> float:
    """変体漢文/万葉仮名特征分（规则打分，不调 LLM；特征表见上方注释）。"""
    chars = [c for c in text if not c.isspace() and c not in "、。，．・「」『』（）！？―ー"]
    n = len(chars)
    if n == 0:
        return 0.0
    strong = sum(1 for c in chars if c in _HENTAI_MANYO_STRONG)
    med = sum(1 for c in chars if c in _HENTAI_MANYO_MED)
    score = (strong * 2.0 + med * 0.5) * 30.0 / max(n, 20)
    for pat, weight in _HENTAI_MARKERS:
        score += weight * len(pat.findall(text))
    func = sum(1 for c in chars if c in "乎矣焉哉")
    zhi_ye = sum(1 for c in chars if c in "之也")
    if n >= 20 and func == 0 and zhi_ye / n < 0.03:
        score += 1.0
    return score


def detect_soro_bun(text: str) -> bool:
    """N190a: 戦国候文前置闸。候密度>0.02、または kana>0.02 かつ候≥2
    で候文と判定し kana 経路へ回す。吾妻鏡样本の候密度最高 0.0145 は誤傷しない。"""
    chars = [c for c in text if not c.isspace() and c not in "、。，．・「」『』（）！？―ー"]
    n = len(chars)
    if n < 20:
        return False
    soro = sum(1 for c in chars if c == "候")
    kana = sum(1 for c in chars if ("\u3041" <= c <= "\u309f") or ("\u30a0" <= c <= "\u30ff"))
    return soro / n > 0.02 or (kana / n > 0.02 and soro >= 2)


def detect_hentai_kanbun(text: str) -> bool:
    """特征分 ≥ 阈值 4.5 判为変体漢文/万葉仮名（降级直出，不进引擎）。"""
    return hentai_kanbun_score(text) >= _HENTAI_THRESHOLD


# N84（Night 84）：全角括号 ruby 夹注白文的 kana 分流 fallback。
# 背景（N78 §8 交班点名的空 got 249 行）：kanbun.info 系白文行是「漢文＋（ruby 読み）」
# 交织形，detect_text_type 把夹注内的假名计入分子、括号本身排除出分母，夹注行假名
# 占比极易超过 30%，被误判为假名文学文本、kakikudashi 直接返空串（引擎从未被调用）。
# 处置：kana 分流命中且文本含 ruby 夹注时，取最后一个「）」之后的文本、剥掉前置的
# 假名/标点残段（上一段読み的送り仮名）；若剩余为无假名纯汉文，只对这一段做转换
# （分段重跑，绝不编造训读）；尾段一句以内（≤ _RUBY_TAIL_ECHO_MAX 字）时引擎
# 插助词输出实测反而变差（toushisen006-10/211-1/384-2），退回白文直出。
# 真·假名文本（无夹注或尾段含假名）保持原行为：kakikudashi 空串。
_RUBY_TAIL_ECHO_MAX = 8
_RUBY_LEAD_JUNK = re.compile(r"^[ぁ-ゖー　\s、。，．・「」『』（）！？―ー]*")


def _ruby_tail_kanbun(text: str) -> str:
    """带 ruby 夹注的白文里截取尾段纯汉文；无夹注或尾段含假名时返回 ""。"""
    if "（" not in text or "）" not in text:
        return ""
    # ruby 证据：至少一个（…）夹注内含假名（rongo 系「1）」编号无开括号，不触发）
    if not any("\u3041" <= c <= "\u30ff"
               for span in re.findall(r"（([^）]*)）", text) for c in span):
        return ""
    tail = _RUBY_LEAD_JUNK.sub("", text.rsplit("）", 1)[1])
    if not tail or any("\u3041" <= c <= "\u309f" or "\u30a0" <= c <= "\u30ff"
                       for c in tail):
        return ""
    return tail


# N116（Night 116）：剥夹注管線（N115 设计 Stage 0/1 实施）。
# 背景（N115 §2(B)）：engine 分支行若含 ruby 夹注，引擎会把注记括号卷进插助词/
# 送り仮名加工，got 残留（いわを曰いて）等加工残渣（8165 实测恰 2 行：
# rikutou59-2・soji07-6）。处置：kundoku() engine 分支在进规则链前剥掉含假名的
# 全角（…）span（剥下物丢弃＝N115 拍板①）；detect_text_type 本体、kana 分支
# （N84 尾段路径）一字不动。rongo「N）」编号（无开括号）、无假名 （…）、空 （）、
# ASCII 括号（corpus 实测均 0 行）天然不触发。
RUBY_SPAN_RE = re.compile(r"（[^（）]*[ぁ-ゖー][^（）]*）")


def has_ruby_annotation(text: str) -> bool:
    """白文是否含 ruby 夹注（含假名的全角（…）span；N98 B9 证据式同口径）。"""
    return bool(RUBY_SPAN_RE.search(text))


def strip_annotation(text: str) -> str:
    """剥掉全部含假名的全角（…）span（剥下物丢弃；幂等；非注记行恒等）。"""
    return RUBY_SPAN_RE.sub("", text)


ENGINE = None          # udkundoku pipeline, 启动时惰性加载一次
ENGINE_ERROR = ""


def _load_engine():
    """加载 udkundoku（本地引擎，含 MeCab + UDPipe 模型，全离线）。"""
    global ENGINE, ENGINE_ERROR
    if ENGINE is not None:
        return
    import udkundoku  # import 时会找 unidic2ud/download/qkana（见 tools/make_qkana_shim.py）

    # N67⑬：udkundoku AUX 活用表 25 键中「v,助動詞,必要」组只有 儀/宜/須、缺 應
    # （N59 实证：缺键 = 任何含助動詞「應」的输入整条 500/KeyError('應,v,助動詞,必要,*')）。
    # runtime 补 1 条（值照抄同 xpos 的須），幂等；site-packages 一行不动。
    import udkundoku.auxiliary as _aux_mod
    _aux_mod.AUX["應,v,助動詞,必要,*"] = _aux_mod.AUX["須,v,助動詞,必要,*"]

    ENGINE = udkundoku.load(MeCab=True, Danku=False)
    # 预热一次，避免首个请求慢
    ENGINE("王顧左右而言他")
    ENGINE_ERROR = ""


@asynccontextmanager
async def lifespan(_app):
    """启动/关闭钩子（D12：由已废弃的 @app.on_event("startup") 迁移而来）。

    行为与迁移前完全一致：
      * db.init_db() 先建表；
      * KANBUN_LAZY_ENGINE=1（sidecar 模式）时先让出端口、后台线程加载引擎，
        普通模式同步加载（tests 依赖启动完成时引擎已就绪）。
    """
    global ENGINE_ERROR
    db.init_db()
    # D6: sidecar 模式下先把端口让出来、再后台加载引擎。
    # 目的：桌面壳能在 1~2 秒内连上 /health（此时 engine_loaded=false），
    # 前端显示「引擎加载中」，而不是让用户对着白窗口等 10~30 秒。
    lazy = os.environ.get("KANBUN_LAZY_ENGINE", "").strip() in ("1", "true", "yes", "on")
    if lazy:
        def _bg():
            global ENGINE_ERROR
            try:
                _load_engine()
                logger.info("udkundoku engine loaded")
            except Exception as e:
                ENGINE_ERROR = repr(e)
                logger.exception("engine load failed: %r", e)
        threading.Thread(target=_bg, name="engine-loader", daemon=True).start()
    else:
        try:
            _load_engine()
            logger.info("udkundoku engine loaded")
        except Exception as e:  # 引擎失败也允许服务启动，/health 仍 ok，/api/kundoku 报错
            ENGINE_ERROR = repr(e)
            logger.exception("engine load failed: %r", e)
    logger.info("ocr available: %s", is_available())
    yield


app = FastAPI(title="kanbun-kakikudashi", version="0.2.0-night2",
              lifespan=lifespan)


# ---------------------------------------------------------------------------
# N163: 跨域白名单（仅在显式配置 KANBUN_ALLOWED_ORIGINS 时启用）
#
# 默认前后端同源（vite proxy / 后端托管 dist），不需要任何 CORS 配置，
# 行为与上线前完全一致。前后端分域部署时，在环境变量里写逗号分隔的
# 精确 Origin 列表（如 "https://kanbun.example.com"），只放行这几个源，
# 并允许携带 Cookie（credentials）。绝不用 "*"——带 credentials 的通配
# 等于把 CSRF 防护和会话隔离一起打开缺口。
# ---------------------------------------------------------------------------
def _parse_allowed_origins() -> list:
    raw = os.environ.get("KANBUN_ALLOWED_ORIGINS", "").strip()
    if not raw:
        return []
    return [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]


ALLOWED_ORIGINS = _parse_allowed_origins()
if ALLOWED_ORIGINS:
    from fastapi.middleware.cors import CORSMiddleware

    app.add_middleware(
        CORSMiddleware,
        allow_origins=ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token"],
        expose_headers=["Content-Disposition"],
        max_age=600,
    )
    logger.info("CORS allowlist enabled: %s", ALLOWED_ORIGINS)


@app.get("/")
def root():
    # D6: 桌面壳里后端同时托管前端，这时 / 要给 index.html 而不是 JSON。
    # 不能靠 _mount_web() 里再注册一个 @app.get("/")——Starlette 按注册顺序
    # 匹配，本函数在文件靠前处注册，永远先命中。所以这里查一个模块级变量。
    if _WEB_DIST:
        return _web_index()
    return {
        "service": "kanbun-kakikudashi",
        "version": "0.2.0-night2",
        "endpoints": ["/health", "/api/kundoku", "/api/ocr",
                      "/api/ocr/batch", "/api/ocr/batch/async", "/api/ocr/batch/{job_id}"],
    }


@app.get("/health")
def health():
    return {"ok": True, "engine_loaded": ENGINE is not None, "ocr_available": is_available(),
            "engine_error": ENGINE_ERROR}


def _extract_kakikudashi(conllu: str) -> str:
    lines = []
    for line in conllu.split("\n"):
        if line.startswith("# text = "):
            lines.append(line[9:])
    return "\n".join(lines)


# NIGHT7: 行级缓存——"改一行只重跑一行"。键 = (行文本, merge)；
# 值 = (kaeriten_raw, kakikudashi_raw)。风格/正字化在取用时按开关叠加。
_SENT_CACHE = collections.OrderedDict()
_SENT_CACHE_MAX = 500


def _kundoku_line_cached(line: str, merge: bool):
    """行级缓存查询（Night 7）。计时版本 _kundoku_line_timed 复用本函数。"""
    return _kundoku_line_timed(line, merge, {})


def _kundoku_line_timed(line: str, merge: bool, seg: dict):
    """与 _kundoku_line_cached 同逻辑，但把各段耗时累加进 seg（NIGHT-D4 定位用）。

    seg 的键：engine / merge / kaeriten / translate / cache_hit
    """
    key = (line, merge)
    if key in _SENT_CACHE:
        _SENT_CACHE.move_to_end(key)
        seg["cache_hit"] = seg.get("cache_hit", 0) + 1
        return _SENT_CACHE[key]
    t = _now_ms()
    entry = parse_protected(ENGINE, line)    # N190b: 含专名表的词时在 MeCab 切分段保护
    seg["engine"] = seg.get("engine", 0) + _now_ms() - t
    if merge:
        t = _now_ms()
        entry = merge_proper_nouns(entry)
        seg["merge"] = seg.get("merge", 0) + _now_ms() - t
    t = _now_ms()
    k_raw = entry.kaeriten()
    seg["kaeriten"] = seg.get("kaeriten", 0) + _now_ms() - t
    t = _now_ms()
    kk_raw = _extract_kakikudashi(__import__("udkundoku").translate(entry, raw=True))
    seg["translate"] = seg.get("translate", 0) + _now_ms() - t
    _SENT_CACHE[key] = (k_raw, kk_raw)
    if len(_SENT_CACHE) > _SENT_CACHE_MAX:
        _SENT_CACHE.popitem(last=False)
    return _SENT_CACHE[key]


def _kundoku_result_for(text: str, merge: bool, ortho: bool, use_cache: bool, seg=None):
    """返回 (kaeriten_text, kaeriten_text_raw, kakikudashi)。

    use_cache=True 时按行拆分、逐行查缓存（改过的行才重算）；
    False 时走整段路径（Night1-3 原始行为，供测试对照）。
    seg 不为 None 时累加分段耗时（NIGHT-D4）。
    """
    if seg is None:
        seg = {}
    if use_cache:
        k_parts, kk_parts, kraw_parts = [], [], []
        for ln in text.split("\n"):
            s = ln.strip()
            if not s:
                continue
            k_raw, kk_raw = _kundoku_line_timed(s, merge, seg)
            kraw_parts.append(k_raw)
            k_parts.append(_normalize_kaeriten(k_raw))
            kk_parts.append(kk_raw)
        kaeriten_raw = "\n".join(kraw_parts)
        kaeriten_text = "\n".join(k_parts)
        kakikudashi = "\n".join(kk_parts)
    else:
        t = _now_ms()
        entry = parse_protected(ENGINE, text)    # N190b: 同上（整段路径）
        seg["engine"] += _now_ms() - t
        if merge:
            t = _now_ms()
            entry = merge_proper_nouns(entry)
            seg["merge"] += _now_ms() - t
        t = _now_ms()
        kaeriten_raw = entry.kaeriten()
        seg["kaeriten"] += _now_ms() - t
        t = _now_ms()
        kaeriten_text = _normalize_kaeriten(kaeriten_raw)
        kakikudashi = _extract_kakikudashi(__import__("udkundoku").translate(entry, raw=True))
        seg["translate"] += _now_ms() - t
    # NIGHT4 Rule A：显示风格修正（ふ→う、は曰く→曰く），merge 开关下生效
    # D11：Rule D（これ→之）需要白文做护栏，改用 style_fix_with_hakubun
    if merge:
        t = _now_ms()
        kakikudashi = style_fix_with_hakubun(kakikudashi, text)
        seg["style"] = seg.get("style", 0) + _now_ms() - t
    return kaeriten_text, kaeriten_raw, kakikudashi


@app.post("/api/kundoku", response_model=KundokuResponse)
def kundoku(
    req: KundokuRequest,
    request: Request,
    merge: bool = Query(default=True, description="是否启用专名合并等后处理规则"),
    ortho: bool = Query(default=True, description="是否对書き下し文做旧字体→新字体显示转换"),
    cache: bool = Query(default=True, description="NIGHT7: 行级缓存（改过的行才重算）；false 走整段路径"),
):
    auth.verify_csrf_and_origin(request)  # N192
    text = (req.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="白文が空です。漢文を入力してください。")

    # N162: 解析主体——已登录会员按账号、未登录访客按 IP HMAC
    subject = get_client_subject(request)
    if subject is None:
        raise HTTPException(status_code=401, detail="利用者を確認できませんでした。ページを再読み込みしてください。")
    subject_type, subject_id, limit_chars = subject

    # N168 N8: 单请求有效字符上限 10000（NFC 去空白，与配额同一口径）
    # 仅 HTTP 入口拦截；整本导入走 db 内部逐页调用不受影响。配额预占之前拒绝。
    effective_chars_precheck = count_effective_chars(text)
    if effective_chars_precheck > 10000:
        raise HTTPException(
            status_code=413,
            detail={"message": "1回あたりの有効文字数が上限(10000字)を超えました",
                    "limit": 10000, "requested": effective_chars_precheck})

    t_req = _now_ms()
    seg = collections.defaultdict(float)

    # NIGHT3: 假名白文分流——假名文学文本（竹取物語等）与假名占多数的
    # 训读体/明治文书（侯文）都不适用漢文訓読，不做二次插助词。
    if detect_text_type(text) == "kana" or detect_soro_bun(text):
        # N84: ruby 夹注混入的白文会因假名占比超标被误判成假名文学
        # （N78 §8 交班点名的空 got 249 行根因）。含 ruby 夹注且能截出尾段纯汉文
        # 时只对尾段做转换（分段重跑）；尾段一句以内（≤8 字）时引擎插助词输出
        # 实测变差，退回白文直出。无尾段（真·假名文本）走下方 N169 路径（不转换、原文直出）。
        tail = _ruby_tail_kanbun(text)
        if tail:
            if len(tail) > _RUBY_TAIL_ECHO_MAX:
                # N162: 配额预占——尾段进引擎前
                effective_chars = count_effective_chars(tail)
                if effective_chars == 0:
                    raise HTTPException(status_code=400, detail="白文が空です（空白のみ）。漢文を入力してください。")
                event_key, q_limit, q_used, q_reset = db.reserve_quota(subject_type, subject_id, effective_chars)
                if event_key is None:
                    raise HTTPException(status_code=429, detail={
                        "message": "本日の文字数上限に達しました",
                        "limit": q_limit, "used": q_used,
                        "requested": effective_chars, "reset_at": q_reset})
                try:
                    kaeriten_text, kaeriten_raw, kakikudashi = _kundoku_result_for(
                        tail, merge, ortho, use_cache=cache, seg=seg)
                except Exception as e:
                    db.release_quota(event_key)
                    logger.exception("kundoku failed on tail %r", tail[:50])
                    raise HTTPException(status_code=500, detail="訓読処理に失敗しました。時間をおいて再度お試しください。")  # N192: 内部例外はログのみ
                db.commit_quota(event_key)
                if not kakikudashi:
                    # 引擎对尾段返空（249 行实测未出现）：退回白文直出兜底
                    kaeriten_text = kaeriten_raw = ""
                    kakikudashi = tail
                fallback_note = "全角括弧のルビ注記を除去し、残りの白文を訓読しました。"
            else:
                kaeriten_text = kaeriten_raw = ""
                kakikudashi = tail
                fallback_note = "全角括弧のルビ注記を除去し、残りの白文をそのまま表示しています。"
            modern, glossary = _modern_and_glossary(tail, kakikudashi)
            request_id = None
            t = _now_ms()
            try:
                request_id = db.save_kundoku(
                    text, kaeriten_text, kakikudashi,
                    ocr_hakubun=(req.ocr_hakubun or None),
                    prev_request_id=req.prev_request_id,
                    user_id=(int(subject_id) if subject_type == "user" else None),
                    guest_subject_id=(subject_id if subject_type == "guest_ip" else None),
                modern=modern, glossary=glossary,
                )
            except Exception:
                logger.exception("db save failed (API 照常返回)")
            seg["db"] = _now_ms() - t
            if _TIMING:
                logger.info("TIMING %d chars cache=%s hit=0 total=%.1fms | kana-branch ruby-fallback (tail=%d)",
                            len(text), cache, _now_ms() - t_req, len(tail))
            return KundokuResponse(
                hakubun=text,
                kaeriten_text=kaeriten_text,
                kaeriten_text_raw=kaeriten_raw,
                kakikudashi=normalize_shinjitai(kakikudashi) if ortho else kakikudashi,
                modern=modern,
                glossary=glossary,
                request_id=request_id,
                text_type="kana",
                note=fallback_note + DISCLAIMER,
            )
        # N169: 真·假名/訓読体文本（无 ruby 尾段）——不做訓読转换，
        # kakikudashi 原文直出，現代語訳＋語釈走 LLM（kana 模式提示词），
        # 配额同引擎分支口径预占/结算，落库照 N84 尾段路径形状。
        effective_chars = count_effective_chars(text)
        if effective_chars == 0:
            raise HTTPException(status_code=400, detail="白文が空です（空白のみ）。漢文を入力してください。")
        event_key, q_limit, q_used, q_reset = db.reserve_quota(subject_type, subject_id, effective_chars)
        if event_key is None:
            raise HTTPException(status_code=429, detail={
                "message": "本日の文字数上限に達しました",
                "limit": q_limit, "used": q_used,
                "requested": effective_chars, "reset_at": q_reset})
        try:
            modern, glossary = _modern_and_glossary(text, text, input_mode="kana")
        except Exception:
            db.release_quota(event_key)
            logger.exception("kundoku failed on kana text %r", text[:50])
            raise HTTPException(status_code=500, detail="訓読処理に失敗しました。時間をおいて再度お試しください。")
        _settle_quota_after_llm(event_key, modern, glossary)
        request_id = None
        t = _now_ms()
        try:
            request_id = db.save_kundoku(
                text, "", text,
                ocr_hakubun=(req.ocr_hakubun or None),
                prev_request_id=req.prev_request_id,
                user_id=(int(subject_id) if subject_type == "user" else None),
                guest_subject_id=(subject_id if subject_type == "guest_ip" else None),
            modern=modern, glossary=glossary,
            )
        except Exception:
            logger.exception("db save failed (API 照常返回)")
        seg["db"] = _now_ms() - t
        if _TIMING:
            logger.info("TIMING %d chars cache=%s hit=0 total=%.1fms | kana-branch (modern+glossary, no kundoku)",
                        len(text), cache, _now_ms() - t_req)
        return KundokuResponse(
            hakubun=text,
            kaeriten_text="",
            kaeriten_text_raw="",
            kakikudashi=text,
            modern=modern,
            glossary=glossary,
            request_id=request_id,
            text_type="kana",
            note="仮名主体のテキストのため訓読変換は行わず、原文をそのまま表示し、現代語訳と語釈のみ提供しています。" + DISCLAIMER,
        )

    # N170: 変体漢文/万葉仮名分流——kana 判定之后、引擎之前。命中时照 N169
    # kana 路径形状降级：kakikudashi 原文直出、現代語訳＋語釈走 LLM（hentai
    # 模式提示词）、配额预占/结算、落库；不生成返り点。text_type="hentai"。
    if detect_hentai_kanbun(text):
        effective_chars = count_effective_chars(text)
        if effective_chars == 0:
            raise HTTPException(status_code=400, detail="白文が空です（空白のみ）。漢文を入力してください。")
        event_key, q_limit, q_used, q_reset = db.reserve_quota(subject_type, subject_id, effective_chars)
        if event_key is None:
            raise HTTPException(status_code=429, detail={
                "message": "本日の文字数上限に達しました",
                "limit": q_limit, "used": q_used,
                "requested": effective_chars, "reset_at": q_reset})
        try:
            modern, glossary = _modern_and_glossary(text, text, input_mode="hentai")
        except Exception:
            db.release_quota(event_key)
            logger.exception("kundoku failed on hentai text %r", text[:50])
            raise HTTPException(status_code=500, detail="訓読処理に失敗しました。時間をおいて再度お試しください。")
        _settle_quota_after_llm(event_key, modern, glossary)
        request_id = None
        t = _now_ms()
        try:
            request_id = db.save_kundoku(
                text, "", text,
                ocr_hakubun=(req.ocr_hakubun or None),
                prev_request_id=req.prev_request_id,
                user_id=(int(subject_id) if subject_type == "user" else None),
                guest_subject_id=(subject_id if subject_type == "guest_ip" else None),
            modern=modern, glossary=glossary,
            )
        except Exception:
            logger.exception("db save failed (API 照常返回)")
        seg["db"] = _now_ms() - t
        if _TIMING:
            logger.info("TIMING %d chars cache=%s hit=0 total=%.1fms | hentai-branch (modern+glossary, no kundoku)",
                        len(text), cache, _now_ms() - t_req)
        return KundokuResponse(
            hakubun=text,
            kaeriten_text="",
            kaeriten_text_raw="",
            kakikudashi=text,
            modern=modern,
            glossary=glossary,
            request_id=request_id,
            text_type="hentai",
            note="変体漢文・万葉仮名と判定したため訓読変換は行わず、原文をそのまま表示し、"
                 "現代語訳と語釈のみ提供しています。"
                 + ("万葉仮名の読み解析がタイムアウトしたため、現代語訳が"
                    "字面どおりの直訳になっている可能性があります。"
                    if any(g.get("source") in ("lexicon-fallback", "llm-error")
                           for g in glossary) else "")
                 + DISCLAIMER,
        )

    if ENGINE is None:
        raise HTTPException(
            status_code=503,
            detail="訓読エンジンを準備できませんでした。しばらくしてから再度お試しください。",
        )

    # N116：engine 分支行若含 ruby 夹注，先剥掉含假名的全角（…）span 再进规则链
    # （剥下物丢弃＝N115 拍板①；scope＝engine 分支注记行，8165 实测恰 2 行）。
    # kana 分支（上方 N84 尾段路径）不动；modern/glossary/db 收剥后 text
    # （N115 Stage 3・行级缓存键随剥后白文自然分离）；hakubun 返原文（拍板③＝N84 先例）。
    hakubun_orig = text
    strip_note = ""
    if has_ruby_annotation(text):
        text = strip_annotation(text)
        strip_note = "全角括弧のルビ注記を除去して訓読しました。"

    # N162: 配额预占必须在引擎调用前完成
    effective_chars = count_effective_chars(text)
    if effective_chars == 0:
        raise HTTPException(status_code=400, detail="白文が空です（空白のみ）。漢文を入力してください。")
    # N184: 跨主体 prev_request_id（N162 拒绝规则）改在预占之前判定。此前要到落库
    # 那一步（commit 之后）才 400，被拒绝的请求也照扣全额；现在先弹掉，预占根本
    # 不发生，引擎也不白跑。kana / hentai 分支落库时吞掉 ValueError，维持原样。
    if req.prev_request_id is not None:
        try:
            db.check_prev_request_owner(
                req.prev_request_id,
                user_id=(int(subject_id) if subject_type == "user" else None),
                guest_subject_id=(subject_id if subject_type == "guest_ip" else None))
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
    event_key, q_limit, q_used, q_reset = db.reserve_quota(subject_type, subject_id, effective_chars)
    if event_key is None:
        raise HTTPException(status_code=429, detail={
            "message": "本日の文字数上限に達しました",
            "limit": q_limit, "used": q_used,
            "requested": effective_chars, "reset_at": q_reset})

    try:
        kaeriten_text, kaeriten_raw, kakikudashi = _kundoku_result_for(
            text, merge, ortho, use_cache=cache, seg=seg)
    except Exception as e:
        db.release_quota(event_key)
        logger.exception("kundoku failed on %r", text[:50])
        raise HTTPException(status_code=500, detail="訓読処理に失敗しました。時間をおいて再度お試しください。")  # N192: 内部例外はログのみ
    db.commit_quota(event_key)

    # 現代語訳 / 語釈：适配层在 backend/llm.py。
    # 无 KANBUN_LLM_API_KEY 时：語釈先查 500 条文语词库（NIGHT8/D3）、modern 留占位。
    t = _now_ms()
    modern, glossary = _modern_and_glossary(text, kakikudashi)
    seg["glossary"] = _now_ms() - t

    request_id = None
    t = _now_ms()
    try:
        request_id = db.save_kundoku(
            text, kaeriten_text, kakikudashi,
            ocr_hakubun=(req.ocr_hakubun or None),
            prev_request_id=req.prev_request_id,
            user_id=(int(subject_id) if subject_type == "user" else None),
            guest_subject_id=(subject_id if subject_type == "guest_ip" else None),
        modern=modern, glossary=glossary,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        logger.exception("db save failed (API 照常返回)")
    seg["db"] = _now_ms() - t

    if _TIMING:
        logger.info(
            "TIMING %d chars cache=%s hit=%d total=%.1fms | engine %.1f | merge %.1f | "
            "kaeriten %.1f | translate %.1f | style %.1f | glossary %.1f | db %.1f",
            len(text), cache, int(seg.get("cache_hit", 0)), _now_ms() - t_req,
            seg["engine"], seg["merge"], seg["kaeriten"], seg["translate"],
            seg["style"], seg["glossary"], seg["db"],
        )

    return KundokuResponse(
        hakubun=hakubun_orig,
        kaeriten_text=kaeriten_text,
        kaeriten_text_raw=kaeriten_raw,
        kakikudashi=normalize_shinjitai(kakikudashi) if ortho else kakikudashi,
        modern=modern,
        glossary=glossary,
        note=(strip_note + DISCLAIMER) if strip_note else "",
        request_id=request_id,
    )


@app.get("/api/history")
def history(
    request: Request,
    limit: int = Query(default=20, description="返回最近 N 条（1~100）"),
):
    """NIGHT7: 历史记录——翻回上一条訓读请求。N162: 按主体隔离。"""
    limit = max(1, min(limit, 100))
    subject = auth.get_client_subject(request)
    if subject is not None:
        stype, sid, _ = subject
        return {"items": db.get_history(limit, subject_type=stype, subject_id=sid)}
    raise HTTPException(status_code=401, detail="利用者を確認できませんでした。ページを再読み込みしてください。")


@app.get("/api/quota")
def quota_status(request: Request):
    """N162: 返回当前主体今日 UTC 配额状态。"""
    subject = auth.get_client_subject(request)
    if subject is None:
        raise HTTPException(status_code=401, detail="利用者を確認できませんでした。ページを再読み込みしてください。")
    stype, sid, _ = subject
    return db.get_quota_status(stype, sid)


# ---------------------------------------------------------------------------
# N161: Auth API 端点（注册、验证、重发、登录、登出、找回、重置密码、Me）
# ---------------------------------------------------------------------------

@app.post("/api/auth/register")
def auth_register(req: RegisterRequest, request: Request):
    # N168 N1: 注册开关关闭时直接 503，不建用户、不发令牌
    if not auth.is_registration_enabled():
        raise HTTPException(status_code=503, detail="注册暂未开放")
    auth.verify_csrf_and_origin(request)
    client_ip = auth.get_client_ip(request)
    email_norm = auth.normalize_email(req.email)
    auth.validate_password_policy(req.password)

    ip_key = f"reg_ip:{client_ip}"
    email_key = f"reg_email:{email_norm}"
    if auth.RATE_LIMITER.is_rate_limited(ip_key, max_attempts=10, window_seconds=600) or \
       auth.RATE_LIMITER.is_rate_limited(email_key, max_attempts=5, window_seconds=600):
        raise HTTPException(status_code=429, detail="请求过于频繁，请稍后再试")

    auth.RATE_LIMITER.record_attempt(ip_key)
    auth.RATE_LIMITER.record_attempt(email_key)

    generic_msg = "如果该邮箱尚未注册，验证邮件已发送到您的邮箱，请检查收件箱。"
    user = db.get_user_by_email(email_norm)
    if user:
        return {"ok": True, "message": generic_msg}

    pwd_hash = auth.hash_password(req.password)
    user_id = db.create_user(email_norm, pwd_hash)

    raw_token, token_hash = auth.generate_cprng_token()
    expires_at = (datetime.now(timezone.utc) + timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
    db.create_email_token(user_id, "verify", token_hash, expires_at)

    link = f"{auth.get_public_base_url()}/verify?token={raw_token}"
    body = f"訓読帖へのご登録ありがとうございます。以下のリンクからメールアドレスの確認を完了してください。\n{link}\nリンクの有効期限は24時間です。心当たりのない場合は、このメールを破棄してください。"
    try:
        auth.send_auth_email(email_norm, "訓読帖 - メールアドレス確認", body)
    except Exception as e:
        logger.warning("注册验证邮件发送失败: %r", e)
        raise HTTPException(status_code=503, detail="邮件服务暂不可送达，请稍后重试")

    return {"ok": True, "message": generic_msg}


@app.post("/api/auth/verify")
def auth_verify(req: VerifyRequest, request: Request, response: Response):
    token_hash = auth.hash_token(req.token)
    now_iso = db.utc_now_iso()
    consumed = db.consume_email_token(token_hash, now_iso)
    if not consumed or consumed["purpose"] != "verify":
        raise HTTPException(status_code=400, detail="验证链接无效或已过期")

    user_id = consumed["user_id"]
    db.activate_user(user_id)
    user = db.get_user(user_id)

    raw_session, session_hash = auth.generate_cprng_token()
    now_dt = datetime.now(timezone.utc)
    idle_expires = (now_dt + timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    absolute_expires = (now_dt + timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
    db.create_session(user_id, session_hash, idle_expires, absolute_expires)
    auth.set_auth_cookies(response, raw_session, request)

    return {
        "ok": True,
        "message": "邮箱验证成功！",
        "user": {
            "id": user["id"],
            "email": user["email_normalized"],
            "status": user["status"],
        }
    }


@app.post("/api/auth/verification/resend")
def auth_verification_resend(req: ResendRequest, request: Request):
    # N168 N1: 注册开关关闭时不允许重发验证邮件（同注册口径）
    if not auth.is_registration_enabled():
        raise HTTPException(status_code=503, detail="注册暂未开放")
    auth.verify_csrf_and_origin(request)
    client_ip = auth.get_client_ip(request)
    email_norm = auth.normalize_email(req.email)

    ip_key = f"resend_ip:{client_ip}"
    email_key = f"resend_email:{email_norm}"
    if auth.RATE_LIMITER.is_rate_limited(ip_key, max_attempts=5, window_seconds=600) or \
       auth.RATE_LIMITER.is_rate_limited(email_key, max_attempts=3, window_seconds=600):
        raise HTTPException(status_code=429, detail="请求过于频繁，请稍后再试")

    auth.RATE_LIMITER.record_attempt(ip_key)
    auth.RATE_LIMITER.record_attempt(email_key)

    generic_msg = "如果该账号未激活，验证邮件已发送到您的邮箱。"
    user = db.get_user_by_email(email_norm)
    if not user or user["status"] != "unverified":
        return {"ok": True, "message": generic_msg}

    db.revoke_unused_email_tokens(user["id"], "verify")
    raw_token, token_hash = auth.generate_cprng_token()
    expires_at = (datetime.now(timezone.utc) + timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
    db.create_email_token(user["id"], "verify", token_hash, expires_at)

    link = f"{auth.get_public_base_url()}/verify?token={raw_token}"
    body = f"以下のリンクからメールアドレスの確認を完了してください。\n{link}\nリンクの有効期限は24時間です。心当たりのない場合は、このメールを破棄してください。"
    try:
        auth.send_auth_email(email_norm, "訓読帖 - メールアドレス確認（再送）", body)
    except Exception as e:
        logger.warning("重发验证邮件失败: %r", e)
        raise HTTPException(status_code=503, detail="邮件服务暂不可送达，请稍后重试")

    return {"ok": True, "message": generic_msg}


@app.post("/api/auth/login")
def auth_login(req: LoginRequest, request: Request, response: Response):
    auth.verify_csrf_and_origin(request)
    client_ip = auth.get_client_ip(request)
    email_norm = auth.normalize_email(req.email)

    ip_key = f"login_ip:{client_ip}"
    email_key = f"login_email:{email_norm}"

    if auth.RATE_LIMITER.is_rate_limited(ip_key, max_attempts=20, window_seconds=900) or \
       auth.RATE_LIMITER.is_rate_limited(email_key, max_attempts=5, window_seconds=900):
        raise HTTPException(status_code=429, detail="登录尝试次数过多，请 15 分钟后再试")

    user = db.get_user_by_email(email_norm)
    if not user or not auth.verify_password(req.password, user["password_hash"]) or user["status"] == "disabled":
        auth.RATE_LIMITER.record_attempt(ip_key)
        auth.RATE_LIMITER.record_attempt(email_key)
        raise HTTPException(status_code=401, detail="邮箱或密码不正确")

    if user["status"] == "unverified":
        raise HTTPException(status_code=403, detail="账号尚未验证，请检查您的验证邮件或申请重新发送")

    auth.RATE_LIMITER.clear(ip_key)
    auth.RATE_LIMITER.clear(email_key)

    raw_session, session_hash = auth.generate_cprng_token()
    now_dt = datetime.now(timezone.utc)
    idle_expires = (now_dt + timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    absolute_expires = (now_dt + timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
    db.create_session(user["id"], session_hash, idle_expires, absolute_expires)
    auth.set_auth_cookies(response, raw_session, request)

    return {
        "ok": True,
        "message": "登录成功",
        "user": {
            "id": user["id"],
            "email": user["email_normalized"],
            "status": user["status"],
        }
    }


@app.post("/api/auth/logout")
def auth_logout(request: Request, response: Response):
    auth.verify_csrf_and_origin(request)
    raw_token = request.cookies.get("session_id")
    if raw_token:
        token_hash = auth.hash_token(raw_token)
        now_iso = db.utc_now_iso()
        session = db.consume_session(token_hash, now_iso)
        if session:
            db.revoke_session(session["id"])
    auth.clear_auth_cookies(response)
    return {"ok": True, "message": "已成功登出"}


@app.post("/api/auth/password/forgot")
def auth_password_forgot(req: ForgotPasswordRequest, request: Request):
    auth.verify_csrf_and_origin(request)
    client_ip = auth.get_client_ip(request)
    email_norm = auth.normalize_email(req.email)

    ip_key = f"forgot_ip:{client_ip}"
    email_key = f"forgot_email:{email_norm}"
    if auth.RATE_LIMITER.is_rate_limited(ip_key, max_attempts=5, window_seconds=600) or \
       auth.RATE_LIMITER.is_rate_limited(email_key, max_attempts=3, window_seconds=600):
        raise HTTPException(status_code=429, detail="请求过于频繁，请稍后再试")

    auth.RATE_LIMITER.record_attempt(ip_key)
    auth.RATE_LIMITER.record_attempt(email_key)

    generic_msg = "如果该邮箱存在并已激活，重置密码链接已发送到您的邮箱。"
    user = db.get_user_by_email(email_norm)
    if not user or user["status"] != "active":
        return {"ok": True, "message": generic_msg}

    db.revoke_unused_email_tokens(user["id"], "password_reset")
    raw_token, token_hash = auth.generate_cprng_token()
    expires_at = (datetime.now(timezone.utc) + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
    db.create_email_token(user["id"], "password_reset", token_hash, expires_at)

    link = f"{auth.get_public_base_url()}/reset-password?token={raw_token}"
    body = f"訓読帖アカウントのパスワード再設定を受け付けました。以下のリンクから新しいパスワードを設定してください。\n{link}\nリンクの有効期限は30分です。心当たりのない場合は、アカウントの安全をご確認ください。"
    try:
        auth.send_auth_email(email_norm, "訓読帖 - パスワード再設定", body)
    except Exception as e:
        logger.warning("密码重置邮件发送失败: %r", e)
        raise HTTPException(status_code=503, detail="邮件服务暂不可送达，请稍后重试")

    return {"ok": True, "message": generic_msg}


@app.post("/api/auth/password/reset")
def auth_password_reset(req: ResetPasswordRequest, request: Request, response: Response):
    auth.verify_csrf_and_origin(request)
    auth.validate_password_policy(req.password)

    token_hash = auth.hash_token(req.token)
    now_iso = db.utc_now_iso()
    consumed = db.consume_email_token(token_hash, now_iso)
    if not consumed or consumed["purpose"] != "password_reset":
        raise HTTPException(status_code=400, detail="重置令牌无效或已过期")

    user_id = consumed["user_id"]
    new_hash = auth.hash_password(req.password)
    db.update_user_password(user_id, new_hash)

    db.revoke_all_sessions(user_id)
    auth.clear_auth_cookies(response)

    return {"ok": True, "message": "密码已成功重置，请使用新密码重新登录。"}


@app.get("/api/auth/me")
def auth_me(request: Request):
    user = auth.get_current_user_from_request(request)
    if not user:
        return {"authenticated": False, "user": None,
                "registration_open": auth.is_registration_enabled()}
    return {
        "authenticated": True,
        "registration_open": auth.is_registration_enabled(),
        "user": {
            "id": user["id"],
            "email": user["email_normalized"],
            "status": user["status"],
            "email_verified_at": user["email_verified_at"],
            "created_at_utc": user["created_at_utc"],
        }
    }


def _epub_response(data, prefix="kanbun"):
    """NIGHT52: EPUB 下载响应（GET/POST 两个导出端点共用）。"""
    from fastapi.responses import Response
    fname = "%s_%s.epub" % (prefix, time.strftime("%Y%m%d"))
    return Response(
        content=data,
        media_type="application/epub+zip",
        headers={"Content-Disposition": 'attachment; filename="%s"' % fname},
    )


@app.get("/api/export/epub")
def export_epub(
    request: Request,
    ids: str = Query(default="", description="逗号分隔的 request id；空 = 最近 limit 条"),
    limit: int = Query(default=20, ge=1, le=100, description="ids 为空时导出最近 N 条"),
):
    """NIGHT52: 把训读结果导出为 EPUB 3（縦書き）。见 backend/epub_export.py。

    * ids=1,2,3 → 按指定 id 升序导出；有不存在的 id → 404；
    * ids 缺省 → 最近 limit 条（与 /api/history 同源），按 id 升序进 EPUB；
    * 条目缺 kakikudashi（无结果的请求）跳过；全跳完 → 404。
    * N162: 有主体时仅导出属于该主体的记录（owner 隔离）。
    """
    from backend import auth, db

    subject = auth.get_client_subject(request)
    if subject is None:
        raise HTTPException(status_code=401, detail="利用者を確認できませんでした。ページを再読み込みしてください。")
    stype, sid = subject[0], subject[1]

    if ids.strip():
        try:
            id_list = [int(x) for x in ids.split(",") if x.strip()]
        except ValueError:
            raise HTTPException(status_code=400, detail="ids 必须是逗号分隔的整数")
        if not id_list:
            raise HTTPException(status_code=400, detail="ids 不能为空串")
        rows = db.get_requests_by_ids(id_list, subject_type=stype, subject_id=sid)
        missing = sorted(set(id_list) - {r["id"] for r in rows})
        if missing:
            raise HTTPException(status_code=404,
                                detail="request id 不存在或不属于当前主体: %s" % missing[:10])
    else:
        rows = list(reversed(db.get_history(limit, subject_type=stype, subject_id=sid)))

    rows = [r for r in rows if r.get("kakikudashi")]
    if not rows:
        raise HTTPException(status_code=404, detail="没有可导出的训读结果")

    from backend import epub_export
    data = epub_export.build_epub(rows, title=epub_export.DEFAULT_TITLE)
    return _epub_response(data)


class ExportChapter(BaseModel):
    hakubun: str = ""
    kakikudashi: str = ""
    kaeriten_text: str = ""


class ExportRequest(BaseModel):
    title: str = ""
    chapters: list[ExportChapter]


@app.post("/api/export/epub")
def export_epub_raw(req: ExportRequest, request: Request):
    """NIGHT53: 客户端持有的文本直接导出 EPUB（不要求落库）。

    覆盖「批量 OCR 白文 / 纠错后白文」这类没走过 /api/kundoku 的文本；
    GET 版（?ids=）覆盖已落库的訓読结果。章节 kakikudashi 可空 = 纯白文章节。

    N168 N2: 单章上限 20000 字符（413）、IP 限速 10/60s（429）。
    """
    auth.verify_csrf_and_origin(request)  # N192
    # N168 N2: IP 限速 10/60s
    client_ip = auth.get_client_ip(request)
    ip_key = f"epub_ip:{client_ip}"
    if auth.RATE_LIMITER.is_rate_limited(ip_key, max_attempts=10, window_seconds=60):
        raise HTTPException(status_code=429, detail="导出请求过于频繁，请稍后再试")

    if not req.chapters:
        raise HTTPException(status_code=400, detail="chapters 不能为空")
    if len(req.chapters) > 500:
        raise HTTPException(status_code=400, detail="chapters 最多 500 条")
    for i, ch in enumerate(req.chapters):
        if not (ch.hakubun.strip() or ch.kakikudashi.strip()):
            raise HTTPException(status_code=400, detail="第 %d 章为空（白文/書き下し文至少一项）" % (i + 1))
        # N168 N2: 单章字符上限 20000（白文+返り点+書き下し文合计）
        chapter_chars = len(ch.hakubun) + len(ch.kakikudashi) + len(ch.kaeriten_text)
        if chapter_chars > 20000:
            raise HTTPException(status_code=413,
                                detail="第 %d 章字符数(%d)超过单章上限 20000" % (i + 1, chapter_chars))

    # 限速通过后记账（拒绝的不计——413/400 不会走到这里）
    auth.RATE_LIMITER.record_attempt(ip_key)

    from backend import epub_export
    rows = [{
        "id": i + 1,
        "hakubun": ch.hakubun,
        "kakikudashi": ch.kakikudashi,
        "kaeriten_text": ch.kaeriten_text,
        "created_at": None,   # 客户端文本无落库时间 → zip 时间戳走 1980 下限（N159 P5 后 modified=导出当刻 UTC）
    } for i, ch in enumerate(req.chapters)]
    data = epub_export.build_epub(rows, title=req.title.strip() or epub_export.DEFAULT_TITLE)
    return _epub_response(data, prefix="kanbun_hakubun")


def _is_valid_image_magic(data: bytes) -> bool:
    """N168 P8: 魔数校验上传文件是否为支持的图片格式。

    检查文件头魔法字节（非扩展名/MIME），支持：
    PNG / JPEG / WebP / GIF / BMP / TIFF
    """
    if not data:
        return False
    if data[:8] == b'\x89PNG\r\n\x1a\n':
        return True
    if data[:3] == b'\xff\xd8\xff':
        return True
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
        return True
    if data[:6] in (b'GIF87a', b'GIF89a'):
        return True
    if data[:2] == b'BM':
        return True
    if data[:4] in (b'II*\x00', b'MM\x00*'):
        return True
    return False


@app.post("/api/ocr/batch")
async def ocr_batch(request: Request, files: list[UploadFile]):
    """NIGHT11: OCR 批量端点——多张图按顺序串行识别（不并行压 Celeron）。

    N162: 限制最多 20 张、单张 20MB。
    N168 P7: IP 限速 60 张/60s（按图片数权重记账），整请求拒绝 429。
    N168 P8: 非图片文件按 per-file status="unsupported_type" 标记（请求仍 200）。
    """
    auth.verify_csrf_and_origin(request)  # N192
    if not files:
        raise HTTPException(status_code=400, detail="files 为空")
    if len(files) > 20:
        raise HTTPException(status_code=400, detail="批量 OCR 最多 20 张图片")

    # N168 P7: IP 限速——按图片数权重记账，60 张/60s；拒绝的不计
    client_ip = auth.get_client_ip(request)
    batch_key = f"ocr_batch_ip:{client_ip}"
    img_count = len(files)
    if auth.RATE_LIMITER.is_rate_limited(batch_key, max_attempts=60,
                                          window_seconds=60, weight=img_count):
        raise HTTPException(status_code=429, detail="批量 OCR 请求过于频繁，请稍后再试")
    auth.RATE_LIMITER.record_attempt(batch_key, weight=img_count)

    results = []
    t0 = time.time()
    for f in files:
        data = await f.read()
        if not data:
            results.append({"file": f.filename or "", "status": "empty"})
            continue
        if len(data) > 20 * 1024 * 1024:
            results.append({"file": f.filename or "", "status": "too_large",
                            "note": "单文件超过 20MB 限制"})
            continue
        # N168 P8: 魔数校验——非图片标记 unsupported_type（per-file，请求仍 200）
        if not _is_valid_image_magic(data):
            results.append({"file": f.filename or "", "status": "unsupported_type",
                            "note": "文件格式不受支持（仅 PNG/JPEG/WebP/GIF/BMP/TIFF）"})
            continue
        if not is_available():
            results.append({"file": f.filename or "", "hakubun": "", "status": "not_implemented_yet",
                            "note": "OCR 运行目录缺失"})
            continue
        try:
            engine = await run_in_threadpool(get_engine)
            r = await run_in_threadpool(engine.recognize_bytes, data)
            results.append({
                "file": f.filename or "",
                "hakubun": fix_kanji_confusions(r["text"]),
                "status": "ok",
                "line_count": r["line_count"],
                "elapsed_sec": r["elapsed_sec"],
            })
        except Exception as e:
            logger.exception("batch ocr failed on %r", f.filename)  # N192b
            results.append({"file": f.filename or "", "hakubun": "", "status": "ocr_error",
                            "note": "OCR 処理に失敗しました。画像を確認して再度お試しください。"})
    return {
        "n": len(results),
        "total_elapsed_sec": round(time.time() - t0, 1),
        "results": results,
        "disclaimer": DISCLAIMER,
    }


# ---------------------------------------------------------------------------
# D7: OCR 批量作业（后台跑 + 轮询进度）
#
# 原 POST /api/ocr/batch 是同步的：2 张图要 126 秒，期间没有任何反馈。
# 这里加一对端点，不改原端点：
#   POST /api/ocr/batch/async  -> {"job_id": ...}，立即返回，识别在后台线程串行跑
#   GET  /api/ocr/batch/<id>   -> 进度快照（percent / done / total / 当前文件）
#
# 作业只存在进程内存里（重启即丢）。OCR 结果本来就是「草稿」，落库的只有
# 训读结果，所以不做持久化；这也是 Night 11 串行不并行的延续。
# ---------------------------------------------------------------------------
_JOBS = {}
_JOBS_LOCK = threading.Lock()
_JOB_KEEP = 20          # 最多保留最近 20 个作业快照
_JOB_TTL_SEC = 3600     # 一小时前的作业，下一次创建时清掉


def _job_percent(job):
    """总进度百分比。

    只按「整张图完成数」算的话，单张图内部 30~50 秒 percent 一动不动
    （2 张图时前 47 秒全是 0%，然后一步跳到 50%）——实测就是这么难看。
    这里把当前这张图内部的行级进度折算进去：detect 占该图的 0~15%，
    recognize 占 15~100%。done 增加时 frac 归零，但 (done+1) 的跳幅
    始终大于丢失的 frac，所以整体仍然单调不减。
    """
    total = job["total"]
    if not total:
        return 0.0
    frac = 0.0
    if job["status"] == "running" and job["phase"]:
        pt = job["phase_total"]
        r = (job["phase_done"] / pt) if pt else 0.0
        if job["phase"] == "detect":
            frac = 0.15 * r
        elif job["phase"] == "recognize":
            frac = 0.15 + 0.85 * r
    return round(100.0 * (job["done"] + frac) / total, 1)


def _job_snapshot(job):
    """给 API 返回的作业视图（副本，避免调用方看到半更新的 dict）。"""
    with _JOBS_LOCK:
        return {
            "job_id": job["job_id"],
            "status": job["status"],            # queued|loading|running|done|error|cancelled
            "total": job["total"],
            "done": job["done"],
            "percent": _job_percent(job),
            "current_file": job["current_file"],
            "phase": job["phase"],              # 当前图片内部阶段：detect|recognize|""
            "phase_done": job["phase_done"],
            "phase_total": job["phase_total"],
            "elapsed_sec": round(time.time() - job["t0"], 1),
            "results": list(job["results"]),
            "error": job["error"],
            "disclaimer": DISCLAIMER,
        }


def _run_batch_job(job_id, files):
    """后台线程体：串行识别，边跑边更新 job 快照。"""
    with _JOBS_LOCK:
        job = _JOBS[job_id]
        job["status"] = "loading"
    try:
        if not is_available():
            with _JOBS_LOCK:
                job["status"] = "error"
                job["error"] = "OCR 运行目录缺失（ocr_runtime/），无法识别"
            return
        engine = get_engine()          # 首次可能 10~50 秒
        with _JOBS_LOCK:
            if job["status"] == "cancelled":
                return
            job["status"] = "running"

        for idx, (name, data) in enumerate(files):
            with _JOBS_LOCK:
                if job["status"] == "cancelled":
                    return
                job["current_file"] = name
                job["phase"] = ""
                job["phase_done"] = 0
                job["phase_total"] = 0

            if not data:
                item = {"file": name, "status": "empty"}
            else:
                def _cb(phase, d, t, _jid=job_id):
                    with _JOBS_LOCK:
                        j = _JOBS.get(_jid)
                        if j is None:
                            return
                        j["phase"] = phase
                        j["phase_done"] = d
                        j["phase_total"] = t

                try:
                    r = engine.recognize_bytes(data, progress_cb=_cb)
                    item = {
                        "file": name,
                        "hakubun": fix_kanji_confusions(r["text"]),
                        "status": "ok",
                        "line_count": r["line_count"],
                        "elapsed_sec": r["elapsed_sec"],
                    }
                except Exception as e:
                    logger.exception("batch ocr failed on %r", name)
                    item = {"file": name, "hakubun": "", "status": "ocr_error",
                            "note": "OCR 処理に失敗しました。画像を確認して再度お試しください。"}  # N192b

            with _JOBS_LOCK:
                job["results"].append(item)
                job["done"] = idx + 1
                job["phase"] = ""
                job["current_file"] = ""

        with _JOBS_LOCK:
            if job["status"] != "cancelled":     # 取消优先，别被收尾覆盖
                job["status"] = "done"
            job["elapsed_sec"] = round(time.time() - job["t0"], 1)
    except Exception as e:
        logger.exception("batch job %s crashed", job_id)
        with _JOBS_LOCK:
            job["status"] = "error"
            job["error"] = "OCR 処理に失敗しました。画像を確認して再度お試しください。"  # N192b: 内部例外はログのみ


@app.post("/api/ocr/batch/async")
async def ocr_batch_async(request: Request, files: list[UploadFile]):
    """D7: 提交批量 OCR 作业，立即返回 job_id；进度查 GET /api/ocr/batch/<id>。

    N162: 限制最多 20 张、单张 20MB。
    N168 P7: IP 限速 60 张/60s（按图片数权重记账），整请求拒绝 429，不建作业。
    N168 P8: 非图片文件 415，建作业前拒绝并点名文件。
    """
    auth.verify_csrf_and_origin(request)  # N192
    if not files:
        raise HTTPException(status_code=400, detail="files 为空")
    if len(files) > 20:
        raise HTTPException(status_code=400, detail="批量 OCR 最多 20 张图片")

    # N168 P7: IP 限速检查（拒绝的不记账；通过校验后才记账）
    client_ip = auth.get_client_ip(request)
    batch_key = f"ocr_batch_ip:{client_ip}"
    img_count = len(files)
    if auth.RATE_LIMITER.is_rate_limited(batch_key, max_attempts=60,
                                          window_seconds=60, weight=img_count):
        raise HTTPException(status_code=429, detail="批量 OCR 请求过于频繁，请稍后再试")

    payload = []
    for f in files:
        data = await f.read()
        if len(data) > 20 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="文件 %s 超过 20MB 限制" % (f.filename or ""))
        # N168 P8: 魔数校验——建作业前拒绝（415），点名文件
        if not _is_valid_image_magic(data):
            raise HTTPException(status_code=415,
                                detail="文件 %s 格式不受支持（仅 PNG/JPEG/WebP/GIF/BMP/TIFF）" % (f.filename or ""))
        payload.append((f.filename or "", data))

    # 全部校验通过后才记账（413/415 拒绝不计）
    auth.RATE_LIMITER.record_attempt(batch_key, weight=img_count)

    # N162: 记录创建者主体
    subject = auth.get_client_subject(request)
    owner_type, owner_id = (subject[0], subject[1]) if subject else (None, None)

    job_id = uuid.uuid4().hex[:12]
    job = {
        "job_id": job_id,
        "status": "queued",
        "total": len(payload),
        "done": 0,
        "current_file": "",
        "phase": "",
        "phase_done": 0,
        "phase_total": 0,
        "results": [],
        "error": "",
        "t0": time.time(),
        "owner_type": owner_type,
        "owner_id": owner_id,
    }
    with _JOBS_LOCK:
        # 顺手清理：超 TTL 的、或超出保留条数的旧作业
        now = time.time()
        for k in [k for k, v in _JOBS.items()
                  if v["status"] in ("done", "error", "cancelled")
                  and now - v["t0"] > _JOB_TTL_SEC]:
            _JOBS.pop(k, None)
        while len(_JOBS) >= _JOB_KEEP:
            oldest = min(_JOBS.values(), key=lambda v: v["t0"])
            _JOBS.pop(oldest["job_id"], None)
        _JOBS[job_id] = job

    threading.Thread(target=_run_batch_job, args=(job_id, payload),
                     name="ocr-batch-%s" % job_id, daemon=True).start()
    return {"job_id": job_id, "total": len(payload), "status": "queued"}


def _request_owner(request: Request):
    subject = auth.get_client_subject(request)
    return (subject[0], subject[1]) if subject else (None, None)


def _check_job_owner(job, request: Request):
    """Return 404 for missing ownership metadata or a non-owner.

    Keep existence and ownership indistinguishable to callers.
    """
    owner = (job.get("owner_type"), job.get("owner_id"))
    if owner != _request_owner(request):
        raise HTTPException(status_code=404, detail="job 不存在")


@app.get("/api/ocr/batch/{job_id}")
def ocr_batch_progress(job_id: str, request: Request):
    """D7: 查询批量 OCR 进度。完成前 done 单调递增；done==total 且 status=done 即结束。"""
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job 不存在")
    _check_job_owner(job, request)
    return _job_snapshot(job)


@app.post("/api/ocr/batch/{job_id}/cancel")
def ocr_batch_cancel(job_id: str, request: Request):
    """D7: 请求取消作业。当前这张图跑完后停止，已在跑的推理不打断。"""
    auth.verify_csrf_and_origin(request)  # N192
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="job 不存在")
        _check_job_owner(job, request)
        if job["status"] in ("done", "error", "quota_exceeded"):
            return {"job_id": job_id, "status": job["status"], "note": "已结束，无需取消"}
        job["status"] = "cancelled"
    return {"job_id": job_id, "status": "cancelled"}


# ---------------------------------------------------------------------------
# NIGHT153: 整本导入后端 API（NDL PID -> 异步任务）
# ---------------------------------------------------------------------------
class BookImportRequest(BaseModel):
    pid: str
    limit: Optional[int] = 0
    start: Optional[int] = 0


_BOOK_JOBS = {}
_BOOK_JOBS_LOCK = threading.Lock()
_BOOK_JOB_KEEP = 20
# N192: 整本导入防滥用——单作业页数上限（limit=0 全巻も同上限で打ち切り）、
# 全局并发上限、同一主体同时只许一个进行中作业、IP 限速。
_BOOK_IMPORT_MAX_PAGES = 100
_BOOK_JOB_SEMAPHORE = threading.BoundedSemaphore(2)
_BOOK_JOB_TTL_SEC = 3600


def _run_book_import_job(job_id: str):
    # N192: 并发信号量在端点 acquire、此处 finally release。
    try:
        _run_book_import_job_inner(job_id)
    finally:
        _BOOK_JOB_SEMAPHORE.release()


def _run_book_import_job_inner(job_id: str):
    with _BOOK_JOBS_LOCK:
        job = _BOOK_JOBS.get(job_id)
        if not job:
            return
        job["status"] = "running"

    pid = job["pid"]
    limit = job["limit"]
    start = job["start"]
    out_dir = os.path.join(ROOT, "eval/import_pid_%s" % pid)
    pages_dir = os.path.join(out_dir, "pages")

    try:
        import tools.import_pid as import_pid_tool

        manifest = import_pid_tool.fetch_manifest(pid)
        title = manifest.get("label", str(pid))
        with _BOOK_JOBS_LOCK:
            job["title"] = title

        img_urls = import_pid_tool.extract_image_urls(manifest)
        if start:
            img_urls = img_urls[start:]
        if limit:
            img_urls = img_urls[:limit]
        elif len(img_urls) > _BOOK_IMPORT_MAX_PAGES:
            # N192: limit=0（全巻）も上限で打ち切り、summary に明示。
            img_urls = img_urls[:_BOOK_IMPORT_MAX_PAGES]
            with _BOOK_JOBS_LOCK:
                job["truncated"] = True

        with _BOOK_JOBS_LOCK:
            job["total"] = len(img_urls)
            if job["status"] == "cancelled":
                return

        paths = import_pid_tool.download_pages(img_urls, pages_dir, start)

        ocr = get_engine()
        _load_engine()

        doc = ["# 批量导入：%s（NDL %s）" % (title, pid), ""]
        total_ocr = 0.0
        total_kun = 0.0
        n_ok = 0
        n_skip = 0

        for idx, path in enumerate(paths):
            page_num = start + idx + 1
            with _BOOK_JOBS_LOCK:
                if job["status"] == "cancelled":
                    return
                job["current_page"] = page_num

            with open(path, "rb") as f:
                data = f.read()

            t1 = time.time()
            try:
                r = ocr.recognize_bytes(data)
            except Exception as e:
                n_skip += 1
                logger.exception("book import ocr failed p%d", page_num)  # N192b
                doc += ["## p%03d" % page_num, "", "(OCR 処理に失敗しました。)", ""]
                page_info = {
                    "page": page_num,
                    "status": "ocr_error",
                    "line_count": 0,
                    "hakubun": "",
                    "kaeriten_text": "",
                    "kakikudashi": "",
                    "error": "OCR 処理に失敗しました。",  # N192b
                }
                with _BOOK_JOBS_LOCK:
                    job["pages"].append(page_info)
                    job["done"] = idx + 1
                continue

            ocr_sec = time.time() - t1
            total_ocr += ocr_sec
            hakubun = r["text"]

            effective_chars = count_effective_chars(hakubun)
            if effective_chars == 0:
                n_skip += 1
                page_info = {
                    "page": page_num,
                    "status": "empty",
                    "line_count": r["line_count"],
                    "hakubun": hakubun,
                    "kaeriten_text": "",
                    "kakikudashi": "",
                }
                with _BOOK_JOBS_LOCK:
                    job["pages"].append(page_info)
                    job["done"] = idx + 1
                continue

            owner_type, owner_id = job["owner_type"], job["owner_id"]
            event_key, q_limit, q_used, q_reset = db.reserve_quota(
                owner_type, owner_id, effective_chars)
            if event_key is None:
                with _BOOK_JOBS_LOCK:
                    job["status"] = "quota_exceeded"
                    job["quota_exceeded"] = {
                        "limit": q_limit, "used": q_used,
                        "requested": effective_chars, "reset_at": q_reset,
                        "page": page_num,
                    }
                    job["error"] = "每日训读额度不足，已保留此前完成的页面"
                break

            t2 = time.time()
            try:
                kaeriten, _raw, kakikudashi = _kundoku_result_for(
                    hakubun, merge=True, ortho=True, use_cache=True
                )
            except Exception:
                db.release_quota(event_key)
                raise
            db.commit_quota(event_key)
            kun_sec = time.time() - t2
            total_kun += kun_sec
            n_ok += 1

            doc += [
                "## p%03d" % page_num,
                "",
                "**白文**",
                "", "```", hakubun, "```", "",
                "**書き下し文（merge+ortho）**",
                "", "```", kakikudashi, "```", "",
            ]
            page_info = {
                "page": page_num,
                "status": "ok",
                "line_count": r["line_count"],
                "hakubun": hakubun,
                "kaeriten_text": kaeriten,
                "kakikudashi": kakikudashi,
            }
            with _BOOK_JOBS_LOCK:
                job["pages"].append(page_info)
                job["done"] = idx + 1

        doc += ["---", "", "耗时：OCR %.1fs / 训读 %.1fs；成功 %d 页，跳过/失败 %d 页（共 %d 页）"
                % (total_ocr, total_kun, n_ok, n_skip, len(paths)), ""]
        import_pid_tool.write_book_md(doc, out_dir)

        with _BOOK_JOBS_LOCK:
            if job["status"] not in ("cancelled", "quota_exceeded"):
                job["status"] = "done"
            job["summary"] = {
                "ok": n_ok,
                "skip": n_skip,
                "total": len(paths),
                "ocr_sec": round(total_ocr, 1),
                "kun_sec": round(total_kun, 1),
            }
    except Exception as e:
        logger.exception("book import job %s failed", job_id)
        with _BOOK_JOBS_LOCK:
            job["status"] = "error"
            job["error"] = "取り込み処理に失敗しました。時間をおいて再度お試しください。"  # N192b


@app.post("/api/books/import", status_code=202)
def book_import(req: BookImportRequest, request: Request):
    auth.verify_csrf_and_origin(request)  # N192
    pid = (req.pid or "").strip()
    if not pid or not pid.isdigit():
        raise HTTPException(status_code=400, detail="PID は数字のみで入力してください")
    if req.limit is None or req.limit < 0:
        raise HTTPException(status_code=400, detail="limit 必须是非负整数")
    if req.limit > _BOOK_IMPORT_MAX_PAGES:  # N192
        raise HTTPException(
            status_code=400,
            detail="limit は最大 %d ページまでです（分割して取り込んでください）"
                   % _BOOK_IMPORT_MAX_PAGES)
    if req.start is None or req.start < 0:
        raise HTTPException(status_code=400, detail="start 必须是非负整数")

    # N162: 记录创建者主体
    subject = auth.get_client_subject(request)
    owner_type, owner_id = (subject[0], subject[1]) if subject else (None, None)

    # N192: IP 限速 3 件/時（整本导入是重作业，匿名滥用面最大）
    client_ip = auth.get_client_ip(request)
    import_key = f"book_import_ip:{client_ip}"
    if auth.RATE_LIMITER.is_rate_limited(import_key, max_attempts=3, window_seconds=3600):
        raise HTTPException(status_code=429, detail="取り込みリクエストが多すぎます。時間をおいて再度お試しください。")
    # N192: 同一主体同时只许一个进行中作业 + 全局并发上限
    with _BOOK_JOBS_LOCK:
        for v in _BOOK_JOBS.values():
            if (v.get("owner_type"), v.get("owner_id")) == (owner_type, owner_id) \
                    and v["status"] in ("queued", "running"):
                raise HTTPException(
                    status_code=429,
                    detail="進行中の取り込みジョブがあります。完了後に再度お試しください。")
    if not _BOOK_JOB_SEMAPHORE.acquire(blocking=False):
        raise HTTPException(
            status_code=429,
            detail="取り込みジョブが混み合っています。時間をおいて再度お試しください。")
    auth.RATE_LIMITER.record_attempt(import_key)

    job_id = uuid.uuid4().hex[:12]
    job = {
        "job_id": job_id,
        "pid": pid,
        "limit": req.limit,
        "start": req.start,
        "status": "queued",
        "total": 0,
        "done": 0,
        "current_page": 0,
        "pages": [],
        "error": "",
        "title": "",
        "t0": time.time(),
        "summary": None,
        "owner_type": owner_type,
        "owner_id": owner_id,
        "quota_exceeded": False,
    }

    with _BOOK_JOBS_LOCK:
        now = time.time()
        for k in [k for k, v in _BOOK_JOBS.items()
                  if v["status"] in ("done", "error", "cancelled")
                  and now - v["t0"] > _BOOK_JOB_TTL_SEC]:
            _BOOK_JOBS.pop(k, None)
        while len(_BOOK_JOBS) >= _BOOK_JOB_KEEP:
            oldest = min(_BOOK_JOBS.values(), key=lambda v: v["t0"])
            _BOOK_JOBS.pop(oldest["job_id"], None)
        _BOOK_JOBS[job_id] = job

    threading.Thread(target=_run_book_import_job, args=(job_id,),
                     name="book-import-%s" % job_id, daemon=True).start()
    return {"job_id": job_id}


@app.get("/api/books/import/{job_id}")
def book_import_progress(job_id: str, request: Request):
    with _BOOK_JOBS_LOCK:
        job = _BOOK_JOBS.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job 不存在")
    _check_job_owner(job, request)
    percent = round(100.0 * job["done"] / job["total"], 1) if job["total"] > 0 else 0.0
    pages_progress = [
        {"page": p["page"], "status": p["status"], "line_count": p["line_count"]}
        for p in job["pages"]
    ]
    return {
        "status": job["status"],
        "total": job["total"],
        "done": job["done"],
        "percent": percent,
        "current_page": job["current_page"],
        "pages": pages_progress,
        "error": job["error"],
    }


@app.get("/api/books/import/{job_id}/result")
def book_import_result(job_id: str, request: Request):
    with _BOOK_JOBS_LOCK:
        job = _BOOK_JOBS.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job 不存在")
    _check_job_owner(job, request)

    result_pages = [
        {
            "page": p["page"],
            "hakubun": p.get("hakubun", ""),
            "kaeriten_text": p.get("kaeriten_text", ""),
            "kakikudashi": p.get("kakikudashi", ""),
        }
        for p in job["pages"]
    ]
    summary = job["summary"] or {
        "ok": sum(1 for p in job["pages"] if p["status"] == "ok"),
        "skip": sum(1 for p in job["pages"] if p["status"] != "ok"),
        "total": job["total"],
        "ocr_sec": 0.0,
        "kun_sec": 0.0,
    }
    return {
        "title": job["title"],
        "pid": job["pid"],
        "pages": result_pages,
        "summary": summary,
    }


@app.post("/api/books/import/{job_id}/cancel")
def book_import_cancel(job_id: str, request: Request):
    auth.verify_csrf_and_origin(request)  # N192
    with _BOOK_JOBS_LOCK:
        job = _BOOK_JOBS.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="job 不存在")
        _check_job_owner(job, request)
        if job["status"] in ("done", "error", "quota_exceeded"):
            return {"job_id": job_id, "status": job["status"], "note": "已结束，无需取消"}
        job["status"] = "cancelled"
    return {"job_id": job_id, "status": "cancelled"}


@app.post("/api/ocr")
async def ocr(file: UploadFile, request: Request = None):
    """图片 -> 白文。Night 2 接通 NDL 古典籍 OCR-Lite（进程内，首调用加载模型约 10~30 秒）。

    N162: 增加上传大小限制（20MB）和 IP 请求频率限制。
    """
    # N162: 频率限制（每 IP 每分钟最多 10 次 OCR 请求）
    if request:
        auth.verify_csrf_and_origin(request)  # N192
        client_ip = auth.get_client_ip(request)
        if client_ip:
            rate_key = f"ocr_ip:{client_ip}"
            if auth.RATE_LIMITER.is_rate_limited(rate_key, max_attempts=10, window_seconds=60):
                raise HTTPException(status_code=429, detail="OCR 请求过于频繁，请稍后再试")
            auth.RATE_LIMITER.record_attempt(rate_key)

    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="上传内容为空")
    # N162: 单文件大小限制 20MB
    if len(data) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="上传文件过大（限制 20MB）")
    # N168 P8: 魔数校验——非图片 415（按文件头，不看扩展名/MIME）
    if not _is_valid_image_magic(data):
        raise HTTPException(status_code=415,
                            detail="文件格式不受支持（仅 PNG/JPEG/WebP/GIF/BMP/TIFF）")
    if not is_available():
        return {
            "hakubun": "",
            "status": "not_implemented_yet",
            "note": "OCR 运行目录缺失：请按 backend/ocr_engine.py 头部注释解压 app.zip 到 ocr_runtime/。",
        }
    try:
        engine = await run_in_threadpool(get_engine)
        result = await run_in_threadpool(engine.recognize_bytes, data)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("ocr failed")
        return {"hakubun": "", "status": "ocr_error", "note": "OCR 処理に失敗しました。画像を確認して再度お試しください。"}  # N192b
    return {
        "hakubun": postprocess_line(result["text"]),
        "status": "ok",
        "line_count": result["line_count"],
        "elapsed_sec": result["elapsed_sec"],
        "note": "NDL 古典籍 OCR-Lite（ndl-lab/ndlkotenocr-lite, CC BY 4.0）。白文可修改，请以原文为准。",
        "disclaimer": DISCLAIMER,
    }


# ---------------------------------------------------------------------------
# D6: 桌面壳模式——后端顺便把构建好的前端一起发出去。
#
# 为什么不是让 Tauri 直接加载 dist/ 再跨域调 127.0.0.1:8000：
#   那样每个请求都要 CORS 预检，还要在 CSP 里开白名单；而且端口是动态的。
# 改成后端托管后，页面与 API 同源（都是 http://127.0.0.1:<port>），
# 前端一行 CORS 配置都不用改。
#
# 只在 KANBUN_SERVE_WEB=1 或 sidecar 模式（KANBUN_SIDECAR=1）下挂载，
# 检测到 frontend/dist 才挂；开发时用 vite 代理，行为完全不变。
# ---------------------------------------------------------------------------
def _mount_web():
    global _WEB_DIST, _WEB_INDEX
    from fastapi.staticfiles import StaticFiles
    from fastapi.responses import FileResponse

    root = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    dist = os.path.join(root, "frontend_dist")
    if not os.path.isdir(dist):
        dist = os.path.join(root, "frontend", "dist")
    if not os.path.isdir(dist):
        logger.info("web: dist 不存在，仅提供 API（%s）", root)
        return False

    index = os.path.join(dist, "index.html")
    if not os.path.isfile(index):
        logger.info("web: %s 下没有 index.html，跳过", dist)
        return False

    _WEB_DIST = dist
    _WEB_INDEX = index

    app.mount("/assets", StaticFiles(directory=os.path.join(dist, "assets")), name="assets")

    # / 由前面注册的 root() 按 _WEB_DIST 分流，这里不再重复注册。

    # 单页应用：未命中的非 API 路径一律回 index.html（现在只有一屏，但便宜）
    @app.get("/{full_path:path}", include_in_schema=False)
    def _spa(full_path: str):
        if full_path.startswith("api/") or full_path in ("health", "docs", "openapi.json"):
            raise HTTPException(status_code=404, detail="Not Found")
        candidate = os.path.join(dist, full_path)
        if os.path.isfile(candidate):
            return FileResponse(candidate)
        return FileResponse(index)

    logger.info("web: 已挂载 %s", dist)
    return True


if os.environ.get("KANBUN_SERVE_WEB", "").strip() in ("1", "true", "yes", "on") \
        or os.environ.get("KANBUN_SIDECAR", "") == "1":
    _mount_web()