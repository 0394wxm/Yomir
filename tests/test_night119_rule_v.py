# -*- coding: utf-8 -*-
"""test_night119_rule_v.py — N119 拍板夜：Rule V（かな→漢字第 17 批・嗟や→嗟乎
guard 嗟・項 7 収録線破线収録＝ユーザー 2026-11-28 点选 N118 §3.4 選肢①）锁定测试。

方法论同 N104 test：正例（実語料行型・night118_sim 改善行 3 行＝N94→N109→N113→N118
4 夜 byte 稳定の実測 ID・全部 4000 内）＋無護栏反例（guard 嗟 外一字不動・空白文で
発火＝E〜K 世代同语义）／ENGINE 读み層後処理の位置ロック（既有規則は嗟や を産出も
消費もしない＝N118 §3.1 trace 実測・U/N111 消費領域に触らない）／禁区不復活（なかれ・
べからず・ことなく・ことなき・がため——本夜一字不動の再発防止）／構造ロック（1 条・
空壳長詞表・repl 嗟乎 新旧変異なし＝SHINJITAI_MAP 非在）／链序 U→V→N111 機構
（pipeline 順・followmap 锁の 19 個断言と整合）／幂等／無 kana 现代句一字不动／
N84 echo 行型一字不动／归档ロック（night119_results_4000.json・3 行 d 11/50/76＝
実施回帰の実測値・N104 sim ロック同款）。
"""
import inspect
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from backend.kundoku_rules import (  # noqa: E402
    V_KANA_TO_KANJI, V_LONGER_WORDS, SHINJITAI_MAP,
    normalize_shinjitai,
    style_kana_to_kanji_u, style_kana_to_kanji_v, style_fix_with_hakubun,
)

EV = os.path.join(ROOT, "eval")


# ---------- 正例（実語料行型・night118_sim 改善行 3 行・全部 4000 内） ----------
def test_rule_v_positive_improvement_rows():
    # enjaku-3 行型（白文 陳渉太息曰、嗟乎、燕雀安知鴻鵠之志哉 → 12→11 改善）
    assert style_kana_to_kanji_v(
        "陳渉は太く息みて曰く、嗟や、燕雀が安んぞ鴻鵠のを知りて志か。",
        "陳渉太息曰、嗟乎、燕雀安知鴻鵠之志哉。") == \
        "陳渉は太く息みて曰く、嗟乎、燕雀が安んぞ鴻鵠のを知りて志か。"
    # shiwaonore-2 行型（白文 …曰、嗟乎、士爲知己者死…〔爲＝U+7232〕→ 51→50 改善）
    assert style_kana_to_kanji_v(
        "予譲して遁逃して山の中に曰く、嗟や、士は己を知る者たりて死す",
        "曰、嗟乎、士爲知己者死") == \
        "予譲して遁逃して山の中に曰く、嗟乎、士は己を知る者たりて死す"
    # shika-1 行型（白文 …通曰、嗟乎、冤哉亨也 → 77→76 改善）
    assert style_kana_to_kanji_v(
        "通して曰く、嗟や、冤なるか亨するなり。",
        "通曰、嗟乎、冤哉亨也。") == \
        "通して曰く、嗟乎、冤なるか亨するなり。"


# ---------- 無護栏反例（guard 嗟 外＝一字不動・空白文で発火） ----------
def test_rule_v_guard_negative_and_empty_hb():
    # guard 嗟 外＝一字不動（呼応する白文歎詞が 嗟 字を持たない行）
    assert style_kana_to_kanji_v("嗟や、悲しいかな。", "呜呼悲哉") == "嗟や、悲しいかな。"
    # 対照：嗟 在り＝発火
    assert style_kana_to_kanji_v("嗟や、悲しいかな。", "嗟乎哉") == "嗟乎、悲しいかな。"
    # 空白文＝guard 規則も発火（E〜K 世代同语义）
    assert style_kana_to_kanji_v("嗟や、悲しいかな。", "") == "嗟乎、悲しいかな。"
    assert style_kana_to_kanji_v("嗟や", "") == "嗟乎"


# ---------- ENGINE 读み層後処理の位置ロック（既有規則の非干渉＝N118 §3.1 trace） ----------
def test_rule_v_engine_output_postprocess_position():
    # 既有 E〜U 全規則は嗟や を産出も消費もしない（N118 trace 実測）＝U は嗟や 非保有
    # （勿かれ 済み行に U が触らないのは N104 test 同款）・V のみが嗟や を消費する
    assert style_kana_to_kanji_u("嗟や、人を害すこと勿かれ。", "嗟乎勿") == \
        "嗟や、人を害すこと勿かれ。"   # U（なかれ 鍵）は嗟や 行に触らない
    assert style_kana_to_kanji_v("嗟や、人を害すこと勿かれ。", "嗟乎勿") == \
        "嗟乎、人を害すこと勿かれ。"   # V のみ発火（勿かれ は M 済み形で V も不動）
    # chain 全体：V は U の直後・N111 機構の前（followmap 锁で链序 19 個を断言済み）
    assert style_fix_with_hakubun("嗟や、人を害すこと勿かれ。", "嗟乎勿") == \
        "嗟乎、人を害すこと勿かれ。"
    # N111 機構（こと系 莫-token のみ）は嗟乎（定形歎詞・こと系 token 外）に触らない
    assert style_fix_with_hakubun("掃くことなかれ。嗟や、悲しいかな。", "掃莫花嗟") == \
        "掃くこと莫かれ。嗟乎、悲しいかな。"


