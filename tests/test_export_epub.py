# -*- coding: utf-8 -*-
"""
test_export_epub.py — EPUB 导出的离线验证（NIGHT52）。

约定与 test_api.py 相同：临时 DB（import 前设环境变量）、进程内 TestClient。
不联网、不依赖 OCR 真模型（引擎经 startup 缓存后复用）。

EPUB 3 关键不变式：
  * mimetype 是第一个 zip 条目、ZIP_STORED、内容逐字节 == "application/epub+zip"；
  * container.xml / content.opf / nav.xhtml / chapter-*.xhtml 全部是 well-formed XML；
  * 同一输入除 dcterms:modified（N159 P5=导出当刻 UTC）外逐字节确定（uuid5 + created_at 派生 zip 时间戳）；
  * 文本经 XML 转义（OCR 噪音含 < > & 不会破坏 xhtml）。
"""
import io
import os
import re
import sys
import zipfile
from unittest import mock
from datetime import datetime, timezone
from xml.etree import ElementTree

# 临时 DB 由根 conftest.py 统一分配（NIGHT54，先于任何测试模块导入生效）；
# 本文件不再自设（全套连跑时旧设置曾是死代码，独立跑才生效）。

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend import db, epub_export  # noqa: E402

_NS_OPF = "http://www.idpf.org/2007/opf"
_NS_DC = "http://purl.org/dc/elements/1.1/"
_NS_XHTML = "http://www.w3.org/1999/xhtml"
_NS_EPUB = "http://www.idpf.org/2007/ops"
_NS_CNT = "urn:oasis:names:tc:opendocument:xmlns:container"

_ROWS = [
    {"id": 1, "hakubun": "王顧左右而言他", "kaeriten_text": "王は左右を顧みて而して他を言う",
     "kakikudashi": "王は左右を顧みて而して他を言う", "created_at": "2026-11-20T23:00:00"},
    {"id": 2, "hakubun": "學<而>時習之 & 不亦說乎", "kaeriten_text": "",
     "kakikudashi": "学びて時に習ふ", "created_at": "2026-11-20T23:30:00"},
]


def _parse_xml(data):
    return ElementTree.parse(io.BytesIO(data)).getroot()


def _assert_modified_recent(text, t0, t1):
    """N159 P5: dcterms:modified 可解析为 UTC 秒级 ISO 8601，且落在导出前后时刻之间。"""
    mod = datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    assert t0.replace(microsecond=0) <= mod <= t1, "modified=%r 不在 [%r, %r]" % (text, t0, t1)


def _assert_epub_equal_except_modified(a, b):
    """N159 P5: 同输入两次导出——除 content.opf 的 dcterms:modified 行外逐字节一致。"""
    za, zb = zipfile.ZipFile(io.BytesIO(a)), zipfile.ZipFile(io.BytesIO(b))
    assert za.namelist() == zb.namelist()
    for name in za.namelist():
        assert za.getinfo(name).date_time == zb.getinfo(name).date_time, "zip 时间戳不一致: %s" % name
        if name == "OEBPS/content.opf":
            continue
        assert za.read(name) == zb.read(name), "非 OPF 条目不一致: %s" % name
    oa = za.read("OEBPS/content.opf").decode("utf-8").splitlines()
    ob = zb.read("OEBPS/content.opf").decode("utf-8").splitlines()
    assert len(oa) == len(ob)
    diff = [(x, y) for x, y in zip(oa, ob) if x != y]
    assert all("dcterms:modified" in x and "dcterms:modified" in y for x, y in diff), \
        "OPF 出现 modified 以外的差异行: %r" % (diff,)


@pytest.fixture(scope="module")
def client():
    from backend.main import app

    with TestClient(app) as c:
        yield c


# --------------------------------------------------------------------------
# 纯模块级（不碰 DB / 不碰 API）
# --------------------------------------------------------------------------
def test_mimetype_first_entry_stored_exact():
    data = epub_export.build_epub(_ROWS)
    z = zipfile.ZipFile(io.BytesIO(data))
    names = z.namelist()
    assert names[0] == "mimetype"
    info = z.getinfo("mimetype")
    assert info.compress_type == zipfile.ZIP_STORED
    assert z.read("mimetype") == b"application/epub+zip"


