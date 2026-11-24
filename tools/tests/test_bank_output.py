"""Guards on the generated app/data/questions.js (what the app actually loads)."""
import json
import re
from pathlib import Path

import pytest

import extract

BANK = Path(__file__).resolve().parents[2] / "app" / "data" / "questions.js"


@pytest.fixture(scope="module")
def bank():
    if not BANK.exists():
        pytest.skip("bank not generated yet")
    m = re.fullmatch(r"window\.QUESTION_BANK = (.*);\s*", BANK.read_text(encoding="utf-8"), re.S)
    assert m, "questions.js must be a single window.QUESTION_BANK assignment"
    return json.loads(m.group(1))


def test_every_question_is_complete(bank):
    for q in bank:
        assert set(q) == {"id", "module", "chapter", "stem", "options", "answer", "sources", "needsImage"}, q["id"]
        assert q["module"] in ("配銷", "共同"), q["id"]
        assert q["stem"].strip(), q["id"]
        assert list(q["options"]) == ["A", "B", "C", "D"], q["id"]
        assert all(v.strip() for v in q["options"].values()), q["id"]
        assert q["answer"] in "ABCD" and len(q["answer"]) == 1, q["id"]
        assert q["sources"], q["id"]
        assert isinstance(q["needsImage"], bool), q["id"]


def test_ids_are_unique_and_well_formed(bank):
    ids = [q["id"] for q in bank]
    assert len(ids) == len(set(ids))
    assert all(re.fullmatch(r"q-[0-9a-f]{8}", i) for i in ids)


def test_no_two_questions_share_normalized_stem_and_options(bank):
    keys = [extract.make_id(q["stem"], q["options"]) for q in bank]
    assert len(keys) == len(set(keys))


def test_bank_size_meets_spec(bank):
    assert len(bank) >= 350
    assert sum(not q["needsImage"] for q in bank) >= 350
