(function () {
  "use strict";
  const { test, eq, ok } = T;
  const P = () => window.ERP.progress;

  test("progress: marking a question adds it; marking again changes nothing", () => {
    const r1 = P().markAnswered({}, "q-a1");
    eq(r1, { "q-a1": true });
    const r2 = P().markAnswered(r1, "q-a1");
    ok(r2 === r1, "returns the same object when already marked");
  });

  test("progress: counts practiced / total per module, ignoring image-only questions", () => {
    let r = {};
    r = P().markAnswered(r, "q-a1");
    r = P().markAnswered(r, "q-a3");   // needsImage: not practicable, not counted
    r = P().markAnswered(r, "q-b2");
    r = P().markAnswered(r, "gone");   // no longer in the bank
    eq(P().counts(r, window.FIXTURE_BANK), {
      配銷: { practiced: 1, total: 2 },
      共同: { practiced: 1, total: 2 },
      all: { practiced: 2, total: 4 },
    });
  });

  test("progress: serialize / deserialize round-trip", () => {
    const r = { "q-a1": true, "q-b1": true };
    eq(P().deserialize(P().serialize(r)), { record: r, reset: false });
  });

  test("progress: missing, corrupt and wrong-schema data", () => {
    eq(P().deserialize(null), { record: {}, reset: false });
    eq(P().deserialize("{oops"), { record: {}, reset: true });
    eq(P().deserialize(JSON.stringify({ schema: 99, ids: [] })), { record: {}, reset: true });
    eq(P().deserialize(JSON.stringify({ schema: 1, ids: ["q-a1", 5, ""] })), { record: { "q-a1": true }, reset: true });
  });

  test("progress: load/save never throw on a broken storage", () => {
    const broken = { getItem() { throw new Error("x"); }, setItem() { throw new Error("x"); } };
    eq(P().load(broken), { record: {}, reset: false, unavailable: true });
    eq(P().save(broken, {}), false);
  });
})();
