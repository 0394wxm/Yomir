# -*- coding: utf-8 -*-
"""test_night188_merge_words.py — N188 复合词切分审计＋MERGE_WORDS 收录「年年」的回归测试。

依据＝tools/night188_split_audit.py（输出 eval/night188_split_audit.txt）＋tools/night188_eval.py
（改动前／后的全量真跑：eval/night188_pre_results_{4000,8165}.json → eval/night188_results_{4000,8165.json）：
  - golden_4000 上「答案连续而被引擎拆开」的候选前 80 个里，≥1 行改善且 0 行变差的只有 春風・今年・年年；
  - 留出复核（golden_8165 里不在 4000 内的行，没参与筛选）：春風 10 行 改善 8／变差 2、
    今年 3 行 改善 2／变差 1 → 都剔除；年年 6 行 改善 3／变差 0 → 收录；
  - 年年：含词的行在本地全语料只有 11 行、全在 golden_8165 内，合并后 7 行改善／0 行变差／Δ−11
    （4000 内 4 行・Δ−5）。全量真跑：4000 sum 53786→53781・8165 109931→109920，
    输出变化的行恰为这 7 行，其余行 byte-identical。
下面钉的输出都是本引擎自己的（不是 kanbun.info 的答案）。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
import udkundoku  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend import main as main_mod  # noqa: E402
from backend.kundoku_rules import (  # noqa: E402
    MERGE_WORDS, is_kanji_char, merge_proper_nouns, normalize_shinjitai, style_fix_with_hakubun)

# 含「年年」的 11 行（本地全语料的全部）：白文 →（改动前输出，改动后输出）。
NENNEN_ROWS = [
    ("年年喜見山長在", "年に年に喜びて山の長が在るを見る", "年年に喜びて山の長が在るを見る"),
    ("年年春色\u7232誰來", "年の年に春の色は誰は来たり", "年年春の色は誰は来たり"),
    ("年年\u7232客不到舍", "年の年に客たるは舎に到らず", "年年客たるは舎に到らず"),
    ("江月年年祗相似", "江の月の年に年は祗して相似る", "江の月の年年に祗して相似る"),
    ("年年愁處生", "年年は愁処して生す", "年年は愁処して生す"),       # 引擎本来就切成一个词元
    ("砂磧年年臥鐵衣", "砂磧の年の年に鉄の衣を臥す", "砂磧の年年鉄の衣を臥す"),
    ("年年花落無人見", "年の年に花は落人を見ること無し", "年年花は落人を見ること無し"),
    ("年年歲歲一牀書", "年の年歳の歳は一牀の書", "年年歳の歳一牀の書"),
    ("年年歳歳花相似", "年年歳の歳に花は相似る", "年年歳の歳に花は相似る"),
    ("歳歳年年人不同", "歳の歳の年年に人は同じとせず", "歳の歳の年年に人は同じとせず"),
    ("年年薊水寒", "年年に水が寒きを薊", "年年に水が寒きを薊"),
]
# 留出复核里变差的 3 行：词 →（白文，现行输出＝不收录时的输出，把该词并进词表后的变差输出）
REJECTED_ROWS = [
    ("春風", "銀鞍白馬度春風", "銀の鞍白の馬は春の風を度る", "銀の鞍白の馬は度りて春風"),
    ("春風", "散入春風滿洛城", "散りて春の風に入りて洛の城を満す", "散りて入りて春風洛の城を満す"),
    ("今年", "且如今年冬", "且つ今の年冬の如し", "且つ如く今年冬"),
]


def test_merge_words_whitelist_invariants():
    """白名单约定不变：无重复、都是 2〜3 字的汉字词；年年 在、留出集变差的 春風・今年 不在。"""
    assert len(MERGE_WORDS) == len(set(MERGE_WORDS))
    for w in MERGE_WORDS:
        assert 2 <= len(w) <= 3 and all(is_kanji_char(c) for c in w), w
    assert "年年" in MERGE_WORDS
    assert "春風" not in MERGE_WORDS
    assert "今年" not in MERGE_WORDS


def _kk(line, words):
    """行级管线（与 _kundoku_result_for 的逐行路径同款），只是合并词表可以换。"""
    entry = merge_proper_nouns(main_mod.ENGINE(line), words=words)
    kk = main_mod._extract_kakikudashi(udkundoku.translate(entry, raw=True))
    return normalize_shinjitai(style_fix_with_hakubun(kk, line))


@pytest.fixture(scope="module")
def client():
    with TestClient(main_mod.app) as c:  # with 语句触发 startup（加载 udkundoku 引擎）
        yield c


@pytest.mark.parametrize("hakubun,before,after", NENNEN_ROWS, ids=[h for h, _, _ in NENNEN_ROWS])
def test_nennnen_rows(client, hakubun, before, after):
    """/api/kundoku 的输出＝改动后输出；把「年年」拿出词表就回到改动前输出（变化只来自这一条）。"""
    got = client.post("/api/kundoku", json={"text": hakubun}).json()["kakikudashi"]
    assert got == after
    assert "年年" in got
    assert _kk(hakubun, set(MERGE_WORDS)) == after
    assert _kk(hakubun, set(MERGE_WORDS) - {"年年"}) == before


def test_merge_nennnen_is_token_level():
    """合并发生在词元层：两个 年 词元并成一个 年年，其余词元不动。"""
    line = "江月年年祗相似"
    toks_before = [t.form for t in merge_proper_nouns(main_mod.ENGINE(line),
                                                       words=set(MERGE_WORDS) - {"年年"})._tokens]
    toks_after = [t.form for t in merge_proper_nouns(main_mod.ENGINE(line), words=set(MERGE_WORDS))._tokens]
    assert toks_before.count("年") == 2 and "年年" not in toks_before
    assert toks_after.count("年年") == 1 and toks_after.count("年") == 0
    assert len(toks_after) == len(toks_before) - 1
    assert [t for t in toks_before if t != "年"] == [t for t in toks_after if t != "年年"]


@pytest.mark.parametrize("word,hakubun,current,worse", REJECTED_ROWS,
                         ids=[h for _, h, _, _ in REJECTED_ROWS])
def test_rejected_words_stay_split(client, word, hakubun, current, worse):
    """春風・今年 不收录：现行输出不被拆开问题以外的副作用改坏；并进词表就会落到变差输出。"""
    got = client.post("/api/kundoku", json={"text": hakubun}).json()["kakikudashi"]
    assert got == current
    assert word in hakubun and word not in got
    assert _kk(hakubun, set(MERGE_WORDS) | {word}) == worse
