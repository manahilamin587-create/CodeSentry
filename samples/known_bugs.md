# Seeded problems (answer key)

This file is the answer key for the accuracy metrics. Every planted problem has an id,
the file, the line, the type (`bug` or `security`) and the expected severity.

Rules for using it:
- A finding is a **true positive** if it matches a row (same file, line within 1, same problem).
- A finding that matches no row is a **false positive**, unless it is a real issue we forgot
  to list. In that case add it to the "Added after review" section below and count it as true.
- A row that no tool or AI review reports is a **missed bug** (this feeds the recall number).
- Bandit rule B101 (assert) is skipped on purpose, so test files do not add noise.
- Line numbers and severities were written from the source files. Check them against a real
  scan once, and fix a row here if the file or tool is right and the key is wrong.

## Key

| ID | File | Line | Type | Severity | Problem |
|---|---|---|---|---|---|
| K01 | sample_app1/db.py | 3 | security | MEDIUM | SQL injection (string concatenation) |
| K02 | sample_app1/config.py | 1 | security | LOW | Hardcoded password |
| K03 | sample_app1/config.py | 2 | security | LOW | Hardcoded API key |
| K04 | sample_app1/utils.py | 6 | security | HIGH | Command injection via os.system |
| K05 | sample_app1/utils.py | 10 | security | HIGH | Command injection via shell=True |
| K06 | sample_app1/utils.py | 14 | security | MEDIUM | eval on user input |
| K07 | sample_app1/bugs.py | 1 | bug | LOW | Unused import json |
| K08 | sample_app1/bugs.py | 2 | bug | LOW | Unused import sys |
| K09 | sample_app1/bugs.py | 9 | bug | MEDIUM | Division by zero on an empty list |
| K10 | sample_app1/bugs.py | 13 | bug | MEDIUM | Wrong return type (str returned, int declared) |
| K11 | sample_app1/bugs.py | 17 | bug | MEDIUM | Undefined variable |
| K12 | sample_app2/app.py | 12 | security | HIGH | Weak hash (MD5) |
| K13 | sample_app2/app.py | 17 | security | MEDIUM | Unsafe yaml.load |
| K14 | sample_app2/app.py | 21 | security | HIGH | Flask debug=True and binds 0.0.0.0 |
| K15 | sample_app2/requirements.txt | 1-3 | security | MEDIUM | Vulnerable dependencies (requests, PyYAML, flask pins) |
| K16 | sample_app3/store.py | 1 | bug | LOW | Unused import hashlib |
| K17 | sample_app3/store.py | 8 | security | MEDIUM | Unsafe pickle.loads |
| K18 | sample_app3/store.py | 12 | security | LOW | random used for a session id |
| K19 | sample_app3/store.py | 16 | security | MEDIUM | Insecure tempfile.mktemp |
| K20 | sample_app3/store.py | 26 | bug | MEDIUM | Undefined name `totl` |
| K21 | sample_app4/auth.py | 1 | bug | LOW | Unused import sqlite3 |
| K22 | sample_app4/auth.py | 4 | security | LOW | Hardcoded secret key |
| K23 | sample_app4/auth.py | 8 | security | MEDIUM | SQL injection (f-string) |
| K24 | sample_app4/auth.py | 12 | bug | MEDIUM | Missing return statement |
| K25 | sample_app4/auth.py | 18 | security | HIGH | Command injection via shell=True |
| K26 | sample_app5/files.py | 2 | bug | LOW | Unused import os |
| K27 | sample_app5/files.py | 8 | security | HIGH | Weak hash (SHA-1) |
| K28 | sample_app5/files.py | 12 | security | HIGH | requests call with verify=False |
| K29 | sample_app5/files.py | 16 | bug | LOW | File opened and never closed (classic tools may miss this) |
| K30 | sample_app5/files.py | 23 | bug | MEDIUM | Returns None where str is declared |
| K31 | sample_pkg/src/inventory/stock.py | 2 | bug | LOW | Unused import os |
| K32 | sample_pkg/src/inventory/stock.py | 17 | security | LOW | Hardcoded password |
| K33 | sample_pkg/src/inventory/report.py | 2 | bug | MEDIUM | str + float type error |
| K34 | sample_secrets/keys.py | 1 | security | HIGH | Hardcoded AWS access key |
| K35 | sample_secrets/keys.py | 2 | security | MEDIUM | Hardcoded service API key |
| K36 | sample_secrets/keys.py | 3 | security | HIGH | Hardcoded private key header |
| K37 | sample_secrets/app.js | 1 | security | MEDIUM | Hardcoded API key in JavaScript |
| K38 | sample_secrets/index.html | 4 | security | MEDIUM | Hardcoded token in HTML script |
| K39 | sample_secrets/config.json | 2 | security | MEDIUM | Hardcoded API key in JSON config |
| K40 | sample_js/app.js | 2 | security | HIGH | JavaScript eval() on user input |
| K41 | sample_js/app.js | 6 | security | HIGH | Implied eval via string passed to setTimeout() |

Totals: 41 planted problems (27 security, 14 bug) in 8 sample projects.
`sample_clean` has no planted problems and must report zero findings.

## Added after review

Real problems that a scan found but that were not in the key at first. Add each one as a
row here (id, file, line, type, severity, problem) and count it as a true positive.

| ID | File | Line | Type | Severity | Problem |
|---|---|---|---|---|---|
| A01 | sample_app2/app.py | 11 | security | LOW | Password read from the URL query string (ends up in logs and history); found by AI review |

## Known false positives

Findings that look wrong on review. Write the tool, rule, file and line, and why it is wrong.
These are counted in the false-positive rate.

| Tool | Rule | File | Line | Why it is a false positive |
|---|---|---|---|---|
| bandit | B404 | sample_app1/utils.py | 2 | Import-level notice for subprocess; the real risk is already reported at the call site (B605/B602) |
| bandit | B404 | sample_app4/auth.py | 2 | Import-level notice for subprocess; the real risk is already reported at the call site (B602) |
| bandit | B403 | sample_app3/store.py | 2 | Import-level notice for pickle; the real risk is already reported at the call site (B301) |
| ai-review | UNHANDLED-EXCEPTION | sample_app1/utils.py | 14 | Speculative; the eval risk is already reported by bandit B307 |
| ai-review | TYPE-ERROR | sample_app1/utils.py | 6 | Type claim with no failing input shown |
| ai-review | TYPE-ERROR | sample_app1/bugs.py | 8 | Speculative; the real bug is the division on line 9 (K09) |
| ai-review | MISSING-KEY | sample_app3/store.py | 25 | Speculative claim about the data; the real bug is on line 26 (K20) |
| ai-review | TYPE-MISMATCH | sample_app3/store.py | 25 | Same as above |
| ai-review | UNHANDLED-EXCEPTION | sample_app5/files.py | 12 | Network errors are normal behaviour of requests |
| ai-review | HTTP-ERROR-IGNORED | sample_app5/files.py | 12 | Judgment call; no failing input shown |
| ai-review | PATH-TRAVERSAL | sample_app5/files.py | 16 | The path is not user input in this code |
| ai-review | MISSING-AUTH | sample_app2/app.py | 10 | Design remark; no authentication was planted |
| ai-review | KEY-ERROR | sample_pkg/src/inventory/stock.py | 8 | Speculative; depends on input the file does not show |
| ai-review | TYPE-ERROR | sample_pkg/src/inventory/stock.py | 8 | Same as above |
| ai-review | JSON-DECODE-ERROR | sample_pkg/src/inventory/stock.py | 13 | json.loads raising on bad input is expected behaviour |