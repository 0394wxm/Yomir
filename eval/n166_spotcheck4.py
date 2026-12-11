# -*- coding: utf-8 -*-
"""n166_spotcheck4.py — 抽查调查②（死条目）子代理引用的三处代码行；顺带看探针进度。按字符/repr 输出，UTF-8。"""
import os
import re

out = []


def show(path, nos, width=150):
    for i, ln in enumerate(open(path, encoding="utf-8"), 1):
        if i in nos:
            out.append("%s:%d: %s" % (os.path.basename(path), i, ln.rstrip("\n")[:width]))


show("backend/glossary_lexicon.py", {183})
show("backend/glossary_lexicon_extra2.py", {1470, 1471, 1472, 1674, 1675, 1676})
out.append("glossary_lexicon.py:183 repr: %r" % open("backend/glossary_lexicon.py", encoding="utf-8").read().splitlines()[182][:60])

# 三源条数：用模块里的列表长度直接数（不触发引擎）
import sys
sys.path.insert(0, ".")
try:
    import backend.glossary_lexicon as a
    import backend.glossary_lexicon_extra as b
    import backend.glossary_lexicon_extra2 as c
    named = {}
    for mod, tag in ((a, "glossary_lexicon"), (b, "glossary_lexicon_extra"), (c, "glossary_lexicon_extra2")):
        for name in dir(mod):
            if name.isupper() and isinstance(getattr(mod, name), (list, tuple)) and len(getattr(mod, name)) >= 100:
                named["%s.%s" % (tag, name)] = len(getattr(mod, name))
    out.append("大列表（名: 长度）: %r" % (sorted(named.items()),))
    ordered = getattr(c, "_ORDERED_ALL", None)
    out.append("_ORDERED_ALL 长度: %s" % (len(ordered) if ordered is not None else "未在 extra2 模块找到"))
except Exception as e:  # noqa: BLE001
    out.append("import/计数出错: %r" % (e,))

# 死条目清单行数
p = "eval/n166_debt2_dead_entries.txt"
if os.path.exists(p):
    raw = open(p, "rb").read()
    out.append("%s 字节 %d，行数 %d" % (os.path.basename(p), len(raw), raw.count(b"\n")))

p = "eval/n166_smoke_local_probe.txt"
if os.path.exists(p):
    txt = open(p, encoding="utf-8").read().splitlines()
    out.append("smoke probe 行数 %d；RESULT/S11a 行: %r" % (len(txt), [t[:120] for t in txt if t.startswith(("RESULT", "S11a"))]))
p = "eval/n166_epub_timing.txt"
if os.path.exists(p):
    out.append("epub timing: %r" % (open(p, encoding="utf-8").read().splitlines()[3:],))
open("eval/n166_spotcheck4.txt", "w", encoding="utf-8").write("\n".join(out) + "\n")
print("ok", len(out))
