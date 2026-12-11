# -*- coding: utf-8 -*-
"""n166_debt1_scan.py — N166 工程债调查①「N84 夹注残渣现状」只读扫描（可复跑）。

用法（仓库根）：
    PYTHONPATH=. python eval/n166_debt1_scan.py            # 全量（含引擎实跑，样本 ≤ 数十条）
    PYTHONPATH=. python eval/n166_debt1_scan.py --no-engine  # 只扫数据、不加载引擎

输出：eval/n166_debt1_scan_out.txt（UTF-8）。控制台只 print ASCII。

只读保证：
  * 只新建本脚本自己的输出文件；不写任何已有文件。
  * import backend.* 之前把 KANBUN_DB 指到系统临时目录，并 pop 掉 6 个 KANBUN_LLM_* 变量（离线）。
  * 不加载 OCR 模型；git 只用 ls-files / rev-parse。
"""
import datetime
import glob
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EV = os.path.join(ROOT, "eval")
OUT = os.path.join(EV, "n166_debt1_scan_out.txt")
NO_ENGINE = "--no-engine" in sys.argv
MAX_SAMPLES = 12          # 每个数据源每类模式的抽样上限
MAX_ENGINE_BOOK = 10      # book.md 残渣行进引擎实跑的上限

# ---------------------------------------------------------------------------
# 判定标准（全部写在明面上；与 backend/main.py:199 的 RUBY_SPAN_RE 同式）
#   输入侧（白文）：
#     P1 ruby_hira      （…）内含平假名（ぁ-ゖ）或 ー        ＝ 项目已覆盖形态（N84/N116 口径）
#     P2 kata_only      （…）内含假名但无平假名/ー（片假名）＝ RUBY_SPAN_RE 不覆盖
#     P3 nokana         （…）内无假名（注记/编号/校勘字）    ＝ 不剥、原样进引擎
#     P4 empty          （）空括号（P3 的子集）
#     P5 dangling_close ）多于（（rongo「N）」编号等，另计 P5n 纯数字编号）
#     P6 dangling_open  （多于）
#     P7 nested         括号嵌套 / 不配对（正则（[^（）]*（）或（）[^（）]*））
#     P8 ascii_kana     ASCII (…) 内含假名
#     P9 other_brackets 【…】〔…〕［…］（其它注记型括号，仅信息量）
#   输出侧（書き下し文 got）：
#     O1 ruby_in_got    got 内含 P1 形态 span（＝ night98_audit B9 判定式）
#     O2 fw_span_in_got got 内含任意全角 （…）span
#     O3 paren_char     got 内全角括号字符总数（（））
#     O4 ascii_paren    got 内 ASCII 括号字符总数 (())
#   路由（按 /api/kundoku 现行逻辑推演，用项目自己的函数）：
#     engine-strip / engine-pass / kana-echo / kana-rerun / no_tail
# ---------------------------------------------------------------------------
FW_SPAN = re.compile(r"（[^（）]*）")
RUBY = re.compile(r"（[^（）]*[ぁ-ゖー][^（）]*）")
KANA = re.compile(r"[\u3041-\u30ff]")
NESTED = re.compile(r"（[^（）]*（|）[^（）]*）")
ASCII_KANA = re.compile(r"\([^()]*[\u3041-\u30ff][^()]*\)")
NUM_CLOSE = re.compile(r"[0-9０-９]+）")
OTHER_NOTE = re.compile(r"【[^【】]*】|〔[^〔〕]*〕|［[^［］]*］")
PAT_ORDER = ["P1_ruby_hira", "P2_kata_only", "P3_nokana", "P4_empty", "P5_dangling_close",
             "P5n_num_close", "P6_dangling_open", "P7_nested", "P8_ascii_kana", "P9_other_brackets"]
OUT_ORDER = ["O1_ruby_in_got", "O2_fw_span_in_got", "O3_paren_char", "O4_ascii_paren"]


