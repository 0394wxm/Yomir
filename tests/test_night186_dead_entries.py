# -*- coding: utf-8 -*-
"""test_night186_dead_entries.py — N186 死条目审计与数据缺陷清理的回归测试。

依据＝REPORT_NIGHT166 §6-②（当时 2071 条里死条目 235、一条未动）＋待拍板 N5
「b 然后 a」；N168 已修 L3 的 4 条硬信号。N186 在现行 2361 条词库上重测
（tools/night186_dead_audit.py → eval/night186_dead_audit.txt）：
  L1 白文零命中 372（core_old 60／N175 批 170／其余 extra2 142）、其中全语料零命中 184、
  准死（白文出现 1〜4 次）140；硬信号 H1〜H7 全 0。
清理只动明确的数据缺陷、**不删任何条目**（L1 的删除仍需人工判断＝N166 原建议）：
  ① _OLD_FUNCTION_WORDS 的失效成员 " 得べからず" → "得べからず"（N168 去首空格时漏改，
     「得べからず」自 N168 起丢了 function 标注）；
  ② 16 条释义里的简体字改为日本字形（可爱い→可愛い、古诗→古詩 等）；
  ③ 「居」的读法 ゐ → い（文件声明是現代仮名遣い）。
"""
import os
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402

import backend.glossary_lexicon as gl  # noqa: E402
import backend.glossary_lexicon_extra as gle  # noqa: E402
from backend.glossary_lexicon_extra2 import LEXICON_EXTRA2, _ORDERED_ALL, find_in_lexicon2  # noqa: E402

FIXED_MEANINGS = {
    # glossary_lexicon.py（本体 207 条側）
    "うつくし": "可愛い",
    "御する": "馭する",
    "顔回": "顏回",
    "廃す": "中絶する",
    # glossary_lexicon_extra2.py
    "虞舜": "堯に仕えて",
    "長楽": "漢の長楽宮の称。長き楽しみの義もある。",
    "張僧繇": "創始した",
    "河漢": "古詩十九首「皎皎たる河漢の女」",
    "胡馬": "古詩十九首「胡馬は北風に依り",
    "何処": "疑問の代名詞",
    "東夷": "日本義は語料義と別",
    "緑陰": "木の緑の蔭。青葉の蔭。",
    "酴醿": "薔薇の類の花",
    "金声": "銅鑼の音",
    "繊繊": "古詩「繊繊として素手を出だす」",
    "剛強": "剛強で屈しないさま。",
}


def _by_word(word):
    return [e for e in _ORDERED_ALL if e["word"] == word]


def _simplified_suspect(ch):
    """N126/N166/N186 审计同款：非 JIS X 0208・可 GB2312・不可 Big5 的字（全角チルダ除外）。"""
    o = ord(ch)
    if o < 0x80 or o == 0xFF5E:
        return False
    try:
        ch.encode("iso2022_jp")
        return False
    except UnicodeEncodeError:
        pass
    try:
        ch.encode("gb2312")
    except UnicodeEncodeError:
        return False
    try:
        ch.encode("big5")
        return False
    except UnicodeEncodeError:
        return True


# ---------------------------------------------------------------------------
# 条数不变（一条未删）
# ---------------------------------------------------------------------------

def test_lexicon_counts_unchanged_no_deletion():
    assert gl._OLD_SIZE == 207
    assert len(gl.GLOSSARY_LEXICON) == 498
    assert len(gle.as_dicts()) == 291
    assert len(LEXICON_EXTRA2) == 2061
    assert len(_ORDERED_ALL) == 2559
    assert len({e["word"] for e in _ORDERED_ALL}) == 2559   # 词头全唯一


def test_known_dead_entries_kept_pending_human_review():
    """L1 白文零命中的条目一条都没删（如「苛政は虎よりも猛し」「臥薪嘗胆」等故事成语）。"""
    for w in ("苛政は虎よりも猛し", "臥薪嘗胆", "朝三暮四", "四面楚歌", "画竜点睛"):
        assert len(_by_word(w)) == 1, w


# ---------------------------------------------------------------------------
# ① 功能词表的失效成员
# ---------------------------------------------------------------------------

def test_function_word_list_has_no_stale_member():
    heads = {unicodedata.normalize("NFC", e["word"]).strip()
             for e in gl.GLOSSARY_LEXICON[:gl._OLD_SIZE]}
    stale = sorted(w for w in gl._OLD_FUNCTION_WORDS if unicodedata.normalize("NFC", w).strip() not in heads)
    assert stale == [], stale
    assert " 得べからず" not in gl._OLD_FUNCTION_WORDS
    assert "得べからず" in gl._OLD_FUNCTION_WORDS


def test_tokubekarazu_is_function_again():
    core = next(e for e in gl.GLOSSARY_LEXICON if e["word"] == "得べからず")
    assert core.get("kind") == "function"
    merged = _by_word("得べからず")
    assert len(merged) == 1 and merged[0].get("kind") == "function"
    assert merged[0]["reading"] == "うべからず"
    # 生产查找冒烟：句中出现即命中
    assert any(h["word"] == "得べからず" for h in find_in_lexicon2("兎は復た得べからず。"))


# ---------------------------------------------------------------------------
# L3：硬信号与软信号全 0
# ---------------------------------------------------------------------------

def test_no_hard_signals():
    bad = []
    for e in _ORDERED_ALL:
        w, r, m = e.get("word", ""), e.get("reading", ""), e.get("meaning", "")
        if not w.strip() or w != w.strip() or any(unicodedata.category(c) in ("Cc", "Cf", "Zs") for c in w):
            bad.append(("H1/H4", w))
        if w and unicodedata.normalize("NFC", w) != w:
            bad.append(("H5", w))
        if not r.strip() or not any("\u3041" <= c <= "\u30ff" for c in r):
            bad.append(("H2/H6", w))
        if not m.strip() or not any("\u3041" <= c <= "\u30ff" or "\u4e00" <= c <= "\u9fff" for c in m):
            bad.append(("H3/H7", w))
    assert bad == [], bad


def test_no_historical_kana_in_readings():
    bad = [(e["word"], e["reading"]) for e in _ORDERED_ALL if any(c in "ゐゑヰヱ" for c in e.get("reading", ""))]
    assert bad == [], bad


def test_no_simplified_chinese_suspect_chars():
    bad = [(e["word"], c, field) for e in _ORDERED_ALL
           for field in ("reading", "meaning") for c in e.get(field, "") if _simplified_suspect(c)]
    assert bad == [], bad


# ---------------------------------------------------------------------------
# ②③ 逐条修后值
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("word,expected", sorted(FIXED_MEANINGS.items()))
def test_fixed_meanings(word, expected):
    rows = _by_word(word)
    assert len(rows) == 1, word
    assert expected in rows[0]["meaning"], (word, rows[0]["meaning"])


def test_i_reading_modernized():
    rows = _by_word("居")
    assert len(rows) == 1
    assert rows[0]["reading"] == "い"
