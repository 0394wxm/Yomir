# -*- coding: utf-8 -*-
"""n166_hb_fix.py — 撤回刚才追加的进度心跳（时间戳凭印象写成了 02:10，实际 02:06:07 落盘）。
只截掉本次追加的字节：先断言尾部长度与首尾内容都与那条心跳一致，文件其余部分不动。"""
PATH = "SHIFT_LOG.md"
OLD_LEN = 224445          # 两条心跳之前的长度
CUR_LEN = 227215          # 开工心跳＋（第二次追加的）进度心跳之后的长度
data = open(PATH, "rb").read()
appended = data[OLD_LEN:]
assert len(data) == CUR_LEN, "SHIFT_LOG 当前长度不是 %d，放弃（%d）" % (CUR_LEN, len(data))
# 尾部应是「进度心跳」这一条：最后一个空行之后的内容
last_nl = data.rstrip(b"\n").rfind(b"\n")
last_blank = data.rstrip(b"\n").endswith(b"\n")
last_line = data.rstrip(b"\n").split(b"\n\n")[-1]
assert last_line.startswith(b"2026-12-12 | Night 166 | Progress heartbeat ("), "最后一条不是进度心跳，放弃"
assert b"37 \xe9\xa1\xb9" in last_line, "最后一条进度心跳里没有「37 项」，放弃"   # 「项」的 UTF-8 = e9 a1 b9
cut = len(data) - len(b"\n" + last_line + b"\n")
assert data[cut:] == b"\n" + last_line + b"\n"
with open(PATH, "r+b") as f:
    f.truncate(cut)
chk = open(PATH, "rb").read()
assert len(chk) == cut and chk == data[:cut]
print("truncated back to", len(chk), "bytes (removed last progress heartbeat)")
