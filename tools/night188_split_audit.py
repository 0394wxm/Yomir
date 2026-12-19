# -*- coding: utf-8 -*-
"""night188_split_audit.py — N188 复合词／专名「切分错误」审计＋保守白名单实测（merge 前提：先量后动）。

背景：merge_proper_nouns 只合并白名单 MERGE_WORDS 里的词（N188 审计时 21 个，审计后 22 个）。N34 曾把 15 个
复合词全局加入，1705 条实测净负（+0.10 avgDist，5 改善／25 变差），已回退——
长句树手术连带效应。本工具把「复合词被引擎拆开」的候选逐个量清楚：

  1 基线：现行 MERGE_WORDS 下 golden_4000 逐行现跑（复刻 _kundoku_result_for 的行级管线：
    ENGINE → merge_proper_nouns(words) → translate → style_fix_with_hakubun →
    normalize_shinjitai），并与 /api/kundoku 实际输出抽 60 行比对，确认复刻无误。
  2 挖候选：白文汉字连段里的 2〜3 字 n-gram，满足「出现在白文、書き下し文答案里保持
    连续、而现行输出里被拆开」；排除已在白名单的词。按被拆行数降序。
  3 逐词实测（筛选集＝golden_4000）：候选 c 并入白名单后只重跑含 c 的行，
    统计 改善／变差／不变 与 Δ 距离。保守入选＝至少 1 行改善且 **0 行变差**。
  4 交互作用：入选词合起来在 4000 上重跑全部受影响行，仍须 0 变差。
  5 留出复核（逐词）：golden_8165 里含该词、但不在 4000 行里的行没参与筛选。
    在留出行上出现变差的词剔除——4000 上的「0 变差」可能只是样本小。
  6 幸存词全量明细：8165 里含幸存词的全部行逐行前后对照；并核对该词在本地全语料
    （golden*.json／night122_results_*.json／import_pid_*/book.md）的去重行是否都在
    8165 内——都在则 8165 的逐行实测即全量检验。

隔离（照 tools/golden_live_check.py）：KANBUN_DB 指向一次性临时库、配额记账置空、
LLM 六变量剥离、HF 离线。不写任何归档、不改任何源文件。

输出：eval/night188_split_audit.txt（UTF-8）＋eval/night188_split_candidates.json
（两个文件含 kanbun.info 评测数据的派生内容＝N176 口径，本地保留、不入库）。
用法：python tools/night188_split_audit.py [候选上限，默认 80]
"""
import collections
import glob
import json
import os
import re
import sys
import tempfile
import time

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EV = os.path.join(ROOT, "eval")

_TMP = tempfile.mkdtemp(prefix="n188_split_")
os.environ["KANBUN_DB"] = os.path.join(_TMP, "n188.db")
for _k in ("KANBUN_LLM_API_KEY", "KANBUN_LLM_BASE_URL", "KANBUN_LLM_MODEL",
           "KANBUN_LLM_FALLBACK_BASE_URL", "KANBUN_LLM_FALLBACK_MODEL", "KANBUN_LLM_FALLBACK_API_KEY"):
    os.environ.pop(_k, None)
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
sys.path.insert(0, ROOT)

from backend import main as main_mod  # noqa: E402
import backend.db as dbmod  # noqa: E402
from backend.kundoku_rules import (  # noqa: E402
    MERGE_WORDS, merge_proper_nouns, normalize_shinjitai, style_fix_with_hakubun, is_kanji_char)

GOLDEN = os.path.join(EV, "golden_4000.json")
BASE = frozenset(MERGE_WORDS)


def norm(s):
    return re.sub(r"\s+", "", s or "")


def lev(a, b):
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def run_text(text, words):
    """复刻 _kundoku_result_for(text, merge=True, use_cache=True) ＋ 正字化（ortho=True）。
    不走 _SENT_CACHE（合并词表随 words 变）。"""
    kk_parts = []
    for ln in text.split("\n"):
        s = ln.strip()
        if not s:
            continue
        entry = main_mod.ENGINE(s)
        entry = merge_proper_nouns(entry, words=words)
        kk_parts.append(main_mod._extract_kakikudashi(__import__("udkundoku").translate(entry, raw=True)))
    kakikudashi = "\n".join(kk_parts)
    kakikudashi = style_fix_with_hakubun(kakikudashi, text)
    return normalize_shinjitai(kakikudashi)


def kanji_runs(text):
    runs, cur = [], []
    for c in text:
        if is_kanji_char(c):
            cur.append(c)
        else:
            if cur:
                runs.append("".join(cur))
            cur = []
    if cur:
        runs.append("".join(cur))
    return runs


