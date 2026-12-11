# -*- coding: utf-8 -*-
"""n166_debt2_scan.py — N166 工程债只读调查：死条目清单（词库中疑似无引用的条目：列计数与抽样）。

用法（仓库根目录，离线）:
    python eval/n166_debt2_scan.py
输出（均为 UTF-8，均为本脚本新建）:
    eval/n166_debt2_scan_out.txt       统计（A 结构 / B 分层计数 / 抽样）
    eval/n166_debt2_dead_entries.txt   全量分层清单（TSV，仅含至少命中一层的条目）

只读保证:
  - 不修改任何既有文件；不跑改状态的 git 命令（只用 ls-files / status --porcelain / rev-parse，
    且带 --no-optional-locks）。
  - import backend.* 之前: KANBUN_DB 指向系统临时文件（结束时删除）；pop 掉 6 个 KANBUN_LLM_* 变量；
    进程内把 socket.connect / llm._chat_request 替换为直接抛错，保证不对外发请求。
  - 不加载 OCR 模型（只 import 词库模块与 backend.llm）。

分层定义:
  L1 评测语料零命中: 词头在语料白文（hakubun）里一次都没出现。
     判定原语 = backend/glossary_lexicon_extra2.py:1674 的 text.find(w)（子串、区分大小写、不做 NFC）。
     语料 = eval/golden_*.json（排除 *_stats.json）＋ eval/night122_results_*.json（results）＋
            已跟踪的 eval/**/book.md（每个非空行一个单位）。
  L2 代码不可达: 源码字面量定义了却不在运行时查找结构 _ORDERED_ALL 里的条目（L2a）；
     或词头与 _ORDERED_ALL 中更靠前的条目完全相同、被 seen 集合永久遮蔽的条目（L2b，extra2.py:1672-1673）。
  L3 数据可疑: 空字段 / 词头含空白 / 词头非 NFC / 读法无假名 / 释义纯 ASCII（硬信号 H1-H7），
     以及读法含汉字・历史假名・ASCII・平片假名混用、释义含简体字嫌疑或其它非 JIS X 0208 汉字・占位、
     读法=释义（软信号 S1-S7，S5 分 a 简体字嫌疑 / b 其它非 JIS 汉字）。

补充口径（不计入 L1/L2/L3 合计，单列）:
  L1' 白文+訓読 零命中: 词头在「hakubun + " " + kakikudashi」（运行时实际查找文本）里零出现。
  R2 运行时露出（定向）: 对「白文+" "+kakikudashi」含该词头的候选单位，每条最多取 6 个等距候选，
     逐个调用生产入口 llm.glossary(hakubun, kakikudashi)（main.py:481/564）；从未进入返回 hits 的记为
     「R2 从未露出」（受 长词优先＋覆盖掩码＋max_hits=5 影响，比 L1 更严；属抽样，不是全量）。
"""
import ast
import bisect
import glob
import json
import math
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
OUT_TXT = os.path.join(ROOT, "eval", "n166_debt2_scan_out.txt")
OUT_LIST = os.path.join(ROOT, "eval", "n166_debt2_dead_entries.txt")

# ---------------- 环境隔离（必须先于 import backend.*） ----------------
for _k in ("KANBUN_LLM_API_KEY", "KANBUN_LLM_BASE_URL", "KANBUN_LLM_MODEL",
           "KANBUN_LLM_FALLBACK_BASE_URL", "KANBUN_LLM_FALLBACK_MODEL", "KANBUN_LLM_FALLBACK_API_KEY"):
    os.environ.pop(_k, None)
_fd, TMP_DB = tempfile.mkstemp(prefix="n166_debt2_kanbun_", suffix=".db")
os.close(_fd)
os.environ["KANBUN_DB"] = TMP_DB


def _blocked(*a, **k):
    raise AssertionError("n166_debt2_scan: network access attempted")


socket.socket.connect = _blocked  # type: ignore
socket.create_connection = _blocked  # type: ignore

SOURCES = ("core_old", "extra", "extra2")
SRC_FILE = {"core_old": "backend/glossary_lexicon.py",
            "extra": "backend/glossary_lexicon_extra.py",
            "extra2": "backend/glossary_lexicon_extra2.py"}
GROUPS = ("golden", "night122", "book")
RUNTIME_ENTRY = "llm.glossary"


def main():
    t_start = time.strftime("%Y-%m-%d %H:%M:%S %z")
    clock0 = time.perf_counter()
    L = []

    def out(s=""):
        L.append(s)

    def rel(p):
        return os.path.relpath(p, ROOT).replace("\\", "/")

    def git(*args):
        r = subprocess.run(["git", "--no-optional-locks"] + list(args), cwd=ROOT, capture_output=True)
        if r.returncode != 0:
            raise RuntimeError(r.stderr.decode("utf-8", "replace"))
        return r.stdout.decode("utf-8")

    try:
        run(out, rel, git, t_start, clock0)
    finally:
        try:
            os.remove(TMP_DB)
        except OSError:
            pass
    with open(OUT_TXT, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L) + "\n")
    print("written: eval/n166_debt2_scan_out.txt (%d lines)" % len(L))


