# -*- coding: utf-8 -*-
"""N165: 报告里两条「顺带发现」的只读核对（不改任何文件）。"""
import os
import sys
import tempfile
from ipaddress import ip_address, ip_network

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["KANBUN_DB"] = os.path.join(tempfile.mkdtemp(prefix="n165_misc_"), "m.db")

# (a) 可信代理清单里写裸 IPv6 地址时，auth.get_client_ip 实际把它当成多大的网段？
for part in ("10.0.0.1", "::1", "2001:db8::1"):
    print("bare %-12s -> %s (num_addresses=%d)" % (
        part, ip_network("%s/32" % part, strict=False),
        ip_network("%s/32" % part, strict=False).num_addresses))

# (b) 取不到 peer（request.client 为 None）时 /api/ocr 是否限流
from unittest import mock
from starlette.requests import Request
from backend import auth
req = Request({"type": "http", "method": "POST", "path": "/api/ocr", "headers": [],
               "client": None, "query_string": b"", "scheme": "http", "server": ("t", 80)})
print("get_client_ip(client=None) ->", repr(auth.get_client_ip(req)))
