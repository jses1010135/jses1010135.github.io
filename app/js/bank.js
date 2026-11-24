// Question bank access: pure functions, no DOM, no storage.
// Classic script (the app runs from file://, where ES modules are blocked): attaches to window.ERP.
(function (ERP) {
  "use strict";

  const MODULES = ["配銷", "共同"];

  function filterByModule(bank, module) {
    return module === "all" ? bank.slice() : bank.filter((q) => q.module === module);
  }

  /** Questions that can be answered without the missing picture. */
  function practicable(bank) {
    return bank.filter((q) => !q.needsImage);
  }

  /** Small deterministic PRNG (mulberry32) so tests can fix the order. */
  function seededRandom(seed) {
    let a = seed >>> 0;
    return function () {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  /** Fisher–Yates; returns a new array. */
  function shuffle(items, random) {
    const rnd = random || Math.random;
    const out = items.slice();
    for (let i = out.length - 1; i > 0; i--) {
      const j = Math.floor(rnd() * (i + 1));
      [out[i], out[j]] = [out[j], out[i]];
    }
    return out;
  }

  /** Shuffled ids of the practicable questions in a module ("配銷" | "共同" | "all"). */
  function practiceQueue(bank, module, random) {
    return shuffle(practicable(filterByModule(bank, module)).map((q) => q.id), random);
  }

  function index(bank) {
    const byId = Object.create(null);
    for (const q of bank) byId[q.id] = q;
    return byId;
  }

  function isCorrect(question, letter) {
    return question.answer === letter;
  }

  /** Practicable question counts: { 配銷, 共同, all }. */
  function counts(bank) {
    const usable = practicable(bank);
    const out = {};
    for (const m of MODULES) out[m] = usable.filter((q) => q.module === m).length;
    out.all = usable.length;
    return out;
  }

  ERP.bank = { MODULES, filterByModule, practicable, seededRandom, shuffle, practiceQueue, index, isCorrect, counts };
})(window.ERP = window.ERP || {});
