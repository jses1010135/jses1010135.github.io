# Implementation Plan: ERPtestSYS V1 — 鼎新 GP 練習系統 (錯題本)

Source spec: `D:\ERPtestSYS\SPEC.md` (V1, open questions resolved 2026-11-25)

## Context

`D:\ERPtestSYS` holds only source material: 9 PDFs and 1 xlsx of 鼎新 GP 配銷/共同 single-choice A–D questions. There is no code yet. SPEC.md defines V1 as an offline HTML/JS quiz app opened from `file://`. A wrong answer goes into a 錯題本 (wrong-answer notebook). Two correct answers in a row move the question to「已掌握」. A Python dev-time script builds the question bank from the source files.

When this plan is approved, its content is saved to `tasks/plan.md`. The task checklist below is saved to `tasks/todo.md`, which is the default task-list target; no external tracker is designated. Neither file exists yet, so nothing gets overwritten.

## Architecture Decisions

- **Two independent halves joined by one contract:** `tools/` (Python extraction) produces `app/data/questions.js`, and `app/` (vanilla JS) consumes it. The contract is the question object in SPEC.md § Data Model. Because the app can be built against a small hand-written fixture bank, the two halves can be developed in parallel.
- **Extraction risk goes first.** The PDF text is messy. The table-format PDFs wrap cells across lines, and some pages use CJK compatibility glyphs such as `⼀` (U+2F00), which is why all text is NFKC-normalized. Parsing each format is its own task, so a format that fails is found early and isolated.
- **No PDF parse can lose a question silently.** Any record that fails validation (4 options, answer in A–D, non-empty stem) is written to the report and kept out of the bank. `tools/overrides.json` can then fix it by id.
- **`file://` constraints:** classic `<script>` tags only, with no ES modules and no `fetch`. All code hangs off one `window.ERP` namespace. `bank.js` and `notebook.js` stay pure; `ui.js` holds all DOM and `localStorage` access.
- **Tests:** pytest with small text fixtures that copy real snippets from each format. `app/tests/test.html` is a ~30-line in-house assert runner, with no dependency.

## Dependency Graph

```
Data model contract (SPEC)
 ├── T1 xlsx parser + writer ──┐
 ├── T2 PDF "答案" parsers ─────┼── T4 merge/dedupe/report ── real questions.js
 ├── T3 PDF table parser ──────┘                                   │
 └── T5 app shell + practice (fixture bank) ── T6 notebook state ── T7 錯題本 view ── T8 drill + mastery
                                                                   │
                                                          T9 hardening + acceptance (needs real bank)
```

## Task List

### Phase 1: Question bank (highest risk first)

**Task 1: Extraction skeleton, xlsx parser and bank writer** (S–M)
- Builds `extract.py` with a CLI (`--src --out --report`), a `Question` record, an xlsx parser for sheet `EAD-配銷模組`, and a writer for `window.QUESTION_BANK = [...]`. Stable ids are computed as `sha1(normalized stem + options)[:8]`.
- Acceptance: the xlsx yields 63 valid questions with module 配銷, a chapter, and answers in A–D. The generated `questions.js` parses as JS.
- Verify: `.venv\Scripts\python -m pytest tools\tests -q`, and run the extract command.
- Files: `tools/extract.py`, `tools/requirements.txt`, `tools/tests/test_xlsx.py`, `.gitignore`
- Deps: none

**Task 2: PDF parsers for the 「Ans：/答案：」 formats** (M)
- Builds one tolerant block parser that covers numbered stems, `(A)…(D)` options on their own lines or several to a line, the `1-7` sub-numbering in 共同科, and both `Ans：X` and `答案：X`. The module comes from the filename (配銷 or 共同). `附圖` sets `needsImage=true`.
- Acceptance: the parse counts match the raw answer-marker counts for each file (20/50/50/143/49/70/100), apart from records that are listed as failures. Fixtures cover every layout variant.
- Verify: pytest, plus the per-file counts in the report.
- Files: `tools/extract.py`, `tools/tests/test_pdf_answer_blocks.py`, `tools/tests/fixtures/*.txt`
- Deps: T1

**Task 3: PDF table parser** (M, riskiest)
- Covers `1.ERP基礎觀念及導入篇.pdf` and `1.配銷模組課堂測驗題.pdf`. It anchors on a row that starts with `序號 第X章` and ends with a lone answer letter. Rows whose four option cells can't be split reliably go to the report and are fixed in `overrides.json`; the parser does not guess at them.
- Acceptance: each row either parses into a valid question or is listed in the report. None is silently lost.
- Verify: pytest using the table snippets as fixtures, plus a manual comparison of 5 rows against the PDF.
- Files: `tools/extract.py`, `tools/tests/test_pdf_table.py`, `tools/tests/fixtures/*.txt`
- Deps: T1

