# -*- coding: utf-8 -*-
"""n166_night135_probe.py — Night 166 只读探针：实测 tools/night135_golden_vs_n122.py 在 N162 配额上线后的行为。

N164 §7-7 留下的「读代码推断、未实跑」：访客日配额 5000 字（backend/db.py:538-540）会让这个工具
跑几百行就被 429。本探针原样调用该工具的 main()，只做两处外部处理：
  1. KANBUN_DB 先指到一次性临时库——工具本身不隔离数据库，不这么做会写仓库根 kanbun.db 的配额表；
  2. 剥离 6 个 KANBUN_LLM_* 变量，保证离线。
另包一层 TestClient.post 统计状态码、记下第一次 429 的行号与响应体（只观察，不改工具的判断）。
工具本身不改、不写任何归档。

用法（cwd＝仓库根，PYTHONPATH=.）: python eval/n166_night135_probe.py
输出: eval/n166_night135_probe.txt（UTF-8）
"""
import importlib.util
import io
import os
import sys
import tempfile
import time
from contextlib import redirect_stdout

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_PATH = os.path.join(ROOT, "eval", "n166_night135_probe.txt")

_TMP = tempfile.mkdtemp(prefix="n166_night135_")
os.environ["KANBUN_DB"] = os.path.join(_TMP, "probe.db")
for _k in ("KANBUN_LLM_API_KEY", "KANBUN_LLM_BASE_URL", "KANBUN_LLM_MODEL",
           "KANBUN_LLM_FALLBACK_BASE_URL", "KANBUN_LLM_FALLBACK_MODEL", "KANBUN_LLM_FALLBACK_API_KEY"):
    os.environ.pop(_k, None)
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
sys.path.insert(0, ROOT)

import logging  # noqa: E402
logging.disable(logging.CRITICAL)
import fastapi.testclient as ftc  # noqa: E402

spec = importlib.util.spec_from_file_location(
    "night135_tool", os.path.join(ROOT, "tools", "night135_golden_vs_n122.py"))
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)

TALLY = {"n": 0, "status": {}, "first_429_row": None, "first_429_body": None, "last_200_row": None}
_real_post = ftc.TestClient.post


def _counting_post(self, url, *a, **k):
    r = _real_post(self, url, *a, **k)
    if url == "/api/kundoku":
        TALLY["n"] += 1
        TALLY["status"][r.status_code] = TALLY["status"].get(r.status_code, 0) + 1
        if r.status_code == 200:
            TALLY["last_200_row"] = TALLY["n"]
        if r.status_code == 429 and TALLY["first_429_row"] is None:
            TALLY["first_429_row"] = TALLY["n"]
            TALLY["first_429_body"] = r.text[:300]
    return r


ftc.TestClient.post = _counting_post

buf = io.StringIO()
rc = 0
t0 = time.time()
try:
    with redirect_stdout(buf):
        tool.main()
except SystemExit as e:
    rc = e.code or 0
elapsed = time.time() - t0

lines = ["# Night166 probe: tools/night135_golden_vs_n122.py as-is (temp DB, offline)",
         "# start: %s   elapsed: %.1fs   tool exit code: %r" % (time.strftime("%Y-%m-%d %H:%M:%S %z"), elapsed, rc),
         "# KANBUN_DB: <temp>/probe.db（工具不隔离数据库，这里从外部指到临时库；配额记账原样，未置空）",
         "# POST /api/kundoku 调用总数（两个集合合计）: %d" % TALLY["n"],
         "# 状态码计数: %r" % (sorted(TALLY["status"].items()),),
         "# 最后一次 200 在第 %s 次调用；第一次 429 在第 %s 次调用" % (TALLY["last_200_row"], TALLY["first_429_row"]),
         "# 第一次 429 的响应体（前 300 字符）: %s" % TALLY["first_429_body"],
         "# ---- 工具自身的 stdout（只保留汇总与 RESULT 行）----"]
for ln in buf.getvalue().splitlines():
    if ln.startswith("  DIFF row") or "engine OK" in ln or ln.startswith("RESULT") or ln.startswith("PASS") or ln.startswith("FAIL"):
        lines.append(ln)
with open(OUT_PATH, "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(lines) + "\n")
sys.stdout.write("done rc=%r calls=%d status=%r first429=%s last200=%s\n"
                 % (rc, TALLY["n"], sorted(TALLY["status"].items()), TALLY["first_429_row"], TALLY["last_200_row"]))
