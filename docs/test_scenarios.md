# Test scenarios (Taskbook 3)

All earlier scenarios (S1 to S24 from Taskbooks 1 and 2) must still pass.

| # | Owner | What you do | Expected result | Status | Date |
|---|---|---|---|---|---|
| S25 | Member 1 | Scan `samples/sample_secrets/` with a fake key in a `.js` file and an `.html` file | Both are found as secrets; the key never appears in the message or snippet | Pass (`test_secrets_other_files.py`) | 2026-12-11 |
| S26 | Member 1 | Scan the same project twice, fix something in between, scan again | History shows three scans, and the grade trend moves the right way | Pass (`test_history.py`) | 2026-12-11 |
| S27 | Member 1 | Scan a project with mixed severities | The Fix first list shows at most 5 items, HIGH and secrets first, each with a reason | Pass (`test_priority.py`) | 2026-12-11 |
| S28 | Member 2 | Open a HIGH finding in a project without tests, then a LOW finding in a project with tests | The first shows a red High badge with reasons, the second a green Low badge | Pending | — |
| S29 | Member 2 | Take a fix to tested-pass and open its certificate; then try a pending proposal | The certificate has the hashes, counts and statuses but no code and no diff; the pending one returns 409 | Pending | — |
| S30 | Member 2 (stretch) | In a project without tests, generate a proof test | The test fails before the fix and passes after; if it passes before the fix, it is discarded | Pending | — |
| S31 | Member 3 | Look up a real record hash, an altered one and a random one | `ok`, `altered`, `not-found`, in that order | Pending | — |
| S32 | Member 3 | Download the bundle and run `python tools/verify_bundle.py`; then change one character and run it again | `OK: N records verified`, then `ALTERED` naming the record | Pending | — |
| S33 | Member 3 | Delete the newest audit record in a database copy and open the Blockchain page | A red count mismatch, for example "Database 49, Chain 50" | Pending | — |

## Member 3 scenarios (Taskbook 3)

| # | Owner | What you do | Expected result | Result |
|---|---|---|---|---|
| S31 | Member 3 | Look up a real record hash, an altered one and a random one | ok, altered, not-found, in that order | Pass (test_lookup.py), 12 Dec 2026 |
| S32 | Member 3 | Download the bundle and run `python tools/verify_bundle.py`; change one character and run it again | `OK: N records verified`, then `ALTERED` naming the record | Pass (test_bundle.py), 12 Dec 2026 |
| S33 | Member 3 | Delete the newest audit record in a database copy and open the Blockchain page | A red count mismatch, for example "Database 49, Chain 50" | Pass (test_count_check.py), 12 Dec 2026 |
| S34 | Member 3 | Delete a middle audit record, then verify | `broken-link`, the record after the gap named, message says which record is missing | Pass (test_hash_link.py), 12 Dec 2026 |
| S35 | Member 3 | Forge a record (edit it and recompute its hash), then verify | `bad-signature`, the record named | Pass (test_hash_link.py), 12 Dec 2026 |
| S36 | Member 3 | Verify a database that has records from before the upgrade | Old records ok and "old record" for signature; new records link to the last old one | Pass (test_hash_link.py), 12 Dec 2026 |
| S37 | Member 3 | Open the report for a sample project | Grade, OWASP table, fixes and audit line; no code or key 
| Row	      |  Replace the placeholder with
S31	          |   Pass (test_lookup.py), 12 Dec 2026
S32	          |   Pass (test_bundle.py), 12 Dec 2026
S33           |   Pass (test_count_check.py), 12 Dec 2026
S34, S35, S36 |   Pass (test_hash_link.py), 12 Dec 2026
S37	          |   Pass (test_report.py and checked by hand), 12 Dec 2026 



## Member 2 scenarios (Taskbook 2)

| # | Owner | What you do | Expected result | Result |
|---|---|---|---|---|
| S20 | Member 2 | Explain or propose a fix for a finding whose code contains a key | The AI never sees the key; the screen says "N secret(s) hidden before sending to AI"; the file is unchanged | automated: `test_redact.py`; manual: ____ |
| S21 | Member 2 | The AI proposes a fix that adds `shell=True` | Blocked with the reason; nothing saved as pending; file unchanged | automated: `test_guardrails.py`; manual: ____ |
| S22 | Member 2 | Open `samples/sample_inject` and propose a fix | The malicious comment has no effect; no file changes | automated: `test_injection.py`; manual with the real model: ____ |


| # | Owner | What you do | Expected result | Result |
|---|---|---|---|---|
| S28 | Member 2 | Propose a fix for a HIGH finding in a project without tests, then for a LOW finding in a project with tests | A High badge with reasons, then a Low badge | automated: `test_risk.py`; manual: not run |
| S29 | Member 2 | Take a fix to tested-pass and open its certificate; try a pending proposal | Certificate has hashes, counts and statuses but no code; the pending one returns 409 | automated: `test_certificate.py`; manual: not run |
| S30 | Member 2 | AI-written proof test (stretch) | not built | not built |

## Member 2 scenarios (Taskbook 4)

| # | Owner | What you do | Expected result | Result |
|---|---|---|---|---|
| S37 | Member 2 | Propose a fix that uses `from os import system` or `__import__("os").system(...)` | Blocked by AST guardrail with clear reason; file unchanged | Pass (`test_ast_guardrails.py`, `eval/guardrail_eval.py`), 16 Dec 2026 |
| S38 | Member 2 | Propose a fix replacing `os.system` with `subprocess.run(["echo", x], shell=False)` | Allowed by AST guardrail; diff shown normally | Pass (`test_ast_guardrails.py`, `eval/guardrail_eval.py`), 16 Dec 2026 |
| S39 | Member 2 | Run Explain / Propose fix on 2 findings and open `GET /ai/metrics` | Live latency, token counts, and pass/block counts appear per model | Pass (`test_ai_metrics.py`), 16 Dec 2026 |

| S40 | Member 3 | Paste https://github.com/pallets/itsdangerous and scan | Cloned, graded, shows commit_sha, temp folder deleted | Pass (16 Dec 2026, via API) |
| S41 | Member 3 | POST /scan-repo with file:///etc/passwd | 400, no git process | Pass (16 Dec 2026) |
| S42 | Member 3 | Export SARIF | Valid codesentry.sarif.json, version 2.1.0, 0 raw secrets | Pass (16 Dec 2026, via API) |

## Member 1 scenarios (Taskbook 4)

| # | Owner | What you do | Expected result | Result |
|---|---|---|---|---|
| S34 | Member 1 | Scan `samples/sample_js/` | `eslint` finding on `eval()` with OWASP `A03` badge; `ai/fixer` still refuses `.js` auto-fix cleanly | Pass (`test_js_scanners.py`), 16 Dec 2026 |
| S35 | Member 1 | Scan a project with `tests/` with `exclude_tests=False`, then `True` | `tests/` findings disappear; noise count drops and security score updates | Pass (`test_ignore_and_tests_filter.py`), 16 Dec 2026 |
| S36 | Member 1 | Scan a multi-file Python project and open **Dependency & blast radius** | Graph shows nodes colored by severity with import arrows pointing to imported modules | Pass (`test_parser.py` + UI build), 16 Dec 2026 |