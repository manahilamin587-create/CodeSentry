| Metric | Scanners only | Scanners + AI review |
|---|---|---|
| Bug precision | 100.0% | 66.7% |
| Bug recall | 85.7% | 100.0% |
| Security precision | 86.4% | 84.6% |
| Security recall | 85.0% | 100.0% |
| False-positive rate | 8.8% | 23.4% |

AI review rows: 30 (5 new true positives, 8 false positives, 1 duplicates of a problem already counted).

Analysis time per project (scanners only):

| Project | Python files | Runs | Avg s | Min s | Max s | Findings |
|---|---|---|---|---|---|---|
| sample_app1 | 6 | 3 | 2.83 | 2.29 | 3.28 | 9 |
| sample_app2 | 3 | 3 | 5.64 | 3.01 | 10.37 | 6 |
| sample_app3 | 3 | 3 | 1.19 | 1.14 | 1.26 | 6 |
| sample_app4 | 3 | 3 | 1.23 | 1.11 | 1.35 | 6 |
| sample_app5 | 3 | 3 | 1.18 | 1.11 | 1.28 | 4 |
| sample_clean | 3 | 3 | 1.10 | 1.06 | 1.15 | 0 |
| sample_pkg | 5 | 3 | 1.37 | 1.12 | 1.82 | 3 |
| itsdangerous | 15 | 3 | 2.48 | 1.50 | 4.43 | 67 |

83 row(s) are marked REVIEW (no answer key) and are not counted.
