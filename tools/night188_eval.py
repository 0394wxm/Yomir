# -*- coding: utf-8 -*-
"""night188_eval.py — N188 白名单加「年年」前后的 golden 真跑归档（N122 方法论克隆・TestClient 完整链）。

背景：最新归档是 night122（4000 sum 53813）。N123〜N187 的规则改动都没再产归档
（登记口径一直是「归档源维持 night122」），现行代码在 4000 上现跑已是 sum 53786。
N188 要动 MERGE_WORDS，night122 归档不能当改动前基线用，所以同一工具跑两遍：

  pre  （改白名单之前）：写 eval/night188_pre_results_{4000,8165}.json＝N186 提交点的现行输出；
       同时打印与 night122 归档的逐行差分（N123 以来的累积漂移，只记录、不断言）。
  post （改白名单之后）：写 eval/night188_results_{4000,8165}.json，对照 pre 归档断言：
         输出变化的行恰为 N188_SPLIT_DELTAS 里属于本口径的行、每行距离降幅一致、0 行变差、
         其余行的 udkundoku_kakikudashi／edit_distance／exact_match 逐项相同、error 0、exact 数不变。
       不一致 → EXIT 2・归档不写出（先查实现，不改 expected）。

N188_SPLIT_DELTAS 来自 tools/night188_split_audit.py（eval/night188_split_audit.txt 第 6 步）：
golden_8165 里含「年年」的 11 行，7 行输出变化、全部改善、Δ 合计 −11（4000 内 4 行・Δ−5）。

隔离同 tools/golden_live_check.py：临时库・配额记账置空・LLM 六变量剥离・HF 离线。
归档是 kanbun.info 评测数据的派生物＝N176 口径，本地保留、不入库。

用法: python -I tools/night188_eval.py pre|post 4000|8165
"""
import json
import os
import re
import sys
import tempfile
import time

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EV = os.path.join(ROOT, "eval")

_TMP = tempfile.mkdtemp(prefix="n188_eval_")
os.environ["KANBUN_DB"] = os.path.join(_TMP, "n188.db")
for _k in ("KANBUN_LLM_API_KEY", "KANBUN_LLM_BASE_URL", "KANBUN_LLM_MODEL",
           "KANBUN_LLM_FALLBACK_BASE_URL", "KANBUN_LLM_FALLBACK_MODEL", "KANBUN_LLM_FALLBACK_API_KEY"):
    os.environ.pop(_k, None)
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
sys.path.insert(0, ROOT)

SET_N = {"4000": 4000, "8165": 8165}
N188_SPLIT_DELTAS = {   # id → 距离变化（负＝改善）
    "toushisen202-3": -1, "toushisen033-8": -1, "toushisen042-3": -2, "toushisen043-10": -1,
    "toushisen454-2": -2, "toushisen442-3": -2, "toushisen016-52": -2,
}
# 改动前基线（pre 实跑值；4000 与 night188_split_audit.txt 第 1 步的 sum 一致）
PRE_SUM = {"4000": 53786, "8165": 109931}
LABEL_PRE = "N188 pre：MERGE_WORDS 加「年年」之前（N186 提交点 6afc3a4 的现行输出）"
LABEL_POST = "N188：MERGE_WORDS 加「年年」（春風・今年は留出集で変差行あり・不採用）"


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


def run_set(golden):
    from fastapi.testclient import TestClient
    from backend.main import app
    import backend.db as dbmod

    results = []
    t0 = time.time()
    real = (dbmod.save_kundoku, dbmod.reserve_quota, dbmod.commit_quota, dbmod.release_quota)
    dbmod.save_kundoku = lambda *a, **k: 1
    dbmod.reserve_quota = lambda *a, **k: ("n188", 10 ** 9, 0, "")
    dbmod.commit_quota = lambda *a, **k: None
    dbmod.release_quota = lambda *a, **k: None
    try:
        with TestClient(app) as client:
            for i, g in enumerate(golden, 1):
                r = client.post("/api/kundoku", json={"text": g["hakubun"]})
                if r.status_code != 200:
                    results.append({"id": g["id"], "source_url": g.get("source_url", ""),
                                    "hakubun": g["hakubun"],
                                    "expected_kakikudashi": g["expected_kakikudashi"],
                                    "udkundoku_kakikudashi": None,
                                    "edit_distance": None, "exact_match": False,
                                    "error": repr(r.text)[:200]})
                    continue
                got = r.json().get("kakikudashi", "")
                a, b = norm(got), norm(g["expected_kakikudashi"])
                results.append({
                    "id": g["id"], "source_url": g.get("source_url", ""),
                    "hakubun": g["hakubun"],
                    "expected_kakikudashi": g["expected_kakikudashi"],
                    "udkundoku_kakikudashi": got,
                    "edit_distance": lev(a, b),
                    "exact_match": a == b,
                })
                if i % 1000 == 0:
                    print("  %d/%d (%.0fs)" % (i, len(golden), time.time() - t0), flush=True)
    finally:
        (dbmod.save_kundoku, dbmod.reserve_quota, dbmod.commit_quota, dbmod.release_quota) = real
    return results


def summarize(results, n):
    ok = [r for r in results if r["edit_distance"] is not None]
    total = sum(r["edit_distance"] for r in ok)
    return {"n": n, "errors": len(results) - len(ok),
            "exact": sum(1 for r in ok if r["exact_match"]),
            "sum_edit_distance": total,
            "avg_edit_distance": round(total / len(ok), 3) if ok else None}


