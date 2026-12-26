# -*- coding: utf-8 -*-
"""test_night127_dead_entries.py — N127 旧账拍板实施（死条目 2 条削除）的回归测试。

依据＝REPORT_NIGHT126 §3 拍板表 #5（ユーザー 2026-11-29 拍板＝全按推奨）
＋REPORT_NIGHT76 §3.3（死条目原文）＋tools/night126_lex_audit.py #5
（golden_8165 语形 0 命中再実測）。実施＝tools/night127_dead_build.py
（N79 build 方法論の削除版・decisions 底稿 eval/night127_decisions_dead.json）。

- 删除 2 条（读法双无拠＋语料 0 命中＝死条目）：㡯（U+386F・old idx 127・とこ）、
  食ぶ（old idx 129・くらう）——両词形が词库全体（本体／extra2／_ORDERED_ALL）不在；
- 保持 3 条（読み有拠＋故事本体語料実在＝N126 §3 #5 区分）：鼓腹撃壌（こふくげきじょう）、
  三人虎（さんにんとら）、孟母断機（もうぼだんき）——削除後の新位置 lock 込み；
- 词库 1529＝old 207＋extra 291＋extra2 1031（削除前 209+291+1031=1531 から −2）；
- 玷く（おかす）在庫 lock＝#6 维持现状（N126 §3 #6・削除対象外）。
U+7232 字形防护：本文件は U+7232 非含有・㡯 は \u386f エスケープ（N126 先例）。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import backend.glossary_lexicon as gl  # noqa: E402
from backend.glossary_lexicon import GLOSSARY_LEXICON  # noqa: E402
from backend.glossary_lexicon_extra import as_dicts  # noqa: E402
from backend.glossary_lexicon_extra2 import _ORDERED_ALL, LEXICON_EXTRA2  # noqa: E402

DEAD = ["\u386f", "食ぶ"]  # \u386f＝㡯（U+386F・字形裸書き回避＝N126 audit 同款）


def _core_word(word):
    return [e for e in GLOSSARY_LEXICON if e["word"] == word]


def test_dead_386f_removed():
    w = DEAD[0]  # \u386f＝㡯（old idx 127・とこ）
    assert not _core_word(w), "死条目 %r が本体 GLOSSARY_LEXICON に残留" % w
    assert not [e for e in LEXICON_EXTRA2 if e.get("word") == w], \
        "死条目 %r が LEXICON_EXTRA2 に残留" % w
    assert not [e for e in _ORDERED_ALL if e.get("word") == w], \
        "死条目 %r が _ORDERED_ALL（生産查找路径）に残留" % w


def test_dead_tabu_removed():
    w = DEAD[1]  # 食ぶ（old idx 129・くらう）
    assert not _core_word(w), "死条目 %r が本体 GLOSSARY_LEXICON に残留" % w
    assert not [e for e in LEXICON_EXTRA2 if e.get("word") == w], \
        "死条目 %r が LEXICON_EXTRA2 に残留" % w
    assert not [e for e in _ORDERED_ALL if e.get("word") == w], \
        "死条目 %r が _ORDERED_ALL（生産查找路径）に残留" % w


def test_keep_kofuku_gekijou():
    rows = _core_word("鼓腹撃壌")
    assert len(rows) == 1 and rows[0]["reading"] == "こふくげきじょう"
    assert GLOSSARY_LEXICON[104]["word"] == "鼓腹撃壌"  # 削除位置（old 127）より前＝idx 不変


def test_keep_sannin_tora():
    rows = _core_word("三人虎")
    assert len(rows) == 1 and rows[0]["reading"] == "さんにんとら"
    assert GLOSSARY_LEXICON[116]["word"] == "三人虎"  # 同上＝idx 不変


def test_keep_mobo_danki():
    rows = _core_word("孟母断機")
    assert len(rows) == 1 and rows[0]["reading"] == "もうぼだんき"
    assert GLOSSARY_LEXICON[205]["word"] == "孟母断機"  # 207→205＝削除 2 条の前倒し


def test_lexicon_size_1529():
    assert gl._OLD_SIZE == 207  # 209→207＝死条目 2 削除
    assert len(GLOSSARY_LEXICON) == 498
    assert len(as_dicts()) == 291
    assert len(LEXICON_EXTRA2) == 2061  # 1031＋N129 批1-4 538＋N132 1＋N137 3＋N175 290＋N191 195＋N201 3
    assert len(_ORDERED_ALL) == 2559  # 1529＋N129 批1-4 538＋N132 1＋N137 3＋N175 290＋N191 195＋N201 3


def test_keep_mono_okasu_lock():
    rows = _core_word("玷く")
    assert len(rows) == 1 and rows[0]["reading"] == "おかす"
    assert GLOSSARY_LEXICON[133]["word"] == "玷く"  # 135→133＝#6 维持现状（削除対象外 lock）
