# -*- coding: utf-8 -*-
"""night129_build.py - N129 assembler (append-mode, per-batch): decisions -> append to
glossary_lexicon_extra2.py + excluded files（night89_build.py の night129 批次版）。

批単位実行（任務書「批批验收」）：python -I tools/night129_build.py <batch_no>
- 該当批の decisions ファイル（night129_decisions_<start>.json、start が批範囲内）
  のみを読む（跨批二重 append 遮断＝N127 build 非冪等教訓の先回り）。
- group lists（PROPER/NOUNS/VERBS/MODIFIERS/FUNCTION）tail へ追記（N89 同款・CRLF 保持）。
- header docstring と source note は累計値で update-or-insert（正規表現＋出現数 assert）。
- U+7232 字形防护（N130 エスケープ収録機構・ユーザー拍板済 2026-12-01）：U+7232 を含む include は
  ソースに 6 文字 ASCII エスケープ（バックスラッシュ＋u7232）で書く（py_str・実字形は書かない）
  → メモリは実字形（find_in_lexicon2 が語料原文に hit）・事後 gate はファイル字节（実字形 0 個）
  とラウンドトリップ（reload 値＝decision 値）で判定。N129 までの「include 拒否」は廃止。
- dual-evidence 機械 gate・既存語形重複拒收（N79/N80/N82/N89 同款）。
- eval/night129_excluded_b<n>.json（批別）＋eval/night129_excluded.json（全批合成）。
- 事後 gate：importlib reload で LEXICON_EXTRA2・_ORDERED_ALL・総数を実測断言。
"""
import glob
import importlib
import json
import os
import re
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
EV = os.path.join(ROOT, "eval")
BACKEND = os.path.join(ROOT, "backend")
EXTRA2_PATH = os.path.join(BACKEND, "glossary_lexicon_extra2.py")

CATS = ["proper", "noun", "verb", "modifier", "function"]
CAT_LIST_NAME = {"proper": "PROPER", "noun": "NOUNS", "verb": "VERBS",
                 "modifier": "MODIFIERS", "function": "FUNCTION"}
BATCH_SIZE = 500

# N130 U+7232 エスケープ収録機構：U7232 は実行時の実字形（ソースにはエスケープで書く）・
# U7232_ESC はソースファイル／JSON 記載形（6 文字 ASCII）。
U7232 = "\u7232"
U7232_ESC = chr(92) + "u7232"
U7232_BYTES = U7232.encode("utf-8")


def disp(s):
    """表示用（stdout／ログ）：実字形をエスケープ表記に置き換えて出す。"""
    return str(s).replace(U7232, U7232_ESC)


def dump_json_escaped(obj, f):
    """JSON 書き出し（U+7232 は 6 文字エスケープで保存＝ファイル字节に実字形を書かない。
    json.load は自動で実字形に解く＝N130 機構の JSON 側）。"""
    f.write(json.dumps(obj, ensure_ascii=False, indent=1).replace(U7232, U7232_ESC))


def batch_range(batch_no):
    lo = 500 + (batch_no - 1) * BATCH_SIZE
    return lo, lo + BATCH_SIZE - 1


def load_decisions(batch_no):
    lo, hi = batch_range(batch_no)
    decs = {}
    dup = []
    n_files = 0
    for path in sorted(glob.glob(os.path.join(EV, "night129_decisions_*.json"))):
        start = int(re.search(r"night129_decisions_(\d+)\.json$", path).group(1))
        if not (lo <= start <= hi):
            continue  # 他批の decisions は読まない（二重 append 遮断）
        n_files += 1
        data = json.load(open(path, encoding="utf-8"))
        for d in data.get("decisions", []):
            w = d["word"]
            if w in decs:
                dup.append(w)
            decs[w] = d
    return decs, dup, n_files


def validate(decs, existing, cand_words):
    bad = []
    for w, d in decs.items():
        if w not in cand_words:
            bad.append((w, "not in night129_candidates"))
        if d.get("verdict") == "include":
            for k in ("reading", "meaning", "cat", "dict_evidence", "corpus_evidence"):
                if not str(d.get(k, "")).strip():
                    bad.append((w, "missing %s" % k))
            if d.get("cat") not in CATS:
                bad.append((w, "bad cat %r" % d.get("cat")))
            if w in existing:
                bad.append((w, "duplicates existing lexicon"))
            # N130：U+7232 含有の include は許容（py_str がエスケープで書く・事後 gate で検証）
        elif d.get("verdict") == "exclude":
            if not str(d.get("exclude_reason", "")).strip():
                bad.append((w, "exclude without reason"))
        else:
            bad.append((w, "bad verdict %r" % d.get("verdict")))
    return bad


