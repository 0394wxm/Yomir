# -*- coding: utf-8 -*-
"""night130_baseline_escape.py — N130 既存 1 箇所の U+7232 実字形を 6 文字エスケープ化（メモリ等価）。

対象＝backend/glossary_lexicon_extra2.py の 好學 条 meaning 内の論語引文（N79〜N89 期の旧条目・
N129 の U+7232 防護以前に生成）。N130 エスケープ収録機構のファイル字节 gate
（lexicon ソースに実字形 0 個＝任務書 §2）を基線から成立させるための変換。
変換前後で LEXICON_EXTRA2（全語形・読み・释义）と _ORDERED_ALL／総数のメモリ値は逐字同一。
使い方: python tools/night130_baseline_escape.py   （冪等：既に実字形 0 個なら何もしない）
"""
import hashlib
import importlib
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
PATH = os.path.join(ROOT, "backend", "glossary_lexicon_extra2.py")

U7232 = "\u7232"
U7232_ESC = chr(92) + "u7232"
U7232_BYTES = U7232.encode("utf-8")


def snap():
    import backend.glossary_lexicon_extra2 as e2
    importlib.reload(e2)
    blob = json.dumps(e2.LEXICON_EXTRA2, ensure_ascii=False, sort_keys=True)
    return (hashlib.sha256(blob.encode("utf-8")).hexdigest(),
            len(e2.LEXICON_EXTRA2), len(e2._ORDERED_ALL), e2.LEXICON_EXTRA2_SOURCE)


def main():
    raw = open(PATH, "rb").read()
    n = raw.count(U7232_BYTES)
    before = snap()
    if n == 0:
        print("[SKIP] extra2 source already has 0 U+7232 real-glyph bytes (lexicon_total=%d)" % before[2])
        return 0
    if n != 1:
        print("[FAIL] expected exactly 1 real-glyph occurrence, found %d — not touching" % n)
        return 2
    lines = raw.split(b"\n")
    idx = [i for i, ln in enumerate(lines) if U7232_BYTES in ln]
    assert len(idx) == 1, idx
    old_line = lines[idx[0]]
    anchor = "孰".encode("utf-8") + U7232_BYTES + "好學".encode("utf-8")
    if old_line.count(anchor) != 1 or '("好學"'.encode("utf-8") not in old_line:
        print("[FAIL] the single occurrence is not the expected 好學 meaning quotation — not touching")
        return 2
    new_line = old_line.replace(anchor, "孰".encode("utf-8") + U7232_ESC.encode("ascii") + "好學".encode("utf-8"))
    lines[idx[0]] = new_line
    out = b"\n".join(lines)
    assert out.count(U7232_BYTES) == 0
    assert len(out) == len(raw) + 3, (len(raw), len(out))   # 3 字节 UTF-8 → 6 字符 ASCII
    compile(out.decode("utf-8"), PATH, "exec")
    open(PATH, "wb").write(out)
    after = snap()
    assert before == after, (before, after)
    print("[OK] line %d: 好學 meaning quotation glyph -> 6-char escape; bytes %d -> %d; "
          "memory identical (sha256 %s, extra2=%d, lexicon_total=%d)"
          % (idx[0] + 1, len(raw), len(out), after[0][:16], after[1], after[2]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
