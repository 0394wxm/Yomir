# -*- coding: utf-8 -*-
from backend.llm import sanitize_llm_text

def test_hangul_leak_prefix():
    assert sanitize_llm_text("즐거운 学んで時に習うことは楽しい。") == "学んで時に習うことは楽しい。"

def test_fffd_removed():
    assert sanitize_llm_text("大任�を受ける。") == "大任を受ける。"

def test_clean_unchanged():
    s = "学んで、時にそれを習うことは、楽しいことではないか。"
    assert sanitize_llm_text(s) == s
