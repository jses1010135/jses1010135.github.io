import json

import extract
from extract import Question


def q(stem, options, answer, source, module="配銷", chapter=None, needs_image=False):
    return Question(module=module, chapter=chapter, stem=stem,
                    options=dict(zip("ABCD", options)), answer=answer,
                    sources=[source], needs_image=needs_image)


OPTS = ["報價單管理", "訂單管理", "訂單變更管理", "客戶維修品的進度追蹤"]


def test_exact_duplicates_merge_sources_in_order():
    bank, report = extract.merge_questions([
        q("以下何者不是訂單管理系統的範圍？", OPTS, "D", "x.xlsx#配銷-5", chapter="第四章"),
        q("以下何者不是訂單管理系統的範圍？", OPTS, "D", "a.pdf#5"),
    ])
    assert len(bank) == 1
    assert bank[0].sources == ["x.xlsx#配銷-5", "a.pdf#5"]
    assert bank[0].chapter == "第四章"
    assert report.duplicates == {bank[0].id: ["x.xlsx#配銷-5", "a.pdf#5"]}
    assert report.conflicts == []


def test_whitespace_punctuation_and_width_variants_merge():
    bank, _ = extract.merge_questions([
        q("以下何者不是訂單管理系統的範圍？", OPTS, "D", "a#1"),
        q("以下何者不是 訂單管理系統的範圍?", OPTS, "D", "b#1"),
        q("以下何者不是訂單管理系統的範圍", [o + " " for o in OPTS], "D", "c#1"),
    ])
    assert len(bank) == 1 and len(bank[0].sources) == 3


def test_option_punctuation_still_distinguishes_options():
    a = q("條件式", ["=", ">=", "%Like", "Like%"], "D", "a#1")
    b = q("條件式", ["=", ">=", "Like%", "%Like"], "D", "b#1")   # answer text differs: %Like
    bank, report = extract.merge_questions([a, b])
    assert len(bank) == 1
    assert len(report.conflicts) == 1


def test_reordered_options_with_same_answer_text_are_not_a_conflict():
    a = q("何者正確", ["甲", "乙", "丙", "丁"], "B", "a#1")
    b = q("何者正確", ["丁", "丙", "乙", "甲"], "C", "b#1")   # 乙 in both
    bank, report = extract.merge_questions([a, b])
    assert len(bank) == 1 and report.conflicts == []
    assert bank[0].options["B"] == "乙" and bank[0].answer == "B"   # first source's layout


def test_conflicting_answer_first_source_wins_and_is_reported():
    a = q("何者正確", ["甲", "乙", "丙", "丁"], "B", "teacher.xlsx#配銷-1")
    b = q("何者正確", ["甲", "乙", "丙", "丁"], "C", "z.pdf#9")
    bank, report = extract.merge_questions([a, b])
    assert bank[0].answer == "B"
    [c] = report.conflicts
    assert c.id == bank[0].id
    assert c.chosen == ("teacher.xlsx#配銷-1", "B", "乙")
    assert c.others == [("z.pdf#9", "C", "丙")]


def test_different_options_are_different_questions():
    bank, _ = extract.merge_questions([
        q("鍵值欄位是何種顏色", ["白色", "黃色", "紅色", "孔雀綠色"], "D", "a#1"),
        q("鍵值欄位是何種顏色", ["白色", "黃色", "紅色", "藍色"], "D", "b#1"),
    ])
    assert len(bank) == 2


def test_needs_image_if_any_source_says_so():
    bank, _ = extract.merge_questions([
        q("顏色意義為何", OPTS, "B", "a#1"),
        q("顏色意義為何（請參閱附圖作答）", OPTS, "B", "b#1", needs_image=True),
    ])
    # stems differ by the 附圖 hint, so these do not merge; each keeps its own flag
    assert [x.needs_image for x in bank] == [False, True]
    bank, _ = extract.merge_questions([
        q("顏色意義為何", OPTS, "B", "a#1"), q("顏色意義為何", OPTS, "B", "b#1", needs_image=True)])
    assert bank[0].needs_image is True


def test_overrides_fix_fields_but_keep_the_id(tmp_path):
    original = q("錯字題目", OPTS, "A", "a#1")
    path = tmp_path / "overrides.json"
    path.write_text(json.dumps({"fix": {original.id: {"stem": "正確題目", "answer": "D", "needsImage": True},
                                        "q-00000000": {"answer": "A"}},
                                "add": []}, ensure_ascii=False), encoding="utf-8")
    bank, report = extract.merge_questions([original], extract.load_overrides(path))
    assert bank[0].id == original.id
    assert (bank[0].stem, bank[0].answer, bank[0].needs_image) == ("正確題目", "D", True)
    assert report.overrides_applied == [original.id]
    assert report.overrides_unknown == ["q-00000000"]


def test_overrides_exclude_drops_a_question(tmp_path):
    keep, drop = q("留下", OPTS, "A", "a#1"), q("刪除", OPTS, "A", "a#2")
    path = tmp_path / "o.json"
    path.write_text(json.dumps({"fix": {drop.id: {"exclude": True}}}), encoding="utf-8")
    bank, _ = extract.merge_questions([keep, drop], extract.load_overrides(path))
    assert [x.stem for x in bank] == ["留下"]


def test_overrides_add_questions_that_failed_to_parse(tmp_path):
    path = tmp_path / "o.json"
    path.write_text(json.dumps({"add": [{
        "module": "共同", "chapter": None, "stem": "查詢條件不包括？",
        "options": {"A": "&", "B": "=", "C": "like", "D": "<>"}, "answer": "A",
        "sources": ["3.共同科.pdf#53"]}]}, ensure_ascii=False), encoding="utf-8")
    bank, report = extract.merge_questions([], extract.load_overrides(path))
    assert [(x.module, x.answer, x.sources) for x in bank] == [("共同", "A", ["3.共同科.pdf#53"])]
    assert report.overrides_added == [bank[0].id]


def test_near_duplicates_need_same_option_set_and_similar_stem():
    a = q("以下哪一個功能不是庫存系統的範圍？", OPTS, "D", "a#1")
    b = q("以下那一功能不是庫存系統的範圍？", list(reversed(OPTS)), "A", "b#1")      # same Q, reworded
    c = q("請問若欄位呈現孔雀綠色其意義為何", OPTS, "A", "c#1")
    d = q("請問若欄位呈現藍綠色其意義為何", OPTS, "D", "d#1")                          # different Q!
    e = q("以下哪一個功能不是庫存系統的範圍？", ["x", "y", "z", "w"], "A", "e#1")     # other options
    pairs = extract.near_duplicates([a, b, c, d, e])
    assert {(p.ids) for p in pairs} == {(a.id, b.id), (c.id, d.id)}
    ab = next(p for p in pairs if p.ids == (a.id, b.id))
    assert ab.same_answer is True     # 客戶維修品的進度追蹤 in both
    cd = next(p for p in pairs if p.ids == (c.id, d.id))
    assert cd.same_answer is False


def test_image_file_name_in_stem_needs_image():
    assert extract.needs_image("顏色意義為何(如： 609ccc7f75412.jpg )")


def test_load_overrides_missing_file_is_empty(tmp_path):
    assert extract.load_overrides(tmp_path / "nope.json") == {"fix": {}, "add": []}
