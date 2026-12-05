# CodeSentry: Final report (Member 3 sections)

## 1. Introduction

CodeSentry helps a developer find bugs and security problems in a Python project, fix them with AI
help, and keep a tamper-evident record of every decision. Its principle is:
**AI finds. The developer approves. Tests verify. Blockchain records.**

| Goal | How CodeSentry meets it |
|---|---|
| Find problems | Four scanners (Bandit, Ruff, mypy, pip-audit) plus an optional AI review |
| Fix safely | The AI proposes a fix for one function; nothing changes until the developer approves |
| Prove it works | The project's own tests run after every applied fix; the real result is shown |
| Prove what happened | Every decision becomes a hashed audit record whose hash is stored by a smart contract |

Scope: Python projects only. A VS Code extension is future work.

## 2. Problem

| Problem | Consequence | CodeSentry's answer |
|---|---|---|
| Static tools report many findings, some of them noise | Developers ignore the tools | One common finding format, de-duplication, per-tool status |
| An unreviewed AI change can break working code | Silent regressions | Human approval, stale-file check, tests after every fix, one-click rollback |
| Nobody can prove who approved a change or what the tests said | No accountability | An audit record for every event |
| A normal database can be edited without a trace | The audit trail cannot be trusted | The record hash is stored by a contract that cannot change or delete it |

## 3. Architecture

### 3.1 Components

| Part | Folder | Job |
|---|---|---|
| Parser and scanners | `backend/app/parser`, `scanners` | List files; run Bandit, Ruff, mypy, pip-audit; one common `Finding` |
| AI | `backend/app/ai` | Review, explain, propose a fix for one function |
| Safe apply | `ai/applier.py`, `runner`, `gitops.py`, `verify.py` | Hash check, apply, tests, Git branch, rollback, re-scan |
| Audit chain | `backend/app/audit`, `contracts/` | Record, hash, store on the chain, verify |
| Interface | `frontend/src` | Scan & Fix, Findings, Audit trail and Integrity pages |
| Storage | SQLite (`codesentry.db`) | Proposals and audit records |

Technology: Python and FastAPI, SQLite, React with Vite, Groq (`openai/gpt-oss-120b`), web3.py,
Solidity 0.8.26.

### 3.2 The 10-step flow

| # | Step | What happens |
|---|---|---|
| 1 | Analyze | Scan any project path; the four tools produce findings |
| 2 | AI review | Optional extra findings, one file at a time |
| 3 | Explain | Plain-language explanation and a false-positive hint |
| 4 | Show diff | Only the function with the problem is rewritten; the diff is checked as valid code; status `pending`; nothing has changed |
| 5 | Ask permission | The developer approves or rejects |
| 6 | Modify | The file hash is checked first (a changed file means a stale proposal, which is refused); only that function is replaced; the original is stored for rollback |
| 7 | Test | The project's own tests run; the real result is shown (pass, fail, no tests) |
| 8 | Verify | The scanners re-run on the changed file; rollback is one click |
| 9 | Audit | The record is hashed with SHA-256 and the hash is stored by the smart contract |
| 10 | Integrity check | Every record is re-hashed and compared with the chain; a mismatch proves alteration |

Insert the flow diagram from `docs/architecture.md` here.

## 4. Blockchain and audit design

### 4.1 Concepts

| Concept | Meaning in this project |
|---|---|
| Hash | SHA-256 turns a record into a 64-character fingerprint; one changed character changes it completely |
| Block | A group of transactions linked to the previous block by its hash |
| Immutability | Changing an old entry would mean changing every later block; our contract also has no edit or delete function |
| Smart contract | Code that runs on the chain; ours is `AuditLog.sol` |
| Local test chain | web3.py's eth-tester, a chain inside the backend with no extra software |

### 4.2 When a record is written

| Event | `decision` | `test_result` |
|---|---|---|
| Developer rejects | `rejected` | `not-run` |
| Developer approves (fix applied) | `approved` | `not-run` |
| Tests finished | `approved` | `pass`, `fail`, `no-tests` or `error` |
| Rollback | `rolled-back` | `not-run` |

Each event is its own record, so the trail shows the order of what happened. If writing an audit
record fails, the user's action is not blocked and the error is logged.

### 4.3 Audit record format

| Field | Set by | Meaning |
|---|---|---|
| `finding_id` | caller | The finding the decision is about |
| `file` | caller | File changed or reviewed |
| `diff_hash` | caller | SHA-256 of the unified diff |
| `test_result` | caller | `pass`, `fail`, `no-tests`, `error` or `not-run` |
| `decision` | caller | `approved`, `rejected` or `rolled-back` |
| `approver` | caller | Who made the decision |
| `timestamp` | caller | When it was made |
| `record_id` | server | Unique id, part of the hashed data |
| `record_hash` | server | SHA-256 of the canonical record |
| `chain_tx` | server | Transaction id of the on-chain write |
| `chain_status` | server | `pending`, `stored` or `failed` |

### 4.4 Hashing

