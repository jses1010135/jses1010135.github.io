# Spec: ERPtestSYS — 鼎新 GP 配銷＋共同模組 練習系統 — V3

Status: V3 implemented (V1 + 抽考模式 from [SPEC-exam-mode.md](SPEC-exam-mode.md) + per-screen URLs from [SPEC-hash-routing.md](SPEC-hash-routing.md)). Pending user acceptance: file:// check.

## Objective

Build a **local quiz app** for studying for the 鼎新 (Digiwin) GP ERP certification: 「ERP 軟體應用－配銷模組」 and 「共同科目」. It uses the question banks already in `D:\ERPtestSYS`.

**User:** one student studying alone on their own Windows PC. There are no accounts, no teacher and no server.

**Core value (V1):** answer questions and get instant feedback. Every question answered wrong goes into a **wrong-answer notebook (錯題本)**, and the student can re-drill it until they have mastered it.

### User stories
1. As a student, I pick a module (配銷 / 共同 / all) and answer questions one at a time. After each answer I see whether it was right and what the correct answer is.
2. As a student, every question I get wrong is added to my 錯題本 automatically.
3. As a student, I open the 錯題本 and see each missed question, how many times I missed it, and its correct answer.
4. As a student, I can drill only the questions in my 錯題本. After I answer a 錯題 correctly **2 times in a row**, it counts as mastered and leaves the active list. I can still see it under「已掌握」.
5. As a student, I can remove a question from the 錯題本 by hand, or clear the whole notebook (with a confirmation).
6. As a student, my 錯題本 is still there after I close and reopen the browser.
7. *(V2)* As a student, I take a **抽考**: 50 random questions (40 配銷 + 10 共同), untimed, with no feedback until I submit. I can change answers and jump between questions. After submitting I see a score out of 100 (2 points each), 及格 (≥ 70) or 不及格, and a per-module breakdown, and I can review all questions or only the ones I missed. Wrong and unanswered questions go into my 錯題本. Details: [SPEC-exam-mode.md](SPEC-exam-mode.md).
8. *(V3)* As a student, every screen has its own URL (`#/practice/dist`, `#/exam`, `#/notebook`, …), so 上一頁/下一頁, bookmarks and reload work like separate pages. Leaving an unsubmitted exam by any route asks first. Details: [SPEC-hash-routing.md](SPEC-hash-routing.md).

## Source material (already in repo)

| File | Format | ~Qs | Module |
|---|---|---|---|
| `GP2.6-教師手冊-配銷+共同模組202301.xlsx` (sheet `EAD-配銷模組`) | table: 序/章節/題目/A–D/標準答案; two sections, 序 restarts at 1 | 60 + 20 | 配銷 + 共同 |
| `1.ERP基礎觀念及導入篇.pdf` | table | ? | 共同 |
| `1.配銷模組課堂測驗題.pdf` | table | ? | 配銷 |
| `2.共同模組-鼎新GP4(範例試題).pdf` | `N. 題目 (A)…(D) Ans：X` | 20 | 共同 |
| `2.鼎新ERP軟體應用-配銷模組(鼎新GP4).pdf` | same | 50 | 配銷 |
| `3.ERP軟體應用-配銷模組(鼎新).pdf` | same | 50 | 配銷 |
| `3.共同科.pdf` | `N. 1-N 題目 (A)…(D) 答案：X` | 143 | 共同 |
| `4.共同科(GP).pdf` | inline options, `答案：X` | 49 | 共同 |
| `4.配銷模組 (1).pdf` | same | 70 | 配銷 |
| `5.配銷模組.pdf` | same | 100 | 配銷 |

All questions are **single-choice with 4 options (A–D)**. Many questions appear in more than one file. Thirteen questions refer to a picture (「請參閱附圖作答」), and the text extraction does not capture that picture.

## Tech Stack

