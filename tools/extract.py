"""Build the ERPtestSYS question bank from the source PDF/xlsx files.

Usage:
    python tools/extract.py --src . --out app/data/questions.js --report tools/extract-report.md
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple

LETTERS = ("A", "B", "C", "D")
MODULES = ("配銷", "共同")


_RADICALS = re.compile(r"[⺀-⿟]")  # CJK/Kangxi radicals that PDFs emit instead of 一, 二 …


def normalize(text) -> str:
    """Display form: fold radical glyphs (⼀ → 一), collapse whitespace, trim.

    Full-width punctuation (，？：) is kept as written in the source."""
    if text is None:
        return ""
    text = _RADICALS.sub(lambda m: unicodedata.normalize("NFKC", m.group()), str(text))
    return re.sub(r"\s+", " ", text).strip()


def _key_text(text: str) -> str:
    # Identity/dedupe form: full NFKC (，→, ？→?) and no whitespace at all.
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", normalize(text)))


# "請參閱附圖", an empty "(如：   )" picture slot, or a picture's file name left in the text
_IMAGE_HINT = re.compile(r"附圖|如[：:]\s*[)）]|\.(?:jpe?g|png|gif|bmp)\b", re.I)


def needs_image(stem: str) -> bool:
    return bool(_IMAGE_HINT.search(stem))


def _stem_key(stem: str) -> str:
    # Stems also ignore punctuation (何者為非？ = 何者為非). Options keep it: %like ≠ like%.
    return "".join(ch for ch in _key_text(stem) if not unicodedata.category(ch).startswith("P"))


def make_id(stem: str, options: dict) -> str:
    """Identity of a question: its stem and its set of options (order-independent)."""
    opts = sorted(_key_text(options.get(k, "")) for k in LETTERS)
    digest = hashlib.sha1("\n".join([_stem_key(stem), *opts]).encode("utf-8")).hexdigest()
    return f"q-{digest[:8]}"


@dataclass
class Question:
    module: str
    chapter: str | None
    stem: str
    options: dict
    answer: str
    sources: list = field(default_factory=list)
    needs_image: bool = False
    fixed_id: str | None = None   # set by overrides, so a corrected question keeps its id

    @property
    def id(self) -> str:
        return self.fixed_id or make_id(self.stem, self.options)

    def answer_key(self) -> str:
        """The correct option's text, comparable across sources with reordered options."""
        return _key_text(self.options.get(self.answer, ""))

    def to_json(self) -> dict:
        return {
            "id": self.id, "module": self.module, "chapter": self.chapter,
            "stem": self.stem, "options": {k: self.options[k] for k in LETTERS},
            "answer": self.answer, "sources": list(self.sources),
            "needsImage": self.needs_image,
        }


@dataclass
class Failure:
    source: str
    reason: str
    raw: str = ""


def validate(q: Question) -> list[str]:
    errors = []
    if q.module not in MODULES:
        errors.append(f"unknown module {q.module!r}")
    if not q.stem:
        errors.append("empty stem")
    missing = [k for k in LETTERS if not q.options.get(k)]
    if missing:
        errors.append(f"missing options {''.join(missing)}")
    if q.answer not in LETTERS:
        errors.append(f"answer {q.answer!r} not in A-D")
    return errors


def module_from_name(name: str) -> str | None:
    for m in MODULES:
        if m in name:
            return m
    return None


def _accept(q: Question, raw: str, questions: list, failures: list) -> None:
    errors = validate(q)
    if errors:
        failures.append(Failure(q.sources[0], "; ".join(errors), raw))
    else:
        questions.append(q)


# ---------------------------------------------------------------- xlsx

# The teacher handbook sheet holds consecutive sections whose 序 restarts at 1.
# Each section's module is listed here in order; unlisted sheets use the sheet name.
XLSX_SECTION_MODULES = {"EAD-配銷模組": ["配銷", "共同"]}


