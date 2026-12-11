# -*- coding: utf-8 -*-
"""n166_smoke_local_probe.py — Night 166 只读探针：把生产冒烟清单（docs/prod_smoke_checklist.md）
里写到的「预期结果」先在本地实测一遍，清单里的状态码／字段／响应头都以这份输出为依据。

口径：一次性临时库（KANBUN_DB 指到 temp）、离线（剥离 6 个 KANBUN_LLM_* 变量）、
OCR 用桩引擎（不加载真模型）、SMTP 不配置。不改仓库任何已有文件、不碰仓库根 kanbun.db。

用法（cwd＝仓库根）: python eval/n166_smoke_local_probe.py
输出: eval/n166_smoke_local_probe.txt（UTF-8）
"""
import io
import json
import os
import sys
import tempfile
import time
import zipfile
from contextlib import ExitStack

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_PATH = os.path.join(ROOT, "eval", "n166_smoke_local_probe.txt")

_TMP = tempfile.mkdtemp(prefix="n166_smoke_")
os.environ["KANBUN_DB"] = os.path.join(_TMP, "probe.db")
for _k in ("KANBUN_LLM_API_KEY", "KANBUN_LLM_BASE_URL", "KANBUN_LLM_MODEL",
           "KANBUN_LLM_FALLBACK_BASE_URL", "KANBUN_LLM_FALLBACK_MODEL", "KANBUN_LLM_FALLBACK_API_KEY",
           "KANBUN_SMTP_HOST", "KANBUN_SECURE_COOKIE", "KANBUN_TRUSTED_PROXIES",
           "KANBUN_ALLOWED_ORIGINS", "KANBUN_IP_SECRET"):
    os.environ.pop(_k, None)
sys.path.insert(0, ROOT)

from fastapi.testclient import TestClient  # noqa: E402
import backend.main as m  # noqa: E402
from backend import auth, db  # noqa: E402

OUT = ["# Night166 本地探针（冒烟清单预期值依据）",
       "# start: %s" % time.strftime("%Y-%m-%d %H:%M:%S %z"),
       "# KANBUN_DB: <temp>/%s   LLM: offline   OCR: stub engine   SMTP: unset" % os.path.basename(os.environ["KANBUN_DB"])]


def rec(label, obj):
    OUT.append("%s: %s" % (label, json.dumps(obj, ensure_ascii=False, default=str)))
    # 逐条落盘：探针中途卡住时，已拿到的结果不丢
    with open(OUT_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(OUT) + "\n")


class _StubEngine:
    def recognize_bytes(self, data, order=None, progress_cb=None):
        return {"text": "學而時習之", "lines": ["學而時習之"], "line_count": 1,
                "junk_filtered": 0, "order": "cluster", "elapsed_sec": 0.0}


m.get_engine = lambda: _StubEngine()
m.is_available = lambda: True

G1, G2, G3 = "203.0.113.10", "203.0.113.11", "203.0.113.12"
PASSWORD = "Smoke-Probe-Pass-2026!"


def mk(ip, base_url="http://testserver"):
    return TestClient(m.app, client=(ip, 50000), base_url=base_url)


def epub_info(r):
    info = {"status": r.status_code, "content_type": r.headers.get("content-type"),
            "content_disposition": r.headers.get("content-disposition"), "bytes": len(r.content),
            "magic": r.content[:2].decode("ascii", "replace")}
    if r.content[:2] == b"PK":
        zf = zipfile.ZipFile(io.BytesIO(r.content))
        info["entries"] = len(zf.namelist())
        info["first_entry"] = zf.namelist()[0]
        info["mimetype"] = zf.read("mimetype").decode("ascii", "replace")
    return info


