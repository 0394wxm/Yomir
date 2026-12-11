# -*- coding: utf-8 -*-
"""n166_evidence.py — 列出本夜证据文件的字节数与 SHA-256（对工作区文件算，提交前运行）。

注意（沿用 N165 的说明）：本机 core.autocrlf=true，证据 .txt 多为混合行尾，入库时 CRLF 会被归一成 LF，
仓库里 blob 的哈希与这里的值不同。要核对请对工作区文件算。

用法（cwd＝仓库根）: python eval/n166_evidence.py > eval/n166_evidence_table.txt
"""
import hashlib
import os
import sys
import time

FILES = [
    "docs/prod_smoke_checklist.md",
    "docs/auth_deploy_checklist.md",
    "tests/test_night166_ocr_boundaries.py",
    "eval/n166_pytest_offline.txt",
    "eval/n166_verify_readme.txt",
    "eval/n166_newtests_first.txt",
    "eval/n166_npm_build.txt",
    "eval/n166_golden_live_4000.txt",
    "eval/n166_golden_live_8165.txt",
    "eval/n166_night135_probe.txt",
    "eval/n166_smoke_local_probe.txt",
    "eval/n166_epub_timing.txt",
    "eval/n166_debt1_findings.md",
    "eval/n166_debt1_scan_out.txt",
    "eval/n166_debt2_findings.md",
    "eval/n166_debt2_dead_entries.txt",
    "eval/n166_debt3_findings.md",
    "eval/n166_debt3_pytest.txt",
    "eval/n166_spotcheck.txt",
    "eval/n166_spotcheck3.txt",
    "eval/n166_spotcheck4.txt",
]

out = ["# n166 evidence table — generated %s" % time.strftime("%Y-%m-%d %H:%M:%S %z"),
       "# 字节数与 SHA-256 均对提交前的工作区文件计算", "",
       "| 文件 | 字节 | SHA-256（前 16 位） |", "| --- | --- | --- |"]
for p in FILES:
    if not os.path.exists(p):
        out.append("| `%s` | 不存在 | — |" % p)
        continue
    data = open(p, "rb").read()
    out.append("| `%s` | %d | `%s` |" % (p, len(data), hashlib.sha256(data).hexdigest()[:16]))
txt = "\n".join(out) + "\n"
if sys.stdout.isatty():
    sys.stdout.write(txt)
else:
    open("eval/n166_evidence_table.txt", "w", encoding="utf-8", newline="\n").write(txt)
    sys.stdout.write("ok %d files -> eval/n166_evidence_table.txt\n" % len(FILES))
