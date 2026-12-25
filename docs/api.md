# API reference

Base URL: `http://localhost:8000`. The backend is for local use only; start it on 127.0.0.1. FastAPI also serves an interactive version of this reference at `http://localhost:8000/docs`.

All requests and responses are JSON. Validation errors (a missing or wrongly typed field) return 422 with FastAPI's standard `detail` list. Errors raised by CodeSentry itself return `{"detail": "<plain message>"}`.

## Contents

| Group | Endpoints | Owner |
|---|---|---|
| Analysis | `GET /health`, `POST /scan`, `GET /history`, `POST /ai-review`, `GET /browse` | Member 1 |
| Fix, test and Git | `POST /explain`, `POST /propose-fix`, `GET /proposals/{id}`, `POST /proposals/{id}/reject`, `/approve`, `/test`, `/rollback`, `/commit`, `/verify` | Member 2 |
| Audit | `POST /audit`, `GET /audit`, `GET /audit/verify`, `POST /audit/retry`, `POST /audit/demo/tamper/{id}`, `POST /audit/demo/chain/{state}` | Member 3 |

## Finding (shared contract)

| Field | Type | Meaning |
|---|---|---|
| id | string | Stable id: `<tool>-<rule_id>-<file>-<line>` (AI review: `ai-<SLUG>-<file>-<line>`; pip-audit uses the vulnerability id as the rule). It changes only if the line number changes. The audit record refers to it. |
| tool | string | `bandit`, `ruff`, `mypy`, `pip-audit`, `secrets`, `eslint`, `npm-audit` or `ai-review` |
| category | string | `bug` or `security` |
| rule_id | string | The tool's rule, e.g. `B307`, `F821`, `name-defined`, `aws-access-key` |
| severity | string | `LOW`, `MEDIUM` or `HIGH` |
| file | string | Path relative to the project folder, with forward slashes |
| line | integer | 1-based line number |
| message | string | Short description |
| code_snippet | string | The offending line (optional, empty by default; secret values are masked with first 4 chars + `****`) |
| details | string | Longer explanation (AI review) and "Also reported by: ..." when findings from several tools were merged (optional) |
| owasp | string | OWASP Top 10 category when mapped, e.g. `A03 Injection` (optional, empty by default) |
| cwe | string | CWE identifier when mapped, e.g. `CWE-89` (optional, empty by default) |

Required fields: `id`, `tool`, `category`, `rule_id`, `severity`, `file`, `line`, `message`.

Findings are de-duplicated per file, line and category: the most serious one is kept.

---

# Analysis endpoints

## GET /health
Returns `{"status": "ok"}`.

## POST /scan
Request: `{"project_path": "D:\\projects\\my-app", "exclude_tests": false}`. Quotes, surrounding spaces, a trailing slash and `~` are cleaned, and the path is made absolute. Projects with Python (`.py`) or JS/TS (`.js`, `.jsx`, `.ts`, `.tsx`) files are accepted. When `exclude_tests` is `true`, files under `tests/`, `test/`, `__tests__/`, `test_*.py`, `*_test.py`, `conftest.py`, and JS/TS test specs are excluded; `.codesentryignore` patterns are always skipped.

Response:
- `project`: `root`, `files` (each with `path`, `lines`, `imports`, `functions`, `classes`, `parse_error`, `skipped`), `dependencies`, `local_dependency_map`
- `findings`: list of Finding, de-duplicated
- `tool_status`: for each tool `{status: "ran" | "skipped" | "failed", reason, findings}`
- `tool_errors`: tool name to error text (failed tools only)
- `files_scanned`, `scanned_path` (the absolute, cleaned path)
- `skipped_files`: file path to reason (files over 1 MB or not UTF-8)
- `security_score`: integer `0–100` computed as `max(0, 100 - 10*HIGH - 5*MEDIUM - 1*LOW)`
- `grade`: letter grade `A` (`>= 90`), `B` (`75–89`), `C` (`60–74`), `D` (`40–59`), `F` (`< 40`)
- `fix_first`: top 5 prioritized findings (`{finding_id, file, line, tool, rule_id, severity, category, score, why, owasp}`) ranked by fixed rules (`HIGH=30, MEDIUM=15, LOW=5`, `+10` security, `+10` secrets; tie-break by `file`, `line`)