def main():
    with ExitStack() as st:
        c1 = st.enter_context(mk(G1))      # 访客甲
        c2 = st.enter_context(mk(G2))      # 访客乙（另一个 IP）
        c1b = st.enter_context(mk(G1))     # 访客甲「换浏览器／清 cookie」：同 IP、无 cookie

        # S1 健康检查
        r = c1.get("/health")
        rec("S1 GET /health", {"status": r.status_code, "body": r.json()})

        # S2 访客配额初值
        r = c1.get("/api/quota")
        rec("S2 GET /api/quota (guest, fresh)", {"status": r.status_code, "body": r.json()})

        # S3 训读真调用（离线：modern 为占位）
        t0 = time.time()
        r = c1.post("/api/kundoku", json={"text": "學而時習之不亦説乎"})
        dt = time.time() - t0
        body = r.json()
        rec("S3 POST /api/kundoku", {"status": r.status_code, "elapsed_sec": round(dt, 2), "keys": sorted(body.keys()),
                                     "hakubun": body.get("hakubun"), "kaeriten_text": body.get("kaeriten_text"),
                                     "kakikudashi": body.get("kakikudashi"), "modern": body.get("modern"),
                                     "engine": body.get("engine"), "error": body.get("error"),
                                     "glossary_len": len(body.get("glossary") or [])})

        # S4 扣减
        r = c1.get("/api/quota")
        rec("S4 GET /api/quota (after 1 request)", {"status": r.status_code, "body": r.json()})

        # S5 用到超额：第二段 4203 字，再请求 900 字 → 429
        big = "\n".join(["學而時習之不亦説乎"] * 467)
        t0 = time.time()
        r = c1.post("/api/kundoku", json={"text": big})
        dt = time.time() - t0
        q = c1.get("/api/quota").json()
        rec("S5a POST /api/kundoku (467 lines x 9 chars)", {"status": r.status_code, "elapsed_sec": round(dt, 2),
                                                            "quota_after": q})
        r = c1.post("/api/kundoku", json={"text": "\n".join(["有朋自遠方来"] * 150)})
        rec("S5b POST /api/kundoku (900 chars, over limit)", {"status": r.status_code, "body": r.json()})
        r = c1.get("/api/quota")
        rec("S5c GET /api/quota (after 429)", {"status": r.status_code, "body": r.json()})

        # S6 历史隔离：访客按 IP 归属
        h1 = c1.get("/api/history")
        rec("S6a GET /api/history (guest G1)", {"status": h1.status_code, "items": len(h1.json().get("items", [])),
                                                "item_keys": sorted(h1.json()["items"][0].keys()) if h1.json().get("items") else []})
        h2 = c2.get("/api/history")
        rec("S6b GET /api/history (guest G2, other IP)", {"status": h2.status_code, "items": len(h2.json().get("items", []))})
        h1b = c1b.get("/api/history")
        rec("S6c GET /api/history (guest G1, fresh client no cookie)", {"status": h1b.status_code,
                                                                        "items": len(h1b.json().get("items", []))})
        ids1 = [it["id"] for it in h1.json().get("items", [])]

        # S7 注册：SMTP 未配置
        c3 = st.enter_context(mk(G3))
        r = c3.post("/api/auth/register", json={"email": "smoke-a@example.com", "password": PASSWORD})
        rec("S7a POST /api/auth/register (SMTP unset, new email)", {"status": r.status_code, "body": r.json()})
        r = c3.post("/api/auth/register", json={"email": "smoke-a@example.com", "password": PASSWORD})
        rec("S7b POST /api/auth/register (same email again)", {"status": r.status_code, "body": r.json()})
        conn = db.get_conn()
        try:
            users = conn.execute("SELECT id, email_normalized, status FROM users").fetchall()
            ntok = conn.execute("SELECT count(*) FROM email_tokens").fetchone()[0]
        finally:
            conn.close()
        rec("S7c temp db rows", {"users": [tuple(u) for u in users], "email_tokens": ntok})

        # S8 登录与 Cookie 属性
        uid1 = db.create_user("smoke-u1@example.com", auth.hash_password(PASSWORD))
        db.activate_user(uid1)
        uid2 = db.create_user("smoke-u2@example.com", auth.hash_password(PASSWORD))
        db.activate_user(uid2)
        cu = st.enter_context(mk(G3))
        r = cu.post("/api/auth/login", json={"email": "smoke-u1@example.com", "password": PASSWORD})
        rec("S8a POST /api/auth/login (http, KANBUN_SECURE_COOKIE unset)",
            {"status": r.status_code, "body": r.json(), "set_cookie": r.headers.get_list("set-cookie")})
        os.environ["KANBUN_SECURE_COOKIE"] = "1"
        cu_env = st.enter_context(mk(G3))
        r = cu_env.post("/api/auth/login", json={"email": "smoke-u2@example.com", "password": PASSWORD})
        rec("S8b POST /api/auth/login (http, KANBUN_SECURE_COOKIE=1)",
            {"status": r.status_code, "set_cookie": r.headers.get_list("set-cookie")})
        os.environ.pop("KANBUN_SECURE_COOKIE", None)
        cu_https = st.enter_context(mk(G3, base_url="https://testserver"))
        r = cu_https.post("/api/auth/login", json={"email": "smoke-u2@example.com", "password": PASSWORD})
        rec("S8c POST /api/auth/login (scheme https, env unset)",
            {"status": r.status_code, "set_cookie": r.headers.get_list("set-cookie")})

        # S9 会员与访客、会员与会员之间的历史隔离
        r = cu.post("/api/kundoku", json={"text": "温故而知新可以為師矣"})
        rec("S9a POST /api/kundoku (member U1)", {"status": r.status_code})
        hu = cu.get("/api/history").json().get("items", [])
        rec("S9b GET /api/history (member U1)", {"items": len(hu), "hakubun_list": [it.get("hakubun", "")[:12] for it in hu]})
        cg = st.enter_context(mk(G3))     # 与 U1 同一 peer、无 cookie ＝「清 cookie」
        hg = cg.get("/api/history").json().get("items", [])
        rec("S9c GET /api/history (guest, same IP as U1, no cookie)",
            {"items": len(hg), "has_U1_text": any("温故" in (it.get("hakubun") or "") for it in hg)})
        cu2 = st.enter_context(mk(G3))
        cu2.post("/api/auth/login", json={"email": "smoke-u2@example.com", "password": PASSWORD})
        hu2 = cu2.get("/api/history").json().get("items", [])
        rec("S9d GET /api/history (member U2)", {"items": len(hu2), "has_U1_text": any("温故" in (it.get("hakubun") or "") for it in hu2)})
        r = cu.get("/api/auth/me")
        rec("S9e GET /api/auth/me (member U1)", {"status": r.status_code, "body": r.json()})
        r = cu.get("/api/quota")
        rec("S9f GET /api/quota (member U1)", {"status": r.status_code, "body": r.json()})
        r = cg.post("/api/export/epub", json={"title": "x", "chapters": [{"hakubun": "a", "kakikudashi": "b"}]})
        rec("S9g POST /api/export/epub (POST 版，无主体校验的客户端文本导出)", {"status": r.status_code})
        token = cu.cookies.get("csrf_token")
        r = cu.post("/api/auth/logout", headers={"X-CSRF-Token": token or ""})
        rec("S9h POST /api/auth/logout (with X-CSRF-Token)", {"status": r.status_code, "body": r.json(),
                                                             "set_cookie": r.headers.get_list("set-cookie")})
        r = cu.get("/api/auth/me")
        rec("S9i GET /api/auth/me (after logout)", {"status": r.status_code, "body": r.json()})

        # S10 EPUB：客户端文本导出
        r = c1.post("/api/export/epub", json={"title": "冒烟", "chapters": [
            {"hakubun": "學而時習之", "kakikudashi": "学んで時に之を習う", "kaeriten_text": "學而時習之"}]})
        rec("S10 POST /api/export/epub (client chapters)", epub_info(r))

        # S11 EPUB：已落库结果导出 + owner 隔离
        if ids1:
            r = c2.get("/api/export/epub", params={"ids": ",".join(str(i) for i in ids1[:3])})
            rec("S11b GET /api/export/epub?ids=... (guest G2 asks G1's ids)", {"status": r.status_code, "body": r.json()})
        r = c2.get("/api/export/epub?limit=5")
        rec("S11c GET /api/export/epub?limit=5 (guest G2, no results)", {"status": r.status_code, "body": r.json()})

        # S12 OCR 单图（桩引擎）
        png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
        r = c1.post("/api/ocr", files={"file": ("page.png", png, "image/png")})
        body = r.json()
        rec("S12 POST /api/ocr (stub engine)", {"status": r.status_code, "keys": sorted(body.keys()),
                                                "status_field": body.get("status"), "hakubun": body.get("hakubun"),
                                                "line_count": body.get("line_count")})

        # S13 整本导入：参数校验（不联网）
        r = c1.post("/api/books/import", json={"pid": "abc"})
        rec("S13 POST /api/books/import pid=abc", {"status": r.status_code, "body": r.json()})

        # S14 输入校验
        r = c1.post("/api/kundoku", json={"text": "   "})
        rec("S14 POST /api/kundoku whitespace only", {"status": r.status_code, "body": r.json()})