def ngrams(text, sizes=(2, 3)):
    out = set()
    for run in kanji_runs(text):
        for n in sizes:
            for i in range(len(run) - n + 1):
                out.add(run[i:i + n])
    return out


def corpus_lines(words):
    """本地全语料里含 words 中任一词的去重行 → {行: [来源文件]}（照 night186_dead_audit.build_corpus）。"""
    seen = collections.defaultdict(list)

    def add(hakubun, name):
        for ln in hakubun.split("\n"):
            ln = ln.strip()
            if ln and any(c in ln for c in words) and name not in seen[ln]:
                seen[ln].append(name)

    for pat in ("golden*.json", "night122_results_*.json"):
        for p in sorted(glob.glob(os.path.join(EV, pat))):
            name = os.path.basename(p)
            if name.endswith("_stats.json"):
                continue
            try:
                rows = json.load(open(p, encoding="utf-8"))
            except Exception:
                continue
            if isinstance(rows, dict):
                rows = rows.get("results") or []
            if not rows or not isinstance(rows[0], dict) or "hakubun" not in rows[0]:
                continue
            for r in rows:
                add(r.get("hakubun") or "", name)
    for p in sorted(glob.glob(os.path.join(EV, "import_pid_*", "book.md"))):
        try:
            t = open(p, encoding="utf-8").read()
        except Exception:
            continue
        add(t, os.path.basename(os.path.dirname(p)) + "/book.md")
    return seen


