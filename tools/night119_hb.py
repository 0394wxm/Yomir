# -*- coding: utf-8 -*-
"""night119_hb.py — N119 SHIFT_LOG 心跳工具（LF 二进制追加・N117 坑位④継承）。

用法: python -I tools/night119_hb.py <message-file(utf-8)>
行形式＝N114 形「YYYY-MM-DD HH:MM N119 …」（N117 坑位①）・N115 変体形式禁止。
追加後 assert：ファイル尾＝追加分と一致＋追加分に \\r 非在（LF 追加の実証）。
"""
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")

msg_path = sys.argv[1]
msg = open(msg_path, encoding="utf-8").read().strip()
assert "\n" not in msg, "心跳は 1 行のみ"
data = ("%s N119 %s\n" % (time.strftime("%Y-%m-%d %H:%M"), msg)).encode("utf-8")
with open("SHIFT_LOG.md", "ab") as f:
    f.write(data)
tail = open("SHIFT_LOG.md", "rb").read()[-len(data):]
assert tail == data, "append tail mismatch"
assert b"\r" not in data, "CRLF in appended line (LF 追加違反＝N117 坑位④)"
print("OK %s N119 (%d bytes)" % (time.strftime("%Y-%m-%d %H:%M"), len(data)))
