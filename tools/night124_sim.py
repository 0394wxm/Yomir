# -*- coding: utf-8 -*-
"""night124_sim.py — Night 124 在庫夜：item 8 per-guard combo（b1 こと勿く＋b2 こと毋く）現状重测＋
已実施行 master 現値確認（sim 層・backend 一字不动）。

night121_sim.py 方法论克隆（ファイル名 token を night124 に交換・基线を night119 から
night122 归档に切替・毋系 N122 実施済みに伴う census 変更・現値確認 gate 新設・
毋系/捆綁候补と follow 探索の削除＝実施済み）：
  ① TestClient 完整链で 8165 全行 true run（/api/kundoku・db.save_kundoku モックのみ）。
  ② vs night122_results_8165.json 全行 byte-identical gate（4 鍵比較・diff 0 期待）。
  ③ 基线再計算＝禁抄旧数（8165 13.453/30/0/sum 109843・4000 13.453/24/0/sum 53813）。
  ④ 词库 gate（night102_sim S3 同式：core_old 209＋extra 291＋extra2 1031=1531）。
  ⑤ census（N122 実施後）：got 残 ことなき 0 行・ことなく 残 5 行（毋1勿4）・勿かれ 42・
     莫かれ 88（post-N111 口径維持）・got 毋 14（10+4）。
  ⑥ 現値確認 17 行 gate（night122 归档実測取得・byte-identical gate と独立の転記誤り検出）：
     項 7 3 行（enjaku-3 11・shiwaonore-2 50・shika-1 76）・項 9 2 行（rikutou59-2 155・
     soji07-6 23）・毋系 4 行（ichijicho-1 13・rongo1125-1 31・shindoku-1 31・daigaku06-1 11）・
     判错 3 行（rongo1442-1 54・tonan-1 28・utsuryo03-7 63＝機構外・不入捆綁数学＝N113 §2(d)）・
     combo 5 行（p-haigun-1 58・toushisen080-8 12・rikutou04-2 45・rikutou21-2 122・
     koshi19_01-8 22）。
  ⑦ 零触碰链延長：combo 5 行 got は night111↔night119↔night122 三归档＋live で byte 同一
     ＋毋系 4 行は night119→night122 で d 15/33/32/12→13/31/31/11 変化（N122 実施の証拠）。
  ⑧ 候补測定（N113 run() 同式・guard 語义 any(g in hb) エンジン同型）3 本：
     b1 こと勿く（guard 勿）／b2 こと毋く（guard 毋）／combo（b1+b2）。
  ⑨ drift 对照＝N121 記録（REPORT_NIGHT121 §2(b)・eval/night121_sim.json）と全項比較
     ——drift は報数して継続（不停夜）・verdict には drift==0 を含める。
注意（継承坑位）：lev は纯 Python 回退（.night72_deps 無し＝归档同一算法）・
JSON dump に set/tuple 键禁（键先转 str）・CJK 出力は utf-8 落盘で読む・console は exit code 判定・
gate 報文は eager 評価＝%s 数を実引数と一致させる（N121 坑位 1）。
出力 eval/night124_sim.json + night124_sim.txt（归档は書かない・assert-only）。
用法: python -I tools/night124_sim.py
"""
import collections
import json
import os
import re
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, ".night72_deps"))
EV = os.path.join(ROOT, "eval")

BASE = {"avg8165": 13.453, "exact8165": 30, "sum8165": 109843,
        "avg4000": 13.453, "exact4000": 24, "errors": 0}

# N121 記録値（REPORT_NIGHT121 §2(b) per_row・eval/night121_sim.json b_per_guard
# ＝drift 对照の「旧数」（N121 時点で N113 記録と drift 0 実証済み）。
# 基线は night119→night122 へ交代済み（毋系 4 行は N122 で実施＝combo 5 行とは無関係）。
OLD_B1 = {"changed": 4, "better": 2, "worse": 0, "same": 8163,
          "changed4000": 1, "better4000": 1, "worse4000": 0,
          "chars8165": -2, "delta8165": -0.0, "delta8165_round6": -0.000245,
          "delta4000": -0.0, "pred_exact8165": 30, "pred_exact4000": 24,
          "fired": ["koshi19_01-8", "rikutou04-2", "rikutou21-2", "toushisen080-8"],
          "per_row": {"rikutou04-2": [45, 44], "toushisen080-8": [12, 11],
                      "rikutou21-2": [122, 122], "koshi19_01-8": [22, 22]}}
