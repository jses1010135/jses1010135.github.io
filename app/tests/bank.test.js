(function () {
  "use strict";
  const { test, eq, ok } = T;
  const B = () => window.ERP.bank;
  const bank = window.FIXTURE_BANK;
  const ids = (qs) => qs.map((q) => q.id);

  test("bank: filterByModule picks one module or all", () => {
    eq(ids(B().filterByModule(bank, "配銷")), ["q-a1", "q-a2", "q-a3"]);
    eq(ids(B().filterByModule(bank, "共同")), ["q-b1", "q-b2"]);
    eq(ids(B().filterByModule(bank, "all")).length, 5);
  });

  test("bank: practicable leaves out questions that need an image", () => {
    eq(ids(B().practicable(bank)), ["q-a1", "q-a2", "q-b1", "q-b2"]);
  });

  test("bank: practiceQueue = practicable questions of the module, shuffled", () => {
    const q = B().practiceQueue(bank, "配銷", B().seededRandom(1));
    eq(q.slice().sort(), ["q-a1", "q-a2"]);
  });

  test("bank: shuffle is a permutation and does not mutate its input", () => {
    const input = [1, 2, 3, 4, 5, 6, 7, 8];
    const out = B().shuffle(input, B().seededRandom(42));
    eq(input, [1, 2, 3, 4, 5, 6, 7, 8]);
    eq(out.slice().sort(), input);
    ok(JSON.stringify(out) !== JSON.stringify(input), "seed 42 should reorder 8 items");
  });

  test("bank: seededRandom is deterministic", () => {
    const a = B().seededRandom(7), b = B().seededRandom(7);
    eq([a(), a(), a()], [b(), b(), b()]);
  });

  test("bank: index maps id to question", () => {
    const idx = B().index(bank);
    eq(idx["q-b2"].stem, "共同二");
    eq(idx["missing"], undefined);
  });

  test("bank: isCorrect compares the chosen letter", () => {
    eq(B().isCorrect(bank[1], "B"), true);
    eq(B().isCorrect(bank[1], "A"), false);
  });

  test("bank: counts per module, practicable only", () => {
    eq(B().counts(bank), { 配銷: 2, 共同: 2, all: 4 });
  });
})();
