# -*- coding: utf-8 -*-
"""n164_golden_live.py — Night 164 只读：引擎现跑 golden_4000 / golden_8165，与 night122 归档逐行比对。

口径与 tools/night135_golden_vs_n122.py 相同（TestClient 全链、norm 后 Levenshtein、逐行比
id / udkundoku_kakikudashi / edit_distance / exact_match；不写任何归档）。差异只有三点：
  1. KANBUN_DB 先指到一次性临时库——N162 起 /api/kundoku 会写配额表，不隔离就会写仓库根 kanbun.db；
  2. 配额记账（reserve/commit/release）在本进程里置空——访客日配额 5000 字，golden 跑几百行就会 429，
     而 429 与训读输出无关；训读链路（引擎→规则链→正字化）原样走；
  3. LLM 六个环境变量先剥离——保证离线口径、不发生对外请求。
用法: python eval/n164_golden_live.py <out.txt> <4000|8165>
退出码: 0 = 与 night122 归档 diff 0；2 = 有漂移。
"""
import json
import os
import re
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EV = os.path.join(ROOT, "eval")

out_path, which = sys.argv[1], sys.argv[2]
assert which in ("4000", "8165"), which

_TMP = tempfile.mkdtemp(prefix="n164_golden_live_")
os.environ["KANBUN_DB"] = os.path.join(_TMP, "golden_live.db")
for _k in ("KANBUN_LLM_API_KEY", "KANBUN_LLM_BASE_URL", "KANBUN_LLM_MODEL",
           "KANBUN_LLM_FALLBACK_BASE_URL", "KANBUN_LLM_FALLBACK_MODEL", "KANBUN_LLM_FALLBACK_API_KEY"):
    os.environ.pop(_k, None)
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
sys.path.insert(0, ROOT)

from fastapi.testclient import TestClient  # noqa: E402
from backend.main import app  # noqa: E402
import backend.db as dbmod  # noqa: E402

KEYS = ("id", "udkundoku_kakikudashi", "edit_distance", "exact_match")
log = ["# Night164 golden live rerun vs night122 archive",
       "# start: %s" % time.strftime("%Y-%m-%d %H:%M:%S %z"),
       "# set: golden_%s.json vs night122_results_%s.json" % (which, which),
       "# KANBUN_DB: <temp>/%s" % os.path.basename(os.environ["KANBUN_DB"])]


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
    golden = json.load(open(os.path.join(EV, "golden_%s.json" % which), encoding="utf-8"))
    n122 = json.load(open(os.path.join(EV, "night122_results_%s.json" % which), encoding="utf-8"))["results"]
    assert len(golden) == len(n122), "length mismatch %d vs %d" % (len(golden), len(n122))

    results = []
    diffs = 0
    status = {}
    t0 = time.time()
    real = (dbmod.save_kundoku, dbmod.reserve_quota, dbmod.commit_quota, dbmod.release_quota)
    dbmod.save_kundoku = lambda *a, **k: 1
    dbmod.reserve_quota = lambda *a, **k: ("n164-golden-live", 10 ** 9, 0, "")
    dbmod.commit_quota = lambda *a, **k: None
    dbmod.release_quota = lambda *a, **k: None
    try:
        with TestClient(app) as client:
            for i, g in enumerate(golden, 1):
                r = client.post("/api/kundoku", json={"text": g["hakubun"]})
                status[r.status_code] = status.get(r.status_code, 0) + 1
                if r.status_code != 200:
                    cur_r = {"id": g["id"], "udkundoku_kakikudashi": None,
                             "edit_distance": None, "exact_match": False}
                else:
                    got = r.json().get("kakikudashi", "")
                    a, b = norm(got), norm(g["expected_kakikudashi"])
                    cur_r = {"id": g["id"], "udkundoku_kakikudashi": got,
                             "edit_distance": lev(a, b), "exact_match": a == b}
                results.append(cur_r)
                a122 = n122[i - 1]
                bad = [k for k in KEYS if cur_r.get(k) != a122.get(k)]
                if bad:
                    diffs += 1
                    if diffs <= 10:
                        log.append("  DIFF row %d id=%s keys=%s: night122=%r current=%r"
                                   % (i, cur_r["id"], bad,
                                      [a122.get(k) for k in bad], [cur_r.get(k) for k in bad]))
                if i % 1000 == 0:
                    log.append("  %d/%d (%.0fs) diffs so far=%d" % (i, len(golden), time.time() - t0, diffs))
    finally:
        (dbmod.save_kundoku, dbmod.reserve_quota, dbmod.commit_quota, dbmod.release_quota) = real

    ok = [r for r in results if r["edit_distance"] is not None]
    n = len(ok)
    exact = sum(1 for r in ok if r["exact_match"])
    total_sum = sum(r["edit_distance"] for r in ok)
    avg = (total_sum / n) if n else float("nan")
    sm = json.load(open(os.path.join(EV, "night122_results_%s.json" % which), encoding="utf-8")).get("summary")
    log.append("HTTP status counts: %r" % (status,))
    log.append("golden_%s LIVE: engine OK %d / error %d / exact %d/%d / avgDist %.3f / sum %d / diffs vs night122=%d"
               % (which, n, len(results) - n, exact, n, avg, total_sum, diffs))
    log.append("night122_%s archive summary: %r" % (which, sm))
    log.append("# elapsed: %.1fs" % (time.time() - t0))
    log.append("RESULT: %s" % ("PASS (diff 0)" if diffs == 0 else "FAIL (drift)"))
    open(out_path, "w", encoding="utf-8", newline="\n").write("\n".join(log) + "\n")
    return 0 if diffs == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