def test_zip_layout_and_all_xml_wellformed():
    data = epub_export.build_epub(_ROWS)
    z = zipfile.ZipFile(io.BytesIO(data))
    names = z.namelist()
    assert names[1] == "META-INF/container.xml"
    assert "OEBPS/content.opf" in names and "OEBPS/nav.xhtml" in names
    assert "OEBPS/style.css" in names
    assert names.count("OEBPS/text/chapter-01.xhtml") == 1
    # 每个条目都是 well-formed XML（css 除外）
    for name in names:
        if name.endswith(".xhtml") or name.endswith(".xml") or name.endswith(".opf"):
            _parse_xml(z.read(name))


def test_opf_metadata_manifest_spine():
    data = epub_export.build_epub(_ROWS)
    z = zipfile.ZipFile(io.BytesIO(data))
    root = _parse_xml(z.read("OEBPS/content.opf"))
    assert root.tag == "{%s}package" % _NS_OPF
    assert root.get("unique-identifier") == "book-id"
    ident = root.find(".//{%s}identifier" % _NS_DC)
    assert ident is not None and ident.text.startswith("urn:uuid:")
    modified = root.find('.//{%s}meta[@property="dcterms:modified"]' % _NS_OPF)
    assert modified is not None
    # N159 P5: modified = 导出当刻 UTC（不再固定 1980）；此处仅验证格式可解析
    assert re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$", modified.text)
    nav = root.find('.//{%s}item[@id="nav"]' % _NS_OPF)
    assert nav is not None and nav.get("properties") == "nav"
    hrefs = {i.get("href") for i in root.findall(".//{%s}item" % _NS_OPF)}
    assert hrefs >= {"nav.xhtml", "style.css", "text/chapter-01.xhtml", "text/chapter-02.xhtml"}


def test_nav_and_chapter_content():
    data = epub_export.build_epub(_ROWS)
    z = zipfile.ZipFile(io.BytesIO(data))
    nav = _parse_xml(z.read("OEBPS/nav.xhtml"))
    # <nav> 是 XHTML 元素；epub 命名空间在 *属性* epub:type 上
    toc = nav.find(".//{%s}nav" % _NS_XHTML)
    assert toc is not None and toc.get("{%s}type" % _NS_EPUB) == "toc"
    links = [a.get("href") for a in toc.findall(".//{%s}a" % _NS_XHTML)]
    assert links == ["text/chapter-01.xhtml", "text/chapter-02.xhtml"]

    ch1 = z.read("OEBPS/text/chapter-01.xhtml").decode("utf-8")
    assert "王顧左右而言他" in ch1
    assert "王は左右を顧みて而して他を言う" in ch1
    ch2 = z.read("OEBPS/text/chapter-02.xhtml").decode("utf-8")
    # XML 转义：原文里的 < > & 必须以实体出现，raw 字符不能出现在文本位
    assert "學&lt;而&gt;時習之 &amp; 不亦說乎" in ch2
    assert "學<而>時習之" not in ch2


def test_determinism_byte_identical_and_uuid_sensitive():
    """N159 P5: 同一输入除 dcterms:modified 外逐字节一致。"""
    t0 = datetime.now(timezone.utc).replace(microsecond=0)
    a = epub_export.build_epub(_ROWS)
    t1 = datetime.now(timezone.utc).replace(microsecond=0)
    b = epub_export.build_epub(_ROWS)
    _assert_epub_equal_except_modified(a, b)
    # modified 落在导出前后
    za, zb = zipfile.ZipFile(io.BytesIO(a)), zipfile.ZipFile(io.BytesIO(b))
    for z in (za, zb):
        root = _parse_xml(z.read("OEBPS/content.opf"))
        modified = root.find('.//{%s}meta[@property="dcterms:modified"]' % _NS_OPF).text
        _assert_modified_recent(modified, t0, t1)
    # 内容变更 → uuid5 变、非 modified 字节也变
    changed = [dict(_ROWS[0], kakikudashi="王は左右を顧みて他を言う")]
    c = epub_export.build_epub(changed + _ROWS[1:])
    assert a != c
    za, zc = zipfile.ZipFile(io.BytesIO(a)), zipfile.ZipFile(io.BytesIO(c))
    ua = _parse_xml(za.read("OEBPS/content.opf")).find(".//{%s}identifier" % _NS_DC).text
    uc = _parse_xml(zc.read("OEBPS/content.opf")).find(".//{%s}identifier" % _NS_DC).text
    assert ua != uc