The record, including its `record_id`, is written as canonical JSON: keys sorted, no spaces, UTF-8.
SHA-256 is then applied to that text. The same record always gives the same hash, and any change
gives a different one. (Insert one real record and its hash here, copied from `GET /audit`.)

### 4.5 The contract (`contracts/AuditLog.sol`)

| Item | Behaviour |
|---|---|
| `store(recordId, hash)` | Saves the hash with a timestamp; a second `store` for the same id is refused |
| `get(recordId)` | Returns the stored hash and timestamp |
| `count()` | Number of stored records |
| Event `RecordStored` | Emitted on every store |
| Change or delete | No function exists for it |

### 4.6 Local chain decision

| Option | Needs | Verdict |
|---|---|---|
| A: Hardhat | Node and a running node | Possible; set `CHAIN_URL` and `CONTRACT_ADDRESS` in `backend/.env` |
| **B: web3.py with eth-tester** | Python only | **Chosen:** runs on any demo computer and is enough for the demo |

### 4.7 Integrity check (`GET /audit/verify`)

For each record the backend recomputes the hash from the stored record, then compares it with the
stored hash and with the hash on the chain. Editing a record together with its stored hash is
still caught, because the chain value does not change.

| Status | Meaning |
|---|---|
| `ok` | Recomputed, stored and on-chain hashes all match |
| `mismatch` | One of them differs; the record id is named |
| `pending` | The record has not reached the chain yet |
| `chain_unreachable` | The chain could not be read |

### 4.8 When the chain is stopped

The record is saved to SQLite first with status `pending`. It is written to the chain when the chain
returns (`POST /audit/retry`). No record is lost, and the interface shows that the chain is not
reachable.

### 4.9 Endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | `/audit` | Validate, hash, save and store a record |
| GET | `/audit` | List records |
| GET | `/audit/verify` | Check every record against the chain |
| POST | `/audit/retry` | Write queued records to the chain |
| POST | `/audit/demo/tamper/{id}` | Demo only: alter a stored record |
| POST | `/audit/demo/chain/{on\|off}` | Demo only: simulate a stopped chain |

### 4.10 What the design does and does not prove

| Situation | Detected? |
|---|---|
| A stored record is edited | Yes |
| A record and its stored hash are both edited | Yes, the on-chain hash differs |
| The chain is stopped during approval | Handled: record queued, then stored |
| The backend restarts on the default test chain | Hashes are written back from SQLite (see limitations) |
| A record and its hash are edited while the backend is stopped, on the default chain | **Not detected** |

### 4.11 How it was tested

| Test | What it proves |
|---|---|
| `test_audit.py` | The same record gives the same hash |
| `test_audit_chain.py` (S10, S11, S14, restart) | Store and verify, tamper detected, queue and flush, re-anchor after restart |
| `test_audit_api.py`, `test_audit_hook.py`, `test_audit_integration.py` | The endpoints and the hook in the approval flow |
| `eval/audit_integrity_eval.py` | 20 records written, 5 tampered at random: 5 of 5 detected, 0 false alarms on 15 |

## 5. Evaluation summary

| # | Metric | Result | Source | Owner |
|---|---|---|---|---|
| 1 | Bug precision and recall | FILL after Member 1 confirms labels | `bug_results.csv` | Member 1 |
| 2 | Security precision and recall | FILL | `security_results.csv` | Member 1 |
| 3 | False-positive rate | FILL | `raw_scan.csv` | Member 1 |
| 4 | Fixes passing tests | FILL: copy from `eval/fix_results.summary.txt` | `fix_results*.csv` | Member 2 |
| 5 | Regression rate | FILL: same | same | Member 2 |
| 6 | Analysis time | FILL: from `raw_timing.csv` | `raw_timing.csv` | Member 1 |
| 7 | Approval-policy compliance | FILL: same as row 4 | summary files | Member 2 |
| 8 | Audit-record integrity | **5 of 5 tampered records detected; 0 false alarms on 15 untouched** | `eval/audit_results.csv` | Member 3 |

Write 3 to 4 sentences after the table: what is strong, what was missed and why (K01, K03, K09, K29),
and what the audit result shows. Copy each number from `docs/evaluation_results.md`, never from memory.

## 6. Limitations

| Limitation | Effect | Mitigation or note |
|---|---|---|
| The default test chain is in memory | Empty after a restart | The backend writes the hashes back from SQLite; use `CHAIN_URL` for a persistent chain |
| One approver, no login | The approver field is trusted | Future work: signed approvals |
| Python projects only | Other languages are not scanned | Stated scope |
| Free AI limits | One finding at a time, small snippets | Provider can be swapped |
| Small evaluation set | 7 sample projects plus one outside project | Results are indicative, not general |
| pip-audit needs internet | Dependency findings are skipped offline | Shown in the per-tool status |

## 7. Future work

| Idea | Value |
|---|---|
| VS Code extension | Findings and the approve step inside the editor |
| Persistent chain (Hardhat or a public testnet) | Independent proof that survives restarts |
| Several approvers or signed approvals | Stronger accountability |
| More languages | Wider use |