# -*- coding: utf-8 -*-
"""night155_reader_probe.py — Night 155 阅读器盘点 + 系统 Edge 打开 EPUB 实测 + 渲染诊断。

只读：不改 EPUB、不改仓库产品代码、不安装任何软件。截图写到 eval/n155_reader_*.png（不提交）。

三段:
  A. inventory   — 检查常见 EPUB 阅读器可执行文件与 .epub 文件关联（winreg），列出找到的；
  B. edge_open   — 用 Playwright 驱动系统 Edge（channel=msedge）打开 EPUB 的 file:// URL，
                   监听 download 事件：若触发下载而非渲染 ⇒ Edge 不能当 EPUB 阅读器;
  C. render_diag — 浏览器渲染诊断（不是阅读器实测）：把 EPUB 解到临时目录，
                   直接打开第 1 章 XHTML，量 getComputedStyle(body).writingMode 与 styleSheets 数；
                   再在临时副本里把 href="style.css" 改成 "../style.css" 后重量一次。

用法:
    python tools/night155_reader_probe.py [eval/n155_test.epub] [--json eval/night155_reader_probe.json]
"""
import argparse
import json
import os
import re
import shutil
import sys
import tempfile
import zipfile

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

READER_EXES = {
    "Calibre ebook-viewer": [r"C:\Program Files\Calibre2\ebook-viewer.exe",
                             r"C:\Program Files (x86)\Calibre2\ebook-viewer.exe"],
    "SumatraPDF": [r"C:\Program Files\SumatraPDF\SumatraPDF.exe",
                   r"C:\Program Files (x86)\SumatraPDF\SumatraPDF.exe",
                   os.path.expandvars(r"%LOCALAPPDATA%\SumatraPDF\SumatraPDF.exe")],
    "Thorium Reader": [r"C:\Program Files\Thorium\Thorium.exe",
                       os.path.expandvars(r"%LOCALAPPDATA%\Programs\Thorium\Thorium.exe")],
    "Adobe Digital Editions": [r"C:\Program Files\Adobe\Adobe Digital Editions 4.5\DigitalEditions.exe"],
    "Kindle for PC": [r"C:\Program Files\Amazon\Kindle\Kindle.exe",
                      os.path.expandvars(r"%LOCALAPPDATA%\Amazon\Kindle\Application\Kindle.exe")],
    "FBReader": [r"C:\Program Files\FBReader\FBReader.exe"],
    "Kobo": [r"C:\Program Files\Kobo\Kobo.exe"],
    "Microsoft Edge（Chromium，非专用阅读器）": [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                                                 r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"],
}


def inventory():
    found = []
    for name, paths in READER_EXES.items():
        for p in paths:
            if p and os.path.isfile(p):
                found.append({"name": name, "path": p})
    assoc = {}
    try:
        import winreg
        for hive, label in ((winreg.HKEY_CLASSES_ROOT, "HKCR"), (winreg.HKEY_CURRENT_USER, "HKCU")):
            try:
                if hive == winreg.HKEY_CURRENT_USER:
                    k = winreg.OpenKey(hive, r"Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\.epub\UserChoice")
                    assoc[label + r"\FileExts\.epub\UserChoice"] = winreg.QueryValueEx(k, "ProgId")[0]
                else:
                    k = winreg.OpenKey(hive, r".epub")
                    assoc[label + r"\.epub"] = winreg.QueryValueEx(k, "")[0]
                    try:
                        assoc[label + r"\.epub\Content Type"] = winreg.QueryValueEx(k, "Content Type")[0]
                    except OSError:
                        pass
            except OSError as e:
                assoc[label + " (.epub)"] = "无（%s）" % e.winerror
    except Exception as e:
        assoc["winreg"] = "不可用: %r" % (e,)
    return {"found": found, "epub_association": assoc}


def edge_open(epub_path, shot_dir):
    from playwright.sync_api import sync_playwright
    url = "file:///" + os.path.abspath(epub_path).replace("\\", "/")
    out = {"url": url, "events": []}
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True,
                                    args=["--no-sandbox", "--disable-gpu", "--window-size=1280,900"])
        out["browser_version"] = browser.version
        ctx = browser.new_context(accept_downloads=True, viewport={"width": 1280, "height": 900})
        page = ctx.new_page()

        def on_download(d):
            rec = {"suggested_filename": d.suggested_filename}
            try:
                rec["saved_size"] = os.path.getsize(d.path())
            except Exception as e:
                rec["saved_size"] = "n/a (%r)" % (e,)
            out["events"].append(("download", rec))

        page.on("download", on_download)
        try:
            resp = page.goto(url, wait_until="load", timeout=20000)
            out["goto_response"] = (resp.status if resp else None)
        except Exception as e:
            out["goto_error"] = str(e).splitlines()[0][:200]
        page.wait_for_timeout(1500)
        out["final_url"] = page.url
        try:
            out["body_text_len"] = len(page.evaluate("document.body ? document.body.innerText.length : -1"))
        except Exception as e:
            out["body_text_len"] = "n/a (%r)" % (e,)
        png = os.path.join(shot_dir, "n155_reader_edge_epub_open.png")
        page.screenshot(path=png)
        out["screenshot"] = os.path.relpath(png, ROOT)
        browser.close()
    kinds = [k for k, _ in out["events"]]
    out["rendered"] = (not kinds and str(out.get("final_url", "")).startswith("file:"))
    out["verdict"] = ("Edge 渲染了 EPUB（意外）" if out["rendered"]
                      else "Edge 未渲染 EPUB：触发下载事件 %d 次（Chromium Edge 无 EPUB 支持）" % len(kinds)
                      if kinds else "Edge 未渲染 EPUB：导航失败且无下载事件")
    return out


