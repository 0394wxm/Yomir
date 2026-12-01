# -*- coding: utf-8 -*-
"""night130_mech_verify.py — N130 U+7232 エスケープ収録機構のサンドボックス端緒間検証（任務書 §2 先験）。

実語彙（backend/glossary_lexicon_extra2.py）には書き込まない。extra2 のコピーに
tools/night129_build.py の実コードパス（append_to_extra2 ＋ py_str）で語形級 U+7232 の
合成 1 条を追記し、次を検証する：
  1. py_str は U+7232 を 6 文字エスケープで書く（バックスラッシュ二重化の後で置換・ラウンドトリップ）
  2. サンドボックスファイルの字节に U+7232 実字形は 0 個
  3. import するとメモリの word は実字形（find_in_lexicon2 が語料原文に hit）
  4. golden_8165 の実在行（hakubun に U+7232 语形）で find_in_lexicon2 が当該語形を返す
     （llm.glossary と同じ呼び出し形 max_hits=5 と、上限なしの両方）
  5. 対照：実モジュール（未登録）は同語形を返さない＝「批 1-4 区は触らない」の確認
合成条目の読みは N129 の rank 2090 判定記録（大辞泉 ぶい【無為】条目実在）を参照（証拠転記・沙箱のみ）。
使い方: python tools/night130_mech_verify.py   → eval/night130_mech_verify.txt（実字形非含有）
"""
import ast
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
EV = os.path.join(ROOT, "eval")
REAL = os.path.join(ROOT, "backend", "glossary_lexicon_extra2.py")

U7232 = "\u7232"
U7232_ESC = chr(92) + "u7232"
ESC = U7232_ESC   # 短縮名
U7232_BYTES = U7232.encode("utf-8")
OUT = []


def say(s):
    OUT.append(s)


