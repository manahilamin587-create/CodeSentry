# Viva checklist

Tick a row only when its files are merged to `main` **and** the demo step works on a fresh clone.
Every member must be able to explain every row, not only their own.

Team: Member 1 = Aleesha  Member 2 = Manahil Amin  Member 3 = Umm-e-Aimen

## A. Evaluation items (taskbook section 8)

| # | Item | What we must show | Built by | Proof in the repo | Demo step | Done |
|---|---|---|---|---|---|---|
| 1 | Problem and idea | One-line idea and the 10-step flow, explained without notes | Member 3 leads, all explain | `docs/architecture.md` | explain aloud | [ ] |
| 2 | Analysis on any project | Scan of a project outside the repo with four tools and AI review; clear errors; per-tool status | Member 1 | `backend/app/scanners`, `backend/app/parser` | 1, 2 | [ ] |
| 3 | Explanation and fix proposal | Plain explanation, diff, syntax check, nothing changed before approval | Member 2 | `backend/app/ai` | 3, 4 | [ ] |
| 4 | Human approval and safety | Approve, reject, stale-proposal refusal, path guard, prompt-injection defence | Member 2 | `backend/app/ai/applier.py`, tests | 5, 6 | [ ] |
| 5 | Test verification and rollback | Tests run after apply, failure flagged, rollback restores the file exactly | Member 2 | `backend/app/runner` | 7, 9 | [ ] |
| 6 | Git integration | Branch and commit per applied fix; revert | Member 2 | `backend/app/gitops.py` | 8 | [ ] |
| 7 | Blockchain audit | Record hashed with SHA-256, stored by the contract, listed in the app | Member 3 | `contracts/AuditLog.sol`, `backend/app/audit` | 10, 11 | [ ] |
| 8 | Integrity check | Tampering detected and the record named | Member 3 | `GET /audit/verify`, Integrity page | 12 | [ ] |
| 9 | Evaluation | Eight metrics measured and explained; one second AI model compared | Members 1, 2, 3 | `docs/metrics.md`, `docs/evaluation_results.md`, `eval/` | show the table | [ ] |
| 10 | Interface and demo | All pages, dark theme, rehearsed demo with backup plan | Member 1 (theme, Scan, Findings, Metrics); Member 3 (Audit pages, demo) | `frontend/`, `docs/demo_script.md` | full run | [ ] |
| 11 | Documentation | README that works on a fresh clone, API docs, report | Member 1 (README, API, user guide); Members 1 and 2 (report parts); Member 3 (architecture, assembles report) | `README.md`, `docs/` | fresh-clone test | [ ] |

## B. Member 3 scenarios

| # | Scenario | Expected result | Automated test | Priority | Done |
|---|---|---|---|---|---|
| S10 | Record a decision on the chain, then verify | Hash stored; integrity check shows ok | `test_s10_record_then_verify_ok` | Must pass | [ ] |
| S11 | Edit a stored record, then verify | Check fails and names the record | `test_s11_tamper_then_verify_names_record`, `test_s11_tamper_with_both_record_and_its_hash_is_still_caught` | Must pass | [ ] |
| S14 | Chain stopped while approving | "Chain not reachable"; record queued, not lost | `test_s14_chain_down_record_is_queued_then_flushed` | If time | [ ] |
| extra | Backend restarted | Stored hashes written back to the chain | `test_restart_re_anchors_stored_hashes` | extra | [ ] |

Run them: `python -m pytest backend/tests -k audit -v` (all must pass).

## C. Member 3 checks, with the command to prove each

| Claim | How to show it |
|---|---|
| Same record always gives the same hash | `python -m pytest backend/tests/test_audit.py -v` |
| Chain stores and returns a hash | `python -m pytest backend/tests/test_audit_chain.py -v` |
| Tampering is detected: 5 of 5, 0 false alarms | `python eval/audit_integrity_eval.py` then `type eval\audit_results.csv` |
| Evaluation runner is safe | `python -m pytest backend/tests/test_eval_runner.py -v` |
| Samples unchanged after any run | `git status` shows nothing under `samples/` |
| No key or database committed | `git ls-files` lists no `.env` and no `*.db` |