def test_empty_rows_still_builds():
    data = epub_export.build_epub([])
    z = zipfile.ZipFile(io.BytesIO(data))
    assert "mimetype" in z.namelist()
    root = _parse_xml(z.read("OEBPS/content.opf"))
    assert root.find(".//{%s}itemref" % _NS_OPF) is not None


def test_created_at_missing_zip_falls_back_modified_real():
    """N159 P5: created_at 坏/缺 → zip 时间戳仍回退 1980 下限；
    但 dcterms:modified 不再回退，恒为导出当刻 UTC。"""
    rows = [{"id": 9, "hakubun": "x", "kaeriten_text": "", "kakikudashi": "y",
             "created_at": "not-a-date"}]
    t0 = datetime.now(timezone.utc).replace(microsecond=0)
    data = epub_export.build_epub(rows)
    t1 = datetime.now(timezone.utc).replace(microsecond=0)
    z = zipfile.ZipFile(io.BytesIO(data))
    # zip 条目时间戳回退 DOS 下限（确定性部分不变）
    assert z.getinfo("mimetype").date_time == (1980, 1, 1, 0, 0, 0)
    root = _parse_xml(z.read("OEBPS/content.opf"))
    modified = root.find('.//{%s}meta[@property="dcterms:modified"]' % _NS_OPF)
    assert modified.text != "1980-01-01T00:00:00Z"
    _assert_modified_recent(modified.text, t0, t1)


# --------------------------------------------------------------------------
# N159 P4: 白文行末 CRLF 不得折成空格（.hakubun white-space: pre-line）
# --------------------------------------------------------------------------
def test_hakubun_css_pre_line():
    """N159 P4: .hakubun 必须 white-space: pre-line——OCR 行末换行保留（纵排=换列）、
    多余空格折叠；不能是 normal（会把 CRLF 折成空格、挤成一列）。"""
    data = epub_export.build_epub(_ROWS)
    z = zipfile.ZipFile(io.BytesIO(data))
    css = z.read("OEBPS/style.css").decode("utf-8")
    m = re.search(r"\.hakubun\s*\{[^}]*\}", css)
    assert m, "style.css 缺少 .hakubun 规则"
    assert "white-space: pre-line" in m.group(0), ".hakubun 未设 pre-line: %r" % m.group(0)


def test_hakubun_crlf_preserved_not_folded():
    """N159 P4: 白文里的 CRLF 经 escape 后原样进入 XHTML 文本层（不被换成空格）；
    配合 pre-line，阅读器把每行排成一列而非挤成一行。"""
    hakubun = "学而時習之\r\n不亦說乎\r\n有朋自遠方来"
    rows = [{"id": 1, "hakubun": hakubun, "kaeriten_text": "", "kakikudashi": "",
             "created_at": "2026-11-20T23:00:00"}]
    data = epub_export.build_epub(rows)
    z = zipfile.ZipFile(io.BytesIO(data))
    ch = z.read("OEBPS/text/chapter-01.xhtml").decode("utf-8")
    div = ch.split('<div class="hakubun">')[1].split("</div>")[0]
    # 无 < > & 时 escape 为恒等——文本层逐字保留 CRLF，未折成空格
    assert div == hakubun
    assert "学而時習之 不亦說乎" not in div


