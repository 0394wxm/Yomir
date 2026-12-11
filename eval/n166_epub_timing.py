# -*- coding: utf-8 -*-
"""n166_epub_timing.py — Night 166 只读探针：量 EPUB 导出（已落库结果那条路径）的耗时随文本长度的变化。

起因：探针 eval/n166_smoke_local_probe.py 第一次跑时，导出一条「467 行相同句子」的训读结果，
GET /api/export/epub?limit=5 十几分钟不返回。怀疑点在 backend/epub_export.py:103 的
SequenceMatcher(None, source, target_text, autojunk=False)。本脚本分两类输入实测，区分
「合成重复文本才慢」还是「真实长文本也慢」：

  real  ：真实语料——eval/golden_4000.json 里各不相同的白文拼成一段（按行拼接），约 500/1000/2000/4000 字；
  rep   ：合成重复文本——同一句「學而時習之不亦説乎」重复 N 行（N=10/20/40/80）。

每组都先用真实引擎经 /api/kundoku 拿到 (hakubun, kaeriten_text)（临时库、离线、配额记账置空），
再单独给 epub_export.build_epub() 计时。每个用例在独立子进程里跑，父进程限时，超时如实记 TIMEOUT。

用法（cwd＝仓库根）: python eval/n166_epub_timing.py
输出: eval/n166_epub_timing.txt（UTF-8，控制台只打 ASCII）
"""
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_PATH = os.path.join(ROOT, "eval", "n166_epub_timing.txt")
SELF = os.path.abspath(__file__)

# (标签, 类别, 规模, 父进程限时秒)
CASES = [
    ("real_1", "real", 1, 120),
    ("real_500", "real", 500, 180),
    ("real_1000", "real", 1000, 240),
    ("real_2000", "real", 2000, 300),
    ("real_4000", "real", 4000, 420),
    ("rep_10", "rep", 10, 90),
    ("rep_20", "rep", 20, 90),
    ("rep_40", "rep", 40, 90),
    ("rep_80", "rep", 80, 90),
]


def child(kind, size):
    """子进程：跑一个用例，把结果打成一行 JSON（ASCII）到 stdout。"""
    import tempfile
    _TMP = tempfile.mkdtemp(prefix="n166_epub_timing_")
    os.environ["KANBUN_DB"] = os.path.join(_TMP, "t.db")
    for _k in ("KANBUN_LLM_API_KEY", "KANBUN_LLM_BASE_URL", "KANBUN_LLM_MODEL",
               "KANBUN_LLM_FALLBACK_BASE_URL", "KANBUN_LLM_FALLBACK_MODEL", "KANBUN_LLM_FALLBACK_API_KEY"):
        os.environ.pop(_k, None)
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    sys.path.insert(0, ROOT)
    import logging
    logging.disable(logging.CRITICAL)
    from fastapi.testclient import TestClient
    from backend.main import app
    import backend.db as dbmod
    from backend import epub_export

    if kind == "real":
        golden = json.load(open(os.path.join(ROOT, "eval", "golden_4000.json"), encoding="utf-8"))
        lines, n = [], 0
        for g in golden:
            for ln in g["hakubun"].splitlines():
                ln = ln.strip()
                if ln:
                    lines.append(ln)
                    n += len(ln)
                    if n >= size:
                        break
            if n >= size:
                break
        text = "\n".join(lines)
    else:
        text = "\n".join(["學而時習之不亦説乎"] * size)

    real = (dbmod.save_kundoku, dbmod.reserve_quota, dbmod.commit_quota, dbmod.release_quota)
    dbmod.save_kundoku = lambda *a, **k: 1
    dbmod.reserve_quota = lambda *a, **k: ("n166-epub-timing", 10 ** 9, 0, "")
    dbmod.commit_quota = lambda *a, **k: None
    dbmod.release_quota = lambda *a, **k: None
    try:
        t0 = time.time()
        with TestClient(app) as client:
            r = client.post("/api/kundoku", json={"text": text})
        t_kundoku = time.time() - t0
        if r.status_code != 200:
            print(json.dumps({"status": r.status_code, "kundoku_sec": round(t_kundoku, 2)}))
            return
        body = r.json()
    finally:
        (dbmod.save_kundoku, dbmod.reserve_quota, dbmod.commit_quota, dbmod.release_quota) = real

    row = {"id": 1, "hakubun": body["hakubun"], "kakikudashi": body["kakikudashi"],
           "kaeriten_text": body["kaeriten_text"], "created_at": "2026-12-12T00:00:00Z"}
    src = "".join(c for c in body["hakubun"] if not c.isspace())
    tgt = "".join(c for c in body["kaeriten_text"] if not c.isspace())
    t0 = time.time()
    data = epub_export.build_epub([row], title="t")
    t_epub = time.time() - t0
    print(json.dumps({
        "status": 200, "input_lines": text.count("\n") + 1,
        "hakubun_nonspace": len(src), "kaeriten_nonspace": len(tgt),
        "distinct_chars_hakubun": len(set(src)),
        "kundoku_sec": round(t_kundoku, 2), "epub_sec": round(t_epub, 3),
        "epub_bytes": len(data),
    }))


def main():
    out = ["# Night166 EPUB export timing (read-only probe)",
           "# start: %s" % time.strftime("%Y-%m-%d %H:%M:%S %z"),
           "# engine: real (offline); DB: temp; quota accounting stubbed; build_epub timed separately",
           "# case | status | lines | hakubun_nonspace | kaeriten_nonspace | distinct_chars | kundoku_sec | epub_sec | epub_bytes"]
    for label, kind, size, limit in CASES:
        t0 = time.time()
        try:
            p = subprocess.run([sys.executable, SELF, "--child", kind, str(size)],
                               cwd=ROOT, capture_output=True, text=True, timeout=limit,
                               encoding="utf-8", errors="replace")
            line = (p.stdout or "").strip().splitlines()[-1] if (p.stdout or "").strip() else ""
            try:
                d = json.loads(line)
            except ValueError:
                d = {"status": "CHILD_ERROR", "rc": p.returncode, "stderr_tail": (p.stderr or "")[-300:]}
        except subprocess.TimeoutExpired:
            d = {"status": "TIMEOUT", "waited_sec": limit}
        if "epub_sec" in d or "kundoku_sec" in d:
            detail = " | ".join(str(d.get(k, "")) for k in (
                "input_lines", "hakubun_nonspace", "kaeriten_nonspace",
                "distinct_chars_hakubun", "kundoku_sec", "epub_sec", "epub_bytes"))
        else:
            detail = json.dumps(d, ensure_ascii=True)
        out.append("%s | %s | %s   (wall %.1fs)" % (label, d.get("status"), detail, time.time() - t0))
        with open(OUT_PATH, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(out) + "\n")
    out.append("# end: %s" % time.strftime("%Y-%m-%d %H:%M:%S %z"))
    with open(OUT_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")
    sys.stdout.write("done\n")


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "--child":
        child(sys.argv[2], int(sys.argv[3]))
    else:
        main()
