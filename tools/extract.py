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


_IMAGE_HINT = re.compile(r"附圖|如[：:]\s*[)）]")  # "請參閱附圖" or an empty "(如：   )" picture slot


def needs_image(stem: str) -> bool:
    return bool(_IMAGE_HINT.search(stem))


def make_id(stem: str, options: dict) -> str:
    opts = sorted(_key_text(options.get(k, "")) for k in LETTERS)
    digest = hashlib.sha1("\n".join([_key_text(stem), *opts]).encode("utf-8")).hexdigest()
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

    @property
    def id(self) -> str:
        return make_id(self.stem, self.options)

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


def parse_table(text: str, name: str, module: str) -> tuple[list[Question], list[Failure]]:
    return [], [Failure(name, "table format not supported yet")]  # Task 3


def parse_pdf(path) -> tuple[list[Question], list[Failure]]:
    path = Path(path)
    text = pdf_text(path)
    parser = parse_answer_blocks if _ANSWER.search(text) else parse_table
    return parser(text, path.name, pdf_module(path))


# ---------------------------------------------------------------- output

def write_bank(questions: list[Question], out) -> None:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps([q.to_json() for q in questions], ensure_ascii=False, indent=1)
    out.write_text(f"window.QUESTION_BANK = {payload};\n", encoding="utf-8")


def write_report(per_file: dict, questions: list[Question], failures: list[Failure], out) -> None:
    lines = ["# Extraction report", "", f"Unique questions in bank: **{len(questions)}**", "",
             "## Per-file counts", "", "| File | Parsed | Failed |", "|---|---|---|"]
    for name, (ok, bad) in per_file.items():
        lines.append(f"| {name} | {ok} | {bad} |")
    lines += ["", f"## Parse failures ({len(failures)})", ""]
    lines += [f"- `{f.source}`: {f.reason}  \n  `{f.raw[:160]}`" for f in failures] or ["None."]
    needs = [q for q in questions if q.needs_image]
    lines += ["", f"## Needs image ({len(needs)})", ""]
    lines += [f"- `{q.id}` ({', '.join(q.sources)}): {q.stem[:60]}" for q in needs] or ["None."]
    Path(out).write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- CLI

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--src", default=".", help="folder containing the source PDF/xlsx files")
    ap.add_argument("--out", default="app/data/questions.js")
    ap.add_argument("--report", default="tools/extract-report.md")
    args = ap.parse_args(argv)

    src = Path(args.src)
    questions: list[Question] = []
    failures: list[Failure] = []
    per_file: dict = {}
    # Order matters for conflict resolution (Task 4): xlsx first, then PDFs by name.
    for path in [*sorted(src.glob("*.xlsx")), *sorted(src.glob("*.pdf"))]:
        qs, fs = parse_xlsx(path) if path.suffix == ".xlsx" else parse_pdf(path)
        per_file[path.name] = (len(qs), len(fs))
        questions += qs
        failures += fs

    write_bank(questions, args.out)
    write_report(per_file, questions, failures, args.report)
    print(f"{len(questions)} questions, {len(failures)} failures -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
