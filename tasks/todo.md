# Tasks: ERPtestSYS V1

Source: [plan.md](plan.md) · Spec: [../SPEC.md](../SPEC.md)

## Phase 1: Question bank

- [x] **Task 1: Extraction skeleton, xlsx parser and bank writer** (S–M) · deps: none
  - Acceptance: the xlsx yields 80 valid questions, 60 配銷 + 20 共同 (the sheet has two sections; the original "63" was a miscount), each with a chapter and an answer in A–D. `app/data/questions.js` parses as JS. Ids are stable as `sha1(norm stem+options)[:8]`.
  - Verify: `.venv\Scripts\python -m pytest tools\tests -q`, then run `tools\extract.py`
  - Files: `tools/extract.py`, `tools/requirements.txt`, `tools/tests/test_xlsx.py`, `.gitignore`

- [x] **Task 2: PDF parsers for the 「Ans：/答案：」 formats** (M) · deps: T1
  - Acceptance: per-file counts match the answer markers (20/50/50/143/49/70/100), apart from failures that are listed in the report. Note: `3.共同科.pdf` has 144 questions but only 143 答案 lines; Q53 has no answer in the source and is reported as `answer missing in source`. Fixtures cover every layout variant. `附圖` sets `needsImage`.
  - Verify: pytest, plus the counts in the report
  - Files: `tools/extract.py`, `tools/tests/test_pdf_answer_blocks.py`, `tools/tests/fixtures/*.txt`

- [x] **Task 3: PDF table parser** (M, riskiest) · deps: T1
  - Acceptance: every row in the two table PDFs either parses into a valid question or is listed in the report. None is silently lost.
  - Verify: pytest with table fixtures, plus 5 rows checked by hand against the PDF
  - Outcome: cells are rebuilt from PDF geometry. Columns come from the header cell boxes; rows come from the vertically centered 序 numbers and snap to clip boxes; text overflowing a clipped cell is attributed to that cell. 20 + 50 rows, 0 failures.
  - Files: `tools/extract.py`, `tools/tests/test_pdf_table.py`, `tools/tests/fixtures/*.txt`

- [x] **Task 4: Normalize, dedupe, resolve conflicts, overrides and report** (M) · deps: T1–T3
  - Acceptance: no duplicate normalized keys. Conflicts resolved with the xlsx first, then file order. `overrides.json` applied. The report lists counts, duplicates, conflicts, failures and needsImage. Unique count is ≥ 350, or the real figure is reported.
  - Verify: pytest (dedupe, conflict and override cases), plus a 20-question spot check
  - Files: `tools/extract.py`, `tools/overrides.json`, `tools/tests/test_merge.py`, generated `app/data/questions.js`, `tools/extract-report.md`
  - Outcome: 632 parsed → **469 unique** (配銷 265, 共同 204; 454 without images), 0 answer conflicts, 1 parse failure (source Q53 has no answer). Spot check: 20/20 match the sources. The report also lists 23 possible near-duplicates for human review; they are not merged automatically.

### Checkpoint A: Bank
- [x] All pytest tests pass (48)
- [ ] Extraction report reviewed with the user, unique count confirmed
- [ ] Parse failures fixed through overrides or accepted

## Phase 2: App (can start alongside Phase 1 using a fixture bank)

- [x] **Task 5: App shell and practice flow** (M) · deps: data contract
  - Acceptance: module picker (配銷/共同/全部). Shuffled questions, with needsImage excluded. Instant right/wrong feedback showing the correct answer, then 下一題. No console errors over `file://`.
  - Verify: `app/tests/test.html` all green, plus a manual run
  - Note: headless Edge produces no output on this machine, so verification runs in the browser pane against `python -m http.server` (config in `.claude/launch.json`). Script loading is identical to `file://`: classic scripts only, no modules, no fetch.
  - Files: `app/index.html`, `app/css/style.css`, `app/js/bank.js`, `app/js/ui.js`, `app/tests/test.html`

- [x] **Task 6: Notebook state and persistence** (S–M) · deps: T5
  - Acceptance: a wrong answer adds an entry. Two correct answers in a row set mastered. A wrong answer resets the streak. A correct answer on an untracked question changes nothing. The 錯題本 survives a reload (`erptestsys.v1`).
  - Verify: browser tests, plus a reload check
  - Files: `app/js/notebook.js`, `app/js/ui.js`, `app/tests/test.html`

- [x] **Task 7: 錯題本 view** (S–M) · deps: T6
  - Acceptance: shows active 錯題 with answer, wrong count and last-wrong date, and a「已掌握」section. 移除 works per row. 清空 asks for confirmation.
  - Verify: browser tests for remove and clear, plus a manual check
  - Files: `app/index.html`, `app/js/ui.js`, `app/css/style.css`

- [x] **Task 8: 錯題 drill mode and mastery** (S) · deps: T7
  - Acceptance: drill serves only active 錯題. A question that becomes mastered leaves the queue. An empty notebook shows an empty-state message.
  - Verify: browser tests, plus a manual drill
  - Files: `app/js/ui.js`, `app/js/bank.js`, `app/tests/test.html`

### Checkpoint B: App
- [x] Browser tests all green (24)
- [x] User stories 1–6 work by hand (verified against the real bank)

## Phase 3: Integrate and harden

