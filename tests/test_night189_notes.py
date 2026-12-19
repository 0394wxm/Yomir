# -*- coding: utf-8 -*-
import inspect
import backend.main as main

def test_no_internal_codes_in_notes():
    src = inspect.getsource(main)
    for line in src.splitlines():
        if "note" in line and ("N84" in line or "N116" in line):
            assert line.strip().startswith("#"), line

def test_hentai_modern_uses_readings():
    src = inspect.getsource(main._modern_and_glossary)
    assert "readings_hint" in src
