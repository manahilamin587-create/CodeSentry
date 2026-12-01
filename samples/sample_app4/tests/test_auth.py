from auth import check_password, get_user


class FakeConn:
    def __init__(self):
        self.queries = []

    def execute(self, sql, *args):
        self.queries.append((sql, args))
        return self

    def fetchall(self):
        return []


def test_check_password_match():
    assert check_password("abc", "abc") is True


def test_get_user_runs_a_query_for_the_name():
    conn = FakeConn()
    assert get_user(conn, "ali") == []
    assert "ali" in str(conn.queries)
