import sys

import pytest

from app.scanners.base import run_tool


def test_exit_code_1_with_output_is_not_a_failure():
    out = run_tool([sys.executable, "-c", "import sys; print('x'); sys.exit(1)"])
    assert out.strip() == "x"


def test_usage_error_is_a_failure():
    with pytest.raises(RuntimeError, match="code 2"):
        run_tool([sys.executable, "-c", "import sys; sys.stderr.write('bad option'); sys.exit(2)"])


def test_silent_failure_with_error_text_is_a_failure():
    with pytest.raises(RuntimeError):
        run_tool([sys.executable, "-c", "import sys; sys.stderr.write('network down'); sys.exit(1)"])


def test_missing_tool():
    with pytest.raises(RuntimeError, match="not found"):
        run_tool(["definitely-not-a-tool-xyz"])