def disp(s):
    return str(s).replace(U7232, U7232_ESC)


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main():
    fails = 0

    def check(ok, label):
        nonlocal fails
        fails += 0 if ok else 1
        say("[%s] %s" % ("OK" if ok else "FAIL", label))

    build = load_module("n130_build_mod", os.path.join(ROOT, "tools", "night129_build.py"))

    # ---- 1. py_str ----
    word = "無" + U7232
    lit = build.py_str(word)
    check(lit == '"' + "無" + U7232_ESC + '"', "py_str writes 6-char escape: %s" % lit)
    check(ast.literal_eval(lit) == word, "literal roundtrip decodes to real glyph in memory")
    check(U7232 not in lit, "no real glyph in written literal")
    tricky = "a" + chr(92) + 'b"c' + U7232 + U7232_ESC
    check(ast.literal_eval(build.py_str(tricky)) == tricky, "py_str roundtrip with backslash/quote/glyph/literal-esc-sequence")
    check(build.py_str("x" + U7232 + "y") != build.py_str("x" + ESC + "y"), "glyph form and literal 6-char data are written differently")
    buf = io.StringIO()
    build.dump_json_escaped({"w": word}, buf)
    check(U7232 not in buf.getvalue() and json.loads(buf.getvalue()) == {"w": word}, "dump_json_escaped: file text glyph-free, json.load returns real glyph")

    # ---- 2/3. sandbox append via the real code path ----
    real_raw = open(REAL, "rb").read()
    check(real_raw.count(U7232_BYTES) == 0, "real extra2 source baseline: 0 real-glyph bytes")
    tmpdir = tempfile.mkdtemp(prefix="n130_mech_")
    sand = os.path.join(tmpdir, "n130_sandbox_extra2.py")
    shutil.copyfile(REAL, sand)
    build.EXTRA2_PATH = sand          # 書き出し先だけ沙箱へ（実コードパスはそのまま）
    reading, meaning = "ぶい", "あえてしないこと。自然のままにしておくこと。老子の語。"
    groups = {c: [] for c in build.CATS}
    groups["noun"] = [(word, reading, meaning)]
    build.append_to_extra2(groups, 1, 2068, 5)
    sand_raw = open(sand, "rb").read()
    check(sand_raw.count(U7232_BYTES) == 0, "sandbox file bytes: 0 real-glyph bytes (file-byte gate)")
    needle = ('("' + "無" + U7232_ESC + '", ' + build.py_str(reading) + ", " + build.py_str(meaning) + "),").encode("utf-8")
    check(sand_raw.count(needle) == 1, "sandbox source contains the escaped tuple exactly once: %s" % disp(needle.decode("utf-8")))
    check(len(sand_raw) == len(real_raw) + len(needle) + len(b"\r\n" if b"\r\n" in real_raw[:200] else b"\n"),
          "sandbox = real + exactly one inserted line (no other byte changes)")
    sb = load_module("n130_sandbox_extra2", sand)
    real = load_module("n130_real_extra2", REAL)
    e = [x for x in sb.LEXICON_EXTRA2 if x["word"] == word]
    check(len(e) == 1 and e[0]["reading"] == reading and e[0]["meaning"] == meaning and e[0]["kind"] == "content",
          "sandbox in-memory entry has real-glyph word + reading/meaning intact")
    check(len(sb.LEXICON_EXTRA2) == len(real.LEXICON_EXTRA2) + 1 and len(sb._ORDERED_ALL) == len(real._ORDERED_ALL) + 1,
          "sandbox counts: extra2 %d (real %d + 1), lexicon_total %d (real %d + 1)"
          % (len(sb.LEXICON_EXTRA2), len(real.LEXICON_EXTRA2), len(sb._ORDERED_ALL), len(real._ORDERED_ALL)))
    check([x for x in sb.LEXICON_EXTRA2 if x["word"] != word] == real.LEXICON_EXTRA2, "all other entries byte-identical to the real module")

    # ---- 4. find_in_lexicon2 on real corpus lines ----
    rows = json.load(open(os.path.join(EV, "golden_8165.json"), encoding="utf-8"))
    hk = [r for r in rows if U7232 in r["hakubun"]]
    target = [r for r in rows if word in r["hakubun"]]
    say("corpus: golden_8165 rows with U+7232 in hakubun = %d ; rows containing the synthetic word form = %d" % (len(hk), len(target)))
    hit5 = [r["id"] for r in target
            if any(h["word"] == word for h in sb.find_in_lexicon2(r["hakubun"] + " " + r["expected_kakikudashi"], max_hits=5))]
    hitall = [r["id"] for r in target
              if any(h["word"] == word for h in sb.find_in_lexicon2(r["hakubun"] + " " + r["expected_kakikudashi"], max_hits=10 ** 6))]
    check(len(hitall) == len(target), "sandbox find_in_lexicon2 (no cap) hits the word on all %d real corpus rows" % len(target))
    check(len(hit5) >= 1, "sandbox find_in_lexicon2 (production form, max_hits=5) hits on %d/%d rows" % (len(hit5), len(target)))
    say("  max_hits=5 hit ids: %s" % ", ".join(hit5))
    say("  max_hits=5 miss ids: %s" % ", ".join(r["id"] for r in target if r["id"] not in hit5))
    # miss reason on first miss: covered by longer words?
    for r in target:
        if r["id"] in hit5:
            continue
        hits = sb.find_in_lexicon2(r["hakubun"] + " " + r["expected_kakikudashi"], max_hits=5)
        say("  miss detail %s: top-5 hits = %s" % (r["id"], " / ".join(disp(h["word"]) for h in hits)))
        break
    # ---- 5. negative control: real module must not return the word ----
    real_hit = [r["id"] for r in target
                if any(h["word"] == word for h in real.find_in_lexicon2(r["hakubun"] + " " + r["expected_kakikudashi"], max_hits=10 ** 6))]
    check(real_hit == [], "negative control: real (unmodified) lexicon does not return the word on any corpus row")
    # ---- find_in_lexicon (core, 500) also unaffected ----
    from backend.glossary_lexicon import find_in_lexicon
    check(all(h["word"] != word for r in target[:50] for h in find_in_lexicon(r["hakubun"], max_hits=10 ** 6)),
          "negative control: core find_in_lexicon unaffected")

    shutil.rmtree(tmpdir, ignore_errors=True)
    say("RESULT: %s (fails=%d)" % ("PASS" if fails == 0 else "FAIL", fails))
    with open(os.path.join(EV, "night130_mech_verify.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("# night130_mech_verify.py output (U+7232 shown as 6-char escape; real glyph never written)\n")
        f.write("\n".join(OUT) + "\n")
    print("\n".join(OUT))
    return 0 if fails == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
