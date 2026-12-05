# API reference

Base URL: `http://localhost:8000`. The backend is for local use only; start it on 127.0.0.1.

## Finding (shared contract)

| Field | Type | Meaning |
|---|---|---|
| id | string | Stable id: `<tool>-<rule_id>-<file>-<line>` (AI review: `ai-<SLUG>-<file>-<line>`; pip-audit uses the vulnerability id as the rule). It changes only if the line number changes. The audit record refers to it. |
| tool | string | `bandit`, `ruff`, `mypy`, `pip-audit` or `ai-review` |
| category | string | `bug` or `security` |
| rule_id | string | The tool's rule, e.g. `B307`, `F821`, `name-defined` |
| severity | string | `LOW`, `MEDIUM` or `HIGH` |
| file | string | Path relative to the project folder, with forward slashes |
| line | integer | 1-based line number |
| message | string | Short description |
| code_snippet | string | The offending line |
| details | string | Longer explanation (AI review) and "Also reported by: ..." when findings from several tools were merged |

Findings are de-duplicated per file, line and category: the most serious one is kept.

## GET /health
Returns `{"status": "ok"}`.

## POST /scan
Request: `{"project_path": "D:\\projects\\my-app"}`. Quotes, a trailing slash and `~` are cleaned.

Response:
- `project`: files (path, lines, imports, functions, classes, parse_error, skipped), dependencies, local_dependency_map
- `findings`: list of Finding
- `tool_status`: for each tool `{status: "ran" | "skipped" | "failed", reason, findings}`
- `tool_errors`: tool name to error text (failed tools only)
- `files_scanned`, `scanned_path` (the absolute, cleaned path)
- `skipped_files`: file path to reason (files over 1 MB or not UTF-8)

Errors: 400 folder does not exist / path is a file / no Python files found; 403 no permission.

## POST /ai-review
Request: `{"project_path": "...", "file": "src/app.py", "known_findings": [Finding]}`.
Response: a list of Finding with `tool = "ai-review"`. One file per request. Lines already reported with the same category are skipped.
Errors: 422 file unreadable, too large (over 12000 characters) or invalid AI reply; 503 AI provider failed (rate limit, no key).

## GET /browse?path=...
Lists subfolders of `path` (the user's home folder when empty). Hidden folders and `.venv`, `venv`, `node_modules`, `__pycache__` are left out.
Response: `{path, parent, folders: [string], has_python}`. Errors: 400 not a folder; 403 no permission.

## Scanner function
`scan(root, only_file=None)` for every scanner: with `only_file` (a path relative to the project) only that file is checked. Raises `ValueError` if the file is missing or outside the project; pip-audit raises `ToolSkipped` for non-requirements files.

## Endpoints of Member 2 
(To be merged here: /explain, /propose-fix, /proposals/{id}/..., /audit, /audit/verify.)

## Endpoints of Member 2
Member 2 adds `/explain`, `/propose-fix` and `/proposals/{id}/...` here.

## Audit endpoints (Member 3)
Every record is saved to SQLite first, then its SHA-256 hash is stored by the `AuditLog` contract. Base path: `/audit`.

### AuditRecord (request body of `POST /audit`)
| Field | Type | Meaning |
|---|---|---|
| finding_id | string | The finding the decision is about |
| file | string | File changed or reviewed |
| diff_hash | string | SHA-256 (hex) of the diff text |
| test_result | string | `pass`, `fail`, `no-tests`, `error` or `not-run` (default) |
| decision | string | `approved`, `rejected` or `rolled-back` (anything else gives 422) |
| approver | string | Who decided |
| timestamp | string | ISO time; the server fills it if missing |

### POST /audit
Returns 201 with the stored record: the fields above plus `record_id`, `record_hash`, `chain_tx`, `chain_status` (`pending`, `stored` or `failed`) and `created_at`.

### GET /audit
Returns the list of stored records.

### GET /audit/verify
Recomputes each record's hash and compares it with the stored hash and the hash on the chain.
Response: `{ok, chain_reachable, checked, mismatches: [record_id], results: [{record_id, status, reason}]}`.
`status` is `ok`, `mismatch`, `pending` or `chain_unreachable`.

### POST /audit/retry
Writes queued (`pending`) records to the chain and returns the list.

### Demo only
- `POST /audit/demo/tamper/{id}` alters a stored record (404 if it does not exist).
- `POST /audit/demo/chain/{on|off}` simulates a stopped chain and returns `{chain_enabled}`.