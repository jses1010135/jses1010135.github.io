"""Parser for the table-layout PDFs (序/章節/題目/答案A–D/標準答案).

Columns come from the header row's cell boxes. Row bands come from the 序 numbers,
which are vertically centered in every row, while other cells may be centered or
top-aligned (both happen in the real files, even within one row)."""
from pathlib import Path

import pytest

import extract
from extract import Box, Fragment

ROOT = Path(__file__).resolve().parents[2]
FS = 8.0
C = 0.36 * FS                # baseline -> visual center offset
STEP = 10.0                  # line spacing inside a cell
COLS = [("seq", 55, 70), ("chapter", 70, 100), ("stem", 100, 290), ("A", 290, 370),
        ("B", 370, 450), ("C", 450, 530), ("D", 530, 610), ("ans", 610, 640)]
X = {name: x0 + 2 for name, x0, _ in COLS}
HEADER_TOP, HEADER_BOTTOM = 520.0, 508.0


def header():
    y = (HEADER_TOP + HEADER_BOTTOM) / 2 - C
    frags = [Fragment(X["seq"], y, "序", FS), Fragment(X["chapter"], y, " 章節", FS),
             Fragment(X["stem"] + 80, y, " 題目", FS), Fragment(X["ans"], y, " 標準答案", FS)]
    for letter in "ABCD":
        frags += [Fragment(X[letter] + 20, y, " 答案", FS), Fragment(X[letter] + 36, y, letter, FS)]
    boxes = [Box(x0, HEADER_BOTTOM, x1, HEADER_TOP) for _, x0, x1 in COLS]
    return frags, boxes


class Table:
    """Builds rows top-down, each `height` tall, directly below the previous one."""

    def __init__(self):
        self.frags, self.boxes = header()
        self.top = HEADER_BOTTOM

    def row(self, height, seq, cells, align=None, chapter="第一章"):
        """cells: {col: str | [lines] | [(part, part), ...]}; align: {col: 'top'|'center'}."""
        top, bottom = self.top, self.top - height
        center = (top + bottom) / 2
        for col, value in {"seq": seq, "chapter": chapter, **cells}.items():
            lines = value if isinstance(value, list) else [value]
            if (align or {}).get(col, "center") == "top":
                first_center = top - 6
            else:
                first_center = center + STEP * (len(lines) - 1) / 2
            for i, line in enumerate(lines):
                parts = line if isinstance(line, tuple) else (line,)
                for j, part in enumerate(parts):
                    self.frags.append(Fragment(X[col] + 9 * j, first_center - i * STEP - C, part, FS))
        self.top = bottom
        return self

    def parse(self, boxes=None):
        return extract.parse_table_fragments(self.frags, self.boxes if boxes is None else boxes,
                                             "t.pdf", "配銷", page=1)


def opts(a="a", b="b", c="c", d="d"):
    return {"A": a, "B": b, "C": c, "D": d}


def test_single_line_rows():
    t = Table().row(20, "1", {"stem": "ERP的全名為何", **opts("甲", "乙", "丙", "丁"), "ans": "C"}) \
        .row(20, "2", {"stem": "第二題", **opts(), "ans": " B"}, chapter="第二章")
    qs, fails = t.parse()
    assert fails == []
    assert [(q.sources[0], q.chapter, q.stem, q.answer) for q in qs] == [
        ("t.pdf#1", "第一章", "ERP的全名為何", "C"), ("t.pdf#2", "第二章", "第二題", "B")]
    assert qs[0].options == {"A": "甲", "B": "乙", "C": "丙", "D": "丁"}


def test_centered_multiline_cells_of_different_heights():
    t = Table().row(40, "1", {
        "stem": ["在WF ERP中，資料欄位", "呈現孔雀綠色，其意義為", "何"],
        "A": ["新增狀態時，離開該欄位後", "就不可修改"], "B": "資料存檔後就不可修改",
        "C": ["資料確認後就不可修", "改"], "D": "d", "ans": "B"}) \
        .row(14, "2", {"stem": "第二題", **opts(), "ans": "A"})   # short row right below
    qs, fails = t.parse()
    assert fails == []
    q1, q2 = qs
    assert q1.stem == "在WF ERP中，資料欄位呈現孔雀綠色，其意義為何"
    assert q1.options["A"] == "新增狀態時，離開該欄位後就不可修改"
    assert q1.options["C"] == "資料確認後就不可修改"
    assert (q2.stem, q2.options["A"], q2.answer) == ("第二題", "a", "A")


