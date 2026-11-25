// 練習進度: which questions have ever been answered (practice, drill or exam).
// A record is { [questionId]: true }. Pure transitions plus a small storage adapter,
// kept apart from the notebook so clearing the 錯題本 never resets progress.
(function (ERP) {
  "use strict";

  const STORAGE_KEY = "erptestsys.progress.v1";
  const SCHEMA = 1;

  /** Returns a new record (or the same one when nothing changes); the input is never mutated. */
  function markAnswered(record, questionId) {
    if (record[questionId]) return record;
    return { ...record, [questionId]: true };
  }

  /** Practiced / total per module ("配銷" | "共同" | "all"), over practicable questions only. */
  function counts(record, bank) {
    const out = {};
    for (const m of [...ERP.bank.MODULES, "all"]) {
      const ids = ERP.bank.practicable(ERP.bank.filterByModule(bank, m)).map((q) => q.id);
      out[m] = { practiced: ids.filter((id) => record[id]).length, total: ids.length };
    }
    return out;
  }

  function serialize(record) {
    return JSON.stringify({ schema: SCHEMA, ids: Object.keys(record) });
  }

  /** -> { record, reset }. reset=true when stored data was unreadable. */
  function deserialize(raw) {
    if (raw === null || raw === undefined) return { record: {}, reset: false };
    let data;
    try {
      data = JSON.parse(raw);
    } catch (e) {
      return { record: {}, reset: true };
    }
    if (!data || data.schema !== SCHEMA || !Array.isArray(data.ids)) return { record: {}, reset: true };
    const record = {};
    let dropped = false;
    for (const id of data.ids) {
      if (typeof id === "string" && id) record[id] = true;
      else dropped = true;
    }
    return { record, reset: dropped };
  }

  /** storage: a localStorage-like object. Never throws. */
  function load(storage) {
    try {
      return deserialize(storage.getItem(STORAGE_KEY));
    } catch (e) {
      return { record: {}, reset: false, unavailable: true };
    }
  }

  function save(storage, record) {
    try {
      storage.setItem(STORAGE_KEY, serialize(record));
      return true;
    } catch (e) {
      return false;
    }
  }

  ERP.progress = { STORAGE_KEY, markAnswered, counts, serialize, deserialize, load, save };
})(window.ERP = window.ERP || {});
