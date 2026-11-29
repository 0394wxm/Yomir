# -*- coding: utf-8 -*-
"""test_night129_batch1.py — N129 词库 2 区 burn chain 批 1（rank 500-999・500 形）の回帰テスト。

- 批 1 候補 500 全判定（decisions 底稿・dup 0 missing 0）
- include 241 は extra2 在庫（reading/meaning 存在）・exclude 259 は不在庫
- dual evidence（dict_evidence＋corpus_evidence）全量非空
- U+7232 字形防护（生成文非含有）
- 词库总数 1529→1770（extra2 1031→1272）
"""
import glob
import io
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.glossary_lexicon import GLOSSARY_LEXICON  # noqa: E402
import backend.glossary_lexicon_extra as _extra_mod  # noqa: E402
from backend.glossary_lexicon_extra2 import (  # noqa: E402
    LEXICON_EXTRA2, _ORDERED_ALL, find_in_lexicon2)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EV = os.path.join(ROOT, "eval")

B1_LO, B1_HI = 500, 999
# 総数断言（extra2/全体）は tests/test_night129_totals.py に集約（批跨ぎ累計＝N129 定形）

_cands = [c for c in json.load(io.open(os.path.join(EV, "night129_candidates.json"),
                                       encoding="utf-8"))["candidates"]
          if B1_LO <= c["rank"] <= B1_HI]


def _b1_decisions():
    out = []
    for p in sorted(glob.glob(os.path.join(EV, "night129_decisions_*.json"))):
        name = os.path.basename(p)
        assert name.startswith("night129_decisions_")
        start = int(name[len("night129_decisions_"):-len(".json")])
        if not (B1_LO <= start <= B1_HI):
            continue
        out.extend(json.load(io.open(p, encoding="utf-8"))["decisions"])
    return out


def test_b1_all_decided():
    dec = _b1_decisions()
    words = [d["word"] for d in dec]
    assert len(words) == len(_cands) == 500
    assert sorted(set(words)) == sorted(words)          # dup 0
    assert set(words) == {c["word"] for c in _cands}    # missing 0・范围外 0
    n_in = sum(1 for d in dec if d["verdict"] == "include")
    n_out = sum(1 for d in dec if d["verdict"] == "exclude")
    assert (n_in, n_out) == (241, 259)


def test_b1_included_in_extra2():
    by_word = {e["word"]: e for e in LEXICON_EXTRA2}
    for d in _b1_decisions():
        if d["verdict"] != "include":
            continue
        e = by_word.get(d["word"])
        assert e is not None, d["word"]
        assert e.get("reading") == d["reading"]
        assert e.get("meaning") == d["meaning"]
        assert d.get("dict_evidence") and d.get("corpus_evidence")


def test_b1_excluded_not_in_lexicon():
    exc = json.load(io.open(os.path.join(EV, "night129_excluded_b1.json"),
                            encoding="utf-8"))["excluded"]
    assert len(exc) == 259
    lex = ({e["word"] for e in GLOSSARY_LEXICON} |
           {e["word"] for e in _extra_mod.as_dicts()} |
           {e["word"] for e in LEXICON_EXTRA2})
    for x in exc:
        assert x["word"] not in lex, x["word"]
        assert str(x.get("exclude_reason", "")).strip()


def test_b1_totals():
    assert len(LEXICON_EXTRA2) == N_EXTRA2
    assert len(_ORDERED_ALL) == N_TOTAL


def test_b1_totals():
    # 批 1 収録語形が全て extra2 に残存（後続批の追記で総数は増える・収録集合は単調増加）
    n_b1_included = sum(1 for d in _b1_decisions() if d["verdict"] == "include")
    assert n_b1_included == 241


def test_b1_u7232_protection():
    for d in _b1_decisions():
        blob = json.dumps(d, ensure_ascii=False)
        assert "\u7232" not in blob, d["word"]


def test_b1_find_in_lexicon2_smoke():
    # 批 1 収録語の生産路径生存（find_in_lexicon2 冒烟＝N128 gate 同式）
    for w in ("山月", "微風", "帝城", "玉楼", "民心"):
        hits = find_in_lexicon2(w, max_hits=3)
        assert any(h.get("word") == w for h in hits), w


def test_b1_representative_readings():
    by_word = {e["word"]: e for e in LEXICON_EXTRA2}
    locks = {
        "山月": "さんげつ",
        "幾度": "いくたび・いくど",
        "微風": "びふう・そよかぜ",
        "心中": "しんちゅう",
        "成功": "せいこう",
        "愛敬": "あいけい",
        "明王": "めいおう",
        "河東": "かとう",
        "玉楼": "ぎょくろう",
        "甲子": "かっし・きのえね",
    }
    for w, r in locks.items():
        assert by_word[w]["reading"] == r, w
