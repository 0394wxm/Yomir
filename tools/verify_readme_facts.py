# -*- coding: utf-8 -*-
"""verify_readme_facts.py — 为 README.md（Night 65 合并后同步版）核对当前事实数字。只读。

打印的每个数字都与 README.md 的「数字」一节一一对应，改 README 前先跑这个：
  SHINJITAI_MAP / MERGE_WORDS / Rule E/F/G/H/I/J/K/L/M/N/O/Q/R/S/T/U/V / night122 评测（N122 實施夜 毋系 follow
  entry 収録後の golden_4000 口径——N78/N107/N111/N116/N119 先例同款：登记归档切换＝README 数字行更新の必要伴随）
  / night188 评测（N188 で MERGE_WORDS に「年年」を収録した後の現行口径・4000 と 8165——改前・改後の全量真跑は
  tools/night188_eval.py、归档はローカル保持）
  / golden_4000 与 golden_7908 构成 / OCR GT 行数 / 割注右先率基线（night50 归档）／
  pytest 收集计数（N73 新增断言——N70 テスト行漂移漏网的再発防止＝N72 移交⑥）。
"""
import io
import json
import os
import re as _re0
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from backend.kundoku_rules import (SHINJITAI_MAP, MERGE_WORDS, E_KANA_TO_KANJI,  # noqa: E402
                                   F_KANA_TO_KANJI, G_KANA_TO_KANJI, H_KANA_TO_KANJI,
                                   I_KANA_TO_KANJI, J_KANA_TO_KANJI, K_KANA_TO_KANJI,
                                   L_KANA_TO_KANJI, M_KANA_TO_KANJI,
                                   N_KANA_TO_KANJI, O_KANA_TO_KANJI,
                                   Q_KANA_TO_KANJI, R_KANA_TO_KANJI, S_KANA_TO_KANJI,
                                   T_KANA_TO_KANJI, U_KANA_TO_KANJI, V_KANA_TO_KANJI,
                                   GUARD_FOLLOWUP_RULES)

print("SHINJITAI_MAP:", len(SHINJITAI_MAP), "对")
print("MERGE_WORDS:", len(MERGE_WORDS), "条")
print("Rule E/F/G/H/I/J 假名→汉字:", len(E_KANA_TO_KANJI), "/", len(F_KANA_TO_KANJI), "/",
      len(G_KANA_TO_KANJI), "/", len(H_KANA_TO_KANJI), "/", len(I_KANA_TO_KANJI), "/",
      len(J_KANA_TO_KANJI))
print("Rule K 假名→汉字:", len(K_KANA_TO_KANJI), "条")
print("Rule L 假名→汉字:", len(L_KANA_TO_KANJI), "条")
print("Rule M 假名→汉字:", len(M_KANA_TO_KANJI), "条")
print("Rule N 假名→汉字:", len(N_KANA_TO_KANJI), "条")
print("Rule O 假名→汉字:", len(O_KANA_TO_KANJI), "条")
print("Rule Q 假名→汉字:", len(Q_KANA_TO_KANJI), "条")
print("Rule R 假名→汉字:", len(R_KANA_TO_KANJI), "条")
print("Rule S 假名→汉字:", len(S_KANA_TO_KANJI), "条")
print("Rule T 假名→汉字:", len(T_KANA_TO_KANJI), "条")
print("Rule U 假名→汉字:", len(U_KANA_TO_KANJI), "条")
print("Rule V 假名→汉字:", len(V_KANA_TO_KANJI), "条")
s = json.load(io.open(os.path.join(ROOT, "eval/night122_results_4000.json"), encoding="utf-8"))
sm = s["summary"]
print("night122(golden_4000): total=%s n=%s exact=%s avgDist=%s errors=%s"
      % (s.get("total"), sm["n"], sm["exact"], sm["avg_edit_distance"], sm["errors"]))