def _extract(epub_path, dst):
    with zipfile.ZipFile(epub_path) as z:
        z.extractall(dst)
    return os.path.join(dst, "OEBPS")


def _measure(page):
    return page.evaluate("""() => ({
        writingMode: getComputedStyle(document.body).writingMode,
        styleSheets: document.styleSheets.length,
        sheetRules: (() => { try { return document.styleSheets[0] ? document.styleSheets[0].cssRules.length : -1 } catch (e) { return 'n/a' } })(),
        hakubunColor: (() => { const h = document.querySelector('.hakubun'); return h ? getComputedStyle(h).color : null })(),
        bodyScrollW: document.body.scrollWidth, bodyScrollH: document.body.scrollHeight,
        textLen: document.body.innerText.length
    })""")


def render_diag(epub_path, shot_dir):
    from playwright.sync_api import sync_playwright
    out = {}
    tmp = tempfile.mkdtemp(prefix="n155_")
    try:
        oebps = _extract(epub_path, tmp)
        ch = os.path.join(oebps, "text", "chapter-01.xhtml")
        with open(ch, encoding="utf-8") as f:
            src = f.read()
        fixed_dir = tempfile.mkdtemp(prefix="n155_fixed_")
        fixed_oebps = os.path.join(fixed_dir, "OEBPS")
        shutil.copytree(oebps, fixed_oebps)
        fixed_ch = os.path.join(fixed_oebps, "text", "chapter-01.xhtml")
        n_fix = src.count('href="style.css"')
        with open(fixed_ch, "w", encoding="utf-8", newline="\n") as f:
            f.write(src.replace('href="style.css"', 'href="../style.css"'))
        out["fixed_href_occurrences"] = n_fix
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="msedge", headless=True,
                                        args=["--no-sandbox", "--disable-gpu", "--window-size=1280,900"])
            out["browser_version"] = browser.version
            ctx = browser.new_context(viewport={"width": 1280, "height": 900})
            page = ctx.new_page()
            page.goto("file:///" + ch.replace("\\", "/"), wait_until="load")
            page.wait_for_timeout(800)
            out["asis"] = _measure(page)
            png1 = os.path.join(shot_dir, "n155_reader_edge_chapter01_asis.png")
            page.screenshot(path=png1)
            out["asis"]["screenshot"] = os.path.relpath(png1, ROOT)
            page.goto("file:///" + fixed_ch.replace("\\", "/"), wait_until="load")
            page.wait_for_timeout(800)
            out["fixed_href"] = _measure(page)
            png2 = os.path.join(shot_dir, "n155_reader_edge_chapter01_fixedhref.png")
            page.screenshot(path=png2)
            out["fixed_href"]["screenshot"] = os.path.relpath(png2, ROOT)
            browser.close()
        shutil.rmtree(fixed_dir, ignore_errors=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("epub", nargs="?", default=os.path.join(ROOT, "eval", "n155_test.epub"))
    ap.add_argument("--json", default=None)
    ap.add_argument("--skip-edge", action="store_true")
    arg = ap.parse_args()
    shot_dir = os.path.join(ROOT, "eval")
    result = {"night": 155, "epub": os.path.relpath(arg.epub, ROOT)}
    result["inventory"] = inventory()
    print("=== A. 阅读器盘点 ===")
    for f in result["inventory"]["found"]:
        print("  FOUND  %s -> %s" % (f["name"], f["path"]))
    for k, v in result["inventory"]["epub_association"].items():
        print("  ASSOC  %s = %s" % (k, v))
    if not arg.skip_edge:
        print("\n=== B. 系统 Edge 打开 EPUB（file://）===")
        try:
            result["edge_open"] = edge_open(arg.epub, shot_dir)
            for k in ("browser_version", "goto_response", "goto_error", "final_url", "body_text_len", "events", "verdict", "screenshot"):
                if k in result["edge_open"]:
                    print("  %s: %s" % (k, result["edge_open"][k]))
        except Exception as e:
            result["edge_open"] = {"error": repr(e)}
            print("  ERROR: %r" % (e,))
        print("\n=== C. 浏览器渲染诊断（非阅读器实测）===")
        try:
            result["render_diag"] = render_diag(arg.epub, shot_dir)
            for k in ("browser_version", "fixed_href_occurrences"):
                print("  %s: %s" % (k, result["render_diag"].get(k)))
            for k in ("asis", "fixed_href"):
                print("  %s: %s" % (k, json.dumps(result["render_diag"][k], ensure_ascii=False)))
        except Exception as e:
            result["render_diag"] = {"error": repr(e)}
            print("  ERROR: %r" % (e,))
    if arg.json:
        with open(arg.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print("\njson: %s" % os.path.relpath(arg.json, ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
