# -*- coding: utf-8 -*-
"""N182 Rule W：再読文字（将・当・応・須・宜・蓋）第一読補完。"""
from backend.kundoku_rules import style_saidoku_w, style_fix_with_hakubun


def test_ou_first_reading():
    assert style_saidoku_w("此の事を知るべし。", "應知此事") == "応に此の事を知るべし。"

def test_su_first_reading():
    assert style_saidoku_w("此の理を知るべし。", "須知此理") == "須く此の理を知るべし。"

def test_gi_first_reading():
    assert style_saidoku_w("早く之を図るべし。", "宜早圖之") == "宜しく早く之を図るべし。"

def test_shou_first_reading():
    out = style_saidoku_w("欲して天下を取らんとして之を為す。", "將欲取天下而為之")
    assert out.startswith("将に")

def test_tou_fix():
    out = style_saidoku_w("君子は当して慎して独なり。", "君子當慎獨")
    assert "当に" in out and out.endswith("べし。")

def test_gai_unchanged():
    s = "蓋し古の善は道を為す者を聞く。"
    assert style_saidoku_w(s, "蓋聞古之善為道者") == s

def test_no_hakubun_guard():
    s = "此の事を知るべし。"
    assert style_saidoku_w(s, "知此事") == s
    assert style_saidoku_w(s, "") == s

def test_idempotent():
    s = "応に此の事を知るべし。"
    assert style_saidoku_w(s, "應知此事") == s

def test_pipeline():
    out = style_fix_with_hakubun("此の事を知るべし。", "應知此事")
    assert out.startswith("応に")
