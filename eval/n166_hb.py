# -*- coding: utf-8 -*-
"""n166_hb.py — 往 SHIFT_LOG.md 末尾追加一条心跳（二进制追加，只加不改）。

用法: python eval/n166_hb.py <心跳文本文件>
格式沿用 N164/N165：原文件以 "\\n" 结尾时，追加 "\\n" + 行 + "\\n"（即行前留一个空行）。
写完回读，断言新文件 == 旧文件 + 追加字节；任何断言失败都不写盘。
"""
import sys
import time

PATH = "SHIFT_LOG.md"
MAX_LINE = 6000

line = open(sys.argv[1], "rb").read().strip()
assert line, "心跳文本为空"
# 时间戳由脚本在追加那一刻生成（不凭印象写）：文本里的 @@TIME@@ 会被替换成实际 HH:MM。
line = line.replace(b"@@TIME@@", time.strftime("%H:%M").encode("ascii"))
assert b"\n" not in line and b"\r" not in line, "心跳必须是单行"
assert len(line) <= MAX_LINE, "心跳过长: %d 字节" % len(line)
old = open(PATH, "rb").read()
assert old.endswith(b"\n"), "SHIFT_LOG 末尾不是换行，放弃追加"
assert not old.endswith(b"\n\n"), "SHIFT_LOG 末尾已是空行，放弃追加（避免双空行）"
payload = b"\n" + line + b"\n"
with open(PATH, "ab") as f:
    f.write(payload)
new = open(PATH, "rb").read()
assert new == old + payload, "回读与预期不一致"
print("ok %d -> %d bytes (+%d)" % (len(old), len(new), len(payload)))
