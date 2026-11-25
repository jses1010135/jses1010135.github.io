// Hash routes: one URL per screen, while the app stays a single index.html
// (file:// and GitHub Pages cannot serve path-based deep links).
(function (ERP) {
  "use strict";

  // ASCII slugs keep copied URLs readable (no percent-encoded Chinese).
  const SLUG_TO_MODULE = { dist: "配銷", common: "共同", all: "all" };
  const MODULE_TO_SLUG = { 配銷: "dist", 共同: "common", all: "all" };
  const HOME = Object.freeze({ view: "home" });

  /** "#/practice/dist" -> { view: "practice", module: "配銷" }. Unknown -> home. */
  function parse(hash) {
    const parts = String(hash || "").replace(/^#/, "").split("/").filter(Boolean);
    const [a, b, c, ...rest] = parts;
    if (rest.length) return { ...HOME };
    if (!a) return { ...HOME };
    if (a === "practice" && b in SLUG_TO_MODULE) {
      if (!c) return { view: "practice", module: SLUG_TO_MODULE[b] };
      if (c === "summary") return { view: "practice-summary", module: SLUG_TO_MODULE[b] };
    }
    if (a === "drill" && !c) {
      if (!b) return { view: "drill" };
      if (b === "summary") return { view: "drill-summary" };
    }
    if (a === "notebook" && !b) return { view: "notebook" };
    if (a === "exam") {
      if (!b) return { view: "exam" };
      if (b === "result" && !c) return { view: "exam-result" };
      if (b === "review" && !c) return { view: "exam-review", wrongOnly: false };
      if (b === "review" && c === "wrong") return { view: "exam-review", wrongOnly: true };
    }
    return { ...HOME };
  }

  /** Inverse of parse: route -> canonical hash. */
  function href(route) {
    switch (route.view) {
      case "practice": return `#/practice/${MODULE_TO_SLUG[route.module]}`;
      case "practice-summary": return `#/practice/${MODULE_TO_SLUG[route.module]}/summary`;
      case "drill": return "#/drill";
      case "drill-summary": return "#/drill/summary";
      case "notebook": return "#/notebook";
      case "exam": return "#/exam";
      case "exam-result": return "#/exam/result";
      case "exam-review": return route.wrongOnly ? "#/exam/review/wrong" : "#/exam/review";
      default: return "#/";
    }
  }

  ERP.router = { parse, href };
})(window.ERP = window.ERP || {});
