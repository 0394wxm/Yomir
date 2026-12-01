# -*- coding: utf-8 -*-
"""test_night130_u7232_escape.py — N130 U+7232 コードポイントエスケープ収録機構の回帰テスト。

任務書 §2（ユーザー拍板済 2026-12-01）：
  保存＝U+7232 を含む語形は lexicon ソースに 6 文字エスケープ（バックスラッシュ＋u7232）で書く・実字形は書かない
  復号＝Python リテラル／JSON が自動で実字形に解く → メモリは実字形 → find_in_lexicon2 が語料原文に hit
  gate ＝lexicon ソースのファイル字节に U+7232 実字形は 0 個
本テストのソースも実字形は書かない（"\u7232" は実行時に実字形になる＝転義写源・バイト列は必ずコードポイントから導出）。
"""
import ast
import glob
import importlib.util
import io
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.glossary_lexicon_extra2 import LEXICON_EXTRA2, find_in_lexicon2  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EV = os.path.join(ROOT, "eval")
EXTRA2 = os.path.join(ROOT, "backend", "glossary_lexicon_extra2.py")

G = "\u7232"                      # 実字形（実行時）——ソースにはエスケープで書く
ESC = chr(92) + "u7232"           # ソース／JSON 記載形（6 文字 ASCII）
G_BYTES = G.encode("utf-8")
LEXICON_SOURCES = ("backend/glossary_lexicon.py", "backend/glossary_lexicon_extra.py",
                   "backend/glossary_lexicon_extra2.py")


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_glyph_bytes_derived_from_code_point():
    # 手書きバイト列の誤り（N130 坑位：EE 88 B2 と見誤った臨時スクリプト）を防ぐ定数 lock
    assert G_BYTES == bytes([0xE7, 0x88, 0xB2])


def test_file_byte_gate_lexicon_sources_have_no_real_glyph():
    for rel in LEXICON_SOURCES:
        assert open(os.path.join(ROOT, rel), "rb").read().count(G_BYTES) == 0, rel


def test_baseline_escaped_entry_memory_is_real_glyph():
    """N130 基線转义化：好學 条 meaning 内の論語引文（N79〜N89 期の旧条目・旧 1 箇所）。
    ソースは 6 文字エスケープ・メモリは実字形（tools/night130_baseline_escape.py でメモリ等価を実測）。"""
    by_word = {e["word"]: e for e in LEXICON_EXTRA2}
    m = by_word["好學"]["meaning"]
    assert m == "学を好むこと。論語「弟子孰\u7232好學。孔子對曰、有顏回者、好學」。"
    assert G in m
    src = open(EXTRA2, "rb").read()
    assert src.count(("孰" + ESC + "好學").encode("utf-8")) == 1
    assert src.count(("孰" + G + "好學").encode("utf-8")) == 0


def test_build_tool_py_str_writes_escape():
    b = _load("n130_build_mod", os.path.join(ROOT, "tools", "night129_build.py"))
    w = "無" + G
    lit = b.py_str(w)
    assert lit == '"' + "無" + ESC + '"'
    assert ast.literal_eval(lit) == w          # 書いたリテラルは実字形に戻る
    assert G not in lit                        # 実字形は書かない
    tricky = "a" + chr(92) + 'b"c' + G + ESC    # バックスラッシュ・引用符・実字形・リテラル 6 文字列
    assert ast.literal_eval(b.py_str(tricky)) == tricky
    assert b.py_str("x" + G + "y") != b.py_str("x" + ESC + "y")   # 実字形とリテラル 6 文字列は別の書き方
    buf = io.StringIO()
    b.dump_json_escaped({"w": w}, buf)
    assert G not in buf.getvalue() and json.loads(buf.getvalue()) == {"w": w}


def test_judge_tool_unescape_and_display():
    j = _load("n130_judge_mod", os.path.join(ROOT, "tools", "night129_judge.py"))
    assert j.unescape("無" + ESC) == "無" + G
    assert j.unescape("a" + chr(92) + "n") == "a" + chr(92) + "n"   # 他のバックスラッシュ列は触らない
    assert j.disp("無" + G) == "無" + ESC


def test_sandbox_escape_entry_roundtrip_and_corpus_hit(tmp_path):
    """機構の端緒間検証（実語彙には書き込まない＝tools/night130_mech_verify.py の pytest 版）：
    build ツールの実コードパスで沙箱コピーに語形級 U+7232 の合成 1 条を追記 →
    ファイル字节 0 → import で実字形 → golden_8165 の実在行に find_in_lexicon2 が hit。"""
    b = _load("n130_build_mod_sandbox", os.path.join(ROOT, "tools", "night129_build.py"))
    real_raw = open(EXTRA2, "rb").read()
    sand = os.path.join(str(tmp_path), "n130_sandbox_extra2.py")
    shutil.copyfile(EXTRA2, sand)
    b.EXTRA2_PATH = sand
    word, reading = "試" + G, "しい"
    meaning = "ためしにおこなうこと。"
    groups = {c: [] for c in b.CATS}
    groups["noun"] = [(word, reading, meaning)]
    b.append_to_extra2(groups, 1, 2069, 5)
    sand_raw = open(sand, "rb").read()
    assert sand_raw.count(G_BYTES) == 0
    assert sand_raw.count(('("' + "試" + ESC + '"').encode("utf-8")) == 1
    sb = _load("n130_sandbox_extra2_mod", sand)
    e = [x for x in sb.LEXICON_EXTRA2 if x["word"] == word]
    assert len(e) == 1 and e[0]["reading"] == reading and e[0]["meaning"] == meaning
    assert len(sb.LEXICON_EXTRA2) == len(LEXICON_EXTRA2) + 1
    hits = sb.find_in_lexicon2("是以聖人、試" + G + "、故無敗。", max_hits=10 ** 6)
    assert any(h["word"] == word for h in hits)
    real_hits = find_in_lexicon2("是以聖人、試" + G + "、故無敗。", max_hits=10 ** 6)
    assert not any(h["word"] == word for h in real_hits)


