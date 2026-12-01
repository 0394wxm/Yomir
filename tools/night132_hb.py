# -*- coding: utf-8 -*-
"""night132_hb.py — N132 SHIFT_LOG 心跳工具（LF 二進追加・N120 定形継承）。

night131_hb.py のクローン（N131→N132）＋N130 坑位の U+7232 心跳行禁令。
使い方: python tools/night132_hb.py <message-file(utf-8)>
行形式＝N114 形「YYYY-MM-DD HH:MM N132 …」。
checkout 後の autocrlf CRLF 重写対策：HEAD 指定で blob 原字节を取得→LF 写回。
v2 追記式：working 先頭が blob と一致する場合は追記のみ（先行心跳を保持）。
"""
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")

msg_path = sys.argv[1]
msg = open(msg_path, encoding="utf-8").read().strip()
assert "\n" not in msg, "心跳は 1 行のみ"
assert "\u7232" not in msg, "U+7232 実字形は心跳行に書かない（エスケープ表記または U+7232 と記す）"
blob = subprocess.check_output(["git", "show", "HEAD:SHIFT_LOG.md"])
assert blob.endswith(b"\n"), "HEAD blob は LF 終端でない"
data = ("%s N132 %s\n" % (time.strftime("%Y-%m-%d %H:%M"), msg)).encode("utf-8")
assert b"\r" not in data, "CRLF in appended line (LF 追加違反)"
cur = open("SHIFT_LOG.md", "rb").read()
if cur.startswith(blob):
    out = cur + data
else:
    out = blob + data
open("SHIFT_LOG.md", "wb").write(out)
new = open("SHIFT_LOG.md", "rb").read()
assert new[:len(blob)] == blob, "prefix invariance broke"
assert new.endswith(data), "append tail mismatch"
assert b"\r" not in new[len(blob):], "CRLF in appended region"
print("OK %s N132 (base %d + line %d bytes)"
      % (time.strftime("%Y-%m-%d %H:%M"), len(out) - len(data), len(data)))
