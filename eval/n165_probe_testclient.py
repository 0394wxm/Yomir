# -*- coding: utf-8 -*-
"""N165 one-off probe: TestClient capabilities needed for the OCR limit tests.
Read-only: imports backend.main, no DB writes beyond the conftest temp DB."""
import inspect
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["KANBUN_DB"] = os.path.join(sys.argv[1], "probe.db")

from fastapi.testclient import TestClient  # noqa: E402

print("TestClient.__init__ signature:", inspect.signature(TestClient.__init__))
out = {}

from backend import auth  # noqa: E402
from backend.main import app  # noqa: E402

print("auth.time is module time:", auth.time is __import__("time"))
print("main.RATE_LIMITER is auth.RATE_LIMITER:", auth.RATE_LIMITER is auth.RATE_LIMITER)
print("main has RATE_LIMITER attr:", hasattr(__import__("backend.main", fromlist=["x"]), "RATE_LIMITER"))
print("KANBUN_TRUSTED_PROXIES in env:", "KANBUN_TRUSTED_PROXIES" in os.environ)

# default TestClient peer
with TestClient(app) as c:
    r = c.get("/health")
    out["default_health"] = (r.status_code, r.text[:80])
try:
    with TestClient(app, client=("203.0.113.10", 50000)) as c:
        r = c.get("/health")
        out["client_param_health"] = (r.status_code, r.text[:80])
except TypeError as e:
    out["client_param_health"] = ("TypeError", repr(e))

# get_client_ip through a plain scope stub, no trusted proxies
from starlette.requests import Request  # noqa: E402


def _req(peer, headers=None):
    scope = {"type": "http", "method": "GET", "path": "/", "headers": [],
             "client": (peer, 50000) if peer else None, "query_string": b"",
             "scheme": "http", "server": ("testserver", 80)}
    if headers:
        scope["headers"] = [(k.encode(), v.encode()) for k, v in headers.items()]
    return Request(scope)


out["no_proxy_peer"] = auth.get_client_ip(_req("203.0.113.10"))
os.environ["KANBUN_TRUSTED_PROXIES"] = "10.0.0.0/8"
out["proxy_peer_not_trusted_xff"] = auth.get_client_ip(
    _req("203.0.113.10", {"x-forwarded-for": "198.51.100.7"}))
out["proxy_peer_not_trusted_noxff"] = auth.get_client_ip(_req("203.0.113.10"))
out["proxy_testclient_xff"] = auth.get_client_ip(
    _req("testclient", {"x-forwarded-for": "198.51.100.7"}))
del os.environ["KANBUN_TRUSTED_PROXIES"]

for k, v in out.items():
    print(k, "=>", v)
