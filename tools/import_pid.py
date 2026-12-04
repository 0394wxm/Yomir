# -*- coding: utf-8 -*-
"""import_pid.py — 任意 NDL PID 整本导入：IIIF manifest → 逐页下载 → OCR → 训读 → 汇总（NIGHT42）。

用法: python tools/import_pid.py <pid> [--limit N] [--start K] [--out eval/import_pid_<pid>]
- 页清单来自 IIIF Presentation manifest（dl.ndl.go.jp 公开）；
- 页图下载 full/1400,/0/default.jpg 到 <out>/pages/（缓存，已存在则跳过下载）；
- OCR/kundoku 与 tools/import_book.py 同一产品流；单页失败跳过并记录。
产出: <out>/book.md + 控制台摘要。页图不入库。
"""
import json
import os
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from backend.ocr_engine import get_engine  # noqa: E402
from backend.main import _kundoku_result_for, _load_engine  # noqa: E402


def fetch_manifest(pid: str) -> dict:
    """从 NDL IIIF API 获取 manifest JSON。"""
    req = urllib.request.Request(
        "https://dl.ndl.go.jp/api/iiif/%s/manifest.json" % pid,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def extract_image_urls(manifest: dict) -> list[str]:
    """从 manifest 中提取每页的 1400px 图片 URL。"""
    canvases = manifest.get("sequences", [{}])[0].get("canvases", [])
    img_urls = []
    for c in canvases:
        u = None
        for im in c.get("images", []):
            res = im.get("resource", {})
            u = res.get("@id") or res.get("id")
        img_urls.append(u)
    return img_urls


def download_pages(img_urls: list[str], pages_dir: str, start: int = 0) -> list[str]:
    """下载页图到 pages_dir（缓存，已存在跳过）。返回本地路径列表。"""
    os.makedirs(pages_dir, exist_ok=True)
    paths = []
    for i, u in enumerate(img_urls):
        if not u:
            continue
        dst = os.path.join(pages_dir, "p%03d.jpg" % (start + i + 1))
        if not os.path.exists(dst):
            t = time.time()
            # resource @id 已含 /full/full/0/default.jpg —— 只把尺寸段换成 1400px
            u1400 = u.replace("/full/full/", "/full/1400,/")
            req = urllib.request.Request(u1400, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"})
            with urllib.request.urlopen(req, timeout=60) as r, open(dst, "wb") as f:
                f.write(r.read())
            if (i + 1) % 5 == 0:
                print("[dl] %d/%d %.1fs" % (i + 1, len(img_urls), time.time() - t), flush=True)
        paths.append(dst)
    print("[dl] ready: %d files" % len(paths), flush=True)
    return paths


def process_pages(paths: list[str], start: int, title: str, pid: str) -> tuple[list[str], dict]:
    """逐页 OCR + 訓読，返回 (doc_lines, summary_dict)。"""
    print("[engine] loading...", flush=True)
    t0 = time.time()
    ocr = get_engine()
    _load_engine()
    print("[engine] load %.1fs" % (time.time() - t0), flush=True)

    doc = ["# 批量导入：%s（NDL %s）" % (title, pid), ""]
    total_ocr = total_kun = 0.0
    n_ok = n_skip = 0
    pages_result = []

    for i, path in enumerate(paths, start + 1):
        with open(path, "rb") as f:
            data = f.read()
        t1 = time.time()
        try:
            r = ocr.recognize_bytes(data)
        except Exception as e:
            n_skip += 1
            doc += ["## p%03d" % i, "", "(OCR 失败: %r)" % (e,), ""]
            print("[p%03d] OCR error %r" % (i, e), flush=True)
            pages_result.append({"page": i, "status": "ocr_error", "line_count": 0, "error": str(e)})
            continue
        ocr_sec = time.time() - t1
        total_ocr += ocr_sec
        hakubun = r["text"]
        if not hakubun.strip():
            n_skip += 1
            doc += ["## p%03d" % i, "", "(0 行)", ""]
            print("[p%03d] 0 行" % i, flush=True)
            pages_result.append({"page": i, "status": "empty", "line_count": 0})
            continue
        t2 = time.time()
        kaeriten, _raw, kakikudashi = _kundoku_result_for(hakubun, merge=True, ortho=True,
                                                          use_cache=True)
        kun_sec = time.time() - t2
        total_kun += kun_sec
        n_ok += 1
        print("[p%03d] ocr %.1fs lines=%d kundoku %.1fs" % (i, ocr_sec, r["line_count"], kun_sec),
              flush=True)
        doc += [
            "## p%03d" % i,
            "",
            "**白文**",
            "", "```", hakubun, "```", "",
            "**書き下し文（merge+ortho）**",
            "", "```", kakikudashi, "```", "",
        ]
        pages_result.append({
            "page": i,
            "status": "ok",
            "line_count": r["line_count"],
            "hakubun": hakubun,
            "kaeriten_text": kaeriten,
            "kakikudashi": kakikudashi,
            "ocr_sec": round(ocr_sec, 1),
            "kun_sec": round(kun_sec, 1),
        })

    summary = {
        "title": title,
        "pid": pid,
        "total_pages": len(paths),
        "ok": n_ok,
        "skip": n_skip,
        "ocr_sec": round(total_ocr, 1),
        "kun_sec": round(total_kun, 1),
        "pages": pages_result,
    }
    return doc, summary


def write_book_md(doc: list[str], out_dir: str) -> str:
    """写入 book.md 并返回路径。"""
    out_md = os.path.join(out_dir, "book.md")
    with open(out_md, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(doc))
    return out_md


def run_import(pid: str, limit: int = 0, start: int = 0, out_dir: str | None = None) -> dict:
    """整本导入主流程（可被 API 调用的入口）。返回 summary dict。"""
    if out_dir is None:
        out_dir = os.path.join(ROOT, "eval/import_pid_%s" % pid)
    pages_dir = os.path.join(out_dir, "pages")

    manifest = fetch_manifest(pid)
    title = manifest.get("label", str(pid))
    img_urls = extract_image_urls(manifest)
    print("[manifest] %s: %d pages" % (title, len(img_urls)), flush=True)

    if start:
        img_urls = img_urls[start:]
    if limit:
        img_urls = img_urls[:limit]
    print("[plan] importing %d pages (start=%d, limit=%s)" % (len(img_urls), start, limit or "all"),
          flush=True)

    paths = download_pages(img_urls, pages_dir, start)
    doc, summary = process_pages(paths, start, title, pid)
    out_md = write_book_md(doc, out_dir)
    summary["book_md"] = out_md
    print("[done] ok=%d skip=%d ocr=%.1fs kun=%.1fs -> %s" % (summary["ok"], summary["skip"],
          summary["ocr_sec"], summary["kun_sec"], out_md), flush=True)
    return summary


def argval(flag: str, default: str | None = None, argv: list[str] | None = None) -> str | None:
    """从 argv 中取 --flag 的值。"""
    if argv is None:
        argv = sys.argv[1:]
    if flag in argv:
        idx = argv.index(flag)
        if idx + 1 < len(argv):
            return argv[idx + 1]
    return default


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        print("用法: python tools/import_pid.py <pid> [--limit N] [--start K] [--out DIR]", file=sys.stderr)
        sys.exit(1)
    pid = args[0]
    limit = int(argval("--limit", "0", args))
    start = int(argval("--start", "0", args))
    out_dir = argval("--out", None, args)
    run_import(pid, limit=limit, start=start, out_dir=out_dir)