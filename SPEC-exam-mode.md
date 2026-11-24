# Spec Delta: 抽考模式 (Mock Exam Mode)

Status: implemented (2026-11-25; folded into SPEC.md V2)

## Objective

Add a **mock exam mode (抽考模式)** that draws 50 questions per sitting, so the student can test
themselves under exam-like conditions: no hints while answering, then a score out of 100.

This promotes the deferred V1 item "Timed mock exam (50 questions, scored ×2)" in [SPEC.md](SPEC.md)
§ Out of Scope, with one change: **the exam is untimed**.

### User stories
1. As a student, I start a 抽考 from the home page and get 50 random questions:
   **40 from 配銷 and 10 from 共同**, shuffled together.
2. While answering I see no right/wrong feedback. I can move freely between questions
   (previous / next / jump by number) and change answers until I submit.
3. When I submit, I get a confirmation first if any questions are unanswered.
4. After submitting I see my score (2 points per question, out of 100), whether it is
   **及格 (≥ 70) or 不及格**, the number correct, and a breakdown per module (配銷 x/40, 共同 y/10).
5. I can review all 50 questions with my answer and the correct answer, or only the ones I missed.
6. Questions I got wrong or left unanswered are added to my 錯題本 at submission. Questions
   I got right count toward the "2 correct in a row" streak, the same as in practice.

## Current Behavior

[SPEC.md](SPEC.md) V1 has two modes, **練習** (practice by module, instant feedback) and **複習錯題**
(drill the 錯題本). Both are endless or round-based and have no score out of 100.
Questions marked `needsImage` are excluded from practice.

## New Behavior

- **Home page:** a new section「抽考」 with one card:「開始抽考 · 50 題（配銷 40＋共同 10）· 不限時」.
- **Paper:** `EXAM_MIX = { 配銷: 40, 共同: 10 }`, a single constant that is easy to change.
  Questions are drawn without repeats from the **practicable** questions (`needsImage` excluded),
  and the 50 are shuffled together. If a module has fewer practicable questions than its quota,
  the paper uses all of them and the start screen says so. This cannot happen with today's bank
  (253 配銷, 201 共同).
- **Answering:** the same question card as practice, with the selected option highlighted and
  **no correctness shown**. Controls: 上一題 / 下一題, a 1–50 navigator showing answered and
  unanswered questions, and 交卷. Keyboard: `A`–`D` / `1`–`4` select, `←` / `→` move.
- **Untimed:** there is no timer and no auto-submit.
- **Leaving mid-exam** (← 回首頁) asks「放棄這次抽考？」. An unfinished exam is **not** saved,
  so closing the tab or reloading discards it.
- **Submit:** if any questions are unanswered, ask「還有 N 題未作答，確定交卷？」. Unanswered counts as wrong.
- **Result:** score = correct × 2 (out of 100), a **及格／不及格** badge (`PASS_SCORE = 70`, a constant;
  及格 means score ≥ 70), correct / 50, and a per-module breakdown.
  Buttons: 檢討全部、只看錯題、再考一次、回首頁.
- **Review:** each question shows the student's answer (or「未作答」), the correct answer, and its
  text. Wrong answers are marked in red and correct ones in green.
- **錯題本:** on submit, each question goes through the existing `recordAnswer`: wrong or unanswered
  → `isCorrect=false`, correct → `isCorrect=true`. There are no new notebook rules and no schema change.

## Design Notes

- New pure module `app/js/exam.js` (attached to `window.ERP.exam`):
  `buildPaper(bank, mix, random)` → `{ ids, shortfall }`; `score(paper, answers, byId)` →
  `{ points, passed, correct, total, byModule, results[] }`. All of it is tested in `app/tests/exam.test.js`.
- `ui.js` gets the exam views (exam, result, review). `bank.js` and `notebook.js` are reused unchanged.
- The exam's results are **not persisted** (no exam history). The 錯題本 is the only lasting effect.

## Success Criteria

1. 抽考 draws exactly 40 配銷 + 10 共同 practicable questions, with no duplicates, in random order.
   Two consecutive exams differ.
2. While answering, no right/wrong information is shown anywhere (option styling, text, or score).
3. Answers can be changed and the student can navigate back and forth. The navigator marks
   answered and unanswered questions correctly.
4. Submitting with unanswered questions asks for confirmation. Cancelling returns to the exam
   unchanged.
5. The score is correct × 2. Unanswered counts as wrong. The per-module breakdown adds up to the total.
   The result shows 及格 for a score of 70 or more (70 included) and 不及格 below 70.
6. After submitting, wrong and unanswered questions appear in the 錯題本, and correct ones advance
   their existing streak. The localStorage schema (`erptestsys.v1`, schema 1) is unchanged.
7. Review shows all 50 with the student's and the correct answer. 「只看錯題」 shows exactly
   the wrong and unanswered ones.
8. **Must not change:** practice mode, drill mode, and 錯題本 behave exactly as in V1. All existing
   pytest (52) and browser tests (24) still pass.
9. There are new browser tests for `buildPaper` (quota, no repeats, `needsImage` excluded, shortfall)
   and `score` (points, unanswered, per-module totals, results).

## Boundaries (deltas only; everything else inherits from SPEC.md)

- **Always:** keep `EXAM_MIX` and `PASS_SCORE` as the single sources of the 40/10 split and the 70-point pass mark.
- **Ask first:** persisting exam history or in-progress exams, because that would change the
  localStorage schema.
- **Never:** show correctness before submission.

## Out of Scope (Deferred)

- **Timer or time limit:** the student chose untimed. The real paper allows 90 minutes.
- **Exam history and score trends:** belongs with the deferred progress statistics.
- **Resuming an unfinished exam after a reload:** would need a schema change.
- **Choosing the mix or question count before the exam:** fixed at 40 + 10 for now.

## Decisions

1. **Pass mark:** show 及格／不及格 with a passing score of 70 (confirmed by the user on 2026-11-25).
   The value is a constant in case the official mark turns out to be different.
