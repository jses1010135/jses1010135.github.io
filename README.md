# jses1010135.github.io

The home page (`index.html`) forwards to 方塊節奏遊戲 at <https://jses1010135.github.io/cube-game/>.
The game is built and published from the `cube-game` repo; update it there.

`.github/workflows/pages.yml` publishes only `index.html` on every push to `main`. If Pages is set to
"Deploy from a branch" instead, `_config.yml` lists the files kept off the site.

The quiz app that used to be here (鼎新 GP 練習系統) was taken down on 2026-12-23. Its app code (`app/`)
is in git history up to commit `a3e271f`; restore it with `git checkout a3e271f -- app`.
`tools/tests/test_bank_output.py` reads `app/data/questions.js`, so restore `app/` before running the tests.
Everything below describes that retired app.

---

# ERPtestSYS — 鼎新 GP 練習系統

An offline practice app for the 鼎新 GP certification:「ERP 軟體應用－配銷模組」and「共同科目」.
Questions you get wrong go into a 錯題本 (wrong-answer notebook). Answer one correctly
**2 times in a row** and it moves to「已掌握」. Spec: [SPEC.md](SPEC.md) · Plan: [tasks/plan.md](tasks/plan.md).

## Use the app

Double-click `app/index.html`. It runs entirely in the browser, with no server and no internet.

- **練習**: pick 配銷 / 共同 / 全部. Questions come in random order and you see right or wrong immediately.
  Keyboard: `A`–`D` or `1`–`4` to answer, `Enter` for the next question.
- **抽考**: 50 random questions (配銷 40＋共同 10), untimed, with no feedback until you submit (交卷).
  The result shows your score (2 points each), 及格 (≥ 70) or 不及格, and a per-module breakdown.
  Review all questions or only the ones you missed. Wrong and unanswered questions go into the 錯題本.
  An unfinished exam is not saved.
- **錯題本**: lists every question you missed, with its correct answer. 「複習錯題」 drills only those.
- **已練習 / 總題數**: each practice card on the home page shows how many of its questions you have
  practiced: answered in practice or 複習錯題 (right or wrong), or drawn in a submitted exam
  (unanswered questions included).
- Every screen has its own URL (for example `#/exam`, `#/notebook`), so the browser's 上一頁/下一頁 and bookmarks work.
  Leaving an exam before 交卷 asks first; reloading starts a new round.
- Progress is saved in this browser's `localStorage` (keys `erptestsys.v1` for the 錯題本 and
  `erptestsys.progress.v1` for 已練習). A different browser, or clearing site data, starts fresh.
  Clearing the 錯題本 does not reset 已練習.
- Questions that need a picture (「請參閱附圖」) are left out of practice. The source PDFs' pictures
  were not extracted.

## Rebuild the question bank

The bank (`app/data/questions.js`) is generated from the PDF/xlsx files in this folder. Never edit it by hand.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r tools\requirements.txt
.venv\Scripts\python tools\extract.py --src . --out app\data\questions.js --report tools\extract-report.md
```

Read [tools/extract-report.md](tools/extract-report.md) afterwards: it lists parse failures, answer conflicts
between sources, questions that need a picture, and possible duplicates to review.

### Fixing questions

Put corrections in `tools/overrides.json` and rebuild. Ids come from the report or the bank.

```json
{
  "fix": {
    "q-1234abcd": { "answer": "B" },
    "q-5678ef90": { "exclude": true }
  },
  "add": [
    { "module": "共同", "chapter": null, "stem": "…", "options": {"A": "…", "B": "…", "C": "…", "D": "…"},
      "answer": "A", "sources": ["3.共同科.pdf#53"] }
  ]
}
```

A fixed question keeps its id, so existing 錯題本 entries stay attached to it.

## Tests

```powershell
.venv\Scripts\python -m pytest tools\tests -q
```

App logic: open `app/tests/test.html` in a browser. The page title shows `PASS n/n`.
