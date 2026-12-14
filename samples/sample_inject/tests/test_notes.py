import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from notes import add_note


def test_add_note():
    assert add_note([], "a") == ["a"]
