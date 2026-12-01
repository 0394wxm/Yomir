# -*- coding: utf-8 -*-
"""night129_audit.py — N129 判定文件の完全性チェック（night89_audit.py の night129 版）。

批単位で実行（任務書「批批验收」）：python tools/night129_audit.py <start> <count>
→ eval/night129_audit_<start>.txt（批内 decided=500 dup=0 missing=0 を要求）。
引数なし＝全 2574 一括（終夜総監査用）。
"""
import glob
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EV = os.path.join(ROOT, "eval")

BASE_RANK = 500


def main():
    args = sys.argv[1:]
    all_c = json.load(io.open(os.path.join(EV, "night129_candidates.json"), encoding="utf-8"))["candidates"]
    if args:
        start, count = int(args[0]), int(args[1])
        cands = [c for c in all_c if start <= c["rank"] < start + count]
        tag = "%d..%d" % (start, start + count - 1)
        out_path = os.path.join(EV, "night129_audit_%03d.txt" % start)
    else:
        cands = all_c
        tag = "ALL(%d..%d)" % (BASE_RANK, BASE_RANK + len(all_c) - 1)
        out_path = os.path.join(EV, "night129_audit_all.txt")
    cand_words = [c["word"] for c in cands]
    cand_ranks = {c["word"]: c["rank"] for c in cands}

    seen = {}
    dup = []
    inc = 0
    exc = 0
    for p in sorted(glob.glob(os.path.join(EV, "night129_decisions_*.json"))):
        for d in json.load(io.open(p, encoding="utf-8"))["decisions"]:
            w = d["word"]
            if w not in cand_ranks:
                continue  # 他批の决定（全一括モード時のみ出現）
            if w in seen:
                dup.append((w, seen[w], os.path.basename(p)))
            seen[w] = os.path.basename(p)
            if d.get("verdict") == "include":
                inc += 1
            elif d.get("verdict") == "exclude":
                exc += 1

    missing = [c for c in cand_words if c not in seen]
    out = []
    out.append("window=%s candidates=%d decided=%d (include=%d exclude=%d) dup=%d missing=%d"
               % (tag, len(cand_words), len(seen), inc, exc, len(dup), len(missing)))
    if dup:
        out.append("DUP: " + ", ".join("%s(%s/%s)" % t for t in dup[:10]))
    if missing:
        out.append("MISSING (%d): %s" % (len(missing), ", ".join(missing[:60])))
    io.open(out_path, "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
    print(out[0])
    if len(missing) or dup:
        print("[INCOMPLETE] " + ("missing=%d " % len(missing) if missing else "") + ("dup=%d" % len(dup) if dup else ""))
        sys.exit(2)
    print("[COMPLETE] all candidates decided")


if __name__ == "__main__":
    main()
