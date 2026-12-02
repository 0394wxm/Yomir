# -*- coding: utf-8 -*-
"""test_night129_batch6.py — N129 词库 2 区 burn chain 批 6（rank 3000-3073・74 形）の回帰テスト（N130 実施）。

批 6＝全 74 形が k=0（白文のみ）・freq 2・長 5-8 字の引用句断片。weblio 実測 73 形 HTTP404・
1 形 OK だが短編小説作品名辞典のみ → dual-evidence gate 不成立＝収録 0／排除 74（词库 2067 維持）。
批 6 の完了により 2 区（rank 500-3073・2574 形）は全判定済＝収録 539／排除 2035（N132 無爲 収録）。
U+7232 実字形は本ソースに書かない（"\u7232" は転義写源）。
"""
import glob
import io
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.glossary_lexicon_extra2 import LEXICON_EXTRA2, _ORDERED_ALL  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EV = os.path.join(ROOT, "eval")

B6_LO, B6_HI = 3000, 3073
G = "\u7232"
G_BYTES = G.encode("utf-8")

_all_cands = json.load(io.open(os.path.join(EV, "night129_candidates.json"), encoding="utf-8"))["candidates"]
_cands = [c for c in _all_cands if B6_LO <= c["rank"] <= B6_HI]


def _decisions(lo, hi):
    out = []
    for p in sorted(glob.glob(os.path.join(EV, "night129_decisions_*.json"))):
        start = int(os.path.basename(p)[len("night129_decisions_"):-len(".json")])
        if not (lo <= start <= hi):
            continue
        out.extend(json.load(io.open(p, encoding="utf-8"))["decisions"])
    return out


def _b6_decisions():
    return _decisions(B6_LO, B6_HI)


def test_b6_all_decided():
    dec = _b6_decisions()
    words = [d["word"] for d in dec]
    assert len(words) == len(_cands) == 74
    assert sorted(set(words)) == sorted(words)
    assert set(words) == {c["word"] for c in _cands}
    n_in = sum(1 for d in dec if d["verdict"] == "include")
    n_out = sum(1 for d in dec if d["verdict"] == "exclude")
    assert (n_in, n_out) == (0, 74)


def test_b6_candidates_shape():
    assert all(c["freq"] == 2 and c["freq_kakikudashi"] == 0 and c["freq_hakubun"] == 2 for c in _cands)
    assert min(len(c["word"]) for c in _cands) >= 5 and max(len(c["word"]) for c in _cands) <= 8
    assert _all_cands[-1]["rank"] == 3073


def test_b6_nothing_added_to_lexicon():
    by_word = {e["word"] for e in LEXICON_EXTRA2}
    for d in _b6_decisions():
        assert d["word"] not in by_word, d["word"]
    assert len(LEXICON_EXTRA2) == 1573
    assert len(_ORDERED_ALL) == 2071


def test_b6_excluded_file():
    p = os.path.join(EV, "night129_excluded_b6.json")
    assert open(p, "rb").read().count(G_BYTES) == 0
    exc = json.load(io.open(p, encoding="utf-8"))["excluded"]
    assert len(exc) == 74
    by_word = {e["word"] for e in LEXICON_EXTRA2}
    for x in exc:
        assert x["word"] not in by_word, x["word"]
        assert str(x.get("exclude_reason", "")).strip()
    assert {x["word"] for x in exc} == {c["word"] for c in _cands}


def test_b6_reason_categories():
    c = Counter(d["exclude_reason"] for d in _b6_decisions())
    assert c["404（句末助辞含み断片・辞書不載）"] == 26
    assert c["404（主語＋述語／述語＋目的語 連接断片・辞書不載）"] == 17
    assert c["404（接続節・そのほか構文断片・辞書不載）"] == 14
    assert c["404（呼称部・問答句断片・辞書不載）"] == 6
    assert c["404（引用句・成句断片・辞書不載）"] == 5
    assert c["404（名詞句断片・辞書不載）"] == 3
    assert c["404（数え構文・辞書不載）"] == 2
    assert sum(v for k, v in c.items() if k.startswith("404（")) == 73
    z = [k for k in c if k.startswith("weblio OK")]
    assert len(z) == 1 and c[z[0]] == 1 and "短編小説作品名辞典" in z[0]


def test_b6_only_weblio_page_is_work_title_dictionary():
    dec = {d["rank"]: d for d in _b6_decisions()}
    d = dec[3026]
    assert d["word"] == "小人閒居" + G + "不善" and d["verdict"] == "exclude"
    assert "作品名辞典" in d["exclude_reason"]


def test_b6_u7232_forms_all_excluded():
    """批 6 の U+7232 含有 8 形はすべて排除（7 形 404 構文断片＋1 形作品名辞典のみ）。"""
    g = [d for d in _b6_decisions() if G in d["word"]]
    assert len(g) == 8
    assert all(d["verdict"] == "exclude" for d in g)
    assert sum(1 for d in g if d["exclude_reason"].startswith("404（")) == 7
    assert {d["rank"] for d in g} == {3005, 3011, 3026, 3029, 3037, 3043, 3050, 3069}


def test_b6_judge_input_file():
    p = os.path.join(EV, "night129_judge_3000.txt")
    raw = open(p, "rb").read()
    assert raw.count(G_BYTES) == 0
    lines = [ln for ln in raw.decode("utf-8").splitlines() if ln.strip() and not ln.startswith("#")]
    assert len(lines) == 74
    assert all(ln.split("|")[2] == "X" and len(ln.split("|")) == 7 for ln in lines)
    assert [int(ln.split("|")[0]) for ln in lines] == list(range(3000, 3074))


def test_zone2_all_2574_decided():
    """2 区収尾：rank 500-3073・2574 形の全判定（N129 批 1-4＋N130 批 5/6）＝収録 539／排除 2035・重複 0。

    N137 で Jisho.org 辞書源を追加し、批 5 の排除 3 形（既往不咎・駟不及舌・粒粒皆辛苦）が
    双证据を満たして収録された——N129 判定時点の exclude 記録は不変（歴史的真実）。
    """
    dec = _decisions(500, 3073)
    words = [d["word"] for d in dec]
    assert len(words) == 2574 and len(set(words)) == 2574
    assert set(words) == {c["word"] for c in _all_cands}
    assert sum(1 for d in dec if d["verdict"] == "include") == 539
    assert sum(1 for d in dec if d["verdict"] == "exclude") == 2035
    n137_added = {"既往不咎", "駟不及舌", "粒粒皆辛苦"}
    by_word = {e["word"] for e in LEXICON_EXTRA2}
    assert all(d["word"] in by_word for d in dec if d["verdict"] == "include")
    assert all(d["word"] not in by_word for d in dec
               if d["verdict"] == "exclude" and d["word"] not in n137_added)
    exc = json.load(io.open(os.path.join(EV, "night129_excluded.json"), encoding="utf-8"))["excluded"]
    assert len(exc) == 2035
    assert {x["word"] for x in exc} == {d["word"] for d in dec if d["verdict"] == "exclude"}