def parse_xlsx(path) -> tuple[list[Question], list[Failure]]:
    import openpyxl

    path = Path(path)
    questions: list[Question] = []
    failures: list[Failure] = []
    # data_only: the 序 column uses formulas (=A65+1) after row 65; read cached values.
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        for ws in wb.worksheets:
            sections = XLSX_SECTION_MODULES.get(ws.title) or [module_from_name(ws.title) or ""]
            section, last_seq, in_table = 0, 0, False
            for row in ws.iter_rows(values_only=True):
                cells = [normalize(c) for c in (list(row) + [None] * 8)[:8]]
                if not in_table:
                    in_table = cells[0] == "序" and cells[2] == "題目"
                    continue
                if not cells[0].isdigit():
                    continue
                seq = int(cells[0])
                if seq <= last_seq:
                    section += 1
                last_seq = seq
                module = sections[section] if section < len(sections) else ""
                _, chapter, stem, a, b, c, d, ans = cells
                q = Question(
                    module=module, chapter=chapter or None, stem=stem,
                    options={"A": a, "B": b, "C": c, "D": d}, answer=ans.upper(),
                    sources=[f"{path.name}#{module or '?'}-{seq}"], needs_image=needs_image(stem),
                )
                _accept(q, " | ".join(cells), questions, failures)
    finally:
        wb.close()
    return questions, failures


# ---------------------------------------------------------------- PDF text

# Files whose name does not say which module they belong to.
PDF_MODULE_OVERRIDES = {"1.ERP基礎觀念及導入篇.pdf": "共同"}

_JUNK_LINE = re.compile(
    r"^(?:<<PAGE \d+>>|\d{1,3}|【.*頁】|企\s*業\s*電\s*子\s*化.*|財團法人.*|學科\s*100%.*"
    r"|.*#\d{5,})$")  # last: running header "ERP 軟體應用-…∶51-100#98816"


def clean_lines(text: str) -> list[str]:
    """Strip page markers, bare page numbers and exam-paper headers."""
    lines = (normalize(line) for line in text.splitlines())
    return [line for line in lines if line and not _JUNK_LINE.match(line)]


def join_lines(lines) -> str:
    """Join wrapped lines; no space between two CJK characters (為\\n何 → 為何)."""
    out = ""
    for line in (normalize(l) for l in lines):
        if not line:
            continue
        if out and not (ord(out[-1]) > 0x2E7F and ord(line[0]) > 0x2E7F):
            out += " "
        out += line
    return normalize(out)


def pdf_text(path) -> str:
    import pypdf

    reader = pypdf.PdfReader(str(path))
    return "\n".join(f"<<PAGE {i + 1}>>\n{p.extract_text() or ''}" for i, p in enumerate(reader.pages))


def pdf_module(path) -> str:
    name = Path(path).name
    return PDF_MODULE_OVERRIDES.get(name) or module_from_name(name) or ""


# ---------------------------------------------------------------- PDF: "Ans：X" / "答案：X" blocks

_ANSWER = re.compile(r"(?:Ans|ANS|答案)\s*[：:]\s*([A-Da-d])\b")
# "12. stem", "12.stem", "12 stem", "8「stem", "28ERP…", "7. 1-7 stem", "49. 1-49.stem",
# "125. 2P-1.stem", "10. 1-10WF-ERP…". The first match in a block wins, because wrapped
# stem lines may also begin with a digit ("4 作業流程擬定階段").
_QNUM = re.compile(
    r"^(\d{1,3})(?:\s*[.．、])?\s*(?:\d{1,2}P?-\d{1,3}\s*[.．]?\s*)?(?=[^\d\s.．、])", re.M)


def _option_marker(letter: str) -> re.Pattern:
    return re.compile(rf"[（(]\s*{letter}\s*[)）]")


def split_options(body: str):
    """Return (stem_text, {A..D: text}) or None if any marker A–D is missing or out of order."""
    spans, pos = [], 0
    for letter in LETTERS:
        m = _option_marker(letter).search(body, pos)
        if not m:
            return None
        spans.append(m)
        pos = m.end()
    stem = body[:spans[0].start()]
    options = {}
    for i, letter in enumerate(LETTERS):
        end = spans[i + 1].start() if i < 3 else len(body)
        options[letter] = join_lines(body[spans[i].end():end].splitlines())
    return join_lines(stem.splitlines()), options


