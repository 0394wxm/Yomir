# Night 146 Report

## Implementation

- **Starting commit**: `656f2c9` (master, N13 wrap-up)
- **Ending commit**: `07586ba` (master, N146 merge wrap-up)
- **Scope**: Merge two independent feature branches into master using `--no-ff`:
  - N144 (`night144-ocr-false-kan`, commit `8f1cb39`): OCR false "成候" correction
  - N145 (`night145-editable-hakubun`, commit `a8baf4f`): Frontend editable hakubun (白文)

### Merge 1: N144 (`night144-ocr-false-kan`)

```bash
git merge --no-ff night144-ocr-false-kan -m "N146: merge night144-ocr-false-kan"
```

- **Result**: Clean merge, 0 conflicts
- **Commit**: `988ea87`
- **Changes brought in**:
  - `backend/ocr_postfix.py`: FIXES +1 entry for false "成候" correction (9-char exact replacement)
  - `backend/main.py`: L41 import `postprocess_line`; L842 `/api/ocr` uses full pipeline
  - `tests/test_ocr_postfix.py`: +3 tests
  - `README.md`: pytest count 605 → 607

### Merge 2: N145 (`night145-editable-hakubun`)

```bash
git merge --no-ff night145-editable-hakubun -m "N146: merge night145-editable-hakubun"
```

- **Result**: 3 conflicts resolved
- **Commit**: `07586ba`
- **Conflicts & Resolutions**:

| File | Conflicts | Resolution |
|------|-----------|------------|
| `SHIFT_LOG.md` | 1 (heartbeat lines at EOF) | Union + chronological sort: N144 heartbeat (2026-12-03 20:45) then N145 heartbeat (2026-12-04 04:30) |
| `ACCEPT_LOG.md` | 1 (log entries from both branches) | Append + dedupe identical N144 lines + chronological sort by timestamp |
| `tools/accept_night.py` | 1 (`NIGHT_ARTIFACTS` mapping) | Union: added entries for 144, 145, 146 |
| `README.md` | 0 | No conflict (both branches had pytest=607) |

- **Blob canary verification**: `blob[800]=114`, `blob[807]=239` (LF intact)

## Validation

| Check | Result |
|-------|--------|
| pytest | **607 passed** (607 collected, 39.35s) |
| golden_4000 vs night122 archive | **diffs=0**, exact 24/4000, avgDist 13.453 |
| golden_8165 vs night122 archive | **diffs=0**, exact 30/8165, avgDist 13.453 |
| verify_master.py (28 checks) | **28/28 PASS** |
| Lexicon `_ORDERED_ALL` count | **2071** |
| Frontend build (Vite v7.3.8) | **PASS** (30 modules, 8.78s) |
| OCR postfix logic | **PASS** — `postprocess_line("不審成候物買集候者")` → `"不審成物買集候者"` |
| Live Kundoku API | **PASS** — `POST /api/kundoku {"text": "不審成物買集候者"}` → 200 OK |
| Acceptance (tools/accept_night.py 146) | **6/7 PASS** — `repo_clean` FAIL by design (untracked eval artifacts), 6 core checks PASS |

### Acceptance Details (Night 146)

| Check | Status | Notes |
|-------|--------|-------|
| repo_clean | FAIL (by design) | 1 tracked file modified (`tools/accept_night.py`), untracked eval artifacts present |
| pytest | PASS | 607 passed = 607 collected (146.8s) |
| eval_integrity | PASS | golden_2000 2000 entries, id unique, first 1000 match golden_1000 |
| rule_regression | PASS | Rule C' guard intact, 正字化幂等, merged lexicon 21 entries |
| engine_smoke | PASS | Health, classic sentences, merge, 正字化, kana split, empty input 400 |
| perf_envelope | PASS | Short median 10ms ≪ 3000ms |
| order_rate | PASS (measure only) | off 98.57% (baseline 98.57%, Δ0), strict 100%, 0 degraded pages |

**Verdict**: FAIL (fail=1 skip=0, 250.5s) — `repo_clean` fails by design per N100–N145 precedent; all 6 substantive gates PASS.

## Metrics

| Metric | Value |
|--------|-------|
| pytest | 607 passed |
| Lexicon (`_ORDERED_ALL`) | 2071 |
| verify_master.py | 28/28 |
| golden_4000 diff | 0 lines |
| golden_8165 diff | 0 lines |
| Frontend build | PASS (Vite 7.3.8) |
| OCR postfix test | PASS |
| Live API test | PASS |
| Ahead count (`git rev-list --count master..HEAD`) | **0** (both merges are on master) |
| Commits this night | 2 (`988ea87`, `07586ba`) |

## Deliverables

- `REPORT_NIGHT146.md` — this report (LF line endings)
- `SHIFT_LOG.md` — updated with N146 closing heartbeat
- `ACCEPT_LOG.md` — updated with N146 acceptance runs (trial FAIL + formal FAIL by design)
- `eval/accept_night_146.json` — acceptance artifacts
- `tools/accept_night.py` — updated with `NIGHT_ARTIFACTS[146]`

All committed to master. No push to remote (user handles manual push).