if __name__ == "__main__":
    import threading
    holder = {}

    try:
        # 另起一个同 IP（G1）的客户端：访客主体按 IP 算，看到的是同一份历史。
        # 故意不用 with：S11a 的请求若卡住，客户端在收尾时会一直等它，探针就退不出去了（第一次重跑就卡在这里）。
        c_last = mk(G1)
        if True:
            main()
            # S11a：导出「含 467 行长结果」的已落库历史。第一次跑探针时请求不返回，
            # 所以放到最后、限时 120 秒；超时就如实记下，不让探针整体挂死。
            done = threading.Event()

            def _s11a():
                try:
                    holder["r"] = c_last.get("/api/export/epub?limit=5")
                except Exception as e:  # noqa: BLE001
                    holder["err"] = repr(e)
                finally:
                    done.set()

            th = threading.Thread(target=_s11a, daemon=True)
            t0 = time.time()
            th.start()
            finished = done.wait(120)
            if finished and "r" in holder:
                rec("S11a GET /api/export/epub?limit=5 (owner G1, history incl. 467-line result)",
                    dict(epub_info(holder["r"]), elapsed_sec=round(time.time() - t0, 2)))
            elif finished:
                rec("S11a GET /api/export/epub?limit=5", {"error": holder.get("err")})
            else:
                rec("S11a GET /api/export/epub?limit=5 (owner G1, history incl. 467-line result)",
                    {"result": "TIMEOUT", "waited_sec": 120,
                     "note": "request did not return within 120s; see eval/n166_epub_timing.py"})
        OUT.append("RESULT: probe finished")
    except Exception as e:  # 探针自身出错也要落盘
        import traceback
        OUT.append("RESULT: PROBE EXCEPTION %r" % (e,))
        OUT.append(traceback.format_exc())
    OUT.append("# end: %s" % time.strftime("%Y-%m-%d %H:%M:%S %z"))
    with open(OUT_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(OUT) + "\n")
    sys.stdout.write("done, %d records\n" % len(OUT))
    sys.stdout.flush()
    # 卡住的请求占着事件循环，正常退出会在客户端收尾处再等一次；结果已落盘，直接退出进程。
    os._exit(0)
