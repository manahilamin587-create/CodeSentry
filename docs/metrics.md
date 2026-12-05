# Metrics (Member 1: analysis)

Measured on six sample projects with 33 planted problems plus one problem added after review (A01). Scanners: ruff, bandit, mypy and pip-audit, de-duplicated. The AI review is reported separately. Source: `eval/raw_scan.csv` and `eval/raw_timing.csv` from `eval/run_eval.py`, labelled by `eval/label_results.py` against `samples/known_bugs.md`. Results: `eval/bug_results.csv`, `eval/security_results.csv`, `eval/analysis_time.csv`.

| Metric | Scanners only | Scanners + AI review |
|---|---|---|
| Bug precision | 100.0% | 70.0% |
| Bug recall | 85.7% | 100.0% |
| Security precision | 86.4% | 84.6% |
| Security recall | 85.0% | 100.0% |
| False-positive rate | 8.8% | 21.7% |

Precision = findings that match the key / all findings. Recall = key rows found by at least one finding / all key rows. A finding matches a key row when file and category agree and the line is within one line. An AI finding that matches a key row already counted is a duplicate and is not counted.

**Bug precision.** The scanners reported 12 bug findings and all matched a planted bug; the clean sample produced none. With the AI review added, 6 more bug claims did not match a planted bug, mostly "this call might raise an exception" remarks, so precision falls to 70%.

**Bug recall.** The scanners missed the division by zero on an empty list and the file that is never closed. Ruff ran only the F and E9 rule families (unused imports, undefined names, syntax errors) and mypy checks types, not runtime values. The AI review found both.

**Security precision.** The scanners' three false positives are bandit import-level notices (B403 for pickle, B404 for subprocess twice); the dangerous call is already reported separately. The AI added a few more doubtful claims (for example a missing-authentication remark).

**Security recall.** The scanners missed SQL built by concatenation on a line without SQL keywords, the hardcoded `API_KEY` (bandit's name patterns look for words like pass, secret and token) and the password read from the URL query string. The AI review found all three.

**False-positive rate.** 3 of 34 findings (8.8%) without the AI review, 21.7% with it. The AI review is a second opinion for the developer to check, which matches the approve-before-change design, not an automatic verdict.

**AI review.** 13 findings in the final run: 5 new true positives, 7 false positives and 1 duplicate. The review is not deterministic: earlier runs gave 15 to 18 findings, and an extra prompt rule against speculative "might raise" claims reduced the count. It reported nothing on the clean sample. It takes about 10 seconds per file because of the rate-limit pause.

**Analysis time (scanners only, average of 3 runs).** Most projects take 2.7 to 3.6 seconds for 3 to 6 Python files; start-up cost dominates, so time does not grow with project size. `sample_app2` varied from 6.1 to 27.3 seconds (average 13.4), probably because pip-audit looks up vulnerabilities online.

**Outside project (itsdangerous, 15 Python files).** 70 findings, 2 in the library source (a SHA-1 use and a try/except/pass) and 68 in its tests, mostly mypy strictness warnings from the project's own config and hardcoded test passwords. It has no answer key, so it is not scored. Finding: scanning a tests folder produces noise.

**Limitations.** The key was written by the team, the samples are small, and planted bugs overstate real-world accuracy. AI results come from a single run.