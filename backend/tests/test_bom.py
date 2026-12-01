import hashlib

import pytest

from app import db, main
from app.ai.fixer import Proposal

ORIGINAL = "def add(a, b):\n    return a + b\n"
TESTS = "from calc import add\n\n\ndef test_add():\n    assert add(2, 3) == 5\n"


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    db.init_db()


def test_fix_on_a_file_with_a_byte_order_mark(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "calc.py").write_bytes(b"\xef\xbb\xbf" + ORIGINAL.encode("utf-8"))
    (project / "test_calc.py").write_text(TESTS, encoding="utf-8")
    text = (project / "calc.py").read_text(encoding="utf-8")
    proposal = Proposal(
        finding_id="bom-1",
        file="calc.py",
        start_line=2,
        end_line=2,
        note="test",
        original_block="    return a + b",
        fixed_block="    result = a + b\n    return result",
        diff="--- a/calc.py\n+++ b/calc.py\n",
        file_sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
    )
    pid = db.save_proposal(str(project), "{}", proposal.model_dump_json())

    result = main.approve(pid)

    assert result.status == "applied"
    data = (project / "calc.py").read_bytes()
    assert data.startswith(b"\xef\xbb\xbf")
    assert b"result = a + b" in data