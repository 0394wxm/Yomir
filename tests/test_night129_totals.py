# -*- coding: utf-8 -*-
"""test_night129_totals.py — N129 词库 2 区 burn chain 累計総数断言（批跨ぎ単一箇所）。

批別のテストは tests/test_night129_batch<N>.py（批別判定・収録/排除の集合断言）。
総数は批ごとに増えるので本ファイルの定数だけを追記更新する（N79〜N89 必要伴随
定数パターンの集約版）。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.glossary_lexicon import GLOSSARY_LEXICON  # noqa: E402
import backend.glossary_lexicon_extra as _extra_mod  # noqa: E402
from backend.glossary_lexicon_extra2 import LEXICON_EXTRA2, _ORDERED_ALL  # noqa: E402

# N129 累計（批 1: 241・批 2: +248・批 3: +29・批 4: +20＝538）
# N130：批 5（rank 2500-2999・500 形）＋批 6（rank 3000-3073・74 形）は収録 0／排除 574 → 定数は不変
#（2 区 2574 形の全判定完了＝収録 538／排除 2036・集合断言は tests/test_night129_batch6.py）
N_BASE = 498          # N127 死条目 2 削除（old 207＋extra 291）
N_EXTRA2_PRE = 1031   # N79〜N89 追加済み
N_N129 = 538          # N129 批 1-4 累計収録
N_N132 = 1            # N132 無爲 1 条
N_N137 = 3            # N137 Jisho.org 3 条
N_N175 = 290  # N175 Kaggle 語釈清洗 290 条
N_N191 = 195  # N191 NEC ZCode race 池語釈清洗 195 条
N_N201 = 3    # N201 論語・学而 3 条
N_EXTRA2 = N_EXTRA2_PRE + N_N129 + N_N132 + N_N137 + N_N175 + N_N191 + N_N201   # 2061
N_TOTAL = 1529 + N_N129 + N_N132 + N_N137 + N_N175 + N_N191 + N_N201            # 2559


def test_n129_lexicon_totals():
    assert len(LEXICON_EXTRA2) == N_EXTRA2
    assert len(_ORDERED_ALL) == N_TOTAL


def test_n129_composition():
    assert len({e["word"] for e in GLOSSARY_LEXICON}) == N_BASE
    assert len({e["word"] for e in _extra_mod.as_dicts()}) == 291
    assert len({e["word"] for e in LEXICON_EXTRA2}) == N_EXTRA2
