# -*- coding: utf-8 -*-
"""night128_hb.py — N128 SHIFT_LOG 心跳工具（LF 二进制追加・N120/N121/N122/N123/N124/N125/N126/N127 定形）。

night127_hb.py 的克隆（文件名 token 换 night128・N127→N128）。
使い方: python tools/night128_hb.py <message-file(utf-8)>
行形式＝N114 形「YYYY-MM-DD HH:MM N128 …」。
checkout 後の autocrlf CRLF 重写対策（N120 坑位）：**HEAD 指定**で blob 原字节取得
（N121 坑位③——master 指定は未提交心跳の間しか等価でない）→ 写回 LF → 追加。
追加後 assert：prefix 不変（blob 部分一字不動）＋尾＝追加分一致＋追加分に \r 非在。
v2 追記式（N122 坑位①修正）：working 先頭が blob と一致する場合は**追記のみ**
（未提交の先行心跳行を保持＝盲写 blob で先行行を抹消しない）。
"""
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")

msg_path = sys.argv[1]
msg = open(msg_path, encoding="utf-8").read().strip()
assert "\n" not in msg, "心跳は 1 行のみ"
blob = subprocess.check_output(["git", "show", "HEAD:SHIFT_LOG.md"])
assert blob.endswith(b"\n"), "HEAD blob は LF 終端でない"
data = ("%s N128 %s\n" % (time.strftime("%Y-%m-%d %H:%M"), msg)).encode("utf-8")
assert b"\r" not in data, "CRLF in appended line (LF 追加違反＝N117 坑位④)"
cur = open("SHIFT_LOG.md", "rb").read()
if cur.startswith(blob):
    # blob 前缀在位（未提交の先行心跳行を含む）＝追記のみ（v1 盲写 blob で先行行を
    # 抹消した N122 坑位①の修正・開工→進度→收工の追加順序を保持）
    out = cur + data
else:
    out = blob + data              # checkout 直後の CRLF 重写対策＝N120 定形の写回
open("SHIFT_LOG.md", "wb").write(out)
new = open("SHIFT_LOG.md", "rb").read()
assert new[:len(blob)] == blob, "prefix invariance broke"
assert new.endswith(data), "append tail mismatch"
assert b"\r" not in new[len(blob):], "CRLF in appended region"
print("OK %s N128 (base %d + line %d bytes)"
      % (time.strftime("%Y-%m-%d %H:%M"), len(out) - len(data), len(data)))
