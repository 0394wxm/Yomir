# -*- coding: utf-8 -*-
"""night129_freq.py — N129 词库 2 区 burn chain 挖矿（N89 方法论第五波・续 2574 形）。

night89_freq.py（第四波）の N129 版。役割は二段：
  Phase 1（复现）：N89 时点基线（現行 1301 語形＋N79/N80/N82 排除 668＝1969）で
    zone2（文書頻度==2・2–8 字 run）全量を再構成し 3074 を再現、その [0:500] が
    eval/night89_candidates.json の語形順と**順序込みで一致**することを断言
    （＝N89 形源順序の再生産証明）。
  Phase 2（续取）：現行基线（1529 語形＋N79/N80/N82/N89 排除 938＝2467）で
    zone2 残余 2574 を取り出す。Phase 1 の順序付きリスト [500:] と一致を断言
    （＝「N89 形源順序の续取」の機械証明）。rank は N89 番号を継続（500..3072）。
    batch = (rank-500)//500 + 1 を各候補に付与（批 1..6、批 6 は 74 形）。

N127 死条目 2 条（㡯・食ぶ＝golden_8165 語形 0 命中）は Phase 1 の基线再構成で
eval/night127_decisions_dead.json（verdict==delete）から程序化復元——語形は
いずれの pool にも出現しない（0 命中ゆえ）。
候補には kkd samples（≤3）に加え hakubun samples（≤2）を併せて保持
（k=0 形の CE 手差し補助。find_in_lexicon2 は hakubun+kakikudashi 連結一致＝
N129 開工実測・llm.py glossary——白文のみ形も生産上有効）。
用法: python -I tools/night129_freq.py
"""
import json
import os
import re
import sys
import time
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
EV = os.path.join(ROOT, "eval")

KANJI_RUN = re.compile(r"[々〆〻\u3400-\u9fff\uf900-\ufaff]+")
MIN_LEN, MAX_LEN = 2, 8
FREQ_TARGET = 2


def docfreq_lines(golden):
    freq_h = defaultdict(int)
    freq_k = defaultdict(int)
    samples_k = defaultdict(list)
    samples_h = defaultdict(list)
    for g in golden:
        gid = g.get("id", "")
        for field, text, counter, store in (
            ("hakubun", g.get("hakubun", ""), freq_h, samples_h),
            ("kakikudashi", g.get("expected_kakikudashi", ""), freq_k, samples_k),
        ):
            seen = set()
            for run in KANJI_RUN.findall(text):
                if MIN_LEN <= len(run) <= MAX_LEN and run not in seen:
                    seen.add(run)
                    counter[run] += 1
                    if len(store[run]) < 3:
                        snip = re.sub(r"\s+", "", text)
                        if len(snip) > 60:
                            pos = snip.find(run)
                            lo = max(0, pos - 20)
                            snip = snip[lo:lo + 60]
                        store[run].append({"id": gid, "field": field, "snippet": snip})
    return freq_h, freq_k, samples_k, samples_h


def mine_zone(golden, baseline):
    """zone2 全量を N89 順序（-freq, kkd 直証先, len, word）で返す。"""
    freq_h, freq_k, samples_k, samples_h = docfreq_lines(golden)
    all_runs = set(freq_h) | set(freq_k)
    zone = []
    for w in all_runs:
        if w in baseline:
            continue
        f = freq_h.get(w, 0) + freq_k.get(w, 0)
        if f == FREQ_TARGET:
            zone.append({"word": w, "freq": f,
                         "freq_hakubun": freq_h.get(w, 0),
                         "freq_kakikudashi": freq_k.get(w, 0),
                         "len": len(w)})
    zone.sort(key=lambda c: (-c["freq"],
                             0 if c["freq_kakikudashi"] > 0 else 1,
                             c["len"], c["word"]))
    return zone, samples_k, samples_h


def load_current_lexicon():
    from backend.glossary_lexicon import GLOSSARY_LEXICON
    import backend.glossary_lexicon_extra as _extra_mod
    from backend.glossary_lexicon_extra2 import LEXICON_EXTRA2
    extra_words = {e["word"] for e in _extra_mod.as_dicts()}
    words = ({e["word"] for e in GLOSSARY_LEXICON} |
             extra_words |
             {e["word"] for e in LEXICON_EXTRA2})
    n_base = len({e["word"] for e in GLOSSARY_LEXICON})
    n_extra = len(extra_words)
    n_extra2 = len({e["word"] for e in LEXICON_EXTRA2})
    return words, n_base, n_extra, n_extra2


