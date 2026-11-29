# -*- coding: utf-8 -*-
"""night128_eval_4000.py — N128 合并夜の golden_4000 全量真跑（TestClient 完整链・
assert-only・不写任何归档）。

night125_eval_4000.py 方法论克隆（N114 eval クロン同款・ファイル名 token を
night128 に交換・基线は night122 归档のまま・sum 断言維持・
归档書き出し無し）。
合并夜期待＝N126（night126-oldaccounts-decision 報告-only＝backend blob 級
diff 0）＋N127（night127-dead-entries-impl 死条目 2 条削除＝golden_8165
语形 0 命中・出力零影響の実測ずみ）合流後 → night122 归档そのまま：
  - vs night122_results_4000.json 全行 byte-identical（4 鍵 dict 比較・diff 0 行）
  - avgDist 13.453／exact 24／error 0／sum 53813（N122 毋系 follow entry 収録口径）
不一致 → 即停止（EXIT 2）。
用法: python -I tools/night128_eval_4000.py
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

EXPECT = {"avg": 13.453, "avg_tol": 0.002, "exact": 24, "errors": 0, "sum": 53813,
          "diff": 0}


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
    golden = json.load(open(os.path.join(EV, "golden_4000.json"), encoding="utf-8"))
    base_doc = json.load(open(os.path.join(EV, "night122_results_4000.json"),
                              encoding="utf-8"))
    base = base_doc["results"]
    assert len(golden) == 4000 and len(base) == 4000
    assert [g["id"] for g in golden] == [b["id"] for b in base], \
        "golden 与 night122 归档行序不一致"
    s = base_doc["summary"]
    assert abs(s["avg_edit_distance"] - 13.453) < 5e-4 and s["exact"] == 24 and \
        s["errors"] == 0, "night122 归档 summary %s != 13.453/24/0" % s
    base_sum = sum(b["edit_distance"] for b in base if b["edit_distance"] is not None)
    assert base_sum == 53813, "night122 归档 sum %s != 53813" % base_sum
    print("golden_4000 %d | 基线 night122_results_4000.json（avgDist %.3f / exact %d / error %d / sum %d）"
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

    # ---- diff vs night122 归档（合并夜＝N122 口径そのまま → 全行 byte-identical） ----
    keys = ("id", "udkundoku_kakikudashi", "edit_distance", "exact_match")
    diffs = [r["id"] for r, b in zip(results, base)
             if {k: r.get(k) for k in keys} != {k: b.get(k) for k in keys}]

    print("\n=== night128_eval_4000（合并夜 N126+N127 合流後・基线 night122 归档） ===", flush=True)
    print("engine OK %d / error %d | 精确 %d/%d | avgDist %.3f | sum %d"
          % (n, errors, exact, n, avg, total_sum), flush=True)
    print("diff %d 行 %s（期待 0＝vs night122 全行 byte-identical）" % (len(diffs), diffs[:8]),
          flush=True)

    fails = []
    if errors != EXPECT["errors"]:
        fails.append("error %d != %d" % (errors, EXPECT["errors"]))
    if exact != EXPECT["exact"]:
        fails.append("exact %d != %d" % (exact, EXPECT["exact"]))
    if avg is None or abs(avg - EXPECT["avg"]) > EXPECT["avg_tol"]:
        fails.append("avgDist %.3f != 期待 %.3f±%.3f" % (avg, EXPECT["avg"], EXPECT["avg_tol"]))
    if total_sum != EXPECT["sum"]:
        fails.append("sum %d != %d（Δ%+d・期待 0）" % (total_sum, EXPECT["sum"],
                                                      total_sum - base_sum))
    if len(diffs) != EXPECT["diff"]:
        fails.append("diff %d 行 != 0 行（合并計画外变差）: %s" % (len(diffs), diffs[:8]))
    if fails:
        print("\n[FAIL] 断言不通过（先查实现，不改 expected）:", flush=True)
        for f in fails:
            print("  - %s" % f, flush=True)
        sys.exit(2)
    print("\n[OK] golden_4000 真跑＝vs night122 全行 byte-identical（diff 0 行）"
          "／avgDist %.3f / exact %d / error 0 / sum %d" % (avg, exact, total_sum), flush=True)
    print("assert-only: no archive written（night122_results_4000.json 维持＝N112/N117/N120/N123/N125 先例）",
          flush=True)


if __name__ == "__main__":
    main()