def _next_question(block: str, qnum: re.Match):
    """The following question (number + 1) inside the same block, after this one's (D) option."""
    d = _option_marker("D").search(block, qnum.end())
    if not d:
        return None
    for m in _QNUM.finditer(block, d.end()):
        if int(m.group(1)) == int(qnum.group(1)) + 1:
            return m
    return None


def parse_answer_blocks(text: str, name: str, module: str) -> tuple[list[Question], list[Failure]]:
    questions: list[Question] = []
    failures: list[Failure] = []
    body_text = "\n".join(clean_lines(text))
    pos, prev_num = 0, "0"
    for ans in _ANSWER.finditer(body_text):
        block = body_text[pos:ans.start()]
        pos = ans.end()
        qnum = _QNUM.search(block)
        if not qnum:
            failures.append(Failure(f"{name}#after-{prev_num}", "no question number", block.strip()))
            continue
        # A source question that lacks its answer line runs into the next one: split it off.
        while (nxt := _next_question(block, qnum)) is not None:
            failures.append(Failure(f"{name}#{qnum.group(1)}", "answer missing in source",
                                    block[qnum.start():nxt.start()].strip()))
            qnum = nxt
        prev_num = qnum.group(1)
        source = f"{name}#{prev_num}"
        parts = split_options(block[qnum.end():])
        if parts is None:
            failures.append(Failure(source, "options A-D not found", block.strip()))
            continue
        stem, options = parts
        q = Question(module=module, chapter=None, stem=stem, options=options,
                     answer=ans.group(1).upper(), sources=[source], needs_image=needs_image(stem))
        _accept(q, block.strip(), questions, failures)
    return questions, failures


# ---------------------------------------------------------------- PDF: table layout
#
# Two source files are Word tables printed to PDF. Plain text extraction merges the
# cells of a row, and option text itself contains spaces and wraps, so cells are
# rebuilt from coordinates instead:
#   * columns: the header row's 8 cell boxes (clip rectangles drawn for every header cell);
#   * rows:    the 序 number is vertically centered in every row and rows are contiguous,
#              so starting from the header's bottom edge, each row's bottom edge is
#              2 * (its 序 center) - (its top edge). Other cells may be centered or
#              top-aligned, even within one row, which is why they are not used.
#   Clip boxes drawn for some body cells are exact edges; computed edges snap to them.

class Box(NamedTuple):
    x0: float
    y0: float         # bottom
    x1: float
    y1: float         # top


class Fragment(NamedTuple):
    x: float
    y: float          # baseline, PDF space: larger y is higher on the page
    text: str
    size: float
    clip: Box | None = None   # cell-sized clip rectangle the text was drawn under


TABLE_COLUMNS = ("seq", "chapter", "stem", "A", "B", "C", "D", "ans")
_MIN_MARGIN = 1.0   # a text line's visual center must sit this far inside its row band
_SNAP = 1.5         # snap a computed row edge to a clip-box edge this close


def page_fragments(page) -> list[Fragment]:
    """Text runs with position, size and the cell-sized clip rectangle in force.

    Word clips a cell whose text overflows; the overflow is invisible on paper but
    still extracted, so it must be attributed to the clipped cell, not to where it lies."""
    width, height = float(page.mediabox.width), float(page.mediabox.height)
    frags: list[Fragment] = []
    state = {"clip": None, "rect": None, "stack": []}

    def before(op, args, cm, _tm):
        if op == b"q":
            state["stack"].append(state["clip"])
        elif op == b"Q" and state["stack"]:
            state["clip"] = state["stack"].pop()
        elif op == b"re":
            state["rect"] = _transform_rect([float(v) for v in args], cm)
        elif op in (b"W", b"W*") and state["rect"] is not None:
            box = state["rect"]
            if box.x1 - box.x0 < width / 2 and box.y1 - box.y0 < height / 2:
                state["clip"] = box  # page- and table-sized clips say nothing about cells

    def visit(text, cm, tm, _font, size):
        if text.strip():
            x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
            y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
            frags.append(Fragment(x, y, text, abs(size * tm[0] * cm[0]) or size, state["clip"]))

    page.extract_text(visitor_operand_before=before, visitor_text=visit)
    return frags


