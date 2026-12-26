# -*- coding: utf-8 -*-
"""test_night190b_proper.py — N190b 专名表（backend/proper_nouns.py）＋切分前保护的回归测试。

任务书：专名表起步只收压测两轮的拆碎清单 11 词；在规则链切分前做保护；不改引擎本体、不改
MERGE_WORDS；每词一条（含该词的短句，kakikudashi 里该词完整出现）；golden 抽样 200 行距离不回退。

  1. 表的约定：恰为这 11 词、词类都在 _KINDS 里、无假名、与 MERGE_WORDS 无交集；
  2. 每词一条：/api/kundoku 的 kakikudashi 里该词完整出现、整句＝改动后输出；把表清空
     （＝改动前的代码路径 engine(text)）就回到改动前输出——变化只来自保护；
  3. golden_4000 抽样 200 行（含词行全收＋固定种子随机补足）：距离 0 行回退；
  4. 纯函数 find_spans／merge_mecab 的边界（长词优先、边界错位不硬切、单条不覆盖、幂等）；
  5. 不含专名的行就是 ENGINE(line) 本身、ENGINE 对象没有被改动；整段路径（cache=false）同样受保护。

短句是照日本書紀・吾妻鏡・孟子・論語的句式自拟的（压测原文不在仓库里）；钉的输出都是本引擎
自己的（不是 kanbun.info 的答案）。改动前输出取自基线 master f9f5c4c（eval/night190b_sample_check.txt）。
"""
import json
import os
import random
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend import db  # noqa: E402
from backend import main as main_mod  # noqa: E402
from backend import proper_nouns  # noqa: E402
from backend.kundoku_rules import MERGE_WORDS, is_kanji_char  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GOLDEN_4000 = os.path.join(ROOT, "eval", "golden_4000.json")
WORDS = ["推古天皇", "皇太子", "伏見", "幕府軍", "大任", "奨率", "中原", "治承", "征伐", "平氏", "云々"]

# 词 →（含该词的短句，改动前输出，改动后输出）。
# 中原：MeCab 本来就切成 1 条（n,名詞,固定物,地名），保护是空操作，前后相同。
ROWS = [
    ("推古天皇", "推古天皇三十一年遣使於隋",
     "推して古天の皇三十一年はしむるをして隋にしむ", "推古天皇三十一年はしむるをして隋にしむ"),
    ("皇太子", "皇太子親臨弔問",
     "皇太子の親は弔するを臨みて問う", "皇太子は親弔するを臨みて問う"),
    ("伏見", "家康入伏見城",
     "家康は伏見して城に入る", "家康は伏見の城に入る"),
    ("幕府軍", "幕府軍与官軍戦于伏見",
     "幕の府軍は官の軍とも伏見に戦す", "幕府軍は官の軍とも伏見に戦す"),
    ("大任", "天将降大任於是人也",
     "天は将に大なりて任すに是の人に降さんとするなり", "天は将に大任に是の人に降さんとするなり"),  # round6: 句中将→将に（表有無どちらも）
    ("奨率", "奨率三軍北定中原",
     "奨率して三軍は北に中原を定む", "三軍が北に中原を定めるを奨率す"),  # round6: 奨率 名詞→動詞
    ("中原", "北定中原",
     "北に中原を定む", "北に中原を定む"),
    ("治承", "治承四年八月十七日源頼朝於伊豆国挙兵",
     "治めるが承るは四年八月十七日源頼して朝して伊豆の国に兵を挙す",
     "治承四年八月十七日源頼して朝して伊豆の国に兵を挙す"),
    ("征伐", "天下有道則禮樂征伐自天子出",
     "天下が道有れば則ち礼楽征伐は天の子より出づ", "天下が道有れば則ち礼楽の征伐は天の子より出づ"),
    ("平氏", "平氏征伐之為発向関東武士等参集",
     "平なりて氏は之を征伐して関の東の武士等を発向したりて参集す",
     "平氏の征伐之は関の東の武士等を発向したりて参集す"),
    ("云々", "関東武士等参集云々",
     "関の東の武士等が参集は々を云う", "関の東の武士等は参集して云々"),
]
# 吾妻鏡行的自拟长句（治承・平氏・征伐・云々 同在一行）：行级路径与整段路径（cache=false）都受保护
AZUMA = ("治承四年八月十七日源頼朝於伊豆国挙兵平氏征伐之為発向関東武士等参集云々",
         "治めるが承るは四年八月十七日源頼して朝して伊が豆の国に挙して兵は平なりて氏は之を征伐して"
         "関の東の武士等を発向したりて参集は々を云う",
         "治承四年八月十七日源頼して朝して伊豆の国に兵を挙する平氏の征伐之関の東の武士等を発向して"
         "参集して云々たり")

SAMPLE_N = 200
SAMPLE_SEED = 190


@pytest.fixture(scope="module")
def client():
    with TestClient(main_mod.app) as c:  # with 语句触发 startup（加载 udkundoku 引擎）
        yield c