OLD_B2 = {"changed": 1, "better": 1, "worse": 0, "same": 8164,
          "changed4000": 1, "better4000": 1, "worse4000": 0,
          "chars8165": -1, "delta8165": -0.0, "delta8165_round6": -0.000122,
          "delta4000": -0.0, "pred_exact8165": 30, "pred_exact4000": 24,
          "fired": ["p-haigun-1"], "per_row": {"p-haigun-1": [58, 57]}}
OLD_COMBO = {"changed": 5, "better": 3, "worse": 0, "same": 8162,
             "changed4000": 2, "better4000": 2, "worse4000": 0,
             "chars8165": -3, "delta8165": -0.0, "delta8165_round6": -0.000367,
             "delta4000": -0.001, "pred_exact8165": 30, "pred_exact4000": 24,
             "fired": ["koshi19_01-8", "p-haigun-1", "rikutou04-2", "rikutou21-2",
                       "toushisen080-8"],
             "per_row": {"p-haigun-1": [58, 57], "toushisen080-8": [12, 11],
                         "rikutou04-2": [45, 44], "rikutou21-2": [122, 122],
                         "koshi19_01-8": [22, 22]},
             "struct": ["koshi19_01-8", "rikutou21-2"], "yukare_rows": 42}

# 現値確認 17 行（night122_results_8165.json から実測取得＝eval/night124_extract_d.txt）
CONFIRM = {"enjaku-3": 11, "shiwaonore-2": 50, "shika-1": 76,
           "rikutou59-2": 155, "soji07-6": 23,
           "ichijicho-1": 13, "rongo1125-1": 31, "shindoku-1": 31, "daigaku06-1": 11,
           "rongo1442-1": 54, "tonan-1": 28, "utsuryo03-7": 63,
           "p-haigun-1": 58, "toushisen080-8": 12, "rikutou04-2": 45,
           "rikutou21-2": 122, "koshi19_01-8": 22}
# 毋系 4 行の N119 归档 d（実施前値）＝N122 実施で変化したことの証拠 gate
MUKEI_D119 = {"ichijicho-1": 15, "rongo1125-1": 33, "shindoku-1": 32, "daigaku06-1": 12}
MUKEI_ROWS = ["daigaku06-1", "ichijicho-1", "rongo1125-1", "shindoku-1"]
MUKEI_FIRED_TEXT = {"ichijicho-1": "こと毋かれ", "rongo1125-1": "こと毋かれ",
                    "shindoku-1": "こと毋き", "daigaku06-1": "こと毋き"}

COMBO_FIRED_EXPECT = ["koshi19_01-8", "p-haigun-1", "rikutou04-2", "rikutou21-2",
                      "toushisen080-8"]

CAND_B1 = {"kana": "ことなく", "repl": "こと勿く", "guard": ("勿",), "longer": (),
           "tag": "per-guard b1 こと勿く（guard 勿・N102 在庫）"}
CAND_B2 = {"kana": "ことなく", "repl": "こと毋く", "guard": ("毋",), "longer": (),
           "tag": "per-guard b2 こと毋く（guard 毋・N102 在庫）"}
COMBO = [CAND_B1, CAND_B2]

lines = []
board = {}


def pr(s=""):
    lines.append(s)
    print(s, flush=True)


def gate(cond, msg):
    if not cond:
        pr("[FAIL] %s → 停下报数" % msg)
        board["verdict"] = "FAIL"
        write_out()
        sys.exit(2)


def write_out():
    try:
        open(os.path.join(EV, "night124_sim.txt"), "w", encoding="utf-8",
             newline="\n").write("\n".join(lines) + "\n")
    except Exception:
        pass


def _lev_pure(a, b):
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


try:
    from Levenshtein import distance as _lev_c
except Exception:  # pragma: no cover
    _lev_c = None


def lev(a, b):
    if _lev_c is not None:
        return _lev_c(a, b)
    return _lev_pure(a, b)


def norm(s):
    return re.sub(r"\s+", "", s or "")


def _apply_count(text, kana, repl, longer):
    longer = sorted(longer, key=len, reverse=True)
    out, i, n, cnt = [], 0, len(kana), 0
    while True:
        j = text.find(kana, i)
        if j < 0:
            out.append(text[i:])
            break
        tail = text[j:]
        hit = next((w for w in longer if tail.startswith(w)), None)
        if hit:
            out.append(text[i:j + len(hit)])
            i = j + len(hit)
        else:
            out.append(text[i:j] + repl)
            i = j + n
            cnt += 1
    return "".join(out), cnt


