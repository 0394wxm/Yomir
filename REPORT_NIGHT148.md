# Night 148 Report

## Overview

- **Night Type**: Merge Night (合并夜)
- **Starting commit**: `5c484f8` (master, N146 wrap-up)
- **Merge commit**: `08674dc` (`git merge --no-ff night147-ui-overflow`, commit message: `N148: merge night147-ui-overflow`)
- **Branch merged**: `night147-ui-overflow` (HEAD at `826655a`)
- **Scope**: Merge Night 147 UI overflow fixes into `master`. Verify test suite (607 tests), golden 4000/8165 regressions (diffs=0), lexicon size (2071), README facts verification (28/28), Vite frontend build, live API integration, and wide-screen browser overflow behavior on Vite dev server (127.0.0.1:5173).

## Merges & File Changes

| Action / File | Description |
|---------------|-------------|
| Merge `night147-ui-overflow` | `--no-ff` merge of `826655a` into `master` (`08674dc`). Clean merge, 0 conflicts. |
| `frontend/vite.config.ts` | Added `/health` route to Vite dev proxy target (`http://127.0.0.1:8000`) alongside `/api` so frontend dev server engine health check resolves correctly. |
| `tools/accept_night.py` | Registered `148: ["night122_results_4000.json"]` entry in `NIGHT_ARTIFACTS`. |
| `ACCEPT_LOG.md` | Appended Night 148 acceptance test results. |
| `eval/accept_night_148.json` | Generated Night 148 acceptance report artifact. |

## Validation Summary

| Check | Result | Notes |
|-------|--------|-------|
| pytest | **607 passed** | 607 collected in 39.93s, 0 degraded |
| golden_4000 vs night122 | **diffs=0** | avgDist 13.453, exact 24/4000 |
| golden_8165 vs night122 | **diffs=0** | avgDist 13.453, exact 30/8165 |
| verify_readme_facts.py | **28/28 PASS** | All README facts intact |
| Lexicon `_ORDERED_ALL` count | **2071** | Matched |
| README pytest count | **607** | Matched collected pytest count |
| Frontend build (Vite v7.3.8) | **PASS** | 30 modules transformed in 8.50s |
| Live API (`POST /api/kundoku`) | **PASS** | 200 OK |
| Acceptance (`accept_night.py 148`) | **6/7 PASS** | `repo_clean` FAIL by design; 6 core checks PASS |
| Ahead count (`master..night147-ui-overflow`) | **0** | Branch fully contained in `master` |

### Acceptance Details (Night 148)

| Check | Status | Detail |
|-------|--------|--------|
| `repo_clean` | FAIL (by design) | Untracked eval artifacts + uncommitted edits prior to final commit |
| `pytest` | PASS | 607 passed = 607 collected (59.6s) |
| `eval_integrity` | PASS | golden_2000 2000 entries, id unique |
| `rule_regression` | PASS | Rule C' guard intact, 正字化幂等, merged lexicon 21 entries |
| `engine_smoke` | PASS | Health, classic sentences, merge, 正字化, kana split, empty input 400 |
| `perf_envelope` | PASS | Short median 11ms ≪ 3000ms |
| `order_rate` | PASS (measure only) | off 481/488 = 98.57%; strict 296/296 = 100.00% |

**Verdict**: FAIL (fail=1 skip=0, 113.9s) — `repo_clean` FAIL by design per precedent; all 6 substantive gates PASS.

## Wide-Screen Browser Overflow Re-Verification

- **Environment**: Desktop wide screen (viewport 1280×720), Vite dev server on `http://127.0.0.1:5173/`, FastAPI backend on `http://127.0.0.1:8000/`.
- **Sample Text**: `惟昊天之大旱兮，失精和之正理；逢望白雲之蓬勃兮，潏潏而安止。遲清潤之頭洞兮，正重沓而並起；嵬嵬崇岵崔巍兮，時彷彿而有似。屈卷輪而中天兮，象虎驚與龍駭；相搏攘而俱興兮，玄倚儷而時有。`
- **Horizontal Scroll Check**:
  - `window.innerWidth`: 1280px
  - `document.body.scrollWidth`: 1265px
  - `hasHorizontalScroll`: `false` (1265 <= 1280)
- **Output Cards Overflow Check**:
  - Card ① (`.out` 返り点付き原文): width 330px, scrollWidth 330px, `isOverflowing: false`
  - Inner `.vertical-stack` (①): width 310px, scrollWidth 310px, `isOverflowing: false`
  - Card ② (`.out` 書き下し文): width 330px, scrollWidth 330px, `isOverflowing: false`
  - Inner `.vertical-stack` (②): width 310px, scrollWidth 310px, `isOverflowing: false`
  - Card ③ (`.out` 現代語訳): width 330px, scrollWidth 330px, `isOverflowing: false`
  - Card ④ (`.out` 語釈): width 330px, scrollWidth 330px, `isOverflowing: false`
- **Result**: Vertical text blocks stack downward in `.vertical-stack` without horizontal container expansion. Page content remains fully visible by scrolling vertically down.

## Metrics

| Metric | Value |
|--------|-------|
| pytest | 607 passed |
| Lexicon (`_ORDERED_ALL`) | 2071 |
| verify_readme_facts.py | 28/28 |
| golden_4000 diff | 0 lines |
| golden_8165 diff | 0 lines |
| Frontend build | PASS (Vite 7.3.8) |
| Live API test | PASS |
| Master ahead of branch | 0 commits |
| Commits on `master` this night | 2 (Merge commit `08674dc` + N148 deliverable commit) |

## Deliverables

- `REPORT_NIGHT148.md` — this report
- `SHIFT_LOG.md` — Night 148 heartbeat appended
- `ACCEPT_LOG.md` — updated with N148 acceptance run
- `eval/accept_night_148.json` — acceptance report artifact
- `frontend/vite.config.ts` — added `/health` proxy route
- `tools/accept_night.py` — updated with `NIGHT_ARTIFACTS[148]` entry
- Branch `night147-ui-overflow` retained (do NOT push)
