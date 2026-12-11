# -*- coding: utf-8 -*-
"""n166_spotcheck3.py — 抽查两个调查子代理的关键引用（按字符切片，输出 UTF-8，不截坏多字节字符）。"""
import re

out = []


def add(s):
    out.append(s)


for i, ln in enumerate(open("ROADMAP.md", encoding="utf-8"), 1):
    if re.search(r"Night 15\b", ln):
        j = ln.find("Night 15")
        add("ROADMAP:%d: …%s…" % (i, ln[max(0, j - 6): j + 170].strip()))

want = {73436, 73445, 73454, 73463, 73472, 73481}
cnt = 0
for i, ln in enumerate(open("eval/night122_results_8165.json", encoding="utf-8"), 1):
    if re.search(r"[0-9]）", ln):
        cnt += 1
    if i in want:
        add("night122_results_8165.json:%d: %s" % (i, ln.strip()[:150]))
add("night122_results_8165.json: 含「数字＋全角右括号」的行数 = %d" % cnt)

for f in ("eval/n166_debt1_findings.md", "eval/n166_debt3_findings.md"):
    for i, ln in enumerate(open(f, encoding="utf-8"), 1):
        if re.match(r"#{1,3} ", ln):
            add("%s:%d: %s" % (f.split("/")[-1], i, ln.strip()[:70]))

open("eval/n166_spotcheck3.txt", "w", encoding="utf-8").write("\n".join(out) + "\n")
print("ok", len(out))
