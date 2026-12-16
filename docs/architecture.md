# CodeSentry architecture

One line: **AI finds. The developer approves. Tests verify. Blockchain records.**

## Components

| Part | Folder | Job |
|---|---|---|
| Parser and scanners | `backend/app/parser`, `scanners`, `scoring.py`, `priority.py`, `history.py` | List files; run Bandit, Ruff, mypy, pip-audit, secrets scanner (all text files); map OWASP/CWE; score A–F; rank Fix first; record scan history |
| AI | `backend/app/ai` | Review, explain, propose a fix for one function |
| Safe apply | `ai/applier.py`, `runner`, `gitops.py`, `verify.py` | Hash check, apply, tests, Git branch, rollback, re-scan |
| Audit chain | `backend/app/audit`, `contracts/` | Record, hash, store on chain, verify |
| Interface | `frontend/src` | Scan & Fix, Audit trail, Integrity pages |

## The 10-step flow

1. **Analyze** - scan any project path; the four tools produce findings.
2. **AI review** - optional extra findings, one file at a time.
3. **Explain** - plain-language explanation and false-positive hint.
4. **Show diff** - only the function with the problem is rewritten; Python builds the diff and checks it is valid code. Status `pending`. Nothing has changed.
5. **Ask permission** - the developer approves or rejects.
6. **Modify** - the file hash is checked first (a changed file means the proposal is stale and is refused), then only that function is replaced; the original is stored for rollback.
7. **Test** - the project's own tests run; the real result is shown (pass, fail, no tests).
8. **Verify** - the scanners re-run on the changed file; rollback is one click.
9. **Audit** - a record is hashed with SHA-256 and the hash is stored by the smart contract.
10. **Integrity check** - every record is re-hashed and compared with the chain; a mismatch proves alteration.

## Fix and verify (Member 2 section)
*Member 2 adds this part: safe-fix chain, statuses `pending -> rejected | applied -> tested-pass | tested-fail -> rolled-back`, test runner, Git branch, verify.*

## Analysis (Member 1 section)

Steps 1 and 2 of the flow. Everything later starts from a finding, so this part has to work on any Python project on the computer and has to be honest about what it did.

### What happens on Scan

1. **Path handling.** The path typed or chosen with Browse is cleaned (quotes, spaces, a trailing slash and `~` removed) and made absolute. The result is checked before anything runs: a missing folder, a path that is a file, a folder with no Python files and a folder that cannot be read each return a plain error (400 or 403) and nothing is scanned.
2. **Parser.** `parser/project_parser.py` lists the Python files (leaving out `.venv`, `venv`, `node_modules`, `.git` and `__pycache__`), their imports, functions and classes, and the dependencies in `requirements.txt`. Files over 1 MB or not in UTF-8 are skipped with a visible reason instead of crashing the scan.
3. **Scanners.** Each tool runs on the absolute project path, with the project folder as its working directory:

| Tool | Finds | Category |
|---|---|---|
| Bandit | Risky code patterns (dangerous calls, weak crypto, hardcoded passwords) | security |
| Ruff | Unused imports, undefined names and syntax errors | bug |
| mypy | Type errors (cache disabled, so scans leave no files and timings are cold) | bug |
| pip-audit | Known vulnerabilities in `requirements.txt` | security |
| Secrets scanner | Hardcoded AWS keys, private key headers, secret assignments, long mixed tokens across `.py`, `.js`, `.jsx`, `.ts`, `.html`, `.css`, `.json`, `.yml`, `.yaml`, `.txt`, `.cfg`, `.ini`, and `.env` (masked in output) | security |

