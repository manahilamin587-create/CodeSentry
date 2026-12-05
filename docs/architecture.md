# CodeSentry architecture

One line: **AI finds. The developer approves. Tests verify. Blockchain records.**

## Components

| Part | Folder | Job |
|---|---|---|
| Parser and scanners | `backend/app/parser`, `scanners` | List files; run Bandit, Ruff, mypy, pip-audit; one common `Finding` |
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
*Member 1 adds this part: path handling, tool status, de-duplication, accuracy metrics.*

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