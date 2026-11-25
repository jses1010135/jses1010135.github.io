# Spec Delta: 每個功能有自己的網址 (Hash Routing)

Status: implemented (2026-11-25; folded into SPEC.md V3)

## Objective

Give every screen its own URL, so the browser's 上一頁/下一頁 buttons, bookmarks and reload behave
like separate pages. The app stays a single `index.html`, so it still works when opened from
`file://` and on GitHub Pages with no server configuration.

## Current Behavior

[SPEC.md](SPEC.md) V2: all screens (home, practice, drill, 錯題本, 抽考, results, review) swap inside
`index.html` while the URL stays the same. The browser's 上一頁 leaves the app entirely, and a reload
always returns to the home page.

## New Behavior

### Routes

| URL hash | Screen | On direct load / reload |
|---|---|---|
| `#/` (or empty) | 首頁 | home |
| `#/practice/dist` · `#/practice/common` · `#/practice/all` | 練習 (配銷 / 共同 / 全部) | starts a new practice round |
| `#/practice/<m>/summary` | 練習結果 | no round in memory → `#/practice/<m>` |
| `#/drill` | 複習錯題 | starts a new drill round, or shows 目前沒有錯題 |
| `#/drill/summary` | 複習結果 | no round in memory → `#/drill` |
| `#/notebook` | 錯題本 | shown |
| `#/exam` | 抽考作答 | starts a new exam |
| `#/exam/result` | 抽考成績 | no submitted exam in memory → `#/` |
| `#/exam/review` · `#/exam/review/wrong` | 檢討全部 / 只看錯題 | no submitted exam in memory → `#/` |
| anything else | — | `#/` |

Module slugs are ASCII (`dist`, `common`, `all`) so URLs stay readable when copied.

### Navigation
- Every button that changes screen changes the URL. Rendering follows the URL (`hashchange`), so
  上一頁/下一頁 move between screens.
- Moving between questions inside practice, drill or an exam does **not** create history entries,
  so 上一頁 never steps question by question.
- Finishing a round (practice/drill summary) or submitting an exam **replaces** the current history
  entry. 上一頁 from a result goes to the screen before the round, not back into a finished round.
  「再考一次」/「再練一輪」 start a fresh round.
- Each screen sets `document.title`, for example 「抽考 · 鼎新 GP 練習系統」.

### Leaving an exam in progress (unchanged rule, new triggers)
- Leaving `#/exam` before submitting asks「放棄這次抽考？作答內容不會保存。」. That applies whether you
  click ← 回首頁 or the header, press 上一頁, or edit the URL. If you cancel, you stay on the exam with
  your answers intact and the URL goes back to `#/exam`.
- Reloading or closing the tab during an unsubmitted exam triggers the browser's own "leave site?"
  prompt (`beforeunload`).
- Practice and drill rounds are still not saved. Leaving them needs no confirmation, as in V2.

## Design Notes

- New pure module `app/js/router.js` (`window.ERP.router`): `parse(hash)` → `{ view, module?, wrongOnly? }`
  and `href(route)` → hash string. Both are tested in `app/tests/router.test.js`.
- `ui.js`: the `go(view)` calls become `navigate(route, { replace })`. A single `hashchange` handler
  renders the route, including the leave-exam guard and the redirects in the table above.
- There is no storage change. The 錯題本 keeps schema 1 under `erptestsys.v1`.

## Success Criteria

1. Each screen in the table has its own URL, and the URL updates whenever the screen changes.
2. 上一頁/下一頁 move between screens. They never step through individual questions, and they never
   re-open a finished round.
3. Loading or reloading any route behaves as the table says, including the redirects for result and
   review routes that have no data, and for unknown hashes.
4. Leaving an unsubmitted exam by any route asks for confirmation. Cancelling keeps the answers and
   the URL `#/exam`. Reload or close during an exam triggers `beforeunload`.
5. Works from `file://` (double-click) and from https://jses1010135.github.io/ .
6. **Must not change:** practice, drill, 錯題本 and 抽考 behavior and their rules, and the storage
   schema. All existing tests pass (pytest 52, browser 34), and new router tests are added.

## Boundaries (deltas only)

- **Always:** keep one `index.html`. Routes are hash-based only (no `pushState` paths), because
  `file://` and GitHub Pages cannot serve deep links.
- **Never:** save in-progress practice, drill or exam state as part of this change.

## Out of Scope (Deferred)

- Per-question URLs (for example `#/exam/12`).
- Saving and resuming an unfinished exam (needs a storage schema change).
- Splitting into separate HTML files: the user chose a single page with changing URLs.