- **App:** plain HTML + CSS + vanilla JavaScript (ES modules are not used, because `file://` blocks module and `fetch` loading). No framework and no build step. The student opens `app/index.html` by double-clicking it.
- **Data:** the question bank ships as `app/data/questions.js`, which sets `window.QUESTION_BANK = [...]`. It is generated, never edited by hand.
- **Persistence:** `localStorage`, under a key with a version number (`erptestsys.v1`).
- **Extraction (dev-time only):** Python 3.13, `pypdf` for PDFs and `openpyxl` for the xlsx, installed into a local `.venv`.

## Commands

```
# one-time dev setup (extraction only)
python -m venv .venv
.venv\Scripts\python -m pip install -r tools\requirements.txt

# rebuild the question bank from source files
.venv\Scripts\python tools\extract.py --src . --out app\data\questions.js --report tools\extract-report.md

# extraction tests
.venv\Scripts\python -m pytest tools\tests -q

# app logic tests (open in browser; all green = pass)
start app\tests\test.html

# run the app
start app\index.html
```

## Project Structure

```
*.pdf, *.xlsx                → source material (read-only, never modified)
SPEC.md                      → this document
tools/extract.py             → parses sources → normalized, de-duplicated question bank
tools/requirements.txt       → pypdf, openpyxl, pytest (pinned)
tools/tests/                 → pytest tests for the parsers and de-duplication
tools/extract-report.md      → generated: counts per file, duplicates merged, questions flagged for review
tools/overrides.json         → hand corrections keyed by question id (fix bad parses, mark needs-image)
app/index.html               → single-page app shell
app/css/style.css
app/js/bank.js               → question bank access and filtering (pure functions)
app/js/notebook.js           → 錯題本 state and rules (pure functions + storage adapter)
app/js/exam.js               → 抽考: paper drawing, scoring, pass mark, review (pure functions)
app/js/router.js             → hash routes: parse(hash) / href(route) (pure functions)
app/js/ui.js                 → DOM rendering and event wiring
app/data/questions.js        → generated bank
app/tests/test.html          → in-browser test runner for bank.js, notebook.js, exam.js and router.js
```

## Data Model

```js
// one question in window.QUESTION_BANK
{
  id: "q-3f9a1c2e",            // stable: hash of normalized stem + options
  module: "配銷",               // "配銷" | "共同"
  chapter: "第三章",            // or null when the source gives none
  stem: "有關庫存數量的計算，以下描述何者為非？",
  options: { A: "…", B: "…", C: "…", D: "…" },
  answer: "A",
  sources: ["5.配銷模組.pdf#13", "GP2.6-教師手冊…xlsx#3"],
  needsImage: false            // true → shown with a notice, left out of practice by default
}

// localStorage["erptestsys.v1"]
{
  schema: 1,
  notebook: {
    "q-3f9a1c2e": { wrongCount: 2, streak: 0, lastWrongAt: "2026-11-25T10:00:00Z", mastered: false }
  }
}
```

## Code Style

```js
// notebook.js: pure state transitions, no DOM, no storage access
const MASTERY_STREAK = 2;

export function recordAnswer(notebook, questionId, isCorrect, now) {
  const entry = notebook[questionId];
  if (!isCorrect) {
    return { ...notebook, [questionId]: {
      wrongCount: (entry?.wrongCount ?? 0) + 1, streak: 0,
      lastWrongAt: now.toISOString(), mastered: false } };
  }
  if (!entry) return notebook;                 // correct, never missed → not tracked
  const streak = entry.streak + 1;
  return { ...notebook, [questionId]: { ...entry, streak, mastered: streak >= MASTERY_STREAK } };
}
```
(The `export` keyword is for illustration only. The files attach to a single `window.ERP` namespace, because the app runs from `file://`.)

- camelCase for JS and snake_case for Python. 2-space indent in JS and 4-space in Python.
- Logic stays in pure functions (`bank.js`, `notebook.js`, `exam.js`, `router.js`). Only `ui.js` touches the DOM or `localStorage`.
- UI text is in Traditional Chinese (繁體中文). Code and comments are in English.

## Testing Strategy

