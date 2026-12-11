# -*- coding: utf-8 -*-
"""n166_debt1_probe.py — N166 工程债调查（N84 夹注残渣）辅助探针（只读）。

只读 eval/ 下的 golden / results / book.md，摸清数据结构与 book.md 的行格式，
输出写到 eval/n166_debt1_probe_out.txt（UTF-8）。不改任何已有文件。
"""
import glob
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EV = os.path.join(ROOT, "eval")
OUT = os.path.join(EV, "n166_debt1_probe_out.txt")


def main():
    lines = []
    P = lines.append

    # ---- 1. golden / results JSON 结构 ----
    for name in sorted(glob.glob(os.path.join(EV, "golden_*.json")) +
                       glob.glob(os.path.join(EV, "night122_results_*.json")) +
                       glob.glob(os.path.join(EV, "night111_results_*.json"))):
        base = os.path.basename(name)
        if "_stats" in base:
            continue
        try:
            with open(name, encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            P("[json] %s load error %r" % (base, e))
            continue
        if isinstance(data, dict):
            keys = list(data.keys())
            rows = None
            for k in ("results", "rows", "items", "data"):
                if isinstance(data.get(k), list):
                    rows = data[k]
                    break
            P("[json] %s dict top-keys=%s rows=%s" % (
                base, keys[:12], len(rows) if rows is not None else None))
            if rows:
                r0 = rows[0]
                P("    row0 keys=%s" % (list(r0.keys()) if isinstance(r0, dict) else type(r0)))
        elif isinstance(data, list):
            P("[json] %s list len=%d row0 keys=%s" % (
                base, len(data), list(data[0].keys()) if data and isinstance(data[0], dict) else None))
            rows = data
        else:
            rows = None
        if rows and isinstance(rows[0], dict):
            hk = "hakubun" if "hakubun" in rows[0] else None
            if hk:
                n_paren = sum(1 for r in rows if "（" in (r.get(hk) or ""))
                P("    rows with fullwidth （ in hakubun: %d" % n_paren)

    # ---- 2. book.md 文件概况 ----
    try:
        tracked = set(subprocess.run(
            ["git", "ls-files"], cwd=ROOT, capture_output=True, text=True,
            encoding="utf-8").stdout.splitlines())
    except Exception as e:
        tracked = set()
        P("[git] ls-files error %r" % e)
    books = sorted(glob.glob(os.path.join(EV, "**", "book.md"), recursive=True))
    P("")
    P("== book.md files: %d ==" % len(books))
    for b in books:
        rel = os.path.relpath(b, ROOT).replace(os.sep, "/")
        try:
            with open(b, encoding="utf-8") as f:
                txt = f.read()
        except Exception as e:
            P("[book] %s read error %r" % (rel, e))
            continue
        ls = txt.split("\n")
        P("[book] %s tracked=%s bytes=%d lines=%d" % (
            rel, rel in tracked, os.path.getsize(b), len(ls)))
        for i, ln in enumerate(ls[:45], 1):
            P("    %4d| %s" % (i, ln[:160]))
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("probe done: %d lines -> %s" % (len(lines), os.path.basename(OUT)))


if __name__ == "__main__":
    main()
