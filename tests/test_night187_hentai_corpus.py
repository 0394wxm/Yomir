# -*- coding: utf-8 -*-
"""test_night187_hentai_corpus.py — N170 変体漢文／万葉仮名検出のサンプル拡充（30 陽性＋30 陰性）。

生成：tools/night187_gen_corpus.py（eval/golden_8165.json と手元に落とした TEI から機械選定。
本ファイルは字面量を埋め込むので eval/ や TEI ファイルに依存しない）。
検出器（backend/main.py detect_hentai_kanbun・閾値 4.5）は本夜で一切変更していない——
N170 の検出挙動をより広い実テキストで固定し直す夜。

陽性 30（すべて実テキスト）:
  - 26 首：廣瀬本万葉集 巻六（kokubunken/nijl-manyoshuTEI、
    manyo_hirose_v06_0001-0234,3348-3577_202603.xml、blob 2766a4a6a…）の音仮名歌。
    巻六の仮名を含まない 658 首のうち 170 首が検出される（≥4.5）。高得点帯・中間帯・
    高得点帯・中間帯に加え、閾値と同じスコアしか取らない低得点帯 10 首も含む（採択 26 首の最低 4.50・最高 13.50）。
  - 4 条：N170 校准陽性（古事記冒頭・伊邪那岐詔・須佐之男歌・万葉集歌）。
陰性 30（すべて検出されてはいけない）:
  - 20 条：golden_8165 の純漢文行のうちスコア 3.0〜3.75 の境界近傍。
    「詔之」「於…坐」「於…成」など変体漢文マーカーと同形の字面を含む行を含む。
  - 10 条：論語・孟子・大学・老子・荘子・心経・出師表・蘭亭序・赤壁賦の名文句。
既知の境界（仕様どおりの現状を明記）:
  - 訓仮名主体の万葉歌（元暦校本巻一・廣瀬本巻二）は設計上検出しない（N170「宁漏检不变体」）。
    廣瀬本巻二は仮名を含まない 50 首（歌 54 首）・元暦校本巻一は仮名を含まない 35 首が、いずれも検出 0 首。
  - golden_8165 で唯一の誤検出は reiteiyo-6「零丁洋裏歎零丁」。
U+7232 字形防护：本文件は U+7232 を実字で書かない（\u7232 エスケープ＝N126 先例）。
"""
import os
import sys

import pytest  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.main import detect_hentai_kanbun, hentai_kanbun_score  # noqa: E402

THRESHOLD = 4.5

