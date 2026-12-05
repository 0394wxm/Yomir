# -*- coding: utf-8 -*-
"""night155_epub_check.py — Night 155 EPUB 结构验证（只读、纯标准库、不装新包）。

用法:
    python tools/night155_epub_check.py                      # 默认查 eval/n155_test.epub
    python tools/night155_epub_check.py path/to/book.epub --md eval/import_pid_9973821/book.md
    python tools/night155_epub_check.py book.epub --json eval/night155_epub_check.json

做什么:
    * zipfile 列全部条目；mimetype 首项且 STORED；container.xml → content.opf；
    * content.opf：6 章 spine 齐全、itemref 全部解析到 manifest；
    * 每章：hakubun / kakikudashi / kaeriten 三个 div 非空（API 字段名 kaeriten_text，EPUB 里 class=kaeriten）；
    * nav.xhtml：epub:type="toc"、6 个链接、每个链接在包内存在、标签与章 title 一致；
    * style.css：含 writing-mode: vertical-rl；
    * 每个 XHTML 的 <link rel=stylesheet href> 按自身目录解析后在包内存在（断链检查）；
    * 全部文本条目严格 UTF-8 可解码、无 U+FFFD、无 NUL；
    * 可选：与 tools/import_pid.py 产出的 book.md 逐页比对 hakubun / kakikudashi（缺字检查）。

输出: stdout 摘要 + JSON（checks 列表，每项 status ∈ PASS/FAIL/INFO）。
退出码: 0 = 无 FAIL；1 = 有 FAIL；2 = 文件打不开。
本脚本只读不写 EPUB，不改仓库任何产品代码。
"""
import argparse
import hashlib
import json
import os
import posixpath
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
XHTML_NS = "{http://www.w3.org/1999/xhtml}"
EPUB_NS = "{http://www.idpf.org/2007/ops}"
OPF_NS = "{http://www.idpf.org/2007/opf}"
DC_NS = "{http://purl.org/dc/elements/1.1/}"
CONTAINER_NS = "{urn:oasis:names:tc:opendocument:xmlns:container}"
TEXT_EXT = (".xml", ".opf", ".xhtml", ".html", ".css", ".ncx", ".txt")
EXPECT_CHAPTERS = 6


class Check(object):
    def __init__(self, cid, title):
        self.id = cid
        self.title = title
        self.status = "PASS"
        self.notes = []
        self.detail = {}

    def fail(self, msg):
        self.status = "FAIL"
        self.notes.append(msg)

    def info(self, msg):
        if self.status == "PASS":
            self.status = "INFO"
        self.notes.append(msg)

    def note(self, msg):
        self.notes.append(msg)

    def to_dict(self):
        return {"id": self.id, "title": self.title, "status": self.status,
                "notes": self.notes, "detail": self.detail}


def _resolve(base_dir, href):
    return posixpath.normpath(posixpath.join(base_dir, href))


def _text_of(el):
    return "".join(el.itertext()) if el is not None else ""


def _find_div(root, cls):
    return [d for d in root.iter(XHTML_NS + "div") if cls in (d.get("class") or "").split()]


