# -*- coding: utf-8 -*-
"""night185_kana_fp_audit.py — N185 語釈离线词库「单汉字词条落在多字汉字连段内部」
误命中的前后对照审计（只读词库、不调 LLM、不写库）。

背景：N169 §3 / §7-③ 待拍板——find_in_lexicon2 按子串匹配，仮名混じり文里
「取（と）」会命中「竹取」。N185 给 find_in_lexicon2 加了可选参数
isolate_single_kanji（kana 模式打开）：单汉字词条只匹配左右都不是汉字的独立汉字。

口径：
  before = find_in_lexicon2(text, max_hits=5)                       （默认，行为不变）
  after  = find_in_lexicon2(text, max_hits=5, isolate_single_kanji=True)
  文本形状照 kana 路径的生产调用形：hakubun + " " + kakikudashi（kana 时两者同文）。

语料：
  A 代理语料：eval/night122_results_4000.json 的 4000 条 expected_kakikudashi
    （書き下し文＝仮名混じり文）。仓库里没有成规模的假名正文语料，用它近似
    「kana 模式请求的文本」；文件缺失时跳过并注明。
  B 手写样本：古典假名文名段（agent 凭记忆录写，可能有字句出入），逐条打印前后。

输出：eval/night185_kana_fp_audit.txt（UTF-8）＋stdout 同文。
用法：python tools/night185_kana_fp_audit.py
"""
import collections
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from backend.glossary_lexicon_extra2 import (  # noqa: E402
    find_in_lexicon2, _ORDERED_ALL, _is_kanji)

RESULTS = os.path.join(ROOT, "eval", "night122_results_4000.json")

# 手写样本（凭记忆录写，仅看匹配形态，不作校勘依据）
HAND = [
    ("N169 竹取短句", "いまは昔、竹取の翁といふものありけり。"),
    ("N169 訓読体", "朕惟フニ我カ皇祖皇宗國ヲ肇ムルコト宏遠ニ"),
    ("竹取物語冒頭", "いまは昔、竹取の翁といふものありけり。野山にまじりて竹を取りつつ、よろづのことに使ひけり。"),
    ("枕草子冒頭", "春はあけぼの。やうやう白くなりゆく山ぎは、少し明かりて、紫だちたる雲の細くたなびたる。"),
    ("方丈記冒頭", "ゆく河の流れは絶えずして、しかももとの水にあらず。よどみに浮かぶうたかたは、かつ消えかつ結びて、久しくとどまりたるためしなし。"),
    ("徒然草冒頭", "つれづれなるままに、日ぐらし硯にむかひて、心にうつりゆくよしなし事を、そこはかとなく書きつくれば、あやしうこそものぐるほしけれ。"),
    ("平家物語冒頭", "祇園精舎の鐘の声、諸行無常の響きあり。沙羅双樹の花の色、盛者必衰の理をあらはす。"),
    ("訓読体（教育勅語冒頭）", "朕惟フニ我カ皇祖皇宗國ヲ肇ムルコト宏遠ニ徳ヲ樹ツルコト深厚ナリ"),
    ("論語訓読", "子曰く、學びて時に之を習ふ、亦説ばしからずや。朋有り遠方より來たる、亦樂しからずや。"),
    ("養生訓訓読", "一たび青春の年少にして、永き白髪の翁となり、雪は頭に降り、花は鬢に垂る。"),
]


def _run_at(text, pos):
    """text[pos] を含む漢字連段の (start, end)。"""
    s = pos
    while s > 0 and _is_kanji(text[s - 1]):
        s -= 1
    e = pos + 1
    while e < len(text) and _is_kanji(text[e]):
        e += 1
    return s, e


def _non_isolated_run(text, w):
    """w 在 text 里的第一个「非独立」出现位置所在的汉字连段；都独立或不存在返回 None。"""
    pos = text.find(w)
    while pos >= 0:
        s, e = _run_at(text, pos)
        if e - s > 1:
            return text[s:e]
        pos = text.find(w, pos + 1)
    return None


def audit(texts, label, out):
    c = collections.Counter()
    removed_by_word = collections.Counter()
    removed_by_run = collections.Counter()
    added_by_word = collections.Counter()
    for t in texts:
        text = t + " " + t
        before = find_in_lexicon2(text, max_hits=5)
        after = find_in_lexicon2(text, max_hits=5, isolate_single_kanji=True)
        bw = [h["word"] for h in before]
        aw = [h["word"] for h in after]
        c["texts"] += 1
        c["hits_before"] += len(before)
        c["hits_after"] += len(after)
        c["single_before"] += sum(1 for w in bw if len(w) == 1 and _is_kanji(w))
        c["single_after"] += sum(1 for w in aw if len(w) == 1 and _is_kanji(w))
        for w in bw:
            if w not in aw:
                c["removed"] += 1
                removed_by_word[w] += 1
                run = _non_isolated_run(text, w)
                removed_by_run[(w, run or "(isolated/other)")] += 1
                if run is None:
                    c["removed_not_in_run"] += 1
        for w in aw:
            if w not in bw:
                c["added"] += 1
                added_by_word[w] += 1
        if before and not after:
            c["texts_lost_all"] += 1
        if len(after) < len(before):
            c["texts_changed"] += 1
    out.append("")
    out.append("== 语料 %s ==" % label)
    for k in ("texts", "texts_changed", "texts_lost_all", "hits_before", "hits_after",
              "single_before", "single_after", "removed", "removed_not_in_run", "added"):
        out.append("  %-20s %d" % (k, c[k]))
    out.append("  removed top 25 (word, 汉字连段): %s" % (
        ", ".join("%s←%s×%d" % (w, r, n) for (w, r), n in removed_by_run.most_common(25))))
    out.append("  added   top 15: %s" % (
        ", ".join("%s×%d" % (w, n) for w, n in added_by_word.most_common(15))))
    return c


def main():
    out = ["# N185 kana 語釈 single-kanji substring audit",
           "# lexicon=%d, single-kanji entries=%d" % (
               len(_ORDERED_ALL),
               sum(1 for e in _ORDERED_ALL if len(e["word"]) == 1 and _is_kanji(e["word"])))]
    if os.path.exists(RESULTS):
        rows = json.load(open(RESULTS, encoding="utf-8"))["results"]
        texts = [r["expected_kakikudashi"] for r in rows if r.get("expected_kakikudashi")]
        out.append("# 代理语料: %s (%d 条 expected_kakikudashi)" % (os.path.relpath(RESULTS, ROOT), len(texts)))
        audit(texts, "A 代理（書き下し文 4000）", out)
    else:
        out.append("# 代理语料缺失：%s —— 跳过 A（如实注明）" % RESULTS)

    audit([t for _, t in HAND], "B 手写假名样本", out)

    out.append("")
    out.append("== 手写样本逐条 ==")
    for name, t in HAND:
        text = t + " " + t
        before = find_in_lexicon2(text, max_hits=5)
        after = find_in_lexicon2(text, max_hits=5, isolate_single_kanji=True)
        out.append("[%s] %s" % (name, t))
        out.append("   before: %s" % " / ".join("%s（%s）" % (h["word"], h["reading"]) for h in before))
        out.append("   after : %s" % " / ".join("%s（%s）" % (h["word"], h["reading"]) for h in after))

    text_out = "\n".join(out) + "\n"
    path = os.path.join(ROOT, "eval", "night185_kana_fp_audit.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text_out)
    sys.stdout.write(text_out)


if __name__ == "__main__":
    main()