**Task 4: Normalize, dedupe, resolve conflicts, overrides and report** (M)
- Normalization applies NFKC, collapses whitespace and unifies full- and half-width punctuation. Questions are deduplicated on the normalized stem plus options (options compared as a set, in case they are reordered), and their `sources` lists are merged. When answers conflict, the xlsx wins, otherwise the first file in the SPEC table. Each conflict is logged. `overrides.json` is applied by id.
- `extract-report.md` contains per-file counts, the duplicates merged, conflicts, parse failures and `needsImage` questions.
- Acceptance: no duplicate normalized keys remain, ≥ 350 unique questions (or the real figure is reported to the user), and the report is complete.
- Verify: pytest for dedupe, conflict and override cases, plus a 20-question spot check against the sources (SPEC criterion 3).
- Files: `tools/extract.py`, `tools/overrides.json`, `tools/tests/test_merge.py`, `app/data/questions.js` (generated), `tools/extract-report.md` (generated)
- Deps: T1–T3

**Checkpoint A (bank):** all pytest tests pass, the report is reviewed with the user, the unique-question count is confirmed, and the parse failures are fixed or accepted.

### Phase 2: App (vertical slices; can start alongside Phase 1 using a fixture bank)

**Task 5: App shell and practice flow** (M)
- `index.html` shows a module picker (配銷 / 共同 / 全部). Practice serves a shuffled queue that excludes `needsImage` questions. Clicking an option shows right or wrong, highlights the correct answer, and offers a 下一題 button. `bank.js` provides `filterByModule` and `shuffle` (seedable for tests).
- Acceptance: the app runs from `file://` with no console errors, and practice works end to end with the fixture bank.
- Verify: `app/tests/test.html` all green, plus a manual run in the browser pane.
- Files: `app/index.html`, `app/css/style.css`, `app/js/bank.js`, `app/js/ui.js`, `app/tests/test.html`
- Deps: data contract only

**Task 6: Notebook state and persistence** (S–M)
- `notebook.js` provides `recordAnswer`, `removeEntry`, `clearAll`, `activeIds` and `masteredIds`, all pure. Through the storage adapter, `ui.js` loads and saves `erptestsys.v1` after every answer.
- Acceptance: a wrong answer creates an entry. Two correct answers in a row set `mastered`. A wrong answer resets the streak. A correct answer on an untracked question changes nothing. Data survives a reload.
- Verify: browser tests, plus a manual reload check.
- Files: `app/js/notebook.js`, `app/js/ui.js`, `app/tests/test.html`
- Deps: T5

**Task 7: 錯題本 view** (S–M)
- Lists the active 錯題 with stem, correct answer, wrong count and last-wrong date, plus a collapsible「已掌握」section. Each row has a 移除 button. 清空錯題本 asks for confirmation with `confirm()`.
- Acceptance: user stories 3 and 5 work, and the list matches the stored state after a reload.
- Verify: manual check in the browser pane, plus browser tests for remove and clear.
- Files: `app/index.html`, `app/js/ui.js`, `app/css/style.css`
- Deps: T6

**Task 8: 錯題 drill mode and mastery** (S)
- Drill serves only active 錯題, shuffled. A 錯題 that becomes mastered during a drill leaves the queue. When the notebook is empty, a message is shown: 「目前沒有錯題 🎉」.
- Acceptance: SPEC criteria 6 and 7 are met.
- Verify: browser tests, plus a manual drill run.
- Files: `app/js/ui.js`, `app/js/bank.js`, `app/tests/test.html`
- Deps: T7

**Checkpoint B (app):** all browser tests are green, and user stories 1–6 work by hand with the fixture bank.

### Phase 3: Integrate and harden

**Task 9: Real bank, robustness and acceptance pass** (S)
- Points the app at the generated bank. Corrupt or old-schema `localStorage` resets with a notice instead of crashing. Notebook entries whose ids are gone from a rebuilt bank are ignored. Network access is checked to be zero.
- Acceptance: all 9 SPEC success criteria pass.
- Verify: pytest, the browser tests, then a walkthrough of every user story in Edge or Chrome over `file://` with the network panel empty.
- Files: `app/js/ui.js`, `app/js/notebook.js`, `app/tests/test.html`
- Deps: T4, T8

**Checkpoint C (done):** every SPEC success criterion is ticked, ready for user review.

## Parallelization

Phase 1 (T1→T2/T3→T4) and Phase 2 (T5→T8) share only the data-model contract. T2 and T3 both edit `extract.py`, so they should run one after the other. Splitting them into separate modules would let them run in parallel, but it isn't worth the effort at this size. Running Phase 1 and Phase 2 as two parallel sessions is an option; otherwise everything runs in order T1–T9.

## Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Table-PDF cells wrap or merge, so options can't be split | High | T3 runs early and isolated. Rows that fail go to the report and `overrides.json`, never into the bank as a guess. |
| CJK glyph variants (⼀ vs 一) defeat dedupe | Med | NFKC plus a punctuation map, with a test. |
| Same question with reordered options | Med | Options compared as a set in the dedupe key. Note that the answer letter must be remapped. |
| Unique count under 350 | Low | Report the real number. The 350 is an estimate in the SPEC, not a requirement to pad. |
| `file://` localStorage is shared or opaque per browser | Low | A versioned key namespace, documented in the README section of SPEC. |
| Rebuilt bank changes ids (stem fixed through overrides) | Low | Overrides keep the original id. Orphaned ids are ignored (T9). |

## Verification (end to end)

1. `.venv\Scripts\python -m pytest tools\tests -q` → all pass.
2. `.venv\Scripts\python tools\extract.py --src . --out app\data\questions.js --report tools\extract-report.md` → review the counts, conflicts and failures.
3. Open `app\tests\test.html` → all green.
4. Open `app\index.html` in the browser pane: practice 配銷 and answer one wrong, reload and see it in 錯題本, drill it right twice and see it move to 已掌握, then use 清空 with the confirmation. The console and network panels show no errors and no requests.

## Open Questions

- None blocking. The chapter filter is deferred, as recorded in SPEC.


---

# Change: 抽考模式 (Mock Exam Mode)

Source spec: `SPEC-exam-mode.md` (delta on `SPEC.md`, approved 2026-11-25)

## Approach
- New pure module `app/js/exam.js` (`window.ERP.exam`): `EXAM_MIX = {配銷: 40, 共同: 10}`, `PASS_SCORE = 70`,
  `buildPaper`, `score`, `applyToNotebook`. All logic is tested in `app/tests/exam.test.js` before any UI exists.
- `ui.js` gets three views: exam (answering), result, review. `bank.js` and `notebook.js` are reused unchanged;
  the 錯題本 reuses `recordAnswer`, so there is no storage schema change.
- An exam session lives only in memory, the same as practice sessions.

## Tasks
- E1: exam logic + tests (paper composition, scoring, pass mark, notebook application)
- E2: exam-taking UI (home card, answering without feedback, navigator, change answers, leave / submit confirmations)
- E3: result + review UI and 錯題本 update on submit
- Checkpoint: full regression (pytest 52 + browser tests), manual walkthrough of all 6 user stories,
  then fold the delta into SPEC.md and mark `SPEC-exam-mode.md` as implemented

## Risks
| Risk | Impact | Mitigation |
|---|---|---|
| The answer state leaks correctness before submission (CSS class or text) | High: defeats the exam | Separate render path for the exam; a test checks there is no is-correct/is-wrong class or 答對/答錯 text before submit |
| Keyboard shortcuts conflict with the practice handler | Med | The exam view gets its own key branch (←/→ navigate, no Enter-next) |
| Accidental loss of an unfinished exam | Low | Confirm when leaving; documented as not persisted |


---

# Change: 每個功能有自己的網址 (Hash Routing)

Source spec: `SPEC-hash-routing.md` (delta on `SPEC.md` V2, approved 2026-11-25)

## Approach
- New pure module `app/js/router.js` (`window.ERP.router`): `parse(hash)` and `href(route)`, both tested first.
- `ui.js`: buttons call `navigate(route, {replace})`, which only changes `location.hash`. A single `hashchange`
  handler decides what to render. It starts sessions for start-routes, redirects data-less result/review routes,
  and runs the leave-exam guard (on cancel, restore `#/exam` with `history.replaceState`-free re-assignment and a
  skip flag). Question-to-question moves keep re-rendering in place, with no hash change.
- Finishing a round or submitting uses `location.replace`, so 上一頁 skips the finished round.
- `beforeunload` is active only while an exam is unsubmitted.

## Tasks
- R1: router parse/href + tests
- R2: hash-driven navigation in ui.js (routes, redirects, replace on finish, titles)
- R3: leave-exam guard on 上一頁/URL edits + beforeunload; full acceptance pass; fold into SPEC.md (V3)

## Risks
| Risk | Impact | Mitigation |
|---|---|---|
| A cancelled leave-exam confirm still changes the URL, or loops the confirm | High | One guard in the hashchange handler; restoring `#/exam` sets a skip flag; tested by hand with back button and URL edit |
| Direct load of `#/exam/result` with no data | Med | Redirect table in the spec, covered by router + manual tests |
| Regressions in V2 flows | Med | Re-run the V2 walkthrough scripts (practice, drill, notebook, exam scoring) after R2 |