4. **One common Finding.** Each tool's own output is converted to the shared Finding record (see `docs/api.md`). The id is stable, so the audit record can refer to the same finding later. `secrets_scanner.py` scans the text extensions listed above (plus exact `.env` files, skipping `.venv`, `node_modules`, `.git`, `__pycache__`, files over 1 MB, and non-UTF-8 files) using the shared regex list in `secret_patterns.py`, masking every secret to its first 4 characters followed by `****` so neither `message` nor `code_snippet` leaks raw secrets. The other four tools (`bandit`, `ruff`, `mypy`, `pip-audit`) stay Python-only; non-Python findings cannot be auto-fixed.
5. **De-duplication & OWASP/CWE enrichment.** Findings are merged per file, line and category, keeping the most serious one and listing other tools in `details` ("Also reported by"). After de-duplication, `scanners/owasp.py` populates `owasp` and `cwe` once for every mapped rule.
6. **Security score, Fix first, and scan history.** `scoring.py` calculates `points = max(0, 100 - 10*HIGH - 5*MEDIUM - 1*LOW)` and maps it to grades `A`–`F`. `priority.py` ranks up to 5 urgent findings (`fix_first`) using deterministic rules (`HIGH=30, MEDIUM=15, LOW=5`, `+10` security, `+10` secrets) with a `why` reason. `history.py` persists `(project_path, scanned_at, score, grade, findings_count)` to `scan_history` in SQLite (numbers and path only) so the Scan page shows the `"Score trend"` dot chart once 2+ scans exist, and `"Before: D (52) → Now: B (81)"` on re-scan.
7. **Honest tool status.** For every tool the response says `ran` (with the number of findings), `skipped` (with the reason, for example no `requirements.txt`) or `failed` (with the reason). One failing tool never stops the others. The interface shows "Scanned N Python file(s) in <path>" and the status of every tool, so a scan with zero findings is never ambiguous.

### AI review (optional)

The developer starts it with the AI review button. The interface sends one file per request to `POST /ai-review`, with the findings already known, so the AI can skip lines that are already reported. The AI adds problems the tools missed, marked `ai-review`, each with a short explanation in the finding's details. A clean project returns "Everything looks fine". Files over 12000 characters are refused, and the review pauses about 10 seconds between files to respect the free-tier rate limit. Only small pieces of code are sent to the provider, and the provider can be swapped in `backend/.env`.

### Single-file re-scan

`scan(root, only_file=...)` checks only one file. The verify step (flow step 8) uses it to confirm that the original finding is gone and that no new finding appeared after a fix.

### Diagram

```mermaid
flowchart LR
    P[Project path<br/>typed or Browse] --> N[Clean and check path<br/>400 or 403 on error]
    N --> PA[Parser<br/>files, imports, dependencies]
    PA --> S1[Bandit]
    PA --> S2[Ruff]
    PA --> S3[mypy]
    PA --> S4[pip-audit]
    PA --> S5[Secrets scanner]
    S1 --> F[Convert to Finding]
    S2 --> F
    S3 --> F
    S4 --> F
    S5 --> F
    F --> D[De-duplicate<br/>file, line, category]
    D --> O[OWASP / CWE map<br/>and Score A-F]
    O --> R[Response<br/>findings, score, tool status]
    R --> UI[Findings list, badges,<br/>grade gauge, tool status]
    UI -. optional .-> AI[AI review<br/>one file per request]
    AI --> UI
```

### Accuracy

How well this stage finds problems is measured in `docs/metrics.md`: bug and security precision and recall, false-positive rate and analysis time, for the scanners alone and with the AI review.


## Audit design (Member 3)

### When a record is written
| Event | `decision` | `test_result` |
|---|---|---|
| Developer rejects | `rejected` | `not-run` |
| Developer approves (fix applied) | `approved` | `not-run` |
| Tests finished | `approved` | `pass`, `fail`, `no-tests` or `error` |
| Rollback | `rolled-back` | `not-run` |

Each event is its own record with its own id, so the trail shows the order of what happened. If writing the audit record fails, the user's action is not blocked and the error is logged.

### Record format (agreed with Member 2, H4)
`finding_id`, `file`, `diff_hash` (SHA-256 of the unified diff), `test_result`, `decision`, `approver`, `timestamp`. The server adds `record_id`, `record_hash`, `chain_tx`, `chain_status`.

### Hashing
Canonical JSON (keys sorted, no spaces, UTF-8) of the record including its `record_id`, then SHA-256. The same record always gives the same hash.

### Contract (`contracts/AuditLog.sol`)
`store(recordId, hash)`, `get(recordId)`, `count()` and the event `RecordStored`. There is no function to change or delete a stored hash, and a second `store` for the same id is refused.

