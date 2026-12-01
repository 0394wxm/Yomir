# -*- coding: utf-8 -*-
"""night130_judge_gen.py — N130 逐条判定カテゴリ表 → night129_judge_<start>.txt（7 欄 pipe 行）生成器。

eval/night130_judge_categories.txt（開始 rank｜50 形分のカテゴリコード）を読み、
eval/night129_candidates.json から各 rank の語形を引いて、N129 判定入力形式
  rank|word|V|cat|reading|meaning|note
の X 行（note＝exclude_reason）を生成する（rank/word の転記ずれを機械的に防ぐ＝N129 坑位⑤）。
U+7232 を含む語形は 6 文字エスケープ（バックスラッシュ＋u7232）で書く（実字形は書かない）。
生成後は tools/night129_judge.py <start> で decisions JSON へ展開する（本スクリプトは展開しない）。
使い方: python tools/night130_judge_gen.py
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EV = os.path.join(ROOT, "eval")
U7232 = "\u7232"
U7232_ESC = chr(92) + "u7232"

REASON = {
    "A": "404（主語＋述語／述語＋目的語 連接断片・辞書不載）",
    "B": "404（引用句・成句断片・辞書不載）",
    "C": "404（句末助辞含み断片・辞書不載）",
    "D": "404（名詞句断片・辞書不載）",
    "E": "404（数え構文・辞書不載）",
    "F": "404（呼称部・問答句断片・辞書不載）",
    "G": "404（接続節・そのほか構文断片・辞書不載）",
}
SPECIAL = {
    2567: "weblio OK だが近代文学作品名辞典のみ（未許可専門辞典・国語辞書条目なし＝N89 短編小説作品名辞典先例）",
    3026: "weblio OK だが短編小説作品名辞典のみ（未許可専門辞典・国語辞書条目なし＝N89 先例）",
}
STARTS = [2500, 2550, 2600, 2650, 2700, 2750, 2800, 2850, 2900, 2950, 3000]
# 批 6 は 74 形を 1 ファイル（night129_judge_3000.txt＝rank 3000-3073）にまとめる
GROUPS = {s: [s] for s in STARTS[:-1]}
GROUPS[3000] = [3000, 3050]


def main():
    cats = {}
    for ln in io.open(os.path.join(EV, "night130_judge_categories.txt"), encoding="utf-8"):
        ln = ln.rstrip("\n")
        if not ln.strip() or ln.startswith("#"):
            continue
        head, _, rest = ln.partition("|")
        cats[int(head)] = rest.split()
    cands = json.load(io.open(os.path.join(EV, "night129_candidates.json"), encoding="utf-8"))["candidates"]
    by_rank = {c["rank"]: c for c in cands}
    cache = os.path.join(EV, "night129_dict_cache")

    def safe_name(word):
        return "".join(ch if ch.isascii() or ch.isalnum() else "_" for ch in word)[:24] or "noname"

    def cache_status(rank, word):
        p = os.path.join(cache, "cand_%03d_%s.txt" % (rank, safe_name(word)))
        if not os.path.exists(p):
            return "NOCACHE"
        for ln in io.open(p, encoding="utf-8").read().splitlines()[:5]:
            if ln.startswith("# status"):
                parts = ln.split(None, 3)
                return parts[2] if len(parts) > 2 else ""
        return ""

    n_total = 0
    counts = {}
    for start, parts in GROUPS.items():
        codes = []
        for s in parts:
            codes.extend(cands_rank for cands_rank in [(s + i, code) for i, code in enumerate(cats[s])])
        lines = []
        for rank, code in codes:
            c = by_rank.get(rank)
            if c is None:
                print("[FAIL] rank %d not in candidates" % rank)
                return 2
            st = cache_status(rank, c["word"])
            if code == "Z":
                reason = SPECIAL.get(rank, "作品名辞典のみ")
                if not st.startswith("OK"):
                    print("[FAIL] rank %d coded Z but cache status=%s" % (rank, st))
                    return 2
            else:
                if code not in REASON:
                    print("[FAIL] rank %d bad code %r" % (rank, code))
                    return 2
                if st != "HTTP404":
                    print("[FAIL] rank %d coded %s (404) but cache status=%s" % (rank, code, st))
                    return 2
                reason = REASON[code]
            lines.append("%d|%s|X||||%s" % (rank, c["word"].replace(U7232, U7232_ESC), reason))
            counts[code] = counts.get(code, 0) + 1
        expected = 74 if start == 3000 else 50
        if len(lines) != expected:
            print("[FAIL] start %d: %d lines (expected %d)" % (start, len(lines), expected))
            return 2
        dst = os.path.join(EV, "night129_judge_%03d.txt" % start)
        with io.open(dst, "w", encoding="utf-8", newline="\n") as f:
            f.write("# N130 judge input rank %d-%d (%d lines, all X: dual-evidence gate not met; "
                    "categories per eval/night130_judge_categories.txt; U+7232 written as 6-char escape)\n"
                    % (codes[0][0], codes[-1][0], len(lines)))
            f.write("\n".join(lines) + "\n")
        n_total += len(lines)
        print("written %s: %d lines (rank %d-%d)" % (os.path.basename(dst), len(lines), codes[0][0], codes[-1][0]))
    print("total lines=%d category counts=%s" % (n_total, dict(sorted(counts.items()))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
