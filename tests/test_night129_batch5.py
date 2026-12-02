# -*- coding: utf-8 -*-
"""test_night129_batch5.py — N129 词库 2 区 burn chain 批 5（rank 2500-2999・500 形）の回帰テスト（N130 実施）。

批 5＝全 500 形が k=0（白文のみ）・freq 2・長 4-8 字の引用句断片。weblio 実測 499 形 HTTP404・
1 形 OK だが近代文学作品名辞典のみ → dual-evidence gate 不成立＝収録 0／排除 500（词库 2067 維持）。
批別断言のみ（総数は tests/test_night129_totals.py）。U+7232 実字形は本ソースに書かない（"\u7232" は転義写源）。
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

B5_LO, B5_HI = 2500, 2999
G = "\u7232"
G_BYTES = G.encode("utf-8")

_cands = [c for c in json.load(io.open(os.path.join(EV, "night129_candidates.json"),
                                       encoding="utf-8"))["candidates"]
          if B5_LO <= c["rank"] <= B5_HI]


def _b5_decisions():
    out = []
    for p in sorted(glob.glob(os.path.join(EV, "night129_decisions_*.json"))):
        name = os.path.basename(p)
        start = int(name[len("night129_decisions_"):-len(".json")])
        if not (B5_LO <= start <= B5_HI):
            continue
        assert open(p, "rb").read().count(G_BYTES) == 0, name   # N130：decisions JSON は実字形を書かない
        out.extend(json.load(io.open(p, encoding="utf-8"))["decisions"])
    return out


def test_b5_all_decided():
    dec = _b5_decisions()
    words = [d["word"] for d in dec]
    assert len(words) == len(_cands) == 500
    assert sorted(set(words)) == sorted(words)
    assert set(words) == {c["word"] for c in _cands}
    n_in = sum(1 for d in dec if d["verdict"] == "include")
    n_out = sum(1 for d in dec if d["verdict"] == "exclude")
    assert (n_in, n_out) == (0, 500)


def test_b5_candidates_shape():
    assert all(c["freq"] == 2 and c["freq_kakikudashi"] == 0 and c["freq_hakubun"] == 2 for c in _cands)
    assert min(len(c["word"]) for c in _cands) >= 4 and max(len(c["word"]) for c in _cands) <= 8


N137_ADDED = {"既往不咎", "駟不及舌", "粒粒皆辛苦"}


def test_b5_nothing_added_to_lexicon():
    by_word = {e["word"] for e in LEXICON_EXTRA2}
    for d in _b5_decisions():
        if d["word"] not in N137_ADDED:
            assert d["word"] not in by_word, d["word"]
    assert len(LEXICON_EXTRA2) == 1573
    assert len(_ORDERED_ALL) == 2071


def test_b5_excluded_file():
    exc = json.load(io.open(os.path.join(EV, "night129_excluded_b5.json"), encoding="utf-8"))["excluded"]
    assert len(exc) == 500
    by_word = {e["word"] for e in LEXICON_EXTRA2}
    for x in exc:
        if x["word"] not in N137_ADDED:
            assert x["word"] not in by_word, x["word"]
        assert str(x.get("exclude_reason", "")).strip()
    assert {x["word"] for x in exc} == {c["word"] for c in _cands}


def test_b5_reason_categories():
    """排除理由の内訳（N130 逐条判定・eval/night130_judge_categories.txt）。"""
    c = Counter(d["exclude_reason"] for d in _b5_decisions())
    assert c["404（主語＋述語／述語＋目的語 連接断片・辞書不載）"] == 171
    assert c["404（句末助辞含み断片・辞書不載）"] == 117
    assert c["404（接続節・そのほか構文断片・辞書不載）"] == 84
    assert c["404（引用句・成句断片・辞書不載）"] == 62
    assert c["404（名詞句断片・辞書不載）"] == 42
    assert c["404（呼称部・問答句断片・辞書不載）"] == 17
    assert c["404（数え構文・辞書不載）"] == 6
    assert sum(v for k, v in c.items() if k.startswith("404（")) == 499
    z = [k for k in c if k.startswith("weblio OK")]
    assert len(z) == 1 and c[z[0]] == 1 and "近代文学作品名辞典" in z[0]


def test_b5_only_weblio_page_is_work_title_dictionary():
    dec = {d["rank"]: d for d in _b5_decisions()}
    d = dec[2567]
    assert d["word"] == "牝雞之晨" and d["verdict"] == "exclude"
    assert "作品名辞典" in d["exclude_reason"]


def test_b5_u7232_forms_all_excluded():
    """批 5 の U+7232 含有 18 形はすべて 404 構文断片＝排除（語形級エスケープ収録は 0 条）。"""
    dec = _b5_decisions()
    g = [d for d in dec if G in d["word"]]
    assert len(g) == 18
    assert all(d["verdict"] == "exclude" and d["exclude_reason"].startswith("404（") for d in g)
    assert {d["rank"] for d in g} == {2553, 2565, 2566, 2594, 2598, 2635, 2652, 2722, 2737, 2750,
                                      2792, 2829, 2860, 2869, 2880, 2908, 2956, 2996}


def test_b5_judge_input_files():
    for start in range(2500, 3000, 50):
        p = os.path.join(EV, "night129_judge_%03d.txt" % start)
        raw = open(p, "rb").read()
        assert raw.count(G_BYTES) == 0, p            # 判定入力も実字形は書かない（6 文字エスケープ）
        lines = [ln for ln in raw.decode("utf-8").splitlines() if ln.strip() and not ln.startswith("#")]
        assert len(lines) == 50
        assert all(ln.split("|")[2] == "X" and len(ln.split("|")) == 7 for ln in lines)
