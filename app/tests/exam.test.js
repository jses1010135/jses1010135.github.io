(function () {
  "use strict";
  const { test, eq, ok } = T;
  const E = () => window.ERP.exam;
  const B = () => window.ERP.bank;

  // Synthetic bank large enough for the real 40 + 10 mix: 60 配銷, 20 共同, plus image-only ones.
  function bigBank() {
    const q = (id, module, needsImage) => ({ id, module, chapter: null, stem: id,
      options: { A: "a", B: "b", C: "c", D: "d" }, answer: "A", sources: [], needsImage });
    const out = [];
    for (let i = 0; i < 60; i++) out.push(q(`d${i}`, "配銷", false));
    for (let i = 0; i < 20; i++) out.push(q(`c${i}`, "共同", false));
    for (let i = 0; i < 30; i++) out.push(q(`img${i}`, i % 2 ? "配銷" : "共同", true));
    return out;
  }

  test("exam: constants are 40 配銷 + 10 共同, pass at 70", () => {
    eq(E().EXAM_MIX, { 配銷: 40, 共同: 10 });
    eq(E().PASS_SCORE, 70);
    eq(E().POINTS_PER_QUESTION, 2);
  });

  test("exam: buildPaper draws the mix, no repeats, no image questions", () => {
    const bank = bigBank();
    const byId = B().index(bank);
    const paper = E().buildPaper(bank, E().EXAM_MIX, B().seededRandom(5));
    eq(paper.ids.length, 50);
    eq(new Set(paper.ids).size, 50, "no repeats");
    eq(paper.ids.filter((id) => byId[id].module === "配銷").length, 40);
    eq(paper.ids.filter((id) => byId[id].module === "共同").length, 10);
    ok(paper.ids.every((id) => !byId[id].needsImage), "image questions excluded");
    eq(paper.shortfall, {});
  });

  test("exam: buildPaper mixes modules together (not 40 then 10)", () => {
    const bank = bigBank();
    const byId = B().index(bank);
    const paper = E().buildPaper(bank, E().EXAM_MIX, B().seededRandom(11));
    const firstTen = paper.ids.slice(0, 40).filter((id) => byId[id].module === "共同").length;
    ok(firstTen > 0, "共同 questions should not all sit at the end");
  });

  test("exam: two papers differ", () => {
    const bank = bigBank();
    const a = E().buildPaper(bank, E().EXAM_MIX, B().seededRandom(1)).ids;
    const b = E().buildPaper(bank, E().EXAM_MIX, B().seededRandom(2)).ids;
    ok(JSON.stringify(a) !== JSON.stringify(b));
  });

  test("exam: buildPaper reports a shortfall when a module is short", () => {
    const paper = E().buildPaper(window.FIXTURE_BANK, { 配銷: 3, 共同: 1 }, B().seededRandom(3));
    eq(paper.ids.length, 3, "2 practicable 配銷 + 1 共同");
    eq(paper.shortfall, { 配銷: 1 });
  });

  // FIXTURE_BANK answers: q-a1 A, q-a2 B, q-b1 D, q-b2 A
  const PAPER = ["q-a1", "q-a2", "q-b1", "q-b2"];

  test("exam: score counts correct, wrong and unanswered", () => {
    const byId = B().index(window.FIXTURE_BANK);
    const s = E().score(PAPER, { "q-a1": "A", "q-a2": "C", "q-b1": "D" }, byId);
    eq([s.correct, s.total, s.points], [2, 4, 4]);
    eq(s.results, [
      { id: "q-a1", chosen: "A", answer: "A", correct: true },
      { id: "q-a2", chosen: "C", answer: "B", correct: false },
      { id: "q-b1", chosen: "D", answer: "D", correct: true },
      { id: "q-b2", chosen: null, answer: "A", correct: false },
    ]);
    eq(s.unanswered, 1);
  });

  test("exam: per-module breakdown sums to the total", () => {
    const byId = B().index(window.FIXTURE_BANK);
    const s = E().score(PAPER, { "q-a1": "A", "q-b2": "A" }, byId);
    eq(s.byModule, { 配銷: { correct: 1, total: 2 }, 共同: { correct: 1, total: 2 } });
    eq(s.byModule["配銷"].total + s.byModule["共同"].total, s.total);
  });

  test("exam: pass mark is 70 inclusive", () => {
    const bank = bigBank();
    const byId = B().index(bank);
    const ids = E().buildPaper(bank, E().EXAM_MIX, B().seededRandom(9)).ids;
    const answers = (n) => Object.fromEntries(ids.slice(0, n).map((id) => [id, "A"]));
    eq([E().score(ids, answers(35), byId).points, E().score(ids, answers(35), byId).passed], [70, true]);
    eq([E().score(ids, answers(34), byId).points, E().score(ids, answers(34), byId).passed], [68, false]);
    eq(E().score(ids, answers(50), byId).points, 100);
  });

  test("exam: review lists all results, or only wrong + unanswered, keeping paper numbers", () => {
    const byId = B().index(window.FIXTURE_BANK);
    const s = E().score(PAPER, { "q-a1": "A", "q-a2": "C", "q-b1": "D" }, byId);
    eq(E().review(s.results, false).map((r) => [r.no, r.id]),
       [[1, "q-a1"], [2, "q-a2"], [3, "q-b1"], [4, "q-b2"]]);
    eq(E().review(s.results, true).map((r) => [r.no, r.id, r.chosen]),
       [[2, "q-a2", "C"], [4, "q-b2", null]]);
  });

  test("exam: applyToNotebook records misses and advances streaks", () => {
    const N = window.ERP.notebook;
    const now = new Date("2026-11-25T10:00:00Z");
    const byId = B().index(window.FIXTURE_BANK);
    const before = { "q-a1": { wrongCount: 1, streak: 0, lastWrongAt: "2026-11-01T00:00:00.000Z", mastered: false } };
    const s = E().score(PAPER, { "q-a1": "A", "q-a2": "C", "q-b1": "D" }, byId);
    const nb = E().applyToNotebook(before, s.results, now);
    eq(nb["q-a1"].streak, 1, "correct on a tracked 錯題 advances its streak");
    eq(nb["q-a2"].wrongCount, 1, "wrong -> added");
    eq(nb["q-b2"].wrongCount, 1, "unanswered -> added");
    ok(!("q-b1" in nb), "correct on an untracked question stays untracked");
    eq(before["q-a1"].streak, 0, "input untouched");
    eq(N.MASTERY_STREAK, 2);
  });
})();
