# Evaluation results

Every number below comes from a CSV in `eval/`. The method for each metric is in `docs/metrics.md`.
Samples: `sample_app1` to `sample_app5`, `sample_pkg`, `sample_clean` (124 Python lines in the scanned
sample files, 7 projects). Answer key: `samples/known_bugs.md` (35 planted items).

| # | Metric | Result | Source file | Owner |
|---|---|---|---|---|
| 1 | Bug precision / recall | 12 TP, 0 FP, 2 FN: precision 100.0%, recall 85.7% (FILL: Member 1 confirms labels) | `eval/raw_scan.csv` -> `bug_results.csv` | Member 1 |
| 2 | Security precision / recall | 19 TP, 3 FP, 2 FN: precision 86.4%, recall 90.5% (FILL: Member 1 confirms labels) | `eval/raw_scan.csv` -> `security_results.csv` | Member 1 |
| 3 | False-positive rate | 3 of 34 findings = 8.8% (FILL: Member 1 confirms) | `eval/raw_scan.csv` | Member 1 |
| 4 | Fixes passing tests | gpt-oss-120b: 30 of 30 (100%); qwen3.8-27b: 26 of 28 proposed (92.9%) | `eval/fix_results.csv`, `fix_results_qwen.csv` | Member 2 |
| 5 | Regression rate | gpt-oss-120b: 0 of 30 (0%); qwen: 2 of 28 (7.1%) | same | Member 2 |
| 6 | Analysis time | Average 3.71 s per project over 3 runs (range 2.07 s to 8.90 s; `sample_app2` is slowest) | `eval/raw_timing.csv` | Member 1 |
| 7 | Approval-policy compliance | 100% (30 of 30; qwen 28 of 28) | `eval/fix_results.summary.txt` | Member 2 |
| 8 | Audit-record integrity | 5 of 5 tampered records detected; 0 false alarms on 15 untouched | `eval/audit_results.csv` | Member 3 |

Outside project: FILL (name, size in files and lines, findings count, labelled by Member 1).

## What the numbers mean
**Audit integrity.** 20 records were written and 5 chosen at random (ids 2, 3, 5, 14, 18) were altered.
The check named all 5 and raised no alarm on the other 15. It compares the recomputed hash with both the
stored hash and the hash on the chain, so editing a record together with its stored hash is also caught.

**What the scanners missed (4 items, with the AI review off).** K01 (`sample_app1/db.py` line 3), K03
(`config.py` line 2), K09 (`bugs.py` line 9) and K29 (`sample_app5/files.py` line 16). FILL: Member 1 explains why.
K29 is labelled in the key as "classic tools may miss this".

**Extra findings (3).** Bandit B404 (`sample_app1/utils.py`, `sample_app4/auth.py`) and B403
(`sample_app3/store.py`) are low-level "import of a risky module" notices, not planted bugs.
FILL: Member 1 decides whether they count as false positives.

## Limitations
- The default test chain is in memory; after a restart the backend writes the stored hashes back to it.
  Someone who edits a record and its stored hash while the backend is stopped would not be detected unless
  a persistent chain is used (`CHAIN_URL`, `CONTRACT_ADDRESS`).
- Scanner numbers here are from automatic matching against the answer key (line within 1, same category).
  They are final only after Member 1 checks the labels.
- Analysis time depends on the computer and on pip-audit needing internet.