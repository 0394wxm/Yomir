# -*- coding: utf-8 -*-
"""night127_dead_build.py — N127 死条目削除装配器：判定底稿 → backend/glossary_lexicon.py。

night79_build.py の「decisions 底稿＋機械 gate＋生成」方法論の削除版
（N126 §3 拍板表 #5 実施＝ユーザー 2026-11-29 拍板 全按推奨・N122 実施夜先例）。
対象＝死条目 2 条のみ（N76 §3.3・tools/night126_lex_audit.py #5）：
  㡯（U+386F・old idx 127・とこ）・食ぶ（old idx 129・くらう）＝读法双无拠＋语料 0 命中。
保持＝鼓腹撃壌（104）・三人虎（116）・孟母断機（207）＋玷く（135）＝一字不動。

- 底稿 eval/night127_decisions_dead.json（N79 decisions 同款・verdict delete/keep）
- 事前 gate：209+291+1031=1531（night102_sim S3 gate 同式）・対象 5 条の
  GLOSSARY_LEXICON[old_idx] 词形一致・delete 2 条の reading/meaning 現値一致・
  keep 3 条＋玷く reading 現値一致・削除 2 条の golden_8165 语形 0 命中再実測
  （N126 audit #5 同式）・削除词形が extra/extra2 側に無いこと
- 生成（バイト精密・行末形式保持＝CRLF 工作副本の全体 diff 汚染回避）：
  対象 2 行（ファイル自身から行 bytes 抽出・exact 1 行断言）を削除＋
  D3 注释行の次に N127 注记 1 行追加（稀有字はコードポイント表記）
- 事後 gate（importlib.reload で再実測）：207+291+1031=1529・削除词形 0・
  keep 3 条＋玷く 実測（新 idx 104/116/205/133）・find_in_lexicon2 冒煙
- 出力：eval/night127_build_log.txt（UTF-8・機械実行記録）。归档不写。
- 本体词库ファイル以外（extra／extra2／golden expected／tests）不触碰。
- U+7232 字形防护：本工具は U+7232 非含有・㡯 は \u386f エスケープ。
用法: python -I tools/night127_dead_build.py   （exit 0=全 gate 通過／2=assert 失敗）
"""
import importlib
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
EV = os.path.join(ROOT, "eval")
LEX_PATH = os.path.join(ROOT, "backend", "glossary_lexicon.py")

LOG = []
FAILS = []


def gate(cond, msg):
    LOG.append(("OK  " if cond else "FAIL") + " " + msg)
    if not cond:
        FAILS.append(msg)
    return bool(cond)