def _decision_files(lo, hi):
    out = []
    for p in sorted(glob.glob(os.path.join(EV, "night129_decisions_*.json"))):
        s = int(os.path.basename(p)[len("night129_decisions_"):-len(".json")])
        if lo <= s <= hi:
            out.append(p)
    return out


def test_n130_decision_files_store_u7232_as_escape():
    """N130 生成の decisions JSON（批 5＝rank 2500-2999・批 6＝rank 3000-3073）はファイル字节に実字形を持たず、
    U+7232 語形は 6 文字エスケープで保存（json.load が実字形に解く）。"""
    files = _decision_files(2500, 3073)
    assert len(files) == 11
    n_g = 0
    n_esc = 0
    for p in files:
        raw = open(p, "rb").read()
        assert raw.count(G_BYTES) == 0, p
        n_esc += raw.count(ESC.encode("ascii"))
        for d in json.load(io.open(p, encoding="utf-8"))["decisions"]:
            if G in d["word"]:
                n_g += 1
                assert d["verdict"] == "exclude"
    assert n_g == 26
    assert n_esc == 26          # 26 語形（批 5 の 18＋批 6 の 8）がちょうど 26 回の 6 文字エスケープで保存されている


def test_n130_excluded_files_store_u7232_as_escape():
    for name in ("night129_excluded_b5.json", "night129_excluded_b6.json", "night129_excluded.json"):
        assert open(os.path.join(EV, name), "rb").read().count(G_BYTES) == 0, name
    comb = json.load(io.open(os.path.join(EV, "night129_excluded.json"), encoding="utf-8"))["excluded"]
    assert len(comb) == 2035
    assert sum(1 for x in comb if G in x["word"]) == 39      # 批 1-4 の 14＋批 5/6 の 26（メモリ値は不変・表記のみ escape）


def test_batch1_4_u7232_dispositions_untouched():
    """N132: 批 1-4 区の U+7232 処置（無爲 2090 登録完備・無執 2089 の □ 哨兵は \u7232 転義に復元完備）。"""
    by_rank = {}
    for p in _decision_files(500, 2499):
        for d in json.load(io.open(p, encoding="utf-8"))["decisions"]:
            by_rank[d["rank"]] = d
    assert by_rank[2090]["word"] == "無" + G and by_rank[2090]["verdict"] == "include"
    assert by_rank[2089]["word"] == "無執" and by_rank[2089]["verdict"] == "include"
    assert ESC in by_rank[2089]["corpus_evidence"]  # now uses \u7232 escape
    assert "□" not in by_rank[2089]["corpus_evidence"]
    n13 = sum(1 for r in (2169, 2206, 2230, 2291, 2310, 2312, 2331, 2347, 2352, 2448, 2455, 2456, 2494)
              if G in by_rank[r]["word"] and by_rank[r]["verdict"] == "exclude")
    assert n13 == 13


def test_n132_mui_u7232_registered():
    """N132: 無爲 (rank 2090・U+7232 转义登记) 注册验证。"""
    word = "無" + G
    by_word = {e["word"]: e for e in LEXICON_EXTRA2}
    assert word in by_word
    assert by_word[word]["reading"] == "ぶい"
    assert by_word[word]["meaning"] == "あえてしないこと。自然のままにしておくこと。老子の語。"
    assert len(LEXICON_EXTRA2) == 1570
    raw = open(EXTRA2, "rb").read()
    assert raw.count(G_BYTES) == 0
    hits = find_in_lexicon2("是以聖人、無" + G + "、故無敗。", max_hits=5)
    assert any(h["word"] == word for h in hits)


def test_n132_intermediate_tools_u7232_escape():
    """N132 Step ④: 中間文件工具（night129_weblio / compact / digest / night130_judge_gen）转义化验证。
    工具源码无 U+7232 实字形字节，输出替换规则保证落盘转义。"""
    tools = [
        "tools/night129_weblio.py",
        "tools/night129_compact.py",
        "tools/night129_digest.py",
        "tools/night130_judge_gen.py",
    ]
    for rel in tools:
        path = os.path.join(ROOT, rel)
        raw = open(path, "rb").read()
        assert raw.count(G_BYTES) == 0, f"{rel} contains raw U+7232 UTF-8 bytes"
        m = _load(os.path.basename(rel).replace(".py", "_mod"), path)
        assert hasattr(m, "U7232") and hasattr(m, "U7232_ESC")
        assert m.U7232 == G and m.U7232_ESC == ESC

