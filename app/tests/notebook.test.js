(function () {
  "use strict";
  const { test, eq, ok } = T;
  const N = () => window.ERP.notebook;
  const t1 = new Date("2026-11-25T10:00:00Z");
  const t2 = new Date("2026-11-25T11:00:00Z");

  test("notebook: a wrong answer adds the question", () => {
    const nb = N().recordAnswer({}, "q-1", false, t1);
    eq(nb, { "q-1": { wrongCount: 1, streak: 0, lastWrongAt: "2026-11-25T10:00:00.000Z", mastered: false } });
  });

  test("notebook: a correct answer on an untracked question changes nothing", () => {
    const before = {};
    const after = N().recordAnswer(before, "q-1", true, t1);
    eq(after, {});
    ok(after === before, "returns the same object when nothing changes");
  });

  test("notebook: 2 correct in a row -> mastered", () => {
    let nb = N().recordAnswer({}, "q-1", false, t1);
    nb = N().recordAnswer(nb, "q-1", true, t2);
    eq([nb["q-1"].streak, nb["q-1"].mastered], [1, false]);
    nb = N().recordAnswer(nb, "q-1", true, t2);
    eq([nb["q-1"].streak, nb["q-1"].mastered], [2, true]);
    eq(N().MASTERY_STREAK, 2);
  });

  test("notebook: a wrong answer resets the streak and counts again", () => {
    let nb = N().recordAnswer({}, "q-1", false, t1);
    nb = N().recordAnswer(nb, "q-1", true, t1);
    nb = N().recordAnswer(nb, "q-1", false, t2);
    eq(nb["q-1"], { wrongCount: 2, streak: 0, lastWrongAt: "2026-11-25T11:00:00.000Z", mastered: false });
  });

  test("notebook: a mastered question missed again becomes active again", () => {
    let nb = { "q-1": { wrongCount: 1, streak: 2, lastWrongAt: t1.toISOString(), mastered: true } };
    nb = N().recordAnswer(nb, "q-1", false, t2);
    eq([nb["q-1"].mastered, nb["q-1"].streak, nb["q-1"].wrongCount], [false, 0, 2]);
  });

  test("notebook: recordAnswer does not mutate its input", () => {
    const nb = { "q-1": { wrongCount: 1, streak: 0, lastWrongAt: t1.toISOString(), mastered: false } };
    const copy = JSON.stringify(nb);
    N().recordAnswer(nb, "q-1", true, t2);
    N().recordAnswer(nb, "q-2", false, t2);
    eq(JSON.stringify(nb), copy);
  });

  test("notebook: activeIds (most recent miss first) and masteredIds", () => {
    const nb = {
      old: { wrongCount: 1, streak: 0, lastWrongAt: "2026-11-01T00:00:00.000Z", mastered: false },
      done: { wrongCount: 3, streak: 2, lastWrongAt: "2026-11-20T00:00:00.000Z", mastered: true },
      recent: { wrongCount: 2, streak: 1, lastWrongAt: "2026-11-24T00:00:00.000Z", mastered: false },
    };
    eq(N().activeIds(nb), ["recent", "old"]);
    eq(N().masteredIds(nb), ["done"]);
  });

  test("notebook: removeEntry and clearAll", () => {
    const nb = { a: { wrongCount: 1, streak: 0, lastWrongAt: t1.toISOString(), mastered: false },
                 b: { wrongCount: 1, streak: 0, lastWrongAt: t1.toISOString(), mastered: false } };
    eq(Object.keys(N().removeEntry(nb, "a")), ["b"]);
    eq(Object.keys(nb), ["a", "b"], "input untouched");
    eq(N().clearAll(), {});
  });

  test("notebook: serialize/deserialize round trip", () => {
    const nb = N().recordAnswer({}, "q-1", false, t1);
    const raw = N().serialize(nb);
    eq(JSON.parse(raw).schema, 1);
    eq(N().deserialize(raw), { notebook: nb, reset: false });
  });

  test("notebook: nothing stored yet is an empty notebook, not a reset", () => {
    eq(N().deserialize(null), { notebook: {}, reset: false });
  });

  test("notebook: corrupt or unknown-schema storage resets instead of crashing", () => {
    eq(N().deserialize("{not json").reset, true);
    eq(N().deserialize(JSON.stringify({ schema: 99, notebook: {} })).reset, true);
    eq(N().deserialize(JSON.stringify({ schema: 1, notebook: [] })).reset, true);
    eq(N().deserialize("{not json").notebook, {});
  });

  test("notebook: malformed entries are dropped, valid ones kept", () => {
    const raw = JSON.stringify({ schema: 1, notebook: {
      good: { wrongCount: 1, streak: 0, lastWrongAt: t1.toISOString(), mastered: false },
      bad1: { wrongCount: "x", streak: 0, lastWrongAt: t1.toISOString(), mastered: false },
      bad2: null,
    } });
    const out = N().deserialize(raw);
    eq(Object.keys(out.notebook), ["good"]);
    eq(out.reset, true, "flag so the UI can say some data was discarded");
  });

  test("notebook: load/save through a storage adapter", () => {
    const mem = { data: {}, getItem(k) { return k in this.data ? this.data[k] : null; },
                  setItem(k, v) { this.data[k] = String(v); } };
    const nb = N().recordAnswer({}, "q-9", false, t1);
    eq(N().save(mem, nb), true);
    ok(N().STORAGE_KEY in mem.data);
    eq(N().load(mem), { notebook: nb, reset: false });
  });

  test("notebook: entries joins the bank, split active/mastered, orphans set aside", () => {
    const byId = window.ERP.bank.index(window.FIXTURE_BANK);
    const nb = {
      "q-a1": { wrongCount: 2, streak: 1, lastWrongAt: "2026-11-20T00:00:00.000Z", mastered: false },
      "q-b1": { wrongCount: 1, streak: 0, lastWrongAt: "2026-11-24T00:00:00.000Z", mastered: false },
      "q-a2": { wrongCount: 1, streak: 2, lastWrongAt: "2026-11-10T00:00:00.000Z", mastered: true },
      "q-gone": { wrongCount: 1, streak: 0, lastWrongAt: "2026-11-25T00:00:00.000Z", mastered: false },
    };
    const out = N().entries(nb, byId);
    eq(out.active.map((e) => e.id), ["q-b1", "q-a1"]);
    eq(out.active[1].question.stem, "配銷一");
    eq(out.active[1].entry.wrongCount, 2);
    eq(out.mastered.map((e) => e.id), ["q-a2"]);
    eq(out.orphans, ["q-gone"]);
  });

  test("notebook: drillQueue = active ids still in the bank, shuffled", () => {
    const byId = window.ERP.bank.index(window.FIXTURE_BANK);
    const e = (mastered) => ({ wrongCount: 1, streak: mastered ? 2 : 0, lastWrongAt: t1.toISOString(), mastered });
    const nb = { "q-a1": e(false), "q-a2": e(false), "q-b1": e(false), "q-b2": e(true), "q-gone": e(false) };
    const q = N().drillQueue(nb, byId, window.ERP.bank.seededRandom(3));
    eq(q.slice().sort(), ["q-a1", "q-a2", "q-b1"]);
    eq(N().drillQueue({}, byId), []);
    eq(N().drillQueue({ "q-b2": e(true) }, byId), [], "only mastered left: nothing to drill");
  });

  test("notebook: storage that throws degrades to memory-only", () => {
    const broken = { getItem() { throw new Error("denied"); }, setItem() { throw new Error("denied"); } };
    eq(N().load(broken), { notebook: {}, reset: false, unavailable: true });
    eq(N().save(broken, {}), false);
  });
})();