def _transform_rect(rect, m) -> Box:
    x, y, w, h = rect
    pts = [(px * m[0] + py * m[2] + m[4], px * m[1] + py * m[3] + m[5]) for px, py in ((x, y), (x + w, y + h))]
    x0, x1 = sorted(p[0] for p in pts)
    y0, y1 = sorted(p[1] for p in pts)
    return Box(round(x0, 2), round(y0, 2), round(x1, 2), round(y1, 2))


def _mul(a, b):
    """Compose 2D affine matrices [a b c d e f] (PDF convention: a then b)."""
    return [a[0] * b[0] + a[1] * b[2], a[0] * b[1] + a[1] * b[3],
            a[2] * b[0] + a[3] * b[2], a[2] * b[1] + a[3] * b[3],
            a[4] * b[0] + a[5] * b[2] + b[4], a[4] * b[1] + a[5] * b[3] + b[5]]


def page_boxes(reader, page) -> list[Box]:
    """Rectangles (the PDF "re" operator) in page space, excluding page- and table-sized ones."""
    from pypdf.generic import ContentStream

    width, height = float(page.mediabox.width), float(page.mediabox.height)
    ctm, stack, boxes = [1, 0, 0, 1, 0, 0], [], set()
    for operands, op in ContentStream(page.get_contents(), reader).operations:
        if op == b"q":
            stack.append(ctm)
        elif op == b"Q" and stack:
            ctm = stack.pop()
        elif op == b"cm":
            ctm = _mul([float(v) for v in operands], ctm)
        elif op == b"re":
            b = _transform_rect([float(v) for v in operands], ctm)
            if 3 < b.x1 - b.x0 < width / 2 and 3 < b.y1 - b.y0 < height / 2:
                boxes.add(b)
    return sorted(boxes)


def _join_fragments(frags: list[Fragment]) -> str:
    out = ""
    for f in sorted(frags, key=lambda f: f.x):
        t = f.text.strip()
        if out and t and out[-1].isascii() and out[-1].isalnum() and t[0].isascii() and t[0].isalnum():
            out += " "  # separate text runs of Latin words: "Extend" "Requirement"
        out += t
    return out


def _cell_text(frags: list[Fragment]) -> str:
    """Group a cell's fragments into lines (top-down) and join them."""
    lines: list[list[Fragment]] = []
    for f in sorted(frags, key=lambda f: -f.y):
        if lines and abs(lines[-1][0].y - f.y) < 1.5:
            lines[-1].append(f)
        else:
            lines.append([f])
    return join_lines(_join_fragments(ln) for ln in lines)


def _header_columns(header_boxes: list[Box]) -> list[Box] | None:
    """One box per column, left to right (clip and fill rects may duplicate a cell)."""
    columns: list[Box] = []
    for b in sorted(header_boxes, key=lambda b: b.x0):
        if columns and abs(columns[-1].x0 - b.x0) < 1.5:
            continue
        columns.append(b)
    return columns if len(columns) == len(TABLE_COLUMNS) else None


