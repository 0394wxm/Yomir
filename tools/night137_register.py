# -*- coding: utf-8 -*-
"""night137_register.py — N137 将 3 条双证据词条追加到 glossary_lexicon_extra2.py。

使用 night129_build.py 的 append_to_extra2 真实代码路径 + py_str（U+7232 转义机制）。
"""
import importlib
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
EV = os.path.join(ROOT, "eval")
EXTRA2_PATH = os.path.join(ROOT, "backend", "glossary_lexicon_extra2.py")

U7232 = "\u7232"
U7232_ESC = chr(92) + "u7232"
U7232_BYTES = U7232.encode("utf-8")


def disp(s):
    return str(s).replace(U7232, U7232_ESC)


def py_str(s):
    s = str(s).replace("\\", "\\\\").replace('"', '\\"')
    return '"%s"' % s.replace(U7232, U7232_ESC)


def update_header(src, total_after, nl, source_note_line):
    """Append N137 history without rewriting N129/N132 provenance."""
    anchor1 = "N132 追加 1 条 → 2068）"
    if src.count(anchor1) != 1:
        print("[FAIL] header anchor1 not unique: %d" % src.count(anchor1))
        sys.exit(2)
    src = src.replace(anchor1, "N132 追加 1 条 → 2068；N137 追加 3 条 → %d）" % total_after, 1)

    anchor2 = '"＋N132 追加 1 条（無\\u7232 U+7232 エスケープ収録初実用）")'
    if src.count(anchor2) != 1:
        print("[FAIL] header anchor2 not unique: %d" % src.count(anchor2))
        sys.exit(2)
    src = src.replace(anchor2, '"＋N132 追加 1 条（無\\u7232 U+7232 エスケープ収録初実用）"%s%s' %
                      (nl, source_note_line + '")'), 1)
    return src


def append_to_extra2(groups, total_after, source_note_line):
    """Append entries to glossary_lexicon_extra2.py (mirror night129_build.py logic)."""
    src = open(EXTRA2_PATH, "rb").read().decode("utf-8")
    nl = "\r\n" if "\r\n" in src[:200] else "\n"
    
    CATS = ["proper", "noun", "verb", "modifier", "function"]
    CAT_LIST_NAME = {"proper": "PROPER", "noun": "NOUNS", "verb": "VERBS",
                      "modifier": "MODIFIERS", "function": "FUNCTION"}
    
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
    
    src = update_header(src, total_after, nl, source_note_line)
    
    with open(EXTRA2_PATH, "wb") as f:
        f.write(src.encode("utf-8"))


def main():
    # Load validated entries
    with open(os.path.join(EV, "night137_jisho_validated.json"), encoding="utf-8") as f:
        data = json.load(f)
    
    validated = data["validated"]
    if len(validated) != 3:
        print("[FAIL] expected 3 validated entries, got %d" % len(validated))
        sys.exit(2)
    print("Registering %d entries from Jisho.org dual-evidence validation" % len(validated))

    # Recheck both evidence legs from recorded source data before writing.
    with open(os.path.join(EV, "golden_8165.json"), encoding="utf-8") as f:
        corpus = json.load(f)
    corpus_by_id = {r["id"]: r for r in corpus}
    for v in validated:
        if v.get("dict_source") != "Jisho.org (JMdict/KANJIDIC)" or not v.get("jisho_word"):
            print("[FAIL] missing dictionary evidence: %s" % v.get("canonical"))
            sys.exit(2)
        ev_rows = v.get("corpus_evidence", [])
        if not ev_rows:
            print("[FAIL] missing corpus evidence: %s" % v.get("canonical"))
            sys.exit(2)
        for ev in ev_rows:
            row = corpus_by_id.get(ev.get("id"))
            text = (row or {}).get("hakubun", "") + " " + (row or {}).get("expected_kakikudashi", "")
            if row is None or not any(form in text for form in ev.get("forms", [])):
                print("[FAIL] corpus evidence no longer matches: %s / %s" %
                      (v.get("canonical"), ev.get("id")))
                sys.exit(2)

    groups = {"proper": [], "noun": [], "verb": [], "modifier": [], "function": []}
    for v in validated:
        groups["noun"].append((v["canonical"], v["reading"], v["meaning"]))
        print("  %s: reading=%s, meaning=%s" % (v["canonical"], v["reading"], v["meaning"][:60]))

    import backend.glossary_lexicon_extra2 as e2
    existing = {e["word"] for e in e2.LEXICON_EXTRA2}
    if any(v["canonical"] in existing for v in validated):
        print("[FAIL] one or more candidates already exist in extra2")
        sys.exit(2)
    n_extra2_before = len(e2.LEXICON_EXTRA2)
    n_total_before = len(e2._ORDERED_ALL)
    total_after = n_total_before + len(validated)
    source_note_line = '"＋N137 追加 3 条（Jisho.org 双证据：既往不咎・駟不及舌・粒粒皆辛苦）'
    append_to_extra2(groups, total_after, source_note_line)

    # Post-append gate: reload and verify
    importlib.reload(e2)
    
    # Check file bytes: 0 U+7232 real glyphs
    raw = open(EXTRA2_PATH, "rb").read()
    n_glyph = raw.count(U7232_BYTES)
    if n_glyph:
        print("[FAIL] U+7232 real glyph bytes in extra2 source: %d" % n_glyph)
        sys.exit(2)
    print("[OK] File-byte gate: 0 U+7232 real glyph bytes")
    
    # Check round-trip: entries match validated data
    e2_by_word = {e["word"]: e for e in e2.LEXICON_EXTRA2}
    for v in validated:
        e = e2_by_word.get(v["canonical"])
        if not e:
            print("[FAIL] Entry not found after reload: %s" % v["canonical"])
            sys.exit(2)
        if e.get("reading") != v["reading"] or e.get("meaning") != v["meaning"]:
            print("[FAIL] Round-trip mismatch: %s" % v["canonical"])
            print("  Expected reading=%s meaning=%s" % (v["reading"], v["meaning"]))
            print("  Got       reading=%s meaning=%s" % (e.get("reading"), e.get("meaning")))
            sys.exit(2)
        if e.get("kind") != "content":
            print("[FAIL] Wrong kind: %s" % v["canonical"])
            sys.exit(2)
    print("[OK] Round-trip gate: all %d entries match validated data" % len(validated))
    
    # Count checks
    n_e2 = len(e2.LEXICON_EXTRA2)
    n_ordered = len(e2._ORDERED_ALL)
    expected_e2 = n_extra2_before + len(validated)
    expected_ordered = n_total_before + len(validated)
    print("[OK] Lexicon sizes: extra2=%d (expected %d), _ORDERED_ALL=%d (expected %d)" %
          (n_e2, expected_e2, n_ordered, expected_ordered))
    if n_e2 != expected_e2 or n_ordered != expected_ordered:
        print("[FAIL] Count mismatch")
        sys.exit(2)

    print("\nN137 Registration complete. 3 entries added to glossary_lexicon_extra2.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())