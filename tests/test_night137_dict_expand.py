# -*- coding: utf-8 -*-
"""test_night137_dict_expand.py — N137 辞書源扩展 (Jisho.org) 回归测试。

验证 Jisho.org (JMdict/KANJIDIC) 辞书源集成、3 条双证据成语注册、
U+7232 转义机制无死角以及词库总数 (1573 / 2071)。
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.glossary_lexicon_extra2 import LEXICON_EXTRA2, _ORDERED_ALL, find_in_lexicon2  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EV = os.path.join(ROOT, "eval")
EXTRA2_PATH = os.path.join(ROOT, "backend", "glossary_lexicon_extra2.py")

U7232 = "\u7232"
U7232_BYTES = U7232.encode("utf-8")
TARGETS = ("既往不咎", "駟不及舌", "粒粒皆辛苦")


def test_n137_lexicon_counts():
    assert len(LEXICON_EXTRA2) == 1573
    assert len(_ORDERED_ALL) == 2071


def test_n137_registered_entries_exist_and_correct():
    by_word = {e["word"]: e for e in LEXICON_EXTRA2}
    for t in TARGETS:
        assert t in by_word, f"{t} 应在 LEXICON_EXTRA2 中"
        e = by_word[t]
        assert e["kind"] == "content"
        assert isinstance(e["reading"], str) and len(e["reading"]) > 0
        assert isinstance(e["meaning"], str) and len(e["meaning"]) > 0


def test_n137_u7232_escape_gate():
    """验证 glossary_lexicon_extra2.py 中 0 个 U+7232 真实 UTF-8 字节。"""
    raw = open(EXTRA2_PATH, "rb").read()
    assert raw.count(U7232_BYTES) == 0, "extra2 源码中不得含有 U+7232 真实 UTF-8 字节"


def test_n137_find_in_lexicon2_runtime_hit():
    """验证 runtime 查找匹配 N137 新词。"""
    hits_kio = [e["word"] for e in find_in_lexicon2("既往不咎を問わず")]
    assert "既往不咎" in hits_kio

    hits_shi = [e["word"] for e in find_in_lexicon2("駟不及舌")]
    assert "駟不及舌" in hits_shi

    hits_ryu = [e["word"] for e in find_in_lexicon2("粒粒皆辛苦")]
    assert "粒粒皆辛苦" in hits_ryu


def test_n137_dual_evidence_summary_json():
    """验证 night137_jisho_validated.json 包含 3 条完整双证据。"""
    val_file = os.path.join(EV, "night137_jisho_validated.json")
    assert os.path.exists(val_file)
    with open(val_file, encoding="utf-8") as f:
        data = json.load(f)
    assert data["count"] == 3
    validated = data["validated"]
    assert len(validated) == 3
    for v in validated:
        assert v["canonical"] in TARGETS
        assert v["dict_source"] == "Jisho.org (JMdict/KANJIDIC)"
        assert len(v["corpus_evidence"]) >= 1