def diff_rows(results, base_rows):
    """逐行比对（id・输出・距离・exact）→ {id: (旧距离, 新距离)}。"""
    assert [r["id"] for r in results] == [b["id"] for b in base_rows], "行序／id 与对照归档不一致"
    keys = ("id", "udkundoku_kakikudashi", "edit_distance", "exact_match")
    return {r["id"]: (b["edit_distance"], r["edit_distance"])
            for r, b in zip(results, base_rows)
            if {k: r.get(k) for k in keys} != {k: b.get(k) for k in keys}}


def load_archive(name):
    return json.load(open(os.path.join(EV, name), encoding="utf-8"))


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ("pre", "post") or sys.argv[2] not in SET_N:
        print(__doc__)
        return 2
    mode, name = sys.argv[1], sys.argv[2]
    n = SET_N[name]
    golden = json.load(open(os.path.join(EV, "golden_%s.json" % name), encoding="utf-8"))
    assert len(golden) == n, "golden_%s 条数 %d != %d" % (name, len(golden), n)
    print("golden_%s %d 行｜模式 %s" % (name, n, mode), flush=True)

    results = run_set(golden)
    s = summarize(results, n)
    print("engine OK %d / error %d | 精确 %d/%d | avgDist %.3f | sum %d"
          % (s["n"] - s["errors"], s["errors"], s["exact"], n, s["avg_edit_distance"],
             s["sum_edit_distance"]), flush=True)

    # 与 night122 归档的逐行差分：N123 以来的累积漂移，只记录
    n122 = load_archive("night122_results_%s.json" % name)
    d122 = diff_rows(results, n122["results"])
    worse122 = sorted(i for i, (a, b) in d122.items() if b > a)
    better122 = sorted(i for i, (a, b) in d122.items() if b < a)
    same122 = sorted(i for i, (a, b) in d122.items() if a == b)
    print("vs night122 归档（sum %d）：输出不同的行 %d（距离下降 %d・上升 %d・距离不变 %d）"
          % (n122["summary"]["sum_edit_distance"], len(d122), len(better122), len(worse122), len(same122)),
          flush=True)
    print("  距离上升的行: %s" % [(i,) + d122[i] for i in worse122], flush=True)

    fails = []
    if s["errors"] != 0:
        fails.append("error %d != 0" % s["errors"])
    summary_extra = {"label": LABEL_PRE if mode == "pre" else LABEL_POST,
                     "diff_vs_night122": {"changed": len(d122), "better": len(better122),
                                          "worse": len(worse122), "same_distance": len(same122),
                                          "worse_ids": worse122}}
    if mode == "post":
        pre = load_archive("night188_pre_results_%s.json" % name)
        ps = pre["summary"]
        dpre = diff_rows(results, pre["results"])
        ids = {g["id"] for g in golden}
        expect_ids = sorted(i for i in N188_SPLIT_DELTAS if i in ids)
        expect_delta = sum(N188_SPLIT_DELTAS[i] for i in expect_ids)
        got_delta = sum(b - a for a, b in dpre.values())
        print("vs pre 归档（sum %d・exact %d）：输出变化的行 %d %s | Δ距离 %+d"
              % (ps["sum_edit_distance"], ps["exact"], len(dpre),
                 [(i,) + dpre[i] for i in sorted(dpre)], got_delta), flush=True)
        if sorted(dpre) != expect_ids:
            fails.append("变化行集合 %s != 期待 %s（计划外／欠缺）" % (sorted(dpre), expect_ids))
        for i in sorted(dpre):
            if i in N188_SPLIT_DELTAS and dpre[i][1] - dpre[i][0] != N188_SPLIT_DELTAS[i]:
                fails.append("%s 距离变化 %+d != 期待 %+d" % (i, dpre[i][1] - dpre[i][0],
                                                           N188_SPLIT_DELTAS[i]))
        if any(b > a for a, b in dpre.values()):
            fails.append("有变差行: %s" % sorted(i for i, (a, b) in dpre.items() if b > a))
        if s["sum_edit_distance"] != ps["sum_edit_distance"] + expect_delta:
            fails.append("sum %d != pre %d %+d（期待 %+d）"
                         % (s["sum_edit_distance"], ps["sum_edit_distance"], got_delta, expect_delta))
        if s["exact"] != ps["exact"]:
            fails.append("exact %d != pre %d" % (s["exact"], ps["exact"]))
        summary_extra["changed_ids_vs_pre"] = sorted(dpre)
        summary_extra["changed_d_vs_pre"] = ["%s|%d→%d" % (i, dpre[i][0], dpre[i][1]) for i in sorted(dpre)]
        summary_extra["sum_pre"] = ps["sum_edit_distance"]
    else:
        if PRE_SUM[name] is not None and s["sum_edit_distance"] != PRE_SUM[name]:
            fails.append("pre sum %d != 记录值 %d" % (s["sum_edit_distance"], PRE_SUM[name]))

    if fails:
        print("\n[FAIL] 断言不通过（先查实现，不改 expected）・归档不写出:", flush=True)
        for f in fails:
            print("  - %s" % f, flush=True)
        return 2

    archive = {"total": n, "results": results, "summary": dict(s, **summary_extra)}
    out_path = os.path.join(EV, "night188%s_results_%s.json" % ("" if mode == "post" else "_pre", name))
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(archive, f, ensure_ascii=False, indent=1)
    print("\n[OK] archive written: %s" % out_path, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