def line_patterns(t):
    spans = FW_SPAN.findall(t)
    ruby = RUBY.findall(t)
    kana_spans = [s for s in spans if KANA.search(s)]
    no, nc = t.count("（"), t.count("）")
    return {
        "P1_ruby_hira": len(ruby),
        "P2_kata_only": len(kana_spans) - len(ruby),
        "P3_nokana": len(spans) - len(kana_spans),
        "P4_empty": t.count("（）"),
        "P5_dangling_close": (nc - no) if nc > no else 0,
        "P5n_num_close": len(NUM_CLOSE.findall(t)),
        "P6_dangling_open": (no - nc) if no > nc else 0,
        "P7_nested": len(NESTED.findall(t)),
        "P8_ascii_kana": len(ASCII_KANA.findall(t)),
        "P9_other_brackets": len(OTHER_NOTE.findall(t)),
    }


def line_output_patterns(got):
    return {
        "O1_ruby_in_got": len(RUBY.findall(got)),
        "O2_fw_span_in_got": len(FW_SPAN.findall(got)),
        "O3_paren_char": got.count("（") + got.count("）"),
        "O4_ascii_paren": got.count("(") + got.count(")"),
    }


def paren_class(t):
    """含全角括号的行 → 互斥归类（A..E）；不含括号返回 ''。"""
    if "（" not in t and "）" not in t:
        return ""
    p = line_patterns(t)
    if p["P1_ruby_hira"]:
        return "A_ruby_hira"
    if p["P2_kata_only"]:
        return "B_kata_only"
    if p["P3_nokana"] > p["P4_empty"]:
        return "C_nokana_span"
    if p["P4_empty"]:
        return "D_empty_paren"
    return "E_dangling_only"


def clip(s, n=110):
    s = (s or "").replace("\n", "\\n")
    return s if len(s) <= n else s[:n] + "…(len=%d)" % len(s)


# ---------------------------------------------------------------------------
# 环境隔离（必须在 import backend 之前）
_TMP_DB = os.path.join(tempfile.gettempdir(), "n166_debt1_kanbun_%d.db" % os.getpid())
os.environ["KANBUN_DB"] = _TMP_DB
_POPPED = []
for _k in ("KANBUN_LLM_API_KEY", "KANBUN_LLM_BASE_URL", "KANBUN_LLM_MODEL",
           "KANBUN_LLM_FALLBACK_BASE_URL", "KANBUN_LLM_FALLBACK_MODEL",
           "KANBUN_LLM_FALLBACK_API_KEY"):
    if _k in os.environ:
        os.environ.pop(_k)
        _POPPED.append(_k)
LLM_LEFT = [k for k in os.environ if k.startswith("KANBUN_LLM_")]

sys.path.insert(0, ROOT)
_BACKEND_OK = True
try:
    from backend.main import (  # noqa: E402
        RUBY_SPAN_RE, detect_text_type, has_ruby_annotation, strip_annotation,
        _ruby_tail_kanbun, _RUBY_TAIL_ECHO_MAX)
except Exception as e:  # pragma: no cover
    _BACKEND_OK = False
    print("WARN backend import failed: %r (fallback to local copies)" % (e,))
    RUBY_SPAN_RE = RUBY
    _RUBY_TAIL_ECHO_MAX = 8
    _JUNK = re.compile(r"^[ぁ-ゖー　\s、。，．・「」『』（）！？―ー]*")

    def detect_text_type(text, _th=0.3):
        chars = [c for c in text if not c.isspace() and c not in "、。，．・「」『』（）！？―ー"]
        if not chars:
            return "kanbun"
        kana = sum(1 for c in chars if "\u3041" <= c <= "\u309f" or "\u30a0" <= c <= "\u30ff")
        return "kana" if (kana / len(chars)) > _th else "kanbun"

    def has_ruby_annotation(text):
        return bool(RUBY_SPAN_RE.search(text))

    def strip_annotation(text):
        return RUBY_SPAN_RE.sub("", text)

    def _ruby_tail_kanbun(text):
        if "（" not in text or "）" not in text:
            return ""
        if not any("\u3041" <= c <= "\u30ff" for span in re.findall(r"（([^）]*)）", text) for c in span):
            return ""
        tail = _JUNK.sub("", text.rsplit("）", 1)[1])
        if not tail or any("\u3041" <= c <= "\u309f" or "\u30a0" <= c <= "\u30ff" for c in tail):
            return ""
        return tail


