# -*- coding: utf-8 -*-
"""N165: 核对修复要用到的 ipaddress 行为（只读）。"""
from ipaddress import ip_address, ip_network

nets = [ip_network("10.0.0.0/8", strict=False), ip_network("172.16.0.1/32", strict=False)]
cases = ["10.0.0.1", "172.16.0.1", "203.0.113.9", "::1", "::ffff:10.0.0.1", "2001:db8::1"]
for c in cases:
    a = ip_address(c)
    try:
        r = [a in n for n in nets]
        print("%-18s version=%d in_nets=%s any=%s" % (c, a.version, r, any(r)))
    except Exception as e:
        print("%-18s RAISED %r" % (c, e))
for bad in ["testclient", "", "10.0.0.1:5000", "example.com"]:
    try:
        ip_address(bad)
        print("%-18s parsed (unexpected)" % bad)
    except ValueError as e:
        print("%-18s ValueError %s" % (bad, e))
m = ip_address("::ffff:10.0.0.1")
print("ipv4_mapped of ::ffff:10.0.0.1 =", m.ipv4_mapped, "; in 10/8 =", m.ipv4_mapped in nets[0])
