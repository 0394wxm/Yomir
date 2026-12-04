# -*- coding: utf-8 -*-
"""test_books_import.py — N153 整本导入后端 API 自动化测试。

测试覆盖：
- POST /api/books/import 参数校验（非法 pid/limit/start -> 400）
- 未知 job_id 查询进度/结果/取消 -> 404
- manifest 解析与整本导入异步任务生命周期 (mock 联网与 OCR 引擎)
- GET /api/books/import/{job_id} 进度轮询
- GET /api/books/import/{job_id}/result 结果获取
- POST /api/books/import/{job_id}/cancel 取消任务流程
"""
import os
import sys
import time
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture(scope="module")
def client():
    from backend.main import app
    with TestClient(app) as c:
        yield c


class _StubEngine:
    def recognize_bytes(self, data, order=None, progress_cb=None):
        return {
            "text": "王顧左右而言他",
            "lines": ["王顧左右而言他"],
            "line_count": 1,
            "junk_filtered": 0,
            "order": "cluster",
            "elapsed_sec": 0.1,
        }


def test_invalid_params_400(client):
    # 非法 pid
    r = client.post("/api/books/import", json={"pid": "abc"})
    assert r.status_code == 400
    assert "pid" in r.json()["detail"]

    r = client.post("/api/books/import", json={"pid": ""})
    assert r.status_code == 400

    # 非法 limit
    r = client.post("/api/books/import", json={"pid": "9973821", "limit": -1})
    assert r.status_code == 400
    assert "limit" in r.json()["detail"]

    # 非法 start
    r = client.post("/api/books/import", json={"pid": "9973821", "start": -1})
    assert r.status_code == 400
    assert "start" in r.json()["detail"]


def test_unknown_job_404(client):
    r = client.get("/api/books/import/nonexistent_job")
    assert r.status_code == 404

    r = client.get("/api/books/import/nonexistent_job/result")
    assert r.status_code == 404

    r = client.post("/api/books/import/nonexistent_job/cancel")
    assert r.status_code == 404


def test_book_import_lifecycle(client, monkeypatch, tmp_path):
    import backend.main as m
    import tools.import_pid as import_pid_tool

    fake_manifest = {
        "label": "测试汉籍书简",
        "sequences": [{
            "canvases": [
                {"images": [{"resource": {"@id": "http://example.com/p1/full/full/0/default.jpg"}}]},
                {"images": [{"resource": {"@id": "http://example.com/p2/full/full/0/default.jpg"}}]},
            ]
        }]
    }

    def _mock_fetch_manifest(pid):
        return fake_manifest

    def _mock_download_pages(img_urls, pages_dir, start=0):
        os.makedirs(pages_dir, exist_ok=True)
        paths = []
        for i, u in enumerate(img_urls):
            p = os.path.join(pages_dir, "p%03d.jpg" % (start + i + 1))
            with open(p, "wb") as f:
                f.write(b"fake image bytes")
            paths.append(p)
        return paths

    monkeypatch.setattr(import_pid_tool, "fetch_manifest", _mock_fetch_manifest)
    monkeypatch.setattr(import_pid_tool, "download_pages", _mock_download_pages)
    monkeypatch.setattr(m, "get_engine", lambda: _StubEngine())
    monkeypatch.setattr(m, "_load_engine", lambda: None)
    monkeypatch.setattr(m, "is_available", lambda: True)

    # 提交任务
    resp = client.post("/api/books/import", json={"pid": "123456", "limit": 2})
    assert resp.status_code == 202
    job_id = resp.json()["job_id"]
    assert job_id

    # 轮询进度
    deadline = time.time() + 10
    final_progress = None
    while time.time() < deadline:
        pr = client.get("/api/books/import/%s" % job_id)
        assert pr.status_code == 200
        data = pr.json()
        if data["status"] in ("done", "error"):
            final_progress = data
            break
        time.sleep(0.05)

    assert final_progress is not None
    assert final_progress["status"] == "done"
    assert final_progress["total"] == 2
    assert final_progress["done"] == 2
    assert final_progress["percent"] == 100.0
    assert len(final_progress["pages"]) == 2
    assert final_progress["pages"][0]["status"] == "ok"
    assert final_progress["pages"][0]["line_count"] == 1

    # 获取结果
    res = client.get("/api/books/import/%s/result" % job_id)
    assert res.status_code == 200
    res_data = res.json()
    assert res_data["title"] == "测试汉籍书简"
    assert res_data["pid"] == "123456"
    assert len(res_data["pages"]) == 2
    assert res_data["pages"][0]["hakubun"] == "王顧左右而言他"
    assert res_data["pages"][0]["kakikudashi"] != ""
    assert res_data["summary"]["ok"] == 2
    assert res_data["summary"]["skip"] == 0

    # 已经 done 的任务进行 cancel
    cancel_res = client.post("/api/books/import/%s/cancel" % job_id)
    assert cancel_res.status_code == 200
    assert cancel_res.json()["note"] == "已结束，无需取消"


def test_book_import_cancel_path(client, monkeypatch):
    import backend.main as m
    import tools.import_pid as import_pid_tool

    fake_manifest = {
        "label": "取消测试书简",
        "sequences": [{
            "canvases": [
                {"images": [{"resource": {"@id": "http://example.com/p1/full/full/0/default.jpg"}}]}
            ] * 10
        }]
    }

    class _SlowStubEngine:
        def recognize_bytes(self, data, order=None, progress_cb=None):
            time.sleep(0.1)
            return {"text": "白文", "lines": ["白文"], "line_count": 1, "elapsed_sec": 0.1}

    monkeypatch.setattr(import_pid_tool, "fetch_manifest", lambda pid: fake_manifest)
    monkeypatch.setattr(import_pid_tool, "download_pages",
                        lambda urls, pdir, start=0: [os.path.join(pdir, "p%03d.jpg" % (i+1)) for i in range(len(urls))])
    monkeypatch.setattr(m, "get_engine", lambda: _SlowStubEngine())
    monkeypatch.setattr(m, "_load_engine", lambda: None)

    # 为了让 download_pages 不因为不存在报错，先 mock 写入文件
    def _mock_download(urls, pdir, start=0):
        os.makedirs(pdir, exist_ok=True)
        paths = []
        for i in range(len(urls)):
            p = os.path.join(pdir, "p%03d.jpg" % (start + i + 1))
            with open(p, "wb") as f:
                f.write(b"fake")
            paths.append(p)
        return paths

    monkeypatch.setattr(import_pid_tool, "download_pages", _mock_download)

    resp = client.post("/api/books/import", json={"pid": "654321"})
    assert resp.status_code == 202
    job_id = resp.json()["job_id"]

    # 稍等一下发取消
    time.sleep(0.05)
    c_res = client.post("/api/books/import/%s/cancel" % job_id)
    assert c_res.status_code == 200
    assert c_res.json()["status"] == "cancelled"

    # 等待后台线程退出
    time.sleep(0.3)
    pr = client.get("/api/books/import/%s" % job_id).json()
    assert pr["status"] == "cancelled"
    assert pr["done"] < pr["total"]
