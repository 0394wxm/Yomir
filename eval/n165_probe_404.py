# -*- coding: utf-8 -*-
"""n165_probe_404.py — Night 165 一次性探针：OCR 批量作业的两种 404 文案是否可区分。

只取证，不进测试套件，不改任何代码。问的问题：非 owner 查别人的作业、与查一个根本
不存在的 job，响应体是否一样？（_check_job_owner 的 docstring 写的是
「Keep existence and ownership indistinguishable to callers」。）
用法: python -X utf8 eval/n165_probe_404.py <临时目录>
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
os.environ.pop("KANBUN_TRUSTED_PROXIES", None)

from fastapi.testclient import TestClient  # noqa: E402

import backend.main as m  # noqa: E402


class _Stub:
    def recognize_bytes(self, data, order=None, progress_cb=None):
        return {"text": "白文", "lines": ["白文"], "line_count": 1,
                "junk_filtered": 0, "order": "cluster", "elapsed_sec": 0.0}


m.get_engine = lambda: _Stub()
m.is_available = lambda: True

out = {}
with TestClient(m.app) as a, TestClient(m.app, client=("203.0.113.11", 50000)) as b:
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 8
    r = a.post("/api/ocr/batch/async", files=[("files", ("mine.png", png, "image/png"))])
    job_id = r.json()["job_id"]
    out["existing_job_non_owner_get"] = (
        b.get("/api/ocr/batch/%s" % job_id).status_code,
        b.get("/api/ocr/batch/%s" % job_id).json())
    out["missing_job_get"] = (
        b.get("/api/ocr/batch/nope-nope-nope").status_code,
        b.get("/api/ocr/batch/nope-nope-nope").json())
    out["existing_job_non_owner_cancel"] = (
        b.post("/api/ocr/batch/%s/cancel" % job_id).status_code,
        b.post("/api/ocr/batch/%s/cancel" % job_id).json())
    out["missing_job_cancel"] = (
        b.post("/api/ocr/batch/nope-nope-nope/cancel").status_code,
        b.post("/api/ocr/batch/nope-nope-nope/cancel").json())
    out["job_id_sample"] = job_id
    out["job_id_hex_len"] = len(job_id)

for k, v in out.items():
    print(k, "=>", json.dumps(v, ensure_ascii=False))