### Local chain decision
**Option B: web3.py with the built-in test chain (eth-tester).** It needs no Node and runs on the demo computer. Hardhat (Option A) stays possible: set `CHAIN_URL` and `CONTRACT_ADDRESS` in `backend/.env` to use a persistent node.

### Integrity check (`GET /audit/verify`)
For each record: re-hash the stored record, compare with the stored hash, then compare with the hash on the chain. Results: `ok`, `mismatch` (names the record), `pending`, `chain_unreachable`.

### If the chain is stopped
The record is saved to SQLite first and queued. It is written to the chain when the chain returns (`POST /audit/retry`). No record is lost.

### Limitation (state it honestly)
The default test chain lives in memory and is empty after a restart. On start-up the backend writes the original hashes back from SQLite. So the chain gives independent proof only while the backend keeps running, or when a persistent chain is used through `CHAIN_URL`. Someone who edits both a record and its stored hash while the backend is stopped would not be detected with the default test chain.

## Endpoints added by the audit part
`POST /audit`, `GET /audit`, `GET /audit/verify`, `POST /audit/retry`, `POST /audit/demo/tamper/{id}`, `POST /audit/demo/chain/{on|off}` (the last two are demo-only).

```mermaid
flowchart LR
    A[1 Analyze<br/>Bandit, Ruff, mypy, pip-audit] --> B[2 AI review<br/>optional]
    B --> C[3 Explain]
    C --> D[4 Show diff<br/>status pending]
    D --> E{5 Developer<br/>approves?}
    E -- no --> R[Reject<br/>audit record]
    E -- yes --> F[6 Modify<br/>hash check, replace function]
    F --> G[7 Test<br/>project's own tests]
    G --> H[8 Verify<br/>re-scan, rollback available]
    H --> I[9 Audit<br/>SHA-256 of record]
    I --> J[(Smart contract<br/>AuditLog.sol)]
    J --> K[10 Integrity check<br/>recompute and compare]
    G -- fail --> RB[Rollback<br/>audit record]
```
## Where data lives
| Data | Location | After a backend restart |
|---|---|---|
| Fixed code | The scanned project's own file and its Git branch `codesentry/fix-<id>` | Stays |
| Proposals, diffs, original source | `backend/codesentry.db`, table `proposals` | Stays |
| Audit records and hashes | `backend/codesentry.db`, table `audit_records` | Stays |
| Contract source and compiled form | `contracts/AuditLog.sol`, `AuditLog.json` | Stays |
| Hashes on the chain | Memory of the backend (default test chain) | Lost, then rewritten from `audit_records` at start-up |
| Scan results on the screen | Browser page only | Lost; scan again |

## Evaluation
`eval/run_eval.py` scans every sample (3 timed runs each) and writes `raw_scan.csv` and `raw_timing.csv`; `eval/label_results.py` labels them against `samples/known_bugs.md`; `eval/audit_integrity_eval.py` measures the audit metric. It only accepts folders inside `samples/` or an explicit outside project, and restores `samples/` after every run.

## Proof and trust (Member 3, Taskbook 3)

### Chain count check (G9)

`GET /audit/verify` also returns `database_count`, `chain_count`, `count_match`, `status` and `message`. The database count is the number of audit records; the chain count is the number the contract holds (`count()`). Records still waiting for the chain are not counted as missing. If the counts differ, the status is `count-mismatch` with a message such as "Database has 49 records, chain has 50". Hash links cannot see a deleted record because they only check records that exist; the count can. The Blockchain page shows "Database N, Chain N" with a green tick, or the mismatch in red.

**Restart test (observed on 12 Dec 2026):** I stopped the backend, started it again and opened the Blockchain page. It showed "Database <N>, Chain <N>" (<rebuilt from the database / empty>). The default test chain lives in memory and is empty after a restart, so `resync_after_restart()` writes the stored hashes back from the database at startup.

**Limit:** a deletion made while the backend is stopped is not detected, because the chain is rebuilt from the rows that remain. It is detected when made while the backend runs. A persistent chain (`CHAIN_URL`) would close this gap, but it was not demonstrated.

### Verify by hash (G7)

