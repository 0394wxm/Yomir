# -*- coding: utf-8 -*-
from backend.main import detect_soro_bun, detect_hentai_kanbun

SORO = "御機嫌能被成御座候哉恐悦至極奉存候先日被仰出候趣承知仕候御意之通可仕候間御安心可被下候"
AZUMA = "治承四年八月十七日源頼朝於伊豆国挙兵平氏征伐之為発向関東武士等参集云々"
SHIKI = "項籍者下相人也字羽初起時年二十四其季父項梁梁父即楚将項燕為秦将王翦所戮者也"

def test_soro_detected():
    assert detect_soro_bun(SORO)
def test_azuma_not_soro():
    assert not detect_soro_bun(AZUMA)
def test_shiki_not_soro():
    assert not detect_soro_bun(SHIKI)