def endpoint_route(hb):
    """/api/kundoku（backend/main.py:445-538）现行路由推演。"""
    if detect_text_type(hb) == "kana":
        tail = _ruby_tail_kanbun(hb)
        if not tail:
            return "no_tail"
        return "kana-rerun" if len(tail) > _RUBY_TAIL_ECHO_MAX else "kana-echo"
    return "engine-strip" if has_ruby_annotation(hb) else "engine-pass"


def git_tracked():
    try:
        out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True,
                             encoding="utf-8").stdout
        return set(out.splitlines())
    except Exception:
        return set()


def json_id_lineno(path):
    m = {}
    try:
        with open(path, encoding="utf-8") as f:
            for i, ln in enumerate(f, 1):
                mm = re.search(r'"id":\s*"([^"]+)"', ln)
                if mm and mm.group(1) not in m:
                    m[mm.group(1)] = i
    except Exception:
        pass
    return m


def new_stat():
    return {"lines": 0, "paren_lines": 0, "cls": {}, "pat_lines": {}, "pat_hits": {},
            "route": {}, "out_lines": {}, "out_hits": {}}


def acc(st, hb, got=None):
    st["lines"] += 1
    p = line_patterns(hb)
    cls = paren_class(hb)
    if cls:
        st["paren_lines"] += 1
        st["cls"][cls] = st["cls"].get(cls, 0) + 1
        r = endpoint_route(hb)
        st["route"][r] = st["route"].get(r, 0) + 1
    for k in PAT_ORDER:
        if p[k]:
            st["pat_lines"][k] = st["pat_lines"].get(k, 0) + 1
            st["pat_hits"][k] = st["pat_hits"].get(k, 0) + p[k]
    if got is not None:
        q = line_output_patterns(got)
        for k in OUT_ORDER:
            if q[k]:
                st["out_lines"][k] = st["out_lines"].get(k, 0) + 1
                st["out_hits"][k] = st["out_hits"].get(k, 0) + q[k]


def fmt_stat(st):
    return ("lines=%d paren_lines=%d cls=%s | pat_lines=%s | pat_hits=%s | route=%s | out_lines=%s | out_hits=%s"
            % (st["lines"], st["paren_lines"], json.dumps(st["cls"], ensure_ascii=False),
               json.dumps(st["pat_lines"], ensure_ascii=False),
               json.dumps(st["pat_hits"], ensure_ascii=False),
               json.dumps(st["route"], ensure_ascii=False),
               json.dumps(st["out_lines"], ensure_ascii=False),
               json.dumps(st["out_hits"], ensure_ascii=False)))


def parse_book_md(path):
    """book.md → [(page, lineno, hakubun_line, kk_line_or_None)]；行号＝白文行物理行号。"""
    with open(path, encoding="utf-8") as f:
        ls = f.read().split("\n")
    # 对齐口径：use_cache=True 时引擎跳过空行逐行出力（main.py:389-393）→ 第 j 个非空白文文行 ↔ 第 j 个書き下し文行
    rows, page = [], "?"
    cur = None       # {"page","hb":[],"hb_start":int,"kk":list|None}；白文块闭合时建、書き下し文块闭合时对齐出栈
    hb, kk = [], []
    hb_start = 0
    state = None

    def emit():
        nonlocal cur
        if cur is None:
            return
        k = cur["kk"] or []
        j = 0
        for i, h in enumerate(cur["hb"]):
            if h.strip():
                rows.append((cur["page"], cur["hb_start"] + i, h, k[j] if j < len(k) else None))
                j += 1
        cur = None

    for i, ln in enumerate(ls, 1):
        s = ln.strip()
        if s.startswith("## "):
            emit()
            page, state = s[3:].strip()[:40], None
            continue
        if s == "**白文**":
            emit()
            state = "hb"
            continue
        if s.startswith("**書き下し文"):
            state = "kk"
            continue
        if s.startswith("```"):
            if state == "hb":
                state, hb_start, hb, kk = "in_hb", i + 1, [], None
            elif state == "kk":
                state, kk = "in_kk", []
            elif state == "in_hb":
                cur = {"page": page, "hb": hb, "hb_start": hb_start, "kk": None}
                state = "after_hb"
            elif state == "in_kk":
                if cur is not None:
                    cur["kk"] = kk
                emit()
                state = "done"
            continue
        if state == "in_hb":
            hb.append(ln)
        elif state == "in_kk":
            kk.append(ln)
    emit()
    return rows, len(ls)