`GET /audit/lookup/{record_hash}` accepts a full hash or its first 12 characters. `ok`: the record exists and its hash recomputes correctly. `altered`: it exists but the stored content no longer matches its hash. `not-found`: no such record. The reply holds hashes, decision, test result, time and chain status only; the audit record never contains code or a diff, so the public Verify page cannot show any. The signature check field stays empty until F8 exists. A fix certificate links to `/?verify=<record_hash>`, and the Verify proof tab reads that value and checks it on load.

### Offline proof bundle (G8)

`GET /audit/export` downloads `codesentry_audit_bundle.json`: every record in order with its hash and a `prev_hash` link (the running hash `sha256(prev_hash + record_hash)`), the record count, the number of hashes the chain held at export, and a final hash. No code, diff or signing key is included. `tools/verify_bundle.py` uses only the Python standard library: it recomputes every record hash, checks ids run 1, 2, 3 without a gap, checks every link, the count, the final hash and the chain count, and prints `OK: N records verified` or `ALTERED: record N does not match its hash`, exiting with a non-zero code on failure. It reads files with or without a BOM. Signatures are skipped with a clear message because no signature data exists yet.

**Honest limit:** the links are built at export time. The bundle proves it is internally consistent and that it matches the chain count at export. To trust it, compare the final hash and count with the Blockchain page.

### Hash links and signatures (Member 3, Taskbook 2: F7, F8)

Each audit record now stores the hash of the record before it (`prev_hash`, 64 zeros for the first one) and an HMAC-SHA256 signature over its own hash and `prev_hash`. The record hash itself is unchanged, so the proof bundle and `tools/verify_bundle.py` keep working. Verify reports four new things per record: `broken-link` (a record before it was removed), `bad-signature` (wrong or missing signature), and the fields `link` (ok, broken, legacy) and `signature` (valid, invalid, unsigned). Records made before the upgrade have no link and no signature and still verify as ok, but an unsigned record is not accepted after a signed one.

Limits, stated honestly: the signature uses a shared secret (`CODESENTRY_SIGNING_KEY`), so it proves a record was made by a program holding the key, not by one person; public-key signatures from a wallet are future work. The default test chain is in memory, so an attacker who changes the database and the key while the backend is stopped is not caught. Deleting the newest record is caught by the count check (G9), not by the links.

## GitHub URL loader (K6)
`POST /scan-repo` accepts only `https://github.com/<owner>/<repo>` (optionally `.git`). `repo_loader.py` refuses `file://`, `http://`, other hosts, shell characters and `--upload-pack` tricks before any git process starts. The repo is cloned with `git clone --depth 1 --single-branch --no-tags -- <url>` into a `cs_repo_*` temp folder, with a 60 s timeout and `GIT_TERMINAL_PROMPT=0` so private repos fail at once. Repo scripts are never run. The folder is always deleted in a `finally` block, and the cleanup function refuses to delete anything that is not a `cs_repo_*` folder. The existing scan pipeline then runs on the clone, and the response adds `repo_url` and `commit_sha`.
Limit: the clone is deleted after the scan, so fixes and the report or SARIF export work on local folders only.

## SARIF export (K7)
`sarif.py` turns findings into SARIF 2.1.0. HIGH becomes `error`, MEDIUM `warning`, LOW `note`. Rules are deduplicated and carry OWASP and CWE tags. Code snippets are never written, so a raw secret cannot appear in the file. `GET /report/sarif` downloads `codesentry.sarif.json`.

## Fix and verify

Flow of `POST /propose-fix`:

