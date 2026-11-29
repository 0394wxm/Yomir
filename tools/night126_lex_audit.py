# -*- coding: utf-8 -*-
"""night126_lex_audit.py — N126 旧账拍板群决策夜：词库逐項在庫核（assert-only・不写归档）。

N124 §4.2 旧账 #1〜#8 の現状確認（任務書②「先定现状，再列選肢」）：
  在庫内／已排除＝词库 import 実測（night102_sim S3 gate 同式）＋各夜 excluded.json／
  decisions 判定底稿との対照。任務書「禁猜」→ 全部機械実測：
  - #1 N79 同語彙 3＋Wikipedia 8：在庫確認＋decisions 底稿 verdict/证据種対照
  - #2 N80 Wikipedia-only 4：排除確認（night80_excluded.json reason 転記）
  - #3 N82 Wikipedia-only 20：同款（night82_excluded.json）
  - #4 N89 Wikipedia-only 10＋未許可専門辞書（報告列挙 18 語）：同款（night89_excluded.json）
  - #5 死条目 5：在庫確認＋golden_8165 語形 0 命中の再実測（N76 §3.3 記録の機械再確認）
  - #6 玷く（idx 135）：本体 135 番在庫＋reading/meaning 現値転記＋語料行実在
  - #7 活用形展开：find_in_lexicon2 連用形不命中の再現＝未実施確認（N75 §3-3・N77 §6）
  - #8 N77 §5 六处：词庫現値が N77 §1.1 修後値と一致（処理済の機械確認）
出力: eval/night126_lex_audit.json＋night126_lex_audit.txt（UTF-8 落盘）。
exit 0＝全 assert 通過／2＝assert 失敗。backend・tests・归档・README 不触碰。
U+7232 字形防护：本工具は U+7232 を含まない（生成文裸字形禁止＝N124 坑位継承）。
"""
import glob
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
EV = os.path.join(ROOT, "eval")

OUT = {"script": "tools/night126_lex_audit.py", "night": 126,
       "mode": "旧账拍板群决策夜・词庫逐項在庫核（assert-only・不写归档）",
       "verdict": None, "fails": [], "items": {}}
FAILS = []


def gate(cond, msg):
    if not cond:
        FAILS.append(msg)
    return bool(cond)


def load_excluded(night):
    doc = json.load(open(os.path.join(EV, "night%s_excluded.json" % night),
                         encoding="utf-8"))
    rows = doc["excluded"]
    gate(len(rows) == EXPECTED_EXCLUDED_N[night],
         "night%s excluded.json 总数 %d != %d" % (night, len(rows), EXPECTED_EXCLUDED_N[night]))
    return {e["word"]: e for e in rows}, rows


EXPECTED_EXCLUDED_N = {"79": 179, "80": 239, "82": 250, "89": 270}

# ---- 各群の名清单（源＝各 REPORT 文章＋excluded.json 対照済み）----
N79_HOMO3 = ["而る後", "而ち", "何如"]                     # 同語彙路子（語形 weblio 404・ありのまま記録）
N79_WIKI8 = ["昭王", "秦王", "景公", "恵王", "司馬法", "鮑叔", "玉関", "十万"]  # Wikipedia 7＋Wiktionary 1
N80_W4 = ["令尹", "元王", "宰我", "大象"]
N82_W20 = ["斉王", "昌意", "江城", "江声", "江海", "清江", "終南", "趙王", "高辛", "高樹",
           "黄鶴", "武城", "武陵", "司馬穣苴", "李将軍", "公子糾", "夏后氏", "飛将", "桑乾", "尾生"]
N89_W10 = ["一経", "上六", "上将", "予譲", "劉氏", "北人", "太清", "南斗", "宣王", "小白"]
# N89 §1.3「未許可専門辞典のみ」列挙 18 語（7 辞書種）。任務書「9」＝N89 §3 内訳行の値
# （sense-mismatch 27 と分離した部分集合行）——実測対象＝報告列挙 18 語（REPORT §2/§4 に注記）。
N89_DICT18 = ["南湖", "城池", "北門", "十里", "堂前", "大林", "原上", "国門",
              "三勝", "五火", "六四", "六寸", "夷道", "居延", "共工", "大尊", "人未", "三山"]
