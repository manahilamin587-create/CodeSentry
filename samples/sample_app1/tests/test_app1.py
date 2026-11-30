from bugs import average, greet
from db import find_user
from utils import calculate


class FakeDB:
    def __init__(self):
        self.calls = []

    def execute(self, sql, *args):
        self.calls.append((sql, args))
        return "ok"


def test_average():
    assert average([2, 4, 6]) == 4


def test_greet():
    assert greet("Ali") == "Hello Ali"


def test_find_user_runs_a_query_for_the_name():
    db = FakeDB()
    assert find_user(db, "ali") == "ok"
    assert "ali" in str(db.calls[0])


def test_calculate_plain_number():
    assert calculate("3") == 3