def load_excluded(names_expect):
    out = set()
    for fn, expect in names_expect:
        data = json.load(open(os.path.join(EV, fn), encoding="utf-8"))
        words = {x["word"] for x in data["excluded"]}
        if len(words) != expect:
            print("[STOP] %s 排除形 %d（期待 %d）" % (fn, len(words), expect))
            sys.exit(2)
        out |= words
    return out


def main():
    t0 = time.time()
    golden = json.load(open(os.path.join(EV, "golden_8165.json"), encoding="utf-8"))

    # ---- 現行語彙（Phase 2 基线）----
    existing_b, n_base, n_extra, n_extra2 = load_current_lexicon()
    if not (n_base == 498 and n_extra == 291 and n_extra2 == 1031 and len(existing_b) == 1529):
        print("[STOP] 現行語彙数異常: base=%d extra=%d extra2=%d uniq=%d（期待 498/291/1031/1529）"
              % (n_base, n_extra, n_extra2, len(existing_b)))
        sys.exit(2)
    print("現行語彙 %d（本体 %d＋extra %d＋extra2 %d）" % (len(existing_b), n_base, n_extra, n_extra2),
          flush=True)

    # ---- N127 死条目 2 条（Phase 1 復元用・程序化）----
    dead = json.load(open(os.path.join(EV, "night127_decisions_dead.json"), encoding="utf-8"))
    deleted = [d["word"] for d in dead["decisions"] if d.get("verdict") == "delete"]
    if len(deleted) != 2 or any(w in existing_b for w in deleted):
        print("[STOP] N127 delete 復元異常: %r" % (deleted,))
        sys.exit(2)
    deleted = set(deleted)

    # ---- 排除済み（N79/N80/N82＝668・N89＝270）----
    exc_prev = load_excluded((("night79_excluded.json", 179), ("night80_excluded.json", 239),
                              ("night82_excluded.json", 250)))
    exc_n89 = load_excluded((("night89_excluded.json", 270),))
    for s, tag, base_set in ((exc_prev, "N79/80/82", existing_b), (exc_n89, "N89", existing_b)):
        ov = s & base_set
        if ov:
            print("[STOP] %s 排除形に現行語彙と重複 %d 形: %s" % (tag, len(ov), sorted(ov)[:5]))
            sys.exit(2)

    # ---- Phase 1：N89 時点基线で复现 ----
    # N89 included 230＝現行 extra2 のうち N89 追加分。N89 判定底稿（decisions 10
    # 文件）から verdict==include の語形集合を程序化復元（excluded 270 は排除側）。
    n89_inc = set()
    import glob as _glob
    for p in sorted(_glob.glob(os.path.join(EV, "night89_decisions_*.json"))):
        for d in json.load(open(p, encoding="utf-8"))["decisions"]:
            if d.get("verdict") == "include":
                n89_inc.add(d["word"])
    if len(n89_inc) != 230:
        print("[STOP] N89 include 復元 %d（期待 230）" % len(n89_inc))
        sys.exit(2)
    if not n89_inc <= existing_b:
        print("[STOP] N89 include が現行語彙に非在 %d 形" % len(n89_inc - existing_b))
        sys.exit(2)
    existing_a = (existing_b - n89_inc) | deleted
    if len(existing_a) != 1301:
        print("[STOP] N89 時点語彙復元 %d（期待 1301）" % len(existing_a))
        sys.exit(2)
    if existing_a & exc_prev:
        print("[STOP] Phase1 基线：現行側と排除側の重複 %d" % len(existing_a & exc_prev))
        sys.exit(2)
    baseline_a = existing_a | exc_prev
    if len(baseline_a) != 1969:
        print("[STOP] Phase1 基线 %d（期待 1969＝1301＋668）" % len(baseline_a))
        sys.exit(2)
    print("Phase1 基线＝N89 時点語彙 1301＋排除 668＝%d 語形" % len(baseline_a), flush=True)

    zone_a, _, _ = mine_zone(golden, baseline_a)
    n89_ranked = [c["word"] for c in sorted(
        json.load(open(os.path.join(EV, "night89_candidates.json"), encoding="utf-8"))["candidates"],
        key=lambda c: c["rank"])]
    if len(zone_a) != 3074:
        print("[STOP] Phase1 zone2 総量 %d（期待 3074）" % len(zone_a))
        sys.exit(2)
    head500 = [c["word"] for c in zone_a[:500]]
    if head500 != n89_ranked:
        diff = [(i, a, b) for i, (a, b) in enumerate(zip(head500, n89_ranked)) if a != b][:5]
        print("[STOP] Phase1 [0:500] が N89 候補順序と不一致: %r" % (diff,))
        sys.exit(2)
    print("Phase1：zone2 総量 3074 再現・[0:500]＝N89 候補 500 語形順序一致 ✓", flush=True)

    # ---- Phase 2：現行基线で续取 ----
    if existing_b & (exc_prev | exc_n89):
        print("[STOP] Phase2 基线：現行側と排除側の重複")
        sys.exit(2)
    baseline_b = existing_b | exc_prev | exc_n89
    if len(baseline_b) != 2467:
        print("[STOP] Phase2 基线 %d（期待 2467＝1529＋938）" % len(baseline_b))
        sys.exit(2)
    zone_b, samples_k, samples_h = mine_zone(golden, baseline_b)
    words_b = [c["word"] for c in zone_b]
    if len(zone_b) != 2574:
        print("[STOP] Phase2 zone2 残余 %d（期待 2574）" % len(zone_b))
        sys.exit(2)
    if words_b != [c["word"] for c in zone_a[500:]]:
        print("[STOP] Phase2 残余が Phase1 [500:] と不一致")
        sys.exit(2)
    print("Phase2：残余 2574＝Phase1 [500:] 順序一致 ✓（rank 500..%d・N89 番号継続）" % (500 + len(zone_b) - 1), flush=True)

    cands = []
    for i, c in enumerate(zone_b):
        rank = 500 + i
        c2 = {**c, "rank": rank, "batch": (rank - 500) // 500 + 1,
              "samples": samples_k.get(c["word"], []),
              "samples_h": samples_h.get(c["word"], [])}
        w = c["word"]
        if w.endswith("曰"):
            c2["pre_exclude"] = "n79-pattern: X-yune citation fragment (N89 ~60 fetched, all weblio 404)"
        elif len(w) == 2 and w.endswith(("有", "無")):
            c2["pre_exclude"] = ("n79-pattern: X+ari/nashi construction fragment "
                                 "(all 404 or reibun-only in N79)")
        cands.append(c2)
    pre = sum(1 for c in cands if "pre_exclude" in c)
    out = {
        "generated": time.strftime("%Y-%m-%dT%H:%M"),
        "source": "eval/golden_8165.json (%d lines)" % len(golden),
        "method": ("N129 wave5: kanji-run (2-8 chars) doc-frequency == 2 zone; "
                   "phase1 reproduction baseline = N89-era lexicon 1301 forms + N79/80/82 "
                   "excluded 668 = 1969 -> zone 3074, [0:500] == night89_candidates order; "
                   "phase2 baseline = current lexicon 1529 + N79/80/82/89 excluded 938 = 2467 "
                   "-> 2574 remaining == phase1[500:]; sort = (-freq, kkd-attested first, len, "
                   "word); rank 500..3072 continuing N89 numbering; batch = 500-form slice"),
        "reproduction": {
            "phase1_zone_total": len(zone_a),
            "phase1_head500_matches_n89_order": True,
            "phase2_total": len(zone_b),
            "phase2_equals_phase1_500onwards": True,
            "n127_deleted_restored": sorted(deleted),
        },
        "stats": {
            "candidates_this_night": len(cands),
            "pre_exclude_flagged": pre,
            "kkd_attested": sum(1 for c in cands if c["freq_kakikudashi"] > 0),
            "hakubun_only": sum(1 for c in cands if c["freq_kakikudashi"] == 0),
            "len_distribution": {str(l): sum(1 for c in cands if c["len"] == l)
                                 for l in sorted({c["len"] for c in cands})},
            "batch_sizes": {str(b): sum(1 for c in cands if c["batch"] == b)
                            for b in sorted({c["batch"] for c in cands})},
            "elapsed_sec": round(time.time() - t0, 1),
        },
        "candidates": cands,
    }
    path = os.path.join(EV, "night129_candidates.json")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("候補 %d 条（pre_exclude %d・kkd 直証 %d／白文のみ %d）" % (
        len(cands), pre, out["stats"]["kkd_attested"], out["stats"]["hakubun_only"]), flush=True)
    print("len 分布: %s" % out["stats"]["len_distribution"], flush=True)
    print("batch 別: %s" % out["stats"]["batch_sizes"], flush=True)
    print("first10:", ", ".join("%s(k%d)" % (c["word"], c["freq_kakikudashi"]) for c in cands[:10]),
          flush=True)
    print("written:", path, flush=True)


if __name__ == "__main__":
    main()
