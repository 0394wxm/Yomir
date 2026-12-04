# Night 149 Report

## Implementation

- **Starting commit**: `47c9506` (master, Night 148 merge)
- **Ending commit**: Branch `night149-ui-fixes`
- **Scope**: Frontend UI & interaction enhancements across 3 areas (backend, lexicon, rules, and golden files strictly untouched):
  1. **Task 1 (①返り点付き原文 typography & positioning)**: Enlarge typography and improve kaeriten (`<rt>`) positioning and contrast.
  2. **Task 2 (②書き下し文 vertical fracture audit & fix)**: Audit 5 sample Hakubun lines on `/api/kundoku` backend vs frontend layout, qualify root cause, and eliminate layout block fracture.
  3. **Task 3 (行別対照 auto-growing input)**: Replace single-line row comparison `<input>` with auto-expanding multi-line `<textarea className="lineinput">` using CSS `field-sizing: content` + JS `scrollHeight` dynamic height fallback.

---

## Detailed Task Results & Measurements

### Task 1: ①返り点付き原文 Typography & Positioning

- **Ruby Positioning**: Configured `.vertical ruby rt` with `ruby-position: over`, `ruby-align: start`, `vertical-align: top`, `line-height: 1`, `margin: 0`. The kaeriten (`<rt>`) aligns precisely at the top-right corner of base characters when rendered in vertical right-to-left layout (`writing-mode: vertical-rl`).
- **Font Scaling (+15%)**:
  - Base vertical text font-size: `.vertical` `1.15rem` → `1.32rem` (Computed: `21.12px`).
  - Ruby annotation font-size: `.vertical ruby rt` `0.6rem` → `0.69rem` (Computed: `11.04px`).
- **Vertical Line-Height / Letter-Spacing (+10%)**:
  - Vertical text `line-height`: `2` → `2.2` (Computed: `46.464px`).
- **Contrast & Weight**:
  - Ruby color: `#8a6d3b` → `#2c1e0a` (bold near-black / dark brown), `font-weight: bold`.
- **Page Overflow Verification**:
  - `scrollWidth` = `1265px` <= `innerWidth` = `1280px` (Verified: `0px` horizontal page overflow).

### Task 2: ②書き下し文 Vertical Fracture Audit & Fix

- **Audit & Qualification Steps**:
  - Sent 5 Hakubun sample lines (`夫戰勇力也\n戰勝攻取\n必在諸將\n諸將不和\n則士卒不親`) to `/api/kundoku`.
  - Raw backend JSON response string for `kakikudashi`:
    ```text
    '夫れ勇を戦するは力むなり\n戦して攻取を勝つ\n必ず諸の将に在り\n諸の将は和さず\n則ち士卒すは親せず'
    ```
  - **Verdict / Qualification**: The backend text is **100% clean and continuous** with 5 lines separated by single `\n` and 0 empty lines or blank block splits. The vertical gap observed in the UI was **100% a frontend layout artifact** caused by `verticalBlocks()` 4-column chunking stacked vertically inside `.vertical-stack` (`flex-direction: column`).
- **Frontend Fix**:
  - Replaced 4-column block splitting with continuous vertical columns container `verticalColumns()`.
  - Replaced `.vertical-stack` block rendering in `VerticalKaeriten` and `VerticalPlain` with flat side-by-side vertical line rendering inside `.vertical`.
- **Browser Verification**:
  - All 5 columns render continuously side-by-side from right to left, top-aligned at `y: 86px`, with **0 vertical gap** between lines.

### Task 3: 行別対照 Input Auto-Growth

- **Implementation**:
  - Replaced `<input>` in `.linerow` with `<textarea className="lineinput">`.
  - Configured CSS in `App.css`: `field-sizing: content; resize: none; overflow: hidden; min-height: 28px; width: 100%; box-sizing: border-box`.
  - Added JS auto-resizing via `onInput` and React `ref` callback (`el.style.height = 'auto'; el.style.height = el.scrollHeight + 'px'`).
- **Browser Verification**:
  - Pasted a 105-character OCR long sentence into Row 1:
    - Textarea height expanded dynamically from `47px` to `1153px` downward.
    - Zero horizontal scrolling (`overflow-x: hidden`).
    - All characters 100% visible with 0 truncated text.
    - Original line ellipsis (`.origline`) and modified row highlight (`.linerow.changed`) remain fully functional.

---

## Code Changes Summary

| File | Changes |
|------|---------|
| `frontend/src/App.css` | Updated `.vertical` (`font-size: 1.32rem`, `line-height: 2.2`), `.vertical ruby rt` (`font-size: 0.69rem`, `color: #2c1e0a`, `font-weight: bold`, `ruby-position: over`, `ruby-align: start`, `vertical-align: top`), and added `.linerow .lineinput` textarea auto-grow styling. |
| `frontend/src/App.tsx` | Replaced `verticalBlocks()` chunking with `verticalColumns()` for continuous vertical layout in `VerticalKaeriten` and `VerticalPlain`; replaced `.linerow input` with dynamic `<textarea className="lineinput">`. |
| `tools/accept_night.py` | Registered `149: ["night122_results_4000.json"]` in `NIGHT_ARTIFACTS`. |

---

## Validation & Regression Suite

| Check | Result |
|-------|--------|
| Backend `pytest` | **607 passed** (101.5s) |
| Lexicon Integrity | **2071 entries** |
| Lexicon / Rule Verification | **28/28 PASS** (`tools/verify_lexicon.py`) |
| Golden Files Regression | **diff 0** vs `night122_results_4000.json` & `night122_results_8165.json` |
| Frontend Build (Vite v7.3.8) | **PASS** (`npm run build`, 30 modules, dist 236KB) |
| Live `/api/kundoku` | **HTTP 200 OK** |
| Acceptance Gate (`accept_night.py 149`) | **6/7 PASS** — `repo_clean` FAIL (trial design behavior for modified tracked files); all 6 substantive gates PASS |

### Acceptance Log (Night 149)

```text
=== accept_night.py  Night 149  ===
[FAIL] repo_clean         git 工作区干净 (trial by design)
[PASS] pytest             tests 全量通过 (607 passed)
[PASS] eval_integrity     评测归档完整、id 唯一、expected 未被改
[PASS] rule_regression    已撤销规则未复活 / 规则表未破坏
[PASS] engine_smoke       引擎实际可用（3 句 + 分流 + 400）
[PASS] perf_envelope      单句训读耗时在包络内 (中位 12ms ≪ 3000ms)
[PASS] order_rate         割注右先率 (off 98.57%, on 98.63%, 严格层 100%)
```

---

## Commit Count Ahead

- Branch: `night149-ui-fixes`
- Commits ahead of `master`: 1 (local commit ready for user push)
