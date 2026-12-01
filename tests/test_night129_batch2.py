# -*- coding: utf-8 -*-
"""test_night129_batch2.py — N129 词库 2 区 burn chain 批 2（rank 1000-1499・500 形）の回帰テスト。

批別断言のみ（総数は test_night129_totals.py）。
"""
import glob
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.glossary_lexicon_extra2 import LEXICON_EXTRA2, find_in_lexicon2  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EV = os.path.join(ROOT, "eval")

B2_LO, B2_HI = 1000, 1499

_cands = [c for c in json.load(io.open(os.path.join(EV, "night129_candidates.json"),
                                       encoding="utf-8"))["candidates"]
          if B2_LO <= c["rank"] <= B2_HI]


def _b2_decisions():
    out = []
    for p in sorted(glob.glob(os.path.join(EV, "night129_decisions_*.json"))):
        name = os.path.basename(p)
        assert name.startswith("night129_decisions_")
        start = int(name[len("night129_decisions_"):-len(".json")])
        if not (B2_LO <= start <= B2_HI):
            continue
        out.extend(json.load(io.open(p, encoding="utf-8"))["decisions"])
    return out


def test_b2_all_decided():
    dec = _b2_decisions()
    words = [d["word"] for d in dec]
    assert len(words) == len(_cands) == 500
    assert sorted(set(words)) == sorted(words)
    assert set(words) == {c["word"] for c in _cands}
    n_in = sum(1 for d in dec if d["verdict"] == "include")
    n_out = sum(1 for d in dec if d["verdict"] == "exclude")
    assert (n_in, n_out) == (248, 252)


def test_b2_included_in_extra2():
    by_word = {e["word"]: e for e in LEXICON_EXTRA2}
    for d in _b2_decisions():
        if d["verdict"] != "include":
            continue
        e = by_word.get(d["word"])
        assert e is not None, d["word"]
        assert e.get("reading") == d["reading"]
        assert e.get("meaning") == d["meaning"]
        assert d.get("dict_evidence") and d.get("corpus_evidence")


def test_b2_excluded_not_in_lexicon():
    exc = json.load(io.open(os.path.join(EV, "night129_excluded_b2.json"),
                            encoding="utf-8"))["excluded"]
    assert len(exc) == 252
    by_word = {e["word"] for e in LEXICON_EXTRA2}
    for x in exc:
        assert x["word"] not in by_word, x["word"]
        assert str(x.get("exclude_reason", "")).strip()


def test_b2_included_count():
    assert sum(1 for d in _b2_decisions() if d["verdict"] == "include") == 248


def test_b2_u7232_protection():
    for d in _b2_decisions():
        blob = json.dumps(d, ensure_ascii=False)
        assert "\u7232" not in blob, d["word"]


def test_b2_find_in_lexicon2_smoke():
    for w in ("灯前", "舟中", "表裏", "黄河", "黎民"):
        hits = find_in_lexicon2(w, max_hits=3)
        assert any(h.get("word") == w for h in hits), w


def test_b2_representative_readings():
    by_word = {e["word"]: e for e in LEXICON_EXTRA2}
    locks = {
        "石上": "せきじょう",
        "心中": "しんちゅう",
        "稚子": "ちし",
        "粒粒": "りゅうりゅう",
        "赤子": "せきし・あかご",
        "蒹葭": "ケンカ",
        "虚無": "きょむ",
        "闕如": "けつじょ",
        "飛鳥": "ひちょう",
        "鹿角": "ろっかく",
    }
    for w, r in locks.items():
        assert by_word[w]["reading"] == r, w