def main():
    # ---------- 底稿 ----------
    doc = json.load(open(os.path.join(EV, "night127_decisions_dead.json"), encoding="utf-8"))
    decs = doc["decisions"]
    deletes = [d for d in decs if d["verdict"] == "delete"]
    keeps = [d for d in decs if d["verdict"] == "keep"]
    gate(len(deletes) == 2 and len(keeps) == 3 and len(decs) == 5,
         "底稿 decisions delete=%d keep=%d != 2/3" % (len(deletes), len(keeps)))
    gate(sorted(d["word"] for d in deletes) == sorted(["\u386f", "食ぶ"]),
         "底稿 delete 词形 != [U+386F, 食ぶ]")
    gate({d["word"] for d in keeps} == {"鼓腹撃壌", "三人虎", "孟母断機"},
         "底稿 keep 词形 != 鼓腹撃壌/三人虎/孟母断機")

    # ---------- 事前 gate（現状実測・night102_sim S3 gate 同式） ----------
    import backend.glossary_lexicon as gl
    import backend.glossary_lexicon_extra as gle
    import backend.glossary_lexicon_extra2 as gle2
    old_n = getattr(gl, "_OLD_SIZE", None)
    core_n = len(gl.GLOSSARY_LEXICON)
    extra_n = len(gle.as_dicts())
    ex2_n = len(gle2.LEXICON_EXTRA2)
    ordered_n = len(gle2._ORDERED_ALL)
    gate(old_n == 209 and core_n == 500 and extra_n == 291 and ex2_n == 1031
         and ordered_n == 1531,
         "事前词库实测 %s != 209+291+1031=1531"
         % {"old": old_n, "core": core_n, "extra": extra_n,
            "extra2": ex2_n, "ordered": ordered_n})

    golden = json.load(open(os.path.join(EV, "golden_8165.json"), encoding="utf-8"))
    gate(len(golden) == 8165, "golden_8165 行数 %d != 8165" % len(golden))

    ent_by_idx = {}
    for d in decs:
        idx = d["old_idx"]
        ok_i = gate(0 <= idx < old_n and gl.GLOSSARY_LEXICON[idx]["word"] == d["word"],
                    "GLOSSARY_LEXICON[%d] 词形 != 底稿 %r" % (idx, d["word"]))
        if ok_i:
            ent_by_idx[d["word"]] = gl.GLOSSARY_LEXICON[idx]
            if d["verdict"] == "delete":
                gate(gl.GLOSSARY_LEXICON[idx]["reading"] == d["reading_was"]
                     and gl.GLOSSARY_LEXICON[idx]["meaning"] == d["meaning_was"],
                     "%r 現値 reading/meaning が底稿 reading_was/meaning_was と不一致" % d["word"])
            else:
                gate(gl.GLOSSARY_LEXICON[idx]["reading"] == d["reading"],
                     "%r 現値 reading が底稿 keep reading と不一致" % d["word"])
    # 玷く lock（#6 维持现状・削除対象外）
    gate(gl.GLOSSARY_LEXICON[135]["word"] == "玷く"
         and gl.GLOSSARY_LEXICON[135]["reading"] == "おかす",
         "玷く idx135 現値不一致（#6 维持锁）")

    for d in deletes:
        w = d["word"]
        n_hit = sum((r["hakubun"] or "").count(w) + (r["expected_kakikudashi"] or "").count(w)
                    for r in golden)
        gate(n_hit == 0, "%r golden_8165 语形命中 %d != 0（N126 audit #5 と矛盾）" % (w, n_hit))
        in_extra2 = sum(1 for e in gle2.LEXICON_EXTRA2 if e.get("word") == w)
        gate(in_extra2 == 0, "%r が extra2 側に %d 件在る（本体 old 区のみ期待）" % (w, in_extra2))

    if FAILS:
        _write_log(core_n, old_n, extra_n, ex2_n, ordered_n, [])
        print("verdict FAIL fails=%d（词库文件未触碰）" % len(FAILS))
        sys.exit(2)

    # ---------- 生成（バイト精密・行末保持） ----------
    data = open(LEX_PATH, "rb").read()
    crlf = data.count(b"\r\n")
    lf_only = data.count(b"\n") - crlf
    gate(crlf > 0 and lf_only == 0,
         "行末形式混在（CRLF %d / LF 単独 %d）＝バイト手術中止" % (crlf, lf_only))
    eol = b"\r\n" if crlf else b"\n"
    lines = data.split(eol)
    orig_n = len(lines)

    removed_lines = []
    for d in deletes:
        w = d["word"]
        wb = w.encode("utf-8")
        hits = [i for i, l in enumerate(lines)
                if l.startswith(b'    {"word": "' + wb + b'",')]
        gate(len(hits) == 1, "%r の対象行 %d 件（exact 1 行期待）" % (w, len(hits)))
        if len(hits) == 1:
            removed_lines.append((w, hits[0]))
    removed_lines.sort(key=lambda t: t[1], reverse=True)  # 後方から除去＝index ずれ回避
    for w, i in removed_lines:
        del lines[i]
    gate(len(lines) == orig_n - 2, "削除行数 %d != 2" % (orig_n - len(lines)))

    # D3 注释行の次へ N127 注记 1 行（稀有字はコードポイント表記＝字形裸書き回避）
    d3 = [i for i, l in enumerate(lines) if l.startswith(b"# ---- D3 ") and b"209" in l]
    gate(len(d3) == 1, "D3 注释行 %d 件（exact 1 行期待）" % len(d3))
    if len(d3) == 1:
        note = ("# N127 拍板实施：死条目 2 条削除（U+386F・食ぶ）→ 本体 old 209→207・"
                "全体 498（REPORT_NIGHT127 §2・tools/night127_dead_build.py 生成）").encode("utf-8")
        lines.insert(d3[0] + 1, note)

    out = eol.join(lines)
    open(LEX_PATH, "wb").write(out)
    gate(out.count("\u386f".encode("utf-8")) == 0, "生成後文件に U+386F 残留（0 期待）")

    # ---------- 事後 gate（reload 再実測） ----------
    importlib.reload(gl)
    importlib.reload(gle2)
    old2 = getattr(gl, "_OLD_SIZE", None)
    core2 = len(gl.GLOSSARY_LEXICON)
    ordered2 = len(gle2._ORDERED_ALL)
    gate(old2 == 207 and core2 == 498 and ordered2 == 1529,
         "事後词库实测 %s != 207+291+1031=1529"
         % {"old": old2, "core": core2, "ordered": ordered2})
    words_now = [e["word"] for e in gl.GLOSSARY_LEXICON]
    for d in deletes:
        gate(words_now.count(d["word"]) == 0, "事後 %r 在庫残留" % d["word"])
    keeps = [("鼓腹撃壌", 104, "こふくげきじょう"), ("三人虎", 116, "さんにんとら"),
             ("孟母断機", 205, "もうぼだんき"), ("玷く", 133, "おかす"),
             ("食らう", 127, "くらう")]  # 128→127＝㡯（old 127）削除で 1 つ前倒し
    for w, idx, r in keeps:
        ok = gate(idx < len(gl.GLOSSARY_LEXICON)
                  and gl.GLOSSARY_LEXICON[idx]["word"] == w
                  and gl.GLOSSARY_LEXICON[idx]["reading"] == r,
                  "事後 %s idx%d 実測不一致（新位置・reading lock）" % (w, idx))
        _ = ok
    hits2 = gle2.find_in_lexicon2("焚毀の書を収拾す")
    gate(any(h["word"] == "収拾す" for h in hits2), "事後 find_in_lexicon2 冒煙不命中")

    _write_log(core_n, old_n, extra_n, ex2_n, ordered_n,
               [(w, i) for w, i in removed_lines])
    print("verdict %s fails=%d (log written)"
          % ("PASS" if not FAILS else "FAIL", len(FAILS)))
    sys.exit(0 if not FAILS else 2)


def _write_log(core_n, old_n, extra_n, ex2_n, ordered_n, removed):
    lines = ["== night127_dead_build（N127 死条目 2 条削除・N79 build 方法論の削除版） ==",
             "事前: old %d + extra %d + extra2 %d = core %d / ordered %d"
             % (old_n, extra_n, ex2_n, core_n, ordered_n),
             "底稿: eval/night127_decisions_dead.json（delete 2 = U+386F・食ぶ / keep 3 + 玷く lock）",
             "生成: backend/glossary_lexicon.py（バイト精密・CRLF 保持・対象行 %d 件削除＋N127 注记 1 行）"
             % len(removed),
             "削除行: " + ", ".join("%s@%d" % (w, i) for w, i in removed),
             "事後: old 207 + extra 291 + extra2 1031 = core 498 / ordered 1529",
             "verdict: %s (fails=%d)" % ("PASS" if not FAILS else "FAIL", len(FAILS))]
    if FAILS:
        lines += ["FAILS:"] + ["  - " + m for m in FAILS]
    open(os.path.join(EV, "night127_build_log.txt"), "w", encoding="utf-8").write(
        "\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