# ---------- 禁区不復活（本夜一字不動の再発防止） ----------
def test_rule_v_forbidden_zones_untouched():
    # なかれ（I/M/U の領域）・べからず（T）・ことなく（Q）・ことなき（N111）・がため
    # （L の領域）は V の 1 键外＝guard 嗟 在りでも一字不動
    assert style_kana_to_kanji_v("掃くことなかれ。", "掃莫嗟") == "掃くことなかれ。"
    assert style_kana_to_kanji_v("断絶するべからず。", "嗟") == "断絶するべからず。"
    assert style_kana_to_kanji_v("之を事うることなく。", "嗟") == "之を事うることなく。"
    assert style_kana_to_kanji_v("欺すことなきなり。", "嗟") == "欺すことなきなり。"
    assert style_kana_to_kanji_v("武王がために備えしむ。", "嗟") == "武王がために備えしむ。"


# ---------- 構造ロック ----------
def test_rule_v_structure_and_repl_stability():
    assert len(V_KANA_TO_KANJI) == 1
    assert [e[0] for e in V_KANA_TO_KANJI] == ["嗟や"]
    assert [e[1] for e in V_KANA_TO_KANJI] == ["嗟乎"]
    assert [list(e[2]) for e in V_KANA_TO_KANJI] == [["嗟"]]
    assert all(len(e) == 3 for e in V_KANA_TO_KANJI)
    assert set(V_LONGER_WORDS) == {"嗟や"}
    assert [v for v in V_LONGER_WORDS.values()] == [()]
    # repl/guard/鍵字は新旧変異なし（SHINJITAI_MAP 非在＝N118 §3.2 実測の実装側再確認）
    assert normalize_shinjitai("嗟乎") == "嗟乎"
    assert not any("嗟" in (k + v) for k, v in SHINJITAI_MAP.items())
    assert not any("乎" in (k + v) for k, v in SHINJITAI_MAP.items())
    assert not any("や" in (k + v) for k, v in SHINJITAI_MAP.items())
    # 構造冪等：repl 嗟乎 に 嗟や 非含有（再発火なし）
    assert "嗟や" not in "嗟乎"


# ---------- 链序ロック（U→V→N111 機構＝V は字母規則世代の慣例位置） ----------
def test_rule_v_chain_order_lock():
    src = inspect.getsource(style_fix_with_hakubun)
    order = re.findall(r"t = (style_\w+)\(t, hakubun\)", src)
    assert order.index("style_kana_to_kanji_v") == order.index("style_kana_to_kanji_u") + 1
    assert order[-4] == "style_kana_to_kanji_v"  # round6 定型句追加で末尾から4番目
    assert order[-3] == "style_guard_followup"
    assert order[-2] == "style_classical_idioms_round6" and order[-1] == "style_saidoku_w"
    assert len(order) == 21  # round6 定型句追加


# ---------- 幂等／無 kana 现代句／N84 echo 行型 ----------
def test_rule_v_idempotent_and_modern():
    for text, hb in (("陳渉は太く息みて曰く、嗟や、燕雀が安んぞ鴻鵠のを知りて志か。",
                      "陳渉太息曰、嗟乎、燕雀安知鴻鵠之志哉。"),
                     ("通して曰く、嗟や、冤なるか亨するなり。", "通曰、嗟乎、冤哉亨也。")):
        once = style_kana_to_kanji_v(text, hb)
        assert style_kana_to_kanji_v(once, hb) == once
    # 無 kana 现代句一字不动
    assert style_kana_to_kanji_v("本日の会議は十時から開始されます。", "") == \
        "本日の会議は十時から開始されます。"
    # N84 echo 行型（純漢文尾段＝白文直出対象・kana なしで V も非発火）
    assert style_kana_to_kanji_v("器械を習い用う", "嗟乎歎") == "器械を習い用う"


# ---------- 归档ロック（N119 実施回帰の実測値・N104 sim ロック同款） ----------
def test_rule_v_archive_regression_lock():
    # night119_results_4000.json（vs night116 diff 恰 3 行＝実施夜回帰の実跑値）
    doc = json.load(open(os.path.join(EV, "night119_results_4000.json"), encoding="utf-8"))
    s = doc["summary"]
    assert s["exact"] == 24 and s["errors"] == 0
    assert abs(s["avg_edit_distance"] - 13.454) < 5e-4
    assert sorted(s["changed_ids_vs_n116"]) == ["enjaku-3", "shika-1", "shiwaonore-2"]
    d = {r["id"]: r["edit_distance"] for r in doc["results"] if r["id"] in
         ("enjaku-3", "shiwaonore-2", "shika-1")}
    assert d == {"enjaku-3": 11, "shiwaonore-2": 50, "shika-1": 76}