# --------------------------------------------------------------------------
# N156: 章节样式表断链修复（href="../style.css"）
# --------------------------------------------------------------------------
def test_chapter_stylesheet_href_resolves_in_package():
    """N156: 章节在 OEBPS/text/，href=../style.css 解析到 OEBPS/style.css（可达）。"""
    import posixpath
    data = epub_export.build_epub(_ROWS)
    z = zipfile.ZipFile(io.BytesIO(data))
    infos = {i.filename for i in z.infolist()}
    for name in z.namelist():
        if not name.startswith("OEBPS/text/") or not name.endswith(".xhtml"):
            continue
        root = _parse_xml(z.read(name))
        links = [l for l in root.iter("{%s}link" % _NS_XHTML)
                 if (l.get("rel") or "").lower() == "stylesheet"]
        assert len(links) == 1, "%s: expected 1 stylesheet link" % name
        href = links[0].get("href")
        assert href == "../style.css", "%s: href=%r (expected ../style.css)" % (name, href)
        resolved = posixpath.normpath(posixpath.join(posixpath.dirname(name), href))
        assert resolved in infos, "%s: resolved %r not in package" % (name, resolved)


def test_nav_stylesheet_href_resolves_in_package():
    """N156: nav 在 OEBPS/，href=style.css 解析到 OEBPS/style.css（仍可达、不变）。"""
    import posixpath
    data = epub_export.build_epub(_ROWS)
    z = zipfile.ZipFile(io.BytesIO(data))
    infos = {i.filename for i in z.infolist()}
    root = _parse_xml(z.read("OEBPS/nav.xhtml"))
    links = [l for l in root.iter("{%s}link" % _NS_XHTML)
             if (l.get("rel") or "").lower() == "stylesheet"]
    assert len(links) == 1
    href = links[0].get("href")
    assert href == "style.css", "nav href=%r (expected style.css)" % href
    resolved = posixpath.normpath(posixpath.join("OEBPS", href))
    assert resolved in infos, "nav resolved %r not in package" % resolved


def test_all_xhtml_stylesheets_reachable():
    """N156: 复用 C8 逻辑——全部 XHTML 的样式表 href 解析后在包内可达。"""
    import posixpath
    data = epub_export.build_epub(_ROWS)
    z = zipfile.ZipFile(io.BytesIO(data))
    infos = {i.filename for i in z.infolist()}
    xhtmls = [n for n in z.namelist() if n.endswith(".xhtml")]
    assert len(xhtmls) == 3  # nav + 2 chapters
    for name in xhtmls:
        root = _parse_xml(z.read(name))
        for l in root.iter("{%s}link" % _NS_XHTML):
            if (l.get("rel") or "").lower() != "stylesheet":
                continue
            href = l.get("href")
            resolved = posixpath.normpath(posixpath.join(posixpath.dirname(name), href))
            assert resolved in infos, "%s: href=%r -> %r (not in package)" % (name, href, resolved)


def test_epub_zip_entries_n156():
    """N156: 用 zipfile 逐项核对——mimetype/content.opf/nav.xhtml/style.css/章节齐全。"""
    data = epub_export.build_epub(_ROWS)
    z = zipfile.ZipFile(io.BytesIO(data))
    names = z.namelist()
    required = {"mimetype", "META-INF/container.xml",
                "OEBPS/content.opf", "OEBPS/nav.xhtml", "OEBPS/style.css",
                "OEBPS/text/chapter-01.xhtml", "OEBPS/text/chapter-02.xhtml"}
    assert required <= set(names), "missing: %s" % (required - set(names))
    # style.css 内容不变
    css = z.read("OEBPS/style.css").decode("utf-8")
    assert "writing-mode: vertical-rl" in css


# --------------------------------------------------------------------------
# 端点级（TestClient + 临时 DB）
# --------------------------------------------------------------------------
def _testclient_guest_subject_id():
    """TestClient 请求的 peer host 为 "testclient"；按 auth 同算法算出
    与 endpoint 主体解析一致的 guest_subject_id，用于 save_kundoku 主体的显式赋值
    （N162 owner 隔离：落库记录必须带主体，否则导出端点会因 owner 过滤而 404）。"""
    from backend import auth
    req = mock.Mock()
    req.cookies = {}
    req.client = mock.Mock()
    req.client.host = "testclient"
    req.headers = {}
    stype, sid, _limit = auth.get_client_subject(req)
    return sid