# N188 新增：MERGE_WORDS に「年年」を収録した後の現行口径（tools/night188_eval.py post の归档・ローカル保持）。
# night122 の数値は N119/N122 の歴史記述としてそのまま残る（上の s/sm は変更しない）。
s188 = json.load(io.open(os.path.join(ROOT, "eval/night188_results_4000.json"), encoding="utf-8"))
sm188 = s188["summary"]
print("night188(golden_4000): total=%s n=%s exact=%s avgDist=%s errors=%s sum=%s"
      % (s188.get("total"), sm188["n"], sm188["exact"], sm188["avg_edit_distance"], sm188["errors"],
         sm188["sum_edit_distance"]))
s188b = json.load(io.open(os.path.join(ROOT, "eval/night188_results_8165.json"), encoding="utf-8"))
sm188b = s188b["summary"]
print("night188(golden_8165): total=%s n=%s exact=%s avgDist=%s errors=%s sum=%s"
      % (s188b.get("total"), sm188b["n"], sm188b["exact"], sm188b["avg_edit_distance"], sm188b["errors"],
         sm188b["sum_edit_distance"]))
g = json.load(io.open(os.path.join(ROOT, "eval/golden_4000_stats.json"), encoding="utf-8"))
print("golden_4000: total=%s uniq_hakubun=%s" % (g["total"], g["uniq_hakubun"]))
g7 = json.load(io.open(os.path.join(ROOT, "eval/golden_7908_stats.json"), encoding="utf-8"))
print("golden_7908: total=%s uniq_hakubun=%s（已入库；默认评测口径仍 golden_4000）"
      % (g7["total"], g7["uniq_hakubun"]))
gt = io.open(os.path.join(ROOT, "eval/ocr_gt_100.tsv"), encoding="utf-8").read().splitlines()
print("ocr_gt_100.tsv: %d 行（GT %d 行＋表头 1 行）" % (len(gt), len(gt) - 1))
o = json.load(io.open(os.path.join(ROOT, "eval/night50_order_rate.json"), encoding="utf-8"))
b = o["baseline"]
print("割注右先率基线: off=%.2f%% on=%.2f%% strict=%.1f%%"
      % (b["off"]["rate"], b["on"]["rate"], b["strict"]["rate"]))

# ---------------------------------------------------------------------------
# N68b：README 比对段——上面打印的每个值逐项 grep README.md，断言在位。
# 只读；任一项不在位 → 打印 FAIL 井 exit 1（不再只是打印数值了事）。
import re as _re


# N107 新增：guard 変体字拡張断言（項 4 実施夜・N106 §2.1/§3 設計の実施——guard tuple 2 处のみ）
_L_GATAME = [e for e in L_KANA_TO_KANJI if e[0] == "がため"][0]
_M_GOTOKU = [e for e in M_KANA_TO_KANJI if e[0] == "何のごとく"][0]
_GUARD_NEEDLE = ("N107 で guard 変体字拡張（Rule L がため guard %s・Rule M 何のごとく guard %s・規則数不変）"
                 % ("/".join(_L_GATAME[2]), "/".join(_M_GOTOKU[2])))
# README records U+7232 as a literal escape so the document contains no real glyph.
_GUARD_NEEDLE = _GUARD_NEEDLE.replace(chr(0x7232), r"\u7232")

# N111 新增：守り字後继字機構断言（実施夜・N106 §1 設計の実装——1 entry 4 元組）
_GUARD_FOLLOWUP = GUARD_FOLLOWUP_RULES[0]
_FOLLOWMAP_NEEDLE = ("N111 で守り字後继字機構を収録（%s guard %s・follow_map %d 字・"
                     "default %s・链尾追加）"
                     % (_GUARD_FOLLOWUP[0], "/".join(_GUARD_FOLLOWUP[1]),
                        len(_GUARD_FOLLOWUP[2]), _GUARD_FOLLOWUP[3]))

