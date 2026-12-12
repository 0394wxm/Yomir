# -*- coding: utf-8 -*-
"""
epub_export.py — 訓読結果の EPUB 3 書き出し（NIGHT52，ROADMAP 产品深水区「导出 EPUB / PDF」）。

设计要点：
  * **纯标准库**（zipfile + xml.sax.saxutils），不加依赖、全离线、全内存（BytesIO，
    不落临时文件）。
  * **准逐字节确定性**（N159 P5 起）：UUID 用 uuid5（内容哈希派生），zip 条目时间戳
    从条目 created_at 派生（无则取固定下限）；dcterms:modified 改为导出当刻 UTC。
    同一输入两次导出仅 dcterms:modified 一字段（及其压缩字节）不同，其余逐字节一致。
  * 縦書き：style.css 用 writing-mode: vertical-rl（EPUB3 标准做法，日文书阅读器
    都走这条）；不用图片、不用 JS。阅读器不支持时回退横排，内容仍可读。
  * 条目名全部是常量/编号派生，无用户输入进文件名，无路径穿越面。
  * PDF 不在本夜范围：CJK 縦書き PDF 需要嵌入字体的排版引擎，本机离线做不了
    逐字正确的组版（见 REPORT_NIGHT52.md）。

条目数据（rows，与 db.get_history 返回形状一致）：
    {"id", "hakubun", "kaeriten_text", "kakikudashi", "created_at", ...}
"""
import io
import uuid
import zipfile
from difflib import SequenceMatcher
from datetime import datetime, timezone
from xml.sax.saxutils import escape

# EPUB 3.3 要求的 mimetype（必须第一个条目、ZIP_STORED、无额外字节）
MIMETYPE = "application/epub+zip"

DEFAULT_TITLE = "漢文 書き下し文"

# zip 时间戳下限（DOS 纪元从 1980 起）
_ZIP_MIN = (1980, 1, 1, 0, 0, 0)

_CONTAINER = u"""<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles>
    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>
  </rootfiles>
</container>
"""

_CSS = u"""/* NIGHT52: 縦書き（EPUB3 writing-mode）。阅读器不支持时自动回退横排。 */
body { writing-mode: vertical-rl; line-height: 2; margin: 1em; }
h1, h2, h3 { margin: 0 0 0.5em 0; }
/* N159 P4: OCR 行末 CRLF 不得折成空格——pre-line 保留换行（纵排=换列）、折叠多余空格。
   HTML 解析器先把 CRLF 归一为 LF；XHTML 文本层不动，ruby/書き下し文渲染不变。 */
.hakubun { color: #333; margin-bottom: 1em; white-space: pre-line; }
.kakikudashi { font-weight: normal; }
"""