def test_export_endpoint_roundtrip(client):
    rid = db.save_kundoku("王顧左右而言他", "王は左右を顧みて而して他を言う",
                          "王は左右を顧みて而して他を言う",
                          guest_subject_id=_testclient_guest_subject_id())
    r = client.get("/api/export/epub?ids=%d" % rid)
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/epub+zip"
    assert "attachment" in r.headers["content-disposition"]
    data = r.content
    z = zipfile.ZipFile(io.BytesIO(data))
    assert z.namelist()[0] == "mimetype"
    ch1 = z.read("OEBPS/text/chapter-01.xhtml").decode("utf-8")
    assert "王は左右を顧みて而して他を言う" in ch1


def test_export_endpoint_default_limit_and_order(client):
    rid2 = db.save_kundoku("梁惠王曰", "梁恵王曰く", "梁恵王曰く",
                           guest_subject_id=_testclient_guest_subject_id())
    r = client.get("/api/export/epub?limit=1")
    assert r.status_code == 200
    z = zipfile.ZipFile(io.BytesIO(r.content))
    names = [n for n in z.namelist() if n.startswith("OEBPS/text/")]
    assert len(names) == 1
    assert "梁恵王曰く" in z.read(names[0]).decode("utf-8")


def test_export_endpoint_missing_id_404_and_bad_ids_400(client):
    r = client.get("/api/export/epub?ids=999999999")
    assert r.status_code == 404
    r = client.get("/api/export/epub?ids=abc")
    assert r.status_code == 400


def test_export_endpoint_skips_resultless_requests(client):
    """无 results 的 request（理论上不该有，防御性）被跳过，不进 EPUB。"""
    sid = _testclient_guest_subject_id()
    conn = db.get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO requests (hakubun, guest_subject_id, created_at)"
            " VALUES ('孤儿请求', ?, '2026-11-20T23:59:00')", (sid,))
        orphan_id = cur.lastrowid
        conn.commit()
    finally:
        conn.close()
    rid = db.save_kundoku("有結果", "ある", "ある",
                          guest_subject_id=_testclient_guest_subject_id())
    r = client.get("/api/export/epub?ids=%d,%d" % (orphan_id, rid))
    assert r.status_code == 200
    z = zipfile.ZipFile(io.BytesIO(r.content))
    names = [n for n in z.namelist() if n.startswith("OEBPS/text/")]
    assert len(names) == 1
    body = z.read(names[0]).decode("utf-8")
    assert "孤儿请求" not in body and "ある" in body


# --------------------------------------------------------------------------
# NIGHT53: POST /api/export/epub（客户端文本直接导出，不要求落库）
# --------------------------------------------------------------------------
def test_export_raw_post_roundtrip(client):
    r = client.post("/api/export/epub", json={
        "title": "漢文 白文",
        "chapters": [{"hakubun": "学<而>時習之"}, {"hakubun": "有朋自遠方来"}],
    })
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/epub+zip"
    z = zipfile.ZipFile(io.BytesIO(r.content))
    names = [n for n in z.namelist() if n.startswith("OEBPS/text/")]
    assert len(names) == 2
    ch1 = z.read("OEBPS/text/chapter-01.xhtml").decode("utf-8")
    assert "学&lt;而&gt;時習之" in ch1
    # kakikudashi 为空 = 纯白文章节，不渲染空训读段
    assert "書き下し文" not in ch1


def test_export_raw_post_empty_chapters_400(client):
    r = client.post("/api/export/epub", json={"chapters": []})
    assert r.status_code == 400
    r = client.post("/api/export/epub", json={"chapters": [{"hakubun": "  ", "kakikudashi": ""}]})
    assert r.status_code == 400


def test_export_raw_post_too_many_400(client):
    r = client.post("/api/export/epub", json={"chapters": [{"hakubun": "x"}] * 501})
    assert r.status_code == 400


def test_export_raw_post_title_fallback(client):
    r = client.post("/api/export/epub", json={"title": "  ", "chapters": [{"hakubun": "天命"}]})
    assert r.status_code == 200
    z = zipfile.ZipFile(io.BytesIO(r.content))
    opf = z.read("OEBPS/content.opf").decode("utf-8")
    assert "漢文 書き下し文" in opf


