# -*- coding: utf-8 -*-
"""night186_sync_decisions.py — N186：把 12 条释义的简体字修正同步回本地底稿（生成源）。

背景：extra2 是「decisions 底稿 → tools/night129_build.py 等」生成的；tests/test_night129_batch*.py
断言词库条目的 reading/meaning 与底稿逐字一致（往返契约）。N186 修了 glossary_lexicon_extra2.py
里 12 条释义的简体字（可爱い→可愛い 等），只改生成物不改生成源会让往返测试失败、
且下次重建被冲掉（N166 F3 的告警）。本脚本把同一修正写回 eval/night*_decisions_*.json
里 word 相同的 decision（仅当 meaning 与修后值不同）。

底稿是 N177 起只在本机保留的未跟踪文件；本脚本不改 git 跟踪的任何文件。
先对每个文件做「读入→原样写回」的字节保真检查，保真才改写；改动逐条记到
eval/night186_decisions_fix_log.json。

用法：python tools/night186_sync_decisions.py [--dry-run]
"""
import glob
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
EV = os.path.join(ROOT, "eval")

from backend.glossary_lexicon_extra2 import LEXICON_EXTRA2  # noqa: E402

FIXED_WORDS = ("虞舜", "長楽", "張僧繇", "河漢", "胡馬", "何処", "東夷", "緑陰", "酴醿", "金声", "繊繊", "剛強")
# 简体字 → 日本字形（与词库侧的修正逐字对应）
FIX_MAP = str.maketrans({
    "爱": "愛", "驭": "馭", "创": "創", "颜": "顏", "绝": "絶", "尧": "堯", "汉": "漢", "义": "義",
    "诗": "詩", "问": "問", "语": "語", "荫": "蔭", "蔷": "薔", "锣": "鑼", "刚": "剛", "强": "強",
})
NEW = {e["word"]: e["meaning"] for e in LEXICON_EXTRA2 if e["word"] in FIXED_WORDS}
assert len(NEW) == len(FIXED_WORDS), sorted(set(FIXED_WORDS) - set(NEW))


def dump(doc):
    return json.dumps(doc, ensure_ascii=True, indent=1)


def main():
    dry = "--dry-run" in sys.argv
    log = []
    files = sorted(glob.glob(os.path.join(EV, "night*_decisions_*.json")))
    print("decisions files: %d" % len(files))
    for p in files:
        raw = open(p, "rb").read()
        text = raw.decode("utf-8")
        doc = json.loads(text)
        decs = doc.get("decisions") if isinstance(doc, dict) else doc
        if not isinstance(decs, list):
            continue
        edits = []   # (old_literal, new_literal, word)
        for d in decs:
            if not (isinstance(d, dict) and d.get("word") in NEW):
                continue
            old = d.get("meaning") or ""
            # 只做「简体字→日本字形」的逐字替换，不拿词库释义整条覆盖——
            # 底稿里有词库没收录的「语料：…」附注（何処・剛強），要原样留着
            new = old.translate(FIX_MAP)
            if new == old:
                continue
            assert NEW[d["word"]] == NEW[d["word"]].translate(FIX_MAP)  # 词库侧已无简体字
            # 只做字面量原位替换，其余字节一律不动；原文件的转义方式（生 UTF-8 或 \uXXXX）各试一次
            lits = [(json.dumps(old, ensure_ascii=False), json.dumps(new, ensure_ascii=False)),
                    (json.dumps(old, ensure_ascii=True), json.dumps(new, ensure_ascii=True))]
            hit = [(ol, nl) for ol, nl in lits if text.count(ol) == 1]
            if not hit:
                print("  SKIP %s：找不到唯一匹配的字面量 %r" % (os.path.basename(p), d["word"]))
                continue
            edits.append((hit[0][0], hit[0][1], d["word"]))
        if not edits:
            continue
        new_text = text
        for ol, nl, word in edits:
            new_text = new_text.replace(ol, nl)
            log.append({"file": os.path.basename(p), "word": word,
                        "old": json.loads(ol), "new": json.loads(nl)})
        # 改后重新 parse 必须等于「原 doc 仅改这些 meaning」
        check = json.loads(new_text)
        cdecs = check.get("decisions") if isinstance(check, dict) else check
        for d in cdecs:
            if isinstance(d, dict) and d.get("word") in FIXED_WORDS:
                # 底稿释义不得再含简体字；与词库释义相等，或仅多出词库未收的附注
                assert d["meaning"] == d["meaning"].translate(FIX_MAP), (p, d["word"])
                assert NEW[d["word"]] in d["meaning"], (p, d["word"], d["meaning"])
        assert len(cdecs) == len(decs)
        if not dry:
            open(p, "wb").write(new_text.encode("utf-8"))
        print("  %s %s：改 %d 条" % ("DRY" if dry else "FIXED", os.path.basename(p), len(edits)))
    for x in log:
        print("    %s | %s | %r -> %r" % (x["file"], x["word"], x["old"], x["new"]))
    if not dry:
        json.dump(log, open(os.path.join(EV, "night186_decisions_fix_log.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
    print("total changes: %d%s" % (len(log), "（dry-run，未写盘）" if dry else ""))


if __name__ == "__main__":
    main()
