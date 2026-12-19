# -*- coding: utf-8 -*-
"""night186_dead_audit.py — N186 語釈词库死条目审计（只读；接 N166 §6-② / 待拍板 N5「b 然后 a」）。

N166 调查时词库 2071 条（死条目 L1 203 / 数据可疑 L3 43）；此后 N175 追加 290 条到 2361，
N168 只修了 L3 的 4 条硬信号。本工具按同一分层口径在现行词库上重测，供清理与拍板：

  A 结构：各来源条数、词头重复（L2a）、被同词头遮蔽（L2b）、_OLD_FUNCTION_WORDS 里的失效成员
  B L1  ：白文语料零命中（分 core_old / extra / extra2 各组）；另列「白文＋書き下し文＋book 全部零命中」
  C L3  ：硬信号 H1 词头空／H2 读法空／H3 释义空／H4 词头含空白控制字符／H5 词头非 NFC／
          H6 读法全无假名／H7 释义无假名汉字（纯 ASCII）；软信号 S2 历史假名读法／
          S5a 释义含简体字嫌疑（非 JIS X 0208・可 GB2312・不可 Big5）／S5b 其它非 JIS 汉字
  D 准死：白文语料出现 1〜4 次的条目数（只给计数，不逐条）

语料：eval/golden*.json（白文＋expected_kakikudashi）、eval/night122_results_*.json
（白文＋expected＋got）、eval/import_pid_*/book.md（N166 同款口径：全文计入白文语料）。
文件缺失即跳过并注明。不做 NFC、不区分大小写——与 find_in_lexicon2 的匹配口径一致。

输出：eval/night186_dead_audit.txt（UTF-8）＋eval/night186_dead_entries.json＋stdout 同文。
用法：python tools/night186_dead_audit.py     （exit 0）
"""
import collections
import glob
import json
import os
import re
import sys
import unicodedata

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
EV = os.path.join(ROOT, "eval")

import backend.glossary_lexicon as core  # noqa: E402
import backend.glossary_lexicon_extra as ex1  # noqa: E402
import backend.glossary_lexicon_extra2 as ex2  # noqa: E402

SRC_FILE = {"core_old": "backend/glossary_lexicon.py", "extra": "backend/glossary_lexicon_extra.py",
            "extra2": "backend/glossary_lexicon_extra2.py"}
HIST_KANA = set("ゐゑヰヱ")


def load_rows(path):
    doc = json.load(open(path, encoding="utf-8"))
    if isinstance(doc, list):
        return doc
    for key in ("results", "rows", "items", "data"):
        if isinstance(doc.get(key), list):
            return doc[key]
    return []


def build_corpus():
    """返回 (白文语料, 全语料, [(文件, 单位数, 白文字数)], [跳过的文件])。"""
    h_parts, all_parts, used, skipped = [], [], [], []
    for pat in ("golden*.json", "night122_results_*.json"):
        for p in sorted(glob.glob(os.path.join(EV, pat))):
            name = os.path.basename(p)
            if name.endswith("_stats.json"):
                continue
            rows = load_rows(p)
            if not rows or not isinstance(rows[0], dict) or "hakubun" not in rows[0]:
                skipped.append((name, "no hakubun rows"))
                continue
            n_chars = 0
            for r in rows:
                h = r.get("hakubun") or ""
                h_parts.append("\n" + h)
                n_chars += len(h)
                all_parts.append("\n" + h)
                for k in ("expected_kakikudashi", "udkundoku_kakikudashi", "kakikudashi"):
                    if r.get(k):
                        all_parts.append("\n" + r[k])
            used.append((name, len(rows), n_chars))
    for p in sorted(glob.glob(os.path.join(EV, "import_pid_*", "book.md"))):
        try:
            t = open(p, encoding="utf-8").read()
        except Exception as e:  # pragma: no cover
            skipped.append((p, repr(e)))
            continue
        all_parts.append("\n" + t)
        # N166 同款口径：整本书 OCR 的 book.md 全文计入白文语料（每非空行 1 单位）
        h_parts.append("\n" + t)
        used.append((os.path.relpath(p, ROOT).replace("\\", "/").replace("\\", "/"),
                     sum(1 for ln in t.split("\n") if ln.strip()), len(t)))
    return "\n".join(h_parts), "\n".join(all_parts), used, skipped


def source_groups():
    """id(entry) -> 来源标签。"""
    base = core.GLOSSARY_LEXICON
    g = {}
    for i, e in enumerate(base):
        g[id(e)] = "core_old" if i < core._OLD_SIZE else "extra"
    grp_of = {}
    for name in ("PROPER", "NOUNS", "VERBS", "MODIFIERS", "FUNCTION", "N175_CONTENT", "N175_FUNCTION"):
        for t in getattr(ex2, name, []):
            grp_of[t[0]] = "extra2:" + name
    for e in ex2.LEXICON_EXTRA2:
        g[id(e)] = grp_of.get(e["word"], "extra2:?")
    return g


