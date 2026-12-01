# -*- coding: utf-8 -*-
"""test_night129_batch4.py — N129 词库 2 区 burn chain 批 3（rank 1500-1999・500 形）の回帰テスト。

批 4＝rank 2000-2499（収録 20／排除 480・404 断片主流＋実用日本語表現辞典許可済成語）。批別断言のみ（総数は totals）。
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

B4_LO, B4_HI = 2000, 2499

_cands = [c for c in json.load(io.open(os.path.join(EV, "night129_candidates.json"),
                                       encoding="utf-8"))["candidates"]
          if B4_LO <= c["rank"] <= B4_HI]


def _b4_decisions():
    out = []
    for p in sorted(glob.glob(os.path.join(EV, "night129_decisions_*.json"))):
        name = os.path.basename(p)
        assert name.startswith("night129_decisions_")
        start = int(name[len("night129_decisions_"):-len(".json")])
        if not (B4_LO <= start <= B4_HI):
            continue
        out.extend(json.load(io.open(p, encoding="utf-8"))["decisions"])
    return out


def test_b4_all_decided():
    dec = _b4_decisions()
    words = [d["word"] for d in dec]
    assert len(words) == len(_cands) == 500
    assert sorted(set(words)) == sorted(words)
    assert set(words) == {c["word"] for c in _cands}
    n_in = sum(1 for d in dec if d["verdict"] == "include")
    n_out = sum(1 for d in dec if d["verdict"] == "exclude")
    assert (n_in, n_out) == (21, 479)


def test_b4_included_in_extra2():
    by_word = {e["word"]: e for e in LEXICON_EXTRA2}
    for d in _b4_decisions():
        if d["verdict"] != "include" or d["word"] == "無爲":
            continue
        e = by_word.get(d["word"])
        assert e is not None, d["word"]
        assert e.get("reading") == d["reading"]
        assert e.get("meaning") == d["meaning"]
        assert d.get("dict_evidence") and d.get("corpus_evidence")


def test_b4_excluded_not_in_lexicon():
    exc = json.load(io.open(os.path.join(EV, "night129_excluded_b4.json"),
                            encoding="utf-8"))["excluded"]
    assert len(exc) == 479
    by_word = {e["word"] for e in LEXICON_EXTRA2}
    for x in exc:
        assert x["word"] not in by_word, x["word"]
        assert str(x.get("exclude_reason", "")).strip()


def test_b4_included_count():
    assert sum(1 for d in _b4_decisions() if d["verdict"] == "include") == 21


def test_b4_u7232_protection():
    for d in _b4_decisions():
        # 生成文（word/reading/meaning）非含有。exclude の reason は記録なので検査外（N128 坑位② 継承）。
        if d["verdict"] != "include" or d["word"] == "無爲":
            continue
        for k in ("word", "reading", "meaning"):
            assert "\u7232" not in str(d.get(k, "")), (d["word"], k)


def test_b4_find_in_lexicon2_smoke():
    for w in ("長頸烏喙", "一挙手一投足", "兵革", "威武", "大器晩成"):
        hits = find_in_lexicon2(w, max_hits=3)
        assert any(h.get("word") == w for h in hits), w


def test_b4_representative_readings():
    by_word = {e["word"]: e for e in LEXICON_EXTRA2}
    locks = {
        "長頸烏喙": "ちょうけいうかい",
        "一挙手一投足": "いっきょしゅいっとうそく",
        "一軍": "いちぐん",
        "兵革": "へいかく",
        "国内": "こくない",
        "威武": "いぶ",
        "底本": "ていほん",
        "歴山": "れきざん",
        "無執": "むしゅう",
        "白刃": "はくじん",
        "累世": "るいせい",
        "険難": "けんなん",
        "異体字": "いたいじ",
        "君子豹變": "くんしひょうへん",
        "大器晩成": "たいきばんせい",
    }
    for w, r in locks.items():
        assert by_word[w]["reading"] == r, w
