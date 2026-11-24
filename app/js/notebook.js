// 錯題本 (wrong-answer notebook): pure state transitions plus a small storage adapter.
// A notebook is { [questionId]: { wrongCount, streak, lastWrongAt, mastered } }.
(function (ERP) {
  "use strict";

  const MASTERY_STREAK = 2;           // correct answers in a row that move a 錯題 to 已掌握
  const STORAGE_KEY = "erptestsys.v1";
  const SCHEMA = 1;

  function entry(wrongCount, streak, lastWrongAt, mastered) {
    return { wrongCount, streak, lastWrongAt, mastered };
  }

  /** Returns a new notebook; the input is never mutated. */
  function recordAnswer(notebook, questionId, isCorrect, now) {
    const current = notebook[questionId];
    if (!isCorrect) {
      const next = entry((current ? current.wrongCount : 0) + 1, 0, now.toISOString(), false);
      return { ...notebook, [questionId]: next };
    }
    if (!current) return notebook;    // correct and never missed: not tracked
    const streak = current.streak + 1;
    const next = entry(current.wrongCount, streak, current.lastWrongAt,
                       current.mastered || streak >= MASTERY_STREAK);
    return { ...notebook, [questionId]: next };
  }

  function removeEntry(notebook, questionId) {
    const out = { ...notebook };
    delete out[questionId];
    return out;
  }

  function clearAll() {
    return {};
  }

  /** Not yet mastered, most recently missed first. */
  function activeIds(notebook) {
    return Object.keys(notebook)
      .filter((id) => !notebook[id].mastered)
      .sort((a, b) => notebook[b].lastWrongAt.localeCompare(notebook[a].lastWrongAt));
  }

  function masteredIds(notebook) {
    return Object.keys(notebook)
      .filter((id) => notebook[id].mastered)
      .sort((a, b) => notebook[b].lastWrongAt.localeCompare(notebook[a].lastWrongAt));
  }

  /** Join with the bank for display. Ids no longer in the bank (rebuilt bank) are set aside. */
  function entries(notebook, byId) {
    const pick = (ids) => ids.filter((id) => byId[id]).map((id) => ({ id, question: byId[id], entry: notebook[id] }));
    return {
      active: pick(activeIds(notebook)),
      mastered: pick(masteredIds(notebook)),
      orphans: Object.keys(notebook).filter((id) => !byId[id]),
    };
  }

  /** One drill round: every active 錯題 still in the bank, once, shuffled. */
  function drillQueue(notebook, byId, random) {
    return ERP.bank.shuffle(activeIds(notebook).filter((id) => byId[id]), random);
  }

  // ---------------------------------------------------------------- persistence

  function serialize(notebook) {
    return JSON.stringify({ schema: SCHEMA, notebook });
  }

  function isValidEntry(e) {
    return e !== null && typeof e === "object"
      && Number.isInteger(e.wrongCount) && e.wrongCount >= 1
      && Number.isInteger(e.streak) && e.streak >= 0
      && typeof e.lastWrongAt === "string" && !Number.isNaN(Date.parse(e.lastWrongAt))
      && typeof e.mastered === "boolean";
  }

  /** -> { notebook, reset }. reset=true when stored data was unreadable or partly discarded. */
  function deserialize(raw) {
    if (raw === null || raw === undefined) return { notebook: {}, reset: false };
    let data;
    try {
      data = JSON.parse(raw);
    } catch (e) {
      return { notebook: {}, reset: true };
    }
    const stored = data && data.notebook;
    if (!data || data.schema !== SCHEMA || stored === null || typeof stored !== "object" || Array.isArray(stored)) {
      return { notebook: {}, reset: true };
    }
    const notebook = {};
    let dropped = false;
    for (const [id, e] of Object.entries(stored)) {
      if (isValidEntry(e)) notebook[id] = entry(e.wrongCount, e.streak, e.lastWrongAt, e.mastered);
      else dropped = true;
    }
    return { notebook, reset: dropped };
  }

  /** storage: a localStorage-like object. Never throws. */
  function load(storage) {
    try {
      return deserialize(storage.getItem(STORAGE_KEY));
    } catch (e) {
      return { notebook: {}, reset: false, unavailable: true };
    }
  }

  /** -> true when saved, false when storage is unavailable (quota, privacy mode, …). */
  function save(storage, notebook) {
    try {
      storage.setItem(STORAGE_KEY, serialize(notebook));
      return true;
    } catch (e) {
      return false;
    }
  }

  ERP.notebook = {
    MASTERY_STREAK, STORAGE_KEY,
    recordAnswer, removeEntry, clearAll, activeIds, masteredIds, entries, drillQueue,
    serialize, deserialize, load, save,
  };
})(window.ERP = window.ERP || {});