def py_str(s):
    """Python 文字列リテラル化。バックスラッシュ二重化の**後**で U+7232 を 6 文字エスケープに
    置換（挿入したバックスラッシュが二重化されない＝N130 機構・ラウンドトリップ保証）。"""
    s = str(s).replace("\\", "\\\\").replace('"', '\\"')
    return '"%s"' % s.replace(U7232, U7232_ESC)


def update_header(src, n_new_cum, total_after, nl, batch_no):
    """header docstring の N129 累計句を update-or-insert（出現数 assert 付き）。"""
    # MARK1: docstring 1 行目
    pat1 = re.compile(r"N129 追加 (\d+) 条 → (\d+)）")
    m1 = pat1.search(src)
    if m1:
        src = pat1.sub("N129 追加 %d 条 → %d）" % (n_new_cum, total_after), src, count=1)
    else:
        anchor1 = "N89 追加 230 条 → 1531）"
        if src.count(anchor1) != 1:
            print("[FAIL] header anchor1 not unique: %d" % src.count(anchor1))
            sys.exit(2)
        src = src.replace(anchor1, "N89 追加 230 条 → 1531；N129 追加 %d 条 → %d）"
                          % (n_new_cum, total_after), 1)
    # MARK2: source note（＊…連結行）
    pat2 = re.compile(r"＋N129 追加 (\d+) 条（频次 2 区残余 rank500-3073・批\d+，weblio＋语料双证据同款）")
    m2 = pat2.search(src)
    if m2:
        src = pat2.sub("＋N129 追加 %d 条（频次 2 区残余 rank500-3073・批%d，weblio＋语料双证据同款）"
                       % (n_new_cum, batch_no), src, count=1)
    else:
        anchor2 = '"＋N89 追加 230 条（频次 2 区 top500，weblio＋语料双证据同款）")'
        if src.count(anchor2) != 1:
            print("[FAIL] header anchor2 not unique: %d" % src.count(anchor2))
            sys.exit(2)
        src = src.replace(
            anchor2,
            '"＋N89 追加 230 条（频次 2 区 top500，weblio＋语料双证据同款）"%s'
            '                         "＋N129 追加 %d 条（频次 2 区残余 rank500-3073・批%d，weblio＋语料双证据同款）")'
            % (nl, n_new_cum, batch_no), 1)
    return src


def append_to_extra2(groups, n_new_cum, total_after, batch_no):
    src = open(EXTRA2_PATH, "rb").read().decode("utf-8")
    nl = "\r\n" if "\r\n" in src[:200] else "\n"
    for cat in CATS:
        rows = groups[cat]
        if not rows:
            continue
        name = CAT_LIST_NAME[cat]
        pat = re.compile(r"(?m)^%s = \[\r?\n" % name)
        m = pat.search(src)
        if not m:
            print("[FAIL] group block not found: %s" % name)
            sys.exit(2)
        insert = "".join("    (%s, %s, %s),%s" % (py_str(w), py_str(r), py_str(m), nl)
                         for w, r, m in rows)
        close = re.compile(r"(?m)^\]").search(src, m.end())
        if not close:
            print("[FAIL] group close not found: %s" % name)
            sys.exit(2)
        src = src[:close.start()] + insert + src[close.start():]
    src = update_header(src, n_new_cum, total_after, nl, batch_no)
    with open(EXTRA2_PATH, "wb") as f:
        f.write(src.encode("utf-8"))


