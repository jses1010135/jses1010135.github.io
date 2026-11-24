import json
import re
from pathlib import Path

import openpyxl
import pytest

import extract

ROOT = Path(__file__).resolve().parents[2]
REAL_XLSX = ROOT / "GP2.6-教師手冊-配銷+共同模組202301.xlsx"


def make_xlsx(tmp_path, rows, sheet="EAD-配銷模組"):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet
    ws.append(["鼎新GP 2.6 教師手冊"])
    ws.append(["序", "章節", "題目", "答案A", "答案B", "答案C", "答案D", "標準答案"])
    for r in rows:
        ws.append(r)
    path = tmp_path / "bank.xlsx"
    wb.save(path)
    return path


def test_parses_rows_after_header(tmp_path):
    path = make_xlsx(tmp_path, [
        ["1", "第三章", "  題目一？ ", "甲 ", "乙", "丙", "丁", "c"],
        ["2", "第五章", "題目二", "A1", "B1", "C1", "D1", "A"],
    ])
    questions, failures = extract.parse_xlsx(path)
    assert failures == []
    assert len(questions) == 2
    q = questions[0]
    assert q.module == "配銷"
    assert q.chapter == "第三章"
    assert q.stem == "題目一？"
    assert q.options == {"A": "甲", "B": "乙", "C": "丙", "D": "丁"}
    assert q.answer == "C"
    assert q.sources == ["bank.xlsx#配銷-1"]
    assert q.needs_image is False


def test_invalid_row_goes_to_failures_not_bank(tmp_path):
    path = make_xlsx(tmp_path, [
        ["1", "第一章", "缺選項", "A1", "", "C1", "D1", "A"],
        ["2", "第一章", "壞答案", "A1", "B1", "C1", "D1", "E"],
    ])
    questions, failures = extract.parse_xlsx(path)
    assert questions == []
    assert len(failures) == 2
    assert failures[0].source == "bank.xlsx#配銷-1"


def test_id_is_stable_and_ignores_whitespace_and_glyph_variants():
    a = extract.make_id("ERP ⼀ 題目", {"A": "x", "B": "y", "C": "z", "D": "w"})
    b = extract.make_id("ERP  一 題目 ", {"A": "x", "B": "y", "C": "z", "D": "w"})
    assert a == b
    assert re.fullmatch(r"q-[0-9a-f]{8}", a)


def test_write_bank_emits_parseable_js(tmp_path):
    q = extract.Question(module="共同", chapter=None, stem="題？",
                         options={"A": "1", "B": "2", "C": "3", "D": "4"},
                         answer="B", sources=["f.pdf#1"])
    out = tmp_path / "questions.js"
    extract.write_bank([q], out)
    text = out.read_text(encoding="utf-8")
    m = re.fullmatch(r"window\.QUESTION_BANK = (.*);\s*", text, re.S)
    assert m, text[:200]
    data = json.loads(m.group(1))
    assert data == [{
        "id": q.id, "module": "共同", "chapter": None, "stem": "題？",
        "options": {"A": "1", "B": "2", "C": "3", "D": "4"}, "answer": "B",
        "sources": ["f.pdf#1"], "needsImage": False,
    }]


def test_sequence_restart_starts_next_section_module(tmp_path):
    path = make_xlsx(tmp_path, [
        ["1", "第一章", "配銷一", "a", "b", "c", "d", "A"],
        ["2", "第一章", "配銷二", "a", "b", "c", "e", "A"],
        [1, "第一章", "共同一", "a", "b", "c", "f", "A"],
    ])
    questions, _ = extract.parse_xlsx(path)
    assert [(q.module, q.sources[0]) for q in questions] == [
        ("配銷", "bank.xlsx#配銷-1"), ("配銷", "bank.xlsx#配銷-2"), ("共同", "bank.xlsx#共同-1")]


def test_display_keeps_fullwidth_punctuation_but_folds_radicals():
    assert extract.normalize(" 下列⼀項，何者為非？\n ") == "下列一項，何者為非？"


def test_id_ignores_fullwidth_vs_halfwidth_punctuation():
    opts = {"A": "x", "B": "y", "C": "z", "D": "w"}
    assert extract.make_id("何者為非？", opts) == extract.make_id("何者為非?", opts)


@pytest.mark.parametrize("stem,expected", [
    ("請參閱附圖作答：", True),
    ("資料欄位呈現孔雀綠色 (如：      )", True),
    ("一般題目（如：銷貨單）", False),
])
def test_needs_image(stem, expected):
    assert extract.needs_image(stem) is expected


@pytest.mark.skipif(not REAL_XLSX.exists(), reason="source xlsx not present")
def test_real_teacher_handbook_yields_60_distribution_and_20_common():
    questions, failures = extract.parse_xlsx(REAL_XLSX)
    assert failures == []
    assert sum(q.module == "配銷" for q in questions) == 60
    assert sum(q.module == "共同" for q in questions) == 20
    assert all(q.chapter and q.answer in "ABCD" for q in questions)
