"""Evaluate secrets_scanner across non-Python text file types (.js, .html, .json, .env, .yml).

Plants 6 fake keys across .js, .html, .json, .env, and .yml in a temporary directory,
runs secrets_scanner.scan, verifies detection and zero leaked raw keys, and writes
eval/secrets_files_results.csv.
"""
import csv
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.scanners import secrets_scanner  # noqa: E402

CASES = [
    ("K37", "app.js", ".js", 'const API_KEY = "sk-js-8f7e6d5c4b3a29182736";\n', "sk-js-8f7e6d5c4b3a29182736"),
    (
        "K38",
        "index.html",
        ".html",
        '<!doctype html>\n<html>\n  <body>\n    <script>const token = "tok-html-9182736455aabbcc";</script>\n  </body>\n</html>\n',
        "tok-html-9182736455aabbcc",
    ),
    ("K39", "config.json", ".json", '{\n  "api_key": "sk-json-4455667788aabbcc"\n}\n', "sk-json-4455667788aabbcc"),
    ("S_ENV", ".env", ".env", "DATABASE_PASSWORD=env-pass-987654321\n", "env-pass-987654321"),
    ("S_YML", "deploy.yml", ".yml", 'auth_token: "yml-token-112233445566"\n', "yml-token-112233445566"),
    ("S_JS2", "aws.js", ".js", 'export const AWS = "AKIAIOSFODNN7EXAMPLE";\n', "AKIAIOSFODNN7EXAMPLE"),
]


def main() -> None:
    tmp = Path(tempfile.mkdtemp(prefix="cs_secrets_files_eval_"))
    try:
        for _, filename, _, content, _ in CASES:
            (tmp / filename).write_text(content, encoding="utf-8")

        findings = secrets_scanner.scan(tmp)
        by_file = {f.file: f for f in findings}

        rows = []
        found_count = 0
        leaked_count = 0
        for case_id, filename, ext, _, secret in CASES:
            f = by_file.get(filename)
            detected = f is not None
            leaked = False
            if f is not None:
                found_count += 1
                leaked = any(secret in text for text in (f.message, f.code_snippet, f.details))
                if leaked:
                    leaked_count += 1
            rows.append(
                {
                    "case_id": case_id,
                    "file": filename,
                    "extension": ext,
                    "detected": "yes" if detected else "no",
                    "rule_id": f.rule_id if f else "",
                    "severity": f.severity.value if f else "",
                    "secret_visible_in_output": "yes" if leaked else "no",
                }
            )

        out = ROOT / "eval" / "secrets_files_results.csv"
        with out.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(
                fh,
                fieldnames=[
                    "case_id",
                    "file",
                    "extension",
                    "detected",
                    "rule_id",
                    "severity",
                    "secret_visible_in_output",
                ],
            )
            w.writeheader()
            w.writerows(rows)

        print(f"found {found_count} of {len(CASES)}, keys visible in output: {leaked_count}")
        print(f"Wrote {out}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