def run_multi(rows, d0_cache, hb_of, cands):
    """N113 run() 同式の複数候补版（guard 語义 any(g in hb)・逐 cand 連続適用）。"""
    better = worse = same = 0
    changed_entries = 0
    changed_rows = []
    for r in rows:
        rid = r["id"]
        hb = hb_of[rid]
        got0, exp, d0 = d0_cache[rid]
        new = got0
        for c in cands:
            g = c["guard"]
            if g and not any(x in hb for x in g):
                continue
            new, _ = _apply_count(new, c["kana"], c["repl"], c["longer"])
        d1 = d0 if new == got0 else lev(new, exp)
        if new != got0:
            changed_entries += 1
            changed_rows.append({"id": rid, "old_dist": d0, "new_dist": d1,
                                 "old_text": got0, "new_text": new, "expected": exp})
        if d1 < d0:
            better += 1
        elif d1 > d0:
            worse += 1
        else:
            same += 1
    return {"entries": len(rows), "changed_entries": changed_entries,
            "better": better, "worse": worse, "same": same,
            "changed_rows": changed_rows}


def cmp_val(item, field, old, new):
    """drift 報数（gate でない・任務書「drift 0 期待」＝外れたら報数して継続）。"""
    if old != new:
        pr("  [DRIFT] %s.%s: N121 記録 %r → 本夜実測 %r" % (item, field, old, new))
        board.setdefault("drift", []).append({"item": item, "field": field,
                                              "old": old, "new": new})
    else:
        pr("  [OK] %s.%s = %r（N121 一致）" % (item, field, old))


def measure(tag, cands, rows_all, rows4, i4, d0_cache, hb_of, got_live, exp_of,
            sum8b, sum4b):
    res8 = run_multi(rows_all, d0_cache, hb_of, cands)
    res4 = run_multi(rows4, d0_cache, hb_of, cands)
    chg8 = res8["changed_rows"]
    dsum8 = sum(cr["new_dist"] - cr["old_dist"] for cr in chg8)
    dsum4 = sum(cr["new_dist"] - cr["old_dist"] for cr in res4["changed_rows"])
    ids8 = {c["id"] for c in chg8}
    pe8 = (sum(1 for l in rows_all if norm(got_live[l["id"]]) == norm(exp_of[l["id"]])
               and l["id"] not in ids8)
           + sum(1 for c in chg8 if c["new_dist"] == 0))
    ids4 = {c["id"] for c in res4["changed_rows"]}
    pe4 = (sum(1 for l in rows4 if norm(got_live[l["id"]]) == norm(exp_of[l["id"]])
               and l["id"] not in ids4)
           + sum(1 for c in res4["changed_rows"] if c["new_dist"] == 0))
    m = {"tag": tag, "changed": res8["changed_entries"], "better": res8["better"],
         "worse": res8["worse"], "same": res8["same"],
         "changed4000": res4["changed_entries"], "better4000": res4["better"],
         "worse4000": res4["worse"], "chars8165": dsum8,
         "delta8165": round(dsum8 / 8165, 3),
         "delta8165_round6": round(dsum8 / 8165, 6),
         "delta4000": round(dsum4 / 4000, 3),
         "pred_exact8165": pe8, "pred_exact4000": pe4,
         "fired": sorted(c["id"] for c in chg8),
         "pred_sum8165": sum8b + dsum8, "pred_avg8165": round((sum8b + dsum8) / 8165, 3),
         "pred_sum4000": sum4b + dsum4, "pred_avg4000": round((sum4b + dsum4) / 4000, 3)}
    per_row = {c["id"]: [c["old_dist"], c["new_dist"]] for c in chg8}
    fired_in4 = sorted(cid for cid in m["fired"] if cid in i4)
    fired_out4 = sorted(cid for cid in m["fired"] if cid not in i4)
    pr("  [%s] 改写 %d（4000 内 %d）better %d/%d worse %d/%d same %d | "
       "Δ8165 %.6f（%d 字）Δ4000 %.3f | pred_exact %d/%d"
       % (tag, m["changed"], m["changed4000"], m["better"], m["better4000"],
          m["worse"], m["worse4000"], m["same"], m["delta8165_round6"],
          m["chars8165"], m["delta4000"], pe8, pe4))
    pr("  fired %s" % m["fired"])
    pr("  口径分布: 4000 内 %d 行 %s／4000 外 %s" % (len(fired_in4), fired_in4, fired_out4))
    for cr in chg8:
        pr("    %s %d→%d（%s）| got %s"
           % (cr["id"], cr["old_dist"], cr["new_dist"],
              "改善" if cr["new_dist"] < cr["old_dist"] else
              ("same" if cr["new_dist"] == cr["old_dist"] else "変差"),
              cr["old_text"][:60]))
    pr("  pred golden: 4000 %.3f（sum %d→%d）・8165 %.3f（sum %d→%d）"
       % (m["pred_avg4000"], sum4b, m["pred_sum4000"],
          m["pred_avg8165"], sum8b, m["pred_sum8165"]))
    return m, per_row, chg8, fired_in4, fired_out4