_XHTML_HEAD = u"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<head><title>%s</title><link rel="stylesheet" type="text/css" href="%s"/></head>
<body>
"""


def _parse_ts(ts):
    """created_at（db.py 的 isoformat 秒级）-> datetime；解析失败返回 None。"""
    try:
        return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S")
    except (TypeError, ValueError):
        return None


def _book_uuid(rows, title):
    """uuid5（SHA-1 派生）：同内容同 UUID，不同内容必不同。"""
    key = u"\n".join([title] + [
        u"%s|%s|%s|%s" % (r.get("id"), r.get("hakubun", ""),
                          r.get("kaeriten_text", ""), r.get("kakikudashi", ""))
        for r in rows])
    return str(uuid.uuid5(uuid.NAMESPACE_URL, u"kanbun-epub:" + key))


def _modified_and_dt(rows):
    """N159 P5: dcterms:modified = 导出当刻 UTC；zip 时间戳仍从 created_at 派生（确定性）。"""
    modified = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    dts = [d for d in (_parse_ts(r.get("created_at")) for r in rows) if d]
    if not dts:
        return modified, _ZIP_MIN
    newest = max(dts)
    return (modified,
            (max(newest.year, 1980), newest.month, newest.day,
             newest.hour, newest.minute, newest.second))


_KAERITEN_MARKERS = set(u"レ一二三四上下中甲乙丙丁天地人\u3191\u3192\u3193\u3194\u3195\u3196\u3197\u3198\u3199\u319a\u319b\u319c\u319d\u319e\u319f")
_BOUNDARY_CHARS = set(u"\n\r\t 、。，．・「」『』（）！？―ー<>&")

# N168 N2: difflib SequenceMatcher 对超长文本 O(n²) 级别会卡死导出。
# 超过此阈值时跳过对齐消歧，仅保留原始标记位置（返り点仍保留）。
_DIFFLIB_MAX_CHARS = 6000


def _kaeriten_marker_positions(kaeriten_text, hakubun):
    """Return marker positions, using hakubun alignment to disambiguate normalized kanji.

    N168 N2: source/target 超过 _DIFFLIB_MAX_CHARS(6000) 时跳过 difflib 对齐，
    仅返回原始 Unicode 返り点 ligature 位置——避免超长文本 O(n²) 卡住导出。
    """
    positions = {i for i, char in enumerate(kaeriten_text)
                 if char == u"レ" or u"\u3191" <= char <= u"\u319f"}
    if not hakubun:
        return positions

    target = [(i, c) for i, c in enumerate(kaeriten_text) if not c.isspace()]
    source = u"".join(c for c in hakubun if not c.isspace())
    target_text = u"".join(c for _, c in target)
    # N168 N2: 超长文本跳过 difflib 对齐，仅保留原始标记位置
    if len(source) > _DIFFLIB_MAX_CHARS or len(target_text) > _DIFFLIB_MAX_CHARS:
        return positions
    matcher = SequenceMatcher(None, source, target_text, autojunk=False)
    for tag, _i1, _i2, j1, j2 in matcher.get_opcodes():
        if tag == "insert":
            positions.update(target[i][0] for i in range(j1, j2)
                             if target[i][1] in _KAERITEN_MARKERS)
    return positions


def _kaeriten_to_ruby_xhtml(kaeriten_text: str, hakubun: str = "") -> str:
    """N157 P2: render confirmed kaeriten markers as standard HTML5/EPUB3 ruby.

    Normalized marker glyphs overlap ordinary kanji, so only characters inserted
    relative to hakubun (or raw Unicode kaeriten ligatures) are treated as markers.
    Markers attach to the preceding host; unhosted markers remain inline.
    """
    if not kaeriten_text:
        return ""
    marker_positions = _kaeriten_marker_positions(kaeriten_text, hakubun)
    out = []
    current_host = None
    current_markers = []

    def flush_host():
        nonlocal current_host, current_markers
        if current_host is not None:
            escaped_host = escape(current_host)
            if current_markers:
                escaped_rt = escape(u"".join(current_markers))
                out.append(u"<ruby>%s<rt>%s</rt></ruby>" % (escaped_host, escaped_rt))
            else:
                out.append(escaped_host)
            current_host = None
            current_markers = []

    for i, char in enumerate(kaeriten_text):
        if i in marker_positions:
            if current_host is not None:
                current_markers.append(char)
            else:
                out.append(escape(char))
        elif char in _BOUNDARY_CHARS:
            flush_host()
            out.append(escape(char))
        else:
            flush_host()
            current_host = char

    flush_host()
    return u"".join(out)


def _build_opf(rows, title, uuid_str, modified):
    opf_items = [u'    <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
                 u'    <item id="css" href="style.css" media-type="text/css"/>']
    opf_refs = []
    for i in range(1, len(rows) + 1):
        opf_items.append(u'    <item id="ch%d" href="text/chapter-%02d.xhtml" media-type="application/xhtml+xml"/>' % (i, i))
        opf_refs.append(u'    <itemref idref="ch%d"/>' % i)
    return u"""<?xml version="1.0" encoding="UTF-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="book-id" xml:lang="ja">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:identifier id="book-id">urn:uuid:%s</dc:identifier>
    <dc:title>%s</dc:title>
    <dc:language>ja</dc:language>
    <meta property="dcterms:modified">%s</meta>
  </metadata>
  <manifest>
