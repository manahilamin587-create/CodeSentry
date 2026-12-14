from app.ai.context import get_code_context_ex
from app.ai.redact import redact

KEY = "AKIAIOSFODNN7EXAMPLE"


def test_aws_key_is_hidden_and_counted():
    clean, count = redact(f'key = "{KEY}"')
    assert KEY not in clean
    assert "[REDACTED]" in clean
    assert count == 1


def test_text_without_secrets_is_unchanged():
    text = "def f(x):\n    return x + 1"
    assert redact(text) == (text, 0)


def test_private_key_block_is_hidden_and_line_count_kept():
    text = "a = 1\n-----BEGIN PRIVATE KEY-----\nabc\n-----END PRIVATE KEY-----\nb = 2"
    clean, count = redact(text)
    assert "abc" not in clean
    assert count == 1
    assert len(clean.split("\n")) == len(text.split("\n"))


def test_context_hides_secret_but_file_is_unchanged(tmp_path):
    src = f'def f():\n    key = "{KEY}"\n    return 1 / 0\n'
    (tmp_path / "a.py").write_text(src, encoding="utf-8")
    text, hidden = get_code_context_ex(tmp_path, "a.py", 3)
    assert KEY not in text
    assert hidden == 1
    assert (tmp_path / "a.py").read_text(encoding="utf-8") == src