def idem_bad(rows, hb_of, got_live, cands):
    bad = 0
    for l in rows:
        rid = l["id"]
        hb = hb_of[rid]
        new = norm(got_live[rid])
        for c in cands:
            g = c["guard"]
            if g and not any(x in hb for x in g):
                continue
            new, _ = _apply_count(new, c["kana"], c["repl"], c["longer"])
        twice = new
        for c in cands:
            g = c["guard"]
            if g and not any(x in hb for x in g):
                continue
            twice, _ = _apply_count(twice, c["kana"], c["repl"], c["longer"])
        if twice != new:
            bad += 1
    return bad


def main():
    t_start = time.time()
    board.update({"script": "tools/night124_sim.py", "night": 124,
                  "mode": "在庫夜：item 8 per-guard combo 現状重测＋已実施行 master 現値確認（sim 層・backend 零改動・night121 方法论）",
                  "candidates": [{"tag": c["tag"], "kana": c["kana"], "repl": c["repl"],
                                  "guard": list(c["guard"])} for c in COMBO],
                  "lev_impl": "Levenshtein C" if _lev_c is not None else "pure Python",
                  "verdict": None})

    golden8 = json.load(open(os.path.join(EV, "golden_8165.json"), encoding="utf-8"))
    golden4 = json.load(open(os.path.join(EV, "golden_4000.json"), encoding="utf-8"))
    base8 = json.load(open(os.path.join(EV, "night122_results_8165.json"),
                           encoding="utf-8"))
    base4 = json.load(open(os.path.join(EV, "night122_results_4000.json"),
                           encoding="utf-8"))
    gate(len(golden8) == 8165 and len(base8["results"]) == 8165, "8165 行数異常")
    gate(len(golden4) == 4000 and len(base4["results"]) == 4000, "4000 行数異常")
    gate([g["id"] for g in golden8] == [b["id"] for b in base8["results"]],
         "golden8 と night122 归档行序不一致")
    gate([g["id"] for g in golden4] == [b["id"] for b in base4["results"]],
         "golden4 と night122 归档行序不一致")
    i8 = {g["id"] for g in golden8}
    gate(all(g["id"] in i8 for g in golden4), "golden4 ⊄ golden8（口径包含崩れ）")
    d8 = {g["id"]: g for g in golden8}
    gate(all(d8[b["id"]]["hakubun"] == b["hakubun"] and
             d8[b["id"]]["expected_kakikudashi"] == b["expected_kakikudashi"]
             for b in base8["results"]), "golden8 と归档の白文/expected 不一致")
    s8 = base8["summary"]
    s4 = base4["summary"]
    gate(s8.get("avg_edit_distance") == BASE["avg8165"] and s8.get("exact") == BASE["exact8165"]
         and s8.get("errors") == BASE["errors"]
         and s8.get("sum_edit_distance", s8.get("sum")) == BASE["sum8165"]
         and s4.get("avg_edit_distance") == BASE["avg4000"] and s4.get("exact") == BASE["exact4000"]
         and s4.get("errors") == BASE["errors"],
         "night122 归档 summary 自报值異常: %s / %s" % (s8, s4))
    pr("== G0 归档前提 PASS（8165/4000 行序・包含・白文/expected 一致・summary 自报 "
       "13.453/30/0/sum 109843・13.453/24/0/sum 53813）==")

    # ---- ① TestClient 完整链 true run（8165 全行） ----
    pr("")
    pr("== ① TestClient 全链 true run 8165 行（/api/kundoku・db モック）==")
    from fastapi.testclient import TestClient
    from backend.main import app
    import backend.db as dbmod

    live = []
    t0 = time.time()
    with TestClient(app) as client:
        real = dbmod.save_kundoku
        dbmod.save_kundoku = lambda *a, **k: 1
        try:
            for i, g in enumerate(golden8, 1):
                r = client.post("/api/kundoku", json={"text": g["hakubun"]})
                if r.status_code != 200:
                    live.append({"id": g["id"], "hakubun": g["hakubun"],
                                 "expected_kakikudashi": g["expected_kakikudashi"],
                                 "udkundoku_kakikudashi": None, "edit_distance": None,
                                 "exact_match": False, "error": repr(r.text)[:200]})
                    continue
                got = r.json().get("kakikudashi", "")
                a, b = norm(got), norm(g["expected_kakikudashi"])
                live.append({"id": g["id"], "hakubun": g["hakubun"],
                             "expected_kakikudashi": g["expected_kakikudashi"],
                             "udkundoku_kakikudashi": got,
                             "edit_distance": lev(a, b), "exact_match": a == b})
                if i % 1000 == 0:
                    pr("  ... %d/%d 済 %.0fs" % (i, len(golden8), time.time() - t0))
        finally:
            dbmod.save_kundoku = real

    # ---- ② vs night122 归档全行 byte-identical gate（4 鍵） ----
    pr("")
    pr("== ② vs night122_results_8165.json 全行 byte-identical gate ==")
    keys = ("id", "udkundoku_kakikudashi", "edit_distance", "exact_match")
    diffs = [l["id"] for l, b in zip(live, base8["results"])
             if {k: l.get(k) for k in keys} != {k: b.get(k) for k in keys}]
    gate(len(diffs) == 0, "diff %d 行（管道 drift・%s）" % (len(diffs), diffs[:8]))
    pr("  diff 0 行＝8165 全行 byte-identical（管道現状＝night122 归档・実測成立）")
    board["byte_identical_vs_night122"] = True

    # ---- ③ 基线再計算（禁抄旧数） ----
    ok8 = [l for l in live if l["edit_distance"] is not None]
    gate(len(ok8) == 8165, "error %d 行 != 0" % (8165 - len(ok8)))
    sum8 = sum(l["edit_distance"] for l in ok8)
    avg8 = round(sum8 / 8165, 3)
    exact8 = sum(1 for l in ok8 if l["exact_match"])
    gate(avg8 == BASE["avg8165"] and exact8 == BASE["exact8165"] and sum8 == BASE["sum8165"],
         "基线再計算 %s/%s/%s != 13.453/30/109843" % (avg8, exact8, sum8))
    i4 = {g["id"] for g in golden4}
    ok4 = [l for l in ok8 if l["id"] in i4]
    gate(len(ok4) == 4000, "4000 部分集合行数 %d != 4000" % len(ok4))
    sum4 = sum(l["edit_distance"] for l in ok4)
    avg4 = round(sum4 / 4000, 3)
    exact4 = sum(1 for l in ok4 if l["exact_match"])
    gate(avg4 == BASE["avg4000"] and exact4 == BASE["exact4000"],
         "基线 4000 再計算 %s/%s != 13.453/24" % (avg4, exact4))
    pr("  8165: avg %.3f / exact %d / sum %d・4000: avg %.3f / exact %d / sum %d（禁抄旧数 実測成立）"
       % (avg8, exact8, sum8, avg4, exact4, sum4))
    board["baseline"] = {"avg8165": avg8, "exact8165": exact8, "sum8165": sum8,
                         "avg4000": avg4, "exact4000": exact4, "sum4000": sum4}

    # ---- ④ 词库 gate（night102_sim S3 同式） ----
    pr("")
    pr("== ④ 词库 import 実証（不動確認・night102_sim S3 同式）==")
    import backend.glossary_lexicon as gl
    import backend.glossary_lexicon_extra as gle
    import backend.glossary_lexicon_extra2 as gle2
    core_n = len(gl.GLOSSARY_LEXICON)
    old_n = getattr(gl, "_OLD_SIZE", None)
    extra_n = len(gle.as_dicts())
    ex2_n = len(gle2.LEXICON_EXTRA2)
    ordered_n = len(gle2._ORDERED_ALL)
    lex = {"core": core_n, "core_old_size": old_n, "extra": extra_n,
           "extra2": ex2_n, "ordered_all": ordered_n}
    pr("  %s → 209+291+1031=%s" % (lex, ordered_n))
    gate(old_n == 209 and core_n == 500 and extra_n == 291 and ex2_n == 1031
         and ordered_n == 1531, "词库実測 != 209+291+1031=1531: " + str(lex))
    board["lexicon"] = lex

    # ---- d0_cache（live got）＋hb/exp ----
    got_live = {l["id"]: l["udkundoku_kakikudashi"] for l in ok8}
    exp_of = {l["id"]: l["expected_kakikudashi"] for l in ok8}
    hb_of = {l["id"]: (l["hakubun"] or "") for l in ok8}
    d0_cache = {l["id"]: (norm(l["udkundoku_kakikudashi"]),
                          norm(l["expected_kakikudashi"]), l["edit_distance"])
                for l in ok8}

    # ---- ⑤ census（N122 実施後） ----
    pr("")
    pr("== ⑤ census（N122 毋系実施後・残量・guard 構成・保全 gate）==")
    kotonaki_rows = sorted(l["id"] for l in ok8 if "ことなき" in norm(got_live[l["id"]]))
    kotonaku_rows = sorted(l["id"] for l in ok8 if "ことなく" in norm(got_live[l["id"]]))
    pr("  got 残 ことなき %d 行 %s（N122 実施で 0＝毋系 4 行は こと毋かれ/こと毋き へ変換済み）"
       % (len(kotonaki_rows), kotonaki_rows))
    pr("  got 残 ことなく %d 行 %s" % (len(kotonaku_rows), kotonaku_rows))
    gate(kotonaki_rows == [], "got 残 ことなき 行集合 != 0 行（N122 実施後）: " + str(kotonaki_rows))
    gate(kotonaku_rows == COMBO_FIRED_EXPECT,
         "got 残 ことなく 行集合 %s != item 8 残 5 行" % kotonaku_rows)
    comps = {rid: ("勿" if "勿" in hb_of[rid] else "") + ("毋" if "毋" in hb_of[rid] else "")
             for rid in kotonaku_rows}
    pr("  ことなく 残 5 行の白文守り字構成 %s（N102 記録 毋1勿4）" % comps)
    gate(sorted(r for r, c in comps.items() if "毋" in c) == ["p-haigun-1"]
         and sorted(r for r, c in comps.items() if "勿" in c)
         == ["koshi19_01-8", "rikutou04-2", "rikutou21-2", "toushisen080-8"],
         "ことなく 残行の守り字構成が N102 記録（毋1勿4）と不一致")
    yukare = sum(1 for l in ok8 if "勿かれ" in norm(got_live[l["id"]]))
    mokare = sum(1 for l in ok8 if "莫かれ" in norm(got_live[l["id"]]))
    got_mu = sum(1 for l in ok8 if "毋" in norm(got_live[l["id"]]))
    exp_mukare = sum(1 for l in ok8 if "毋かれ" in norm(exp_of[l["id"]]))
    exp_muki = sum(1 for l in ok8 if "毋き" in norm(exp_of[l["id"]]))
    exp_mu = sum(1 for l in ok8 if "毋" in norm(exp_of[l["id"]]))
    hb_mu = sum(1 for l in ok8 if "毋" in hb_of[l["id"]])
    pr("  保全 gate: 勿かれ %d 行（N109/N113/N121 記録 42）・莫かれ %d 行（post-N111 口径 88）"
       % (yukare, mokare))
    gate(yukare == 42, "勿かれ %d != 42" % yukare)
    gate(mokare == 88, "莫かれ %d != 88" % mokare)
    pr("  毋 census: got 毋 %d 行（night119 口径 10＋N122 実施 4＝14）・exp 毋 %d・hb 毋 %d・"
       "exp 毋かれ %d・exp 毋き %d" % (got_mu, exp_mu, hb_mu, exp_mukare, exp_muki))
    gate(got_mu == 14, "got 毋 %d != 14（10+4）" % got_mu)
    gate(exp_mu == 15, "exp 毋 %d != 15" % exp_mu)
    gate(hb_mu == 16, "hb 毋 %d != 16" % hb_mu)
    gate(exp_mukare == 9, "exp 毋かれ %d != 9" % exp_mukare)
    gate(exp_muki == 2, "exp 毋き %d != 2" % exp_muki)
    census = {"got_ことなき": len(kotonaki_rows), "got_ことなく": len(kotonaku_rows),
              "got_毋": got_mu, "exp_毋": exp_mu, "hb_毋": hb_mu,
              "exp_毋かれ": exp_mukare, "exp_毋き": exp_muki,
              "勿かれ": yukare, "莫かれ": mokare}
    board["census"] = census

    # ---- ⑥ 現値確認 17 行 gate（転記誤り検出＝byte-identical gate と独立） ----
    pr("")
    pr("== ⑥ 現値確認 17 行（night122 归档実測値との gate・N113 §2(d) 判错 3 行含む）==")
    conf = {}
    for rid in sorted(CONFIRM):
        exp_d = CONFIRM[rid]
        d0 = d0_cache[rid][2]
        conf[rid] = d0
        cmp_val("confirm." + rid, "d", exp_d, d0)
        gate(d0 == exp_d, "現値確認 %s: d=%s != 期待 %s" % (rid, str(d0), str(exp_d)))
    board["confirm_rows"] = conf
    pr("  判错 3 行＝機構外・文法構造差・本夜无行动・不入捆綁数学（N113 §2(d)・(a) 値維持）")

    # ---- ⑦ 零触碰链延長＋毋系実施証拠 ----
    pr("")
    pr("== ⑦ 零触碰链延長（combo 5 行 got の三归档＋live byte 同一）＋毋系実施証拠 ==")
    arch = {}
    for tag, fn in (("night111", "night111_results_8165.json"),
                    ("night119", "night119_results_8165.json"),
                    ("night122", "night122_results_8165.json")):
        doc = json.load(open(os.path.join(EV, fn), encoding="utf-8"))
        arch[tag] = {b["id"]: b for b in doc["results"]}
    touch = []
    for rid in COMBO_FIRED_EXPECT:
        live_g = norm(got_live[rid])
        for tag in ("night111", "night119", "night122"):
            if norm(arch[tag][rid]["udkundoku_kakikudashi"]) != live_g:
                touch.append(rid + "@" + tag)
    gate(len(touch) == 0, "在庫行（combo 5 行）が触れた archive: %s" % touch)
    pr("  combo 5 行とも night111↔night119↔night122↔live byte 同一"
       "（N111 以後の全夜で item 8 在庫行零触碰・継続実証）")
    board["zero_touch_combo5"] = True
    d119_mu = {rid: arch["night119"][rid]["edit_distance"] for rid in MUKEI_ROWS}
    d122_mu = {rid: arch["night122"][rid]["edit_distance"] for rid in MUKEI_ROWS}
    cmp_val("mukei.d_night119", "dict", MUKEI_D119, d119_mu)
    cmp_val("mukei.d_night122_live", "dict", {rid: CONFIRM[rid] for rid in MUKEI_ROWS},
            d122_mu)
    textbad = [rid for rid in MUKEI_ROWS
               if MUKEI_FIRED_TEXT[rid] not in norm(got_live[rid])]
    gate(len(textbad) == 0, "毋系変体文本不成立: %s" % textbad)
    gate(d119_mu == MUKEI_D119, "night119 毋系 d 値 != N121 記録実施前値: " + str(d119_mu))
    pr("  毋系 4 行＝night119 15/33/32/12 → night122/live 13/31/31/11＋変体文本（吾→こと毋かれ・"
       "自→こと毋き）実在＝N122 follow entry 実施の証拠")
    board["mukei_impl_evidence"] = {"d_night119": d119_mu, "d_live": d122_mu,
                                    "text": MUKEI_FIRED_TEXT}

    # ---- ⑧ 候补測定（N113 run() 同式・3 本） ----
    pr("")
    pr("== ⑧ 候补測定（b1/b2/combo・N113 run() 同式）==")
    rows4 = [l for l in ok8 if l["id"] in i4]
    m1, pr1, c1, f1i, f1o = measure("b1 こと勿く", [CAND_B1], ok8, rows4, i4,
                                    d0_cache, hb_of, got_live, exp_of, sum8, sum4)
    m2, pr2, c2, f2i, f2o = measure("b2 こと毋く", [CAND_B2], ok8, rows4, i4,
                                    d0_cache, hb_of, got_live, exp_of, sum8, sum4)
    mc, prc, cc, fci, fco = measure("combo", COMBO, ok8, rows4, i4,
                                    d0_cache, hb_of, got_live, exp_of, sum8, sum4)
    # 構造 gate（発火集合・構造行）
    gate(sorted(set(m1["fired"]) | set(m2["fired"])) == mc["fired"],
         "b1∪b2 != combo 発火集合")
    struct_rows = sorted(rid for rid, d in prc.items() if d[0] == d[1])
    cmp_val("combo.struct", "rows", OLD_COMBO["struct"], struct_rows)
    pr("  構造 gate：発火集合（b1∪b2=combo）PASS・構造行 %s＝発火するが d±0" % struct_rows)
    board["measure"] = {"b1": m1, "b2": m2, "combo": mc}
    board["per_row"] = {"b1": pr1, "b2": pr2, "combo": prc}
    board["fired_in_4000"] = {"b1": f1i, "b2": f2i, "combo": fci}
    board["fired_out_4000"] = {"b1": f1o, "b2": f2o, "combo": fco}
    board["changed_rows"] = {"combo": [{"id": c["id"], "old_dist": c["old_dist"],
                                        "new_dist": c["new_dist"], "got": c["old_text"],
                                        "new": c["new_text"], "exp": c["expected"]}
                                       for c in cc]}

    # ---- 幂等 ----
    pr("")
    pr("== 幂等（b1/b2/combo・N113 H6 同款）==")
    for tag, cands in (("b1", [CAND_B1]), ("b2", [CAND_B2]), ("combo", COMBO)):
        bad = idem_bad(ok8, hb_of, got_live, cands)
        gate(bad == 0, "幂等 bad %d != 0（%s）" % (bad, tag))
        pr("  %s 幂等 bad %d" % (tag, bad))

    # ---- ⑨ drift 对照（N121 記録・報数制） ----
    pr("")
    pr("== ⑨ drift 对照（N121 記録 b1/b2/combo・報数制＝不停夜）==")
    dkeys = ("changed", "better", "worse", "same", "changed4000", "better4000",
             "worse4000", "chars8165", "delta8165", "delta8165_round6", "delta4000",
             "pred_exact8165", "pred_exact4000", "fired")
    for tag, old, m, ppr in (("b1", OLD_B1, m1, pr1), ("b2", OLD_B2, m2, pr2),
                             ("combo", OLD_COMBO, mc, prc)):
        for k in dkeys:
            cmp_val(tag, k, old.get(k), m.get(k))
        cmp_val(tag + ".per_row", "old/new", old["per_row"], ppr)
    if "yukare_rows" in OLD_COMBO:
        cmp_val("combo.yukare_rows", "count", OLD_COMBO["yukare_rows"], yukare)
    drift = board.get("drift", [])
    pr("  drift %d 項（0 なら N121 記録どおり＝重测一致）" % len(drift))
    board["drift_count"] = len(drift)

    # ---- 判定 ----
    pr("")
    pr("== 判定 ==")
    guard_miss_i8 = [r for r in kotonaku_rows if not comps[r]]
    gate(len(guard_miss_i8) == 0, "item 8 guard miss（ことなく ∧ 白文無 勿/毋）: " + str(guard_miss_i8))
    design_ok = (len(diffs) == 0 and mc["worse"] == 0 and mc["better"] == 3
                 and mc["fired"] == COMBO_FIRED_EXPECT
                 and len(guard_miss_i8) == 0
                 and yukare == 42 and mokare == 88 and len(kotonaki_rows) == 0
                 and len(drift) == 0)
    pr("  byte-identical vs night122 ✓・combo 3 改善 0 変差・発火 5 行・guard 構成 毋1勿4・"
       "保全 gate（勿かれ 42/莫かれ 88）・ことなき残 0・drift 0 → %s"
       % ("PASS" if design_ok else "FAIL"))
    board["design_ok"] = design_ok
    board["elapsed_sec"] = round(time.time() - t_start)
    board["verdict"] = "PASS" if design_ok else "FAIL"
    json.dump(board, open(os.path.join(EV, "night124_sim.json"), "w",
                          encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    open(os.path.join(EV, "night124_sim.txt"), "w", encoding="utf-8", newline="\n").write(
        "\n".join(lines) + "\n")
    pr("")
    pr("written: eval/night124_sim.json / night124_sim.txt")
    pr("elapsed %.0fs verdict=%s" % (board["elapsed_sec"], board["verdict"]))


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:  # 予期外例外も落盘（部分結果保存）
        lines.append("[ERROR] %r" % (e,))
        board["verdict"] = "ERROR"
        write_out()
        import traceback
        traceback.print_exc()
        sys.exit(3)
