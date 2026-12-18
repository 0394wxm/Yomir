# Night 145 Report: Frontend Editable Hakubun Step

## Overview

Night 145 implements the frontend editable white text (hakubun) step in Entrance B (OCR flow) prior to invoking `/api/kundoku`. The user can inspect, modify, or rewrite OCR-recognized text in the main multiline textarea (or line-by-line inputs) and click "訓読" to send the edited white text to the backend.

## Branch & Working Tree State

- **Branch Name**: `night145-editable-hakubun`
- **Base Commit**: `656f2c9` (`master`)
- **Working Tree State**: Uncommitted modifications on `night145-editable-hakubun` (`frontend/src/App.tsx`, `tools/accept_night.py`, `SHIFT_LOG.md`, `ACCEPT_LOG.md`).
- **Commit Count (`git rev-list --count master..HEAD`)**: `0` (working tree changes ready to commit upon instruction).

## File Modifications

Only `frontend/src/App.tsx` was modified for functional UI logic (no backend API changes or contract modifications):

- **OCR Note**: Updated to `OCR 完成（N 行）。白文已填入下方，可修改后点击「訓読」。` upon OCR completion.
- **Button Label**: Updated primary action button label in "白文（可编辑）" section from `重新訓読` to `訓読` (`busy ? '訓読中…' : '訓読'`).
- **Section Heading**: Updated to `行別対照（改过的行会高亮，訓読只重算提交的文本）`.
- **Textarea Placeholder**: Updated to `OCR / 粘贴得到的白文会显示在这里，可直接修改后点击「訓読」。`.
- **State Integrity**: Confirmed `hakubun` holds the current editable text sent to `POST /api/kundoku`, while `ocrHakubun` preserves the OCR baseline for line-by-line diff highlighting.

## Frontend Build Verification

- **Command**: `cd frontend && npm run build`
- **Result**: **PASS** (built `dist/` with zero TypeScript or Vite bundle errors)
- **Vite Version**: `v7.3.8` (from `package.json` `^7.1.0`)

## Live 4-Step Protocol Verification

Verified live against backend on port 8000 (`uvicorn backend.main:app --port 8000`):

1. **Step 1 (OCR / Baseline Populate)**:
   - Input white text `不審成候物買集候者` (9 chars) populated into editable state.
2. **Step 2 (Hakubun Editing)**:
   - Deleted the `候` after `成` -> `不審成物買集候者` (8 chars).
3. **Step 3 (Execute Kundoku on Edited Text)**:
   - Clicked `訓読`. `POST /api/kundoku` returned HTTP 200:
     - `kaeriten_text`: `不レ審二成物一買二集候者一`
     - `kakikudashi`: `成物を審かずして集候者を買す`
     - Verification: `成候物` (Narikoumono) correctly changes to `成物` (Narimono).
4. **Step 4 (Unedited Baseline Verification)**:
   - Invoked Kundoku on unedited baseline `不審成候物買集候者`. `POST /api/kundoku` returned HTTP 200:
     - `kaeriten_text`: `不レ審二成候物一買二集候者一`
     - `kakikudashi`: `成候物を審かずして集候者を買す`

## Regression Suite & Metrics

| Check | Result |
|---|---|
| `pytest` | 605 passed |
| `golden_4000` vs `night122` archive | diffs = 0, exact 24/24 |
| `golden_8165` vs `night122` archive | diffs = 0, exact 30/30 |
| `verify_readme_facts.py` | 28/28 matched |
| `_ORDERED_ALL` lexicon count | 2071 entries |
| Frontend Vite build | PASS |

## Acceptance Gate

- **Command**: `python tools/accept_night.py 145`
- **Verdict**: **PASS (formal)**
- **Note**: `repo_clean` trial failure as designed for working tree during night execution.

## NIGHT_ARTIFACTS Isolation

- Registered Night 145 (`145: ["night122_results_4000.json"]`) in `tools/accept_night.py` on branch `night145-editable-hakubun`.
- Omitted Night 144 from `NIGHT_ARTIFACTS` on this branch to prevent merge conflicts with the parallel `night144-ocr-postfix` branch.

## Summary

- **Branch**: `night145-editable-hakubun` (parent: `656f2c9`)
- **Status**: Working tree changes verified & PASS, ready for commit/merge.
- All Night 145 requirements met: `frontend/src/App.tsx` editable white text workflow verified, Vite build PASS, 4-step live protocol PASS, pytest 605 passed, golden diff 0, facts 28/28, lexicon 2071, accept PASS.