def test_export_raw_post_deterministic(client):
    """N159 P5: 直渡し导出同输入——除 dcterms:modified 外逐字节一致。"""
    body = {"title": "t", "chapters": [{"hakubun": "王顧左右而言他", "kakikudashi": "王は左右を顧みて"}]}
    a = client.post("/api/export/epub", json=body).content
    b = client.post("/api/export/epub", json=body).content
    _assert_epub_equal_except_modified(a, b)


# --------------------------------------------------------------------------
# NIGHT157: P2 返り点 → <ruby><rt> 附着 + P3 OPF nav linear="no"
# --------------------------------------------------------------------------
def test_chapter_ruby_markers_attach_to_preceding_kanji():
    """N157 P2: marker 字符应仅在紧邻前字为宿主汉字时转为 <ruby><rt>；
    行首标记、无宿主的连续标记保持内嵌（原样转义）。"""
    from backend.epub_export import _kaeriten_to_ruby_xhtml as f
    # 单标记附着（レ 绝无歧义，无需白文对齐即可识别）
    assert f("為レ残") == "<ruby>為<rt>レ</rt></ruby>残"
    # 连续标记附着在同一宿主（一 和 レ 相对于白文「不堪」为插入标记）
    assert f("不一レ堪", "不堪") == "<ruby>不<rt>一レ</rt></ruby>堪"
    # 行首标记无宿主 -> 保持内嵌
    assert f("レ行首") == "レ行首"
    # 连续标记首个无宿主 -> 全部内嵌
    assert f("一一共") == "一一共"
    # 标点/换行后无宿主 -> 内嵌
    assert f("句。レ次") == "句。レ次"
    assert f("行\nレ次") == "行\nレ次"


def test_chapter_ruby_with_real_sample():
    """N157 P2: 真实 n156 样本按白文对齐只转确定的返り点。"""
    from backend.epub_export import _kaeriten_to_ruby_xhtml as f
    # n156_chapters.json 第1章片段 + 对应白文
    s = "詮地聖上益御暇袴為レ残恐二悦至極ニ奉存候一"
    h = "詮地聖上益御暇袴被為残恐悦至極ニ奉存候"
    out = f(s, h)
    # 為レ -> ruby（对应「為」后插入），恐二 -> ruby（对应「恐」后插入），候一 -> ruby（对应「候」后插入）
    assert "<ruby>為<rt>レ</rt></ruby>" in out
    assert "<ruby>恐<rt>二</rt></ruby>" in out
    assert "<ruby>候<rt>一</rt></ruby>" in out
    # 詮地、聖上 在白文里本来就有「地」「上」 -> 不应变 ruby（对齐消歧）
    assert "<ruby>詮<rt>地</rt></ruby>" not in out
    assert "<ruby>聖<rt>上</rt></ruby>" not in out
    # 但它们仍被正常转义输出
    assert "詮地" in out and "聖上" in out


def test_opf_nav_linear_no():
    """N157 P3: content.opf spine 中 nav itemref 必须带 linear="no"；
    章节 itemref 不应带 linear 属性。"""
    from backend.epub_export import build_epub
    rows = [
        {"id": 1, "hakubun": "王顧左右而言他", "kaeriten_text": "王は左右を顧みてレ",
         "kakikudashi": "王は左右を顧みて", "created_at": "2026-11-20T23:00:00"},
    ]
    data = build_epub(rows)
    z = zipfile.ZipFile(io.BytesIO(data))
    opf = z.read("OEBPS/content.opf").decode("utf-8")
    # nav itemref 必须带 linear="no"
    assert 'idref="nav" linear="no"' in opf
    # 章节 itemref 不应带 linear
    assert 'idref="ch1"' in opf
    # 章节 itemref 中无 linear="no"（或 linear="yes"）
    ch1_ref = [line for line in opf.splitlines() if 'idref="ch1"' in line][0]
    assert "linear" not in ch1_ref