def run(out, rel, git, t_start, clock0):
    # ---------------- import（离线） ----------------
    from backend import glossary_lexicon as core
    from backend import glossary_lexicon_extra as ex1
    from backend import glossary_lexicon_extra2 as ex2
    global RUNTIME_ENTRY
    try:
        from backend import llm
        if llm._has_key():
            raise SystemExit("ABORT: KANBUN_LLM_API_KEY still present")
        llm._chat_request = _blocked

        def lookup(h, k):
            return llm.glossary(h, k)
    except SystemExit:
        raise
    except Exception as e:  # pragma: no cover
        RUNTIME_ENTRY = "find_in_lexicon2 (fallback, llm import failed: %r)" % (e,)

        def lookup(h, k):
            return ex2.find_in_lexicon2((h or "") + " " + (k or ""), max_hits=5)

    ORDER = ex2._ORDERED_ALL
    base = core.GLOSSARY_LEXICON
    old_n = core._OLD_SIZE

    # ---------------- A. 结构实测 ----------------
    head = git("rev-parse", "--short", "HEAD").strip()
    lex_dirty = git("status", "--porcelain", "--", *(SRC_FILE[s] for s in SOURCES)).strip()
    out("N166 debt2 死条目清单扫描 — 开始 %s / HEAD %s / 临时 DB=%s（结束后删除）"
        % (t_start, head, os.path.basename(TMP_DB)))
    out("词库源文件工作区状态: %s" % (lex_dirty.replace("\n", "; ") if lex_dirty else "干净（与 HEAD 一致）"))
    out("运行时查找入口: %s" % RUNTIME_ENTRY)
    out()
    out("=== A. 词库结构（import 实测） ===")
    out("len(core.GLOSSARY_LEXICON)=%d  core._OLD_SIZE=%d  ex1.extra_size()=%d  len(ex2.LEXICON_EXTRA2)=%d  len(_ORDERED_ALL)=%d"
        % (len(base), old_n, ex1.extra_size(), len(ex2.LEXICON_EXTRA2), len(ORDER)))

    # 源归属（按对象身份）
    src_of_id = {}
    dup_id = 0
    for i, e in enumerate(base):
        src_of_id[id(e)] = "core_old" if i < old_n else "extra"
    for e in ex2.LEXICON_EXTRA2:
        if id(e) in src_of_id:
            dup_id += 1
        src_of_id[id(e)] = "extra2"
    order_ids = [id(e) for e in ORDER]
    ids_not_in_order = [i for i in src_of_id if i not in set(order_ids)]
    out("来源模块条数: core_old=%d extra=%d extra2=%d （合计 %d）；两源共用同一对象=%d；"
        "源模块有而 _ORDERED_ALL 没有的对象=%d；_ORDERED_ALL 里来源不明的对象=%d"
        % (sum(1 for v in src_of_id.values() if v == "core_old"),
           sum(1 for v in src_of_id.values() if v == "extra"),
           sum(1 for v in src_of_id.values() if v == "extra2"),
           len(src_of_id), dup_id, len(ids_not_in_order),
           sum(1 for i in order_ids if i not in src_of_id)))

    # ---------------- AST：源码字面量 → 文件:行号 ----------------
    def ast_entries(path, kind):
        src = open(path, encoding="utf-8").read()
        tree = ast.parse(src)
        res = []
        for node in tree.body:
            if not isinstance(node, ast.Assign) or len(node.targets) != 1:
                continue
            tgt = node.targets[0]
            name = tgt.id if isinstance(tgt, ast.Name) else None
            val = node.value
            if kind == "dicts":
                if name != "GLOSSARY_LEXICON" or not isinstance(val, ast.List):
                    continue
                for el in val.elts:
                    w = None
                    if isinstance(el, ast.Dict):
                        for k, v in zip(el.keys, el.values):
                            if isinstance(k, ast.Constant) and k.value == "word" and isinstance(v, ast.Constant):
                                w = v.value
                    res.append((w, el.lineno, el.col_offset, "LEXICON"))
            else:
                if name not in ("PROPER", "NOUNS", "VERBS", "MODIFIERS", "FUNCTION") or not isinstance(val, ast.List):
                    continue
                for el in val.elts:
                    w = None
                    if isinstance(el, ast.Tuple) and el.elts and isinstance(el.elts[0], ast.Constant):
                        w = el.elts[0].value
                    res.append((w, getattr(el, "lineno", 0), getattr(el, "col_offset", 0), name))
        return res

    ast_by_src = {"core_old": ast_entries(core.__file__, "dicts"),
                  "extra": ast_entries(ex1.__file__, "tuples"),
                  "extra2": ast_entries(ex2.__file__, "tuples")}
    ast_words = {}
    for s in SOURCES:
        for (w, ln, col, grp) in ast_by_src[s]:
            ast_words.setdefault(w, []).append((SRC_FILE[s], ln, col, grp, s))
    rt_words = [e.get("word") for e in ORDER]
    rt_word_set = set(rt_words)
    ast_only = {w: v for w, v in ast_words.items() if w not in rt_word_set}
    rt_only = [w for w in rt_words if w not in ast_words]
    out("AST 源码字面量条数: core_old=%d extra=%d extra2=%d（合计 %d）；源码有而运行时无=%d；运行时有而源码无=%d"
        % (len(ast_by_src["core_old"]), len(ast_by_src["extra"]), len(ast_by_src["extra2"]),
           sum(len(v) for v in ast_by_src.values()), len(ast_only), len(rt_only)))
    for w, locs in sorted(ast_only.items(), key=lambda kv: (kv[1][0][0], kv[1][0][1]))[:50]:
        for (f, ln, col, grp, s) in locs:
            out("  [L2a 源码有/运行时无] %s:%d:%d %s group=%s word=%r" % (f, ln, col, s, grp, w))
    for w in rt_only[:50]:
        out("  [运行时有/源码无] word=%r" % (w,))

    # 逐条记录
    recs = []
    for idx, e in enumerate(ORDER):
        w = e.get("word", "")
        s = src_of_id.get(id(e), "?")
        locs = ast_words.get(w, []) if isinstance(w, str) else []
        loc = [x for x in locs if x[4] == s] or locs
        f, ln, col, grp = (loc[0][0], loc[0][1], loc[0][2], loc[0][3]) if loc else ("?", 0, 0, "?")
        recs.append({
            "idx": idx, "src": s, "kind": e.get("kind", "(无 kind→按内容词)"), "group": grp,
            "file": f, "line": ln, "col": col, "word": w,
            "reading": e.get("reading", ""), "meaning": e.get("meaning", ""),
            "n_loc": len(locs), "l2a": (s == "?" or not loc), "l2b": False, "shadowed_by": "",
            "flags": [], "nh": 0, "nh_g": {g: 0 for g in GROUPS}, "np": 0, "nr": 0, "occ": 0,
        })

    # ---------------- L2：不可达 / 遮蔽 ----------------
    first_of_word = {}
    shadow_pairs = []
    for r in recs:
        w = r["word"]
        if w in first_of_word:
            r["l2b"] = True
            r["shadowed_by"] = first_of_word[w]
            shadow_pairs.append((r["idx"], first_of_word[w]))
        else:
            first_of_word[w] = r["idx"]
    uniq_words = len(set(rt_words))
    norm_map = {}
    for r in recs:
        if isinstance(r["word"], str) and r["word"]:
            norm_map.setdefault(unicodedata.normalize("NFKC", r["word"]).casefold(), []).append(r["idx"])
    norm_dups = [v for v in norm_map.values() if len(v) > 1]

    # 子串关系（非永久遮蔽，仅供参考）
    words_nonempty = [r["word"] for r in recs if isinstance(r["word"], str) and r["word"]]
    longer_cnt = {}
    for r in recs:
        w = r["word"]
        if not isinstance(r["word"], str) or not w:
            continue
        c = 0
        for v in words_nonempty:
            if v is not w and len(v) > len(w) and w in v:
                c += 1
        longer_cnt[r["idx"]] = c

    ofw = getattr(core, "_OLD_FUNCTION_WORDS", set())
    ofw_dead = sorted(x for x in ofw if x not in rt_word_set)
    no_kind = [r for r in recs if r["src"] == "core_old" and r["kind"] == "(无 kind→按内容词)"]

    # ---------------- L3：数据可疑 ----------------
    def is_han(ch):
        o = ord(ch)
        return (0x3400 <= o <= 0x9FFF) or (0xF900 <= o <= 0xFAFF) or (0x20000 <= o <= 0x3FFFF)

    def is_kana(ch):
        o = ord(ch)
        return (0x3041 <= o <= 0x309F) or (0x30A0 <= o <= 0x30FF) or (0x31F0 <= o <= 0x31FF) or (0xFF66 <= o <= 0xFF9D)

    def jis_ok(ch):
        try:
            ch.encode("iso2022_jp")
            return True
        except UnicodeEncodeError:
            return False

    PLACEHOLDER = {"?", "？", "不明", "未詳", "TODO", "-", "—", "不明。", "未詳。", "(不明)"}
    crit_desc = [
        ("H1", "硬", "词头为空或非字符串"),
        ("H2", "硬", "读法为空"),
        ("H3", "硬", "释义为空"),
        ("H4", "硬", "词头含空白（首尾或中间）或控制字符"),
        ("H5", "硬", "词头不是 NFC 形（含组合字符／可再规范化）"),
        ("H6", "硬", "读法完全不含假名"),
        ("S1", "软", "读法含汉字"),
        ("S2", "软", "读法含历史假名（ゐゑヰヱ）"),
        ("S3", "软", "读法含 ASCII 字母或数字"),
        ("H7", "硬", "释义不含任何假名或汉字（纯 ASCII，如英文词性串）"),
        ("S4", "软", "读法同时含平假名与片假名（不含「・」「ー」）"),
        ("S5a", "软", "释义含简体字嫌疑汉字（非 JIS X 0208、可 GB2312、不可 Big5）"),
        ("S5b", "软", "释义含其它非 JIS X 0208 汉字（繁体・异体・极生僻字，多为正当用法）"),
        ("S6", "软", "释义为占位（长度≤1 或属 {?／？／不明／未詳／TODO／-／—}）"),
        ("S7", "软", "读法与释义完全相同"),
    ]
    crit_hits = {c: [] for c, _, _ in crit_desc}
    crit_chars = {"S5a": {}, "S5b": {}, "S1": {}, "S2": {}, "S3": {}}
    kana_only = {s: 0 for s in SOURCES}
    for r in recs:
        w, rd, mn = r["word"], r["reading"], r["meaning"]
        if not isinstance(w, str) or not isinstance(rd, str) or not isinstance(mn, str):
            crit_hits["H1"].append(r["idx"])
            if not isinstance(rd, str):
                crit_hits["H2"].append(r["idx"])
                rd = rd if isinstance(rd, str) else ""
            if not isinstance(mn, str):
                crit_hits["H3"].append(r["idx"])
                mn = mn if isinstance(mn, str) else ""
            w = w if isinstance(w, str) else ""
            r["word"], r["reading"], r["meaning"] = w, rd, mn
        else:
            if not w.strip():
                crit_hits["H1"].append(r["idx"])
            if not rd.strip():
                crit_hits["H2"].append(r["idx"])
            if not mn.strip():
                crit_hits["H3"].append(r["idx"])
        if w and any(c.isspace() or unicodedata.category(c) in ("Cc", "Cf") for c in w):
            crit_hits["H4"].append(r["idx"])
        if w and unicodedata.normalize("NFC", w) != w:
            crit_hits["H5"].append(r["idx"])
        if rd and not any(is_kana(c) for c in rd):
            crit_hits["H6"].append(r["idx"])
        # 软
        ks = [c for c in rd if is_han(c)]
        if ks:
            crit_hits["S1"].append(r["idx"])
            for c in ks:
                crit_chars["S1"][c] = crit_chars["S1"].get(c, 0) + 1
        ks = [c for c in rd if c in "ゐゑヰヱ"]
        if ks:
            crit_hits["S2"].append(r["idx"])
            for c in ks:
                crit_chars["S2"][c] = crit_chars["S2"].get(c, 0) + 1
        ks = [c for c in rd if c.isascii() and c.isalnum()]
        if ks:
            crit_hits["S3"].append(r["idx"])
            for c in ks:
                crit_chars["S3"][c] = crit_chars["S3"].get(c, 0) + 1
        if any(0x3041 <= ord(c) <= 0x309F for c in rd) and any(
                (0x30A1 <= ord(c) <= 0x30FA) or (0xFF66 <= ord(c) <= 0xFF6F) or (0xFF71 <= ord(c) <= 0xFF9D)
                for c in rd):
            crit_hits["S4"].append(r["idx"])
        if mn and not any(is_kana(c) or is_han(c) for c in mn):
            crit_hits["H7"].append(r["idx"])
        ks = sorted({c for c in mn if is_han(c) and not jis_ok(c)})

        def _enc(ch, codec):
            try:
                ch.encode(codec)
                return True
            except UnicodeEncodeError:
                return False
        for c in ks:
            if _enc(c, "gb2312") and not _enc(c, "big5"):
                key = "S5a"
            else:
                key = "S5b"
            if r["idx"] not in crit_hits[key]:
                crit_hits[key].append(r["idx"])
            crit_chars[key][c] = crit_chars[key].get(c, 0) + 1
        if mn.strip() in PLACEHOLDER or (mn and len(mn.strip()) <= 1):
            crit_hits["S6"].append(r["idx"])
        if rd and rd == mn:
            crit_hits["S7"].append(r["idx"])
        if w and not any(is_han(c) for c in w):
            kana_only[r["src"]] += 1
    for c, _, _ in crit_desc:
        for i in set(crit_hits[c]):
            recs[i]["flags"].append(c)

    # ---------------- 语料装配 ----------------
    tracked = set(x for x in git("ls-files", "-z").split("\0") if x)
    units = []
    corpus_files = []
    for p in sorted(glob.glob(os.path.join(ROOT, "eval", "golden_*.json"))):
        rp = rel(p)
        if rp.endswith("_stats.json"):
            corpus_files.append(("golden", rp, rp in tracked, "stats（非语料，排除）", 0, 0, 0))
            continue
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
        n = ch = kk = 0
        for i, row in enumerate(data):
            h = row.get("hakubun") or ""
            if not isinstance(h, str) or not h:
                continue
            k = row.get("expected_kakikudashi") or ""
            units.append(("golden", os.path.basename(rp), i, str(row.get("id", "")), h, k if isinstance(k, str) else ""))
            n += 1
            ch += len(h)
            kk += len(k) if isinstance(k, str) else 0
        corpus_files.append(("golden", rp, rp in tracked, "list", n, ch, kk))
    for p in sorted(glob.glob(os.path.join(ROOT, "eval", "night122_results_*.json"))):
        rp = rel(p)
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
        rows = data.get("results", []) if isinstance(data, dict) else data
        n = ch = kk = 0
        for i, row in enumerate(rows):
            h = row.get("hakubun") or ""
            if not isinstance(h, str) or not h:
                continue
            k = row.get("udkundoku_kakikudashi") or row.get("expected_kakikudashi") or ""
            units.append(("night122", os.path.basename(rp), i, str(row.get("id", "")), h, k if isinstance(k, str) else ""))
            n += 1
            ch += len(h)
            kk += len(k) if isinstance(k, str) else 0
        corpus_files.append(("night122", rp, rp in tracked, "dict.results（訓読＝系统输出 udkundoku_kakikudashi）", n, ch, kk))
    book_paths = sorted(t for t in tracked if re.search(r"(^|/)book\.md$", t))
    disk_books = sorted(rel(p) for p in glob.glob(os.path.join(ROOT, "eval", "**", "book.md"), recursive=True))
    mod_set = set()
    if book_paths:
        for ln in git("status", "--porcelain", "--", *book_paths).splitlines():
            if len(ln) > 3:
                mod_set.add(ln[3:].strip().strip('"'))
    for rp in book_paths:
        with open(os.path.join(ROOT, rp), encoding="utf-8") as f:
            txt = f.read()
        n = ch = 0
        for li, line in enumerate(txt.split("\n"), 1):
            h = line.rstrip("\r")
            if not h.strip():
                continue
            units.append(("book", os.path.basename(os.path.dirname(rp)) + "/book.md", li, "", h, ""))
            n += 1
            ch += len(h)
        tag = "整本书 OCR 白文（每非空行 1 单位，无訓読）"
        corpus_files.append(("book", rp, True, tag + ("［工作区已修改 M］" if rp in mod_set else ""), n, ch, 0))
    untracked_books = [b for b in disk_books if b not in tracked]
    n_lines_total = 0
    for rp in book_paths:
        n_lines_total += open(os.path.join(ROOT, rp), encoding="utf-8").read().count("\n") + 1

    out()
    out("=== 语料清单（%d 个语料文件；单位数 %d；白文字数 %d） ===" % (
        sum(1 for c in corpus_files if c[4]), len(units), sum(len(u[4]) for u in units)))
    for (g, rp, tr, kind, n, ch, kk) in corpus_files:
        out("  [%s] %s tracked=%s 类型=%s 单位=%d 白文字数=%d 訓読字数=%d"
            % (g, rp, "Y" if tr else "N", kind, n, ch, kk))
    out("  已跟踪 book.md 总行数（含空行）=%d；磁盘上未跟踪而排除的 book.md=%s"
        % (n_lines_total, ", ".join(untracked_books) or "无"))
    tot = {g: [0, 0, 0] for g in GROUPS}
    for u in units:
        tot[u[0]][0] += 1
        tot[u[0]][1] += len(u[4])
        tot[u[0]][2] += len(u[5])
    for g in GROUPS:
        out("  小计 %s: 单位 %d / 白文字数 %d / 訓読字数 %d" % (g, tot[g][0], tot[g][1], tot[g][2]))
    uniq_h = len({u[4] for u in units})
    uniq_pair = len({(u[4], u[5]) for u in units})
    out("  去重: 不同白文 %d 个；不同（白文,訓読）对 %d 个" % (uniq_h, uniq_pair))
    print("corpus: %d units, L1 scanning..." % len(units))

    # ---------------- L1：子串零命中 ----------------
    # 扫描用单位 = 去重后的（白文, 訓読）对（重复行对「零命中」判定无影响，只省扫描量）
    _seen_pairs = set()
    runits = []
    for u in units:
        key = (u[4], u[5])
        if key not in _seen_pairs:
            _seen_pairs.add(key)
            runits.append(u)
    print("scan units (dedup): %d" % len(runits))
    offs = []       # big_h 中各单位起点（白文 + "\n"）
    offs_p = []     # big_p 中各单位起点（白文 + " " + 訓読 + "\n"；与 offs 不同长，必须分开记）
    parts_h, parts_p = [], []
    pos = 0
    pos_p = 0
    for u in runits:
        offs.append(pos)
        offs_p.append(pos_p)
        parts_h.append(u[4])
        parts_p.append(u[4] + " " + u[5])
        pos += len(u[4]) + 1
        pos_p += len(u[4]) + 1 + len(u[5]) + 1
    assert len(offs) == len(offs_p) == len(runits)
    big_h = "\n".join(parts_h)
    big_p = "\n".join(parts_p)
    assert big_h.rfind("\n") + 1 <= offs[-1] and big_p.rfind("\n") + 1 <= offs_p[-1]
    GU = [u[0] for u in runits]
    GI = {g: i for i, g in enumerate(GROUPS)}
    GUC = [GI[g] for g in GU]
    NR = len(recs)

    def fast_scan(big, want_units, offs_x):
        """子串原语（与逐单位 text.find(w) 等价：按首字分桶，一趟扫描）。
        返回 (每条「有命中的单位数」按语料组 3 列, 出现次数, 命中单位号列表或 None)。"""
        cnt = [[0, 0, 0] for _ in range(NR)]
        occ = [0] * NR
        units_of = [[] for _ in range(NR)] if want_units else None
        bucket = {}
        for r in recs:
            w = r["word"]
            if isinstance(w, str) and w:
                bucket.setdefault(w[0], []).append(r["idx"])
        last_u = [-1] * NR
        get = bucket.get
        for pos, ch in enumerate(big):
            cands = get(ch)
            if cands is None:
                continue
            for i in cands:
                if big.startswith(recs[i]["word"], pos):
                    occ[i] += 1
                    u = bisect.bisect_right(offs_x, pos) - 1
                    if u != last_u[i]:
                        last_u[i] = u
                        cnt[i][GUC[u]] += 1
                        if want_units:
                            units_of[i].append(u)
        return cnt, occ, units_of

    cnt_h, occ_h, _ = fast_scan(big_h, False, offs)
    cnt_p, _, units_p = fast_scan(big_p, True, offs_p)
    # 自检：每个候选单位的文本必须确实含该词头（否则候选单位错位）
    cand_bad = 0
    for r in recs:
        w = r["word"]
        for u in units_p[r["idx"]]:
            if w not in (runits[u][4] + " " + runits[u][5]):
                cand_bad += 1
    for r in recs:
        c = cnt_h[r["idx"]]
        r["nh"] = sum(c)
        r["nh_g"] = {"golden": c[0], "night122": c[1], "book": c[2]}
        r["occ"] = occ_h[r["idx"]]
        r["np"] = sum(cnt_p[r["idx"]])
    # 原语校验：零命中条目全部用 big.find(w)（= extra2.py:1674 的原语）复核；非零条目每 25 条抽 1 条复核
    ver_n = ver_bad = 0
    for r in recs:
        w = r["word"]
        if not (isinstance(w, str) and w):
            continue
        checks = []
        if r["nh"] == 0:
            checks.append((big_h, False))
        if r["np"] == 0:
            checks.append((big_p, False))
        if r["idx"] % 25 == 0 and r["nh"] > 0:
            checks.append((big_h, True))
        for big, expect_hit in checks:
            ver_n += 1
            if (big.find(w) >= 0) != expect_hit:
                ver_bad += 1
    print("L1 done: %.1fs verify_n=%d bad=%d cand_bad=%d"
          % (time.perf_counter() - clock0, ver_n, ver_bad, cand_bad))

    # ---------------- R2：运行时露出（生产调用形，定向抽样） ----------------
    K = 6
    t0 = time.perf_counter()
    rt_calls = rt_done = rt_skip = 0
    for r in recs:
        lst = units_p[r["idx"]]
        r["ncand"] = len(lst)
        r["nk"] = 0
        r["nr"] = 0
        r["rt"] = "n/a"
        if not lst:
            continue
        if time.perf_counter() - t0 > 220.0:
            r["rt"] = "untested"
            rt_skip += 1
            continue
        n = len(lst)
        if n <= K:
            pick = lst
        else:
            pick = sorted({lst[int(round(j * (n - 1) / (K - 1)))] for j in range(K)})
        w = r["word"]
        for u in pick:
            rt_calls += 1
            r["nk"] += 1
            hits = lookup(runits[u][4], runits[u][5])
            if any(isinstance(h, dict) and h.get("word") == w for h in hits):
                r["nr"] = 1
                break
        r["rt"] = "surfaced" if r["nr"] else "never"
        rt_done += 1
    r_sec = time.perf_counter() - t0
    print("runtime tier done: %.1fs calls=%d done=%d skip=%d" % (r_sec, rt_calls, rt_done, rt_skip))

    # ---------------- 分层标记 ----------------
    for r in recs:
        r["L1"] = (r["nh"] == 0)
        r["L1p"] = (r["np"] == 0)
        r["R"] = (r["rt"] == "never")
        r["L2"] = (r["l2a"] or r["l2b"])
        r["L3h"] = any(c.startswith("H") for c in r["flags"])
        r["L3s"] = any(c.startswith("S") for c in r["flags"])
        r["L3"] = (r["L3h"] or r["L3s"])
        lay = []
        if r["L1"]:
            lay.append("L1")
        if r["L2"]:
            lay.append("L2")
        if r["L3"]:
            lay.append("L3")
        r["layer"] = ";".join(lay)

    def S(pred):
        return {s: sum(1 for r in recs if r["src"] == s and pred(r)) for s in SOURCES}

    def row(name, d, denom):
        cells = []
        for s in SOURCES:
            cells.append("%d (%.1f%%)" % (d[s], 100.0 * d[s] / denom[s] if denom[s] else 0.0))
        return "  | %s | %s | %d |" % (name, " | ".join(cells), sum(d.values()))

    denom = S(lambda r: True)
    out()
    out("=== B. 分层计数（按来源；比例分母＝该来源条数） ===")
    out("  来源条数: core_old=%d extra=%d extra2=%d 合计=%d；唯一词头=%d" % (
        denom["core_old"], denom["extra"], denom["extra2"], sum(denom.values()), uniq_words))
    out()
    out("  | 口径 | core_old | extra | extra2 | 合计 |")
    out("  |---|---|---|---|---|")
    out(row("L1 白文零命中", S(lambda r: r["L1"]), denom))
    out(row("白文在 golden+night122 零命中（不论 book）", S(lambda r: r["nh_g"]["golden"] == 0 and r["nh_g"]["night122"] == 0), denom))
    out(row("白文在 book 零命中（不论 golden）", S(lambda r: r["nh_g"]["book"] == 0), denom))
    out(row("L2a 不在运行时结构/来源不明", S(lambda r: r["l2a"]), denom))
    out(row("L2b 被同词头条目遮蔽", S(lambda r: r["l2b"]), denom))
    out(row("L3 数据可疑（硬∪软）", S(lambda r: r["L3"]), denom))
    out(row("L3 其中: 仅硬信号", S(lambda r: r["L3h"] and not r["L3s"]), denom))
    out(row("L3 其中: 仅软信号", S(lambda r: r["L3s"] and not r["L3h"]), denom))
    out(row("L3 其中: 硬∪软任一硬", S(lambda r: r["L3h"]), denom))
    out()
    out("  L3 分项:")
    out("  | 信号 | 级 | 标准 | core_old | extra | extra2 | 合计 |")
    out("  |---|---|---|---|---|---|---|")
    for c, lvl, desc in crit_desc:
        d = {s: sum(1 for i in set(crit_hits[c]) if recs[i]["src"] == s) for s in SOURCES}
        out("  | %s | %s | %s | %d | %d | %d | %d |" % (c, lvl, desc, d["core_old"], d["extra"], d["extra2"], sum(d.values())))
    out()
    out("  L3 信号涉及的具体字符（出现次数）:")
    for c in ("S1", "S2", "S3", "S5a", "S5b"):
        items = sorted(crit_chars[c].items(), key=lambda kv: (-kv[1], kv[0]))
        out("    %s: %s" % (c, "  ".join("%s(U+%04X)×%d" % (ch, ord(ch), n) for ch, n in items[:60]) if items else "无"))
    out()
    out("  交集:")
    inter = {
        "L1∩L2": S(lambda r: r["L1"] and r["L2"]),
        "L1∩L3": S(lambda r: r["L1"] and r["L3"]),
        "L2∩L3": S(lambda r: r["L2"] and r["L3"]),
        "L1∩L2∩L3": S(lambda r: r["L1"] and r["L2"] and r["L3"]),
        "并集 L1∪L2∪L3": S(lambda r: r["L1"] or r["L2"] or r["L3"]),
    }
    out("  | 口径 | core_old | extra | extra2 | 合计 |")
    out("  |---|---|---|---|---|")
    for k in ("L1∩L2", "L1∩L3", "L2∩L3", "L1∩L2∩L3", "并集 L1∪L2∪L3"):
        out(row(k, inter[k], denom))
    out()
    out("  补充口径（不计入合计）:")
    out("  | 口径 | core_old | extra | extra2 | 合计 |")
    out("  |---|---|---|---|---|")
    out(row("L1' 白文+訓読 零命中", S(lambda r: r["L1p"]), denom))
    out(row("L1 但 L1' 非零（仅经訓読文本命中）", S(lambda r: r["L1"] and not r["L1p"]), denom))
    out(row("L1 且 L1'（白文与訓読都零命中）", S(lambda r: r["L1"] and r["L1p"]), denom))
    out(row("R2 候选单位内从未露出", S(lambda r: r["R"]), denom))
    out(row("R2 其中: 白文有命中（非 L1）却从未露出", S(lambda r: r["R"] and not r["L1"]), denom))
    out(row("R2 其中: L1（仅经訓読命中）却露出过", S(lambda r: r["L1"] and r["rt"] == "surfaced"), denom))
    out(row("R2 露出过（至少 1 个候选单位）", S(lambda r: r["rt"] == "surfaced"), denom))
    out(row("R2 超时未测", S(lambda r: r["rt"] == "untested"), denom))
    out(row("R2 无候选单位（= L1'）", S(lambda r: r["rt"] == "n/a"), denom))
    out("  R2 口径: 候选单位＝去重单位中「白文+\" \"+訓読」含该词头者；每条最多取 K=%d 个等距候选单位，"
        "逐个调用生产入口 %s(hakubun, kakikudashi)；露出＝至少 1 次进入返回的 hits。调用 %d 次，测完 %d 条，未测 %d 条，耗时 %.1fs"
        % (K, RUNTIME_ENTRY, rt_calls, rt_done, rt_skip, r_sec))
    out("  原语校验（big.find 复核）: 复核 %d 次，不一致 %d 次；候选单位自检错位 %d 次" % (ver_n, ver_bad, cand_bad))
    out("  扫描用去重单位数 %d（原单位 %d）" % (len(runits), len(units)))
    out()
    out("  命中频次分布（白文单位数）:")
    out("  | 区间 | core_old | extra | extra2 | 合计 |")
    out("  |---|---|---|---|---|")
    out(row("0（=L1）", S(lambda r: r["nh"] == 0), denom))
    out(row("1", S(lambda r: r["nh"] == 1), denom))
    out(row("2-4", S(lambda r: 2 <= r["nh"] <= 4), denom))
    out(row("5-19", S(lambda r: 5 <= r["nh"] <= 19), denom))
    out(row("≥20", S(lambda r: r["nh"] >= 20), denom))
    out()
    out("  L1 的构成（解释用）:")
    out(row("L1 中词头不含汉字（假名等）", S(lambda r: r["L1"] and r["word"] and not any(is_han(c) for c in r["word"])), denom))
    out(row("L1 中词头含假名（汉字+送り仮名形）", S(lambda r: r["L1"] and r["word"] and any(is_han(c) for c in r["word"]) and any(is_kana(c) for c in r["word"])), denom))
    out(row("L1 中词头全汉字", S(lambda r: r["L1"] and r["word"] and any(is_han(c) for c in r["word"]) and not any(is_kana(c) for c in r["word"])), denom))
    out(row("全库词头不含汉字", S(lambda r: r["word"] and not any(is_han(c) for c in r["word"])), denom))
    out(row("全库词头含假名", S(lambda r: r["word"] and any(is_kana(c) for c in r["word"])), denom))
    for n_ in (1, 2, 3, 4):
        out(row("全库词头字数=%d" % n_, S(lambda r, n_=n_: len(r["word"]) == n_), denom))
    out(row("全库词头字数≥5", S(lambda r: len(r["word"]) >= 5), denom))
    out()
    out("  kind 分布:")
    for s in SOURCES:
        ks = {}
        for r in recs:
            if r["src"] == s:
                ks[r["kind"]] = ks.get(r["kind"], 0) + 1
        out("    %s: %s" % (s, ", ".join("%s=%d" % kv for kv in sorted(ks.items()))))
    out()
    out("  L2 细节:")
    out("    _ORDERED_ALL 中重复词头组=%d（被遮蔽条目=%d）" % (len(shadow_pairs), sum(1 for r in recs if r["l2b"])))
    for (a, b) in shadow_pairs[:200]:
        ra, rb = recs[a], recs[b]
        out("      被遮蔽 %s:%d 「%s」(读 %s)  <= 遮蔽者 %s:%d 「%s」(读 %s)  读法%s"
            % (ra["file"], ra["line"], ra["word"], ra["reading"], rb["file"], rb["line"], rb["word"], rb["reading"],
               "相同" if ra["reading"] == rb["reading"] else "不同"))
    out("    NFKC+casefold 归一后同形的组=%d" % len(norm_dups))
    for v in norm_dups[:50]:
        out("      " + " / ".join("%s:%d 「%s」" % (recs[i]["file"], recs[i]["line"], recs[i]["word"]) for i in v))
    out("    是别的词头子串的条目（非永久遮蔽，仅供参考）: %s"
        % ", ".join("%s=%d" % (s, sum(1 for r in recs if r["src"] == s and longer_cnt[r["idx"]] > 0)) for s in SOURCES))
    out("    _OLD_FUNCTION_WORDS 成员数=%d，其中不对应任何词头的成员=%d: %s"
        % (len(ofw), len(ofw_dead), "  ".join(repr(x) for x in ofw_dead) or "无"))
    out("    core_old 中无 kind 标注（按内容词排前）的条目=%d" % len(no_kind))
    for r in no_kind[:60]:
        out("      %s:%d 「%s」 kind=%s" % (r["file"], r["line"], r["word"], r["kind"]))
    out()
    out("  L3 分项样例（每项最多 12 条）:")
    for c, lvl, desc in crit_desc:
        ids = sorted(set(crit_hits[c]))
        out("    [%s %s] %d 条: %s" % (c, lvl, len(ids), desc))
        for i in ids[:12]:
            r = recs[i]
            out("      %s:%d 「%s」 读=%s 释义=%s" % (r["file"], r["line"], r["word"], r["reading"], r["meaning"][:40]))

    # ---------------- 全量清单 ----------------
    flagged = [r for r in recs if r["layer"]]
    with open(OUT_LIST, "w", encoding="utf-8", newline="\n") as f:
        f.write("# N166 debt2 死条目全量清单（只读调查产物，未删除/修改任何条目）\n")
        f.write("# 扫描时间 %s / HEAD %s / 运行时入口 %s\n" % (t_start, head, RUNTIME_ENTRY))
        f.write("# 语料: %d 个文件, %d 单位, 白文 %d 字\n" % (
            sum(1 for c in corpus_files if c[4]), len(units), sum(len(u[4]) for u in units)))
        f.write("# 共 %d 条至少命中一层（L1 白文零命中 %d / L2 不可达·被遮蔽 %d / L3 数据可疑 %d）\n" % (
            len(flagged), sum(1 for r in recs if r["L1"]), sum(1 for r in recs if r["L2"]), sum(1 for r in recs if r["L3"])))
        f.write("# 列: layer source group kind location col ord_idx word reading meaning word_len "
                "hit_units_hakubun hit_units_golden hit_units_night122 hit_units_book hit_units_pair "
                "cand_units runtime_tested runtime_surfaced runtime_state flags shadowed_by\n")
        f.write("# hit_units_* = 去重单位数；cand_units = 「白文+訓読」含词头的候选单位数；runtime_tested/surfaced = R2 实测候选单位数/其中露出的次数；"
                "runtime_state = surfaced|never|n/a|untested\n")
        f.write("# flags: L2a=不在运行时结构 L2b=被同词头遮蔽(见 shadowed_by) H1-H6 硬信号 S1-S7 软信号\n")
        f.write("layer\tsource\tgroup\tkind\tlocation\tcol\tord_idx\tword\treading\tmeaning\tword_len\t"
                "hit_units_hakubun\thit_units_golden\thit_units_night122\thit_units_book\thit_units_pair\t"
                "surfaced_units_runtime\tflags\tshadowed_by\n")

        def cl(s):
            return str(s).replace("\t", " ").replace("\r", " ").replace("\n", " ")

        for r in flagged:
            fl = []
            if r["l2a"]:
                fl.append("L2a")
            if r["l2b"]:
                fl.append("L2b")
            fl.extend(r["flags"])
            f.write("\t".join([
                r["layer"], r["src"], r["group"], r["kind"],
                "%s:%d" % (r["file"], r["line"]), str(r["col"]), str(r["idx"]),
                cl(r["word"]), cl(r["reading"]), cl(r["meaning"]), str(len(r["word"])),
                str(r["nh"]), str(r["nh_g"]["golden"]), str(r["nh_g"]["night122"]), str(r["nh_g"]["book"]),
                str(r["np"]), str(r["ncand"]), str(r["nk"]), str(r["nr"]), r["rt"], ";".join(fl),
                ("%s:%d 「%s」" % (recs[r["shadowed_by"]]["file"], recs[r["shadowed_by"]]["line"], recs[r["shadowed_by"]]["word"])) if r["l2b"] else "",
            ]) + "\n")
    print("list written: %d flagged rows" % len(flagged))

    # ---------------- C. 抽样 ----------------
    def fmt(r):
        return "  | %d | %s | %s:%d | 「%s」 | %s | %s | 白文命中单位 %d | R2 %s | %s |" % (
            r["idx"], r["src"], r["file"], r["line"], r["word"], r["reading"], r["meaning"][:36].replace("|", "/"),
            r["nh"], ("%s(候选%d/测%d)" % (r["rt"], r["ncand"], r["nk"])), r["layer"] or "-")

    out()
    out("=== C. 抽样（词库顺序＝_ORDERED_ALL 运行时查找顺序的序号 ord_idx） ===")
    out("  S1. 清单（至少命中一层）按词库顺序的前 20 条:")
    out("  | ord_idx | 来源 | 文件:行 | 词头 | 读法 | 释义 | 白文命中单位 | 运行时露出 | 层 |")
    out("  |---|---|---|---|---|---|---|---|---|")
    for r in flagged[:20]:
        out(fmt(r))
    out()
    N = len(flagged)
    out("  S2. 清单等距抽样 20 条（序号 round(i×(N-1)/19)，i=0..19；N=%d）:" % N)
    out("  | ord_idx | 来源 | 文件:行 | 词头 | 读法 | 释义 | 白文命中单位 | 运行时露出 | 层 |")
    out("  |---|---|---|---|---|---|---|---|---|")
    for i in range(20):
        j = int(round(i * (N - 1) / 19.0)) if N > 1 else 0
        out(fmt(flagged[j]))
    out()
    out("  S3. 全库按词库顺序的前 20 条（含层标记，供对照）:")
    out("  | ord_idx | 来源 | 文件:行 | 词头 | 读法 | 释义 | 白文命中单位 | 运行时露出 | 层 |")
    out("  |---|---|---|---|---|---|---|---|---|")
    for r in recs[:20]:
        out(fmt(r))
    out()
    out()
    out("  R2 定向明细: 有候选单位但在实测的候选单位里从未露出的条目（%d 条）:" % sum(1 for r in recs if r["R"]))
    for r in recs:
        if r["R"]:
            out("      %s:%d 「%s」 读=%s｜候选单位 %d／实测 %d｜层=%s"
                % (r["file"], r["line"], r["word"], r["reading"], r["ncand"], r["nk"], r["layer"] or "-"))
    out()
    out("结束 %s / 总耗时 %.1fs" % (time.strftime("%Y-%m-%d %H:%M:%S %z"), time.perf_counter() - clock0))


if __name__ == "__main__":
    main()