def char_class(ch):
    o = ord(ch)
    if o == 0xFF5E:  # 全角チルダ「～」：JIS には波ダッシュ U+301C しかないが日本語文として問題なし
        return None
    if o < 0x80 or unicodedata.category(ch).startswith("L") and not ("\u4e00" <= ch <= "\u9fff" or "\u3400" <= ch <= "\u4dbf"
                                                                     or "\uf900" <= ch <= "\ufaff" or o > 0xFFFF):
        return None  # ASCII・仮名など
    try:
        ch.encode("iso2022_jp")
        return "jis"
    except UnicodeEncodeError:
        pass
    try:
        ch.encode("gb2312")
        gb = True
    except UnicodeEncodeError:
        gb = False
    try:
        ch.encode("big5")
        b5 = True
    except UnicodeEncodeError:
        b5 = False
    return "s5a" if gb and not b5 else "s5b"


def location(word, src):
    """源文件里该词头第一次出现的行号（近似定位，供人工复核）。"""
    path = os.path.join(ROOT, SRC_FILE[src.split(":")[0]])
    try:
        lines = open(path, encoding="utf-8").read().split("\n")
    except Exception:  # pragma: no cover
        return "?"
    pat = re.compile(r'\(\s*"' + re.escape(word) + r'"|^\s*\{"word":\s*"' + re.escape(word) + '"')
    for i, ln in enumerate(lines, 1):
        if pat.search(ln):
            return "%s:%d" % (SRC_FILE[src.split(":")[0]], i)
    return SRC_FILE[src.split(":")[0]] + ":?"


