| Metric | Scanners only | Scanners + AI review |
|---|---|---|
| Bug precision | 100.0% | 66.7% |
| Bug recall | 85.7% | 100.0% |
| Security precision | 86.4% | 84.6% |
| Security recall | 85.0% | 100.0% |
| False-positive rate | 8.8% | 23.4% |

AI review rows: 30 (5 new true positives, 8 false positives, 1 duplicates of a problem already counted, 16 on projects without an answer key).

Analysis time per project (scanners only):

| Project | Python files | Runs | Avg s | Min s | Max s | Findings |
|---|---|---|---|---|---|---|
| sample_app1 | 6 | 3 | 2.11 | 1.93 | 2.32 | 9 |
| sample_app2 | 3 | 3 | 8.71 | 8.00 | 9.71 | 6 |
| sample_app3 | 3 | 3 | 3.16 | 3.12 | 3.19 | 6 |
| sample_app4 | 3 | 3 | 3.17 | 2.99 | 3.31 | 6 |
| sample_app5 | 3 | 3 | 4.62 | 4.42 | 4.87 | 4 |
| sample_clean | 3 | 3 | 3.10 | 2.99 | 3.27 | 0 |
| sample_pkg | 5 | 3 | 3.17 | 3.14 | 3.21 | 3 |
| itsdangerous | 15 | 3 | 6.12 | 5.93 | 6.41 | 67 |

83 row(s) are marked REVIEW (no answer key) and are not counted.
