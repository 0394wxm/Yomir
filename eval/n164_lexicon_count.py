# -*- coding: utf-8 -*-
"""n164_lexicon_count.py — Night 164 只读：词库条数实测（按 tests 既有的 _ORDERED_ALL 口径）。结果落盘 UTF-8。

用法: python eval/n164_lexicon_count.py <out.txt>
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from backend.glossary_lexicon_extra2 import _ORDERED_ALL  # noqa: E402

words = [e.get("word") for e in _ORDERED_ALL]
out = [
    "_ORDERED_ALL len=%d" % len(_ORDERED_ALL),
    "unique words=%d" % len(set(words)),
]
open(sys.argv[1], "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
