# Night 159 Report

## Scope and implementation

**Starting point:** `master` at `d245fca` (N158), aligned with `origin/master` (ahead 0). Work remained on `master`; no branch was created and nothing was pushed.

### P4 — preserve OCR hakubun line breaks in EPUB

- Added `white-space: pre-line` to `.hakubun` in `backend/epub_export.py`.
- XHTML text is not rewritten for this change. The CSS preserves line breaks while collapsing excess spaces; in vertical writing, retained line breaks become separate columns.
- Added tests for the CSS rule and for CRLF text remaining unflattened in the XHTML text layer.

### P5 — export-time OPF metadata, stable ZIP timestamps

- `dcterms:modified` now uses the UTC export time in second-resolution `YYYY-MM-DDTHH:MM:SSZ` format.
- ZIP member timestamps remain derived from the newest valid `created_at`; missing/invalid timestamps still fall back to `(1980, 1, 1, 0, 0, 0)`.
- Same-input exports are now quasi-deterministic: ZIP member names and timestamps, non-OPF member bytes, and all OPF lines other than `dcterms:modified` remain equal. Tests cover the timestamp window and this equality boundary.
- Updated the raw-export comment in `backend/main.py` to describe the separate timestamp behavior.

### License

- Added the standard Apache License 2.0 text as root `LICENSE` (11,358 bytes; SHA-256 `CFC7749B96F63BD31C3C42B5C471BF756814053E847C10F3EB003417BC523D30`).
- Added the license notice and link in `README.md`; updated the test count from 618 to 620.

## Verification

| Check | Result |
|---|---|
| Full test suite (`pytest tests`) | **620 passed** in 82.54s (`eval/n159_pytest_full.txt`) |
| README facts verification | **28/28 PASS** (`eval/n159_verify.txt`) |
| EPUB structure/content validation | **C1–C10 PASS**, 11 ZIP entries (`eval/n159_epub_check_stdout.txt`, `eval/night159_epub_check.json`) |
| Acceptance (`tools/accept_night.py 159`) | **FAIL: 1 fail, 1 skip** in 207.0s; breakdown below (`eval/accept_night_159.json`) |

Acceptance breakdown:

- PASS: pytest (620/620), rule regression, engine smoke, performance envelope (short median 8ms against 3000ms), order-rate measurement.
- SKIP: `eval_integrity`; N159 did not register an evaluation archive, so only `golden.json` was checked (2,000 records, unique IDs, first 1,000 matching `golden_1000`).
- FAIL: `repo_clean`; existing tracked worktree edits and numerous untracked files were present. This was not “fixed” by reverting or staging unrelated files. The acceptance result is therefore **not an overall PASS**.
- Order-rate measurement (measure-only): off 481/488 = 98.57%, strict 296/296 = 100%, 0 degraded pages; on 503/510 = 98.63%, strict 293/293 = 100%, 0 degraded pages.

### Live import/export and EPUB artifact

- Real import pipeline for NDL PID `9973821` completed with **6/6 pages successful, 0 skipped**, OCR 573.8s, kundoku 0.0s (`eval/n159_chain_log.txt`). The resulting book was exported through the live `/api/export/epub` path.
- EPUB: `eval/n159_test.epub`, **18,176 bytes**, SHA-256 `C0A964C88865F0DA3A00285C7AFAF899FA26A04E12A336698EAC306729B7E276`.
- C1–C10 confirmed ZIP CRC/readability, stored-first `mimetype`, container/OPF linkage, six-chapter manifest/spine and navigation, nonempty chapter text, vertical-writing CSS, reachable stylesheets, UTF-8 integrity, and exact hakubun/kakikudashi agreement with the six imported pages.
- Evidence also records `dcterms:modified=2026-12-07T13:29:07Z`, a ZIP `mimetype` timestamp at the 1980 floor for the `created_at=None` case, `.hakubun` `pre-line`, 20 LF and 0 CR in the inspected chapter text, 440 `<ruby>` elements, and nav `linear="no"` (`eval/n159_p4p5_evidence.txt`).

