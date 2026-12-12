"""Secrets scanner tests across non-Python text files (Member 1, G1 / Scenario S25).

Expected results:
- A temp project with a fake key in .js, a fake key in .html, a clean .css file,
  and a fake key inside node_modules returns exactly 2 findings, with both keys masked
  in message and code_snippet and nothing from node_modules.
- Fake keys in .json, .yml, and .env files are detected with keys hidden.
- Oversized (> 1 MB) and non-UTF-8 files are skipped without crashing.
- Scanning samples/sample_secrets finds secrets in app.js, index.html, and config.json
  with zero raw keys exposed.
"""
from pathlib import Path

from app.scanners import secrets_scanner

SAMPLES = Path(__file__).resolve().parents[2] / "samples"


def test_scans_js_and_html_skips_clean_css_and_node_modules(tmp_path):
    js_key = "sk-js-alpha12345678"
    html_key = "tok-html-beta987654"
    nm_key = "AKIAIOSFODNN7EXAMPLE"

    (tmp_path / "app.js").write_text(f'const apiKey = "{js_key}";\n', encoding="utf-8")
    (tmp_path / "index.html").write_text(
        f'<script>window.token = "{html_key}";</script>\n', encoding="utf-8"
    )
    (tmp_path / "styles.css").write_text("body { color: #fff; }\n", encoding="utf-8")

    nm = tmp_path / "node_modules" / "pkg"
    nm.mkdir(parents=True)
    (nm / "index.js").write_text(f'const aws = "{nm_key}";\n', encoding="utf-8")

    findings = secrets_scanner.scan(tmp_path)

    assert len(findings) == 2
    assert {f.file for f in findings} == {"app.js", "index.html"}
    for f in findings:
        assert js_key not in f.message and js_key not in f.code_snippet
        assert html_key not in f.message and html_key not in f.code_snippet
        assert "****" in f.message


def test_scans_json_yml_and_env_files(tmp_path):
    json_key = "sk-json-9988776655"
    yml_key = "yml_secret_12345678"
    env_key = "env_token_87654321"

    (tmp_path / "config.json").write_text(f'{{"api_key": "{json_key}"}}\n', encoding="utf-8")
    (tmp_path / "settings.yml").write_text(f"api_secret: {yml_key}\n", encoding="utf-8")
    (tmp_path / ".env").write_text(f"API_TOKEN={env_key}\n", encoding="utf-8")

    findings = secrets_scanner.scan(tmp_path)

    assert len(findings) == 3
    assert {f.file for f in findings} == {".env", "config.json", "settings.yml"}
    for f in findings:
        for secret in (json_key, yml_key, env_key):
            assert secret not in f.message
            assert secret not in f.code_snippet


def test_skips_oversized_and_non_utf8_text_files(tmp_path):
    (tmp_path / "big.txt").write_text("x = 1\n" * 200_000, encoding="utf-8")
    (tmp_path / "bad.txt").write_bytes(b"\xff\xfe\xfdsecret = '12345678'")
    assert secrets_scanner.scan(tmp_path) == []


def test_sample_secrets_non_python_files():  # S25
    sample = SAMPLES / "sample_secrets"
    findings = secrets_scanner.scan(sample)
    by_file = {f.file for f in findings}
    assert {"app.js", "index.html", "config.json"}.issubset(by_file)
    for secret in (
        "sk-js-8f7e6d5c4b3a29182736",
        "tok-html-9182736455aabbcc",
        "sk-json-4455667788aabbcc",
    ):
        for f in findings:
            assert secret not in f.message
            assert secret not in f.code_snippet
