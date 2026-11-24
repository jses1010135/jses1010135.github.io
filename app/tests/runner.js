// Minimal in-browser test runner (no dependencies). Open app/tests/test.html.
// Results also land in window.__TEST_RESULTS__ and the page title, for automated checks.
(function () {
  "use strict";
  const tests = [];

  function fmt(v) {
    try { return JSON.stringify(v); } catch (e) { return String(v); }
  }

  const T = {
    test(name, fn) { tests.push({ name, fn }); },
    eq(actual, expected, msg) {
      if (fmt(actual) !== fmt(expected)) {
        throw new Error((msg ? msg + ": " : "") + "expected " + fmt(expected) + ", got " + fmt(actual));
      }
    },
    ok(cond, msg) { if (!cond) throw new Error(msg || "expected truthy"); },
    throws(fn, msg) {
      let threw = false;
      try { fn(); } catch (e) { threw = true; }
      if (!threw) throw new Error(msg || "expected an exception");
    },
    run() {
      const out = document.getElementById("results");
      const failures = [];
      for (const t of tests) {
        const li = document.createElement("li");
        try {
          t.fn();
          li.className = "pass";
          li.textContent = "✔ " + t.name;
        } catch (e) {
          failures.push({ name: t.name, error: e.message });
          li.className = "fail";
          li.textContent = "✘ " + t.name + " — " + e.message;
        }
        out.appendChild(li);
      }
      const passed = tests.length - failures.length;
      const summary = document.getElementById("summary");
      summary.textContent = failures.length ? `FAIL: ${failures.length} of ${tests.length} failed`
                                            : `PASS: ${passed}/${tests.length}`;
      summary.className = failures.length ? "fail" : "pass";
      document.title = summary.textContent;
      window.__TEST_RESULTS__ = { passed, failed: failures.length, failures };
    },
  };
  window.T = T;
})();