# N119 新增：Rule V 収録断言（実施夜・項 7 収録線破线拍板・N107/N111 同款の実施伴随
# 检查——新基线事実＝3 行 d 值 11/50/76 は night119 归档から実測取得）
_V_ROWS = {r["id"]: r["edit_distance"] for r in s["results"]
           if r["id"] in ("enjaku-3", "shiwaonore-2", "shika-1")}
_V_NEEDLE = ("N119 で Rule V（嗟や→嗟乎・guard 嗟）を収録（3 行改写・変差 0・d "
             "%d/%d/%d＝enjaku-3/shiwaonore-2/shika-1）"
             % (_V_ROWS["enjaku-3"], _V_ROWS["shiwaonore-2"], _V_ROWS["shika-1"]))

# N122 新增：毋系 follow entry 収録断言（実施夜・N121 §3.4 選肢①破線実施拍板・
# N107/N111/N119 同款の実施伴随检查——新基线事実＝4 行 d 値 13/31/31/11 は归档実測取得
# （ichijicho-1/shindoku-1/daigaku06-1 は night122_results_4000.json・rongo1125-1 は
# 4000 外＝night122_results_8165.json から・両归档とも読み専用））
_MU_ROWS_4000 = {r["id"]: r["edit_distance"] for r in s["results"]
                 if r["id"] in ("ichijicho-1", "shindoku-1", "daigaku06-1")}
_MU_S8165 = json.load(io.open(os.path.join(ROOT, "eval/night122_results_8165.json"),
                              encoding="utf-8"))
_MU_D_RONGO = next(r["edit_distance"] for r in _MU_S8165["results"]
                   if r["id"] == "rongo1125-1")
_MU_NEEDLE = ("N122 で毋系 follow entry（ことなき guard 毋・follow_map 1 字・"
              "default こと毋き）を収録（4 行改写・変差 0・d %d/%d/%d/%d＝"
              "ichijicho-1/rongo1125-1/shindoku-1/daigaku06-1）"
              % (_MU_ROWS_4000["ichijicho-1"], _MU_D_RONGO,
                 _MU_ROWS_4000["shindoku-1"], _MU_ROWS_4000["daigaku06-1"]))

# N188 新增：MERGE_WORDS「年年」収録断言（N107/N111/N119/N122 同款の実施伴随检查——
# 改写 4 行の d 値は night188_results_4000.json から実測取得）
_N188_ROWS = {r["id"]: r["edit_distance"] for r in s188["results"]
              if r["id"] in ("toushisen033-8", "toushisen042-3", "toushisen043-10", "toushisen202-3")}
assert len(_N188_ROWS) == 4, sorted(_N188_ROWS)
_N188_NEEDLE = ("N188 で「年年」を収録（4 行改写・変差 0・d %d/%d/%d/%d＝toushisen033-8/toushisen042-3/"
                "toushisen043-10/toushisen202-3"
                % (_N188_ROWS["toushisen033-8"], _N188_ROWS["toushisen042-3"],
                   _N188_ROWS["toushisen043-10"], _N188_ROWS["toushisen202-3"]))

cer = json.load(io.open(os.path.join(ROOT, "eval/night68_gt_cer.json"), encoding="utf-8"))
README = io.open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
# N180: 技術詳細は docs/TECHNICAL.md へ移したため両方を照合対象にする
_tech = os.path.join(ROOT, "docs/TECHNICAL.md")
if os.path.exists(_tech):
    README += io.open(_tech, encoding="utf-8").read()

def _flat(s):
    return _re.sub(r"\s+", "", s)

_flat_readme = _flat(README)

