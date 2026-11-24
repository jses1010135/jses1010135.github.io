// 抽考 (mock exam): pure functions for drawing a paper, scoring it and updating the 錯題本.
(function (ERP) {
  "use strict";

  const EXAM_MIX = { 配銷: 40, 共同: 10 };   // questions per module in one paper
  const PASS_SCORE = 70;                       // 及格: points >= PASS_SCORE
  const POINTS_PER_QUESTION = 2;

  /** -> { ids, shortfall }. Draws without repeats from practicable questions, then shuffles
   *  the modules together. shortfall lists modules that had fewer questions than their quota. */
  function buildPaper(bank, mix, random) {
    const usable = ERP.bank.practicable(bank);
    const ids = [];
    const shortfall = {};
    for (const [module, quota] of Object.entries(mix)) {
      const pool = ERP.bank.shuffle(usable.filter((q) => q.module === module).map((q) => q.id), random);
      ids.push(...pool.slice(0, quota));
      if (pool.length < quota) shortfall[module] = quota - pool.length;
    }
    return { ids: ERP.bank.shuffle(ids, random), shortfall };
  }

  /** answers: { [id]: "A".."D" }. Unanswered counts as wrong. */
  function score(ids, answers, byId) {
    const byModule = {};
    const results = ids.map((id) => {
      const q = byId[id];
      const chosen = answers[id] || null;
      const correct = chosen === q.answer;
      const m = (byModule[q.module] = byModule[q.module] || { correct: 0, total: 0 });
      m.total++;
      if (correct) m.correct++;
      return { id, chosen, answer: q.answer, correct };
    });
    const correct = results.filter((r) => r.correct).length;
    const points = correct * POINTS_PER_QUESTION;
    return {
      points,
      passed: points >= PASS_SCORE,
      correct,
      total: results.length,
      unanswered: results.filter((r) => r.chosen === null).length,
      byModule,
      results,
    };
  }

  /** Results for review, numbered as on the paper (1-based); optionally only wrong + unanswered. */
  function review(results, onlyWrong) {
    return results.map((r, i) => ({ no: i + 1, ...r })).filter((r) => !onlyWrong || !r.correct);
  }

  /** Same rules as practice: wrong/unanswered -> miss, correct -> advances a tracked 錯題. */
  function applyToNotebook(notebook, results, now) {
    return results.reduce((nb, r) => ERP.notebook.recordAnswer(nb, r.id, r.correct, now), notebook);
  }

  ERP.exam = { EXAM_MIX, PASS_SCORE, POINTS_PER_QUESTION, buildPaper, score, review, applyToNotebook };
})(window.ERP = window.ERP || {});
