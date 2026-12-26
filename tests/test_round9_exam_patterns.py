"""Round 9: センター試験/共通テスト圧分句型の保守的補正（2026-12-26 実測 12 題）。

入力は生産エンジンの実出力（2026-12-26 live 検証値）をそのまま使う。
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from backend import llm
from backend.kundoku_rules import style_classical_idioms_round6 as fix


def test_partial_negation_fubi():
    assert fix("必ず死せず。", "不必死。") == "必ずしも死せず。"
    # 全部否定「必不」は変えない
    assert fix("必ず死せず。", "必不死。") == "必ず死せず。"
    # 冪等
    assert fix("必ずしも死せず。", "不必死。") == "必ずしも死せず。"


def test_superlative_mo_ou():
    assert fix("罪は君を欺すより大なること莫かれ。", "罪莫大於欺君。") == \
        "罪は君を欺すより大なること莫し。"
    # 於のない禁止「莫かれ」は変えない
    assert fix("行くこと莫かれ。", "莫行。") == "行くこと莫かれ。"


def test_i_wo_motte_to_nasu():
    assert fix("賢を以て賢を為す。", "以賢為賢。") == "賢を以て賢と為す。"
    # 以…為 でない「を為す」は変えない
    assert fix("事を為す。", "為事。") == "事を為す。"


def test_passive_mi_ou():
    assert fix("吾は大方の家に笑うを見る。", "吾見笑於大方之家。") == \
        "吾は大方の家に笑わる。"
    # 於のない「を見る」は変えない
    assert fix("月を見る。", "見月。") == "月を見る。"


def test_fusoku_katsuyou():
    assert fix("唯だ足さざらず。", "不唯不足。") == "唯だ足らざらず。"


def test_hypothetical_bi():
    assert fix("微く管仲，吾其れ髪を被るか。", "微管仲，吾其被髮左衽矣。") == \
        "管仲微かりせば、吾其れ髪を被るか。"
    assert fix("管仲に微し。", "微管仲。") == "管仲微かりせば。"
    # 節頭でない「微」は対象外
    assert fix("微かに聞く。", "聞微。") == "微かに聞く。"


def test_shabyou_and_hango():
    assert fix("病むを謝りて去く。", "謝病而去。") == "病と謝して去く。"
    assert fix("豈に之を顧みるか。", "豈顧之哉。") == "豈に之を顧みんや。"
    # 豈のない疑問は変えない
    assert fix("之を顧みるか。", "顧之乎。") == "之を顧みるか。"


def test_nanzo_ikan():
    assert fix("何の如し。", "何如。") == "いかん。"
    assert fix("何の如き人。", "何如人。") == "何の如き人。"


def test_glossary_reading_full_dictionary_form():
    for tpl in (llm.GLOSSARY_PROMPT_TEMPLATE,
                llm.GLOSSARY_PROMPT_TEMPLATE_KANA,
                llm.GLOSSARY_PROMPT_TEMPLATE_HENTAI):
        assert "辞書形の完全な読み" in tpl


def test_modern_partial_negation_warning():
    assert "部分否定" in llm.MODERN_PROMPT_TEMPLATE
    assert "全部否定" in llm.MODERN_PROMPT_TEMPLATE