def parse_book_md(path):
    """book.md（tools/import_pid.py 产物）→ {page_no: {"hakubun": str, "kakikudashi": str}}。"""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    pages = {}
    cur = None
    label = None
    in_block = False
    buf = []
    for line in text.splitlines():
        m = re.match(r"^## p(\d+)\s*$", line)
        if m:
            cur = int(m.group(1))
            pages[cur] = {}
            label = None
            in_block = False
            continue
        if cur is None:
            continue
        if line.startswith("**") and line.endswith("**"):
            label = line.strip("*").strip()
            continue
        if line.startswith("```"):
            if in_block:
                pages[cur].setdefault(label, []).append("\n".join(buf))
                buf = []
                in_block = False
            else:
                in_block = True
            continue
        if in_block:
            buf.append(line)
    out = {}
    for no, d in pages.items():
        out[no] = {"hakubun": "\n".join(d.get("白文", [])).strip(),
                   "kakikudashi": "\n".join(d.get("書き下し文（merge+ortho）", [])).strip()}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("epub", nargs="?", default=os.path.join(ROOT, "eval", "n155_test.epub"))
    ap.add_argument("--md", default=None, help="book.md 路径（缺省自动探测 eval/import_pid_9973821/book.md）")
    ap.add_argument("--json", default=None, help="JSON 输出路径（缺省不写）")
    arg = ap.parse_args()

    md_path = arg.md
    if md_path is None:
        cand = os.path.join(ROOT, "eval", "import_pid_9973821", "book.md")
        md_path = cand if os.path.exists(cand) else None

    data = open(arg.epub, "rb").read()
    meta = {"path": os.path.abspath(arg.epub), "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest().upper()}
    print("EPUB: %s" % meta["path"])
    print("bytes=%d sha256=%s" % (meta["bytes"], meta["sha256"]))

    checks = []
    try:
        z = zipfile.ZipFile(arg.epub)
        names = [i.filename for i in z.infolist()]
        infos = {i.filename: i for i in z.infolist()}
    except Exception as e:
        print("FAIL: 无法作为 zip 打开: %r" % (e,))
        return 2

    # C1 zip 可读、CRC 全过
    c = Check("C1", "zip 可读且 CRC 全过")
    bad = z.testzip()
    c.detail["entries"] = [{"name": i.filename, "size": i.file_size, "csize": i.compress_size,
                            "method": i.compress_type} for i in z.infolist()]
    if bad:
        c.fail("CRC 错误条目: %s" % bad)
    else:
        c.note("%d 个条目，CRC 全过" % len(names))
    checks.append(c)

    # C2 mimetype 首项、STORED、内容精确、无 extra
    c = Check("C2", "mimetype 为首项且未压缩")
    first = z.infolist()[0]
    ok = (first.filename == "mimetype" and first.compress_type == zipfile.ZIP_STORED
          and z.read("mimetype") == b"application/epub+zip" and not first.extra
          and not (first.flag_bits & 0x8))
    c.detail.update({"first": first.filename, "method": first.compress_type,
                     "content": z.read("mimetype").decode("ascii", "replace"),
                     "extra_len": len(first.extra)})
    if ok:
        c.note("首项 mimetype、ZIP_STORED、内容 application/epub+zip、extra 0 字节")
    else:
        c.fail("mimetype 条目不符合 EPUB 规范: %r" % (c.detail,))
    checks.append(c)

    # C3 container.xml
    c = Check("C3", "META-INF/container.xml 指向 OEBPS/content.opf")
    if "META-INF/container.xml" not in infos:
        c.fail("缺 META-INF/container.xml")
    else:
        root = ET.fromstring(z.read("META-INF/container.xml"))
        rf = root.find(".//%srootfile" % CONTAINER_NS)
        fp = rf.get("full-path") if rf is not None else None
        c.detail["full_path"] = fp
        if fp == "OEBPS/content.opf" and fp in infos:
            c.note("rootfile full-path=OEBPS/content.opf，条目存在")
        else:
            c.fail("rootfile full-path=%r 不符合或条目缺失" % (fp,))
    checks.append(c)

    # C4 content.opf：版本、manifest、spine、6 章齐全
    c = Check("C4", "content.opf EPUB 3、spine 6 章齐全且 itemref 全解析")
    chapters = []
    if "OEBPS/content.opf" not in infos:
        c.fail("缺 OEBPS/content.opf")
    else:
        opf = ET.fromstring(z.read("OEBPS/content.opf"))
        ver = opf.get("version")
        title_el = opf.find(".//%stitle" % DC_NS)
        man = {it.get("id"): it.get("href") for it in opf.iter(OPF_NS + "item")}
        nav_items = [i.get("id") for i in opf.iter(OPF_NS + "item")
                     if "nav" in (i.get("properties") or "")]
        refs = [r.get("idref") for r in opf.iter(OPF_NS + "itemref")]
        missing_refs = [r for r in refs if r not in man]
        opf_dir = posixpath.dirname("OEBPS/content.opf")
        chapter_hrefs = [_resolve(opf_dir, man[r]) for r in refs if r in man and r not in nav_items]
        absent = [h for h in chapter_hrefs if h not in infos]
        chapters = chapter_hrefs
        c.detail.update({"version": ver, "title": (title_el.text if title_el is not None else None),
                         "manifest_n": len(man), "spine_refs": refs, "chapter_hrefs": chapter_hrefs,
                         "absent": absent, "nav_item": nav_items})
        if ver != "3.0":
            c.fail("OPF version=%r（期望 3.0）" % (ver,))
        if missing_refs:
            c.fail("spine itemref 解析不到 manifest: %s" % missing_refs)
        if len(chapter_hrefs) != EXPECT_CHAPTERS:
            c.fail("spine 章数 %d（期望 %d）" % (len(chapter_hrefs), EXPECT_CHAPTERS))
        if absent:
            c.fail("spine 章节文件在包内缺失: %s" % absent)
        if not nav_items:
            c.fail("manifest 无 properties=nav 的导航文档")
        if c.status == "PASS":
            c.note("version 3.0；书名《%s》；spine %d 项（nav + %d 章）；6 章文件全部在包内"
                   % (c.detail["title"], len(refs), len(chapter_hrefs)))
    checks.append(c)

    # C5 每章三个字段非空
    c = Check("C5", "每章 hakubun / kakikudashi / kaeriten 三 div 非空")
    chapter_texts = {}
    for href in chapters:
        try:
            root = ET.fromstring(z.read(href))
        except Exception as e:
            c.fail("%s 不是良构 XML: %r" % (href, e))
            continue
        row = {}
        for cls in ("hakubun", "kakikudashi", "kaeriten"):
            hits = _find_div(root, cls)
            txt = _text_of(hits[0]) if hits else ""
            row[cls] = txt
            if len(hits) != 1:
                c.fail("%s: div.%s 数量 %d（期望 1）" % (href, cls, len(hits)))
            elif not txt.strip():
                c.fail("%s: div.%s 为空" % (href, cls))
        t = root.find(".//%stitle" % XHTML_NS)
        h2 = root.find(".//%sh2" % XHTML_NS)
        row["title"] = t.text if t is not None else None
        row["h2"] = _text_of(h2) if h2 is not None else None
        if row["title"] != row["h2"]:
            c.fail("%s: <title>%r 与 <h2>%r 不一致" % (href, row["title"], row["h2"]))
        chapter_texts[href] = row
    c.detail["chapters"] = [{"href": h,
                             "title": chapter_texts.get(h, {}).get("title"),
                             "len_hakubun": len(chapter_texts.get(h, {}).get("hakubun", "")),
                             "len_kaeriten": len(chapter_texts.get(h, {}).get("kaeriten", "")),
                             "len_kakikudashi": len(chapter_texts.get(h, {}).get("kakikudashi", ""))}
                            for h in chapters]
    if c.status == "PASS":
        c.note("%d 章均有且仅有 hakubun/kakikudashi/kaeriten 各 1 个非空 div；<title> 与 <h2> 一致" % len(chapters))
        c.note("注：API 字段名为 kaeriten_text，EPUB 中 class=kaeriten（命名差异，非缺陷）")
    checks.append(c)

    # C6 nav 目录
    c = Check("C6", "nav.xhtml 目录 6 章、链接可解析、标签与章一致")
    nav_href = "OEBPS/nav.xhtml"
    if nav_href not in infos:
        c.fail("缺 OEBPS/nav.xhtml")
    else:
        root = ET.fromstring(z.read(nav_href))
        navs = [n for n in root.iter(XHTML_NS + "nav") if n.get(EPUB_NS + "type") == "toc"]
        links = [(a.get("href"), _text_of(a)) for a in root.iter(XHTML_NS + "a")]
        resolved = [_resolve(posixpath.dirname(nav_href), h) for h, _ in links]
        c.detail.update({"toc_nav": len(navs), "links": [{"href": h, "label": l, "resolved": r}
                                                        for (h, l), r in zip(links, resolved)]})
        if len(navs) != 1:
            c.fail("epub:type=toc 的 nav 数量 %d" % len(navs))
        if len(links) != EXPECT_CHAPTERS:
            c.fail("目录链接数 %d（期望 %d）" % (len(links), EXPECT_CHAPTERS))
        absent = [r for r in resolved if r not in infos]
        if absent:
            c.fail("目录链接指向包内不存在: %s" % absent)
        for (h, l), r in zip(links, resolved):
            ct = chapter_texts.get(r, {}).get("title")
            if ct is not None and l != ct:
                c.fail("目录标签 %r 与章 title %r 不一致（%s）" % (l, ct, h))
        order_ok = resolved == chapters
        c.detail["order_matches_spine"] = order_ok
        if not order_ok:
            c.fail("目录顺序与 spine 章序不一致")
        if c.status == "PASS":
            c.note("1 个 toc nav、%d 个链接、全部解析到包内章节、顺序与 spine 一致、标签=章 title" % len(links))
    checks.append(c)

    # C7 CSS vertical-rl
    c = Check("C7", "style.css 含 writing-mode: vertical-rl")
    if "OEBPS/style.css" not in infos:
        c.fail("缺 OEBPS/style.css")
    else:
        css = z.read("OEBPS/style.css").decode("utf-8")
        body_rule = re.search(r"body\s*\{([^}]*)\}", css)
        c.detail["body_rule"] = body_rule.group(0) if body_rule else None
        if body_rule and re.search(r"writing-mode\s*:\s*vertical-rl", body_rule.group(1)):
            c.note("body 规则声明 writing-mode: vertical-rl")
        else:
            c.fail("body 规则未声明 writing-mode: vertical-rl")
    checks.append(c)

    # C8 样式表链接按自身目录解析可达（断链检查）
    c = Check("C8", "每个 XHTML 的样式表链接在包内可达")
    xhtmls = [n for n in names if n.endswith(".xhtml")]
    c.detail["links"] = []
    broken = []
    for n in xhtmls:
        root = ET.fromstring(z.read(n))
        for l in root.iter(XHTML_NS + "link"):
            if (l.get("rel") or "").lower() != "stylesheet":
                continue
            href = l.get("href")
            r = _resolve(posixpath.dirname(n), href)
            ok = r in infos
            c.detail["links"].append({"file": n, "href": href, "resolved": r, "ok": ok})
            if not ok:
                broken.append((n, href, r))
    if broken:
        c.fail("%d/%d 个 XHTML 的样式表链接断链（解析到包内不存在的路径）"
               % (len(set(b[0] for b in broken)), len(xhtmls)))
        for n, href, r in broken:
            c.note("%s: href=%r → %r（不存在）" % (n, href, r))
    else:
        c.note("%d 个 XHTML 的样式表链接全部可达" % len(xhtmls))
    checks.append(c)

    # C9 UTF-8 无乱码
    c = Check("C9", "全部文本条目严格 UTF-8、无 U+FFFD、无 NUL")
    problems = []
    n_text = 0
    for n in names:
        if not n.lower().endswith(TEXT_EXT):
            continue
        n_text += 1
        raw = z.read(n)
        try:
            s = raw.decode("utf-8")
        except UnicodeDecodeError as e:
            problems.append("%s: 非 UTF-8 (%r)" % (n, e))
            continue
        if "\ufffd" in s:
            problems.append("%s: 含 U+FFFD" % n)
        if "\x00" in s:
            problems.append("%s: 含 NUL" % n)
        if n.lower().endswith((".xhtml", ".opf", ".xml")) and not raw.startswith(b"<?xml"):
            problems.append("%s: 缺 XML 声明" % n)
    c.detail["text_entries"] = n_text
    c.detail["problems"] = problems
    if problems:
        c.fail("%d 个问题" % len(problems))
    else:
        c.note("%d 个文本条目全部严格 UTF-8 可解码，无 U+FFFD、无 NUL，XML 声明齐全" % n_text)
    checks.append(c)

    # C10 与 book.md 逐页比对（缺字检查）
    c = Check("C10", "章文本与导入结果 book.md 逐页一致（无缺字/截断）")
    if not md_path:
        c.info("未找到 book.md，跳过比对")
    else:
        md_pages = parse_book_md(md_path)
        c.detail["md"] = os.path.relpath(md_path, ROOT)
        rows = []
        norm = lambda s: s.replace("\r\n", "\n").strip()
        for i, href in enumerate(chapters, 1):
            pg = md_pages.get(i, {})
            ep = chapter_texts.get(href, {})
            same_h = norm(ep.get("hakubun", "")) == norm(pg.get("hakubun", ""))
            same_k = norm(ep.get("kakikudashi", "")) == norm(pg.get("kakikudashi", ""))
            rows.append({"page": i, "href": href, "hakubun_equal": same_h,
                         "kakikudashi_equal": same_k,
                         "epub_h": len(norm(ep.get("hakubun", ""))), "md_h": len(norm(pg.get("hakubun", ""))),
                         "epub_k": len(norm(ep.get("kakikudashi", ""))), "md_k": len(norm(pg.get("kakikudashi", "")))})
            if not same_h or not same_k:
                c.fail("第 %d 页（%s）文本不一致：hakubun=%s kakikudashi=%s" % (i, href, same_h, same_k))
        c.detail["pages"] = rows
        if c.status == "PASS":
            c.note("%d 页 hakubun/kakikudashi 与 book.md 逐字一致（kaeriten 无对照源，未比对）" % len(rows))
    checks.append(c)

    # I1 ruby 标记（信息）
    c = Check("I1", "返り点是否以 <ruby> 标记（信息项）")
    ruby_total = 0
    for href in chapters:
        ruby_total += z.read(href).count(b"<ruby")
    c.detail["ruby_tags"] = ruby_total
    c.info("章节内 <ruby> 标记 %d 个；返り点以普通字符内嵌在 div.kaeriten 文本中（非 ruby 注音）" % ruby_total)
    checks.append(c)

    # I2 spine 含 nav（信息）
    c = Check("I2", "spine 是否把 nav 目录列为阅读流首页（信息项）")
    if "OEBPS/content.opf" in infos:
        c.detail["spine_refs"] = [r.get("idref") for r in ET.fromstring(z.read("OEBPS/content.opf")).iter(OPF_NS + "itemref")]
    else:
        c.detail["spine_refs"] = []
    if c.detail["spine_refs"] and c.detail["spine_refs"][0] == "nav":
        c.info("spine 第 1 项为 nav：阅读器可能把目录页显示为书的第一页（EPUB3 允许）")
    else:
        c.note("spine 未把 nav 列为首页")
    checks.append(c)

    n_fail = sum(1 for x in checks if x.status == "FAIL")
    verdict = "PASS" if n_fail == 0 else "FAIL"
    payload = {"night": 155, "epub": meta, "verdict": verdict, "n_fail": n_fail,
               "checks": [x.to_dict() for x in checks]}
    print("\n=== Night 155 EPUB 结构验证 ===")
    for x in checks:
        print("[%s] %s %s" % (x.status, x.id, x.title))
        for n in x.notes:
            print("        - %s" % n)
    print("\nverdict: %s (fail=%d)" % (verdict, n_fail))
    if arg.json:
        with open(arg.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        print("json: %s" % os.path.relpath(arg.json, ROOT))
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
