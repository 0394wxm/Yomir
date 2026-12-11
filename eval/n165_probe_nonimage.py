# -*- coding: utf-8 -*-
"""n165_probe_nonimage.py — Night 165 一次性探针：非图片文件在真引擎下的实际结果。

只取证，不进测试套件，不改任何代码。本探针**不设桩**：/api/ocr 与
/api/ocr/batch/async 都走真 get_engine()（首次加载两个 ONNX 模型，本机约 10~50 秒）。
问的问题：路由对非图片文件有没有「上传期拒绝」？没有的话，最终落到哪里？
用法: python -X utf8 eval/n165_probe_nonimage.py <临时目录>
"""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
tmp = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="n165_probe_")
os.environ["KANBUN_DB"] = os.path.join(tmp, "probe.db")
for k in ("KANBUN_LLM_API_KEY", "KANBUN_LLM_BASE_URL", "KANBUN_LLM_MODEL"):
    os.environ.pop(k, None)
os.environ.pop("KANBUN_TRUSTED_PROXIES", None)

from fastapi.testclient import TestClient  # noqa: E402

import backend.main as m  # noqa: E402

out = {}
TXT = ("これは画像ではありません\n" * 12).encode("utf-8")
FAKE_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 256          # 有 PNG 魔数、不是合法 PNG
PDFISH = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"

t0 = time.time()
with TestClient(m.app) as c:
    out["ocr_available"] = m.is_available()
    for name, payload, ctype in (("note.txt", TXT, "text/plain"),
                                 ("fake.png", FAKE_PNG, "image/png"),
                                 ("doc.pdf", PDFISH, "application/pdf")):
        t1 = time.time()
        r = c.post("/api/ocr", files={"file": (name, payload, ctype)})
        out["single_%s" % name] = {
            "status_code": r.status_code, "json": r.json(),
            "elapsed_sec": round(time.time() - t1, 2)}

    t1 = time.time()
    r = c.post("/api/ocr/batch/async", files=[
        ("files", ("note.txt", TXT, "text/plain")),
        ("files", ("fake.png", FAKE_PNG, "image/png")),
        ("files", ("doc.pdf", PDFISH, "application/pdf")),
    ])
    out["async_submit"] = {"status_code": r.status_code, "json": r.json(),
                           "elapsed_sec": round(time.time() - t1, 2)}
    job_id = r.json()["job_id"]
    deadline = time.time() + 300
    while time.time() < deadline:
        s = c.get("/api/ocr/batch/%s" % job_id).json()
        if s["status"] in ("done", "error", "cancelled"):
            break
        time.sleep(0.2)
    out["async_final"] = {
        "status": s["status"], "total": s["total"], "done": s["done"],
        "error": s["error"],
        "results": [{k: v for k, v in x.items() if k != "hakubun"} for x in s["results"]],
        "waited_sec": round(time.time() - t1, 2)}
out["total_elapsed_sec"] = round(time.time() - t0, 1)

for k, v in out.items():
    print(k, "=>", json.dumps(v, ensure_ascii=False))