@pytest.fixture(autouse=True)
def _offline(monkeypatch):
    """落库／配额打桩、現代語訳・語釈打桩（本文件只验書き下し文）；表在每条测试后复原。"""
    monkeypatch.setattr(db, "save_kundoku", lambda *a, **k: 1)
    monkeypatch.setattr(db, "reserve_quota", lambda *a, **k: ("n190b", 10 ** 9, 0, ""))
    monkeypatch.setattr(db, "commit_quota", lambda *a, **k: None)
    monkeypatch.setattr(db, "release_quota", lambda *a, **k: None)
    monkeypatch.setattr(main_mod, "_modern_and_glossary", lambda *a, **k: ("", []))
    monkeypatch.setattr(proper_nouns, "PROPER_NOUNS", dict(proper_nouns.PROPER_NOUNS))
    main_mod._SENT_CACHE.clear()
    yield
    main_mod._SENT_CACHE.clear()


def _kk(client, text, **params):
    r = client.post("/api/kundoku", json={"text": text}, params=params)
    assert r.status_code == 200, r.text
    return r.json()["kakikudashi"]


def _baseline(monkeypatch):
    """回到改动前的代码路径：表清空后 parse_protected 就是 engine(text)；行级缓存随之失效。"""
    monkeypatch.setattr(proper_nouns, "PROPER_NOUNS", {})
    main_mod._SENT_CACHE.clear()


def _norm(s):
    return re.sub(r"\s+", "", s or "")


def _lev(a, b):
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def _sample_rows(rows):
    """含词行全收＋固定种子随机补足到 SAMPLE_N 行（按 id 排序）。"""
    def has_word(r):
        return any(w in r["hakubun"] for w in WORDS)
    forced = [r for r in rows if has_word(r)]
    rest = [r for r in rows if not has_word(r)]
    picked = forced + random.Random(SAMPLE_SEED).sample(rest, SAMPLE_N - len(forced))
    return sorted(picked, key=lambda r: r["id"]), len(forced)


# ---------------------------------------------------------------- 1. 表的约定
def test_table_invariants():
    assert sorted(proper_nouns.PROPER_NOUNS) == sorted(WORDS)
    assert set(proper_nouns.PROPER_NOUNS.values()) <= set(proper_nouns._KINDS)
    for w in proper_nouns.PROPER_NOUNS:
        assert 2 <= len(w) <= 4, w
        assert all(is_kanji_char(c) or c == "々" for c in w), w
        assert w not in MERGE_WORDS, w          # 不往 MERGE_WORDS 里塞（N188 结论）


# ---------------------------------------------------------------- 2. 每词一条
@pytest.mark.parametrize("word,hakubun,before,after", ROWS, ids=[w for w, _, _, _ in ROWS])
def test_word_intact(client, monkeypatch, word, hakubun, before, after):
    """/api/kundoku 的输出＝改动后输出，该词完整出现；表清空就回到改动前输出。"""
    got = _kk(client, hakubun)
    assert word in got
    assert got == after
    _baseline(monkeypatch)
    assert _kk(client, hakubun) == before


def test_azuma_line_both_paths(client, monkeypatch):
    hakubun, before, after = AZUMA
    assert sorted(w for w in WORDS if w in hakubun) == sorted(["治承", "平氏", "征伐", "云々"])
    got = _kk(client, hakubun)                 # 行级缓存路径（_kundoku_line_timed）
    assert got == after
    assert all(w in got for w in ("治承", "平氏", "征伐", "云々"))
    assert _kk(client, hakubun, cache="false") == got   # 整段路径（_kundoku_result_for 的 else 分支）
    _baseline(monkeypatch)
    assert _kk(client, hakubun) == before
    assert _kk(client, hakubun, cache="false") == before


# ---------------------------------------------------------------- 3. golden 抽样
@pytest.mark.skipif(not os.path.exists(GOLDEN_4000),
                    reason="golden_4000.json 是本地保留的评测数据（N176 口径不入库）")
def test_golden_sample_no_regression(client, monkeypatch):
    """抽样 200 行：保护后的距离不高于改动前；输出变化的只有 rongo1602-1（征伐，64→61）。"""
    with open(GOLDEN_4000, encoding="utf-8") as f:
        rows = json.load(f)
    sample, n_forced = _sample_rows(rows)
    assert len(sample) == SAMPLE_N and n_forced == 5, (len(sample), n_forced)

    def dists():
        return {r["id"]: _lev(_norm(_kk(client, r["hakubun"])), _norm(r["expected_kakikudashi"]))
                for r in sample}

    after = dists()
    _baseline(monkeypatch)
    before = dists()
    worse = sorted(i for i in after if after[i] > before[i])
    assert not worse, [(i, before[i], after[i]) for i in worse]
    changed = {i: (before[i], after[i]) for i in after if before[i] != after[i]}
    assert changed == {"rongo1602-1": (64, 61)}, changed
    # round6（saidoku 放宽＋定型句＋将 guard 厳格化）で両側とも +3
    # （NEC 実測 2026-12-26: before 2936 / after 2933）。
    assert sum(before.values()) == 2936
    assert sum(after.values()) == 2933