## D. Questions the supervisor may ask (Member 3 answers)

| Question | Short answer |
|---|---|
| Why a blockchain? | A database can be edited silently. A stored hash that no function can change gives an independent value to compare with. |
| What does the chain add that a database does not? | A hash that cannot be edited or deleted, with a timestamp, so tampering with the database copy is detectable. |
| What exactly is stored on the chain? | Only the SHA-256 hash and a timestamp, never the code or the record contents. |
| How is the hash made? | Canonical JSON (keys sorted, no spaces, UTF-8) of the record including its id, then SHA-256. |
| How do you detect tampering? | Recompute the hash from the stored record and compare it with the stored hash and the on-chain hash. A mismatch names the record. |
| What if someone edits the record and its stored hash? | The on-chain hash still differs, so it is still caught. |
| What if the chain is stopped? | The record is saved first and queued as pending. Retry writes it later. Nothing is lost. |
| What are the limits? | The default test chain is in memory. After a restart the backend writes the hashes back from SQLite, so independent proof lasts only while the backend runs or when a persistent chain is used. |
| Is code sent to the cloud? | Only small snippets go to the AI provider, which can be swapped. |
| Why human approval? | An unreviewed AI change can break working code; the developer decides, tests verify, the chain records it. |

## Questions for Taskbook 3 (Member 3)

| Question | Answer |
|---|---|
| Why does an offline check matter? | The proof can be checked on a computer that never ran CodeSentry, without trusting our server. |
| What does the public verify page reveal? | Hashes, decision, test result, time and chain status. No code, because the audit record does not contain any. |
| What does the count check add over hash links? | It catches deleted records.In my evaluation hash links caught the 2 deletions from the middle but missed the newest record, and the count check caught all 3 deletions.
| Why does the chain restart from the database? | The default test chain lives in memory. At startup the stored hashes are written back from the database. |
| What are the honest limits? | An in-memory test chain; a deletion made while the backend is off is not seen; the signature is a shared secret (HMAC), not a public-key signature; 10 test cases is small; the bundle's links are built at export time. |
| What does the bundle check beyond hash links? | Id gaps, the count, a final hash and the chain's count at export. In my evaluation it caught 10 of 10. |
## D2. Hash links, signatures and report (Taskbook 2)

| Question | Short answer |
|---|---|
| What does linking records add? | Each record holds the hash of the one before it, so deleting or reordering a record breaks a link and the page shows where. |
| Why is the signature over the hash and the previous hash? | So nobody can rewrite a link without the key. Without it, a deleted record could be hidden by editing the next one's link. |
| What does the signature not prove? | Who made the record. It is a shared secret, so it proves a program with the key made it. |
| Why did you not put prev_hash inside the record hash? | The proof bundle and its offline checker recompute that hash without it. Changing it would break them for every new record. |
| What is in the report? | Grade, OWASP categories, fix statuses and the audit result. Counts and ids only, no code and no key. |
## E. Before the demo

| Check | Done |
|---|---|
| Backend on port 8000 and frontend on 5173 | [ ] |
| New Groq key in `backend/.env` (never in Git) | [ ] |
| `git checkout -- samples` run | [ ] |
| Audit table empty, or its state noted | [ ] |
| Backup recording of the whole demo open in another window | [ ] |
| Rehearsed twice on a fresh clone | [ ] |


## Taskbook 4, Member 3 answers
- Safe GitHub scanning: strict https://github.com/owner/repo only; `--depth 1`; `--` before the URL; `GIT_TERMINAL_PROMPT=0` and a 60 s timeout; isolated `cs_repo_*` folder; no repo scripts run; always deleted in `finally`.
- SARIF over CSV: SARIF 2.1.0 is the industry standard read by GitHub Code Scanning, VS Code and CI tools. CSV is only for people and spreadsheets.
- Secrets: SARIF never includes code snippets, and secrets are masked in messages.
- Measured: itsdangerous 15.6 s (71 findings), click 18.9 s (1644 findings); SARIF valid on 2 samples, 0 leaks.

## F. Sign-off

| Member | Can explain every row | Date |
|---|---|---|
| Member 1 | [ ] | |
| Member 2 | [ ] | |
| Member 3 | [ ] | |