# 陽性 30：name -> (text, N187 採取時スコア)
POSITIVE = {
    "hirose_v06_manyo3552": ("麻都我宇良尓佐和恵宇良太知麻比登", 13.50),
    "hirose_v06_manyo3518": ("伊波能倍尓賀可流久毛能可奴麻豆久比等", 9.75),
    "hirose_v06_manyo3402": ("比能具礼尒尓宇須比乃夜麻乎古由流日波\U0002b751勢", 8.25),
    "hirose_v06_manyo3573": ("安之比奇能夜麻可都良加氣麻之波尓母", 8.25),
    "hirose_v06_manyo3391": ("筑波祢尒尓曽我比尒尓美由流安之保麻夜麻安", 7.50),
    "hirose_v06_manyo3355": ("安麻乃波良不自能之婆夜麻己能大久礼能", 6.75),
    "hirose_v06_manyo3495_02": ("也伎美我伎麻左奴宇良毛等奈久文", 6.75),
    "hirose_v06_manyo3454_02": ("麻余之弥西祢安佐提古夫須麻", 6.00),
    "hirose_v06_manyo3419": ("伊可保世欲奈可中吹乍於毛比度路久麻許曽", 5.25),
    "hirose_v06_manyo3567": ("於伎弖伊可婆伊毛婆麻可奈之母知弖由久", 5.25),
    "hirose_v06_manyo3431": ("阿之我里乃安伎奈乃夜麻尒比古布祢乃", 4.50),
    "hirose_v06_manyo3532": ("波流能野尓久佐波牟古麻能久知夜受安", 4.50),
    "hirose_v06_manyo3533": ("比登乃児能可奈思家之太波々麻渚杼", 4.50),
    "hirose_v06_manyo3534": ("安可胡麻我可度弖乎思都々伊弖可天尓", 4.50),
    "hirose_v06_manyo3538": ("比呂波之乎宇馬古思我祢弖己許呂能未", 4.50),
    "hirose_v06_manyo3540": ("左和多里能手児尓伊由伎安比安可胡麻", 4.50),
    "hirose_v06_manyo3543": ("武路我夜乃都畄能都追美乃那利奴賀", 4.50),
    "hirose_v06_manyo3552_02": ("其等於毛抱須奈母呂和賀母抱乃須毛", 4.50),
    "hirose_v06_manyo3553_02": ("弖多受久毛可伊里弖祢麻久母", 4.50),
    "hirose_v06_manyo3571": ("於能豆麻乎比登乃左刀尓於吉於保思久", 4.50),
    "hirose_v06_manyo3577_02": ("乃曽我比尒尓宿思久伊麻之久夜思母", 4.50),
    "hirose_v06_manyo3424_02": ("麻具波思児呂波多賀家可母多牟", 7.50),
    "hirose_v06_manyo3436": ("志良登保布乎尒比多夜麻乃毛流夜麻", 7.50),
    "hirose_v06_manyo3436_02": ("乃宇良賀礼\U0002b751乎那登許波尓毛我母", 7.50),
    "hirose_v06_manyo3448_02": ("比自尒都久麻提伎美我与母賀母", 7.50),
    "hirose_v06_manyo3468": ("夜麻杼里乃乎呂能波都乎尓可賀美可家", 7.50),
    "n170_kojiki_opening": ("天地初發之時、於高天原成神名、天之御中主神。次高御產巢日神。次神產巢日神。此三柱神者、並獨神成坐而、隱身也。", 22.00),
    "n170_izanagi_edict": ("爾伊邪那岐命、詔之、汝身者成成不合處一處在。故以我身成餘處、刺塞汝身不成合處而、以\u7232生成國土。", 19.83),
    "n170_susanoo_song": ("夜久毛多都伊豆毛夜幣賀岐都麻碁微爾夜幣賀岐都久流曾能夜幣賀岐袁", 27.61),
    "n170_manyoshu_song": ("田兒之浦從打出而見者眞白衣不盡能高嶺爾雪波零家留", 8.75),
}

# 陰性 30：(name, text, N187 採取時スコア)
NEGATIVE = [
    ("golden_toushisen298_1", "打起黃鶯兒", 3.75),
    ("golden_montai09_12", "靖曰、周之始興、則太公實繕其法、始於岐都、以建井畝。戎車三百輛、虎賁三千人、以立軍制。", 3.14),
    ("golden_yadenko_11", "飛飛摩蒼天", 3.00),
    ("golden_toushisen460_4", "一時齊保賀蘭山", 3.00),
    ("golden_toushisen157_4", "曇摩泛海路空長", 3.00),
    ("golden_toushisen131_2", "仙宇靄沈沈", 3.00),
    ("golden_toushisen071_2", "結宇依空林", 3.00),
    ("golden_toushisen049_7", "無\u7232在岐路", 3.00),
    ("golden_toushisen045_18", "璧沼浮槐市", 3.00),
    ("golden_toushisen045_16", "聲明冠寰宇", 3.00),
    ("golden_toushisen020_3", "豈意南中岐路多", 3.00),
    ("golden_toushisen011_8", "七層摩蒼穹", 3.00),
    ("golden_takiboyo_1", "大道以多岐亡羊、學者以多方喪生。", 3.00),
    ("golden_shuchu_4", "逆風吹浪打船聲", 3.00),
    ("golden_saio_6", "人皆賀之。", 3.00),
    ("golden_ruiwoma_1", "許伯曰、吾聞、致師者、御靡旌摩壘而還。", 3.00),
    ("golden_rikutou26_4", "故善戰者、不待張軍。善除患者、理於未生。善勝敵者、勝於無形。", 3.00),
    ("golden_rikutou21_1", "武王問太公曰、立將之道奈何。太公曰、凡國有難、君避正殿、召將而詔之曰、社稷安危、一在將軍。今某國不臣。願將軍帥師應之也。", 3.00),
    ("golden_roushi64_4", "民之從事、常於幾成而敗之。愼終如始、則無敗事。", 2.00),
    ("golden_hiniku_1", "九州春秋曰、備住荊州數年、嘗於表坐起至厠、見髀裏肉生、慨然流涕。", 3.00),
    ("classic_lunyu", "學而時習之、不亦說乎。有朋自遠方來、不亦樂乎。", 0.00),
    ("classic_lunyu_weizheng", "子曰、溫故而知新、可以\u7232師矣。子曰、君子不器。", 0.00),
    ("classic_mengzi", "人性之善也、猶水之就下也。人無有不善、水無有不下。", 0.00),
    ("classic_daxue", "大學之道、在明明德、在親民、在止於至善。", 0.00),
    ("classic_laozi", "道可道、非常道。名可名、非常名。無名天地之始、有名萬物之母。", 0.00),
    ("classic_zhuangzi", "北冥有魚、其名\u7232鯤。鯤之大、不知其幾千里也。", 0.00),
    ("classic_xinjing", "觀自在菩薩、行深般若波羅蜜多時、照見五蘊皆空、度一切苦厄。", 1.60),
    ("classic_chushibiao", "臣本布衣、躬耕於南陽、苟全性命於亂世、不求聞達於諸侯。", 1.00),
    ("classic_lantingxu", "永和九年、歲在癸丑、暮春之初、會於會稽山陰之蘭亭、修禊事也。", 0.00),
    ("classic_chibifu", "壬戌之秋、七月既望、蘇子與客汎舟遊於赤壁之下。清風徐來、水波不興。", 0.54),
]