DEAD5 = ["鼓腹撃壌", "三人虎", "\u386f", "食ぶ", "孟母断機"]   # \u386f＝㡯（U+386F・字形裸書き回避）
# N77 §5 六处（idx＝N75/N77 記録の本体 GLOSSARY_LEXICON 位置）：
# (词形, idx, reading 必須値, meaning 必須部分列, meaning 禁止部分列)
SIX = [("乃ち", 0, "すなわち", ["すなわち。あるいは「そこで」。"], ["そのまま"]),
       ("孰", 43, "いずれ・たれ", ["「孰れか」＝どちらが。また「孰か」＝誰が（反語）"], ["比況"]),
       ("牧す", 69, "ぼくす", ["飼う・牧す（牛馬を）。"], []),
       ("大いに", 26, "おおいに", ["はなはだ。"], ["大きく"]),
       ("一朝一夕", 115, "いっちょういっせき", ["一夜両日ではない", "坤文言"], ["系辞", "两"]),
       ("利し", 185, "とし", ["鋭い（「矛の利」＝矛の鋭さ）。"], ["有利だ"])]


def main():
    # ---------- S3 词库 gate（night102_sim 同式） ----------
    import backend.glossary_lexicon as gl
    import backend.glossary_lexicon_extra as gle
    import backend.glossary_lexicon_extra2 as gle2
    core_n = len(gl.GLOSSARY_LEXICON)
    old_n = getattr(gl, "_OLD_SIZE", None)
    extra_n = len(gle.as_dicts())
    ex2_n = len(gle2.LEXICON_EXTRA2)
    ordered_n = len(gle2._ORDERED_ALL)
    ok = gate(old_n == 209 and core_n == 500 and extra_n == 291 and ex2_n == 1031
              and ordered_n == 1531,
              "词库实测 %s != 209+291+1031=1531"
              % {"core": core_n, "old": old_n, "extra": extra_n, "extra2": ex2_n, "ordered": ordered_n})
    OUT["lexicon"] = {"core": core_n, "core_old_size": old_n, "extra": extra_n,
                      "extra2": ex2_n, "ordered_all": ordered_n, "gate": ok}

    stock = {}
    for e in gl.GLOSSARY_LEXICON:
        stock.setdefault(e["word"], []).append(("core", e))
    for e in gle2.LEXICON_EXTRA2:
        stock.setdefault(e["word"], []).append(("extra2", e))

    ex_map = {}
    ex_rows = {}
    for n in ("79", "80", "82", "89"):
        ex_map[n], ex_rows[n] = load_excluded(n)

    # ---------- #1 N79 同語彙 3＋Wikipedia 8（已入库→在庫確認） ----------
    decisions = {}
    for f in glob.glob(os.path.join(EV, "night79_decisions_*.json")):
        d = json.load(open(f, encoding="utf-8"))
        items = d if isinstance(d, list) else d.get("decisions", [])
        for e in items:
            decisions[e["word"]] = e
    item1 = {"group": "N79 同語彙 3＋Wikipedia 8（已入库）", "homo3": [], "wiki8": []}
    for w in N79_HOMO3:
        ok_stock = gate(w in stock, "#1 N79 同語彙 %s 在庫外" % w)
        dec = decisions.get(w)
        ok_dec = gate(dec is not None and dec.get("verdict") == "include",
                      "#1 N79 同語彙 %s decisions verdict != include" % w)
        ev = (dec or {}).get("dict_evidence", "")
        ok_ev = gate("404" in ev, "#1 N79 同語彙 %s dict_evidence に 404 記録なし" % w)
        item1["homo3"].append({"word": w, "reading": (stock[w][0][1]["reading"] if ok_stock else None),
                               "dict_evidence_head": ev[:50], "stock": ok_stock,
                               "verdict": (dec or {}).get("verdict")})
        _ = ok_dec and ok_ev
    for w in N79_WIKI8:
        ok_stock = gate(w in stock, "#1 N79 Wikipedia %s 在庫外" % w)
        dec = decisions.get(w)
        gate(dec is not None and dec.get("verdict") == "include",
             "#1 N79 Wikipedia %s decisions verdict != include" % w)
        ev = (dec or {}).get("dict_evidence", "")
        gate("ウィキペディア" in ev or "Wiktionary" in ev,
             "#1 N79 Wikipedia %s dict_evidence に Wikipedia/Wiktionary 記録なし" % w)
        item1["wiki8"].append({"word": w, "reading": (stock[w][0][1]["reading"] if ok_stock else None),
                               "dict_evidence_head": ev[:50], "stock": ok_stock,
                               "verdict": (dec or {}).get("verdict")})
    item1["in_stock"] = sum(1 for w in N79_HOMO3 + N79_WIKI8 if w in stock)
    OUT["items"]["1"] = item1

    # ---------- #2/#3/#4 Wikipedia-only 排除群（已排除確認） ----------
    def audit_excluded(key, tag, night, words, note=None):
        rows = []
        n_ok = 0
        for w in words:
            in_stock = w in stock
            gate(not in_stock, "%s %s は在庫内（排除済み期待に反する）" % (tag, w))
            e = ex_map[night].get(w)
            found = gate(e is not None, "%s %s が night%s_excluded.json に未在" % (tag, w, night))
            n_ok += int(found and not in_stock)
            rows.append({"word": w, "in_stock": in_stock,
                         "excluded": found,
                         "exclude_reason": (e or {}).get("exclude_reason", "")})
        res = {"group": tag, "n_named": len(words), "excluded_ok": n_ok,
               "note": note, "rows": rows}
        OUT["items"][key] = res
        return res

    audit_excluded("2", "#2 N80 Wikipedia-only", "80", N80_W4)
    audit_excluded("3", "#3 N82 Wikipedia-only", "82", N82_W20)
    audit_excluded("4", "#4 N89 Wikipedia-only", "89", N89_W10,
                   note="小白の excluded.json reason 文言＝「機械区のみ（ウィキペディア小見出し・人名 小白＝斉桓公）」"
                        "＝N89 §1.3 文章両列（Wikipedia-only 10／機械生成区のみ 20）の微妙差。"
                        "両分類とも排除済みで拍板影響なし（REPORT §2/§4 注記）。")
    audit_excluded("4d", "#4 N89 未許可専門辞書", "89", N89_DICT18,
                   note="報告 §1.3 列挙 18 語（7 辞書種）＝実測対象。任務書「専門辞書 9」＝N89 §3 内訳行"
                        "「未許可専門辞典のみ 9」の値（sense-mismatch 27 と分離した部分集合）——"
                        "実体 18 語との差異を REPORT §4 坑位に記録。")

    # ---------- #5 死条目 5（在庫確認＋语料 0 命中再実測） ----------
    golden = json.load(open(os.path.join(EV, "golden_8165.json"), encoding="utf-8"))
    gate(len(golden) == 8165, "golden_8165 行数 %d != 8165" % len(golden))
    item5 = {"group": "#5 死条目 5（N76 §3.3）", "rows": []}
    for w in DEAD5:
        ok_stock = gate(w in stock, "#5 死条目 %s 在庫外" % w)
        n_hit = sum((r["hakubun"] or "").count(w) + (r["expected_kakikudashi"] or "").count(w)
                    for r in golden)
        gate(n_hit == 0, "#5 死条目 %s 语料命中 %d != 0（N76 §3.3 と矛盾）" % (w, n_hit))
        ent = stock[w][0][1] if ok_stock else {}
        item5["rows"].append({"word": w, "in_stock": ok_stock, "corpus_hits": n_hit,
                              "reading": ent.get("reading"), "meaning": ent.get("meaning")})
    item5["in_stock"] = sum(1 for w in DEAD5 if w in stock)
    OUT["items"]["5"] = item5

    # ---------- #6 玷く（idx 135） ----------
    e135 = gl.GLOSSARY_LEXICON[135]
    ok_idx = gate(e135["word"] == "玷く", "#6 GLOSSARY_LEXICON[135] = %s != 玷く" % e135["word"])
    row = [r for r in golden if r["id"] == "akujisenri-3"]
    ok_corpus = gate(len(row) == 1 and "玷く" in (row[0]["expected_kakikudashi"] or ""),
                     "#6 akujisenri-3 語料行に玷く実在せず（N75 §2.2 記録と矛盾）")
    OUT["items"]["6"] = {"word": e135["word"], "idx": 135, "idx_ok": ok_idx,
                         "reading": e135["reading"], "meaning": e135["meaning"],
                         "corpus_row_akujisenri-3": ok_corpus,
                         "status": "在庫内・現値維持（N75 §2.2「不改」のまま・古語辞典级来源待ち）"}

    # ---------- #7 活用形展开（未実施確認＝連用形不命中の再現） ----------
    from backend.glossary_lexicon_extra2 import find_in_lexicon2
    hits_dict = find_in_lexicon2("焚毀の書を収拾す")
    ok_dict = gate(any(h["word"] == "収拾す" for h in hits_dict),
                   "#7 辞書形文本で収拾す不命中（N75 §3-2 記録と矛盾）")
    hits_renyo = find_in_lexicon2("焚毀の書を収拾しつつある")
    ok_renyo = gate(all(h["word"] != "収拾す" for h in hits_renyo),
                    "#7 連用形文本で収拾すが命中＝活用形展开が実施済み？")
    hits_nibi = find_in_lexicon2("過ちを弐びせず")
    ok_nibi = gate(all(h["word"] != "弐びす" for h in hits_nibi),
                   "#7 活用行で弐びすが命中＝活用形展开が実施済み？（N77 §3 关2 記録と矛盾）")
    OUT["items"]["7"] = {
        "group": "#7 活用形展开（N75 §3-3）",
        "dict_form_hit": [h["word"] for h in hits_dict],
        "renyo_text": "焚毀の書を収拾しつつある",
        "renyo_hits": [h["word"] for h in hits_renyo],
        "nibi_text": "過ちを弐びせず",
        "nibi_hits": [h["word"] for h in hits_nibi],
        "status": "未実施確認" if (ok_dict and ok_renyo and ok_nibi) else "要調査",
        "gates": [ok_dict, ok_renyo, ok_nibi]}

    # ---------- #8 N77 §5 六处（処理済の機械確認） ----------
    item8 = {"group": "#8 N77 §5 六处", "rows": []}
    for w, idx, reading, need, forbid in SIX:
        e = gl.GLOSSARY_LEXICON[idx]
        ok_w = gate(e["word"] == w, "#8 GLOSSARY_LEXICON[%d] = %s != %s" % (idx, e["word"], w))
        ok_r = gate(e["reading"] == reading, "#8 %s reading 現値 %s != %s" % (w, e["reading"], reading))
        ok_n = all(s in e["meaning"] for s in need)
        ok_f = all(s not in e["meaning"] for s in forbid)
        gate(ok_w and ok_r and ok_n and ok_f,
             "#8 %s meaning 現値が N77 §1.1 修後値と不一致（need=%s forbid=%s）" % (w, need, forbid))
        item8["rows"].append({"word": w, "idx": idx, "idx_ok": ok_w, "reading": e["reading"],
                              "reading_ok": ok_r, "meaning": e["meaning"],
                              "need_ok": ok_n, "forbid_ok": ok_f})
    OUT["items"]["8"] = item8

    # ---------- Wikipedia-only 合計 gate ----------
    wiki_total = len(N80_W4) + len(N82_W20) + len(N89_W10)
    gate(wiki_total == 34, "Wikipedia-only 合計 %d != 34" % wiki_total)
    OUT["wikipedia_only_total"] = wiki_total

    # ---------- 収録線影響の実測（選肢の词库 ±） ----------
    OUT["impact_if_decided"] = {
        "認める": 0,                       # 本夜＝拍板のみ・实施なし
        "N79_削除": -(len(N79_HOMO3) + len(N79_WIKI8)),
        "死条目_削除": -len(DEAD5),
        "翻案追加_W4": len(N80_W4),
        "翻案追加_W20": len(N82_W20),
        "翻案追加_W10": len(N89_W10),
        "専門辞書_許可入库": len(N89_DICT18),
    }

    OUT["verdict"] = "PASS" if not FAILS else "FAIL"
    json.dump(OUT, open(os.path.join(EV, "night126_lex_audit.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    lines = []
    lines.append("== night126_lex_audit（N126 旧账逐項在庫核・assert-only） ==")
    lines.append("verdict: %s (fails=%d)" % (OUT["verdict"], len(FAILS)))
    lines.append("S3 gate: core %d (old %d) + extra %d + extra2 %d = ordered %d"
                 % (core_n, old_n, extra_n, ex2_n, ordered_n))
    lines.append("#1 N79 同語彙 3: %s" % ",".join("%s(%s)" % (r["word"], "在庫" if r["stock"] else "不在")
                                                  for r in item1["homo3"]))
    lines.append("#1 N79 Wikipedia 8: %s" % ",".join("%s(%s)" % (r["word"], "在庫" if r["stock"] else "不在")
                                                     for r in item1["wiki8"]))
    lines.append("#1 in_stock = %d / 11" % item1["in_stock"])
    for tag, key in (("#2 N80 Wikipedia-only 4", "2"), ("#3 N82 Wikipedia-only 20", "3"),
                     ("#4 N89 Wikipedia-only 10", "4"), ("#4 N89 未許可専門辞書 18", "4d")):
        it = OUT["items"].get(key)
        if it is None:
            continue
        lines.append("%s: n_named %d / excluded_ok %d" % (tag, it["n_named"], it["excluded_ok"]))
        for r in it["rows"]:
            lines.append("   %s in_stock=%s excluded=%s | %s"
                         % (r["word"], r["in_stock"], r["excluded"], r["exclude_reason"][:56]))
    lines.append("#5 死条目: %s" % ",".join("%s(在庫=%s,corpus=%d)" % (r["word"], r["in_stock"], r["corpus_hits"])
                                            for r in item5["rows"]))
    lines.append("#6 玷く: idx135 在庫=%s reading=%s meaning=%s corpus(akujisenri-3)=%s"
                 % (OUT["items"]["6"]["word"] == "玷く", OUT["items"]["6"]["reading"],
                    OUT["items"]["6"]["meaning"], OUT["items"]["6"]["corpus_row_akujisenri-3"]))
    lines.append("#7 活用形: 辞書形命中=%s / 連用形文本 hits=%s / 活用行 hits=%s → %s"
                 % (OUT["items"]["7"]["dict_form_hit"], OUT["items"]["7"]["renyo_hits"],
                    OUT["items"]["7"]["nibi_hits"], OUT["items"]["7"]["status"]))
    lines.append("#8 六处: %s" % ",".join("%s(idx%d,r%s,n%s,f%s)" % (r["word"], r["idx"], r["reading_ok"],
                                                                     r["need_ok"], r["forbid_ok"])
                                          for r in item8["rows"]))
    lines.append("Wikipedia-only 合計 = %d (4+20+10)" % wiki_total)
    if FAILS:
        lines.append("FAILS:")
        for m in FAILS:
            lines.append("  - %s" % m)
    open(os.path.join(EV, "night126_lex_audit.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("verdict %s fails=%d (json+txt written)" % (OUT["verdict"], len(FAILS)))
    if FAILS:
        sys.exit(2)


if __name__ == "__main__":
    main()
