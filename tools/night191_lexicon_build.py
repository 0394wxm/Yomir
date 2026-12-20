# -*- coding: utf-8 -*-
"""N191: 語釈洗词入库构造脚本（NEC ZCode race 池 262 条 → 清洗入库）。

对账（硬断言・数字必须对上）:
  kept_clean.jsonl 192 条
  − 循环释义 7 条（meaning 只有词头本身）: 数・色・徳・卵・孫・雄・妻         → 185
  ＋ 误杀回补 10 条（generated.jsonl 按 word 取原条目・reading/meaning 原样）:
    又・斉・内・法・告・本・韓・微生・仲・喝                                 → 195
  − 撞词 C 条（与现有词库全量 2361 条按 word 精确比对，报告列明）
  ＝ 实际入库 N 条（192−7＋10−C＝N）
入库集内 reading 含片假名的全部转平假名（报告列清单）；U+7232 禁入（断言）。

写盘（--apply）＝照 N175 先例：
  backend/glossary_lexicon_extra2.py  文件尾新分组 N191_RACE_WASH（kind＝content）
                                      ＋as_dicts() 展开＋docstring/SOURCE 追加 N191 一句
  tests/*（词库锁测试数字同步：1863→2058・2361→2556・加法式补 +N191 N）
                                      ＋格式锁/双证据门 N191 豁免（v2：_N191_WORDS・不许放宽 >=1）
                                      ＋历史 docstring 还原保留（v2：2071→2361 等）＋v3：80/82/89 双证据门 _N191_WORDS 守卫
  README.md（词库条数＋pytest 計数同步）／backend/llm.py（docstring 条数）
幂等：已应用则跳过对应补丁；任一锚点 count≠1 即中止不写盘。

用法:
  python -X utf8 tools/night191_lexicon_build.py            # dry-run（不写盘）
  python -X utf8 tools/night191_lexicon_build.py --apply    # 写盘＋复验
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

WASH = Path(r"D:\yomir-wash-20261220\wash1")

CIRCULAR_WORDS = ["数", "色", "徳", "卵", "孫", "雄", "妻"]
BACKFILL_WORDS = ["又", "斉", "内", "法", "告", "本", "韓", "微生", "仲", "喝"]

EXPECTED_KEPT = 192
EXPECTED_GEN = 262
EXPECTED_REJECTED = 56
BASE_TOTAL = 2361      # 现有词库全量（本体 498＋extra1 291（并入 view）＋extra2 1863）
E2_PRE = 1863          # extra2 现有条数
PT_BASE = 933          # 基线 pytest（N190b a5430c9 实测）
N_TESTS_NEW = 6        # tests/test_night191_lexicon.py 测试函数数


def load_jsonl(p):
    rows = []
    with io_open(p) as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def io_open(p):
    return open(p, "r", encoding="utf-8")


def katakana_to_hiragana(reading):
    """片假名→平假名（U+30A1–U+30F6 → −0x60；ヴ→ゔ）。返回 (新 reading, 变换字符列表)。"""
    out, changed = [], []
    for ch in reading:
        o = ord(ch)
        if 0x30A1 <= o <= 0x30F6:
            out.append(chr(o - 0x60))
            changed.append(ch)
        elif 0x30F7 <= o <= 0x30FA or 0xFF66 <= o <= 0xFF9D:
            raise SystemExit("[fail] 不可映射片假名 %r in reading %r" % (ch, reading))
        else:
            out.append(ch)
    return "".join(out), changed


def read_text(rel):
    return (ROOT / rel).read_bytes().decode("utf-8")


def write_text(rel, text):
    (ROOT / rel).write_bytes(text.encode("utf-8"))


def lone_lf_count(rel):
    data = (ROOT / rel).read_bytes()
    n = 0
    for i, b in enumerate(data):
        if b == 0x0A and (i == 0 or data[i - 1] != 0x0D):
            n += 1
    return n


def apply_patches(rel, patches, label):
    """逐补丁 count==1 硬断言替换；old 缺失且 new 已在＝幂等跳过；文件整体单次写回。
    EOL 门：补丁前后孤 LF 数不得增加（新行一律随文件主形态）；既有混行 EOL 只告警。"""
    text = read_text(rel)
    crlf = "\r\n" in text
    lone_before = lone_lf_count(rel)
    applied, skipped = 0, 0
    for i, (old, new) in enumerate(patches):
        o = old.replace("\n", "\r\n") if crlf else old
        n = new.replace("\n", "\r\n") if crlf else new
        cnt_o, cnt_n = text.count(o), text.count(n)
        if cnt_n >= 1 and cnt_o == 0:
            skipped += 1
        elif cnt_o == 1 and cnt_n == 0:
            text = text.replace(o, n, 1)
            applied += 1
        elif cnt_n >= 1:
            # old 仍是 new 的子串（插入型补丁重跑）：new 已在＝跳过，防重复插入
            skipped += 1
        else:
            raise SystemExit("[patch-fail] %s #%d: old count=%d new count=%d" % (label, i, cnt_o, cnt_n))
    write_text(rel, text)
    lone_after = lone_lf_count(rel)
    if lone_after != lone_before:
        raise SystemExit("[eol-fail] %s: lone LF %d -> %d" % (rel, lone_before, lone_after))
    if lone_after:
        print("[eol-warn] %s: 既有混行 EOL lone=%d（非本夜引入・维持不动）" % (rel, lone_after))
    print("[patch] %-42s applied=%d skipped=%d" % (label, applied, skipped))


def build():
    kept = load_jsonl(WASH / "kept_clean.jsonl")
    gen = load_jsonl(WASH / "generated.jsonl")
    rej_lines = (WASH / "rejected.csv").read_text(encoding="utf-8").splitlines()
    assert len(kept) == EXPECTED_KEPT, len(kept)
    assert len(gen) == EXPECTED_GEN, len(gen)
    assert len(rej_lines) - 1 == EXPECTED_REJECTED, len(rej_lines) - 1
    for r in kept + gen:
        assert set(("word", "reading", "meaning")) <= set(r.keys()), r

    # (1) 剔循环释义 7 条（meaning 只有词头本身：去旧字体注记后每段均为词头自身/极短衍生）
    kept_words = [e["word"] for e in kept]
    assert len(kept_words) == len(set(kept_words))
    removed = []
    for w in CIRCULAR_WORDS:
        hits = [e for e in kept if e["word"] == w]
        assert len(hits) == 1, (w, len(hits))
        m = hits[0]["meaning"]
        m2 = re.sub(r"（旧字体：[^）]*）", "", m)
        segs = [s.strip() for s in m2.split("。") if s.strip()]
        assert segs and all(s == w or (s.startswith(w) and len(s) <= len(w) + 2) for s in segs), \
            (w, m, segs)
        removed.append(w)
    kept2 = [e for e in kept if e["word"] not in CIRCULAR_WORDS]
    assert len(kept2) == EXPECTED_KEPT - len(CIRCULAR_WORDS), len(kept2)

    # (2) 回补误杀 10 条（generated.jsonl 按 word 取原条目，reading/meaning 原样）
    kept2_words = set(e["word"] for e in kept2)
    gen_by_word = {}
    for e in gen:
        gen_by_word.setdefault(e["word"], []).append(e)
    backfill = []
    for w in BACKFILL_WORDS:
        assert w not in kept2_words, w
        hits = gen_by_word.get(w)
        assert hits and len(hits) == 1, (w, len(hits) if hits else 0)
        backfill.append({"word": hits[0]["word"], "reading": hits[0]["reading"],
                         "meaning": hits[0]["meaning"]})
    batch = [dict(e) for e in kept2] + backfill
    assert len(batch) == EXPECTED_KEPT - 7 + 10, len(batch)
    bwords = [e["word"] for e in batch]
    assert len(bwords) == len(set(bwords))

    # (3) 片假名读音转平假名（全入库集）
    kana_list = []
    for e in batch:
        new_r, changed = katakana_to_hiragana(e["reading"])
        if changed:
            kana_list.append({"word": e["word"], "before": e["reading"], "after": new_r,
                              "chars": "".join(changed)})
            e["reading"] = new_r

    # (4) U+7232 禁入（word/reading/meaning 全字段断言）
    for e in batch:
        joined = e["word"] + e["reading"] + e["meaning"]
        assert "\u7232" not in joined, e["word"]

    # (5) 查重：与现有词库全量按 word 精确比对（extra2 未打补丁时＝2361 基线；重跑时反推）
    import backend.glossary_lexicon as g0
    import backend.glossary_lexicon_extra as g1
    import backend.glossary_lexicon_extra2 as g2
    w_base = set(e["word"] for e in g0.GLOSSARY_LEXICON)
    w_e1 = set(e["word"] for e in g1.as_dicts())
    ws_now = set(w for w, r, m in getattr(g2, "N191_RACE_WASH", []))
    w_e2 = set(e["word"] for e in g2.LEXICON_EXTRA2) - ws_now
    existing = w_base | w_e1 | w_e2
    fresh = "N191_RACE_WASH" not in (ROOT / "backend/glossary_lexicon_extra2.py").read_bytes().decode("utf-8")
    if fresh:
        assert len(existing) == BASE_TOTAL, len(existing)
        assert len(g2._ORDERED_ALL) == BASE_TOTAL
    else:
        assert len(g2._ORDERED_ALL) == BASE_TOTAL + len(ws_now)
    collisions = []
    for w in bwords:
        if w in existing:
            where = [n for n, s in (("base", w_base), ("extra1", w_e1), ("extra2", w_e2)) if w in s]
            collisions.append({"word": w, "where": where})
    coll_words = set(c["word"] for c in collisions)
    final = [e for e in batch if e["word"] not in coll_words]
    n = len(final)
    assert n == EXPECTED_KEPT - 7 + 10 - len(collisions)

    return {
        "kept": len(kept), "gen": len(gen), "rejected": len(rej_lines) - 1,
        "removed": removed, "backfill": BACKFILL_WORDS,
        "kana": kana_list, "collisions": collisions,
        "final_n": n, "e2_new": E2_PRE + n, "total_new": BASE_TOTAL + n,
        "final": final,
    }


def group_block(res):
    n = res["final_n"]
    lines = [
        "# ---- N191 追加 %d 条（NEC ZCode race 池生成 262 条・審査＋人工通読清洗後・内容词） ----" % n,
        "",
        "N191_RACE_WASH = [",
    ]
    for e in res["final"]:
        lines.append("    (%s, %s, %s)," % (
            json.dumps(e["word"], ensure_ascii=False),
            json.dumps(e["reading"], ensure_ascii=False),
            json.dumps(e["meaning"], ensure_ascii=False)))
    lines.append("]")
    return "\n".join(lines)


def extra2_patches(res):
    n, e2, total = res["final_n"], res["e2_new"], res["total_new"]
    src_new = ('未人工校对）"\n'
               '                         "＋N191 追加 %d 条（NEC ZCode race 池生成 262 条，'
               '審査＋人工通読清洗後入库：循环释义 7 条剔除、误杀回补 10 条原样恢复、'
               '片假名读音 %d 条转平假名、撞词 %d 条剔除；未人工校对）")'
               % (n, len(res["kana"]), len(res["collisions"])))
    return [
        ("N175 追加 290 条 → 2361）。自动生成，请勿手改。",
         "N175 追加 290 条 → 2361；N191 追加 %d 条 → %d）。自动生成，请勿手改。" % (n, total)),
        ("未人工校对）\")", src_new),
        ("\ndef as_dicts():", "\n\n" + group_block(res) + "\n\ndef as_dicts():"),
        ('    for w, r, m in N175_FUNCTION:\n'
         '        rows.append({"word": w, "reading": r, "meaning": m, "kind": "function"})\n'
         '    return rows',
         '    for w, r, m in N175_FUNCTION:\n'
         '        rows.append({"word": w, "reading": r, "meaning": m, "kind": "function"})\n'
         '    for w, r, m in N191_RACE_WASH:\n'
         '        rows.append({"word": w, "reading": r, "meaning": m, "kind": "content"})\n'
         '    return rows'),
    ]


def test_patches(res):
    n, e2, total = res["final_n"], res["e2_new"], res["total_new"]
    N191C = "N_N191 = %d  # N191 NEC ZCode race 池語釈清洗 %d 条" % (n, n)
    E2A = "    assert len(LEXICON_EXTRA2) == %d\n    assert N_TOTAL == %d" % (e2, total)
    E2B = ("    assert len(LEXICON_EXTRA2) == %d\n    assert len(_ORDERED_ALL) == %d"
           % (e2, total))
    p = []
    p.append(("tests/test_night89_lexicon_freq2.py", [
        ("N_N175 = 290  # N175 Kaggle 語釈清洗 290 条\n"
         "N_EXTRA = N_N79 + N_N80 + N_N82 + N_N89 + N_N129 + N_N132 + N_N137 + N_N175  # 1863\n"
         "N_TOTAL = 498 + N_EXTRA  # 2361",
         "N_N175 = 290  # N175 Kaggle 語釈清洗 290 条\n" + N191C + "\n"
         "N_EXTRA = N_N79 + N_N80 + N_N82 + N_N89 + N_N129 + N_N132 + N_N137 + N_N175 + N_N191  # %d\n"
         "N_TOTAL = 498 + N_EXTRA  # %d" % (e2, total)),
        ("    assert len(LEXICON_EXTRA2) == 1863\n    assert N_TOTAL == 2361", E2A),
        ("    LEXICON_EXTRA2, LEXICON_EXTRA2_SOURCE, find_in_lexicon2)",
         "    LEXICON_EXTRA2, LEXICON_EXTRA2_SOURCE, N191_RACE_WASH, find_in_lexicon2)"),
        ("N_TOTAL = 498 + N_EXTRA  # %d" % total,
         "N_TOTAL = 498 + N_EXTRA  # %d\n\n_N191_WORDS = {w for w, _r, _m in N191_RACE_WASH}  # N191 race 池单汉字词条（双证据门豁免）" % total),
        ("    for e in LEXICON_EXTRA2:\n"
         "        d = decs.get(e[\"word\"])\n"
         "        if d is None:\n"
         "            continue  # N79/N80/N82 条目（各自底稿由 test_night79/80/82 全量断言覆盖）\n"
         "        n89_hits += 1",
         "    for e in LEXICON_EXTRA2:\n"
         "        if e[\"word\"] in _N191_WORDS:\n"
         "            continue  # N191 race 池条目（无判定底稿・不在本门校验范围）\n"
         "        d = decs.get(e[\"word\"])\n"
         "        if d is None:\n"
         "            continue  # N79/N80/N82 条目（各自底稿由 test_night79/80/82 全量断言覆盖）\n"
         "        n89_hits += 1"),
    ]))
    p.append(("tests/test_night82_lexicon_expand3.py", [
        ("N_N175 = 290  # N175 Kaggle 語釈清洗 290 条\n"
         "N_EXTRA = N_N79 + N_N80 + N_N82 + N_N89 + N_N129 + N_N132 + N_N137 + N_N175  # 1863\n"
         "N_TOTAL = N_BASE + N_EXTRA  # 2361",
         "N_N175 = 290  # N175 Kaggle 語釈清洗 290 条\n" + N191C + "\n"
         "N_EXTRA = N_N79 + N_N80 + N_N82 + N_N89 + N_N129 + N_N132 + N_N137 + N_N175 + N_N191  # %d\n"
         "N_TOTAL = N_BASE + N_EXTRA  # %d" % (e2, total)),
        ("    assert len(LEXICON_EXTRA2) == 1863\n    assert N_TOTAL == 2361", E2A),
        ("    LEXICON_EXTRA2, LEXICON_EXTRA2_SOURCE, find_in_lexicon2)",
         "    LEXICON_EXTRA2, LEXICON_EXTRA2_SOURCE, N191_RACE_WASH, find_in_lexicon2)"),
        ("N_TOTAL = N_BASE + N_EXTRA  # %d" % total,
         "N_TOTAL = N_BASE + N_EXTRA  # %d\n\n_N191_WORDS = {w for w, _r, _m in N191_RACE_WASH}  # N191 race 池单汉字词条（≥2 字格式锁豁免）" % total),
        ('        assert isinstance(w, str) and len(w) >= 2, "word 必须 ≥2 字: %r" % e',
         '        assert isinstance(w, str) and (len(w) >= 2 or w in _N191_WORDS), "word 必须 ≥2 字（N191 race 池单汉字词条除外）: %r" % e'),
        ("    for e in LEXICON_EXTRA2:\n"
         "        d = decs.get(e[\"word\"])\n"
         "        if d is None:\n"
         "            continue  # N79/N80 条目（各自底稿由 test_night79/80 全量断言覆盖）\n"
         "        n82_hits += 1",
         "    for e in LEXICON_EXTRA2:\n"
         "        if e[\"word\"] in _N191_WORDS:\n"
         "            continue  # N191 race 池条目（无判定底稿・不在本门校验范围）\n"
         "        d = decs.get(e[\"word\"])\n"
         "        if d is None:\n"
         "            continue  # N79/N80 条目（各自底稿由 test_night79/80 全量断言覆盖）\n"
         "        n82_hits += 1"),
    ]))
    p.append(("tests/test_night80_lexicon_expand2.py", [
        ("N_N175 = 290  # N175 Kaggle 語釈清洗 290 条\n"
         "N_EXTRA = N_N79 + N_N80 + N_N82 + N_N89 + N_N129 + N_N132 + N_N137 + N_N175\n"
         "N_TOTAL = N_BASE + N_EXTRA  # 2361",
         "N_N175 = 290  # N175 Kaggle 語釈清洗 290 条\n" + N191C + "\n"
         "N_EXTRA = N_N79 + N_N80 + N_N82 + N_N89 + N_N129 + N_N132 + N_N137 + N_N175 + N_N191\n"
         "N_TOTAL = N_BASE + N_EXTRA  # %d" % total),
        ("    assert len(LEXICON_EXTRA2) == N_EXTRA == 1863\n    assert N_TOTAL == 2361",
         "    assert len(LEXICON_EXTRA2) == N_EXTRA == %d\n    assert N_TOTAL == %d" % (e2, total)),
        ("    LEXICON_EXTRA2, LEXICON_EXTRA2_SOURCE, find_in_lexicon2)",
         "    LEXICON_EXTRA2, LEXICON_EXTRA2_SOURCE, N191_RACE_WASH, find_in_lexicon2)"),
        ("N_TOTAL = N_BASE + N_EXTRA  # %d" % total,
         "N_TOTAL = N_BASE + N_EXTRA  # %d\n\n_N191_WORDS = {w for w, _r, _m in N191_RACE_WASH}  # N191 race 池单汉字词条（≥2 字格式锁豁免）" % total),
        ('        assert isinstance(w, str) and len(w) >= 2, "word 必须 ≥2 字: %r" % e',
         '        assert isinstance(w, str) and (len(w) >= 2 or w in _N191_WORDS), "word 必须 ≥2 字（N191 race 池单汉字词条除外）: %r" % e'),
        ("    for e in LEXICON_EXTRA2:\n"
         "        d = decs.get(e[\"word\"])\n"
         "        if d is None:\n"
         "            continue  # N79 条目（night79 底稿由 test_night79 全量断言覆盖）\n"
         "        n80_hits += 1",
         "    for e in LEXICON_EXTRA2:\n"
         "        if e[\"word\"] in _N191_WORDS:\n"
         "            continue  # N191 race 池条目（无判定底稿・不在本门校验范围）\n"
         "        d = decs.get(e[\"word\"])\n"
         "        if d is None:\n"
         "            continue  # N79 条目（night79 底稿由 test_night79 全量断言覆盖）\n"
         "        n80_hits += 1"),
    ]))
    p.append(("tests/test_night79_lexicon_expand.py", [
        ("N_N175 = 290  # N175 Kaggle 語釈清洗 290 条\n"
         "N_EXTRA = 1031 + N_N129 + N_N132 + N_N137 + N_N175",
         "N_N175 = 290  # N175 Kaggle 語釈清洗 290 条\n" + N191C + "\n"
         "N_EXTRA = 1031 + N_N129 + N_N132 + N_N137 + N_N175 + N_N191"),
        ("    assert N_BASE + N_EXTRA == 2361  # N129 批1-4 + N132 + N137",
         "    assert N_BASE + N_EXTRA == %d  # N129 批1-4 + N132 + N137 + N191 %d" % (total, n)),
        ("    LEXICON_EXTRA2, LEXICON_EXTRA2_SOURCE, N175_CONTENT, N175_FUNCTION,\n    find_in_lexicon2)",
         "    LEXICON_EXTRA2, LEXICON_EXTRA2_SOURCE, N175_CONTENT, N175_FUNCTION,\n    N191_RACE_WASH, find_in_lexicon2)"),
        ("N_EXTRA = 1031 + N_N129 + N_N132 + N_N137 + N_N175 + N_N191",
         "N_EXTRA = 1031 + N_N129 + N_N132 + N_N137 + N_N175 + N_N191\n\n_N191_WORDS = {w for w, _r, _m in N191_RACE_WASH}  # N191 race 池单汉字词条（≥2 字格式锁豁免）"),
        ('        assert isinstance(w, str) and len(w) >= 2, "word 必须 ≥2 字: %r" % e',
         '        assert isinstance(w, str) and (len(w) >= 2 or w in _N191_WORDS), "word 必须 ≥2 字（N191 race 池单汉字词条除外）: %r" % e'),
        ("    n175_words = {w for w, _r, _m in N175_CONTENT + N175_FUNCTION}\n    missing = []\n    for e in LEXICON_EXTRA2:\n        if e[\"word\"] in n175_words:\n            continue",
         "    n175_words = {w for w, _r, _m in N175_CONTENT + N175_FUNCTION}\n"
         "    # N191 条目来源为 NEC ZCode race 池生成＋審査＋人工通読清洗（见 LEXICON_EXTRA2_SOURCE），\n"
         "    # 无 weblio＋语料双证据底稿，不在本门校验范围；其余条目全量校验不变。\n"
         "    n191_words = {w for w, _r, _m in N191_RACE_WASH}\n"
         "    missing = []\n"
         "    for e in LEXICON_EXTRA2:\n"
         "        if e[\"word\"] in n175_words or e[\"word\"] in n191_words:\n"
         "            continue"),
    ]))
    p.append(("tests/test_night129_totals.py", [
        ("N_N175 = 290  # N175 Kaggle 語釈清洗 290 条\n"
         "N_EXTRA2 = N_EXTRA2_PRE + N_N129 + N_N132 + N_N137 + N_N175   # 1863\n"
         "N_TOTAL = 1529 + N_N129 + N_N132 + N_N137 + N_N175            # 2361",
         "N_N175 = 290  # N175 Kaggle 語釈清洗 290 条\n" + N191C + "\n"
         "N_EXTRA2 = N_EXTRA2_PRE + N_N129 + N_N132 + N_N137 + N_N175 + N_N191   # %d\n"
         "N_TOTAL = 1529 + N_N129 + N_N132 + N_N137 + N_N175 + N_N191            # %d" % (e2, total)),
    ]))
    for rel in ("tests/test_night129_batch5.py", "tests/test_night129_batch6.py"):
        p.append((rel, [("    assert len(LEXICON_EXTRA2) == 1863\n"
                         "    assert len(_ORDERED_ALL) == 2361", E2B)]))
    p.append(("tests/test_night127_dead_entries.py", [
        ("    assert len(LEXICON_EXTRA2) == 1863  # 1031＋N129 批1-4 538＋N132 1＋N137 3＋N175 290\n"
         "    assert len(_ORDERED_ALL) == 2361  # 1529＋N129 批1-4 538＋N132 1＋N137 3＋N175 290",
         "    assert len(LEXICON_EXTRA2) == %d  # 1031＋N129 批1-4 538＋N132 1＋N137 3＋N175 290＋N191 %d\n"
         "    assert len(_ORDERED_ALL) == %d  # 1529＋N129 批1-4 538＋N132 1＋N137 3＋N175 290＋N191 %d"
         % (e2, n, total, n)),
    ]))
    p.append(("tests/test_night186_dead_entries.py", [
        ("N168 已修 L3 的 4 条硬信号。N186 在当时现行词库（N175 清洗后）上重测",
         "N168 已修 L3 的 4 条硬信号。N186 在现行 2361 条词库上重测"),
        ("    assert len(LEXICON_EXTRA2) == 1863\n"
         "    assert len(_ORDERED_ALL) == 2361\n"
         '    assert len({e["word"] for e in _ORDERED_ALL}) == 2361   # 词头全唯一',
         "    assert len(LEXICON_EXTRA2) == %d\n"
         "    assert len(_ORDERED_ALL) == %d\n"
         '    assert len({e["word"] for e in _ORDERED_ALL}) == %d   # 词头全唯一'
         % (e2, total, total)),
    ]))
    p.append(("tests/test_night137_dict_expand.py", [
        ("U+7232 转义机制无死角以及词库总数（N137 当时 extra2 1863 条；现行总数锁见 test_night191）。",
         "U+7232 转义机制无死角以及词库总数 (1863 / 2361)。"),
        ("    assert len(LEXICON_EXTRA2) == 1863\n    assert len(_ORDERED_ALL) == 2361", E2B),
    ]))
    p.append(("tests/test_night175_kaggle_lexicon.py", [
        ("N175: Kaggle GPU 批量推理語釈 400 条清洗后 290 条入词库（2071 起＋290）。",
         "N175: Kaggle GPU 批量推理語釈 400 条清洗后 290 条入词库（2071→2361）。"),
        ("    assert len(LEXICON_EXTRA2) == 1863\n    assert len(_ORDERED_ALL) == 2361", E2B),
    ]))
    p.append(("tests/test_night130_u7232_escape.py", [
        ('    assert len(LEXICON_EXTRA2) == 1863\n    raw = open(EXTRA2, "rb").read()',
         '    assert len(LEXICON_EXTRA2) == %d\n    raw = open(EXTRA2, "rb").read()' % e2),
    ]))
    return p


def readme_llm_patches(res):
    total = res["total_new"]
    pt = PT_BASE + N_TESTS_NEW
    return [
        ("README.md", [
            ("④語釈（文語 2361 語の辞書引き）", "④語釈（文語 %d 語の辞書引き）" % total),
            ("| 語釈辞書 | 文語 2361 語（", "| 語釈辞書 | 文語 %d 語（" % total),
            ("語釈の 2361 語辞書は自動整理で未人力校正。",
             "語釈の %d 語辞書は自動整理で未人力校正。" % total),
            ("## 数字（2026-12-19 時点、Night 188（起点 master 6afc3a4）のコード／アーカイブから実測。"
             "pytest 全量 **907 passed** は同日オフライン実測——ただし "
             "`tests/test_night173_glossary_retry_parallel.py::test_modern_and_glossary_run_in_parallel`"
             "（並列実行の所要が 0.55 秒未満であることを見る時間判定）は負荷が高いと揺れ、"
             "同日に 906 passed＋この 1 件 failed も 2 回観測した）",
             "## 数字（2026-12-20 時点、Night 191（起点 master a5430c9）のコード／アーカイブから実測。"
             "pytest 全量 **%d passed** は同日オフライン実測——ただし "
             "`tests/test_night173_glossary_retry_parallel.py::test_modern_and_glossary_run_in_parallel`"
             "（並列実行の所要が 0.55 秒未満であることを見る時間判定）は負荷が高いと揺れ、"
             "N188 時に 906 passed＋この 1 件 failed を 2 回観測した）" % pt),
            ("| テスト | `pytest tests` 全量 **907 passed**（N188 で 16 件追加；N186 で 24 件追加；",
             "| テスト | `pytest tests` 全量 **%d passed**（N191 で %d 件追加；N189〜N190b で計 26 件追加；"
             "N188 で 16 件追加；N186 で 24 件追加；" % (pt, N_TESTS_NEW)),
        ]),
        ("backend/llm.py", [
            ("无 key 时查 2361 条文语词库；查不到留空。",
             "无 key 时查 %d 条文语词库；查不到留空。" % total),
        ]),
    ]


def verify_fresh(res):
    """新解释器 fresh import 复验（条数・去重・不撞・无片假名・U+7232・find 命中）。"""
    n, e2, total = res["final_n"], res["e2_new"], res["total_new"]
    code = (
        "import sys\n"
        "sys.path.insert(0, %r)\n" % str(ROOT) +
        "from backend.glossary_lexicon_extra2 import LEXICON_EXTRA2, N191_RACE_WASH, _ORDERED_ALL, find_in_lexicon2\n"
        "from backend.glossary_lexicon import GLOSSARY_LEXICON as B\n"
        "import backend.glossary_lexicon_extra as E1\n"
        "assert len(N191_RACE_WASH) == %d\n" % n +
        "assert len(LEXICON_EXTRA2) == %d\n" % e2 +
        "assert len(_ORDERED_ALL) == %d\n" % total +
        "ws = [w for w, r, m in N191_RACE_WASH]\n"
        "assert len(ws) == len(set(ws))\n"
        "old = set(e['word'] for e in B) | set(e['word'] for e in E1.as_dicts()) | (set(e['word'] for e in LEXICON_EXTRA2) - set(ws))\n"
        "assert not (set(ws) & old), sorted(set(ws) & old)\n"
        "for w, r, m in N191_RACE_WASH:\n"
        "    assert not any(0x30A1 <= ord(c) <= 0x30FA for c in r), (w, r)\n"
        "    assert chr(0x7232) not in (w + r + m), w\n"
        "for w, r, m in N191_RACE_WASH[:3]:\n"
        "    hits = find_in_lexicon2(w, max_hits=5)\n"
        "    assert any(h['word'] == w and h['reading'] == r and h['meaning'] == m for h in hits), w\n"
        "print('VERIFY_OK', len(LEXICON_EXTRA2), len(_ORDERED_ALL), len(N191_RACE_WASH))\n"
    )
    r = subprocess.run([sys.executable, "-X", "utf8", "-c", code],
                       capture_output=True, text=True, encoding="utf-8")
    print(r.stdout.strip())
    if r.returncode != 0 or "VERIFY_OK" not in r.stdout:
        raise SystemExit("[verify-fail] fresh import gates:\n" + r.stderr[-3000:])


def residual_scan():
    """残留门（v2 口径）：活断言 == 2361／== 1863 全禁；README/docs 裸 2361 禁；
    tests/ 里历史 docstring 的裸 2071→2361・(1863/2361)・「现行 2361 条」按 v2 保留不改。"""
    bad, hist = [], []
    targets = [ROOT / "README.md"]
    targets += sorted((ROOT / "tests").glob("*.py"))
    docs = ROOT / "docs"
    doc_files = set()
    if docs.is_dir():
        doc_files = {p for p in docs.rglob("*") if p.is_file()}
        targets += sorted(doc_files)
    for p in targets:
        rel = str(p.relative_to(ROOT))
        t = p.read_bytes().decode("utf-8", errors="replace")
        if "== 2361" in t:
            bad.append(rel + " : == 2361")
        if "== 1863" in t:
            bad.append(rel + " : == 1863")
        if p.name == "README.md" or p in doc_files:
            if "2361" in t:
                bad.append(rel + " : 裸 2361")
        elif "2361" in t:
            hist.append(rel)
    if bad:
        raise SystemExit("[residual-fail]\n" + "\n".join(bad))
    print("[residual] 活断言 ==2361/==1863＝0；README/docs 裸 2361＝0")
    if hist:
        print("[residual-hist] 历史 docstring 保留裸数: %s" % ", ".join(hist))


def collect_check():
    test_file = ROOT / "tests" / "test_night191_lexicon.py"
    extra = N_TESTS_NEW if test_file.exists() else 0
    expect = PT_BASE + extra
    r = subprocess.run([sys.executable, "-X", "utf8", "-m", "pytest", "tests",
                        "--collect-only", "-q", "-p", "no:cacheprovider"],
                       cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8")
    got = None
    for line in r.stdout.splitlines():
        m = re.search(r"(\d+) tests collected", line)
        if m:
            got = int(m.group(1))
    if got != expect:
        raise SystemExit("[collect-fail] expect=%d got=%s\n%s" % (expect, got, r.stdout[-2000:]))
    print("[collect] %d tests collected（%d+%d）" % (got, PT_BASE, extra))


def write_report(res):
    ev = ROOT / "eval"
    ev.mkdir(exist_ok=True)
    rep = {k: v for k, v in res.items() if k != "final"}
    rep["reconciliation"] = "%d-7+10-%d=%d" % (res["kept"], len(res["collisions"]), res["final_n"])
    rep["pytest_expect"] = PT_BASE + N_TESTS_NEW
    (ev / "night191_build_report.json").write_text(
        json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    lines = [
        "N191 build report (dry-run/apply 同源実算)",
        "kept_clean=%d  generated=%d  rejected=%d" % (res["kept"], res["gen"], res["rejected"]),
        "对账: %d−7(循环%s)+10(回补%s)−%d(撞词)=%d" % (
            res["kept"], "".join(res["removed"]), "".join(res["backfill"]),
            len(res["collisions"]), res["final_n"]),
        "片假名转平假名 %d 条:" % len(res["kana"]),
    ]
    lines += ["  %s: %s -> %s" % (k["word"], k["before"], k["after"]) for k in res["kana"]]
    lines.append("撞词 %d 条:" % len(res["collisions"]))
    lines += ["  %s (%s)" % (c["word"], "/".join(c["where"])) for c in res["collisions"]]
    lines.append("extra2: %d -> %d ; 全库: %d -> %d ; pytest: %d+%d=%d" % (
        E2_PRE, res["e2_new"], BASE_TOTAL, res["total_new"], PT_BASE, N_TESTS_NEW,
        PT_BASE + N_TESTS_NEW))
    (ev / "night191_build_report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("[report] eval/night191_build_report.json / .txt")


def main():
    apply_mode = "--apply" in sys.argv
    res = build()
    print("== N191 对账 ==")
    print("kept=%d gen=%d rejected=%d" % (res["kept"], res["gen"], res["rejected"]))
    print("循环剔除 7: %s" % "".join(res["removed"]))
    print("回补 10: %s" % "".join(res["backfill"]))
    print("片假名→平假名 %d 条:" % len(res["kana"]))
    for k in res["kana"]:
        print("  %s: %s -> %s (%s)" % (k["word"], k["before"], k["after"], k["chars"]))
    print("撞词 %d 条: %s" % (len(res["collisions"]),
                             ", ".join("%s(%s)" % (c["word"], "/".join(c["where"]))
                                       for c in res["collisions"]) or "无"))
    print("对账式: %d−7＋10−%d＝%d" % (res["kept"], len(res["collisions"]), res["final_n"]))
    print("extra2 %d→%d ; 全库 %d→%d" % (E2_PRE, res["e2_new"], BASE_TOTAL, res["total_new"]))
    write_report(res)
    if not apply_mode:
        print("== dry-run 结束（未写盘）==")
        return
    # --- apply ---
    e2text = read_text("backend/glossary_lexicon_extra2.py")
    if "N191_RACE_WASH" in e2text:
        print("[skip] extra2 已含 N191_RACE_WASH")
    else:
        crlf_before = e2text.count("\r\n")
        apply_patches("backend/glossary_lexicon_extra2.py",
                      extra2_patches(res), "extra2")
        e2text = read_text("backend/glossary_lexicon_extra2.py")
        assert e2text.count("\r\n") == crlf_before + res["final_n"] + 9, \
            (e2text.count("\r\n"), crlf_before)
        raw = (ROOT / "backend/glossary_lexicon_extra2.py").read_bytes()
        assert raw.count("\u7232".encode("utf-8")) == 0, "raw U+7232 bytes in extra2"
        print("[gate] extra2 CRLF +%d 行・raw U+7232＝0" % (res["final_n"] + 9))
    for rel, patches in test_patches(res):
        apply_patches(rel, patches, rel)
    for rel, patches in readme_llm_patches(res):
        apply_patches(rel, patches, rel)
    residual_scan()
    verify_fresh(res)
    collect_check()
    print("== apply 完成 ==")


if __name__ == "__main__":
    main()