1. `ai/context.py` finds the enclosing function (or a window of lines around the finding).
2. `ai/redact.py` replaces secrets in that code with `[REDACTED]` (patterns from `scanners/secret_patterns.py`). Line numbers are kept. The file on disk is never changed. The number hidden is returned as `secrets_hidden`.
3. The code is sent to the model between `<<<CODE` and `CODE>>>` markers. The system prompt says that text inside the markers is data, never instructions.
4. The reply is parsed. If the block had a secret and the reply contains `[REDACTED]`, the fix is refused ("Move the secret to an environment variable by hand").
5. The whole file is rebuilt and checked with `ast.parse` (a leading BOM is ignored).
6. `ai/guardrails.py` `check_fix(original, fixed)` parses both the original and fixed blocks with Python's `ast` module (dedenting indented methods and falling back to a comment-stripped regex scan only if a fragment cannot be parsed as standalone Python). It resolves dotted names, import aliases (`from os import system as s`), `__import__("os").system(...)`, and dangerous `getattr` lookups (`__builtins__`, `eval`, `exec`, `os.system`), blocking any fix that adds `eval(`, `exec(`, `os.system(`, `os.popen(`, `shell=True`, `pickle.load(s)`, `verify=False`, `yaml.load(` without `SafeLoader`/`CSafeLoader`, `hashlib.md5/sha1`, `__import__(`, or newly added `socket`/`requests`/`urllib`/`http.client`/`ctypes` imports or `https?://` string literals. For `subprocess.run`/`Popen`/`call`/`check_call`/`check_output`, it allows calls only when `shell=False` (or omitted) and the command argument is a list/tuple (or `shlex.split`), while blocking `shell=True` and string command execution. It also counts `ast.Try` blocks to catch removed `try/except` handlers and rejects fixes changing more than 40 lines. A pattern already present in the original is not blocked. A blocked fix raises `FixError("Blocked: ...")`, logs a `"blocked-guardrail"` telemetry event, returns HTTP 422, is not saved, and changes no file.
7. An allowed fix is saved as a pending proposal (recording the `model` that generated it). Approval then follows the existing workflow: stale-file SHA-256 check, baseline tests, apply, tests again, regression flag, rollback, Git branch commit, re-scan verify and audit record.

Limits: the AST guardrail catches known dangerous calls, aliases, and unsafe imports, but cannot prove semantic correctness or block subtle logic bugs (which is why human approval and regression tests remain mandatory). Redaction only finds secrets that match the regex patterns. The real defence against prompt injection is the AST guardrail plus the human approval step, not the prompt wording.

### Live AI model benchmark & telemetry (Taskbook 4, Member 2: K5 / H8)

- `ai/metrics_store.py` persists lightweight AI call telemetry to SQLite table `ai_runs(id, created_at, task, model, latency_ms, prompt_tokens, completion_tokens, total_tokens, outcome)` where `task` is `"explain"`, `"review"`, or `"propose-fix"` and `outcome` is `"ok"`, `"blocked-guardrail"`, `"redacted-refused"`, `"error"`, `"tested-pass"`, or `"tested-fail"`. Only counts, timings, and model names are stored — never source code, prompts, or replies.
- `ai/client.py` wraps every LLM request with `time.perf_counter()`, reads `response.usage` token counts (defaulting to `0` if omitted), and logs via `record_ai_run` inside a fail-safe `try/except` block so a database error never breaks AI calls.
- `ai/fixer.py` logs `"blocked-guardrail"` and `"redacted-refused"`, and `POST /proposals/{id}/test` in `main.py` logs `"tested-pass"` / `"tested-fail"` attributed to the model stored on the proposal.
- `GET /ai/metrics` returns per-model aggregates (`model`, `calls`, `avg_latency_s`, `total_tokens`, `proposals`, `guardrails_blocked`, `tests_passed`) so `MetricsPage.jsx` can compare models on real measured data. Post-call outcome events (`blocked-guardrail`, `tested-pass`, `tested-fail`) are aggregated without inflating `calls` or diluting `avg_latency_s`.


### Fix risk badge and fix certificate (Taskbook 3, Member 2)

- `ai/risk.py` `assess()` gives every proposal a risk level with reasons. Points: HIGH severity +2, MEDIUM +1; 6 to 20 changed lines +1, more than 20 +2; no test files in the project +2. Low is 0 to 1 points, Medium 2 to 3, High 4 or more. It is a rule of thumb for the developer, not a guarantee. The result is stored in the proposal as `risk` and `risk_reasons`.
- `certificate.py` `build_certificate()` builds one self-contained printable HTML page for a fix whose status is `tested-pass`. It shows the folder, file, rule and severity, lines changed, risk, the diff hash (SHA-256), the tests before and after, the regression flag, the re-scan result and the audit evidence found by the diff hash (decision, test result, record hash, signature present or not, chain status). It never contains code, the diff text or a secret. A missing part is printed as "not available" and never crashes the page.
- Limit: the certificate states that tests passed and the decision was recorded. It does not prove the fix is correct in every case.
