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
    for path in sorted(src.glob("*.xlsx")):
        qs, fs = parse_xlsx(path)
        per_file[path.name] = (len(qs), len(fs))
        questions += qs
        failures += fs

    write_bank(questions, args.out)
    write_report(per_file, questions, failures, args.report)
    print(f"{len(questions)} questions, {len(failures)} failures -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
