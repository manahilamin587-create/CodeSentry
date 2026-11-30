from app.runner.test_runner import run_tests


def make_project(tmp_path, test_body):
    (tmp_path / "test_sample.py").write_text(test_body)
    return str(tmp_path)


def test_passing_project(tmp_path):
    result = run_tests(make_project(tmp_path, "def test_ok():\n    assert 1 + 1 == 2\n"))
    assert result.status == "passed"
    assert result.passed == 1


def test_failing_project(tmp_path):
    result = run_tests(make_project(tmp_path, "def test_bad():\n    assert 1 == 2\n"))
    assert result.status == "failed"
    assert result.failed == 1


def test_project_without_tests(tmp_path):
    (tmp_path / "app.py").write_text("x = 1\n")
    result = run_tests(str(tmp_path))
    assert result.status == "no_tests"


def test_missing_folder():
    result = run_tests("C:/this/folder/does/not/exist")
    assert result.status == "error"