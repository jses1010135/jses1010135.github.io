"""Parser for PDFs whose questions end with an 'Ans：X' or '答案：X' line.

Fixtures are copied from the real pypdf output of each source file."""
from pathlib import Path

import pytest

import extract

ROOT = Path(__file__).resolve().parents[2]

ANS_ONE_PER_LINE = """<<PAGE 1>>
1 \n \n     企業電子化人才能力鑑定 \n \nERP 軟體應用-共同模組(鼎新 GP4)試題 \n
1. ERP 的全名為何？
(A)Extend Requirement Plan
(B)Enterprise Requirement Plan
(C)Enterprise Resource Planning
(D)Enterprise Resource Plan
Ans：C
2. 以下哪⼀個 ERP 模組與業務部門的職能關聯性較低？
(A)訂單管理系統
(B)銷售分析系統
(C)批次需求計劃系統
(D)應收管理系統
Ans：C
3. 在 WF ERP GP 系統中，資料欄位呈現孔雀綠色，那麼其顏色意義為
何？（請參閱附圖作答）
(A)新增狀態時，離開該欄位後就不可修改
(B)資料存檔後就不可修改
(C)資料確認後就不可修改
(D)資料存檔後若有權限仍可修改
Ans：B
<<PAGE 2>>
2 \n
"""

SUBNUMBERED = """<<PAGE 1>>
ERP 基礎觀念與導入方法
1. 1-1 請問在 WF-ERP 系統欄位要開窗應該按下列何種功能鍵？
(A) F1
(B) F2
(C) F5
(D) F8
答案：B

10. 1-10WF-ERP 提供每支程式的版號，請問要按何種按鍵？
(A) F1
(B) CTRL+V
(C) CTRL+ALT+V
(D) F5
答案：C
"""

INLINE_OPTIONS_NO_DOT = """<<PAGE 1>>
Workflow ERP GP 軟體應用師_配銷模組_鼎新電腦(GP 版)_70 題
1 客戶信用額度管制不包括下列哪一項？
(A) 報價金額 (B) 訂單金額 (C) 銷貨金額 (D) 應收帳款金額
答案：A

3 關於品號屬性描述下列何者有誤
(A) Y 件主要作用是簡化產品結構      (B) F 件是必要的選配件
(C) O 件是可有可無      (D) M 件是自製件
答案：B
"""

WRAPPED_LINE_STARTS_WITH_DIGIT = """<<PAGE 1>>
ERP 軟體應用師_共同科目_鼎新電腦(GP 版)：基礎觀念及導入方法篇
1.鼎新發展顧問輔導的標準 ERP 導入五大階段， 1 教育訓練階段 2 專案計畫階段 3 正式上線階段
4 作業流程擬定階段 5 效益評估及結案階段，以下排序何者正確
(A) 21345  (B) 21435  (C) 12435  (D) 12345
答案：B
"""

EXAM_HEADERS_BETWEEN = """<<PAGE 1>>
企 業 電 子 化 人 才 能 力 鑑 定
財團法人中華民國電腦技能基金會主辦

【第壹頁】
二、有問題請舉手發問，切勿私下交談。
<<PAGE 2>>
企 業 電 子 化 人 才 能 力 鑑 定
財團法人中華民國電腦技能基金會主辦

【第貳頁】
學科 100% （為單選題，每題 2 分，共 100 分）
1. 以下何者不是 ERP 系統被切割成不同模組的原因？
(A) 考量企業預算問題
(B) 考量企業部門需求
(C) 考量企業的產業特性
(D) 考量企業同產品線問題
Ans：D
"""


def parse(text, module="共同"):
    return extract.parse_answer_blocks(text, "f.pdf", module)


def test_one_option_per_line_with_ans_marker():
    qs, fails = parse(ANS_ONE_PER_LINE)
    assert fails == []
    assert [q.sources[0] for q in qs] == ["f.pdf#1", "f.pdf#2", "f.pdf#3"]
    assert qs[0].stem == "ERP 的全名為何？"
    assert qs[0].options["C"] == "Enterprise Resource Planning"
    assert qs[0].answer == "C"
    assert qs[1].stem == "以下哪一個 ERP 模組與業務部門的職能關聯性較低？"  # ⼀ folded
    assert qs[2].stem.endswith("顏色意義為何？（請參閱附圖作答）")  # CJK wrap joined without space
    assert qs[2].needs_image and not qs[0].needs_image
    assert qs[2].options["D"] == "資料存檔後若有權限仍可修改"  # page marker / number stripped
    assert all(q.module == "共同" and q.chapter is None for q in qs)


def test_subnumbered_stems_drop_the_section_number():
    qs, fails = parse(SUBNUMBERED)
    assert fails == []
    assert qs[0].stem == "請問在 WF-ERP 系統欄位要開窗應該按下列何種功能鍵？"
    assert qs[1].stem == "WF-ERP 提供每支程式的版號，請問要按何種按鍵？"
    assert qs[1].options == {"A": "F1", "B": "CTRL+V", "C": "CTRL+ALT+V", "D": "F5"}
    assert [q.answer for q in qs] == ["B", "C"]