### Calibre reader — visual verification (closed)

A GLM-5.4 vision-capable model reviewed the captured ebook-viewer window screenshots and confirmed all four target properties in the rendered reader.

**Valid evidence (v4, window-level captures via HWND bbox, 733×551):**

| File | Bytes | SHA-256 | Shows |
|---|---:|---|---|
| `eval/n159_v4_00_nav.png` | 29,032 | `3A42CDD975C7C9FABB3CE0714F837C1A9B4A461CBC3D51B9234111CFBEE2867C` | Built-in vertical-rl nav page, 6 TOC links |
| `eval/n159_v4_01_chapter1.png` | 79,678 | `E441F5C7E2C323B3C59DA94EB5F12AD44EC3B8505352EDC923E879E1A716D3C7` | Ch.4 body: vertical-rl, hakubun breaks 「行政ヲ」/「措ス」 |
| `eval/n159_v4_02_chapter1b.png` | 80,886 | `CB77E8C8DF4E12FC6EC57131F79F58983CC2834B4A653E433A4C1A1F108D00CB` | Ch.5 body: vertical-rl, hakubun break 「候得ニ御座候」 |
| `eval/n159_v4_03_pagedown.png` | 84,664 | `F76AB906D35ABC9578B0F42617F2ACC292D154C35C26CC23EBBEFD7AC37A3260` | Ch.5 paged: 返り点 ruby (`レ`/`一`/`ニ`) on kanji right side; hakubun breaks 「寺専所へ出候間拝」/「八月九日」/「廿一日」 |

**Visual verdict (GLM-5.4, images actually seen):**

- **A. vertical-rl — OK.** Chapter body text in figures 2/3/4 is strictly vertical, columns flow right-to-left.
- **B. ruby — OK.** Figure 4 「返り点付き」 section shows small kana/kaeriten ruby (`レ`, `一`, `ニ`) rendered beside host kanji. (The 書き下し文 section was not paged to; only kaeriten ruby was visually confirmed.)
- **C. TOC — OK.** Left panel lists 「第1条」–「第6条」 in all four figures; click navigation and selection highlight work; figure 1 also shows the built-in vertical nav page.
- **D. P4 hakubun line breaks — OK.** Retained line breaks visible as separate columns (「行政ヲ」/「措ス」, 「候得ニ御座候」, 「寺専所へ出候間拝」/「八月九日」/「廿一日」), not collapsed into one block.

Minor non-blocking note: in figures 2/3 the numeral `4`/`5` in the chapter title sits slightly tight against 「第」 with minor overlap — a typographic detail, not a functional defect.

**Excluded captures:** the earlier `eval/n159_reader_01/02/03.png` (127 KB, 1366×768) were full-screen `ImageGrab.grab()` shots that caught the ZCode window, not ebook-viewer — the GLM-5.4 review confirmed no Calibre window was present, so they are excluded as evidence. The PowerShell `eval/n159_calibre_screenshot.ps1` capture (4,196-byte empty PNG) remains invalid and excluded.

Capture method: `eval/n159_calibre_recapture_v4.py` launches ebook-viewer, waits 30 s for rendering, locates the viewer HWND by window title, raises it to foreground, captures the window bbox, and sends a mouse click to the left TOC panel to enter chapter body.

## Deliverables and scope control

N159 implementation/report files are `backend/epub_export.py`, `backend/main.py`, `tests/test_export_epub.py`, `README.md`, `LICENSE`, `REPORT_NIGHT159.md`, `SHIFT_LOG.md`, and the N159 acceptance-log row in `ACCEPT_LOG.md`. Evidence artifacts remain in the working directory and are not part of the intended commit. In particular, pre-existing edits to `eval/import_pid_9973821/book.md` and `eval/night130_mech_verify.txt`, along with unrelated untracked work, are intentionally left untouched.

No push was performed.