- [x] **Task 9: Real bank, robustness and acceptance pass** (S) · deps: T4, T8
  - Acceptance: the app runs on the generated bank. Corrupt or old-schema storage resets with a notice. Orphaned ids are ignored. There are zero network requests. All 9 SPEC success criteria pass.
  - Verify: pytest, browser tests, and a full user-story walkthrough in Edge or Chrome over `file://`
  - Files: `app/js/ui.js`, `app/js/notebook.js`, `app/tests/test.html`
  - Outcome: dismissible notice; empty-queue guard; pytest guards on the generated bank (`test_bank_output.py`); network check shows only the 6 local files; README added. The walkthrough ran over localhost (see the note under Task 5); the `file://` double-click check is left for the user.

### Checkpoint C: Done
SPEC success criteria:
- [x] 1. Every question complete (module, stem, 4 options, answer A–D); report lists counts, duplicates and flagged questions
- [x] 2. 469 unique questions (≥ 350); no duplicate normalized stem + options
- [x] 3. Spot check: 20/20 match the sources
- [ ] 4. Opens from `file://` with no console errors and no network requests. **Needs the user's double-click check**; verified over localhost: 0 console errors, local files only
- [x] 5. A wrong answer goes to the 錯題本 immediately and survives a reload
- [x] 6. 2 correct in a row → 已掌握; a miss resets the streak
- [x] 7. Drill serves only active 錯題; empty state when none
- [x] 8. needsImage questions (15) left out of practice and listed in the report
- [x] 9. All tests pass: pytest 52, browser 24
- [ ] Ready for user review: extraction report (Checkpoint A) and the `file://` check

---

# Change: 抽考模式 — tasks

Spec: [../SPEC-exam-mode.md](../SPEC-exam-mode.md)

- [x] **Task E1: Exam logic** (S) · deps: none
  - Acceptance: `buildPaper` gives exactly 40 配銷 + 10 共同 practicable questions, no repeats, shuffled together, with `shortfall` reported when a module is short. `score` gives points = correct × 2, counts unanswered as wrong, and returns a per-module breakdown that sums to the total; `passed` is true when points ≥ 70. `applyToNotebook` records wrong/unanswered as misses and correct as correct.
  - Verify: `app/tests/test.html` all green (new `exam.test.js`)
  - Files: `app/js/exam.js`, `app/tests/exam.test.js`, `app/tests/test.html`

- [x] **Task E2: Exam-taking UI** (M) · deps: E1
  - Acceptance: the home page has a 抽考 card. While answering, no correctness is shown. 上一題/下一題 and the 1–50 navigator work and mark answered questions. Answers can be changed. Leaving asks「放棄這次抽考？」. Submitting with unanswered questions asks for confirmation, and cancelling keeps the exam.
  - Verify: manual check in the browser pane (DOM has no is-correct/is-wrong or 答對/答錯 before submit), plus the regression test page
  - Files: `app/index.html`, `app/js/ui.js`, `app/css/style.css`

- [x] **Task E3: Result, review and 錯題本 update** (M) · deps: E2
  - Acceptance: the result shows score/100, a 及格 (≥ 70) or 不及格 badge, correct/50, and 配銷 x/40 · 共同 y/10. Review shows all 50 or 只看錯題. On submit, wrong/unanswered questions enter the 錯題本 and correct ones advance their streak. 再考一次 draws a new paper.
  - Verify: browser tests, plus a manual walkthrough (submit with a known mix of right/wrong/blank and check the score, badge and 錯題本)
  - Files: `app/js/ui.js`, `app/css/style.css`

### Checkpoint: 抽考模式 done
- [x] All 9 success criteria in SPEC-exam-mode.md met (browser walkthrough: 70 分 → 及格, 68 → 不及格, 15 misses → 錯題本, streak advanced)
- [x] Regression: pytest 52 pass; browser tests 34/34; practice, drill and 錯題本 unchanged
- [x] Fold the delta into SPEC.md (bump to V2) and set SPEC-exam-mode.md `Status: implemented`

---

# Change: 每個功能有自己的網址 — tasks

Spec: [../SPEC-hash-routing.md](../SPEC-hash-routing.md)

- [x] **Task R1: Router logic** (S) · deps: none
  - Acceptance: `parse` maps every hash in the spec table (including empty, unknown, trailing slash and the module slugs) to a route; `href` is its inverse for all valid routes.
  - Verify: `app/tests/test.html` all green (new `router.test.js`)
  - Files: `app/js/router.js`, `app/tests/router.test.js`, `app/tests/test.html`

- [x] **Task R2: Hash-driven navigation** (M) · deps: R1
  - Acceptance: every screen change updates the URL and renders from it. 上一頁/下一頁 move between screens and never between questions. Finishing a round or submitting replaces history. Reload and direct load behave as the spec table says. `document.title` is set per screen.
  - Verify: browser pane walkthrough (back/forward, reload on each route, redirects), plus the regression test page
  - Files: `app/js/ui.js`, `app/index.html`

- [x] **Task R3: Exam leave guard and acceptance** (S) · deps: R2
  - Acceptance: leaving an unsubmitted exam by button, header, 上一頁 or URL edit asks first; cancelling keeps answers and `#/exam`. `beforeunload` fires only during an unsubmitted exam. All 6 spec criteria pass; SPEC.md updated to V3 and the delta marked implemented.
  - Verify: browser pane walkthrough, pytest 52, browser tests all green
  - Files: `app/js/ui.js`, `SPEC.md`, `SPEC-hash-routing.md`, `README.md`

### Checkpoint: hash routing done
- [x] All 6 success criteria in SPEC-hash-routing.md met (criterion 5: verified over http and on GitHub Pages after deploy; file:// double-click left for the user)
- [x] Regression: pytest 52, browser tests 39/39, V2 flows unchanged
