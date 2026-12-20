# -*- coding: utf-8 -*-
"""N175: Kaggle GPU 批量推理語釈 400 条清洗后 290 条入词库（2071→2361）。

清洗口径：重叠既有 21 条丢弃、1 字词 42 条丢弃、现代常用词等
47 条丢弃；错误读音/释义逐条修正；例句（模型创作）不入产品；
≥2 字文法功能词释义改写后以 function kind 入库。
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from backend.glossary_lexicon_extra2 import (  # noqa: E402
    LEXICON_EXTRA2, N175_CONTENT, N175_FUNCTION, _ORDERED_ALL,
    find_in_lexicon2)


def _by_word(word):
    return [e for e in _ORDERED_ALL if e.get("word") == word]


def test_n175_counts():
    assert len(N175_CONTENT) == 269
    assert len(N175_FUNCTION) == 21
    assert len(LEXICON_EXTRA2) == 2058
    assert len(_ORDERED_ALL) == 2556


def test_n175_no_duplicates_with_existing():
    words = [e["word"] for e in _ORDERED_ALL]
    assert len(words) == len(set(words))


def test_n175_fixed_readings():
    assert _by_word("御成敗")[0]["reading"] == "ごせいばい"
    assert _by_word("仰せ")[0]["reading"] == "おおせ"
    assert _by_word("畏まる")[0]["reading"] == "かしこまる"
    assert _by_word("物の怪")[0]["reading"] == "もののけ"
    assert _by_word("地租改正")[0]["reading"] == "ちそかいせい"
    assert _by_word("給ふ")[0]["reading"] == "たまう"
    assert _by_word("をかし")[0]["reading"] == "おかし"


def test_n175_fixed_meanings():
    assert "打消推量" in _by_word("まじ")[0]["meaning"]
    assert "法相宗" in _by_word("興福寺")[0]["meaning"]
    assert "�" not in _by_word("籠城")[0]["meaning"]


def test_n175_dropped_noise_absent():
    # 1 字仮名・现代常用词・括号形词形不入词库（既有条目除外）
    for w in ("き", "り", "じ", "歩く", "見る", "いと", "たい",
              "なり（推定）", "たり（完了）"):
        assert not _by_word(w), w


def test_n175_find_smoke():
    hits = find_in_lexicon2("御成敗式目を定む", max_hits=5)
    assert hits[0]["word"] == "御成敗"
    hits = find_in_lexicon2("もののあはれを知る", max_hits=5)
    assert hits[0]["word"] == "もののあはれ"
    hits = find_in_lexicon2("行くまじ", max_hits=5)
    assert any(h["word"] == "まじ" for h in hits)
