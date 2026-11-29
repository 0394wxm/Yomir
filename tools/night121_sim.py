# -*- coding: utf-8 -*-
"""night121_sim.py — Night 121 决策夜：毋系 ことなき→こと毋き per-guard 扩展 現状重测（sim 層・backend 一字不动）。

N118 方法论克隆（TestClient 真跑複現→byte-identical gate→基线再計算→N113 run() 同式候补適用）：
  ① TestClient 完整链で 8165 全行 true run（/api/kundoku・db.save_kundoku モックのみ）。
  ② vs night119_results_8165.json 全行 byte-identical gate（4 鍵比較・diff 0 期待）。
  ③ 基线再計算＝禁抄旧数（8165 13.454/30/0/sum 109849・4000 13.454/24/0）。
  ④ 候补測定（N113 run() 同式・guard 語义 any(g in hb) エンジン同型）5 本：
     b1 こと勿く（guard 勿）／b2 こと毋く（guard 毋）／combo（b1+b2）／
     毋系 こと毋き（guard 毋・uniform）／捆綁（毋系＋b1＋b2）。
  ⑤ drift 对照＝N113 記録（eval/night113_sim.json b_per_guard/c_boukei＋REPORT_NIGHT113 §2(b)/(c)
     per_row・§2(d) 判错 3 行）と全項比較——drift は gate でなく「報数して継続」（不停夜）。
  ⑥ 毋 site 解剖＝毋系 4 行＋ことなく 残 5 行の hb 守り字位置・後继字・token 対位成立
     （§3 形態判定 (a) follow_map 第二 entry の可否判定の証拠）＋零触碰链延長
     （9 行 got の night111↔night119 byte 同一 gate）。
  ⑦ 探索測定＝毋系 follow_map 変体（後继字 毋かれ/毋き 判別・N113 §3 ③ 第二 entry 設計を
     実機構関数 _guard_followup_sites で sim・非 gate）。
注意（N115〜N118 継承坑位）：lev は纯 Python 回退（.night72_deps 無し＝归档同一算法）・
JSON dump に set/tuple 键禁（键先转 str）・CJK 出力は utf-8 落盘で読む・console は exit code 判定・
TestClient INFO ログ洪水＝判定は exit code＋落盘 txt（run log は grep -v INFO）。
出力 eval/night121_sim.json + night121_sim.txt（归档は書かない・assert-only）。
用法: python -I tools/night121_sim.py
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

BASE = {"avg8165": 13.454, "exact8165": 30, "sum8165": 109849,
        "avg4000": 13.454, "exact4000": 24, "errors": 0}

# N113 記録値（eval/night113_sim.json b_per_guard・c_boukei＋REPORT_NIGHT113 §2(b)/(c) per_row
# ＝漂移对照の「旧数」。基线は night111→night119 へ交代済み＝d0 値の連続性ごと実測する）。
OLD_MUKEI = {"changed": 4, "better": 4, "worse": 0, "same": 8161,
             "changed4000": 3, "better4000": 3, "worse4000": 0,
             "chars8165": -4, "delta8165": -0.0, "delta8165_round6": -0.00049,
             "delta4000": -0.001, "pred_exact8165": 30, "pred_exact4000": 24,
             "fired": ["daigaku06-1", "ichijicho-1", "rongo1125-1", "shindoku-1"],
             "per_row": {"ichijicho-1": [15, 14], "rongo1125-1": [33, 32],
                         "shindoku-1": [32, 31], "daigaku06-1": [12, 11]}}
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
# 任務書捆綁予想（重算確認対象）：毋系 4 改善＋item 8 combo 3 改善＝7 行・sum −7・avg −0.000857
BUNDLE_EXPECT = {"changed": 9, "better": 7, "worse": 0, "same": 8158,
                 "chars8165": -7, "delta8165_round6": -0.000857}
# 判错 3 行（機構外・背景のみ・不入捆綁数学＝N113 §2(d) 現行 d0＝(a) 値維持）
BKG3 = {"rongo1442-1": 54, "tonan-1": 28, "utsuryo03-7": 63}

MUKEI_FIRED_EXPECT = ["daigaku06-1", "ichijicho-1", "rongo1125-1", "shindoku-1"]
COMBO_FIRED_EXPECT = ["koshi19_01-8", "p-haigun-1", "rikutou04-2", "rikutou21-2",
                      "toushisen080-8"]

CAND_MUKEI = {"kana": "ことなき", "repl": "こと毋き", "guard": ("毋",), "longer": (),
              "tag": "毋系 ことなき→こと毋き（guard 毋・uniform・N103 在庫/N113 §3 ③）"}
CAND_B1 = {"kana": "ことなく", "repl": "こと勿く", "guard": ("勿",), "longer": (),
           "tag": "per-guard b1 こと勿く（guard 勿・N102 在庫）"}
CAND_B2 = {"kana": "ことなく", "repl": "こと毋く", "guard": ("毋",), "longer": (),
           "tag": "per-guard b2 こと毋く（guard 毋・N102 在庫）"}
COMBO = [CAND_B1, CAND_B2]
BUNDLE = [CAND_MUKEI, CAND_B1, CAND_B2]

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
        open(os.path.join(EV, "night121_sim.txt"), "w", encoding="utf-8",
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
    """drift 報数（gate でない・任務書「有漂移即报数…不停夜」）。"""
    if old != new:
        pr("  [DRIFT] %s.%s: N113 記録 %r → 本夜実測 %r" % (item, field, old, new))
        board.setdefault("drift", []).append({"item": item, "field": field,
                                              "old": old, "new": new})
    else:
        pr("  [OK] %s.%s = %r（N113 一致）" % (item, field, old))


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
    board.update({"script": "tools/night121_sim.py", "night": 121,
                  "mode": "毋系 ことなき→こと毋き per-guard 扩展 現状重测（sim 層・backend 零改動・N118 方法论）",
                  "candidates": [{"tag": c["tag"], "kana": c["kana"], "repl": c["repl"],
                                  "guard": list(c["guard"])} for c in BUNDLE],
                  "lev_impl": "Levenshtein C" if _lev_c is not None else "pure Python",
                  "verdict": None})

    golden8 = json.load(open(os.path.join(EV, "golden_8165.json"), encoding="utf-8"))
    golden4 = json.load(open(os.path.join(EV, "golden_4000.json"), encoding="utf-8"))
    base8 = json.load(open(os.path.join(EV, "night119_results_8165.json"),
                           encoding="utf-8"))
    base4 = json.load(open(os.path.join(EV, "night119_results_4000.json"),
                           encoding="utf-8"))
    gate(len(golden8) == 8165 and len(base8["results"]) == 8165, "8165 行数異常")
    gate(len(golden4) == 4000 and len(base4["results"]) == 4000, "4000 行数異常")
    gate([g["id"] for g in golden8] == [b["id"] for b in base8["results"]],
         "golden8 と night119 归档行序不一致")
    gate([g["id"] for g in golden4] == [b["id"] for b in base4["results"]],
         "golden4 と night119 归档行序不一致")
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
         "night119 归档 summary 自报值異常: %s / %s" % (s8, s4))
    pr("== G0 归档前提 PASS（8165/4000 行序・包含・白文/expected 一致・summary 自报 "
       "13.454/30/0/sum 109849・13.454/24/0）==")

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

    # ---- ② vs night119 归档全行 byte-identical gate（4 鍵） ----
    pr("")
    pr("== ② vs night119_results_8165.json 全行 byte-identical gate ==")
    keys = ("id", "udkundoku_kakikudashi", "edit_distance", "exact_match")
    diffs = [l["id"] for l, b in zip(live, base8["results"])
             if {k: l.get(k) for k in keys} != {k: b.get(k) for k in keys}]
    gate(len(diffs) == 0, "diff %d 行（管道 drift・%s）" % (len(diffs), diffs[:8]))
    pr("  diff 0 行＝8165 全行 byte-identical（管道現状＝night119 归档・実測成立）")
    board["byte_identical_vs_night119"] = True

    # ---- ③ 基线再計算（禁抄旧数） ----
    ok8 = [l for l in live if l["edit_distance"] is not None]
    gate(len(ok8) == 8165, "error %d 行 != 0" % (8165 - len(ok8)))
    sum8 = sum(l["edit_distance"] for l in ok8)
    avg8 = round(sum8 / 8165, 3)
    exact8 = sum(1 for l in ok8 if l["exact_match"])
    gate(avg8 == BASE["avg8165"] and exact8 == BASE["exact8165"] and sum8 == BASE["sum8165"],
         "基线再計算 %s/%s/%s != 13.454/30/109849" % (avg8, exact8, sum8))
    i4 = {g["id"] for g in golden4}
    ok4 = [l for l in ok8 if l["id"] in i4]
    gate(len(ok4) == 4000, "4000 部分集合行数 %d != 4000" % len(ok4))
    sum4 = sum(l["edit_distance"] for l in ok4)
    avg4 = round(sum4 / 4000, 3)
    exact4 = sum(1 for l in ok4 if l["exact_match"])
    gate(avg4 == BASE["avg4000"] and exact4 == BASE["exact4000"],
         "基线 4000 再計算 %s/%s != 13.454/24" % (avg4, exact4))
    pr("  8165: avg %.3f / exact %d / sum %d・4000: avg %.3f / exact %d / sum %d（禁抄旧数 実測成立）"
       % (avg8, exact8, sum8, avg4, exact4, sum4))
    board["baseline"] = {"avg8165": avg8, "exact8165": exact8, "sum8165": sum8,
                         "avg4000": avg4, "exact4000": exact4, "sum4000": sum4}

    # ---- d0_cache（live got）＋hb/exp ----
    got_live = {l["id"]: l["udkundoku_kakikudashi"] for l in ok8}
    exp_of = {l["id"]: l["expected_kakikudashi"] for l in ok8}
    hb_of = {l["id"]: (l["hakubun"] or "") for l in ok8}
    d0_cache = {l["id"]: (norm(l["udkundoku_kakikudashi"]),
                          norm(l["expected_kakikudashi"]), l["edit_distance"])
                for l in ok8}

    # ---- ⑥ census：ことなき/ことなく 残量・guard miss・勿かれ/莫かれ保全 ----
    pr("")
    pr("== ⑥ census（残量・guard miss・保全 gate）==")
    from backend.kundoku_rules import (_guard_followup_sites, GUARD_FOLLOWUP_TOKEN_RE,
                                       normalize_shinjitai)
    kotonaki_rows = sorted(l["id"] for l in ok8 if "ことなき" in norm(got_live[l["id"]]))
    kotonaku_rows = sorted(l["id"] for l in ok8 if "ことなく" in norm(got_live[l["id"]]))
    pr("  got 残 ことなき %d 行 %s" % (len(kotonaki_rows), kotonaki_rows))
    pr("  got 残 ことなく %d 行 %s" % (len(kotonaku_rows), kotonaku_rows))
    gate(kotonaki_rows == MUKEI_FIRED_EXPECT,
         "got 残 ことなき 行集合 %s != 毋系 4 行" % kotonaki_rows)
    gate(kotonaku_rows == COMBO_FIRED_EXPECT,
         "got 残 ことなく 行集合 %s != item 8 残 5 行" % kotonaku_rows)
    guard_miss_mu = [rid for rid in kotonaki_rows if "毋" not in hb_of[rid]]
    comps = {rid: ("勿" if "勿" in hb_of[rid] else "") + ("毋" if "毋" in hb_of[rid] else "")
             for rid in kotonaku_rows}
    pr("  guard miss（got ことなき ∧ 白文非毋）＝%d 行 %s" % (len(guard_miss_mu), guard_miss_mu))
    gate(len(guard_miss_mu) == 0, "毋系 guard miss %d 行 != 0" % len(guard_miss_mu))
    pr("  ことなく 残 5 行の白文守り字構成 %s（N102 記録 毋1勿4）" % comps)
    gate(sorted(r for r, c in comps.items() if "毋" in c) == ["p-haigun-1"]
         and sorted(r for r, c in comps.items() if "勿" in c)
         == ["koshi19_01-8", "rikutou04-2", "rikutou21-2", "toushisen080-8"],
         "ことなく 残行の守り字構成が N102 記録（毋1勿4）と不一致")
    yukare = sum(1 for l in ok8 if "勿かれ" in norm(got_live[l["id"]]))
    mokare = sum(1 for l in ok8 if "莫かれ" in norm(got_live[l["id"]]))
    pr("  保全 gate: 勿かれ %d 行（N109/N113 記録 42）・莫かれ %d 行（post-N111 口径 88）"
       % (yukare, mokare))
    gate(yukare == 42, "勿かれ %d != 42" % yukare)
    gate(mokare == 88, "莫かれ %d != 88" % mokare)
    census = {"got_ことなき": len(kotonaki_rows), "got_ことなく": len(kotonaku_rows),
              "exp_毋かれ": sum(1 for l in ok8 if "毋かれ" in norm(exp_of[l["id"]])),
              "exp_毋き": sum(1 for l in ok8 if "毋き" in norm(exp_of[l["id"]])),
              "got_毋": sum(1 for l in ok8 if "毋" in norm(got_live[l["id"]])),
              "exp_毋": sum(1 for l in ok8 if "毋" in norm(exp_of[l["id"]])),
              "hb_毋": sum(1 for l in ok8 if "毋" in hb_of[l["id"]]),
              "勿かれ": yukare, "莫かれ": mokare}
    pr("  census %s" % census)
    board["census"] = census

    # ---- ⑥b site 解剖（9 行・守り字位置・後继字・token 対位）＋判错 3 行背景 ----
    pr("")
    pr("== ⑥b site 解剖（毋系 4 行＋ことなく 残 5 行）＋判错 3 行背景 ==")
    site_dump = []
    for rid in MUKEI_FIRED_EXPECT + COMBO_FIRED_EXPECT:
        got0, exp, d0 = d0_cache[rid]
        hbn = norm(hb_of[rid])
        guard_chars = ["毋"] if rid in MUKEI_FIRED_EXPECT else \
            [c for c in ("勿", "毋") if c in hbn]
        gpos = {}
        for gc in guard_chars:
            gpos[gc] = [(m.start(), hbn[m.end():m.end() + 1] or "⏎")
                        for m in re.finditer(re.escape(gc), hbn)]
        toks = [m.group() for m in GUARD_FOLLOWUP_TOKEN_RE.finditer(got0)]
        entry = {"id": rid, "d0": d0, "tokens": toks, "guard": gpos,
                 "kana_site": got0.count("ことなき") + got0.count("ことなく"),
                 "got": got0, "exp": exp, "hb": hbn}
        site_dump.append(entry)
        brief = {g: v for g, v in gpos.items()}
        pr("  %s d0=%d tokens=%s guard=%s"
           % (rid, d0, toks, {g: [(p, f) for p, f in v] for g, v in brief.items()}))
        if rid in MUKEI_FIRED_EXPECT:
            pr("    got %s" % got0)
            pr("    exp %s" % exp)
    board["site_dump"] = site_dump
    bkg = {}
    for rid, old_d0 in sorted(BKG3.items()):
        d0 = d0_cache[rid][2]
        bkg[rid] = d0
        cmp_val("bkg.%s" % rid, "d0", old_d0, d0)
    pr("  判错 3 行＝機構外・文法構造差・本夜无行动・不入捆綁数学（N113 §2(d)・(a) 値維持）")
    board["bkg3_d0"] = bkg

    # ---- 零触碰链延長（night111↔night119 got byte 同一・9 行） ----
    pr("")
    pr("== 零触碰链延長（9 行 got の night111↔night119 byte 同一・N113 H10 の N119 延長）==")
    n111 = {b["id"]: b["udkundoku_kakikudashi"]
            for b in json.load(open(os.path.join(EV, "night111_results_8165.json"),
                                    encoding="utf-8"))["results"]}
    touch = [rid for rid in MUKEI_FIRED_EXPECT + COMBO_FIRED_EXPECT
             if norm(n111[rid]) != norm(got_live[rid])]
    gate(len(touch) == 0, "night111→night119 で触碰された行 %s" % touch)
    pr("  9 行とも byte 同一（N111 以後の全夜で在庫行零触碰・継続実証）")
    board["zero_touch_n111_to_n119"] = True

    # ---- ④ 候补測定（N113 run() 同式・5 本） ----
    pr("")
    pr("== ④ 候补測定（b1/b2/combo/毋系 uniform/捆綁・N113 run() 同式）==")
    rows4 = [l for l in ok8 if l["id"] in i4]
    m1, pr1, c1, f1i, f1o = measure("b1 こと勿く", [CAND_B1], ok8, rows4, i4,
                                    d0_cache, hb_of, got_live, exp_of, sum8, sum4)
    m2, pr2, c2, f2i, f2o = measure("b2 こと毋く", [CAND_B2], ok8, rows4, i4,
                                    d0_cache, hb_of, got_live, exp_of, sum8, sum4)
    mc, prc, cc, fci, fco = measure("combo", COMBO, ok8, rows4, i4,
                                    d0_cache, hb_of, got_live, exp_of, sum8, sum4)
    mm, prm, cm, fmi, fmo = measure("毋系 uniform", [CAND_MUKEI], ok8, rows4, i4,
                                    d0_cache, hb_of, got_live, exp_of, sum8, sum4)
    mb, prb, cb, fbi, fbo = measure("捆綁", BUNDLE, ok8, rows4, i4,
                                    d0_cache, hb_of, got_live, exp_of, sum8, sum4)
    # 構造 gate（発火集合・加算性・干渉なし）
    gate(sorted(set(m1["fired"]) | set(m2["fired"])) == mc["fired"],
         "b1∪b2 != combo 発火集合")
    gate(sorted(set(mm["fired"]) | set(mc["fired"])) == mb["fired"],
         "毋系∪combo != 捆綁 発火集合（干渉あり）")
    for cr in cb:
        rid = cr["id"]
        d0 = cr["old_dist"]
        expect = d0
        if rid in prm:
            expect += prm[rid][1] - prm[rid][0]
        if rid in prc:
            expect += prc[rid][1] - prc[rid][0]
        gate(cr["new_dist"] == expect, "捆綁加算性崩れ %s（%s != %s）"
             % (rid, cr["new_dist"], expect))
    gate(mb["better"] == BUNDLE_EXPECT["better"] and mb["worse"] == BUNDLE_EXPECT["worse"]
         and mb["chars8165"] == BUNDLE_EXPECT["chars8165"],
         "捆綁集計 better %s/worse %s/chars %s != 任務書予想 better 7/worse 0/−7 字" %
         (mb["better"], mb["worse"], mb["chars8165"]))
    pr("  構造 gate：発火集合（b1∪b2=combo・毋系∪combo=捆綁）＋逐行加算性＋任務書集計（7/0/−7）全 PASS")
    board["measure"] = {"b1": m1, "b2": m2, "combo": mc, "mukei": mm, "bundle": mb}
    board["per_row"] = {"b1": pr1, "b2": pr2, "combo": prc, "mukei": prm, "bundle": prb}
    board["fired_in_4000"] = {"b1": f1i, "b2": f2i, "combo": fci, "mukei": fmi,
                              "bundle": fbi}
    board["fired_out_4000"] = {"b1": f1o, "b2": f2o, "combo": fco, "mukei": fmo,
                               "bundle": fbo}
    board["changed_rows"] = {"mukei": [{"id": c["id"], "old_dist": c["old_dist"],
                                        "new_dist": c["new_dist"], "got": c["old_text"],
                                        "new": c["new_text"], "exp": c["expected"]}
                                       for c in cm],
                             "bundle": [{"id": c["id"], "old_dist": c["old_dist"],
                                         "new_dist": c["new_dist"], "got": c["old_text"],
                                         "new": c["new_text"], "exp": c["expected"]}
                                        for c in cb]}

    # ---- ⑦ 探索測定：毋系 follow_map 変体（実機構関数 sim・非 gate） ----
    pr("")
    pr("== ⑦ 探索測定：毋系 follow_map 変体（_guard_followup_sites 第二 entry sim・N113 §3 ③ 設計）==")
    exp_mu = {rid: norm(v) for rid, v in exp_of.items()}
    mukare_rows = [rid for rid in MUKEI_FIRED_EXPECT if "毋かれ" in exp_mu[rid]]
    muki_rows = [rid for rid in MUKEI_FIRED_EXPECT
                 if rid not in mukare_rows and "毋き" in exp_mu[rid]]
    pr("  exp 分類: 毋かれ %s・毋き %s" % (mukare_rows, muki_rows))
    fmap = {}
    conflict = []
    muki_chars = set()
    for rid in muki_rows:
        for gpos_entry in [e for e in site_dump if e["id"] == rid]:
            for pos, fc in gpos_entry["guard"].get("毋", []):
                muki_chars.add(fc)
    for rid in mukare_rows:
        for e in [e for e in site_dump if e["id"] == rid]:
            for pos, fc in e["guard"].get("毋", []):
                if fc in muki_chars:
                    conflict.append((rid, fc))
                else:
                    fmap[fc] = "こと毋かれ"
    pr("  follow_map 毋系候补 = %s（衝突 %s＝同字で毋かれ/毋き 両判別不可の字）"
       % (fmap, conflict))
    follow_rows = []
    for l in ok8:
        rid = l["id"]
        got0, exp, d0 = d0_cache[rid]
        spans, sites, mode = _guard_followup_sites(got0, norm(hb_of[rid]),
                                                   "ことなき", ("毋",), fmap, "こと毋き")
        if not spans:
            continue
        new = got0
        for s0, s1, repl in sorted(spans, key=lambda x: -x[0]):
            new = new[:s0] + repl + new[s1:]
        d1 = lev(new, exp)
        follow_rows.append({"id": rid, "old_dist": d0, "new_dist": d1, "mode": mode,
                            "sites": sites, "old_text": got0, "new_text": new,
                            "expected": exp})
        pr("    %s %d→%d（%s・mode=%s・sites=%s）"
           % (rid, d0, d1, "改善" if d1 < d0 else ("same" if d1 == d0 else "変差"),
              mode, [{k: s[k] for k in ("site_index", "follow", "repl")}
                     for s in sites]))
    fsum = sum(r["new_dist"] - r["old_dist"] for r in follow_rows)
    fstat = {"changed": len(follow_rows),
             "better": sum(1 for r in follow_rows if r["new_dist"] < r["old_dist"]),
             "worse": sum(1 for r in follow_rows if r["new_dist"] > r["old_dist"]),
             "same": sum(1 for r in follow_rows if r["new_dist"] == r["old_dist"]),
             "chars8165": fsum,
             "delta8165_round6": round(fsum / 8165, 6)}
    pr("  follow 変体計: changed %d better %d worse %d same %d・%d 字（Δ%.6f）"
       % (fstat["changed"], fstat["better"], fstat["worse"], fstat["same"],
          fstat["chars8165"], fstat["delta8165_round6"]))
    bf_chars = mb["chars8165"] - (mm["chars8165"] - fstat["chars8165"])
    pr("  参考捆綁（follow 変体入）: %d 字（Δ%.6f）"
       % (bf_chars, round(bf_chars / 8165, 6)))
    board["follow_variant"] = {"map": fmap, "conflict": conflict,
                               "stat": fstat, "rows": follow_rows,
                               "bundle_chars": bf_chars}

    # ---- 幂等 ----
    pr("")
    pr("== 幂等（各候补＋捆綁・N113 H6 同款）==")
    for tag, cands in (("b1", [CAND_B1]), ("b2", [CAND_B2]), ("combo", COMBO),
                       ("毋系", [CAND_MUKEI]), ("捆綁", BUNDLE)):
        bad = idem_bad(ok8, hb_of, got_live, cands)
        gate(bad == 0, "幂等 bad %d != 0（%s）" % (bad, tag))
        pr("  %s 幂等 bad %d" % (tag, bad))

    # ---- ⑤ drift 对照（N113 記録・報数制） ----
    pr("")
    pr("== ⑤ drift 对照（N113 記録 b_per_guard/c_boukei・報数制＝不停夜）==")
    keys = ("changed", "better", "worse", "same", "changed4000", "better4000",
            "worse4000", "chars8165", "delta8165", "delta8165_round6", "delta4000",
            "pred_exact8165", "pred_exact4000", "fired")
    for tag, old, m, ppr in (("b1", OLD_B1, m1, pr1), ("b2", OLD_B2, m2, pr2),
                             ("combo", OLD_COMBO, mc, prc), ("毋系", OLD_MUKEI, mm, prm)):
        for k in keys:
            cmp_val(tag, k, old.get(k), m.get(k))
        cmp_val(tag + ".per_row", "old/new", old["per_row"], ppr)
    if "struct" in OLD_COMBO:
        cmp_val("combo.struct", "rows", OLD_COMBO["struct"],
                [rid for rid, d in prc.items() if d[0] == d[1]])
    if "yukare_rows" in OLD_COMBO:
        cmp_val("combo.yukare_rows", "count", OLD_COMBO["yukare_rows"], yukare)
    for k in ("changed", "better", "worse", "chars8165", "delta8165_round6"):
        cmp_val("捆綁", k, BUNDLE_EXPECT.get(k), mb.get(k))
    drift = board.get("drift", [])
    pr("  drift %d 項（0 なら N113 記録どおり＝重测一致）" % len(drift))

    # ---- 判定 ----
    pr("")
    pr("== 判定 ==")
    design_ok = (len(diffs) == 0 and mb["worse"] == 0 and mm["worse"] == 0
                 and mc["worse"] == 0 and mb["better"] == 7
                 and mm["fired"] == MUKEI_FIRED_EXPECT and mc["fired"] == COMBO_FIRED_EXPECT
                 and len(guard_miss_mu) == 0 and yukare == 42 and mokare == 88)
    pr("  byte-identical vs night119 ✓・毋系 4/4/0・combo 3 改善 0 変差・捆綁 7 改善 −7 字・"
       "guard miss 0・保全 gate（勿かれ 42/莫かれ 88）→ %s"
       % ("PASS" if design_ok else "FAIL"))
    board["design_ok"] = design_ok
    board["elapsed_sec"] = round(time.time() - t_start)
    board["verdict"] = "PASS" if design_ok else "FAIL"
    json.dump(board, open(os.path.join(EV, "night121_sim.json"), "w",
                          encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    open(os.path.join(EV, "night121_sim.txt"), "w", encoding="utf-8", newline="\n").write(
        "\n".join(lines) + "\n")
    pr("")
    pr("written: eval/night121_sim.json / night121_sim.txt")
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
