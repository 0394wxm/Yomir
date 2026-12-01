# -*- coding: utf-8 -*-
"""test_night129_batch3.py — N129 词库 2 区 burn chain 批 3（rank 1500-1999・500 形）の回帰テスト。

批 3＝len 3-4 字の断片系ゾーン（収録 29／排除 471）。批別断言のみ（総数は totals）。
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

B3_LO, B3_HI = 1500, 1999

_cands = [c for c in json.load(io.open(os.path.join(EV, "night129_candidates.json"),
                                       encoding="utf-8"))["candidates"]
          if B3_LO <= c["rank"] <= B3_HI]


def _b3_decisions():
    out = []
    for p in sorted(glob.glob(os.path.join(EV, "night129_decisions_*.json"))):
        name = os.path.basename(p)
        assert name.startswith("night129_decisions_")
        start = int(name[len("night129_decisions_"):-len(".json")])
        if not (B3_LO <= start <= B3_HI):
            continue
        out.extend(json.load(io.open(p, encoding="utf-8"))["decisions"])
    return out


def test_b3_all_decided():
    dec = _b3_decisions()
    words = [d["word"] for d in dec]
    assert len(words) == len(_cands) == 500
    assert sorted(set(words)) == sorted(words)
    assert set(words) == {c["word"] for c in _cands}
    n_in = sum(1 for d in dec if d["verdict"] == "include")
    n_out = sum(1 for d in dec if d["verdict"] == "exclude")
    assert (n_in, n_out) == (29, 471)


def test_b3_included_in_extra2():
    by_word = {e["word"]: e for e in LEXICON_EXTRA2}
    for d in _b3_decisions():
        if d["verdict"] != "include":
            continue
        e = by_word.get(d["word"])
        assert e is not None, d["word"]
        assert e.get("reading") == d["reading"]
        assert e.get("meaning") == d["meaning"]
        assert d.get("dict_evidence") and d.get("corpus_evidence")


def test_b3_excluded_not_in_lexicon():
    exc = json.load(io.open(os.path.join(EV, "night129_excluded_b3.json"),
                            encoding="utf-8"))["excluded"]
    assert len(exc) == 471
    by_word = {e["word"] for e in LEXICON_EXTRA2}
    for x in exc:
        assert x["word"] not in by_word, x["word"]
        assert str(x.get("exclude_reason", "")).strip()


def test_b3_included_count():
    assert sum(1 for d in _b3_decisions() if d["verdict"] == "include") == 29


def test_b3_u7232_protection():
    for d in _b3_decisions():
        blob = json.dumps(d, ensure_ascii=False)
        assert "\u7232" not in blob, d["word"]


def test_b3_find_in_lexicon2_smoke():
    for w in ("函谷関", "平原君", "玉門関", "黄鶴楼", "呂氏春秋"):
        hits = find_in_lexicon2(w, max_hits=3)
        assert any(h.get("word") == w for h in hits), w


def test_b3_representative_readings():
    by_word = {e["word"]: e for e in LEXICON_EXTRA2}
    locks = {
        "上将軍": "じょうしょうぐん",
        "公冶長": "こうやちょう",
        "呂不韋": "りょふい",
        "行路難": "こうろなん",
        "呂氏春秋": "りょししゅんじゅう",
        "剛毅木訥": "ごうきぼくとつ",
        "子子孫孫": "ししそんそん",
        "巧言令色": "こうげんれいしょく",
        "玉石混淆": "ぎょくせきこんこう",
        "虎視眈眈": "こしたんたん",
    }
    for w, r in locks.items():
        assert by_word[w]["reading"] == r, w