# ---------------------------------------------------------------- 4. 纯函数
def test_find_spans_longest_first_no_overlap():
    words = ["皇太子", "太子", "天皇"]
    assert proper_nouns.find_spans("立皇太子為天皇", words) == [(1, 4, "皇太子"), (5, 7, "天皇")]
    assert proper_nouns.find_spans("推古天皇", ["天皇", "推古天皇"]) == [(0, 4, "推古天皇")]
    assert proper_nouns.find_spans("王顧左右而言他") == []
    assert proper_nouns.find_spans("伏見伏見", ["伏見"]) == [(0, 2, "伏見"), (2, 4, "伏見")]


_MECAB_BAKUFU = (
    "幕\tn,名詞,可搬,道具,*,*,幕,NOUN,*,tent\n"
    "府\tn,名詞,主体,機関,*,*,府,NOUN,*,repository\n"
    "軍\tn,名詞,主体,集団,*,*,軍/军,NOUN,*,army\n"
    "敗\tv,動詞,行為,交流,*,*,敗/败,VERB,*,lose-out\n"
    "EOS\n"
)


def test_merge_mecab_joins_span_into_one_line():
    table = {"幕府軍": "集団"}
    out = proper_nouns.merge_mecab(_MECAB_BAKUFU, "幕府軍敗", table)
    assert out.split("\n") == [
        "幕府軍\tn,名詞,主体,集団,*,*,幕府軍,NOUN,*,*",      # xpos/upos/feats＝词类；lemma＝专名表记
        "敗\tv,動詞,行為,交流,*,*,敗/败,VERB,*,lose-out",
        "EOS", "",
    ]
    assert proper_nouns.merge_mecab(out, "幕府軍敗", table) == out      # 已是 1 条：幂等
    assert proper_nouns.merge_mecab(_MECAB_BAKUFU, "幕府軍敗", ["幕府軍"]) \
        == "幕府軍\tn,名詞,*,*,*,*,幕府軍,NOUN,*,*\n敗\tv,動詞,行為,交流,*,*,敗/败,VERB,*,lose-out\nEOS\n"


def test_merge_mecab_boundary_mismatch_untouched():
    """MeCab 把 伏 并进了前一词（潜伏）、見 并进了后一词（見張）→ 专名边界对不上，原样返回。"""
    parsed = "潜伏\tv,動詞,行為,動作,*,*,潜伏,VERB,*,*\n見張\tv,動詞,行為,動作,*,*,見張,VERB,*,*\nEOS\n"
    assert proper_nouns.merge_mecab(parsed, "潜伏見張", ["伏見"]) == parsed


def test_merge_mecab_no_word_returns_input():
    parsed = "王\tn,名詞,人,役割,*,*,王,NOUN,*,*\nEOS\n"
    assert proper_nouns.merge_mecab(parsed, "王", ["伏見"]) is parsed


# ---------------------------------------------------------------- 5. 引擎层
def test_engine_untouched_and_plain_lines_use_engine():
    assert main_mod.ENGINE is not None, main_mod.ENGINE_ERROR
    assert not isinstance(main_mod.ENGINE.mecab, proper_nouns.MergingTagger)
    line = "王顧左右而言他"      # 不含专名表的词
    plain = [t.form for t in main_mod.ENGINE(line)._tokens]
    protected = [t.form for t in proper_nouns.parse_protected(main_mod.ENGINE, line)._tokens]
    assert protected == plain == ["_", "王", "顧", "左", "右", "而", "言", "他"]
    assert not isinstance(main_mod.ENGINE.mecab, proper_nouns.MergingTagger)   # 用过之后也没被改动


def test_protected_word_becomes_one_token():
    line = "幕府軍与官軍戦于伏見"
    raw = [t.form for t in main_mod.ENGINE(line)._tokens[1:]]
    assert raw == ["幕", "府", "軍", "与", "官", "軍", "戦", "于", "伏", "見"]
    toks = proper_nouns.parse_protected(main_mod.ENGINE, line)._tokens[1:]
    assert [t.form for t in toks] == ["幕府軍", "与", "官", "軍", "戦", "于", "伏見"]
    assert (toks[0].lemma, toks[0].upos, toks[0].xpos) == ("幕府軍", "NOUN", "n,名詞,主体,集団")
    assert (toks[-1].lemma, toks[-1].upos, toks[-1].xpos) == ("伏見", "PROPN", "n,名詞,固定物,地名")


def test_word_already_one_morpheme_keeps_mecab_features():
    """中原 在 MeCab 词典里本来就有：merge_mecab 不覆盖它的素性。"""
    assert main_mod.ENGINE is not None, main_mod.ENGINE_ERROR
    parsed = main_mod.ENGINE.mecab.parse("北定中原")
    assert "中原\tn,名詞,固定物,地名" in parsed
    assert proper_nouns.merge_mecab(parsed, "北定中原") == parsed
