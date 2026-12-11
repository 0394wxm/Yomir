# -*- coding: utf-8 -*-
"""n164_netprobe.py — Night 164 只读探测：候选 dummy LLM 基地址的 TCP 连接表现（拒绝 / 超时）及耗时。

只做 TCP connect，不发任何 HTTP 请求、不带任何 key；用于挑选「快速失败」与「挂起」两种不可达形态。
用法: python eval/n164_netprobe.py <out.txt> [timeout_sec]
"""
import socket
import sys
import time

CANDS = [
    ("127.0.0.1", 9),        # 本机 discard 端口：通常无监听 → 连接被拒（快速失败）
    ("10.255.255.1", 9),     # 私网黑洞：无应答 → 连接超时（挂起）
    ("192.0.2.1", 9),        # TEST-NET-1（RFC 5737 文档地址，公网不可路由）
    ("198.51.100.1", 9),     # TEST-NET-2
    ("203.0.113.1", 9),      # TEST-NET-3
]
timeout = float(sys.argv[2]) if len(sys.argv) > 2 else 10.0
lines = ["# TCP connect probe, timeout=%.1fs" % timeout]
for host, port in CANDS:
    t0 = time.time()
    try:
        s = socket.create_connection((host, port), timeout=timeout)
        s.close()
        res = "CONNECTED"
    except Exception as e:  # noqa
        res = "%s: %s" % (type(e).__name__, e)
    lines.append("%s:%d -> %s (%.2fs)" % (host, port, res, time.time() - t0))
open(sys.argv[1], "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