def main():
    L = []
    P = L.append
    t_start = datetime.datetime.now()
    P("N166 debt1 scan (N84 夹注残渣现状) — generated %s" % t_start.strftime("%Y-%m-%d %H:%M:%S"))
    try:
        head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True).stdout.strip()
    except Exception:
        head = "?"
    P("git HEAD=%s | KANBUN_DB=%s | popped KANBUN_LLM_*: %s | KANBUN_LLM_* left: %s | backend import ok=%s | no_engine=%s"
      % (head, _TMP_DB, _POPPED, LLM_LEFT, _BACKEND_OK, NO_ENGINE))
    P("RUBY_SPAN_RE used (backend) = %s" % (RUBY_SPAN_RE.pattern if _BACKEND_OK else "(local copy) " + RUBY.pattern))
    P("")
    P("判定标准：P1 ruby_hira=（…）含平假名/ー〔项目口径〕; P2 kata_only=（…）仅片假名; P3 nokana=（…）无假名; "
      "P4 empty=（）; P5 dangling_close=）多于（; P5n=纯数字）; P6 dangling_open; P7 nested; P8 ascii_kana=(…)含假名; "
      "P9 other_brackets=【】〔〕［］")
    P("输出侧：O1 got 含 P1 span（B9 式）; O2 got 含任意全角（…）; O3 got 全角括号字符数; O4 got ASCII 括号字符数")
    P("行归类（互斥）：A_ruby_hira / B_kata_only / C_nokana_span / D_empty_paren / E_dangling_only")
    P("路由推演（/api/kundoku 现行）：engine-strip / engine-pass / kana-echo / kana-rerun / no_tail；"
      "整本导入路径（backend/main.py:1354）不判路由、直接进引擎")
    tracked = git_tracked()

    # ------------------------------ S1: JSON ------------------------------
    P("")
    P("=" * 100)
    P("S1  评测集 JSON（golden_*.json 与 night1xx_results_*.json；* 稀 =未跟踪）")
    json_files = sorted(set(glob.glob(os.path.join(EV, "golden_*.json")) +
                            glob.glob(os.path.join(EV, "night122_results_*.json"))))
    samples = {}       # (source, cls) -> [ (loc, hb, got) ]
    got_paren_rows = []  # got 含任意括号的行
    golden8165 = []
    for path in json_files:
        base = os.path.basename(path)
        rel = "eval/" + base
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            P("[skip] %s load error %r" % (rel, e))
            continue
        rows = data if isinstance(data, list) else data.get("results")
        if not rows or not isinstance(rows[0], dict) or "hakubun" not in rows[0]:
            P("[skip] %s (no hakubun rows)" % rel)
            continue
        has_got = "udkundoku_kakikudashi" in rows[0]
        st = new_stat()
        idl = json_id_lineno(path)
        for idx, r in enumerate(rows):
            hb = r.get("hakubun") or ""
            got = r.get("udkundoku_kakikudashi") if has_got else None
            acc(st, hb, got)
            cls = paren_class(hb)
            loc = "%s%s:%d (id=%s)" % (rel, "" if rel in tracked else "*", idl.get(r.get("id"), 1), r.get("id"))
            if cls:
                samples.setdefault((base, cls), []).append((loc, hb, got, endpoint_route(hb)))
                if base == "golden_8165.json":
                    golden8165.append((r.get("id"), hb, endpoint_route(hb), cls))
            if got is not None and ("（" in got or "）" in got or "(" in got or ")" in got):
                got_paren_rows.append((loc, cls or "-", endpoint_route(hb), hb, got))
        P("--- %s%s  %s" % (rel, "" if rel in tracked else "  [UNTRACKED]", fmt_stat(st)))
    P("")
    P("S1.1 模式抽样（每源每类 ≤ %d 行；格式：位置 | 路由 | 白文片段 | got 片段〔如有〕）" % MAX_SAMPLES)
    for (base, cls), lst in sorted(samples.items()):
        P("  [%s] %s  n=%d" % (base, cls, len(lst)))
        for loc, hb, got, route in lst[:MAX_SAMPLES]:
            P("     %s | %s | %s" % (loc, route, clip(hb)))
            if got is not None:
                P("        got: %s" % clip(got))
    P("")
    P("S1.2 got（書き下し文输出）含任意括号的行：共 %d 行" % len(got_paren_rows))
    by = {}
    for loc, cls, route, hb, got in got_paren_rows:
        by.setdefault((cls, route), []).append((loc, hb, got))
    for (cls, route), lst in sorted(by.items()):
        P("  [cls=%s route=%s] n=%d" % (cls, route, len(lst)))
        for loc, hb, got in lst[:MAX_SAMPLES]:
            P("     %s" % loc)
            P("        in : %s" % clip(hb))
            P("        got: %s" % clip(got))
    P("")
    P("S1.3 golden_8165 含括号行的路由分布：")
    rt = {}
    for rid, hb, route, cls in golden8165:
        rt[route] = rt.get(route, 0) + 1
    P("  %s" % json.dumps(rt, ensure_ascii=False))

    # ------------------------------ S2: book.md ------------------------------
    P("")
    P("=" * 100)
    P("S2  整本导入 OCR 文本 eval/**/book.md（白文行＝「**白文**」代码块；got 行＝对齐的「書き下し文」代码块行）")
    books = sorted(glob.glob(os.path.join(EV, "**", "book.md"), recursive=True))
    book_samples = {}   # (rel, cls) -> [...]
    book_ascii = {}     # rel -> [(loc, hb, got)]  白文含 ASCII 括号但无全角括号的行
    book_got_only = []
    book_paren_rows = []
    book_total = {"files": 0, "tracked": 0, "hakubun_lines": 0, "kk_lines": 0, "align_mismatch": 0,
                  "kana_lines_import_bypass": 0}
    tot_tr, tot_un = new_stat(), new_stat()
    for b in books:
        rel = os.path.relpath(b, ROOT).replace(os.sep, "/")
        rows, nlines = parse_book_md(b)
        is_tr = rel in tracked
        st = new_stat()
        nkk = sum(1 for r in rows if r[3] is not None)
        n_kana = 0
        for page, ln, hb, kk in rows:
            got = kk if (kk is not None and kk.strip()) else None
            acc(st, hb, got)
            if kk is not None and not kk.strip():
                book_total["align_mismatch"] += 1
            if detect_text_type(hb) == "kana":
                book_total["kana_lines_import_bypass"] += 1
                n_kana += 1
            cls = paren_class(hb)
            loc = "%s%s:%d (page=%s)" % (rel, "" if is_tr else "*", ln, page)
            if cls:
                book_samples.setdefault((rel, cls), []).append((loc, hb, got))
                book_paren_rows.append((loc, hb, got, cls))
            if not cls and ("(" in hb or ")" in hb):
                book_ascii.setdefault(rel, []).append((loc, hb, got))
            if got is not None and ("（" in got or "）" in got or "(" in got or ")" in got):
                book_got_only.append((loc, cls or "-", hb, got))
        book_total["files"] += 1
        book_total["tracked"] += 1 if is_tr else 0
        book_total["hakubun_lines"] += len(rows)
        book_total["kk_lines"] += nkk
        (tot_tr if is_tr else tot_un)["lines"] += st["lines"]
        for k in ("paren_lines",):
            (tot_tr if is_tr else tot_un)[k] += st[k]
        for d in ("cls", "pat_lines", "pat_hits", "route", "out_lines", "out_hits"):
            for k, v in st[d].items():
                (tot_tr if is_tr else tot_un)[d][k] = (tot_tr if is_tr else tot_un)[d].get(k, 0) + v
        P("--- %s%s  file_lines=%d  kana_lines(启发式)=%d/%d  %s"
          % (rel, "" if is_tr else "  [UNTRACKED]", nlines, n_kana, len(rows), fmt_stat(st)))
    P("--- TOTAL tracked   %s" % fmt_stat(tot_tr))
    P("--- TOTAL untracked %s" % fmt_stat(tot_un))
    P("--- book totals: %s" % json.dumps(book_total, ensure_ascii=False))
    P("    kana_lines_import_bypass＝detect_text_type(hakubun 行)=='kana' 的白文行数（启发式代理：这些行在 /api/kundoku "
      "会被分流到 kana 分支，而整本导入 main.py:1354 直接进引擎；是否真为夹注未核实）")
    P("")
    P("S2.1 book.md 白文含括号行抽样（每文件每类 ≤ %d）" % MAX_SAMPLES)
    for (rel, cls), lst in sorted(book_samples.items()):
        P("  [%s] %s  n=%d" % (rel, cls, len(lst)))
        for loc, hb, got in lst[:MAX_SAMPLES]:
            P("     %s | %s" % (loc, clip(hb)))
            if got is not None:
                P("        got: %s" % clip(got))
    P("")
    P("S2.1b book.md 白文含 ASCII 括号（无全角括号）的行抽样（每文件 ≤ %d）" % MAX_SAMPLES)
    for rel, lst in sorted(book_ascii.items()):
        P("  [%s] n=%d" % (rel, len(lst)))
        for loc, hb, got in lst[:MAX_SAMPLES]:
            P("     %s | %s" % (loc, clip(hb)))
            if got is not None:
                P("        got: %s" % clip(got))
    P("")
    P("S2.2 book.md 書き下し文块内含任意括号的行：共 %d 行（白文无括号而 got 有括号的单列）" % len(book_got_only))
    n_got_only_hb_clean = 0
    shown = 0
    for loc, cls, hb, got in book_got_only:
        if not ("（" in hb or "）" in hb or "(" in hb or ")" in hb):
            n_got_only_hb_clean += 1
    P("  其中白文无括号、仅 got 有括号：%d 行" % n_got_only_hb_clean)
    for loc, cls, hb, got in book_got_only:
        if shown >= MAX_SAMPLES * 3:
            break
        shown += 1
        P("     %s | hb_cls=%s" % (loc, cls))
        P("        in : %s" % clip(hb))
        P("        got: %s" % clip(got))

    # ------------------------------ S3: 引擎实跑 ------------------------------
    P("")
    P("=" * 100)
    if NO_ENGINE:
        P("S3  引擎实跑：跳过（--no-engine）")
    else:
        P("S3  引擎实跑（项目自己的 udkundoku 引擎；两条路径）")
        P("    路径①整本导入旁路＝_kundoku_result_for(text, merge=True, ortho=True, use_cache=True)（backend/main.py:1354 同式，"
          "不判 detect_text_type、不剥夹注）")
        P("    路径②/api/kundoku＝TestClient 完整链（backend/main.py:422-601：detect_text_type→N84/N116→引擎→响应层）")
        t0 = datetime.datetime.now()
        from backend import main as bm
        from fastapi.testclient import TestClient
        seg = {}
        quota_used = 0
        n_path1 = 0
        with TestClient(bm.app) as client:
            t_load = (datetime.datetime.now() - t0).total_seconds()
            P("    引擎加载（lifespan 启动）耗时 %.1fs" % t_load)
            endpoint_rows = []
            pending = []   # (tag, 原文, request_id, 端点输出是否含括号)

            def run_pair(tag, text, record=None):
                nonlocal quota_used, n_path1
                # 路径①
                try:
                    _k, _r, kk_imp = bm._kundoku_result_for(text, merge=True, ortho=True, use_cache=True, seg=seg)
                    imp_err = ""
                    n_path1 += 1
                except Exception as e:
                    kk_imp, imp_err = None, "%r" % (e,)
                # 路径②
                body, status, err = None, None, ""
                try:
                    quota_used += bm.count_effective_chars(text)
                    if quota_used > 4200:   # 访客日配额 5000（auth.py:283），留余量
                        status = "SKIP(quota-budget)"
                    else:
                        resp = client.post("/api/kundoku", json={"text": text})
                        status = resp.status_code
                        if status == 200:
                            body = resp.json()
                        else:
                            err = clip(resp.text, 200)
                except Exception as e:
                    err = "%r" % (e,)
                P("  [%s] len=%d" % (tag, len(text)))
                P("      in      : %s" % clip(text))
                P("      route   : %s | has_ruby_annotation=%s | strip_annotation→ %s"
                  % (endpoint_route(text), has_ruby_annotation(text), clip(strip_annotation(text))))
                if record is not None:
                    P("      recorded: %s" % clip(record))
                    if kk_imp is not None:
                        P("      path1==recorded: %s" % (kk_imp == record))
                P("      path1(旁路): %s%s" % (clip(kk_imp) if kk_imp is not None else None,
                                          "  ERR=" + imp_err if imp_err else ""))
                if kk_imp is not None:
                    P("      path1 residue: %s | shinjitai applied? %s"
                      % (json.dumps(line_output_patterns(kk_imp)), kk_imp == bm.normalize_shinjitai(kk_imp)))
                if status == 200:
                    P("      path2(端点): status=200 text_type=%s | hakubun==in: %s | note=%s"
                      % (body["text_type"], body["hakubun"] == text, clip(body["note"], 70)))
                    P("      path2 out  : %s" % clip(body["kakikudashi"]))
                    P("      path2 residue: %s" % json.dumps(line_output_patterns(body["kakikudashi"])))
                    _res = bool(line_output_patterns(body["kakikudashi"])["O3_paren_char"]
                                or line_output_patterns(body["kakikudashi"])["O4_ascii_paren"])
                    endpoint_rows.append((tag, _res))
                    pending.append((tag, text, body.get("request_id"), _res))
                else:
                    P("      path2(端点): status=%s %s" % (status, err))
                P("")

            # G-A：golden_8165 真实行（按文件顺序每类路由取前 2 行）
            P("  G-A golden_8165 真实含括号行 ×（每类路由前 2 行）")
            want, cnt = [], {}
            for rid, hb, route, cls in golden8165:
                if cnt.get(route, 0) < 2:
                    want.append(rid)
                    cnt[route] = cnt.get(route, 0) + 1
            by_id = {rid: hb for rid, hb, route, cls in golden8165}
            for rid in want:
                if rid in by_id:
                    run_pair("A:" + rid, by_id[rid])
            # G-B：未覆盖形态（人工最小样本）
            P("  G-B 未覆盖形态人工最小样本")
            synth = [
                ("B1_kata_only", "太公（タイコウ）曰、騎有十勝。"),
                ("B2_nokana_span", "子曰（孔子）學而時習之、不亦説乎。"),
                ("B3_nested", "太公（たいこう（呂尚））曰、騎有十勝。"),
                ("B4_ascii_paren", "太公(たいこう)曰、騎に十勝あり。"),
                ("B5_dangling_num", "1）子路曾晳冉有公西華侍坐。"),
                ("B6_empty_paren", "楚人（）有鬥楯與矛者。"),
                ("B7_long_note", "子曰學而時習之（習は習ふなり、説は悦なり）不亦説乎。"),
            ]
            for tag, s in synth:
                run_pair(tag, s)
            # G-C：book.md 实测含括号白文行
            P("  G-C book.md 实测含括号白文行（≤ %d 行；recorded＝book.md 对齐的書き下し文行）" % MAX_ENGINE_BOOK)
            seen_files = {}
            for loc, hb, got, cls in book_paren_rows:
                f = loc.split(":")[0]
                if seen_files.get(f, 0) >= 3:
                    continue
                seen_files[f] = seen_files.get(f, 0) + 1
                run_pair("C:" + loc, hb, record=got)
                if sum(seen_files.values()) >= MAX_ENGINE_BOOK:
                    break
            n_res = sum(1 for t, r in endpoint_rows if r)
            P("  S3 小结：路径①（旁路）实跑 %d 条；端点路径实跑 %d 条，其中输出仍含括号字符 %d 条；访客配额占用（有效字符）≈ %d"
              % (n_path1, len(endpoint_rows), n_res, quota_used))
            for t, r in endpoint_rows:
                if r:
                    P("      端点输出含括号: %s" % t)
            # ---- S3.4 落库白文去向（/api/history）与 EPUB 导出（GET /api/export/epub?ids=）----
            P("  S3.4 落库白文去向与 EPUB 导出（端点 200 且有 request_id 的样本；先列端点输出含括号者，再列含 ruby 夹注者）")
            try:
                hr = client.get("/api/history", params={"limit": 100})
                items = {it["id"]: it for it in (hr.json().get("items") or [])} if hr.status_code == 200 else {}
            except Exception as e:
                items = {}
                P("    /api/history error %r" % (e,))

            def _pc(s):
                return (s or "").count("（") + (s or "").count("）") + (s or "").count("(") + (s or "").count(")")

            order = [p for p in pending if p[3]] + [p for p in pending if not p[3] and has_ruby_annotation(p[1])]
            shown = 0
            for tag, text, rid, _res in order:
                if rid is None or rid not in items or shown >= 9:
                    continue
                shown += 1
                it = items[rid]
                P("    [%s] request_id=%s" % (tag, rid))
                P("        history.hakubun == 原文: %s | == strip_annotation(原文): %s | 括号字符=%d"
                  % (it.get("hakubun") == text, it.get("hakubun") == strip_annotation(text), _pc(it.get("hakubun"))))
                P("        history.hakubun: %s" % clip(it.get("hakubun")))
                try:
                    er = client.get("/api/export/epub", params={"ids": str(rid)})
                    if er.status_code == 200:
                        z = zipfile.ZipFile(io.BytesIO(er.content))
                        for n in z.namelist():
                            if n.startswith("OEBPS/text/chapter-"):
                                x = z.read(n).decode("utf-8")
                                m = re.search(r'<div class="hakubun">(.*?)</div>', x, re.S)
                                m2 = re.search(r'<div class="kakikudashi">(.*?)</div>', x, re.S)
                                hbtxt = re.sub(r"<[^>]+>", "", m.group(1)) if m else ""
                                kktxt = re.sub(r"<[^>]+>", "", m2.group(1)) if m2 else ""
                                P("        epub %s: 白文段括号字符=%d | 書き下し文段括号字符=%d | 白文段==原文 %s | ==剥后 %s"
                                  % (n, _pc(hbtxt), _pc(kktxt), hbtxt == text, hbtxt == strip_annotation(text)))
                    else:
                        P("        epub export status=%s" % er.status_code)
                except Exception as e:
                    P("        epub export error %r" % (e,))
        P("    S3 耗时 %.1fs" % ((datetime.datetime.now() - t0).total_seconds()))

    P("")
    P("scan finished %s" % datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("scan done: %d lines, %.1fs -> %s" % (
        len(L), (datetime.datetime.now() - t_start).total_seconds(), os.path.basename(OUT)))
    # 清理临时 DB（仅本脚本自己创建的临时文件）
    for suf in ("", "-wal", "-shm", "-journal"):
        try:
            if os.path.exists(_TMP_DB + suf):
                os.remove(_TMP_DB + suf)
        except Exception:
            pass


if __name__ == "__main__":
    main()
