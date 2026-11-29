# -*- coding: utf-8 -*-
"""test_night122_mukei.py — N122 実施夜：毋系 follow entry（GUARD_FOLLOWUP_RULES 第 2
entry・N121 §3.4 選肢①破線実施＝ユーザー 2026-11-29 拍板・N119 項 7 先例）锁定测试。

N121 §2(e) 探索測定（実機構関数 _guard_followup_sites sim・4 行全部 mode=follow・
fail_safe 0・判別字 吾（毋かれ组）×自（毋き组）＝完全分離・衝突 0・follow 変体 −6 字
Δ−0.000735・per-row uniform 非劣）の実装 lock：正例 4 行実文（night119_results_8165
archive の got/exp/hb byte コピー・d0 15/33/32/12 実測）＋guard 反例（白文非毋不発火・
莫＋毋 併存行は 莫 entry 先処理＝毋 entry 不発火）＋対位 fail_safe（default 全置換）＋
吾/自 判別表＋site 4 lock（hb_pos 8/25/7/7・N121 §2(e) 逐位）＋冪等＋zero-touch
（非毋行・禁区族 token RE 外・TOKEN_RE/LONGER_WORDS 共用不変）。
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from backend.kundoku_rules import (  # noqa: E402
    GUARD_FOLLOWUP_LONGER_WORDS, GUARD_FOLLOWUP_TOKEN_RE, _guard_followup_sites,
    style_guard_followup,
)

# 毋系 4 行実文（eval/night119_results_8165.json archive の byte コピー・N121 §2 per_row
# の night119 口径。got は N122 実施前＝ことなき 残量のまま・expected は 毋かれ/毋き を
# 既に含む＝字形対位の正解）。d0 15/33/32/12・d1（follow 変体）13/31/31/11。
ROWS4 = {
    "ichijicho-1": {
        "hb": "以吾一日長乎爾、毋吾以也。",
        "got": "以て吾は一日に爾に長し、\n吾を以てすることなきなり。",
        "exp": "吾一日爾より長ずるを以て、吾を以てすること毋かれ。",
        "d0": 15, "d1": 13, "follow": "吾", "repl": "こと毋かれ", "hb_pos": 8,
    },
    "rongo1125-1": {
        "hb": "1）子路曾晳冉有公西華侍坐。子曰、以吾一日長乎爾、毋吾以也。居則曰、不吾知也。如或知爾、則何以哉。",
        "got": "1）子路曾晳冉有公西華は侍坐す。\n子曰く、\n以て吾は一日に爾に長し、\n"
               "吾を以てすることなきなり。\n居て則ち曰く、\n吾は知らざるなり。\n"
               "如く或は爾を知る、\n則ち何を以てするか。",
        "exp": "子路・曾晳・冉有・公西華侍坐す。子曰く、吾一日爾より長ぜるを以て、"
               "吾を以てすること毋かれ。居りては則ち曰く、吾を知らざるなり、と。"
               "如し或いは爾を知らば、則ち何を以てせんや。",
        "d0": 33, "d1": 31, "follow": "吾", "repl": "こと毋かれ", "hb_pos": 25,
    },
    "shindoku-1": {
        "hb": "所謂誠其意者、毋自欺也。如惡惡臭、如好好色。此之謂自謙。故君子必愼其獨也。",
        "got": "所謂其が意するを誠なる者、\n自らを欺すことなきなり。\n如く悪臭を悪す、\n"
               "好むが如く色を好む。\n此は之自らを謙ると謂う。\n"
               "故に君子は必ず其が独なるを慎するなり。",
        "exp": "所謂其の意を誠にすとは、自ら欺く毋きなり。悪臭を悪むが如く、"
               "好色を好むが如くす。此を之自ら謙くすと謂う。故に君子は必ず其の独りを慎むなり。",
        "d0": 32, "d1": 31, "follow": "自", "repl": "こと毋き", "hb_pos": 7,
    },
    "daigaku06-1": {
        "hb": "所謂誠其意者、毋自欺也。",
        "got": "所謂其が意するを誠なる者、\n自らを欺すことなきなり。",
        "exp": "所謂其の意を誠にすとは、自ら欺く毋きなり。",
        "d0": 12, "d1": 11, "follow": "自", "repl": "こと毋き", "hb_pos": 7,
    },
}
IDS4 = ("ichijicho-1", "rongo1125-1", "shindoku-1", "daigaku06-1")

MU_FOLLOW_MAP = {"吾": "こと毋かれ"}
MU_DEFAULT = "こと毋き"


def norm(s):
    return re.sub(r"\s+", "", s or "")


def lev(a, b):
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


def _d(rid, text):
    return lev(norm(text), norm(ROWS4[rid]["exp"]))


# ---------- 正例 4 行実文（d0→d1 逐位 lock・N121 §2(e) follow 変体実測値） ----------
def test_mukei_positive_4_rows():
    for rid in IDS4:
        f = ROWS4[rid]
        assert _d(rid, f["got"]) == f["d0"], "%s d0 %d != %d" % (rid, _d(rid, f["got"]), f["d0"])
        new = style_guard_followup(f["got"], f["hb"])
        assert f["repl"] in norm(new) and "ことなき" not in norm(new), rid
        assert _d(rid, new) == f["d1"], "%s d1 %d != %d" % (rid, _d(rid, new), f["d1"])
    # 吾 行は follow 変体 こと毋かれ（uniform default こと毋き なら 15→14/33→32＝劣る）・
    # 自 行は default こと毋き（follow_map 外＝default 同値）
    out_i = norm(style_guard_followup(ROWS4["ichijicho-1"]["got"], ROWS4["ichijicho-1"]["hb"]))
    assert "こと毋かれ" in out_i and "こと毋きなり" not in out_i
    out_s = norm(style_guard_followup(ROWS4["shindoku-1"]["got"], ROWS4["shindoku-1"]["hb"]))
    assert "こと毋きなり" in out_s and "こと毋かれ" not in out_s


# ---------- guard 反例（白文非毋不発火・莫＋毋 併存行は 莫 entry 先処理） ----------
def test_mukei_guard_counterexample():
    # 白文に 莫/毋 が無い行＝毋 entry 不発火（containment gate・第一 gate）
    assert style_guard_followup("欺すことなきなり。", "無欺也") == "欺すことなきなり。"
    # 白文 莫 のみ＝莫 entry が処理（毋 entry は出番なし）
    assert style_guard_followup("欺すことなきなり。", "莫欺") == "欺すこと莫きなり。"
    # 莫＋毋 併存行：莫 entry 先処理＝毋 entry 不発火（N121 §3.3 順序保証の実測断言）
    out = style_guard_followup("欺すことなきなり。", "莫之毋")
    assert out == "欺すこと莫きなり。" and "こと毋" not in out
    out2 = style_guard_followup("欺すことなきなり。", "莫吾毋")
    assert out2 == "欺すこと莫からんなり。" and "こと毋" not in out2


# ---------- 対位 fail_safe（token 数≠白文 毋 数→default 全置換） ----------
def test_mukei_failsafe():
    # token 2 vs 毋 1 → default こと毋き 全置換（発火不増・変差不増の構造保証＝N106 §1.3）
    text = "欺すことなきなり。欺すことなきなり。"
    assert style_guard_followup(text, "毋之") == "欺すこと毋きなり。欺すこと毋きなり。"
    spans, sites, mode = _guard_followup_sites(
        text, "毋之", "ことなき", ("毋",), MU_FOLLOW_MAP, MU_DEFAULT)
    assert mode == "fail_safe" and not sites and len(spans) == 2
    assert all(repl == MU_DEFAULT for _s0, _s1, repl in spans)
    # 毋 2 vs token 1 も fail_safe
    _spans, sites, mode = _guard_followup_sites(
        "欺すことなきなり。", "毋之毋", "ことなき", ("毋",), MU_FOLLOW_MAP, MU_DEFAULT)
    assert mode == "fail_safe" and not sites


# ---------- 吾/自 判別表（N121 §2(e) 完全分離・衝突 0＋表外/文末 default） ----------
def test_mukei_follow_map_table():
    # 吾（毋かれ组）＝ことなきなり の ことなき 部分置換（なり 残留）
    assert style_guard_followup("吾を以てすることなきなり。", "毋吾以也") == \
        "吾を以てすること毋かれなり。"
    _spans, sites, mode = _guard_followup_sites(
        "ことなき", "毋吾", "ことなき", ("毋",), MU_FOLLOW_MAP, MU_DEFAULT)
    assert mode == "follow" and sites[0]["follow"] == "吾" and sites[0]["repl"] == "こと毋かれ"
    # 自（毋き组＝表外→default）
    assert style_guard_followup("欺すことなきなり。", "毋自欺也") == "欺すこと毋きなり。"
    _spans, sites, mode = _guard_followup_sites(
        "ことなき", "毋自", "ことなき", ("毋",), MU_FOLLOW_MAP, MU_DEFAULT)
    assert mode == "follow" and sites[0]["follow"] == "自" and sites[0]["repl"] == MU_DEFAULT
    # 表外後继字（吾 以外）→ default
    assert style_guard_followup("欺すことなきなり。", "毋佐") == "欺すこと毋きなり。"
    assert style_guard_followup("欺すことなきなり。", "毋哉") == "欺すこと毋きなり。"
    # 文末後继字（毋 で白文終端→後继字なし）→ default
    assert style_guard_followup("欺すことなきなり。", "君毋") == "欺すこと毋きなり。"


# ---------- site 4 lock（N121 §2(e) site 解剖逐位・hb_pos 8/25/7/7） ----------
def test_mukei_site_4_lock():
    for rid in IDS4:
        f = ROWS4[rid]
        spans, sites, mode = _guard_followup_sites(
            f["got"], norm(f["hb"]), "ことなき", ("毋",), MU_FOLLOW_MAP, MU_DEFAULT)
        assert mode == "follow" and len(sites) == 1, rid    # fail_safe 0・発火 4 行
        s = sites[0]
        assert s["site_index"] == 0 and s["hb_pos"] == f["hb_pos"], (rid, s)
        assert s["follow"] == f["follow"] and s["repl"] == f["repl"], (rid, s)
        assert len(spans) == 1 and spans[0][2] == f["repl"], rid


# ---------- 冪等（repl に ことなき 非含有＝再発火なし） ----------
def test_mukei_idempotent():
    for rid in IDS4:
        f = ROWS4[rid]
        once = style_guard_followup(f["got"], f["hb"])
        assert style_guard_followup(once, f["hb"]) == once, rid
        assert "ことなき" not in norm(once), rid
    for text, hb in (("吾を以てすることなきなり。", "毋吾以也"),
                     ("欺すことなきなり。", "毋自欺也"),
                     ("欺すことなきなり。", "毋佐")):
        once = style_guard_followup(text, hb)
        assert style_guard_followup(once, hb) == once, hb


# ---------- zero-touch（非毋行・禁区族は一字不動・共用部不変） ----------
def test_mukei_zero_touch():
    # 非毋行（guard 外）＝一字不動
    assert style_guard_followup("欺すことなきなり。", "無欺也") == "欺すことなきなり。"
    # 禁区族は token RE 外（N111 §7-5 token 族再確定＝N122 でも ことなき のみ）＝零触碰
    assert style_guard_followup("之を事うることなく。", "毋事") == "之を事うることなく。"
    assert style_guard_followup("慕君のなきか。", "毋君") == "慕君のなきか。"
    assert style_guard_followup("惑することなかれ。", "毋惑") == "惑することなかれ。"
    assert style_guard_followup("学ぶことなかれ。", "毋学") == "学ぶことなかれ。"
    # ことなきか は ことなき を部分文字列に含むが、本 chain では O が先消費（莫 hb 行）・
    # 毋-only hb の ことなきか 残行は 8165 実測 0（eval diff 恰 4 行で担保）＝guard 外
    # なら零触碰
    assert style_guard_followup("測ることなきか。", "能測") == "測ることなきか。"
    # 共用部は不改（N121 §3.3 allowlist）
    assert sorted(set(GUARD_FOLLOWUP_TOKEN_RE.findall(
        "こと莫かれこと莫くこと莫きこと莫しことなき"))) == \
        ["ことなき", "こと莫かれ", "こと莫き", "こと莫く", "こと莫し"]
    assert set(GUARD_FOLLOWUP_LONGER_WORDS) == {"ことなき"}
    assert GUARD_FOLLOWUP_LONGER_WORDS["ことなき"] == ()