# 既知の境界：訓仮名主体の万葉歌（設計上検出しない）
KNOWN_MISS = [
    ("春過而夏来良之白妙能衣乾有天之香未山", 1.50),  # genryaku_v01_jitetsu
    ("熟田津尓舩船乗世武登月待者潮毛可奈比治", 1.50),  # genryaku_v01_nikita
    ("渡律海乃豊旗雲尓伊理比祢之今夜乃月", 1.50),  # genryaku_v01_watari
    ("三輪山乎然毛隠賀雲谷裳情有南畝可苦", 3.75),  # genryaku_v01_miwayo
    ("在管裳君乎者将待打靡吾黒髪尓霜乃置萬代日", 3.00),  # hirose_v02_aritsutsu
    ("妹之家毛継而見麻思乎山跡有大嶋嶺尓家母有猿尾", 4.09),  # hirose_v02_imo
]
# 既知の唯一の誤検出（golden_8165 reiteiyo-6）
KNOWN_FALSE_POSITIVE = ("零丁洋裏歎零丁", 6.00)


def test_sample_sizes():
    assert len(POSITIVE) == 30
    assert len(NEGATIVE) == 30


@pytest.mark.parametrize("name", sorted(POSITIVE))
def test_positive_detected(name):
    text, recorded = POSITIVE[name]
    assert detect_hentai_kanbun(text), (name, hentai_kanbun_score(text))
    assert abs(hentai_kanbun_score(text) - recorded) < 0.005  # 採取時スコアは小数 2 桁に丸めて記録


@pytest.mark.parametrize("name,text,recorded", NEGATIVE, ids=[n for n, _, _ in NEGATIVE])
def test_negative_not_detected(name, text, recorded):
    assert not detect_hentai_kanbun(text), (name, hentai_kanbun_score(text))
    assert abs(hentai_kanbun_score(text) - recorded) < 0.005  # 採取時スコアは小数 2 桁に丸めて記録


def test_decision_boundary_margin():
    """閾値の両側に余裕があること：陽性は全て ≥ 閾値、陰性の最高点は閾値から 0.75 離れる。"""
    pos_min = min(hentai_kanbun_score(t) for t, _ in POSITIVE.values())
    neg_max = max(hentai_kanbun_score(t) for _, t, _ in NEGATIVE)
    assert pos_min >= THRESHOLD
    assert neg_max <= THRESHOLD - 0.75, neg_max


def test_known_boundary_manyo_kunagana_missed():
    """訓仮名主体の万葉歌は検出しない——N170 が明示した既知の境界（仕様どおり）。

    検出器の再現率を上げる改修をした夜は、この関数の期待を更新すること。"""
    for text, recorded in KNOWN_MISS:
        assert not detect_hentai_kanbun(text), (text, hentai_kanbun_score(text))
        assert abs(hentai_kanbun_score(text) - recorded) < 0.005


def test_known_single_false_positive_unchanged():
    text, recorded = KNOWN_FALSE_POSITIVE
    assert detect_hentai_kanbun(text)
    assert abs(hentai_kanbun_score(text) - recorded) < 0.005  # 採取時スコアは小数 2 桁に丸めて記録