CHECKS = [
    ("SHINJITAI 組数", "**%d 組**" % len(SHINJITAI_MAP)),
    ("MERGE_WORDS 語数", "**%d 語**" % len(MERGE_WORDS)),
    ("night111 golden_4000 avgDist", "**%.3f**" % sm["avg_edit_distance"]),  # 13.455（README 3 档小数惯例）
    ("night111 golden_4000 exact", "**%d/4000**" % sm["exact"]),
    ("golden_4000 組数", "**%d 組**" % g["total"]),
    ("golden_4000 ユニーク", str(g["uniq_hakubun"])),
    ("golden_7908 組数", "**%d 組**" % g7["total"]),
    ("OCR GT 行数", "**%d 行**" % (len(gt) - 1)),
    ("OCR CER raw", "**%s**" % round(cer["overall_cer_micro"], 4)),
    ("OCR CER norm", "**%s**" % round(cer["overall_cer_norm_micro"], 4)),
    ("右先率 off/on", "%0.2f%% / %0.2f%%" % (b["off"]["rate"], b["on"]["rate"])),
    ("右先率 严格層対数", "%d 対" % b["strict"]["n"]),
    ("Rule J 語数", "**%d 語**" % len(J_KANA_TO_KANJI)),
    ("Rule K 語数", "**%d 語**" % len(K_KANA_TO_KANJI)),
    ("Rule L 語数", "**%d 語**" % len(L_KANA_TO_KANJI)),
    ("Rule M 語数", "**%d 語**" % len(M_KANA_TO_KANJI)),
    ("Rule N 語数", "**%d 語**" % len(N_KANA_TO_KANJI)),
    ("Rule O 語数", "**%d 語**" % len(O_KANA_TO_KANJI)),
    ("Rule Q 語数", "**%d 語**" % len(Q_KANA_TO_KANJI)),
    ("Rule R 語数", "**%d 語**" % len(R_KANA_TO_KANJI)),
    ("Rule S 語数", "**%d 語**" % len(S_KANA_TO_KANJI)),
    ("Rule T 語数", "**%d 語**" % len(T_KANA_TO_KANJI)),
    ("Rule U 語数", "**%d 語**" % len(U_KANA_TO_KANJI)),
    ("N107 guard 変体字拡張", _GUARD_NEEDLE),
    ("N111 守り字後继字機構", _FOLLOWMAP_NEEDLE),
    ("N119 Rule V 収録", _V_NEEDLE),
    ("N122 毋系 follow entry", _MU_NEEDLE),
    ("N188 MERGE_WORDS 年年 収録", _N188_NEEDLE),
    ("night188 golden_4000 avgDist", "**%.3f**" % sm188["avg_edit_distance"]),
    ("night188 golden_4000 exact", "**%d/4000**" % sm188["exact"]),
    ("night188 golden_8165 avgDist", "**%.3f**" % sm188b["avg_edit_distance"]),
    ("night188 golden_8165 exact", "**%d/8165**" % sm188b["exact"]),
]

# N73 新增：テスト行の pytest 計数断言（N72 移交⑥；--collect-only で実行せず数える）
fails = []
_py = subprocess.run([sys.executable, "-m", "pytest", "tests", "--collect-only", "-q"],
                     capture_output=True, text=True, cwd=ROOT, timeout=300)
_m = _re0.search(r"(\d+) tests? collected", _py.stdout or "")
if not _m:
    print("README 比对 %-22s FAIL（pytest --collect-only 失敗）" % "pytest 計数")
    fails.append("pytest 計数")
else:
    n_tests = int(_m.group(1))
    print("pytest --collect-only: %d tests" % n_tests)
    CHECKS.append(("テスト行 pytest 計数", "**%d passed**" % n_tests))

for name, needle in CHECKS:
    ok = _flat(needle) in _flat_readme
    print("README 比对 %-22s %s（期望含 %r）" % (name, "OK" if ok else "FAIL", needle))
    if not ok:
        fails.append(name)
print("README 比对: %d/%d 对上" % (len(CHECKS) - len(fails), len(CHECKS)))
if fails:
    print("README 漂移项: %s" % ", ".join(fails))
    sys.exit(1)