%s
  </manifest>
  <spine>
    <itemref idref="nav" linear="no"/>
%s
  </spine>
</package>
""" % (uuid_str, escape(title), modified, u"\n".join(opf_items), u"\n".join(opf_refs))


def _build_nav(rows, title):
    nav_lis = [u'    <li><a href="text/chapter-%02d.xhtml">%s</a></li>' % (i, escape(u"第%d条" % i))
               for i in range(1, len(rows) + 1)]
    return u"".join([
        _XHTML_HEAD % (u"目次", u"style.css"),
        u'<nav epub:type="toc">\n  <h1>%s</h1>\n  <ol>\n' % escape(title),
        u"\n".join(nav_lis) if nav_lis else u"    <li>（无条目）</li>",
        u"\n  </ol>\n</nav>\n</body>\n</html>\n",
    ])


def _chapter_xhtml(idx, row):
    title = u"第%d条" % idx
    # N156: 章节文件位于 OEBPS/text/ 子目录，样式表在 OEBPS/，href 必须写 ../style.css
    # （N155 写死 style.css → 解析到不存在的 OEBPS/text/style.css → Calibre 回退横排，P1）
    parts = [_XHTML_HEAD % (title, u"../style.css"), u'<section epub:type="chapter">\n']
    parts.append(u"  <h2>%s</h2>\n" % title)
    parts.append(u'  <h3>原文（白文）</h3>\n  <div class="hakubun">%s</div>\n'
                 % escape(row.get("hakubun", "") or ""))
    if row.get("kaeriten_text"):
        parts.append(u'  <h3>返り点付き</h3>\n  <div class="kaeriten">%s</div>\n'
                     % _kaeriten_to_ruby_xhtml(row["kaeriten_text"], row.get("hakubun", "")))
    # N53: kakikudashi 为空 = 纯白文章节（POST 原始文本导出），不渲染空训读段
    if row.get("kakikudashi"):
        parts.append(u'  <h3>書き下し文</h3>\n  <div class="kakikudashi">%s</div>\n'
                     % escape(row["kakikudashi"]))
    parts.append(u'</section>\n</body>\n</html>\n')
    return u"".join(parts)


def build_epub(rows, title=DEFAULT_TITLE):
    """构建 EPUB 3 字节串。rows 按 id 升序；空 rows 也可构建（只有目次）。"""
    rows = list(rows)
    uuid_str = _book_uuid(rows, title)
    modified, zdt = _modified_and_dt(rows)

    def zi(name):
        z = zipfile.ZipInfo(name, date_time=zdt)
        z.compress_type = zipfile.ZIP_DEFLATED
        z.external_attr = 0o600 << 16
        return z

    out = io.BytesIO()
    z = zipfile.ZipFile(out, "w")

    # mimetype 必须第一个条目且 ZIP_STORED
    m = zi("mimetype")
    m.compress_type = zipfile.ZIP_STORED
    z.writestr(m, MIMETYPE.encode("utf-8"))

    z.writestr(zi("META-INF/container.xml"), _CONTAINER.encode("utf-8"))
    z.writestr(zi("OEBPS/content.opf"), _build_opf(rows, title, uuid_str, modified).encode("utf-8"))
    z.writestr(zi("OEBPS/nav.xhtml"), _build_nav(rows, title).encode("utf-8"))
    z.writestr(zi("OEBPS/style.css"), _CSS.encode("utf-8"))
    for i, row in enumerate(rows, 1):
        z.writestr(zi("OEBPS/text/chapter-%02d.xhtml" % i),
                   _chapter_xhtml(i, row).encode("utf-8"))
    z.close()
    return out.getvalue()