def test_mixed_alignment_within_rows():
    # 1.配銷模組課堂測驗題.pdf: 序/章節 centered; stem/options/answer top-aligned in most rows,
    # but some rows center the options or the answer.
    top = {c: "top" for c in ("stem", "A", "B", "C", "D", "ans")}
    t = Table() \
        .row(32, "1", {"stem": ["要對銷貨單價進行下限管制時，要在哪項作業先", "設定單價管制"],
                       **opts("客戶商品計價資料建立作業", "品號資料建立作業"), "ans": "B"}, align=top) \
        .row(44, "2", {"stem": "品號屬性的意義何者錯誤",
                       "A": ["P:採購件，表示這個料件如", "果缺料，會向廠商購買"],
                       "B": ["M:自製件，表示這個料", "件是廠內生產出來的成", "品或半成品"],
                       "C": "c", "D": "d", "ans": "C"}, align=top) \
        .row(30, "3", {"stem": ["有一筆客戶訂單已確", "定不再出貨"], **opts("指定結案"), "ans": "A"},
             align={"stem": "top", "ans": "top"})
    qs, fails = t.parse()
    assert fails == []
    q1, q2, q3 = qs
    assert q1.stem == "要對銷貨單價進行下限管制時，要在哪項作業先設定單價管制"
    assert (q1.options["A"], q1.answer) == ("客戶商品計價資料建立作業", "B")
    assert q2.options["A"] == "P:採購件，表示這個料件如果缺料，會向廠商購買"
    assert q2.options["B"] == "M:自製件，表示這個料件是廠內生產出來的成品或半成品"
    assert (q3.stem, q3.options["A"], q3.answer) == ("有一筆客戶訂單已確定不再出貨", "指定結案", "A")


def test_ascii_words_in_separate_fragments_get_a_space():
    t = Table().row(20, "1", {"stem": "q", **opts(("Extend", "Requirement", "Plan")), "ans": "A"})
    qs, _ = t.parse()
    assert qs[0].options["A"] == "Extend Requirement Plan"


def test_text_overflowing_its_clipped_cell_stays_in_that_row():
    # 1.ERP基礎觀念及導入篇.pdf Q18: option D "…篩選條件" overflows its cell; the last
    # character is drawn (clipped, invisible) inside the next row's area.
    t = Table().row(20, "18", {"stem": "s", **opts(d=["後續可依廠別資料作", "為報表統計之篩選條"]), "ans": "C"}) \
        .row(20, "19", {"stem": "t", **opts(d="行事曆建立作業"), "ans": "B"})
    d_x0, d_x1 = COLS[6][1], COLS[6][2]
    clip = Box(d_x0, HEADER_BOTTOM - 20, d_x1, HEADER_BOTTOM)  # row 18's D cell
    t.frags = [f._replace(clip=clip) if f.text.startswith(("後續", "為報表")) else f for f in t.frags]
    t.frags.append(Fragment(X["D"], HEADER_BOTTOM - 20 - 5 - C, "件", FS, clip))  # inside row 19's band
    qs, fails = t.parse()
    assert fails == []
    assert qs[0].options["D"] == "後續可依廠別資料作為報表統計之篩選條件"
    assert qs[1].options["D"] == "行事曆建立作業"


def test_missing_header_boxes_reports_the_page():
    qs, fails = Table().row(20, "1", {"stem": "q", **opts(), "ans": "A"}).parse(boxes=[])
    assert qs == [] and len(fails) == 1 and "header" in fails[0].reason


def test_identical_image_options_mark_needs_image():
    t = Table().row(120, "45", {"stem": "需透過哪一功能鈕進行修改", **opts("鈕", "鈕", "鈕", "鈕"), "ans": "A"},
                    align={"stem": "top"})
    qs, fails = t.parse()
    assert fails == [] and qs[0].needs_image


def real(name):
    path = ROOT / name
    if not path.exists():
        pytest.skip("source pdf not present")
    qs, fails = extract.parse_pdf(path)
    return {q.sources[0].split("#")[1]: q for q in qs}, fails


def test_real_erp_basics_table():
    qs, fails = real("1.ERP基礎觀念及導入篇.pdf")
    assert fails == [] and len(qs) == 20
    assert all(q.module == "共同" for q in qs.values())
    assert qs["1"].options == {"A": "Extend Requirement Plan", "B": "Enterprise Requirement Plan",
                               "C": "Enterprise Resource Planning", "D": "Enterprise Resource Plan"}
    q3 = qs["3"]
    assert q3.options == {"A": "新增狀態時，離開該欄位後就不可修改", "B": "資料存檔後就不可修改",
                          "C": "資料確認後就不可修改", "D": "資料存檔後若有權限仍可修改"}
    assert q3.answer == "B" and q3.needs_image and q3.chapter == "第三章"
    assert qs["20"].answer == "C" and qs["20"].options["D"] == "付款條件只能建立一次"
    assert qs["18"].options["D"] == "後續可依廠別資料作為報表統計之篩選條件"  # clipped overflow
    assert qs["19"].options["D"] == "行事曆建立作業"


def test_real_distribution_classroom_table():
    qs, fails = real("1.配銷模組課堂測驗題.pdf")
    assert fails == [] and len(qs) == 50
    assert qs["2"].options["C"] == "S:託外件，表示這個料件是向國外進口的料件"
    assert qs["2"].answer == "C"
    assert qs["9"].options == {"A": "Y：自動結案", "B": "N：未結案", "C": "y：指定結案", "D": "n：未出貨"}
    assert qs["13"].options["C"] == "輸入一張虛擬的銷貨單讓訂單結案"
    assert qs["13"].options["D"] == "直接將訂單刪除"
    assert qs["13"].stem.endswith("已確定不再出貨，請問該如何處理為佳？")
    assert qs["45"].needs_image
    assert qs["47"].options["D"] == "以上皆是" and qs["47"].answer == "D"
    assert qs["50"].answer == "D" and qs["50"].chapter == "第六章"
