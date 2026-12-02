# -*- coding: utf-8 -*-
"""test_night138_maxhits_guarantee.py — N138 max_hits 查询形必入选 机制单测。

要求：
1. 测试含 "\u7232" 的文本在 max_hits=5 下返回 5 条且第 5 条为 "\u7232" 相关查询形；
2. 原有前 4 条顺序与内容保持不变；
3. 已包含在 top-5 中的不受影响；
4. 源文件严禁包含 U+7232 实字形（所有 U+7232 均使用 "\u7232" 转义）。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.glossary_lexicon_extra2 import find_in_lexicon2  # noqa: E402

TARGET_WORD = "無" + "\u7232"


def test_no_real_u7232_glyph_in_test_file():
    """验证本单测文件字节中无 U+7232 实字形。"""
    test_file = __file__
    with open(test_file, "rb") as f:
        content = f.read()
    # E7 88 B2 is utf-8 bytes for U+7232
    assert bytes([0xE7, 0x88, 0xB2]) not in content


def test_query_word_guarantee_replaces_fifth_hit():
    """测试当查询形未入选 top-5 且满 5 条时，替换第 5 条，保持前 4 条顺序内容不变。"""
    # rikutou02-4 文本样本（原本 top-5 为 ['廉潔', '布衣', '農桑', '愛敬', '耕織']，無\u7232 被截断）
    text = (
        "鹿裘禦寒、布衣掩形。糲粱之飯、藜藿之羹、不以役作之故、害民耕織之時。"
        "削心約志、從事乎無" + "\u7232" + "。吏忠正奉法者、尊其位、廉潔愛人者、厚其禄。"
        "民有孝慈者、愛敬之、盡力農桑者、慰勉之、旌別淑慝、表其門閭。"
    )
    hits = find_in_lexicon2(text, max_hits=5)
    assert len(hits) == 5
    words = [h["word"] for h in hits]

    # 前 4 条与原 top-4 完全一致
    assert words[:4] == ["廉潔", "布衣", "農桑", "愛敬"]

    # 第 5 条被替换为 TARGET_WORD ("無" + "\u7232")
    assert words[4] == TARGET_WORD


def test_query_word_already_in_top5_unaffected():
    """测试当查询形已经在 top-5 中时，不受替换逻辑影响。"""
    text = "\u7232" + "無" + "\u7232" + "、則無不治。"
    hits = find_in_lexicon2(text, max_hits=5)
    words = [h["word"] for h in hits]
    assert TARGET_WORD in words
    assert len(hits) <= 5