- **Extraction (pytest):** at least one fixture-based test per source format (xlsx table, PDF table, `Ans：` blocks, `答案：` blocks, inline options). There are also tests for de-duplication, for answer letters always being A–D, and for every question having 4 non-empty options.
- **App logic (in-browser runner `app/tests/test.html`):** tests for `recordAnswer` (wrong → added; correct ×2 → mastered; wrong after a streak → streak resets), filtering by module, removing and clearing, and loading corrupted or old-schema storage without crashing.
- **Manual acceptance:** run through every user story in Chrome or Edge with `file://`.

## Boundaries

- **Always:** regenerate `questions.js` with the script instead of hand-editing it. Run pytest and the browser tests before saying a task is done. Keep the source PDF/xlsx files untouched.
- **Ask first:** adding any dependency beyond pypdf/openpyxl/pytest (Node.js included). Changing the localStorage schema. Dropping questions that could not be parsed, instead of flagging them.
- **Never:** send data over the network or load CDN scripts (the app must work offline). Store anything outside `localStorage`. Commit `.venv`.

## Success Criteria

1. `extract.py` produces a bank in which **every** question has a module, a stem, 4 non-empty options and an answer in A–D. The report lists per-file counts, merged duplicates, and every question flagged for review.
2. After de-duplication, the bank holds **≥ 350 unique questions**, a figure to confirm once the report exists. No two entries have the same normalized stem and options.
3. Spot check: 20 randomly sampled questions match their source file exactly (stem, options and answer).
4. `app/index.html` opens from `file://` in current Chrome or Edge with **no console errors** and no network requests.
5. Answering a question wrong adds it to the 錯題本 immediately. The question and its wrong count are still shown after a browser restart.
6. A 錯題 answered correctly 2 times in a row moves to「已掌握」. A wrong answer in between resets the streak.
7. 錯題本 drill mode serves only active (non-mastered) 錯題 and shows an empty state when there are none.
8. Questions marked `needsImage` are left out of practice by default and are listed in the extraction report.
9. All pytest and browser tests pass.
10. *(V2)* 抽考 meets the success criteria in [SPEC-exam-mode.md](SPEC-exam-mode.md): exact 40 + 10 draw, no correctness shown before submit, score = correct × 2, 及格 at 70 inclusive, 錯題本 updated on submit, no storage schema change.
11. *(V3)* Routing meets the success criteria in [SPEC-hash-routing.md](SPEC-hash-routing.md): one URL per screen, back/forward between screens (never per question, never into a finished round), redirects for data-less routes, leave-exam confirmation by any route, `beforeunload` during an exam.

## Out of Scope (Deferred to V2+)

- **Exam timer, exam history and score trends, resuming an unfinished exam, choosing the exam mix:** deferred in SPEC-exam-mode.md (history and resuming would change the storage schema).
- **Progress statistics and charts:** wait until the basic loop is in use.
- **Chapter filter:** chapter labels are incomplete and don't match across the source files.
- **Question explanations (解析):** the sources have no explanations, so they would need to be written.
- **Rendering 附圖 questions:** needs images cropped from the PDFs.
- **In-app question editing UI:** corrections go through `tools/overrides.json` instead.
- **Teacher mode, accounts, multiple users, a server or sync across devices.**
- **Export/import of the 錯題本** (moving it to another PC).

## Decisions (resolved 2026-11-25)

1. **Mastery rule:** answering a 錯題 correctly 2 times in a row moves it to「已掌握」. Removing it by hand is also allowed.
2. **Practice order:** random, shuffled within the module selected.
3. **Answer conflicts between files:** the 教師手冊 (xlsx) answer is used. When the xlsx doesn't have the question, the answer from the source that comes first in the file table above is used. Each conflict is noted in `extract-report.md` for information only; the question stays in practice.
4. **JS tests:** run on the in-browser page `app/tests/test.html`. Node.js is not added.

## Open Questions

1. **Chapter filter:** unless told otherwise, V1 filters only by module (配銷 / 共同), because chapter labels are missing from many files and don't match across the rest. A chapter filter is deferred.