def parse_table_fragments(frags: list[Fragment], boxes: list[Box], name: str, module: str, page: int):
    page_src = f"{name}#p{page}"
    seq_marks = [f for f in frags if f.text.strip() == "序"]
    if not seq_marks:
        return [], [Failure(page_src, "table header not found")]
    header = max(seq_marks, key=lambda f: f.y)
    columns = _header_columns([b for b in boxes if b.y0 < header.y < b.y1])
    if columns is None:
        return [], [Failure(page_src, "table header boxes not found")]
    head_top, head_bottom = max(b.y1 for b in columns), min(b.y0 for b in columns)
    center_ratio = ((head_top + head_bottom) / 2 - header.y) / header.size  # baseline -> center

    def center(f: Fragment) -> float:
        return f.y + center_ratio * f.size

    def column_of(f: Fragment) -> str | None:
        for col, b in zip(TABLE_COLUMNS, columns):
            if b.x0 - 1 <= f.x < b.x1:
                return col
        return None

    body = [f for f in frags if center(f) < head_bottom]
    seqs = sorted((f for f in body if column_of(f) == "seq" and f.text.strip().isdigit()),
                  key=lambda f: -f.y)
    edges = sorted({e for b in boxes if b.y1 <= head_bottom + 0.5 for e in (b.y0, b.y1)})
    bounds = [head_bottom]
    for s in seqs:
        edge = 2 * center(s) - bounds[-1]
        near = [e for e in edges if abs(e - edge) <= _SNAP]
        bounds.append(min(near, key=lambda e: abs(e - edge)) if near else edge)

    rows = [{c: [] for c in TABLE_COLUMNS} for _ in seqs]
    close = [False] * len(seqs)
    for f in body:
        col = column_of(f)
        # Text under a cell clip belongs to that cell, even where it overflows below it.
        yc = (f.clip.y0 + f.clip.y1) / 2 if f.clip and f.clip.y1 <= head_bottom + 0.5 else center(f)
        if col is None or yc <= bounds[-1]:
            continue  # outside the table, e.g. a page footer
        k = next(i for i in range(len(seqs)) if bounds[i + 1] < yc)
        rows[k][col].append(f)
        if min(bounds[k] - yc, yc - bounds[k + 1]) < _MIN_MARGIN:
            close[k] = True

    questions: list[Question] = []
    failures: list[Failure] = []
    for k, s in enumerate(seqs):
        text = {c: _cell_text(rows[k][c]) for c in TABLE_COLUMNS}
        source = f"{name}#{s.text.strip()}"
        raw = " | ".join(text[c] for c in TABLE_COLUMNS)
        if close[k]:
            failures.append(Failure(source, "text too close to a row edge", raw))
            continue
        options = {letter: text[letter] for letter in LETTERS}
        q = Question(module=module, chapter=text["chapter"] or None, stem=text["stem"],
                     options=options, answer=text["ans"].upper(), sources=[source],
                     needs_image=needs_image(text["stem"]) or len(set(options.values())) == 1)
        _accept(q, raw, questions, failures)
    return questions, failures


def parse_table_pdf(path) -> tuple[list[Question], list[Failure]]:
    import pypdf

    path = Path(path)
    reader = pypdf.PdfReader(str(path))
    questions, failures = [], []
    for i, page in enumerate(reader.pages, start=1):
        qs, fs = parse_table_fragments(page_fragments(page), page_boxes(reader, page),
                                       path.name, pdf_module(path), i)
        questions += qs
        failures += fs
    return questions, failures


def parse_pdf(path) -> tuple[list[Question], list[Failure]]:
    path = Path(path)
    text = pdf_text(path)
    if _ANSWER.search(text):
        return parse_answer_blocks(text, path.name, pdf_module(path))
    return parse_table_pdf(path)


# ---------------------------------------------------------------- merge, conflicts, overrides

@dataclass
class Conflict:
    id: str
    chosen: tuple            # (source, letter, option text) that was kept
    others: list             # [(source, letter, option text)] that disagreed


@dataclass
class MergeReport:
    duplicates: dict = field(default_factory=dict)        # id -> sources, for ids seen 2+ times
    conflicts: list = field(default_factory=list)
    overrides_applied: list = field(default_factory=list)
    overrides_unknown: list = field(default_factory=list)
    overrides_added: list = field(default_factory=list)


_FIX_FIELDS = {"module": "module", "chapter": "chapter", "stem": "stem", "options": "options",
               "answer": "answer", "needsImage": "needs_image"}


def load_overrides(path) -> dict:
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return {"fix": data.get("fix", {}), "add": data.get("add", [])}


def _from_override(entry: dict) -> Question:
    return Question(module=entry["module"], chapter=entry.get("chapter"), stem=normalize(entry["stem"]),
                    options={k: normalize(entry["options"][k]) for k in LETTERS},
                    answer=entry["answer"].upper(), sources=list(entry.get("sources", ["overrides.json"])),
                    needs_image=entry.get("needsImage", needs_image(entry["stem"])))