def main():
    max_cand = int(sys.argv[1]) if len(sys.argv) > 1 else 80
    out = []
    A = out.append
    t0 = time.time()
    rows = json.load(open(GOLDEN, encoding="utf-8"))
    A("# N188 split audit — %s / golden_4000 %d 行 / MERGE_WORDS=%d" % (time.strftime("%Y-%m-%d %H:%M:%S"), len(rows), len(BASE)))

    main_mod._load_engine()
    assert main_mod.ENGINE is not None, main_mod.ENGINE_ERROR

    # ---- 1 基线 ----
    base_got, base_d = [], []
    for r in rows:
        g = run_text(r["hakubun"], BASE)
        base_got.append(g)
        base_d.append(lev(norm(g), norm(r["expected_kakikudashi"])))
    A("1 基线现跑：sum=%d avg=%.3f exact=%d/%d（%.0fs）"
      % (sum(base_d), sum(base_d) / len(rows), sum(1 for d in base_d if d == 0), len(rows), time.time() - t0))

    # 复刻校验：与 /api/kundoku 实际输出比对 60 行
    real = (dbmod.save_kundoku, dbmod.reserve_quota, dbmod.commit_quota, dbmod.release_quota)
    dbmod.save_kundoku = lambda *a, **k: 1
    dbmod.reserve_quota = lambda *a, **k: ("n188", 10 ** 9, 0, "")
    dbmod.commit_quota = lambda *a, **k: None
    dbmod.release_quota = lambda *a, **k: None
    try:
        from fastapi.testclient import TestClient
        with TestClient(main_mod.app) as client:
            mism = 0
            step = max(1, len(rows) // 60)
            for i in range(0, len(rows), step):
                api = client.post("/api/kundoku", json={"text": rows[i]["hakubun"]}).json().get("kakikudashi", "")
                if api != base_got[i]:
                    mism += 1
                    if mism <= 3:
                        A("   复刻不一致 id=%s api=%r repl=%r" % (rows[i]["id"], api[:60], base_got[i][:60]))
    finally:
        (dbmod.save_kundoku, dbmod.reserve_quota, dbmod.commit_quota, dbmod.release_quota) = real
    A("  复刻校验：抽 %d 行与 /api/kundoku 输出不一致 %d 行" % (len(range(0, len(rows), step)), mism))
    if mism:
        A("  ABORT: 复刻与生产路径不一致，后续数字不可信")
        open(os.path.join(EV, "night188_split_audit.txt"), "w", encoding="utf-8").write("\n".join(out) + "\n")
        return 2

    # ---- 2 挖候选 ----
    stat = collections.defaultdict(lambda: [0, 0, 0])   # c -> [含 c 的行, 答案连续, 被拆]
    for i, r in enumerate(rows):
        e = norm(r["expected_kakikudashi"])
        g = norm(base_got[i])
        for c in ngrams(r["hakubun"]):
            if c in BASE:
                continue
            st = stat[c]
            st[0] += 1
            if c in e:
                st[1] += 1
                if c not in g:
                    st[2] += 1
    cands = sorted(((c, s) for c, s in stat.items() if s[2] > 0), key=lambda x: (-x[1][2], -x[1][1], x[0]))
    A("2 候选：2〜3 字 n-gram 共 %d 个，其中「答案连续而被拆开」%d 个（按被拆行数降序，取前 %d 实测）"
      % (len(stat), len(cands), min(max_cand, len(cands))))

    # ---- 3 逐词实测 ----
    rows_of = collections.defaultdict(list)
    for i, r in enumerate(rows):
        for c in ngrams(r["hakubun"]):
            rows_of[c].append(i)
    results = []
    for c, (n_h, n_exp, n_split) in cands[:max_cand]:
        aff = rows_of[c]
        imp = worse = same = 0
        delta = 0
        fixed = 0
        worse_rows = []
        for i in aff:
            g1 = run_text(rows[i]["hakubun"], BASE | {c})
            d1 = lev(norm(g1), norm(rows[i]["expected_kakikudashi"]))
            dd = d1 - base_d[i]
            delta += dd
            if dd < 0:
                imp += 1
            elif dd > 0:
                worse += 1
                worse_rows.append((rows[i]["id"], base_d[i], d1))
            else:
                same += 1
            if c in norm(g1) and c not in norm(base_got[i]):
                fixed += 1
        results.append({"cand": c, "rows": n_h, "exp_contig": n_exp, "split": n_split,
                        "improved": imp, "worse": worse, "same": same, "delta": delta, "fixed": fixed,
                        "worse_rows": worse_rows})
    results.sort(key=lambda x: (-x["improved"], x["worse"], x["delta"]))
    A("3 逐词实测（候选 | 含词行 | 被拆行 | 改善 | 变差 | Δ距离 | 拆开被接上）")
    for x in results:
        A("   %-6s | %3d | %3d | 改善 %2d | 变差 %2d | Δ %+4d | 接上 %2d %s"
          % (x["cand"], x["rows"], x["split"], x["improved"], x["worse"], x["delta"], x["fixed"],
             "" if x["worse"] == 0 else "  变差行: %s" % (x["worse_rows"][:4],)))
    acc = [x["cand"] for x in results if x["improved"] >= 1 and x["worse"] == 0]
    net_pos = [x for x in results if x["delta"] < 0]
    A("  保守入选（≥1 改善且 0 变差）：%d 个 %r" % (len(acc), acc))
    A("  净改善（Δ<0，含变差行）：%d 个 %s" % (len(net_pos), [(x["cand"], x["delta"], x["worse"]) for x in net_pos]))
    A("  实测 0 变化：%d 个" % sum(1 for x in results if x["improved"] == 0 and x["worse"] == 0))

    def show(cid, d0, d1, hb, g0, g1, exp):
        A("   %s %d→%d｜白文 %s" % (cid, d0, d1, hb[:40].replace("\n", "⏎")))
        A("      旧 %s" % g0[:70].replace("\n", "⏎"))
        A("      新 %s" % g1[:70].replace("\n", "⏎"))
        A("      答 %s" % exp[:70].replace("\n", "⏎"))

    big = json.load(open(os.path.join(EV, "golden_8165.json"), encoding="utf-8"))
    idx4k = {r["id"]: i for i, r in enumerate(rows)}
    holdout, survivors = {}, []

    # ---- 4 交互作用（筛选集 4000）----
    if acc:
        words = BASE | set(acc)
        aff_all = sorted({i for c in acc for i in rows_of[c]})
        imp = worse = 0
        delta = 0
        worse_rows = []
        changed = []
        new_d = list(base_d)
        for i in aff_all:
            g1 = run_text(rows[i]["hakubun"], words)
            d1 = lev(norm(g1), norm(rows[i]["expected_kakikudashi"]))
            new_d[i] = d1
            dd = d1 - base_d[i]
            delta += dd
            if dd < 0:
                imp += 1
            elif dd > 0:
                worse += 1
                worse_rows.append((rows[i]["id"], base_d[i], d1))
            if g1 != base_got[i]:
                changed.append((rows[i]["id"], base_d[i], d1, rows[i]["hakubun"], base_got[i], g1,
                                rows[i]["expected_kakikudashi"]))
        A("4 入选词合并后在 4000 上重跑受影响 %d 行：改善 %d／变差 %d／Δ %+d %s"
          % (len(aff_all), imp, worse, delta, "" if not worse else "变差行: %r" % (worse_rows[:6],)))
        A("  4000 口径（只重跑了受影响行，其余行不含入选词）：sum %d→%d avg %.3f→%.3f exact %d→%d"
          % (sum(base_d), sum(new_d), sum(base_d) / len(rows), sum(new_d) / len(rows),
             sum(1 for d in base_d if d == 0), sum(1 for d in new_d if d == 0)))

        # ---- 5 留出复核（逐词）：8165 里含该词、但不在 4000 行里的行 ----
        base_cache = {}

        def base_of(r):
            if r["id"] not in base_cache:
                g0 = run_text(r["hakubun"], BASE)
                base_cache[r["id"]] = (g0, lev(norm(g0), norm(r["expected_kakikudashi"])))
            return base_cache[r["id"]]

        A("5 留出复核（逐词）：golden_8165 里含该词、且不在 4000 行里的行（没参与筛选）")
        for c in acc:
            held = [r for r in big if r["id"] not in idx4k and c in r["hakubun"]]
            h_imp = h_worse = h_delta = 0
            bad = []
            for r in held:
                g0, d0 = base_of(r)
                g1 = run_text(r["hakubun"], BASE | {c})
                d1 = lev(norm(g1), norm(r["expected_kakikudashi"]))
                dd = d1 - d0
                h_delta += dd
                if dd < 0:
                    h_imp += 1
                elif dd > 0:
                    h_worse += 1
                    bad.append(r["id"])
                    show("%s ✗" % r["id"], d0, d1, r["hakubun"], g0, g1, r["expected_kakikudashi"])
            holdout[c] = {"rows": len(held), "improved": h_imp, "worse": h_worse, "delta": h_delta,
                          "worse_ids": bad}
            A("   %s 留出 %d 行：改善 %d／变差 %d／Δ %+d" % (c, len(held), h_imp, h_worse, h_delta))
            if h_worse == 0 and h_imp >= 1:
                survivors.append(c)
            else:
                A("      → 剔除：4000 上的 0 变差没有带到留出行")
        A("  留出集仍 0 变差：%d 个 %r" % (len(survivors), survivors))

        # ---- 6 幸存词全量明细 ----
        if survivors:
            words2 = BASE | set(survivors)
            aff = [r for r in big if any(c in r["hakubun"] for c in survivors)]
            imp = worse = 0
            delta = 0
            n_changed = 0
            for r in aff:
                if r["id"] in idx4k:
                    i = idx4k[r["id"]]
                    g0, d0 = base_got[i], base_d[i]
                else:
                    g0, d0 = base_of(r)
                g1 = run_text(r["hakubun"], words2)
                d1 = lev(norm(g1), norm(r["expected_kakikudashi"]))
                dd = d1 - d0
                delta += dd
                if dd < 0:
                    imp += 1
                elif dd > 0:
                    worse += 1
                if g0 != g1:
                    n_changed += 1
                show("%s%s" % (r["id"], "" if dd >= 0 else " ✓"), d0, d1, r["hakubun"], g0, g1,
                     r["expected_kakikudashi"])
            A("6 幸存词 %r 合并后，golden_8165 里含词的全部 %d 行：输出变化 %d／改善 %d／变差 %d／Δ %+d"
              % (survivors, len(aff), n_changed, imp, worse, delta))

            # 本地全语料的去重行是否都在 8165 内（管线按行独立，行级等价即覆盖）
            lines_big = {ln.strip() for r in big for ln in r["hakubun"].split("\n") if ln.strip()}
            seen = corpus_lines(survivors)
            outside = sorted(ln for ln in seen if ln not in lines_big)
            A("  全语料覆盖：含词的去重行 %d 个，其中 %d 个在 golden_8165 内（带答案实测）；8165 外 %d 个 %s"
              % (len(seen), len(seen) - len(outside), len(outside),
                 "→ 8165 的逐行实测即全量检验" if not outside else ""))
            for ln in outside:
                g0 = run_text(ln, BASE)
                g1 = run_text(ln, words2)
                A("   [8165 外・无答案] %s" % ln[:40].replace("\n", "⏎"))
                A("      旧 %s" % g0[:70].replace("\n", "⏎"))
                A("      新 %s" % g1[:70].replace("\n", "⏎"))
            A("  结论：%s" % ("建议把 %r 加入 MERGE_WORDS" % survivors if worse == 0 and delta < 0
                             else "不建议加入（全量明细里有变差行）"))
    else:
        A("4 无保守入选词——MERGE_WORDS 不建议改动（净负与 N34 结论一致：全局合并的连带效应）")
    A("# elapsed %.0fs" % (time.time() - t0))
    text = "\n".join(out) + "\n"
    open(os.path.join(EV, "night188_split_audit.txt"), "w", encoding="utf-8").write(text)
    json.dump({"baseline": {"sum": sum(base_d), "avg": sum(base_d) / len(rows),
                            "exact": sum(1 for d in base_d if d == 0), "n": len(rows)},
               "candidates_total": len(stat), "candidates_split": len(cands), "results": results,
               "accepted": acc, "holdout": holdout, "survivors": survivors},
              open(os.path.join(EV, "night188_split_candidates.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
