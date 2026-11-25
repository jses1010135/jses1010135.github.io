// DOM rendering and event wiring. All question logic lives in bank.js (pure functions).
(function (ERP) {
  "use strict";

  const LETTERS = ["A", "B", "C", "D"];
  const MODULE_LABEL = { 配銷: "配銷模組", 共同: "共同科目", all: "全部題目" };

  const bankData = Array.isArray(window.QUESTION_BANK) ? window.QUESTION_BANK : null;
  const byId = bankData ? ERP.bank.index(bankData) : {};
  const root = document.getElementById("app");

  // ---------------------------------------------------------------- notebook persistence

  function browserStorage() {
    try {
      return window.localStorage; // accessing it can throw (privacy settings)
    } catch (e) {
      return null;
    }
  }

  const memoryStorage = {
    data: {},
    getItem(k) { return k in this.data ? this.data[k] : null; },
    setItem(k, v) { this.data[k] = String(v); },
  };
  const storage = browserStorage() || memoryStorage;
  const loaded = ERP.notebook.load(storage);
  const loadedProgress = ERP.progress.load(storage);

  const state = {
    route: ERP.router.parse(location.hash),
    session: null,
    fresh: false,       // next route change must start a new round (set by "start" buttons)
    notebook: loaded.notebook,
    progress: loadedProgress.record,   // { [questionId]: true } for every question ever answered
    notice: loaded.unavailable || storage === memoryStorage
      ? "瀏覽器不允許儲存資料，錯題本只會保留到關閉頁面為止。"
      : loaded.reset ? "先前儲存的錯題本資料已損毀或版本不符，部分或全部資料已重設。"
      : loadedProgress.reset ? "先前儲存的練習進度已損毀或版本不符，部分或全部資料已重設。" : null,
  };

  /** Record ids as practiced; saves only when something changed. */
  function markPracticed(ids) {
    const before = state.progress;
    state.progress = ids.reduce(ERP.progress.markAnswered, state.progress);
    if (state.progress !== before && !ERP.progress.save(storage, state.progress)) {
      state.notice = "無法儲存練習進度（儲存空間不足或被瀏覽器封鎖），關閉頁面後會遺失。";
    }
  }

  function persist() {
    if (!ERP.notebook.save(storage, state.notebook)) {
      state.notice = "無法儲存錯題本（儲存空間不足或被瀏覽器封鎖），本次的變更在關閉頁面後會遺失。";
    }
  }

  // ---------------------------------------------------------------- DOM helper

  /** h("button", {class: "btn", onclick: fn}, "text", child) — text is always set as text, never HTML. */
  function h(tag, attrs, ...children) {
    const el = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs || {})) {
      if (value === null || value === undefined || value === false) continue;
      if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
      else if (key === "class") el.className = value;
      else el.setAttribute(key, value === true ? "" : value);
    }
    for (const child of children.flat()) {
      if (child === null || child === undefined || child === false) continue;
      el.append(child instanceof Node ? child : document.createTextNode(String(child)));
    }
    return el;
  }

  /** Views pass `cond ? node : null` for optional parts; drop those like h() does.
   *  (replaceChildren would otherwise print them as the text "null".) */
  function render(...nodes) {
    root.replaceChildren(...nodes.filter((n) => n !== null && n !== undefined && n !== false));
  }

  // ---------------------------------------------------------------- views

  function viewHome() {
    const counts = ERP.bank.counts(bankData);
    const progress = ERP.progress.counts(state.progress, bankData);
    const imageOnly = bankData.length - counts.all;
    const moduleCard = (module) => {
      const p = progress[module];
      const pct = p.total ? Math.round((p.practiced / p.total) * 100) : 0;
      return h("button", { type: "button", class: "card", "data-module": module, onclick: () => navigate({ view: "practice", module }, { fresh: true }) },
        h("span", { class: "card-title" }, MODULE_LABEL[module]),
        h("span", { class: "card-meta" }, `${counts[module]} 題 · 隨機出題`),
        h("span", { class: "card-meta card-progress", "data-progress": module },
          `已練習 ${p.practiced} / ${p.total} 題（${pct}%）`),
        h("span", { class: "progress-track", "aria-hidden": "true" },
          h("span", { class: "progress-fill", style: `width: ${pct}%` })));
    };

    const nb = ERP.notebook.entries(state.notebook, byId);
    render(
      h("section", { class: "section" },
        h("h2", null, "選擇練習範圍"),
        h("div", { class: "cards" }, moduleCard("配銷"), moduleCard("共同"), moduleCard("all"))),
      h("section", { class: "section" },
        h("h2", null, "抽考"),
        h("div", { class: "cards" },
          h("button", { type: "button", class: "card card-exam", "data-start-exam": true, onclick: () => navigate({ view: "exam" }, { fresh: true }) },
            h("span", { class: "card-title" }, "開始抽考"),
            h("span", { class: "card-meta" },
              `${examSize()} 題（${Object.entries(ERP.exam.EXAM_MIX).map(([m, n]) => `${m} ${n}`).join("＋")}）`
              + ` · 不限時 · ${ERP.exam.PASS_SCORE} 分及格`)))),
      h("section", { class: "section" },
        h("h2", null, "錯題本"),
        h("div", { class: "cards" },
          h("button", { type: "button", class: "card card-accent", "data-start-drill": true, onclick: () => navigate({ view: "drill" }, { fresh: true }) },
            h("span", { class: "card-title" }, "複習錯題"),
            h("span", { class: "card-meta" }, nb.active.length
              ? `${nb.active.length} 題待複習 · 連續答對 ${ERP.notebook.MASTERY_STREAK} 次即移出`
              : "目前沒有錯題")),
          h("button", { type: "button", class: "card", "data-nav-notebook": true, onclick: () => navigate({ view: "notebook" }) },
            h("span", { class: "card-title" }, "查看錯題本"),
            h("span", { class: "card-meta" }, `待複習 ${nb.active.length} 題 · 已掌握 ${nb.mastered.length} 題`)))),
      imageOnly > 0
        ? h("p", { class: "muted small" }, `另有 ${imageOnly} 題需要搭配附圖作答，暫不列入練習。`)
        : null);
  }

  function examSize() {
    return Object.values(ERP.exam.EXAM_MIX).reduce((a, b) => a + b, 0);
  }

  // Exam answering view. Deliberately separate from viewQuiz: nothing here may reveal
  // correctness (no is-correct / is-wrong classes, no 答對/答錯 text) before submission.
  function viewExam() {
    const s = state.session;
    const id = s.ids[s.pos];
    const q = byId[id];
    const chosen = s.answers[id] || null;
    const answeredCount = Object.keys(s.answers).length;

    const optionButtons = LETTERS.map((letter) =>
      h("li", null,
        h("button", {
          type: "button", class: "option" + (chosen === letter ? " is-selected" : ""),
          "data-letter": letter, "aria-pressed": chosen === letter ? "true" : "false",
          "aria-label": `${letter}. ${q.options[letter]}`, onclick: () => answerExam(letter),
        }, h("span", { class: "letter", "aria-hidden": "true" }, letter), h("span", null, q.options[letter]))));

    const cells = s.ids.map((qid, i) =>
      h("button", {
        type: "button",
        class: "nav-cell" + (s.answers[qid] ? " is-answered" : "") + (i === s.pos ? " is-current" : ""),
        "aria-label": `第 ${i + 1} 題，${s.answers[qid] ? "已作答" : "未作答"}`,
        "aria-current": i === s.pos ? "true" : null,
        onclick: () => moveExam(i),
      }, i + 1));

    const shortNote = Object.entries(s.shortfall).map(([m, n]) => `${m}少 ${n} 題`).join("、");
    render(
      h("div", { class: "quiz-bar" },
        h("button", { type: "button", class: "btn btn-ghost", onclick: goHome }, "← 回首頁"),
        h("span", null, `抽考 · 第 ${s.pos + 1} / ${s.ids.length} 題`),
        h("span", { "data-answered": answeredCount }, `已作答 ${answeredCount} / ${s.ids.length}`)),
      shortNote ? h("p", { class: "notice" }, `題庫題數不足（${shortNote}），本次共 ${s.ids.length} 題。`) : null,
      h("article", { class: "question", "aria-labelledby": "stem" },
        h("div", { class: "tags" },
          h("span", { class: "tag" }, MODULE_LABEL[q.module]),
          q.chapter ? h("span", { class: "tag" }, q.chapter) : null),
        h("p", { class: "stem", id: "stem" }, q.stem),
        h("ol", { class: "options" }, optionButtons),
        h("div", { class: "actions exam-actions" },
          h("button", { type: "button", class: "btn", disabled: s.pos === 0, onclick: () => moveExam(s.pos - 1) }, "← 上一題"),
          h("button", { type: "button", class: "btn", disabled: s.pos === s.ids.length - 1, onclick: () => moveExam(s.pos + 1) }, "下一題 →"))),
      h("p", { class: "hint" }, "鍵盤：", h("kbd", null, "A"), "–", h("kbd", null, "D"), " 或 ",
        h("kbd", null, "1"), "–", h("kbd", null, "4"), " 選答（可改），", h("kbd", null, "←"), " ",
        h("kbd", null, "→"), " 切換題目"),
      h("nav", { class: "section nav-panel", "aria-label": "題號" },
        h("h2", { class: "small muted" }, "題號（藍色為已作答）"),
        h("div", { class: "nav-grid" }, cells)),
      // Submit sits at the very bottom, after the navigator, away from the answer buttons.
      h("div", { class: "submit-bar" },
        h("span", { class: "muted" }, `已作答 ${answeredCount} / ${s.ids.length} 題`),
        h("button", { type: "button", class: "btn btn-primary", "data-submit-exam": true, onclick: submitExam }, "交卷")));
  }

  function viewExamResult() {
    const s = state.session;
    const r = s.result;
    const wrong = r.total - r.correct;
    const modules = Object.entries(r.byModule).map(([m, v]) =>
      h("div", null, h("dt", null, m), h("dd", null, `${v.correct} / ${v.total}`)));
    render(
      h("section", { class: "panel exam-result" },
        h("h2", null, "抽考 · 成績"),
        h("p", { class: "big", "data-points": r.points }, `${r.points} 分`),
        h("p", null,
          h("span", { class: "badge " + (r.passed ? "badge-pass" : "badge-fail"), "data-passed": String(r.passed) },
            r.passed ? "及格" : "不及格"),
          h("span", { class: "muted small" }, `　及格標準 ${ERP.exam.PASS_SCORE} 分 · 每題 ${ERP.exam.POINTS_PER_QUESTION} 分`)),
        h("dl", { class: "stats" },
          h("div", null, h("dt", null, "答對"), h("dd", null, `${r.correct} / ${r.total}`)),
          ...modules,
          h("div", null, h("dt", null, "未作答"), h("dd", null, r.unanswered))),
        wrong
          ? h("p", { class: "muted small" }, `答錯與未作答的 ${wrong} 題已加入錯題本。`)
          : h("p", { class: "muted small" }, "全部答對！🎉"),
        h("div", { class: "actions" },
          h("button", { type: "button", class: "btn btn-primary", onclick: () => openReview(false) }, "檢討全部"),
          h("button", { type: "button", class: "btn", disabled: !wrong, onclick: () => openReview(true) }, `只看錯題（${wrong}）`),
          h("button", { type: "button", class: "btn", onclick: () => navigate({ view: "exam" }, { fresh: true }) }, "再考一次"),
          h("button", { type: "button", class: "btn", onclick: goHome }, "回首頁"))));
  }

  function viewExamReview() {
    const s = state.session;
    const wrongOnly = state.route.wrongOnly;
    const items = ERP.exam.review(s.result.results, wrongOnly);
    const reviewItem = (item) => {
      const q = byId[item.id];
      const options = LETTERS.map((letter) => {
        let cls = "review-option";
        if (letter === item.answer) cls += " is-correct";
        else if (letter === item.chosen) cls += " is-wrong";
        return h("li", { class: cls },
          h("span", { class: "letter", "aria-hidden": "true" }, letter), h("span", null, q.options[letter]),
          letter === item.chosen ? h("span", { class: "small" }, "（你的答案）") : null);
      });
      return h("li", { class: "nb-item review-item" + (item.correct ? "" : " is-missed"), "data-id": item.id },
        h("div", { class: "nb-body" },
          h("div", { class: "tags" },
            h("span", { class: "tag" }, `第 ${item.no} 題`),
            h("span", { class: "tag" }, MODULE_LABEL[q.module]),
            h("span", { class: "tag " + (item.correct ? "tag-good" : "tag-bad") },
              item.correct ? "答對" : item.chosen ? "答錯" : "未作答")),
          h("p", { class: "nb-stem" }, q.stem),
          h("ol", { class: "review-options" }, options),
          h("p", { class: "small" },
            `你的答案：${item.chosen || "未作答"} · 正確答案：${item.answer}`)));
    };
    render(
      h("div", { class: "quiz-bar" },
        h("button", { type: "button", class: "btn btn-ghost", onclick: () => navigate({ view: "exam-result" }) }, "← 回成績"),
        h("span", null, wrongOnly ? `只看錯題 · ${items.length} 題` : `檢討全部 · ${items.length} 題`),
        h("button", { type: "button", class: "btn btn-ghost", onclick: () => openReview(!wrongOnly) },
          wrongOnly ? "改看全部" : "只看錯題")),
      items.length
        ? h("ol", { class: "nb-list" }, items.map(reviewItem))
        : h("div", { class: "panel" }, h("p", null, "這次沒有錯題 🎉")));
  }

  function formatDate(iso) {
    const d = new Date(iso);
    return `${d.getFullYear()}/${d.getMonth() + 1}/${d.getDate()}`;
  }

  function notebookItem(item) {
    const { id, question: q, entry: e } = item;
    const status = e.mastered
      ? "已掌握"
      : `連續答對 ${e.streak} / ${ERP.notebook.MASTERY_STREAK}`;
    return h("li", { class: "nb-item", "data-id": id },
      h("div", { class: "nb-body" },
        h("div", { class: "tags" },
          h("span", { class: "tag" }, MODULE_LABEL[q.module]),
          q.chapter ? h("span", { class: "tag" }, q.chapter) : null),
        h("p", { class: "nb-stem" }, q.stem),
        h("p", { class: "nb-answer" }, `正確答案：${q.answer}. ${q.options[q.answer]}`),
        h("p", { class: "muted small" },
          `答錯 ${e.wrongCount} 次 · 最後答錯 ${formatDate(e.lastWrongAt)} · ${status}`)),
      h("button", {
        type: "button", class: "btn btn-ghost btn-danger", "aria-label": `從錯題本移除：${q.stem}`,
        onclick: () => removeFromNotebook(id),
      }, "移除"));
  }

  function viewNotebook() {
    const nb = ERP.notebook.entries(state.notebook, byId);
    const hasAny = nb.active.length + nb.mastered.length > 0;
    render(
      h("div", { class: "quiz-bar" },
        h("button", { type: "button", class: "btn btn-ghost", onclick: goHome }, "← 回首頁"),
        h("span", null, `待複習 ${nb.active.length} 題 · 已掌握 ${nb.mastered.length} 題`)),
      h("section", { class: "section" },
        h("h2", null, "錯題本"),
        nb.active.length
          ? h("div", { class: "actions", style: "margin: 0 0 1rem" },
              h("button", { type: "button", class: "btn btn-primary", onclick: () => navigate({ view: "drill" }, { fresh: true }) },
                `複習這 ${nb.active.length} 題 →`))
          : null,
        nb.active.length
          ? h("ol", { class: "nb-list" }, nb.active.map(notebookItem))
          : h("div", { class: "panel" },
              h("p", { class: "big" }, "🎉"),
              h("p", null, "目前沒有錯題"),
              h("div", { class: "actions" },
                h("button", { type: "button", class: "btn btn-primary", onclick: goHome }, "去練習")))),
      nb.mastered.length
        ? h("details", { class: "section mastered" },
            h("summary", null, `已掌握（${nb.mastered.length}）`),
            h("ol", { class: "nb-list" }, nb.mastered.map(notebookItem)))
        : null,
      hasAny
        ? h("div", { class: "actions" },
            h("button", { type: "button", class: "btn btn-danger", onclick: clearNotebook }, "清空錯題本"))
        : null);
  }

  function viewQuiz() {
    const s = state.session;
    const q = byId[s.queue[s.pos]];
    const answered = s.selected !== null;

    const optionButtons = LETTERS.map((letter) => {
      let cls = "option";
      if (answered && letter === q.answer) cls += " is-correct";
      else if (answered && letter === s.selected) cls += " is-wrong";
      return h("li", null,
        h("button", {
          type: "button", class: cls, "data-letter": letter, disabled: answered,
          "aria-label": `${letter}. ${q.options[letter]}`, onclick: () => answer(letter),
        }, h("span", { class: "letter", "aria-hidden": "true" }, letter), h("span", null, q.options[letter])));
    });

    let feedback = "";
    let feedbackClass = "feedback";
    if (answered) {
      const right = s.selected === q.answer;
      feedbackClass += right ? " good" : " bad";
      feedback = right
        ? ["✔ 答對了！"]
        : [`✘ 答錯了，正確答案是 ${q.answer}`, h("span", { class: "note" }, q.options[q.answer])];
      if (s.notebookNote) feedback.push(h("span", { class: "note" }, s.notebookNote));
    }

    render(
      h("div", { class: "quiz-bar" },
        h("button", { type: "button", class: "btn btn-ghost", onclick: goHome }, "← 回首頁"),
        h("span", null, `${s.title} · 第 ${s.pos + 1} / ${s.queue.length} 題`),
        h("span", { class: "score", "aria-label": `答對 ${s.correct} 題，答錯 ${s.wrong} 題` },
          h("span", { class: "good" }, `✔ ${s.correct}`), h("span", { class: "bad" }, `✘ ${s.wrong}`))),
      h("article", { class: "question", "aria-labelledby": "stem" },
        h("div", { class: "tags" },
          h("span", { class: "tag" }, MODULE_LABEL[q.module]),
          q.chapter ? h("span", { class: "tag" }, q.chapter) : null),
        h("p", { class: "stem", id: "stem" }, q.stem),
        h("ol", { class: "options" }, optionButtons),
        h("div", { class: feedbackClass, role: "status", "aria-live": "polite" }, feedback),
        answered
          ? h("div", { class: "actions" },
              h("button", { type: "button", class: "btn btn-primary", id: "next", onclick: next },
                s.pos + 1 < s.queue.length ? "下一題 →" : "看結果 →"))
          : null),
      h("p", { class: "hint" }, "鍵盤：", h("kbd", null, "A"), "–", h("kbd", null, "D"), " 或 ",
        h("kbd", null, "1"), "–", h("kbd", null, "4"), " 作答，", h("kbd", null, "Enter"), " 下一題"));

    if (answered) document.getElementById("next").focus();
  }

  function viewSummary() {
    const s = state.session;
    const total = s.correct + s.wrong;
    const rate = total ? Math.round((s.correct / total) * 100) : 0;
    const remaining = ERP.notebook.activeIds(state.notebook).filter((id) => byId[id]).length;
    const drill = s.mode === "drill";
    render(
      h("section", { class: "panel" },
        h("h2", null, `${s.title} · 本輪完成`),
        h("p", { class: "big" }, `${rate}%`),
        h("dl", { class: "stats" },
          h("div", null, h("dt", null, "作答"), h("dd", null, total)),
          h("div", null, h("dt", null, "答對"), h("dd", null, s.correct)),
          h("div", null, h("dt", null, "答錯"), h("dd", null, s.wrong))),
        drill ? h("p", { class: "muted" }, remaining ? `錯題本還有 ${remaining} 題待複習` : "錯題本已經清空了 🎉") : null,
        h("div", { class: "actions" },
          drill && !remaining ? null
            : h("button", { type: "button", class: "btn btn-primary", onclick: s.restart }, drill ? "再複習一輪" : "再練一輪"),
          drill ? h("button", { type: "button", class: "btn", onclick: () => navigate({ view: "notebook" }) }, "查看錯題本") : null,
          h("button", { type: "button", class: "btn", onclick: goHome }, "回首頁"))));
  }

  function viewDrillEmpty() {
    render(
      h("section", { class: "panel" },
        h("p", { class: "big" }, "🎉"),
        h("h2", null, "目前沒有錯題"),
        h("p", { class: "muted" }, "答錯的題目會自動加入錯題本，之後可以在這裡複習。"),
        h("div", { class: "actions" },
          h("button", { type: "button", class: "btn btn-primary", onclick: goHome }, "去練習"))));
  }

  function viewError(message) {
    render(h("p", { class: "error", role: "alert" }, message));
  }

  // ---------------------------------------------------------------- navigation (hash routes)

  const TITLES = {
    home: "首頁", practice: "練習", "practice-summary": "練習結果", drill: "複習錯題",
    "drill-summary": "複習結果", notebook: "錯題本", exam: "抽考", "exam-result": "抽考成績",
    "exam-review": "抽考檢討",
  };

  /** Change screen by changing the URL; onRoute() renders whatever the URL says.
   *  fresh: start a new round even if one is in memory. replace: no new history entry. */
  function navigate(route, opts) {
    const o = opts || {};
    if (o.fresh) state.fresh = true;
    const target = ERP.router.href(route);
    if (location.hash === target) return onRoute(); // same URL: hashchange would not fire
    if (o.replace) location.replace(target);
    else location.hash = target;
  }

  const LEAVE_EXAM = "放棄這次抽考？作答內容不會保存。";

  /** In-app buttons ask before touching the URL, so a cancelled leave leaves no history entry.
   *  (上一頁 and edited URLs change the URL first; onRoute handles those.) */
  function goHome() {
    if (examInProgress()) {
      if (!window.confirm(LEAVE_EXAM)) return;
      state.session = null;
    }
    navigate({ view: "home" });
  }

  function examInProgress() {
    const s = state.session;
    return state.route.view === "exam" && !!s && s.mode === "exam" && !s.result;
  }

  function onRoute() {
    const canonical = ERP.router.href(ERP.router.parse(location.hash));
    if (location.hash !== canonical) {
      location.replace(canonical); // unknown or oddly spelled URL: rewrite, then route again
      return;
    }
    const route = ERP.router.parse(location.hash);
    const fresh = state.fresh;
    state.fresh = false;

    // Leaving an unsubmitted exam — by button, header, 上一頁 or an edited URL — needs confirmation.
    if (examInProgress() && route.view !== "exam") {
      if (!window.confirm(LEAVE_EXAM)) {
        // Put the exam URL back without firing hashchange (which would ask again).
        history.pushState(null, "", ERP.router.href({ view: "exam" }));
        return;
      }
      state.session = null;
    }

    state.route = route;
    const s = state.session;
    switch (route.view) {
      case "practice":
        if (fresh || !s || s.mode !== "practice" || s.module !== route.module || s.finished) startPractice(route.module);
        break;
      case "practice-summary":
        if (!s || s.mode !== "practice" || s.module !== route.module || !s.finished) {
          return navigate({ view: "practice", module: route.module }, { replace: true, fresh: true });
        }
        break;
      case "drill":
        if (fresh || !s || s.mode !== "drill" || s.finished) startDrill();
        break;
      case "drill-summary":
        if (!s || s.mode !== "drill" || !s.finished) return navigate({ view: "drill" }, { replace: true, fresh: true });
        break;
      case "exam":
        if (fresh || !s || s.mode !== "exam" || s.result) startExam();
        break;
      case "exam-result":
      case "exam-review":
        if (!s || s.mode !== "exam" || !s.result) return navigate({ view: "home" }, { replace: true });
        break;
      default:
        break;
    }
    document.title = `${TITLES[route.view] || TITLES.home} · 鼎新 GP 練習系統`;
    draw();
    window.scrollTo(0, 0);
    root.focus();
  }

  // ---------------------------------------------------------------- rounds (called by onRoute only)

  function startDrill() {
    const queue = ERP.notebook.drillQueue(state.notebook, byId);
    state.session = queue.length
      ? {
          mode: "drill", title: "複習錯題", queue, pos: 0, selected: null, correct: 0, wrong: 0, finished: false,
          restart: () => navigate({ view: "drill" }, { fresh: true }),
        }
      : null; // nothing to drill: the drill route shows the empty state
  }

  function startPractice(module) {
    const queue = ERP.bank.practiceQueue(bankData, module);
    state.session = queue.length
      ? {
          mode: "practice", module, title: `練習 · ${MODULE_LABEL[module]}`,
          queue, pos: 0, selected: null, correct: 0, wrong: 0, finished: false,
          restart: () => navigate({ view: "practice", module }, { fresh: true }),
        }
      : null;
  }

  function answer(letter) {
    const s = state.session;
    if (!s || s.selected !== null) return;
    const q = byId[s.queue[s.pos]];
    const right = ERP.bank.isCorrect(q, letter);
    s.selected = letter;
    if (right) s.correct++;
    else s.wrong++;
    markPracticed([q.id]);

    const before = state.notebook[q.id];
    state.notebook = ERP.notebook.recordAnswer(state.notebook, q.id, right, new Date());
    const after = state.notebook[q.id];
    s.notebookNote = notebookNote(before, after, right);
    if (after !== before) persist();
    draw();
  }

  function notebookNote(before, after, right) {
    if (!right) {
      return before ? `已在錯題本中（累計答錯 ${after.wrongCount} 次）` : "已加入錯題本";
    }
    if (!before || before.mastered) return null;
    if (after.mastered) return `錯題本：連續答對 ${ERP.notebook.MASTERY_STREAK} 次，已移到「已掌握」🎉`;
    return `錯題本：連續答對 ${after.streak} / ${ERP.notebook.MASTERY_STREAK} 次`;
  }

  /** Next question stays on the same URL (no history entry per question). */
  function next() {
    const s = state.session;
    if (!s || s.selected === null) return;
    if (s.pos + 1 >= s.queue.length) {
      s.finished = true;
      // Replace: 上一頁 from the summary skips the finished round.
      const summary = s.mode === "drill" ? { view: "drill-summary" } : { view: "practice-summary", module: s.module };
      return navigate(summary, { replace: true });
    }
    s.pos++;
    s.selected = null;
    s.notebookNote = null;
    draw();
  }

  // ---------------------------------------------------------------- exam actions

  function startExam() {
    const paper = ERP.exam.buildPaper(bankData, ERP.exam.EXAM_MIX);
    state.session = paper.ids.length
      ? { mode: "exam", ids: paper.ids, shortfall: paper.shortfall, answers: {}, pos: 0, result: null }
      : null;
  }

  function answerExam(letter) {
    const s = state.session;
    if (!s || s.mode !== "exam" || s.result) return;
    s.answers[s.ids[s.pos]] = letter;   // can be changed until submission
    draw();
  }

  function moveExam(pos) {
    const s = state.session;
    if (!s || pos < 0 || pos >= s.ids.length) return;
    s.pos = pos;
    draw();
    root.focus();
  }

  function submitExam() {
    const s = state.session;
    const unanswered = s.ids.length - Object.keys(s.answers).length;
    if (unanswered > 0 && !window.confirm(`還有 ${unanswered} 題未作答，確定交卷？（未作答以答錯計算）`)) return;
    s.result = ERP.exam.score(s.ids, s.answers, byId);
    state.notebook = ERP.exam.applyToNotebook(state.notebook, s.result.results, new Date());
    persist();
    markPracticed(s.result.results.map((r) => r.id));   // every question drawn, answered or not
    navigate({ view: "exam-result" }, { replace: true }); // 上一頁 from the result skips the finished exam
  }

  function openReview(onlyWrong) {
    navigate({ view: "exam-review", wrongOnly: onlyWrong });
  }

  function removeFromNotebook(id) {
    state.notebook = ERP.notebook.removeEntry(state.notebook, id);
    persist();
    draw();
  }

  function clearNotebook() {
    if (!window.confirm("確定要清空整個錯題本嗎？此動作無法復原。")) return;
    state.notebook = ERP.notebook.clearAll();
    persist();
    draw();
  }

  function inRound() {
    const v = state.route.view;
    const s = state.session;
    return (v === "practice" || v === "drill") && !!s && s.mode === v && !s.finished;
  }

  /** Render the current route. Session checks mirror onRoute's redirects. */
  function draw() {
    const v = state.route.view;
    const s = state.session;
    if (inRound()) viewQuiz();
    else if ((v === "practice-summary" || v === "drill-summary") && s && s.finished) viewSummary();
    else if (v === "drill") viewDrillEmpty();
    else if (v === "notebook") viewNotebook();
    else if (examInProgress()) viewExam();
    else if ((v === "exam-result" || v === "exam-review") && s && s.mode === "exam" && s.result) {
      if (v === "exam-result") viewExamResult();
      else viewExamReview();
    } else viewHome();
    if (state.notice) {
      root.prepend(h("p", { class: "notice", role: "status" }, state.notice, " ",
        h("button", { type: "button", class: "btn btn-ghost small", onclick: dismissNotice }, "知道了")));
    }
  }

  function dismissNotice() {
    state.notice = null;
    draw();
  }

  // ---------------------------------------------------------------- keyboard

  document.addEventListener("keydown", (e) => {
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    const key = e.key.toUpperCase();
    const letter = LETTERS.includes(key) ? key : ({ 1: "A", 2: "B", 3: "C", 4: "D" })[key];
    if (examInProgress()) {
      if (letter) answerExam(letter);
      else if (e.key === "ArrowLeft") moveExam(state.session.pos - 1);
      else if (e.key === "ArrowRight") moveExam(state.session.pos + 1);
      else return;
      e.preventDefault();
      return;
    }
    if (!inRound()) return;
    if (letter && state.session.selected === null) {
      e.preventDefault();
      answer(letter);
    } else if ((e.key === "Enter" || e.key === "ArrowRight") && state.session.selected !== null) {
      e.preventDefault();
      next();
    }
  });

  document.querySelector("[data-nav=home]").addEventListener("click", goHome);
  window.addEventListener("hashchange", onRoute);
  // Reload or close during an unsubmitted exam: let the browser ask "leave site?".
  window.addEventListener("beforeunload", (e) => {
    if (!examInProgress()) return;
    e.preventDefault();
    e.returnValue = ""; // older browsers need returnValue set to show the prompt
  });

  // ---------------------------------------------------------------- start

  if (!bankData || bankData.length === 0) {
    viewError("找不到題庫（app/data/questions.js）。請先執行 tools/extract.py 產生題庫。");
  } else {
    onRoute();
  }

  ERP.ui = { state }; // exposed for debugging
})(window.ERP = window.ERP || {});
