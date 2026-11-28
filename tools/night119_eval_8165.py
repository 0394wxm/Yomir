# -*- coding: utf-8 -*-
"""night119_eval_8165.py — N119 実施夜の golden_8165 全量真跑（TestClient 完整链・
Rule V 収録後の新归档産生）。

night117_eval_8165.py 方法论克隆（N114 eval クロン同款・基线＝night116 归档）。
実施夜期待（N118 §3.3 回帰预期の実跑確認・比較基线＝night116 归档）：
  - vs night116_results_8165.json diff 恰 3 行（enjaku-3 12→11・shiwaonore-2 51→50・
    shika-1 77→76・計画外 0・欠落 0＝4000 口径と同一集合）
  - avgDist 13.454 維持（sum 109852→109849）／exact 30／error 0
  - 新归档 eval/night119_results_8165.json を書き出す（night116_results_8165.json
    は読み専用＝禁覆写）
不一致 → 即停止（EXIT 2・归档不書き出し）。
用法: python -I tools/night119_eval_8165.py
"""
import json
import os
import re
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
EV = os.path.join(ROOT, "eval")

EXPECT = {"avg": 13.454, "avg_tol": 0.002, "exact": 30, "errors": 0,
          "sum": 109849,
          "diff_ids": ["enjaku-3", "shika-1", "shiwaonore-2"],
          "diff_d": {"enjaku-3": (12, 11), "shika-1": (77, 76), "shiwaonore-2": (51, 50)}}
LABEL = "N119 Rule V（項 7 嗟や→嗟乎・収録線破线拍板）収録後 golden_8165"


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


def main():
    golden = json.load(open(os.path.join(EV, "golden_8165.json"), encoding="utf-8"))
    base_doc = json.load(open(os.path.join(EV, "night116_results_8165.json"),
                              encoding="utf-8"))
    base = base_doc["results"]
    assert len(golden) == 8165 and len(base) == 8165
    assert [g["id"] for g in golden] == [b["id"] for b in base], \
        "golden 与 night116 归档行序不一致"
    s = base_doc["summary"]
    assert abs(s["avg_edit_distance"] - 13.454) < 5e-4 and s["exact"] == 30 and \
        s["errors"] == 0, "night116 归档 summary %s != 13.454/30/0" % s
    base_sum = sum(b["edit_distance"] for b in base if b["edit_distance"] is not None)
    assert base_sum == 109852, "night116 归档 sum %s != 109852" % base_sum
    base_of = {b["id"]: b for b in base}
    print("golden_8165 %d | 基线 night116_results_8165.json（avgDist %.3f / exact %d / error %d / sum %d）"
          % (len(golden), s["avg_edit_distance"], s["exact"], s["errors"], base_sum), flush=True)

    from fastapi.testclient import TestClient
    from backend.main import app
    import backend.db as dbmod

    results = []
    t0 = time.time()
    with TestClient(app) as client:
        real = dbmod.save_kundoku
        dbmod.save_kundoku = lambda *a, **k: 1
        try:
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
            dbmod.save_kundoku = real

    ok = [r for r in results if r["edit_distance"] is not None]
    n = len(ok)
    exact = sum(1 for r in ok if r["exact_match"])
    total_sum = sum(r["edit_distance"] for r in ok)
    avg = round(total_sum / n, 3) if n else None
    errors = len(results) - n

    # ---- diff vs night116 归档（実施夜＝diff 恰 3 行の計画内改写・4000 口径と同一集合） ----
    keys = ("id", "udkundoku_kakikudashi", "edit_distance", "exact_match")
    diffs = [r["id"] for r, b in zip(results, base)
             if {k: r.get(k) for k in keys} != {k: b.get(k) for k in keys}]
    d_detail = {rid: (base_of[rid]["edit_distance"],
                      next(r["edit_distance"] for r in results if r["id"] == rid))
                for rid in diffs}

    print("\n=== night119_eval_8165（実施夜 Rule V 収録後・基线 night116 归档） ===", flush=True)
    print("engine OK %d / error %d | 精确 %d/%d | avgDist %.3f | sum %d"
          % (n, errors, exact, n, avg, total_sum), flush=True)
    print("diff %d 行 %s | d 変化 %s" % (len(diffs), diffs, d_detail), flush=True)

    fails = []
    if errors != EXPECT["errors"]:
        fails.append("error %d != %d" % (errors, EXPECT["errors"]))
    if exact != EXPECT["exact"]:
        fails.append("exact %d != %d" % (exact, EXPECT["exact"]))
    if avg is None or abs(avg - EXPECT["avg"]) > EXPECT["avg_tol"]:
        fails.append("avgDist %.3f != 期待 %.3f±%.3f" % (avg, EXPECT["avg"], EXPECT["avg_tol"]))
    if total_sum != EXPECT["sum"]:
        fails.append("sum %d != %d（Δ%+d・期待 −3）" % (total_sum, EXPECT["sum"],
                                                       total_sum - base_sum))
    if sorted(diffs) != sorted(EXPECT["diff_ids"]):
        fails.append("diff 行集合 %s != 期待 3 行（計画外/欠落）" % (sorted(diffs),))
    for rid, (bd, nd) in EXPECT["diff_d"].items():
        got_pair = d_detail.get(rid)
        if got_pair != (bd, nd):
            fails.append("%s d %s != 期待 (%d, %d)" % (rid, got_pair, bd, nd))
    if fails:
        print("\n[FAIL] 断言不通过（先查实现，不改 expected）・归档不書き出し:", flush=True)
        for f in fails:
            print("  - %s" % f, flush=True)
        sys.exit(2)

    archive = {"total": 8165, "results": results,
               "summary": {"n": 8165, "errors": errors, "exact": exact,
                           "avg_edit_distance": avg,
                           "sum_edit_distance": total_sum,
                           "expect": {"avg": EXPECT["avg"], "exact": EXPECT["exact"],
                                      "errors": EXPECT["errors"], "sum": EXPECT["sum"]},
                           "label": LABEL,
                           "changed_ids_vs_n116": sorted(diffs),
                           "changed_d_vs_n116": ["%s|%d→%d" % (rid, d_detail[rid][0],
                                                               d_detail[rid][1])
                                                 for rid in sorted(diffs)]}}
    out_path = os.path.join(EV, "night119_results_8165.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(archive, f, ensure_ascii=False, indent=1)
    print("\n[OK] golden_8165 真跑＝vs night116 diff 恰 3 行（計画内改写のみ）"
          "／avgDist %.3f（維持）/ exact %d / error 0 / sum %d（109852→%d・Δ−3）"
          % (avg, exact, total_sum, total_sum), flush=True)
    print("archive written: %s（night116_results_8165.json は読み専用・未触）" % out_path,
          flush=True)


if __name__ == "__main__":
    main()