def main():
    out = []
    A = out.append
    ORDER = ex2._ORDERED_ALL
    groups = source_groups()
    words = [e.get("word", "") for e in ORDER]
    cnt = collections.Counter(words)
    A("# N186 死条目审计（现行词库）")
    A("# core=%d（core_old=%d／extra=%d） extra2=%d _ORDERED_ALL=%d"
      % (len(core.GLOSSARY_LEXICON), core._OLD_SIZE, len(ex1.as_dicts()),
         len(ex2.LEXICON_EXTRA2), len(ORDER)))
    A("")
    # ---------- A 结构 ----------
    A("== A. 结构 ==")
    by_src = collections.Counter(groups.get(id(e), "?") for e in ORDER)
    A("  来源条数: %s" % ", ".join("%s=%d" % kv for kv in sorted(by_src.items())))
    dup = {w: n for w, n in cnt.items() if n > 1}
    A("  L2a 词头重复组: %d %r" % (len(dup), sorted(dup.items())[:10]))
    norm = collections.Counter(unicodedata.normalize("NFKC", w).casefold() for w in words)
    A("  L2b NFKC+casefold 同形组: %d" % sum(1 for n in norm.values() if n > 1))
    old_heads = {e["word"] for e in core.GLOSSARY_LEXICON[:core._OLD_SIZE]}
    stale = sorted(w for w in core._OLD_FUNCTION_WORDS if w not in old_heads)
    A("  _OLD_FUNCTION_WORDS 成员 %d，其中对不上任何本体词头的: %r" % (len(core._OLD_FUNCTION_WORDS), stale))
    unlabeled = sorted(e["word"] for i, e in enumerate(core.GLOSSARY_LEXICON)
                       if i < core._OLD_SIZE and "kind" not in e and
                       unicodedata.normalize("NFC", e["word"]).strip() in {unicodedata.normalize("NFC", w).strip() for w in core._OLD_FUNCTION_WORDS})
    A("  本体旧条里因上面失配而丢了 function 标注的: %r" % (unlabeled,))
    A("")

    # ---------- B L1 ----------
    hakubun, whole, used, skipped = build_corpus()
    A("== B. L1 白文零命中 ==")
    A("  语料文件 %d 个: %s" % (len(used), ", ".join("%s(%d単元/%d字)" % u for u in used)))
    if skipped:
        A("  跳过: %r" % (skipped,))
    A("  白文语料 %d 字／全语料 %d 字" % (len(hakubun), len(whole)))
    hits_h = {w: hakubun.count(w) for w in words}
    l1 = [e for e in ORDER if hits_h[e["word"]] == 0]
    l1_all = [e for e in l1 if whole.count(e["word"]) == 0]
    quasi = sum(1 for w in words if 1 <= hits_h[w] <= 4)
    by = collections.Counter(groups.get(id(e), "?") for e in l1)
    by_all = collections.Counter(groups.get(id(e), "?") for e in l1_all)
    A("  L1（白文零命中）: %d 条（占 %.1f%%） 按来源: %s" % (len(l1), 100.0 * len(l1) / len(ORDER),
                                                          ", ".join("%s=%d" % kv for kv in sorted(by.items()))))
    A("  其中白文＋書き下し文＋book 全部零命中: %d 条 按来源: %s" % (len(l1_all), ", ".join("%s=%d" % kv for kv in sorted(by_all.items()))))
    A("  准死条目（白文出现 1〜4 次）: %d 条" % quasi)
    A("")

    # ---------- C L3 ----------
    A("== C. L3 数据可疑 ==")
    hard = collections.defaultdict(list)
    soft = collections.defaultdict(list)
    for e in ORDER:
        w, r, m = e.get("word", ""), e.get("reading", ""), e.get("meaning", "")
        if not w.strip():
            hard["H1"].append(e)
        if w != w.strip() or any(unicodedata.category(c) in ("Cc", "Cf", "Zs") for c in w):
            hard["H4"].append(e)
        if w and unicodedata.normalize("NFC", w) != w:
            hard["H5"].append(e)
        if not r.strip():
            hard["H2"].append(e)
        elif not any("\u3041" <= c <= "\u30ff" for c in r):
            hard["H6"].append(e)
        if not m.strip():
            hard["H3"].append(e)
        elif not any("\u3041" <= c <= "\u30ff" or "\u4e00" <= c <= "\u9fff" or "\u3400" <= c <= "\u4dbf" for c in m):
            hard["H7"].append(e)
        if any(c in HIST_KANA for c in r):
            soft["S2"].append(e)
        for field, text in (("reading", r), ("meaning", m)):
            flagged = sorted({c for c in text if char_class(c) in ("s5a", "s5b")})
            for c in flagged:
                soft["S5a" if char_class(c) == "s5a" else "S5b"].append((e, field, c))
    for k in ("H1", "H2", "H3", "H4", "H5", "H6", "H7"):
        A("  %s: %d 条 %s" % (k, len(hard[k]), [(e["word"], location(e["word"], groups.get(id(e), "core_old"))) for e in hard[k]][:10]))
    A("  S2（历史假名读法）: %d 条" % len(soft["S2"]))
    for e in soft["S2"]:
        A("      %s（%s） %s" % (e["word"], e["reading"], location(e["word"], groups.get(id(e), "core_old"))))
    s5a_chars = collections.Counter(c for _, _, c in soft["S5a"])
    s5a_entries = {(id(e), f) for e, f, _ in soft["S5a"]}
    A("  S5a（释义/读法含简体字嫌疑）: %d 条（字段数 %d） 涉及字: %s"
      % (len({i for i, _ in s5a_entries}), len(s5a_entries), " ".join(sorted(s5a_chars))))
    for e, f, c in soft["S5a"]:
        A("      %s [%s] «%s»=%r  %s" % (e["word"], c, f, e.get(f), location(e["word"], groups.get(id(e), "core_old"))))
    s5b_chars = collections.Counter(c for _, _, c in soft["S5b"])
    A("  S5b（其它非 JIS X 0208 汉字）: %d 字段 涉及字: %s" % (len(soft["S5b"]), " ".join(sorted(s5b_chars))))
    A("")

    # ---------- D 清单 ----------
    A("== D. L1 清单（词头｜读法｜释义｜来源｜位置） ==")
    rows = []
    for e in l1:
        src = groups.get(id(e), "?")
        rows.append({"word": e["word"], "reading": e.get("reading", ""), "meaning": e.get("meaning", ""),
                     "kind": e.get("kind", "content"), "source": src,
                     "zero_everywhere": whole.count(e["word"]) == 0,
                     "location": location(e["word"], "core_old" if src == "core_old" else ("extra" if src == "extra" else "extra2"))})
        A("  %s｜%s｜%s｜%s｜%s" % (e["word"], e.get("reading", ""), (e.get("meaning", "") or "")[:40], src,
                                rows[-1]["location"]))
    text = "\n".join(out) + "\n"
    open(os.path.join(EV, "night186_dead_audit.txt"), "w", encoding="utf-8").write(text)
    json.dump({"lexicon": len(ORDER), "l1": len(l1), "l1_zero_everywhere": len(l1_all),
               "quasi_dead": quasi, "entries": rows},
              open(os.path.join(EV, "night186_dead_entries.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    sys.stdout.write(text)


if __name__ == "__main__":
    main()