def merge_questions(questions: list[Question], overrides: dict | None = None):
    """De-duplicate by id. Sources are expected in priority order (teacher handbook first):
    the first occurrence supplies text, option order and answer; later ones add sources."""
    overrides = overrides or {"fix": {}, "add": []}
    report = MergeReport()
    added = [_from_override(e) for e in overrides["add"]]
    merged: dict[str, Question] = {}
    disagree: dict[str, list] = {}
    for item in [*questions, *added]:
        qid = item.id
        if qid not in merged:
            merged[qid] = Question(**{**item.__dict__, "sources": list(item.sources)})
            continue
        keep = merged[qid]
        keep.sources += [s for s in item.sources if s not in keep.sources]
        keep.chapter = keep.chapter or item.chapter
        keep.needs_image = keep.needs_image or item.needs_image
        if item.answer_key() != keep.answer_key():
            disagree.setdefault(qid, []).append(
                (item.sources[0], item.answer, item.options.get(item.answer, "")))
    report.overrides_added = [x.id for x in added]

    for qid, others in disagree.items():
        keep = merged[qid]
        report.conflicts.append(Conflict(qid, (keep.sources[0], keep.answer, keep.options[keep.answer]), others))
    report.duplicates = {qid: q.sources for qid, q in merged.items() if len(q.sources) > 1}

    for qid, fix in overrides["fix"].items():
        if qid not in merged:
            report.overrides_unknown.append(qid)
            continue
        if fix.get("exclude"):
            del merged[qid]
        else:
            target = merged[qid]
            for key, attr in _FIX_FIELDS.items():
                if key in fix:
                    setattr(target, attr, fix[key])
            target.fixed_id = qid
            errors = validate(target)
            if errors:
                raise ValueError(f"override for {qid} is invalid: {'; '.join(errors)}")
        report.overrides_applied.append(qid)
    return list(merged.values()), report


class NearDuplicate(NamedTuple):
    ids: tuple
    ratio: float
    same_answer: bool


def near_duplicates(bank: list[Question], min_ratio: float = 0.85) -> list[NearDuplicate]:
    """Pairs with the same option set and very similar stems, for a human to review.
    Not merged automatically: '孔雀綠色' vs '藍綠色' share options but are different questions."""
    from difflib import SequenceMatcher

    groups: dict[tuple, list[Question]] = {}
    for q in bank:
        groups.setdefault((q.module, tuple(sorted(_key_text(v) for v in q.options.values()))), []).append(q)
    pairs = []
    for members in groups.values():
        for i, a in enumerate(members):
            for b in members[i + 1:]:
                ratio = SequenceMatcher(None, _stem_key(a.stem), _stem_key(b.stem)).ratio()
                if ratio >= min_ratio:
                    pairs.append(NearDuplicate((a.id, b.id), round(ratio, 2), a.answer_key() == b.answer_key()))
    return pairs


# ---------------------------------------------------------------- output

def write_bank(questions: list[Question], out) -> None:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps([q.to_json() for q in questions], ensure_ascii=False, indent=1)
    out.write_text(f"window.QUESTION_BANK = {payload};\n", encoding="utf-8")


