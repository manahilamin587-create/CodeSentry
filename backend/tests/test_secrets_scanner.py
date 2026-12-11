"""Secrets scanner tests (Member 1, F1 / Scenario S18).

Expected results:
- Temp project with a fake AWS key returns 1 HIGH finding with the key masked in message and code_snippet.
- Private key headers return HIGH severity and are masked.
- Hardcoded api_key/password/token assignments and long mixed random tokens return MEDIUM severity and are masked.
- Clean files return 0 findings.
- .venv, node_modules, .git, and __pycache__ are skipped.
- only_file scans only the requested file.
- Overlapping Bandit B105 and secrets findings on the same line are deduplicated into one finding.
- Scanning samples/sample_secrets finds 3 masked secrets and its tests pass.
"""
from pathlib import Path

from app.models.finding import Severity
from app.scanners import bandit_scanner, secrets_scanner
from app.scanners.dedupe import dedupe_findings

SAMPLES = Path(__file__).resolve().parents[2] / "samples"


def test_detects_aws_key_and_hides_secret(tmp_path):  # S18
    fake_key = "AKIAIOSFODNN7EXAMPLE"
    (tmp_path / "cfg.py").write_text(f'AWS_KEY = "{fake_key}"\n', encoding="utf-8")

    findings = secrets_scanner.scan(tmp_path)

    assert len(findings) == 1
    f = findings[0]
    assert f.tool == "secrets"
    assert f.rule_id == "aws-access-key"
    assert f.severity == Severity.HIGH
    assert fake_key not in f.message
    assert fake_key not in f.code_snippet
    assert "AKIA****" in f.message
    assert "AKIA****" in f.code_snippet


def test_detects_private_key_header_as_high(tmp_path):
    header = "-----BEGIN RSA PRIVATE KEY-----"
    (tmp_path / "cert.py").write_text(f'KEY = "{header}"\n', encoding="utf-8")

    findings = secrets_scanner.scan(tmp_path)

    assert len(findings) == 1
    assert findings[0].rule_id == "private-key"
    assert findings[0].severity == Severity.HIGH
    assert header not in findings[0].message
    assert header not in findings[0].code_snippet


def test_detects_hardcoded_secret_and_generic_token_as_medium(tmp_path):
    api_val = "sk-test-1234567890"
    rand_val = "aB3dE5gH7jK9mN1pQ3rS5t"
    (tmp_path / "app.py").write_text(
        f'api_key = "{api_val}"\nvalue = "{rand_val}"\n',
        encoding="utf-8",
    )

    findings = secrets_scanner.scan(tmp_path)

    assert len(findings) == 2
    assert all(f.severity == Severity.MEDIUM for f in findings)
    assert findings[0].rule_id == "hardcoded-secret"
    assert findings[1].rule_id == "generic-secret-token"
    assert api_val not in findings[0].message and api_val not in findings[0].code_snippet
    assert rand_val not in findings[1].message and rand_val not in findings[1].code_snippet


def test_clean_file_gives_zero_findings(tmp_path):
    (tmp_path / "clean.py").write_text(
        'def greet(name: str) -> str:\n    return f"Hello {name}"\n',
        encoding="utf-8",
    )
    assert secrets_scanner.scan(tmp_path) == []


def test_skips_ignored_directories(tmp_path):
    (tmp_path / "good.py").write_text("x = 1\n", encoding="utf-8")
    for folder in (".venv", "node_modules", ".git", "__pycache__"):
        d = tmp_path / folder
        d.mkdir(parents=True)
        (d / "leak.py").write_text('AWS_KEY = "AKIAIOSFODNN7EXAMPLE"\n', encoding="utf-8")

    assert secrets_scanner.scan(tmp_path) == []


def test_only_file_scans_single_file(tmp_path):
    (tmp_path / "a.py").write_text('AWS_KEY = "AKIAIOSFODNN7EXAMPLE"\n', encoding="utf-8")
    (tmp_path / "b.py").write_text('TOKEN = "my-secret-value-1234"\n', encoding="utf-8")

    findings = secrets_scanner.scan(tmp_path, only_file="b.py")

    assert len(findings) == 1
    assert findings[0].file == "b.py"


def test_deduplicates_with_bandit_b105(tmp_path):
    (tmp_path / "auth.py").write_text('password = "admin12345"\n', encoding="utf-8")

    combined = bandit_scanner.scan(tmp_path) + secrets_scanner.scan(tmp_path)
    assert any(f.tool == "bandit" and f.rule_id == "B105" for f in combined)
    assert any(f.tool == "secrets" for f in combined)

    deduped = dedupe_findings(combined)
    assert len(deduped) == 1
    assert "Also reported by:" in deduped[0].details


def test_sample_secrets_project():  # S18
    sample = SAMPLES / "sample_secrets"
    py_findings = secrets_scanner.scan(sample, only_file="keys.py")
    assert len(py_findings) == 3

    findings = secrets_scanner.scan(sample)
    assert len(findings) == 6
    raw_secrets = [
        "AKIAIOSFODNN7EXAMPLE",
        "sk-test-9a8b7c6d5e4f3a2b1c0d",
        "-----BEGIN RSA PRIVATE KEY-----",
        "sk-js-8f7e6d5c4b3a29182736",
        "tok-html-9182736455aabbcc",
        "sk-json-4455667788aabbcc",
    ]
    for f in findings:
        for secret in raw_secrets:
            assert secret not in f.message
            assert secret not in f.code_snippet
