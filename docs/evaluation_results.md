# Evaluation results

Every number comes from a file in `eval/`. Methods are in `docs/metrics.md`.
Samples: seven projects (`sample_app1` to `sample_app5`, `sample_pkg`, `sample_clean`), 26 Python files, 286 lines.
Answer key: `samples/known_bugs.md`, 34 planted problems (K01 to K33, plus A01 added after review).
Outside project: `itsdangerous` (15 Python files), which has no answer key.

## The eight metrics

| # | Metric | Result | Source | Owner |
|---|---|---|---|---|
| 1 | Bug precision and recall | Scanners only: precision 100.0% (12 of 12 findings), recall 85.7% (12 of 14 key items). With AI review: precision 66.7%, recall 100.0% | `bug_results.csv`, `metrics_summary.md` | Member 1 |
| 2 | Security precision and recall | Scanners only: precision 86.4% (19 of 22), recall 85.0% (17 of 20). With AI review: precision 84.6%, recall 100.0% | `security_results.csv`, `metrics_summary.md` | Member 1 |
| 3 | False-positive rate | Scanners only: 3 of 34 findings = 8.8%. With AI review: 11 of 47 = 23.4% | `metrics_summary.md` | Member 1 |
| 4 | Fixes passing tests | gpt-oss-120b: 30 of 30 (100%). qwen3.8-27b: 26 of 28 (92.9%) | `fix_results*.summary.txt` | Member 2 |
| 5 | Regression rate | gpt-oss-120b: 0 of 30 (0%). qwen3.8-27b: 2 of 28 (7.1%) | same | Member 2 |
| 6 | Analysis time (scanners only) | 2.1 s to 8.7 s average per sample project (mean 4.0 s over the seven); `itsdangerous` 6.1 s | `analysis_time.csv` | Member 1 |
| 7 | Approval-policy compliance | 100% (30 of 30; qwen 28 of 28) | `fix_results*.summary.txt` | Member 2 |
| 8 | Audit-record integrity | 5 of 5 tampered records detected; 0 false alarms on 15 untouched | `audit_results.csv` | Member 3 |

## What the numbers mean
- **Scanners miss five key items:** division by zero on an empty list (K09), a file never closed (K29), SQL built by concatenation (K01), a hardcoded API key (K03) and a password read from the URL (A01). The AI review found all five.
- **The three scanner false positives** are Bandit import-level notices (B403 once, B404 twice); the risky call is already reported separately.
- **The AI review raises recall but lowers precision** (more speculative claims), so its findings are a second opinion for the developer, which matches approve-before-change.
- **The runner's `TP 31` counts findings;** three pip-audit findings belong to one key item (K15), so 31 matching findings cover 29 key items.
- **Audit integrity:** 20 records were written and 5 chosen at random were altered. The check named all 5 and raised no alarm on the other 15. It compares the recomputed hash with both the stored hash and the on-chain hash, so editing a record and its stored hash is also caught.

## Outside project
`itsdangerous`: 67 scanner findings (2 in the library source, 65 in its tests) and 16 more from the AI review. Nothing is scored, because there is no answer key. Scanning a tests folder produces noise.

## Limitations
- The key was written by the team and the samples are small, so planted-bug accuracy overstates real-world accuracy.
- AI-review results come from one run and are not deterministic.
- Analysis time depends on the computer and on pip-audit's network lookups.
- The default test chain is in memory and is rebuilt from SQLite after a restart. Editing a record and its stored hash while the backend is stopped would not be detected unless a persistent chain is used (`CHAIN_URL`, `CONTRACT_ADDRESS`).