One tool failing never stops the others: it is reported as `failed` with a reason, and the rest of the scan still runs. A summary row `(project_path, scanned_at, score, grade, findings_count)` is recorded to `scan_history` inside a `try` block so history failures never break a scan.

Errors: 400 folder does not exist / path is a file / no Python files found; 403 no permission to read the folder.

## GET /history?project_path=...&limit=10
Returns up to `limit` recent `HistoryEntry` objects (`{id, project_path, scanned_at, score, grade, findings_count}`) for the given project path in chronological order (oldest to newest). Stores numbers, grade, timestamp, and path only—never source code or findings. Returns `[]` for an empty or unknown path.

## POST /ai-review
Request: `{"project_path": "...", "file": "src/app.py", "known_findings": [Finding]}`.
Response: a list of Finding with `tool = "ai-review"`. One file per request. Lines already reported with the same category are skipped. A clean file returns an empty list.
Errors: 400/403 as for `/scan`; 422 file unreadable, too large (over 12000 characters) or invalid AI reply; 503 AI provider failed (rate limit, no key).

## GET /browse?path=...
Lists subfolders of `path` (the user's home folder when empty). Hidden folders and `.venv`, `venv`, `node_modules`, `__pycache__` are left out.
Response: `{path, parent, folders: [string], has_python}`. `parent` is `null` at the top of a drive.
Errors: 400 not a folder; 403 no permission.

## Scanner function
`scan(root, only_file=None)` for every scanner: with `only_file` (a path relative to the project) only that file is checked. Raises `ValueError` if the file is missing or outside the project; pip-audit raises `ToolSkipped` for non-requirements files.

---

# Fix, test and Git endpoints

A fix is stored as a **proposal** with a status. The status changes like this:

`pending` -> `rejected`, or `pending` -> `applied` -> `tested-pass` or `tested-fail` -> `rolled-back`

A project with no tests stays `applied` after the test step, so a fix is never reported as verified without a real test result.

## POST /explain
Request (ExplainRequest): `{"project_path": "...", "finding": Finding}`.
Response (Explanation): `{finding_id, what, why, likely_false_positive, reasoning}`.
Errors: 400/403 as for `/scan`; 503 AI request failed.

## POST /propose-fix
Request: the same ExplainRequest. The AI rewrites only the function that contains the problem; Python builds the diff and checks that the result is valid code. Nothing in the project is changed.
Response (ProposalRecord): `{id, status: "pending", proposal}`, where `proposal` is
`{finding_id, file, start_line, end_line, note, original_block, fixed_block, diff, file_sha256}`.
Errors: 422 no valid fix could be made; 503 AI request failed.

## GET /proposals/{id}
Returns the ProposalRecord. Error: 404 proposal not found.

## POST /proposals/{id}/reject
Changes nothing in the project. Status becomes `rejected` and an audit record is written.
Response (DecisionResponse): `{id, status, message}`.
Errors: 404; 409 the proposal is not `pending`.

## POST /proposals/{id}/approve
Runs the project's tests first (the baseline), then applies the fix. The file hash is checked before the change: if the file was edited after the proposal was made, the proposal is stale and is refused. The original source is saved for rollback. Status becomes `applied` and an audit record is written.
Response: DecisionResponse.
Errors: 404; 409 the proposal is not `pending`, or the fix cannot be applied (for example a stale file).

## POST /proposals/{id}/test
Runs the project's tests after the change and compares them with the baseline.
Response (TestReport): `{status, before, after, regression, message}`.
- `status`: `tested-pass`, `tested-fail`, or `applied` when no tests were found.
- `before`, `after` (RunResult): `{status, passed, failed, errors, duration_s, message, output}`. `status` is `passed`, `failed`, `error`, `timeout` or `no_tests`. `before` is `null` if no baseline was stored.
- `regression`: true when the tests passed before the fix and fail after it.

An audit record with the test result (`pass`, `fail`, `no-tests` or `error`) is written.
Errors: 404; 409 the fix has not been applied.

## POST /proposals/{id}/rollback
Restores the saved original file exactly, byte for byte. Status becomes `rolled-back` and an audit record is written.
Response: DecisionResponse.
Errors: 404; 409 the fix is not applied, or there is no saved original.

## POST /proposals/{id}/commit
If the project is a Git repository, creates a branch for the fix and commits the changed file.
Response (GitResult): `{branch, commit, previous_branch, message}`.
Errors: 404; 409 the status is not `applied` or `tested-pass` (a fix whose tests failed cannot be committed), or Git reported an error (for example the project is not a Git repository).

## POST /proposals/{id}/verify
Re-scans the changed file and reports whether the original finding is gone and whether new findings appeared.
Response (VerifyResult): `{checked, resolved, still_reported, other_findings_in_changed_lines, message}`. `resolved` is `null` when the check could not be made.
Errors: 404; 409 the fix has not been applied.

---

# Audit endpoints

Every decision creates an audit record: the finding, the SHA-256 hash of the diff, the test result, the decision, the approver and the time. The record is hashed with SHA-256 and the hash is stored by the smart contract on the chain.

An audit record is written after each of these events:

| Event | `decision` | `test_result` |
|---|---|---|
| Developer rejects | `rejected` | `not-run` |
| Developer approves | `approved` | `not-run` |
| Tests finished | `approved` | `pass`, `fail`, `no-tests` or `error` |
| Rollback | `rolled-back` | `not-run` |

If writing the audit record fails, the developer's action is not blocked and the error is logged. The approver name comes from the `CODESENTRY_APPROVER` environment variable and defaults to `developer`.

## AuditRecord (request body)

| Field | Type | Required | Meaning |
|---|---|---|---|
| finding_id | string | yes | The Finding id |
| file | string | yes | The changed file |
| diff_hash | string | yes | SHA-256 of the unified diff |
| decision | string | yes | `approved`, `rejected` or `rolled-back` |
| approver | string | yes | Who decided |
| test_result | string | no | `pass`, `fail`, `no-tests`, `error` or `not-run` |
| timestamp | string | no | Set by the server when omitted |

## AuditEntry (response)

The fields of AuditRecord plus `record_id` (integer), `record_hash` (string), `chain_tx` (transaction id or `null`), ``chain_status` (`pending`, `stored` or `failed`) and `created_at` (string).

## POST /audit
Validates the record, hashes it, stores the hash on the chain and saves the full record. Returns 201 with the AuditEntry. If the chain is stopped, the record is saved first and queued with `chain_status` showing it is waiting.

## GET /audit
Returns a list of AuditEntry.

## GET /audit/verify
Re-hashes every stored record and compares it with the stored hash and with the hash on the chain.
Response (VerifyReport): `{ok, chain_reachable, checked, mismatches, results}`. `mismatches` lists the ids of altered records. Each item of `results` is `{record_id, status, reason}` with `status` one of `ok`, `mismatch`, `pending` (not yet on the chain) or `chain_unreachable`.

## POST /audit/retry
Writes queued records to the chain after it returns. Returns the list of AuditEntry that were retried.

## POST /audit/demo/tamper/{record_id}
**Demo only.** Alters a stored record so that the integrity check fails and names it.

## POST /audit/demo/chain/{state}
**Demo only.** `state` is `off` to simulate a stopped chain and `on` to restore it.

## GET /audit/lookup/{record_hash}

Look a record up by its hash. `record_hash` is the full SHA-256 (hex) or its first 12 characters. Always returns 200; read `status`.

```json
{
  "status": "ok",
  "message": "The record exists and its hash recomputes correctly.",
  "record_id": 12,
  "record_hash": "…", "recomputed_hash": "…", "diff_hash": "…",
  "finding_id": "…", "file": "…",
  "decision": "approved", "test_result": "pass", "approver": "…",
  "timestamp": "…", "chain_status": "stored", "chain_hash": "…",
  "signature_check": null
}
```

`status` is `ok`, `altered` or `not-found`. For `not-found` only `status` and `message` are filled. The reply never contains code or a diff.

## GET /audit/export

Downloads `codesentry_audit_bundle.json` (`Content-Disposition: attachment`). Fields: `format`, `exported_at`, `count`, `chain_count`, `final_hash`, `signatures` (a note), and `records[]` with `record_id`, the audit fields, `record_hash`, `prev_hash` and `chain_status`. Check it offline with `python tools/verify_bundle.py <file>`.

## GET /audit/verify (new optional fields)

Added: `database_count`, `chain_count`, `count_match` (true, false or null when the chain is unreachable), `status` (`ok`, `mismatch`, `count-mismatch` or `chain_unreachable`) and `message`. When the counts differ `ok` is false and `status` is `count-mismatch`. Existing fields are unchanged.
## Hash links, signatures and report (Taskbook 2)

`AuditEntry` also has `prev_hash` and `signature` (both null for records made before the upgrade).

`GET /audit/verify` results now carry `signature` (`valid`, `invalid`, `unsigned`) and `link` (`ok`, `broken`, `legacy`), and `status` can also be `broken-link` or `bad-signature`. `mismatches` lists every record with `mismatch`, `broken-link` or `bad-signature`.

## POST /audit/demo/delete/{record_id}
Demo only. Deletes a stored record so the hash link breaks. 404 if the record does not exist.

## POST /audit/demo/forge/{record_id}
Demo only. Edits a record and recomputes its hash without the signing key, so verify returns `bad-signature`.

## GET /report?project_path=...&download=true
Scans the project and returns one printable HTML page: security grade, findings by OWASP category, the most serious findings, fix statuses and the audit summary. Counts, ids and statuses only; no code, diff, secret or key. `download=true` sends it as `codesentry_security_report.html`.


### Member 2 additions (Taskbook 3)

- `POST /propose-fix` and `GET /proposals/{id}`: the `proposal` object now also has `risk` ("Low", "Medium" or "High"), `risk_reasons` (list of short sentences) and, from Taskbook 2, `secrets_hidden` (number).
- `GET /proposals/{id}/certificate`: returns the fix certificate as an HTML page. Returns 409 "A certificate is issued only after the tests pass." when the status is not `tested-pass`.


### POST /scan-repo
Body: `{"repo_url": "https://github.com/owner/repo", "exclude_tests": false}`
Returns the normal scan result plus `repo_url`, `commit_sha`, and `remote_scan_id`. The temporary clone is still deleted immediately after scanning; only the flagged files are cached briefly in memory (bounded size and TTL) to support preview-only AI calls below.
Errors: 400 invalid or unsafe URL, 422 repo not found, private or clone failed, 504 clone timeout.

### POST /scan-repo/explain
Body: `{"remote_scan_id": "...", "finding": {...}}`
Returns the same `Explanation` object as `POST /explain` using the cached snapshot of the flagged file.
Errors: 410 expired or unknown `remote_scan_id`, 404 file not in snapshot or invalid path, 503 AI request failed.

### POST /scan-repo/propose-fix
Body: `{"remote_scan_id": "...", "finding": {...}}`
Returns a preview-only proposal (`{"id": null, "status": "preview", "preview_only": true, "repo_url": "...", "commit_sha": "...", "proposal": {...}}`) without writing to SQLite `proposals`. Secret redaction, AST guardrails, risk scoring, and diff generation match `POST /propose-fix`.
Errors: 410 expired or unknown `remote_scan_id`, 404 file not in snapshot or invalid path, 422 guardrail/fix error (`Blocked: ...`), 503 AI request failed.

### GET /ai/metrics
Returns per-model live AI telemetry aggregates recorded in SQLite:
`[{"model": "...", "calls": 0, "avg_latency_s": 0.0, "total_tokens": 0, "proposals": 0, "guardrails_blocked": 0, "tests_passed": 0}]`.
Only numeric counts, timings, and model names are stored — never source code, prompts, or replies.

### GET /report/sarif?project_path=...&exclude_tests=false
Returns SARIF 2.1.0 (`application/sarif+json`), downloaded as `codesentry.sarif.json`.
`GET /report` also accepts `exclude_tests`.