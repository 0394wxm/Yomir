# -*- coding: utf-8 -*-
"""n165_probe_limits.py — Night 165 一次性探针（只取证，不进测试套件，不改任何代码）。

目的：把「读代码得出的结论」用真实 app + TestClient 在 HTTP 级实测一遍：
  P1  /api/ocr 同 IP 10 次放行、第 11 次 429（基线）
  P2  设了 KANBUN_TRUSTED_PROXIES 之后，同一个非代理 peer 每次换一个
      X-Forwarded-For，连发 N 次 /api/ocr —— 是否全部放行（限流被绕过）
  P3  同一个 IP 已经被 /api/ocr 限流之后，/api/ocr/batch 与 /api/ocr/batch/async
      连发 N 次的状态码（两条批量路由有没有 IP 限流）
  P4  async：恰好 20MB / 20MB+1 / 恰好 20 张 / 21 张 的状态码与响应体

引擎一律用桩（不加载真模型）。DB 指到临时目录，不碰仓库根 kanbun.db。
用法: python -X utf8 eval/n165_probe_limits.py <临时目录>
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
tmp = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="n165_probe_")
os.environ["KANBUN_DB"] = os.path.join(tmp, "probe.db")
for k in ("KANBUN_LLM_API_KEY", "KANBUN_LLM_BASE_URL", "KANBUN_LLM_MODEL"):
    os.environ.pop(k, None)

from fastapi.testclient import TestClient  # noqa: E402

from backend import auth  # noqa: E402
import backend.main as m  # noqa: E402

out = {}


class _Stub:
    def __init__(self):
        self.sizes = []

    def recognize_bytes(self, data, order=None, progress_cb=None):
        self.sizes.append(len(data))
        return {"text": "白文", "lines": ["白文"], "line_count": 1,
                "junk_filtered": 0, "order": "cluster", "elapsed_sec": 0.0}


stub = _Stub()
m.get_engine = lambda: stub
m.is_available = lambda: True
auth.RATE_LIMITER = auth.RateLimiter()          # 空限速器，避免与别的进程/用例串状态
out["TRUSTED_PROXIES_at_start"] = os.environ.get("KANBUN_TRUSTED_PROXIES")


def _png(n):
    return b"\x89PNG\r\n\x1a\n" + b"\x00" * (n - 8)


def _post_ocr(c, headers=None):
    return c.post("/api/ocr", files={"file": ("p.png", _png(64), "image/png")},
                  headers=headers or {})


with TestClient(m.app) as c:
    # ---- P1 基线：同 IP（默认 peer testclient），不带转发头
    codes = [_post_ocr(c).status_code for _ in range(12)]
    out["P1_status_codes_12_requests"] = codes
    r = _post_ocr(c)
    out["P1_13th_body"] = (r.status_code, r.json())

    # ---- P2 设可信代理网段后，peer 仍是 testclient（不在 10/8 内），每次换 XFF
    os.environ["KANBUN_TRUSTED_PROXIES"] = "10.0.0.0/8"
    auth.RATE_LIMITER = auth.RateLimiter()
    codes = []
    for i in range(40):
        r = _post_ocr(c, {"x-forwarded-for": "198.51.100.%d" % (i + 1)})
        codes.append(r.status_code)
    out["P2_status_codes_40_requests_rotating_xff"] = {
        "n": len(codes), "n_200": codes.count(200), "n_429": codes.count(429)}
    # 对照：同一个 peer、不带转发头 —— 仍然 10 次后被限
    auth.RATE_LIMITER = auth.RateLimiter()
    codes = [_post_ocr(c).status_code for _ in range(12)]
    out["P2_control_same_peer_without_xff"] = codes

    # ---- P3 同一 IP 已被 /api/ocr 限流（上面对照组刚耗尽），再打两条批量路由
    one = [("files", ("p.png", _png(64), "image/png"))]
    sync_codes = [c.post("/api/ocr/batch", files=one).status_code for _ in range(15)]
    out["P3_ocr_single_right_now"] = _post_ocr(c).status_code
    async_codes = [c.post("/api/ocr/batch/async", files=one).status_code
                   for _ in range(15)]
    out["P3_sync_batch_15_status_codes"] = {
        "distinct": sorted(set(sync_codes)), "n": len(sync_codes)}
    out["P3_async_batch_15_status_codes"] = {
        "distinct": sorted(set(async_codes)), "n": len(async_codes)}
    os.environ.pop("KANBUN_TRUSTED_PROXIES", None)

    # ---- P4 async 上传边界
    auth.RATE_LIMITER = auth.RateLimiter()
    mb20 = 20 * 1024 * 1024
    r = c.post("/api/ocr/batch/async",
               files=[("files", ("exact.png", _png(mb20), "image/png"))])
    out["P4_async_exactly_20MB"] = (r.status_code, sorted(r.json().keys()),
                                     r.json().get("total"))
    r = c.post("/api/ocr/batch/async",
               files=[("files", ("over.png", _png(mb20 + 1), "image/png"))])
    out["P4_async_20MB_plus_1"] = (r.status_code, r.json())
    files20 = [("files", ("p%d.png" % i, _png(16), "image/png")) for i in range(20)]
    r = c.post("/api/ocr/batch/async", files=files20)
    out["P4_async_exactly_20_files"] = (r.status_code, r.json().get("total"))
    r = c.post("/api/ocr/batch/async",
               files=files20 + [("files", ("p20.png", _png(16), "image/png"))])
    out["P4_async_21_files"] = (r.status_code, r.json())

# 等后台线程把作业跑完，再报桩引擎收到的字节数（证明 20MB 整包到达引擎）
import threading  # noqa: E402
import time  # noqa: E402

deadline = time.time() + 60
while time.time() < deadline:
    live = [t for t in threading.enumerate() if t.name.startswith("ocr-batch-")]
    if not live:
        break
    live[-1].join(5)
out["stub_engine_received_sizes"] = sorted(stub.sizes)[-3:]
out["stub_engine_call_count"] = len(stub.sizes)
out["stub_engine_max_size"] = max(stub.sizes)
out["jobs_left_in_table"] = len(m._JOBS)

for k, v in out.items():
    print(k, "=>", json.dumps(v, ensure_ascii=False))