def test_inline_options_and_number_without_dot():
    qs, fails = parse(INLINE_OPTIONS_NO_DOT, "配銷")
    assert fails == []
    assert qs[0].stem == "客戶信用額度管制不包括下列哪一項？"
    assert qs[0].options == {"A": "報價金額", "B": "訂單金額", "C": "銷貨金額", "D": "應收帳款金額"}
    assert qs[1].options["B"] == "F 件是必要的選配件"
    assert [q.sources[0] for q in qs] == ["f.pdf#1", "f.pdf#3"]


def test_wrapped_stem_line_starting_with_digit_stays_in_stem():
    qs, fails = parse(WRAPPED_LINE_STARTS_WITH_DIGIT)
    assert fails == []
    assert qs[0].stem.startswith("鼎新發展顧問輔導")
    assert "4 作業流程擬定階段" in qs[0].stem
    assert qs[0].options["D"] == "12345"


def test_exam_headers_are_not_part_of_stem():
    qs, fails = parse(EXAM_HEADERS_BETWEEN, "配銷")
    assert fails == []
    assert qs[0].stem == "以下何者不是 ERP 系統被切割成不同模組的原因？"


MORE_NUMBERING_VARIANTS = """<<PAGE 1>>
49. 1-49.下面有關登入 Workflow ERP 的相關敘述，何者正確？
(A) 甲
(B) 乙
(C) 丙
(D) 丁
答案：B
53. 1-53.查詢時可選擇的查詢條件不包括下列何者？
(A) &
(B) =
(C) like
(D) <>
ERP 軟體應用-財務模組(鼎新)(EAF)-110 年 - ERP 基礎觀念與導入方法∶51-100#98816
答案：A
125. 2P-1.何謂 ERP，下列何者正確？
(A) Enterprise Resource Planning
(B) Enterprise Reengineering Program
(C) Engineering Recycle Plan
(D) Enterprise Requirement Plan
答案：A
8「廠商交貨品質評等作業」是衡量統計供貨廠商的哪幾種狀況
(A) 品質&價格 (B) 交期&品質 (C) 交期&價格 (D) 以上皆非
答案：B
28ERP 系統中有針對報價或訂單進行利潤狀況分析的報表
(A) 最近進價
(B) 採購單價
(C) 移動平均成本
(D) 業務底價
答案：D
"""


def test_more_numbering_variants_and_running_header():
    qs, fails = parse(MORE_NUMBERING_VARIANTS)
    assert fails == []
    assert [q.sources[0] for q in qs] == ["f.pdf#49", "f.pdf#53", "f.pdf#125", "f.pdf#8", "f.pdf#28"]
    assert qs[0].stem == "下面有關登入 Workflow ERP 的相關敘述，何者正確？"
    assert qs[1].options["D"] == "<>"  # running page header dropped
    assert qs[2].stem == "何謂 ERP，下列何者正確？"
    assert qs[3].stem == "「廠商交貨品質評等作業」是衡量統計供貨廠商的哪幾種狀況"
    assert qs[4].stem.startswith("ERP 系統中有針對報價")


def test_question_without_answer_line_is_split_off_and_reported():
    # 3.共同科.pdf: question 53 has no 答案 line, so its block runs into question 54.
    text = ("53. 1-53.查詢條件不包括？\n(A) &\n(B) =\n(C) like\n(D) <>\n"
            "54. 1-54.十字對齊線敘述，何者錯誤？\n(A) 綠色\n(B) 不能隱藏\n(C) 右鍵\n(D) 勾選\n答案：B\n")
    qs, fails = parse(text)
    assert [(q.sources[0], q.stem, q.answer) for q in qs] == [("f.pdf#54", "十字對齊線敘述，何者錯誤？", "B")]
    assert [(f.source, f.reason) for f in fails] == [("f.pdf#53", "answer missing in source")]


def test_block_missing_an_option_is_reported():
    text = "1. 題目？\n(A) 甲\n(B) 乙\n(D) 丁\n答案：A\n2. 好題？\n(A)1\n(B)2\n(C)3\n(D)4\nAns：D\n"
    qs, fails = parse(text)
    assert [q.sources[0] for q in qs] == ["f.pdf#2"]
    assert len(fails) == 1 and fails[0].source == "f.pdf#1"


PDF_ANSWER_COUNTS = {
    "2.共同模組-鼎新GP4(範例試題).pdf": ("共同", 20),
    "2.鼎新ERP軟體應用-配銷模組(鼎新GP4).pdf": ("配銷", 50),
    "3.ERP軟體應用-配銷模組(鼎新).pdf": ("配銷", 50),
    "3.共同科.pdf": ("共同", 144),  # 143 答案 lines; question 53 has none
    "4.共同科(GP).pdf": ("共同", 49),
    "4.配銷模組 (1).pdf": ("配銷", 70),
    "5.配銷模組.pdf": ("配銷", 100),
}


@pytest.mark.parametrize("name", PDF_ANSWER_COUNTS)
def test_real_pdf_parses_every_answer_marker(name):
    path = ROOT / name
    if not path.exists():
        pytest.skip("source pdf not present")
    module, expected = PDF_ANSWER_COUNTS[name]
    qs, fails = extract.parse_pdf(path)
    assert len(qs) + len(fails) == expected
    assert all(q.module == module for q in qs)
    # every failure is visible; none silently lost
    assert all(f.source.startswith(name + "#") for f in fails)
