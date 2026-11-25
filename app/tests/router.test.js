(function () {
  "use strict";
  const { test, eq } = T;
  const R = () => window.ERP.router;

  const TABLE = [
    ["#/", { view: "home" }],
    ["#/practice/dist", { view: "practice", module: "配銷" }],
    ["#/practice/common", { view: "practice", module: "共同" }],
    ["#/practice/all", { view: "practice", module: "all" }],
    ["#/practice/dist/summary", { view: "practice-summary", module: "配銷" }],
    ["#/drill", { view: "drill" }],
    ["#/drill/summary", { view: "drill-summary" }],
    ["#/notebook", { view: "notebook" }],
    ["#/exam", { view: "exam" }],
    ["#/exam/result", { view: "exam-result" }],
    ["#/exam/review", { view: "exam-review", wrongOnly: false }],
    ["#/exam/review/wrong", { view: "exam-review", wrongOnly: true }],
  ];

  test("router: parse maps every route in the spec table", () => {
    for (const [hash, route] of TABLE) eq(R().parse(hash), route, hash);
  });

  test("router: href is the inverse of parse", () => {
    for (const [hash, route] of TABLE) eq(R().href(route), hash, JSON.stringify(route));
  });

  test("router: empty and odd spellings resolve to a route", () => {
    eq(R().parse(""), { view: "home" });
    eq(R().parse("#"), { view: "home" });
    eq(R().parse("#/exam/"), { view: "exam" }, "trailing slash");
    eq(R().parse("#exam"), { view: "exam" }, "missing leading slash");
  });

  test("router: unknown hashes and module slugs fall back to home", () => {
    eq(R().parse("#/nope"), { view: "home" });
    eq(R().parse("#/practice/配銷"), { view: "home" }, "only ASCII slugs");
    eq(R().parse("#/practice"), { view: "home" });
    eq(R().parse("#/exam/review/other"), { view: "home" });
  });

  test("router: canonical hash, to detect URLs that need rewriting", () => {
    eq(R().href(R().parse("#/exam/")), "#/exam");
    eq(R().href(R().parse("#/nope")), "#/");
    eq(R().href(R().parse("")), "#/");
  });
})();
