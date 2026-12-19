# -*- coding: utf-8 -*-
"""night187_gen_corpus.py — 从廣瀬本万葉集 TEI 与 golden_8165 选样，生成
tests/test_night187_hentai_corpus.py（N187 样本扩充的一次性生成器，留档可复现）。

正例 30 = 廣瀬本巻六音仮名歌 26（TEI 原文）＋ N170 的 4 条；
负例 30 = golden_8165 里得分 <4.5 的純漢文临界行 20 ＋ 经典漢文 10；
已知边界 = 訓仮名为主（设计上漏检）的万葉歌 6 ＋ 已知唯一误报 1。
所有样本以字面量嵌入测试文件（不依赖 eval/ 或 TEI 文件）。U+7232 以 \\u7232 转义写入。

TEI 来源（手元に落として本スクリプトと同じディレクトリに置く）:
  - kokubunken/nijl-manyoshuTEI:
      manyo_hirose_v06_0001-0234,3348-3577_202603.xml   （blob 2766a4a6a…）
      manyo_genryakukohon_v01_0001-0006_amane202503.xml （blob b77303fc47…）
  - KU-ORCAS/manyoshuTEI:
      manyo_hirose_v02_85_140a.xml                      （blob de69a24ae7…）
用法: python tools/night187_gen_corpus.py <TEI 文件所在目录>
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from backend.main import hentai_kanbun_score  # noqa: E402

HERE = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
TEI = {
    "v06": os.path.join(HERE, "manyo_hirose_v06_0001-0234,3348-3577_202603.xml"),
    "v02": os.path.join(HERE, "manyo_hirose_v02_85_140a.xml"),
    "g01": os.path.join(HERE, "manyo_genryakukohon_v01_0001-0006_amane202503.xml"),
}
GOLDEN = os.path.join(ROOT, "eval", "golden_8165.json")
OUT = os.path.join(ROOT, "tests", "test_night187_hentai_corpus.py")

# N170 校准阳性（tests/test_night170_hentai.py 的 4 条，原文照录）
N170_POSITIVE = {
    "kojiki_opening": "天地初發之時、於高天原成神名、天之御中主神。次高御產巢日神。"
                      "次神產巢日神。此三柱神者、並獨神成坐而、隱身也。",
    "izanagi_edict": "爾伊邪那岐命、詔之、汝身者成成不合處一處在。故以我身成餘處、"
                     "刺塞汝身不成合處而、以爲生成國土。",
    "susanoo_song": "夜久毛多都伊豆毛夜幣賀岐都麻碁微爾夜幣賀岐都久流曾能夜幣賀岐袁",
    "manyoshu_song": "田兒之浦從打出而見者眞白衣不盡能高嶺爾雪波零家留",
}

NEAR_IDS = [
    "toushisen298-1", "montai09-12", "yadenko-11", "toushisen460-4", "toushisen157-4",
    "toushisen131-2", "toushisen071-2", "toushisen049-7", "toushisen045-18", "toushisen045-16",
    "toushisen020-3", "toushisen011-8", "takiboyo-1", "shuchu-4", "saio-6", "ruiwoma-1",
    "rikutou26-4", "rikutou21-1", "roushi64-4", "hiniku-1",
]

CLASSICS = [
    ("lunyu", "學而時習之、不亦說乎。有朋自遠方來、不亦樂乎。"),
    ("lunyu_weizheng", "子曰、溫故而知新、可以\u7232師矣。子曰、君子不器。"),
    ("mengzi", "人性之善也、猶水之就下也。人無有不善、水無有不下。"),
    ("daxue", "大學之道、在明明德、在親民、在止於至善。"),
    ("laozi", "道可道、非常道。名可名、非常名。無名天地之始、有名萬物之母。"),
    ("zhuangzi", "北冥有魚、其名\u7232鯤。鯤之大、不知其幾千里也。"),
    ("xinjing", "觀自在菩薩、行深般若波羅蜜多時、照見五蘊皆空、度一切苦厄。"),
    ("chushibiao", "臣本布衣、躬耕於南陽、苟全性命於亂世、不求聞達於諸侯。"),
    ("lantingxu", "永和九年、歲在癸丑、暮春之初、會於會稽山陰之蘭亭、修禊事也。"),
    ("chibifu", "壬戌之秋、七月既望、蘇子與客汎舟遊於赤壁之下。清風徐來、水波不興。"),
]

KNOWN_MISS_NAMES = [
    ("genryaku_v01_jitetsu", "g01", "春過而夏来良之白妙能衣乾有天之香未山"),
    ("genryaku_v01_nikita", "g01", "熟田津尓舩船乗世武登月待者潮毛可奈比治"),
    ("genryaku_v01_watari", "g01", "渡律海乃豊旗雲尓伊理比祢之今夜乃月"),
    ("genryaku_v01_miwayo", "g01", "三輪山乎然毛隠賀雲谷裳情有南畝可苦"),
    ("hirose_v02_aritsutsu", "v02", "在管裳君乎者将待打靡吾黒髪尓霜乃置萬代日"),
    ("hirose_v02_imo", "v02", "妹之家毛継而見麻思乎山跡有大嶋嶺尓家母有猿尾"),
]
KNOWN_FP = "零丁洋裏歎零丁"


def songs_of(path):
    """TEI から原文行（corresp なしの <l>）を (xml:id, テキスト) で取り出す。仮名を含む行は除く。"""
    t = open(path, encoding="utf-8").read()
    body = t[t.find("<text"):]
    body = re.sub(r"<note\b.*?</note>", "", body, flags=re.S)
    body = re.sub(r"<(anchor|lb|milestone|pb)\b[^>]*/>", "", body)
    out = []
    for m in re.finditer(r"<l([^>]*)>(.*?)</l>", body, flags=re.S):
        attrs, inner = m.group(1), m.group(2)
        if "corresp" in attrs:
            continue
        txt = re.sub(r"\s+", "", re.sub(r"<[^>]+>", "", inner))
        if txt and not re.search(r"[\u3041-\u30ff]", txt):
            xm = re.search(r'xml:id="([^"]+)"', attrs)
            out.append((xm.group(1) if xm else "?", txt))
    return out


def lit(s):
    """Python 文字列リテラル：U+7232 と非 BMP は \\u / \\U エスケープ、引用符と逆斜線は保護。"""
    out = []
    for ch in s:
        o = ord(ch)
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif o == 0x7232:
            out.append("\\u7232")
        elif o > 0xFFFF:
            out.append("\\U%08x" % o)
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


def main():
    # ---- 正例：廣瀬本巻六 ----
    v06 = [(i, txt, hentai_kanbun_score(txt)) for i, txt in songs_of(TEI["v06"])]
    det = sorted([x for x in v06 if x[2] >= 4.5], key=lambda x: -x[2])
    assert (len(v06), len(det)) == (658, 170), (len(v06), len(det))
    picks = [det[i] for i in (0, 2, 4, 9, 14)]              # 高得点帯
    picks += [det[i] for i in (30, 50, 70, 90, 110, 130)]   # 中間帯
    picks += det[-10:]                                      # 閾値直上の低得点帯
    picks += det[20:25]                                     # 中高帯
    assert len(picks) == 26 and len({p[1] for p in picks}) == 26
    for i, txt, s in picks:
        assert s >= 4.5 and "\u7232" not in txt, (i, s)

    # ---- 负例：golden 临界行 ----
    rows = {r["id"]: r["hakubun"] for r in json.load(open(GOLDEN, encoding="utf-8"))}
    near = []
    for rid in NEAR_IDS:
        h = rows[rid].replace("\n", "")
        s = hentai_kanbun_score(h)
        assert s < 4.5, (rid, s)
        near.append((rid, h, s))
    cl = []
    for name, t in CLASSICS:
        s = hentai_kanbun_score(t)
        assert s < 4.5, (name, s)
        cl.append((name, t, s))

    # ---- 已知边界 ----
    tables, song_counts, det_counts = {}, {}, {}
    for k, p in TEI.items():
        ss = songs_of(p)
        song_counts[k], det_counts[k] = len(ss), sum(1 for _, txt in ss if hentai_kanbun_score(txt) >= 4.5)
        tables[k] = {txt: hentai_kanbun_score(txt) for _, txt in ss}
    assert (song_counts["v02"], det_counts["v02"]) == (50, 0), (song_counts["v02"], det_counts["v02"])
    assert (song_counts["g01"], det_counts["g01"]) == (35, 0), (song_counts["g01"], det_counts["g01"])
    known_miss = []
    for name, key, txt in KNOWN_MISS_NAMES:
        assert txt in tables[key] and tables[key][txt] < 4.5, (name, tables[key].get(txt))
        known_miss.append((name, txt, tables[key][txt]))
    assert hentai_kanbun_score(KNOWN_FP) >= 4.5
    fp_rows = sorted(rid for rid, h in rows.items() if hentai_kanbun_score(h) >= 4.5)
    assert fp_rows == ["reiteiyo-6"], fp_rows
    assert rows["reiteiyo-6"] == KNOWN_FP

    low_max = max(s for _, _, s in det[-10:])
    pos_min = min(s for _, _, s in picks)
    pos_max = max(s for _, _, s in picks)
    neg_max = max(max(s for _, _, s in near), max(s for _, _, s in cl))

    L = []
    A = L.append
    A('# -*- coding: utf-8 -*-')
    A('"""test_night187_hentai_corpus.py — N170 変体漢文／万葉仮名検出のサンプル拡充（30 陽性＋30 陰性）。')
    A('')
    A('生成：tools/night187_gen_corpus.py（eval/golden_8165.json と手元に落とした TEI から機械選定。')
    A('本ファイルは字面量を埋め込むので eval/ や TEI ファイルに依存しない）。')
    A('検出器（backend/main.py detect_hentai_kanbun・閾値 4.5）は本夜で一切変更していない——')
    A('N170 の検出挙動をより広い実テキストで固定し直す夜。')
    A('')
    A('陽性 30（すべて実テキスト）:')
    A('  - 26 首：廣瀬本万葉集 巻六（kokubunken/nijl-manyoshuTEI、')
    A('    manyo_hirose_v06_0001-0234,3348-3577_202603.xml、blob 2766a4a6a…）の音仮名歌。')
    A('    巻六の仮名を含まない 658 首のうち 170 首が検出される（≥4.5）。高得点帯・中間帯・')
    A('    高得点帯・中間帯に加え、閾値と同じスコアしか取らない低得点帯 10 首も含む（採択 26 首の最低 %.2f・最高 %.2f）。' % (pos_min, pos_max))
    A('  - 4 条：N170 校准陽性（古事記冒頭・伊邪那岐詔・須佐之男歌・万葉集歌）。')
    A('陰性 30（すべて検出されてはいけない）:')
    A('  - 20 条：golden_8165 の純漢文行のうちスコア 3.0〜%.2f の境界近傍。' % max(s for _, _, s in near))
    A('    「詔之」「於…坐」「於…成」など変体漢文マーカーと同形の字面を含む行を含む。')
    A('  - 10 条：論語・孟子・大学・老子・荘子・心経・出師表・蘭亭序・赤壁賦の名文句。')
    A('既知の境界（仕様どおりの現状を明記）:')
    A('  - 訓仮名主体の万葉歌（元暦校本巻一・廣瀬本巻二）は設計上検出しない（N170「宁漏检不变体」）。')
    A('    廣瀬本巻二は仮名を含まない 50 首（歌 54 首）・元暦校本巻一は仮名を含まない 35 首が、いずれも検出 0 首。')
    A('  - golden_8165 で唯一の誤検出は reiteiyo-6「零丁洋裏歎零丁」。')
    A('U+7232 字形防护：本文件は U+7232 を実字で書かない（\\u7232 エスケープ＝N126 先例）。')
    A('"""')
    A('import os')
    A('import sys')
    A('')
    A('import pytest  # noqa: E402')
    A('')
    A("sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))")
    A('')
    A('from backend.main import detect_hentai_kanbun, hentai_kanbun_score  # noqa: E402')
    A('')
    A('THRESHOLD = 4.5')
    A('')
    A('# 陽性 30：name -> (text, N187 採取時スコア)')
    A('POSITIVE = {')
    for i, txt, s in picks:
        A('    "hirose_v06_%s": (%s, %.2f),' % (i, lit(txt), s))
    for name, txt in N170_POSITIVE.items():
        A('    "n170_%s": (%s, %.2f),' % (name, lit(txt), hentai_kanbun_score(txt)))
    A('}')
    A('')
    A('# 陰性 30：(name, text, N187 採取時スコア)')
    A('NEGATIVE = [')
    for rid, h, s in near:
        A('    ("golden_%s", %s, %.2f),' % (rid.replace("-", "_"), lit(h), s))
    for name, t, s in cl:
        A('    ("classic_%s", %s, %.2f),' % (name, lit(t), s))
    A(']')
    A('')
    A('# 既知の境界：訓仮名主体の万葉歌（設計上検出しない）')
    A('KNOWN_MISS = [')
    for name, txt, s in known_miss:
        A('    (%s, %.2f),  # %s' % (lit(txt), s, name))
    A(']')
    A('# 既知の唯一の誤検出（golden_8165 reiteiyo-6）')
    A('KNOWN_FALSE_POSITIVE = (%s, %.2f)' % (lit(KNOWN_FP), hentai_kanbun_score(KNOWN_FP)))
    A('')
    A('')
    A('def test_sample_sizes():')
    A('    assert len(POSITIVE) == 30')
    A('    assert len(NEGATIVE) == 30')
    A('')
    A('')
    A('@pytest.mark.parametrize("name", sorted(POSITIVE))')
    A('def test_positive_detected(name):')
    A('    text, recorded = POSITIVE[name]')
    A('    assert detect_hentai_kanbun(text), (name, hentai_kanbun_score(text))')
    A('    assert abs(hentai_kanbun_score(text) - recorded) < 0.005  # 採取時スコアは小数 2 桁に丸めて記録')
    A('')
    A('')
    A('@pytest.mark.parametrize("name,text,recorded", NEGATIVE, ids=[n for n, _, _ in NEGATIVE])')
    A('def test_negative_not_detected(name, text, recorded):')
    A('    assert not detect_hentai_kanbun(text), (name, hentai_kanbun_score(text))')
    A('    assert abs(hentai_kanbun_score(text) - recorded) < 0.005  # 採取時スコアは小数 2 桁に丸めて記録')
    A('')
    A('')
    A('def test_decision_boundary_margin():')
    A('    """閾値の両側に余裕があること：陽性は全て ≥ 閾値、陰性の最高点は閾値から 0.75 離れる。"""')
    A('    pos_min = min(hentai_kanbun_score(t) for t, _ in POSITIVE.values())')
    A('    neg_max = max(hentai_kanbun_score(t) for _, t, _ in NEGATIVE)')
    A('    assert pos_min >= THRESHOLD')
    A('    assert neg_max <= THRESHOLD - 0.75, neg_max')
    A('')
    A('')
    A('def test_known_boundary_manyo_kunagana_missed():')
    A('    """訓仮名主体の万葉歌は検出しない——N170 が明示した既知の境界（仕様どおり）。')
    A('')
    A('    検出器の再現率を上げる改修をした夜は、この関数の期待を更新すること。"""')
    A('    for text, recorded in KNOWN_MISS:')
    A('        assert not detect_hentai_kanbun(text), (text, hentai_kanbun_score(text))')
    A('        assert abs(hentai_kanbun_score(text) - recorded) < 0.005')
    A('')
    A('')
    A('def test_known_single_false_positive_unchanged():')
    A('    text, recorded = KNOWN_FALSE_POSITIVE')
    A('    assert detect_hentai_kanbun(text)')
    A('    assert abs(hentai_kanbun_score(text) - recorded) < 0.005  # 採取時スコアは小数 2 桁に丸めて記録')
    A('')
    text = "\n".join(L)
    open(OUT, "w", encoding="utf-8", newline="\n").write(text)
    print("written", OUT, len(L), "lines")
    print("positive min=%.2f max=%.2f | negative max=%.2f | low band max=%.2f" % (pos_min, pos_max, neg_max, low_max))
    for i, txt, s in picks:
        print("  P %.2f %s %s" % (s, i, txt))
    for rid, h, s in near:
        print("  N %.2f %s %s" % (s, rid, h[:70]))
    for name, t, s in cl:
        print("  C %.2f %s" % (s, name))


if __name__ == "__main__":
    main()