def main():
    if len(sys.argv) < 2:
        print("usage: python -I tools/night129_build.py <batch_no>")
        sys.exit(2)
    batch_no = int(sys.argv[1])
    decs, dup, n_files = load_decisions(batch_no)
    if n_files == 0:
        print("[FAIL] no decisions files for batch %d" % batch_no)
        sys.exit(2)
    from backend.glossary_lexicon import GLOSSARY_LEXICON
    import backend.glossary_lexicon_extra as _extra_mod
    import backend.glossary_lexicon_extra2 as _e2
    existing = ({e["word"] for e in GLOSSARY_LEXICON} |
                {e["word"] for e in _extra_mod.as_dicts()} |
                {e["word"] for e in _e2.LEXICON_EXTRA2})
    n_total_before = len(existing)
    if n_total_before < 1529:
        print("[STOP] 現行語彙 %d < 1529——基线異常" % n_total_before)
        sys.exit(2)
    cands = json.load(open(os.path.join(EV, "night129_candidates.json"), encoding="utf-8"))
    cand_words = {c["word"] for c in cands["candidates"]}

    bad = validate(decs, existing, cand_words)
    if dup:
        bad.extend((w, "duplicate decision") for w in dup)
    if bad:
        print("[FAIL] decision validation:")
        for w, why in bad[:30]:
            print("  - %s: %s" % (disp(w), disp(why)))
        sys.exit(2)

    included = [d for d in decs.values() if d["verdict"] == "include"]
    excluded = [d for d in decs.values() if d["verdict"] == "exclude"]

    groups = {c: [] for c in CATS}
    for w, d in sorted(decs.items(), key=lambda kv: kv[1].get("rank", 10 ** 9)):
        if d["verdict"] == "include":
            groups[d["cat"]].append((w, d["reading"], d["meaning"]))

    # 累計：既に extra2 に入っている N129 追加分を数える（header 累計値用）
    n_prev = sum(1 for e in _e2.LEXICON_EXTRA2 if any(
        e["word"] == c["word"] for c in cands["candidates"]))
    n_new_cum = n_prev + len(included)
    total_after = 1529 + n_new_cum
    append_to_extra2(groups, n_new_cum, total_after, batch_no)

    # 事後 gate：reload して実測
    importlib.reload(_e2)
    n_e2 = len(_e2.LEXICON_EXTRA2)
    n_ordered = len(_e2._ORDERED_ALL)
    if n_e2 != 1031 + n_new_cum or n_ordered != n_total_before + len(included):
        print("[FAIL] post-append gate: extra2=%d（期待 %d） ordered=%d（期待 %d）"
              % (n_e2, 1031 + n_new_cum, n_ordered, n_total_before + len(included)))
        sys.exit(2)
    # 事後 gate（N130・ファイル字节）：extra2 ソースに U+7232 実字形は 0 個であること
    n_glyph = open(EXTRA2_PATH, "rb").read().count(U7232_BYTES)
    if n_glyph:
        print("[FAIL] post-append gate: U+7232 real glyph bytes in extra2 source: %d" % n_glyph)
        sys.exit(2)
    # 事後 gate（N130・ラウンドトリップ）：書いたエスケープが reload で実字形に戻り decision 値と一致
    n_escaped = 0
    e2_by_word = {e["word"]: e for e in _e2.LEXICON_EXTRA2}
    for w, d in decs.items():
        if d["verdict"] != "include":
            continue
        e = e2_by_word.get(w)
        if e is None or e.get("reading") != d["reading"] or e.get("meaning") != d["meaning"]:
            print("[FAIL] post-append gate: in-memory entry != decision: %s" % disp(w))
            sys.exit(2)
        if U7232 in (w + d["reading"] + d["meaning"]):
            n_escaped += 1

    # excluded: 批別＋全批合成
    exc = {
        "generated": time.strftime("%Y-%m-%dT%H:%M"),
        "batch": batch_no,
        "rule": "dual evidence gate: weblio dictionary + corpus (golden_8165 lines); "
                "Wikipedia/Wiktionary-only & unlicensed-specialty-dictionary-only & "
                "404/fragment & sense-mismatch exclude (N126 拍板 #2-#4 維持排除 継承)",
        "excluded": [
            {"word": d["word"], "rank": d.get("rank"), "freq": d.get("freq"),
             "exclude_reason": d["exclude_reason"]}
            for d in sorted(excluded, key=lambda d: d.get("rank", 10 ** 9))
        ],
    }
    out_b = os.path.join(EV, "night129_excluded_b%d.json" % batch_no)
    with open(out_b, "w", encoding="utf-8", newline="\n") as f:
        dump_json_escaped(exc, f)
    combined = []
    for p in sorted(glob.glob(os.path.join(EV, "night129_excluded_b*.json")),
                    key=lambda p: int(re.search(r"_b(\d+)\.json$", p).group(1))):
        combined.extend(json.load(open(p, encoding="utf-8"))["excluded"])
    out_all = os.path.join(EV, "night129_excluded.json")
    with open(out_all, "w", encoding="utf-8", newline="\n") as f:
        dump_json_escaped({"generated": time.strftime("%Y-%m-%dT%H:%M"),
                           "rule": exc["rule"], "excluded": combined}, f)

    print("batch %d: files=%d included=%d excluded=%d (cum N129 %d -> total %d)"
          % (batch_no, n_files, len(included), len(excluded), n_new_cum, total_after))
    for cat in CATS:
        print("  %-9s %d" % (cat, len(groups[cat])))
    print("post gate: extra2=%d ordered=%d lexicon_total=%d U+7232_escaped_entries=%d glyph_bytes_in_source=%d"
          % (n_e2, n_ordered, n_ordered, n_escaped, n_glyph))
    print("written: extra2 appended + %s + %s" % (out_b, out_all))


if __name__ == "__main__":
    main()
