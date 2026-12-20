# -*- coding: utf-8 -*-
"""N191: NEC ZCode race 池語釈 262 条清洗后 195 条入词库（全库＋195）。

对账（tools/night191_lexicon_build.py 実算）：kept_clean 192 −循环释义 7
（数・色・徳・卵・孫・雄・妻）＋误杀回补 10（又・斉・内・法・告・本・韓・
微生・仲・喝）−撞词 0 ＝ 195。片假名读音转平假名 11 条（耒・割・燕・淵・
膚・師・散・伐・奔・宰・告）；NEC ZCode 生成・審査＋人工通読清洗、
无 weblio 双证据、未人工校对。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.glossary_lexicon_extra2 import (  # noqa: E402
    LEXICON_EXTRA2, N191_RACE_WASH, _ORDERED_ALL, find_in_lexicon2)
from backend.glossary_lexicon import GLOSSARY_LEXICON as _BASE  # noqa: E402
import backend.glossary_lexicon_extra as _extra_mod  # noqa: E402

N_N191 = 195   # N191 NEC ZCode race 池語釈清洗入库 195 条

BACKFILL = ("又", "斉", "内", "法", "告", "本", "韓", "微生", "仲", "喝")
CIRCULAR = ("数", "色", "徳", "卵", "孫", "雄", "妻")

N191_WORDS = [w for w, r, m in N191_RACE_WASH]


def test_n191_counts():
    assert len(N191_RACE_WASH) == N_N191   # race 池 262 条清洗后入库
    assert len(LEXICON_EXTRA2) == 2058     # 1863＋N191 195
    assert len(_ORDERED_ALL) == 2556       # 全库＝本体 498＋extra2 2058
    assert len({e["word"] for e in _ORDERED_ALL}) == 2556   # 词头全唯一


def test_n191_backfill_10_in_lexicon():
    for w in BACKFILL:
        assert w in N191_WORDS, w
        assert any(e["word"] == w for e in _ORDERED_ALL), w


def test_n191_circular_7_not_in_batch():
    for w in CIRCULAR:
        assert w not in N191_WORDS, w


def test_n191_no_katakana_in_batch_readings():
    for w, r, m in N191_RACE_WASH:
        assert not any(0x30A1 <= ord(c) <= 0x30FA for c in r), (w, r)


def test_n191_no_dup_no_collision_with_old():
    assert len(N191_WORDS) == len(set(N191_WORDS))
    old = ({e["word"] for e in _BASE}
           | {e["word"] for e in _extra_mod.as_dicts()}
           | ({e["word"] for e in LEXICON_EXTRA2} - set(N191_WORDS)))
    assert not (set(N191_WORDS) & old), sorted(set(N191_WORDS) & old)


def test_n191_find_in_lexicon2_hits():
    # 抽前 3 条经 find_in_lexicon2 必须命中且词条内容一致
    for w, r, m in N191_RACE_WASH[:3]:
        hits = find_in_lexicon2(w, max_hits=5)
        assert any(h["word"] == w and h["reading"] == r and h["meaning"] == m for h in hits), w
