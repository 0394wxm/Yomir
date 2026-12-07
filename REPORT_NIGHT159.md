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

### Calibre screenshots — evidence limitation

The Pillow-based script `eval/n159_calibre_test.py` launched Calibre ebook-viewer against the exported EPUB and saved these nonempty PNG captures (all 1366×768):

| File | Bytes | SHA-256 |
|---|---:|---|
| `eval/n159_reader_01_initial.png` | 127,261 | `68B8EB85C05B448DD219D6C361598334D856BACD6D15F7BE3580B96CB11A0C75` |
| `eval/n159_reader_02_loaded.png` | 127,257 | `8521DE846BB865B55A56DDB9197CA36983AA4D620162129696487065D8E957DB` |
| `eval/n159_reader_03_toc.png` | 127,144 | `D6EF1544659C7EA5E1CEAFEC85F5E99E3EC303E3EDB22D0A02FC66EE6A50E379` |

The screenshot files were captured, but their rendered contents were **not visually reviewed in this session**; they are not evidence of a visual PASS for vertical layout, ruby appearance, TOC interaction, or P4 line rendering. A separate PowerShell capture is invalid: `eval/n159_calibre_screenshot.ps1` passed an integer where `CopyFromScreen` requires a `System.Drawing.Size`; its 4,196-byte PNG has an empty image bounding box and is excluded from evidence.

## Deliverables and scope control

N159 implementation/report files are `backend/epub_export.py`, `backend/main.py`, `tests/test_export_epub.py`, `README.md`, `LICENSE`, `REPORT_NIGHT159.md`, `SHIFT_LOG.md`, and the N159 acceptance-log row in `ACCEPT_LOG.md`. Evidence artifacts remain in the working directory and are not part of the intended commit. In particular, pre-existing edits to `eval/import_pid_9973821/book.md` and `eval/night130_mech_verify.txt`, along with unrelated untracked work, are intentionally left untouched.

No push was performed.
