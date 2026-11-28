# -*- coding: utf-8 -*-
"""night118_sim.py — Night 118 决策夜：項 7 嗟や→嗟乎 現状重测（sim 層・backend 一字不动）。

N115 方法论（归档 got を pipeline 真跑で複現してから測る・N113 測定式をそのまま継承）：
  ① TestClient 完整链で 8165 全行 true run（eval 工具と同一経路・db モックのみ）。
  ② vs night116_results_8165.json 全行 byte-identical gate（4 鍵比較・diff 0 期待）。
  ③ 基线再計算＝禁抄旧数（8165 13.454/30/0/sum 109852・4000 13.455/24/0）。
  ④ 候补 a_zaiya＝(嗟や→嗟乎, guard 嗟, longer ()) を N113 run() 同式で適用・
     d0→d1／改善・変差・不变／Δ8165 round3+round6／Δ4000／幂等／pred_exact。
  ⑤ drift 对照＝N113 記録（eval/night113_sim.json a_zaiya）と全項比較——
     drift は gate でなく「報数して継続」（任務書・不停夜）。
  ⑥ 嗟や 来源 trace＝発火行の ENGINE raw→規則链各 stage で 嗟や 存否（§3 形態判定の証拠）。
  ⑦ 発火行 direct 層再現（N115 S2 同款・_kundoku_result_for(use_cache=False)＋
     seg=collections.defaultdict(float)＋normalize_shinjitai 自挂）＝byte-identical gate。
注意（N115/N116/N117 継承坑位）：lev は纯 Python 回退（.night72_deps 無し＝归档同一算法）・
JSON dump に set/tuple 键禁（键先转 str）・CJK 出力は utf-8 落盘で読む・console は exit code 判定。
出力 eval/night118_sim.json + night118_sim.txt（归档は書かない・assert-only）。
用法: python -I tools/night118_sim.py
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

BASE = {"avg8165": 13.454, "exact8165": 30, "sum8165": 109852,
        "avg4000": 13.455, "exact4000": 24, "errors": 0}

# N113 記録値（eval/night113_sim.json a_zaiya＝漂移对照の「旧数」。未測假设として再実測）
OLD = {"changed": 3, "better": 3, "worse": 0, "same": 8162,
       "changed4000": 3, "better4000": 3, "worse4000": 0,
       "chars8165": -3, "delta8165": -0.0, "delta8165_round6": -0.000367,
       "delta4000": -0.001, "pred_exact8165": 30, "pred_exact4000": 24,
       "fired": ["enjaku-3", "shika-1", "shiwaonore-2"],
       "per_row": {"enjaku-3": [12, 11], "shika-1": [77, 76], "shiwaonore-2": [51, 50]},
       "census": {"exp_嗟乎": 3, "exp_嗟夫": 0, "exp_呜呼": 0, "exp_于嗟": 0,
                  "exp_嗟哉": 0, "got_嗟": 12, "exp_嗟": 12},
       "census_ext": {"exp_嗚呼": 7, "exp_於嗟": 0}}

CAND = {"kana": "嗟や", "repl": "嗟乎", "guard": ("嗟",), "longer": (),
        "tag": "項 7 N94 在庫 嗟や→嗟乎（guard 嗟）"}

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
        open(os.path.join(EV, "night118_sim.txt"), "w", encoding="utf-8",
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


def run(rows, d0_cache, hb_of):
    """N113 run() 同式（guard 語义 any(g in hb) エンジン同型）。"""
    better = worse = same = 0
    changed_entries = 0
    changed_rows = []
    for r in rows:
        rid = r["id"]
        hb = hb_of[rid]
        got0, exp, d0 = d0_cache[rid]
        new = got0
        g = CAND["guard"]
        if g and not any(x in hb for x in g):
            new = got0
        else:
            new, _ = _apply_count(got0, CAND["kana"], CAND["repl"], CAND["longer"])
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


def main():
    t_start = time.time()
    board.update({"script": "tools/night118_sim.py", "night": 118,
                  "mode": "項 7 嗟や→嗟乎 現状重测（sim 層・backend 零改動・N115 方法论）",
                  "candidate": {k: list(v) if isinstance(v, tuple) else v
                                for k, v in CAND.items()},
                  "lev_impl": "Levenshtein C" if _lev_c is not None else "pure Python",
                  "verdict": None})

    golden8 = json.load(open(os.path.join(EV, "golden_8165.json"), encoding="utf-8"))
    golden4 = json.load(open(os.path.join(EV, "golden_4000.json"), encoding="utf-8"))
    base8 = json.load(open(os.path.join(EV, "night116_results_8165.json"),
                           encoding="utf-8"))
    base4 = json.load(open(os.path.join(EV, "night116_results_4000.json"),
                           encoding="utf-8"))
    gate(len(golden8) == 8165 and len(base8["results"]) == 8165, "8165 行数異常")
    gate(len(golden4) == 4000 and len(base4["results"]) == 4000, "4000 行数異常")
    gate([g["id"] for g in golden8] == [b["id"] for b in base8["results"]],
         "golden8 と night116 归档行序不一致")
    gate([g["id"] for g in golden4] == [b["id"] for b in base4["results"]],
         "golden4 と night116 归档行序不一致")
    i8 = {g["id"] for g in golden8}
    gate(all(g["id"] in i8 for g in golden4), "golden4 ⊄ golden8（口径包含崩れ）")
    d8 = {g["id"]: g for g in golden8}
    gate(all(d8[b["id"]]["hakubun"] == b["hakubun"] and
             d8[b["id"]]["expected_kakikudashi"] == b["expected_kakikudashi"]
             for b in base8["results"]), "golden8 と归档の白文/expected 不一致")
    # 归档 summary 自报值（禁抄旧数の前提確認）
    s8 = base8["summary"]
    s4 = base4["summary"]
    gate(s8.get("avg_edit_distance") == BASE["avg8165"] and s8.get("exact") == BASE["exact8165"]
         and s8.get("errors") == BASE["errors"] and s8.get("sum_edit_distance", s8.get("sum")) == BASE["sum8165"]
         and s4.get("avg_edit_distance") == BASE["avg4000"] and s4.get("exact") == BASE["exact4000"]
         and s4.get("errors") == BASE["errors"],
         "night116 归档 summary 自报值異常: %s / %s" % (s8, s4))
    pr("== G0 归档前提 PASS（8165/4000 行序・包含・白文/expected 一致・summary 自报 13.454/30/0/sum 109852・13.455/24/0）==")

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

    # ---- ② vs night116 归档全行 byte-identical gate（4 鍵） ----
    pr("")
    pr("== ② vs night116_results_8165.json 全行 byte-identical gate ==")
    keys = ("id", "udkundoku_kakikudashi", "edit_distance", "exact_match")
    diffs = [l["id"] for l, b in zip(live, base8["results"])
             if {k: l.get(k) for k in keys} != {k: b.get(k) for k in keys}]
    gate(len(diffs) == 0, "diff %d 行（管道 drift・%s）" % (len(diffs), diffs[:8]))
    pr("  diff 0 行＝8165 全行 byte-identical（管道現状＝night116 归档・実測成立）")
    board["byte_identical_vs_night116"] = True

    # ---- ③ 基线再計算（禁抄旧数） ----
    ok8 = [l for l in live if l["edit_distance"] is not None]
    gate(len(ok8) == 8165, "error %d 行 != 0" % (8165 - len(ok8)))
    sum8 = sum(l["edit_distance"] for l in ok8)
    avg8 = round(sum8 / 8165, 3)
    exact8 = sum(1 for l in ok8 if l["exact_match"])
    gate(avg8 == BASE["avg8165"] and exact8 == BASE["exact8165"] and sum8 == BASE["sum8165"],
         "基线再計算 %s/%s/%s != 13.454/30/109852" % (avg8, exact8, sum8))
    i4 = {g["id"] for g in golden4}
    ok4 = [l for l in ok8 if l["id"] in i4]
    gate(len(ok4) == 4000, "4000 部分集合行数 %d != 4000" % len(ok4))
    sum4 = sum(l["edit_distance"] for l in ok4)
    avg4 = round(sum4 / 4000, 3)
    exact4 = sum(1 for l in ok4 if l["exact_match"])
    gate(avg4 == BASE["avg4000"] and exact4 == BASE["exact4000"],
         "基线 4000 再計算 %s/%s != 13.455/24" % (avg4, exact4))
    pr("  8165: avg %.3f / exact %d / sum %d・4000: avg %.3f / exact %d（禁抄旧数 実測成立）"
       % (avg8, exact8, sum8, avg4, exact4))
    board["baseline"] = {"avg8165": avg8, "exact8165": exact8, "sum8165": sum8,
                         "avg4000": avg4, "exact4000": exact4}

    # ---- d0_cache（live got）＋hb/exp ----
    got_live = {l["id"]: l["udkundoku_kakikudashi"] for l in ok8}
    exp_of = {l["id"]: l["expected_kakikudashi"] for l in ok8}
    hb_of = {l["id"]: (l["hakubun"] or "") for l in ok8}
    d0_cache = {l["id"]: (norm(l["udkundoku_kakikudashi"]),
                          norm(l["expected_kakikudashi"]), l["edit_distance"])
                for l in ok8}

    # ---- ⑦ 発火行 direct 層再現（N115 S2 同款・sim 層） ----
    pr("")
    pr("== ⑦ 嗟や 3 発火行 direct 層再現（_kundoku_result_for use_cache=False・seg=defaultdict）==")
    from backend.main import has_ruby_annotation, strip_annotation, _kundoku_result_for
    from backend.kundoku_rules import normalize_shinjitai
    zaiya_all = [l["id"] for l in ok8 if "嗟や" in norm(l["udkundoku_kakikudashi"])]
    direct = []
    for rid in sorted(zaiya_all):
        hb = hb_of[rid]
        text = strip_annotation(hb) if has_ruby_annotation(hb) else hb
        _, _, kk = _kundoku_result_for(text, True, True, use_cache=False,
                                       seg=collections.defaultdict(float))
        now = norm(normalize_shinjitai(kk))
        gate(now == norm(got_live[rid]),
             "direct 層再現失敗 %s（sim 鏈≠API got）" % rid)
        direct.append({"id": rid, "repro": True})
        pr("  %s: direct 再現 byte-identical ✓（剥注記 branch 適用 %s）"
           % (rid, has_ruby_annotation(hb)))
    pr("  嗟や を含む got 行＝全 %d 行 %s" % (len(zaiya_all), sorted(zaiya_all)))
    board["zaiya_got_rows"] = zaiya_all
    board["direct_repro"] = direct

    # ---- ⑥ 嗟や 来源 trace（§3 形態判定の証拠） ----
    pr("")
    pr("== ⑥ 嗟や 来源 trace（ENGINE raw→規則链各 stage・発火行）==")
    import udkundoku
    from backend.main import ENGINE, _extract_kakikudashi
    from backend import kundoku_rules as kr
    chain = [("style_modern_kana", kr.style_modern_kana, False),
             ("style_drop_wa_before_iwaku", kr.style_drop_wa_before_iwaku, False),
             ("style_dedup_shite_soshite_guarded", kr.style_dedup_shite_soshite_guarded, False),
             ("D style_kore_to_shi", kr.style_kore_to_shi, True),
             ("E style_kana_to_kanji", kr.style_kana_to_kanji, True),
             ("F", kr.style_kana_to_kanji_f, True), ("G", kr.style_kana_to_kanji_g, True),
             ("H", kr.style_kana_to_kanji_h, True), ("I", kr.style_kana_to_kanji_i, True),
             ("J", kr.style_kana_to_kanji_j, True), ("K", kr.style_kana_to_kanji_k, True),
             ("L", kr.style_kana_to_kanji_l, True), ("M", kr.style_kana_to_kanji_m, True),
             ("N", kr.style_kana_to_kanji_n, True), ("O", kr.style_kana_to_kanji_o, True),
             ("Q", kr.style_kana_to_kanji_q, True), ("R", kr.style_kana_to_kanji_r, True),
             ("S", kr.style_kana_to_kanji_s, True), ("T", kr.style_kana_to_kanji_t, True),
             ("U", kr.style_kana_to_kanji_u, True),
             ("style_guard_followup", kr.style_guard_followup, True)]
    trace = []
    for rid in sorted(zaiya_all):
        text = hb_of[rid]
        text = strip_annotation(text) if has_ruby_annotation(text) else text
        entry = ENGINE(text)
        entry = kr.merge_proper_nouns(entry)
        t = _extract_kakikudashi(udkundoku.translate(entry, raw=True))
        stages = [{"stage": "ENGINE raw (translate raw=True)",
                   "has_zaiya": "嗟や" in t, "len": len(t)}]
        cur = t
        for name, fn, has_hb in chain:
            cur2 = fn(cur, text) if has_hb else fn(cur)
            stages.append({"stage": name, "has_zaiya": "嗟や" in cur2,
                           "changed": cur2 != cur, "len": len(cur2)})
            cur = cur2
        gate("嗟や" in t, "%s ENGINE raw に嗟や無し（来源追跡崩れ）" % rid)
        all_survive = all(s["has_zaiya"] for s in stages)
        trace.append({"id": rid, "hb_has_zaihu": "嗟乎" in hb_of[rid],
                      "hb_has_zai": "嗟" in hb_of[rid],
                      "exp_has_zaihu": "嗟乎" in exp_of[rid],
                      "engine_raw_has_zaiya": "嗟や" in t,
                      "survives_all_stages": all_survive,
                      "stages": stages})
        pr("  %s: hb 嗟乎=%s・exp 嗟乎=%s・ENGINE raw 嗟や=%s・全 stage 生存=%s"
           % (rid, "嗟乎" in hb_of[rid], "嗟乎" in exp_of[rid], "嗟や" in t, all_survive))
    board["trace"] = trace

    # ---- ④ 候补測定（N113 run() 同式） ----
    pr("")
    pr("== ④ 項 7 嗟や→嗟乎 候补測定（guard 嗟・longer ()）==")
    res8 = run(ok8, d0_cache, hb_of)
    rows4 = [l for l in ok8 if l["id"] in i4]
    res4 = run(rows4, d0_cache, hb_of)
    chg8 = res8["changed_rows"]
    dsum8 = sum(cr["new_dist"] - cr["old_dist"] for cr in chg8)
    dsum4 = sum(cr["new_dist"] - cr["old_dist"] for cr in res4["changed_rows"])
    pe8 = (sum(1 for l in ok8 if norm(got_live[l["id"]]) == norm(exp_of[l["id"]])
               and l["id"] not in {c["id"] for c in chg8})
           + sum(1 for c in chg8 if c["new_dist"] == 0))
    pe4 = (sum(1 for l in rows4 if norm(got_live[l["id"]]) == norm(exp_of[l["id"]])
               and l["id"] not in {c["id"] for c in res4["changed_rows"]})
           + sum(1 for c in res4["changed_rows"] if c["new_dist"] == 0))
    m = {"changed": res8["changed_entries"], "better": res8["better"],
         "worse": res8["worse"], "same": res8["same"],
         "changed4000": res4["changed_entries"], "better4000": res4["better"],
         "worse4000": res4["worse"], "chars8165": dsum8,
         "delta8165": round(dsum8 / 8165, 3),
         "delta8165_round6": round(dsum8 / 8165, 6),
         "delta4000": round(dsum4 / 4000, 3),
         "pred_exact8165": pe8, "pred_exact4000": pe4,
         "fired": sorted(c["id"] for c in chg8)}
    pr("  改写 %d（4000 内 %d）better %d/%d worse %d/%d same %d | Δ8165 %.6f（%d 字）"
       "Δ4000 %.3f | pred_exact %d/%d"
       % (m["changed"], m["changed4000"], m["better"], m["better4000"],
          m["worse"], m["worse4000"], m["same"], m["delta8165_round6"],
          m["chars8165"], m["delta4000"], pe8, pe4))
    pr("  fired %s" % m["fired"])
    for cr in chg8:
        pr("    %s %d→%d（%s）| got %s" % (cr["id"], cr["old_dist"], cr["new_dist"],
                                          "改善" if cr["new_dist"] < cr["old_dist"] else
                                          ("same" if cr["new_dist"] == cr["old_dist"] else "変差"),
                                          cr["old_text"][:60]))
    board["measure"] = {k: v for k, v in m.items()}
    board["per_row"] = {cr["id"]: [cr["old_dist"], cr["new_dist"]] for cr in chg8}
    board["changed_rows"] = [{"id": cr["id"], "old_dist": cr["old_dist"],
                              "new_dist": cr["new_dist"],
                              "got": cr["old_text"], "new": cr["new_text"],
                              "exp": cr["expected"]} for cr in chg8]
    # golden4 所属（口径分布）
    fired_in4 = [c["id"] for c in chg8 if c["id"] in i4]
    fired_out4 = [c["id"] for c in chg8 if c["id"] not in i4]
    pr("  口径分布: 4000 内 %d 行 %s／8165 内（=全体）%d 行・4000 外 %s"
       % (len(fired_in4), fired_in4, len(chg8), fired_out4))
    board["fired_in_4000"] = fired_in4
    board["fired_out_4000"] = fired_out4

    # ---- 幂等 ----
    bad = 0
    for l in ok8:
        rid = l["id"]
        hb = hb_of[rid]
        g = CAND["guard"]
        new = norm(got_live[rid])
        if not (g and not any(x in hb for x in g)):
            new, _ = _apply_count(new, CAND["kana"], CAND["repl"], CAND["longer"])
        twice = new
        if not (g and not any(x in hb for x in g)):
            twice, _ = _apply_count(twice, CAND["kana"], CAND["repl"], CAND["longer"])
        if twice != new:
            bad += 1
    gate(bad == 0, "幂等 bad %d != 0" % bad)
    pr("  幂等 bad %d（N113 H6 同款）" % bad)

    # ---- census ----
    census = {"exp_嗟乎": sum(1 for l in ok8 if "嗟乎" in norm(exp_of[l["id"]])),
              "exp_嗟夫": sum(1 for l in ok8 if "嗟夫" in norm(exp_of[l["id"]])),
              "exp_呜呼": sum(1 for l in ok8 if "呜呼" in norm(exp_of[l["id"]])),
              "exp_于嗟": sum(1 for l in ok8 if "于嗟" in norm(exp_of[l["id"]])),
              "exp_嗟哉": sum(1 for l in ok8 if "嗟哉" in norm(exp_of[l["id"]])),
              "exp_嗟や": sum(1 for l in ok8 if "嗟や" in norm(exp_of[l["id"]])),
              "got_嗟": sum(1 for l in ok8 if "嗟" in norm(got_live[l["id"]])),
              "exp_嗟": sum(1 for l in ok8 if "嗟" in norm(exp_of[l["id"]])),
              "got_嗟や": len(zaiya_all)}
    census_ext = {"exp_嗚呼": sum(1 for l in ok8 if "嗚呼" in norm(exp_of[l["id"]])),
                  "exp_於嗟": sum(1 for l in ok8 if "於嗟" in norm(exp_of[l["id"]]))}
    guard_miss = [l["id"] for l in ok8
                  if "嗟や" in norm(got_live[l["id"]])
                  and not any(x in hb_of[l["id"]] for x in CAND["guard"])]
    pr("  census %s（拡張参照 %s）" % (census, census_ext))
    pr("  guard miss（got 嗟や ∧ 白文非嗟）＝%d 行 %s" % (len(guard_miss), guard_miss))
    board["census"] = census
    board["census_ext"] = census_ext
    board["guard_miss"] = guard_miss

    # ---- ⑤ drift 对照（N113 記録・gate でなく報数） ----
    pr("")
    pr("== ⑤ drift 对照（N113 記録 eval/night113_sim.json a_zaiya・報数制＝不停夜）==")
    for k in ("changed", "better", "worse", "same", "changed4000", "better4000",
              "worse4000", "chars8165", "delta8165", "delta8165_round6", "delta4000",
              "pred_exact8165", "pred_exact4000", "fired"):
        cmp_val("a_zaiya", k, OLD.get(k), m.get(k))
    cmp_val("a_zaiya.per_row", "old/new", OLD["per_row"], board["per_row"])
    for k, v in OLD["census"].items():
        cmp_val("a_zaiya.census", k, v, census.get(k))
    pr("  [NEW] N118 追加観測: exp_嗟や %d・got_嗟や %d（N113 記録外＝本夜初測）"
       % (census["exp_嗟や"], census["got_嗟や"]))
    for k, v in OLD["census_ext"].items():
        cmp_val("a_zaiya.census_ext", k, v, census_ext.get(k))
    drift = board.get("drift", [])
    pr("  drift %d 項（0 なら N113 記録どおり＝重测一致）" % len(drift))

    # ---- 判定 ----
    pr("")
    pr("== 判定 ==")
    design_ok = (len(diffs) == 0 and bad == 0 and m["worse"] == 0
                 and census["got_嗟や"] == m["changed"] and len(guard_miss) == 0)
    pr("  byte-identical vs night116 ✓・基线再計算 ✓・幂等 bad 0 ✓・変差 %d・"
       "got_嗟や %d＝改写 %d・guard miss 0 → %s"
       % (m["worse"], census["got_嗟や"], m["changed"],
          "PASS" if design_ok else "FAIL"))
    board["design_ok"] = design_ok
    board["elapsed_sec"] = round(time.time() - t_start)
    board["verdict"] = "PASS" if design_ok else "FAIL"
    json.dump(board, open(os.path.join(EV, "night118_sim.json"), "w",
                          encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    open(os.path.join(EV, "night118_sim.txt"), "w", encoding="utf-8", newline="\n").write(
        "\n".join(lines) + "\n")
    pr("")
    pr("written: eval/night118_sim.json / night118_sim.txt")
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