def write_report(per_file: dict, bank: list[Question], failures: list[Failure],
                 merge: MergeReport, out) -> None:
    by_id = {q.id: q for q in bank}
    parsed = sum(ok for ok, _ in per_file.values())
    count = {m: sum(q.module == m for q in bank) for m in MODULES}
    needs = [q for q in bank if q.needs_image]
    lines = [
        "# Extraction report", "",
        "Generated by `tools/extract.py`. Do not edit by hand.", "",
        f"- Parsed from sources: **{parsed}**",
        f"- Unique questions in bank: **{len(bank)}** "
        f"({', '.join(f'{m} {n}' for m, n in count.items())}); "
        f"practicable (no image needed): **{len(bank) - len(needs)}**",
        f"- Parse failures: **{len(failures)}** · answer conflicts: **{len(merge.conflicts)}** · "
        f"questions in 2+ sources: **{len(merge.duplicates)}**", "",
        "## Per-file counts", "", "| File | Parsed | Failed |", "|---|---|---|"]
    lines += [f"| {name} | {ok} | {bad} |" for name, (ok, bad) in per_file.items()]

    lines += ["", f"## Parse failures ({len(failures)})", "",
              "Not in the bank. Fix by adding the question under `add` in `tools/overrides.json`.", ""]
    lines += [f"- `{f.source}`: {f.reason}  \n  `{f.raw[:200]}`" for f in failures] or ["None."]

    lines += ["", f"## Answer conflicts ({len(merge.conflicts)})", "",
              "Sources disagree. The first source (teacher handbook first, then PDFs by name) was used. "
              "Informational: these questions stay in practice.", ""]
    for c in merge.conflicts:
        q = by_id.get(c.id)
        lines.append(f"- `{c.id}` {q.stem[:50] if q else ''}  \n"
                     f"  used **{c.chosen[1]}** {c.chosen[2]} ({c.chosen[0]}); "
                     + "; ".join(f"{s} says **{l}** {t}" for s, l, t in c.others))
    if not merge.conflicts:
        lines.append("None.")

    lines += ["", f"## Needs image ({len(needs)})", "", "Left out of practice by default.", ""]
    lines += [f"- `{q.id}` ({', '.join(q.sources)}): {q.stem[:60]}" for q in needs] or ["None."]

    lines += ["", "## Overrides", "",
              f"- applied: {', '.join(f'`{i}`' for i in merge.overrides_applied) or 'none'}",
              f"- added: {', '.join(f'`{i}`' for i in merge.overrides_added) or 'none'}",
              f"- **unknown ids (check overrides.json)**: "
              f"{', '.join(f'`{i}`' for i in merge.overrides_unknown) or 'none'}"]

    near = near_duplicates(bank)
    lines += ["", f"## Possible duplicates — review ({len(near)})", "",
              "Same options, almost the same stem. Not merged automatically. To drop one, add "
              '`"<id>": {"exclude": true}` under `fix` in `tools/overrides.json`. '
              "⚠ marks pairs whose answers differ: likely different questions.", ""]
    for p in near:
        a, b = by_id[p.ids[0]], by_id[p.ids[1]]
        lines.append(f"- {'' if p.same_answer else '⚠ '}`{a.id}` {a.stem[:40]} **{a.answer}** "
                     f"↔ `{b.id}` {b.stem[:40]} **{b.answer}** ({p.ratio})")
    if not near:
        lines.append("None.")

    lines += ["", f"## Duplicates merged ({len(merge.duplicates)})", ""]
    lines += [f"- `{i}`: {', '.join(srcs)}" for i, srcs in merge.duplicates.items()] or ["None."]
    Path(out).write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- CLI

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--src", default=".", help="folder containing the source PDF/xlsx files")
    ap.add_argument("--out", default="app/data/questions.js")
    ap.add_argument("--report", default="tools/extract-report.md")
    ap.add_argument("--overrides", default="tools/overrides.json")
    args = ap.parse_args(argv)

    src = Path(args.src)
    questions: list[Question] = []
    failures: list[Failure] = []
    per_file: dict = {}
    # Order is priority for conflicts: teacher handbook (xlsx) first, then PDFs by name.
    for path in [*sorted(src.glob("*.xlsx")), *sorted(src.glob("*.pdf"))]:
        qs, fs = parse_xlsx(path) if path.suffix == ".xlsx" else parse_pdf(path)
        per_file[path.name] = (len(qs), len(fs))
        questions += qs
        failures += fs

    bank, merge = merge_questions(questions, load_overrides(args.overrides))
    write_bank(bank, args.out)
    write_report(per_file, bank, failures, merge, args.report)
    print(f"{len(questions)} parsed -> {len(bank)} unique, {len(failures)} failures, "
          f"{len(merge.conflicts)} conflicts -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
