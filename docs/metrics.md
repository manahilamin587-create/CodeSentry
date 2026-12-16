# Metrics (Member 1: analysis)

Measured on seven sample projects (sample_app1 to sample_app5, sample_clean and sample_pkg) with 33 planted problems plus one problem added after review (A01). Scanners: ruff, bandit, mypy and pip-audit, de-duplicated. The AI review is reported separately. Source: `eval/raw_scan.csv` and `eval/raw_timing.csv` from `eval/run_eval.py`, labelled by `eval/label_results.py` against `samples/known_bugs.md`. Results: `eval/bug_results.csv`, `eval/security_results.csv`, `eval/analysis_time.csv`, `eval/metrics_summary.md`.

| Metric | Scanners only | Scanners + AI review | Scanners including secrets scanner (8 samples) |
|---|---|---|---|
| Bug precision | 100.0% | 66.7% | 100.0% (12/12) |
| Bug recall | 85.7% | 100.0% | 85.7% (12/14) |
| Security precision | 86.4% | 84.6% | 88.5% (23/26) |
| Security recall | 85.0% | 100.0% | 91.3% (21/23) |
| False-positive rate | 8.8% | 23.4% | 7.9% (3/38) |

**Taskbook 2: Scanners including secrets scanner.** Re-running `eval/run_eval.py` (stored in `eval/raw_scan_secrets.csv` and `eval/raw_timing_secrets.csv`) with `secrets_scanner` registered and `samples/sample_secrets` (K34–K36) added: on the original 7 samples, security recall increases from 85.0% (17/20) to 90.0% (18/20) because `K03` (`API_KEY` in `sample_app1/config.py`) is now caught without AI review, with 87.0% (20/23) security precision and 8.6% (3/35) false-positive rate. Across all 8 sample projects (including `sample_secrets`), security recall is 91.3% (21/23), security precision is 88.5% (23/26), and false-positive rate is 7.9% (3/38), with 0 findings on `sample_clean`.

**Security score formula (F3).** `score(findings)` starts at `100`, subtracts `10` per `HIGH` finding, `5` per `MEDIUM` finding, and `1` per `LOW` finding, floored at `0`. Grades: `A` (`>= 90`), `B` (`75–89`), `C` (`60–74`), `D` (`40–59`), `F` (`< 40`). On `sample_app1`, the scan scores `52` (Grade `D`); on `sample_secrets`, `75` (Grade `B`); on `sample_clean`, `100` (Grade `A`).

**Taskbook 3: Secrets in other file types (G1).** Evaluated via `eval/secrets_files_eval.py` across 6 planted fake keys in `.js` (`app.js`, `aws.js`), `.html` (`index.html`), `.json` (`config.json`), `.env`, and `.yml` (`deploy.yml`) and saved in `eval/secrets_files_results.csv`: **found 6 of 6, keys visible in output: 0**. Note: 6 cases is a small test covering common configuration and web text files; it does not mean every secret format or language is covered.

**Taskbook 4: Second language JS/TS analysis (K1) & test-noise filtering (K3).** Evaluated via `eval/js_eval.py` (`eval/js_results.csv`): on `samples/sample_js/`, `eslint_scanner` detected **2 of 2** planted JS security issues (`no-eval` and `no-implied-eval`, both `HIGH`, mapped to `A03 Injection / CWE-95`), giving score `80` (`B`) with `0` errors from Python-only scanners (cleanly skipped). Evaluated via `eval/noise_reduction_eval.py` (`eval/noise_reduction.csv`): enabling `exclude_tests=True` on `sample_with_tests` removed **2 of 3** test-file findings (**66.7%** noise reduction, improving score `89 → 95`), while on `samples/sample_secrets` (whose `tests/` folder is clean) all 6 planted findings were preserved (`6 → 6`, skipping 2 test/config files).

Precision = findings that match the key / all findings. Recall = key rows found by at least one finding / all key rows. A finding matches a key row when file and category agree and the line is within one line. An AI finding that matches a key row already counted is a duplicate and is not counted.

**Bug precision.** The scanners reported 12 bug findings and all matched a planted bug; the clean sample produced none. With the AI review added, 7 more bug claims did not match a planted bug, mostly "this call might raise an exception" remarks, so precision falls to 66.7%.

**Bug recall.** The scanners missed the division by zero on an empty list and the file that is never closed. Ruff ran only the F and E9 rule families (unused imports, undefined names, syntax errors) and mypy checks types, not runtime values. The AI review found both.

**Security precision.** The scanners' three false positives are bandit import-level notices (B403 for pickle, B404 for subprocess twice); the dangerous call is already reported separately. The AI added one more doubtful claim (a missing-authentication remark).

**Security recall.** The scanners missed SQL built by concatenation on a line without SQL keywords, the hardcoded `API_KEY` (bandit's name patterns look for words like pass, secret and token) and the password read from the URL query string. The AI review found all three.

**False-positive rate.** 3 of 34 findings (8.8%) without the AI review, 11 of 47 (23.4%) with it. The AI review is a second opinion for the developer to check, which matches the approve-before-change design, not an automatic verdict.

**AI review.** 30 findings in the final run: 14 on the samples with an answer key (5 new true positives, 8 false positives and 1 duplicate) and 16 on itsdangerous, which has no key and is not scored. The review is not deterministic: earlier runs gave different counts, and an extra prompt rule against speculative "might raise" claims reduced them. It reported nothing on the clean sample. It takes about 10 seconds per file because of the rate-limit pause.

**Analysis time (scanners only, average of 3 runs, cold start).** mypy's cache is disabled, so every run starts from scratch and no scan leaves files in the project. Averages are 2.1 s for sample_app1 (6 files) and 3.1 to 4.6 s for the other samples (3 to 5 files); itsdangerous (15 files) takes 6.1 s. Time does not grow much with project size, because tool start-up dominates. `sample_app2` is the slowest (8.7 s on average, from 8.00 s to 9.71 s), probably because pip-audit looks up vulnerabilities online.

**Outside project (itsdangerous, 15 Python files).** 67 scanner findings: 2 in the library source (bandit: a SHA-1 use and a try/except/pass) and 65 in its tests (56 mypy strictness warnings from the project's own config and 9 bandit notices, mostly hardcoded test passwords). The AI review added 16 findings (13 in the source, 3 in the tests). The project has no answer key, so nothing is scored. Finding: scanning a tests folder produces noise.

**Limitations.** The key was written by the team, the samples are small, and planted bugs overstate real-world accuracy. AI results come from a single run. Timings depend on the machine and, for pip-audit, on the network.

## Tamper evaluation (Member 3)

Measured with `eval/run_tamper_eval.py` on a temporary database of 20 records and 10 changes: 4 edited fields, 3 deleted records (2 from the middle, 1 newest) and 3 swapped orders. Result: `eval/tamper_results.csv`. Three checks were compared. **Hash links** is the `/audit/verify` logic. **Count check** compares the database count with the chain count (G9). **Bundle** is `tools/verify_bundle.py` (G8), run on a bundle exported after the change and on a clean bundle edited after export.

| Change type | Cases | Hash links | Count check | Bundle (from changed database) | Bundle (edited after export) |
|---|---|---|---|---|---|
| Edited field | 4 | 4 | 0 | 4 | 4 |
| Deleted middle record | 2 | 2 | 2 | 2 | 2 |
| Deleted newest record | 1 | 0 | 1 | 1 | 1 |
| Swapped order | 3 | 3 | 0 | 3 | 3 |
| **Total** | **10** | **9** | **3** | **10** | **10** |
An untouched set of 20 records raised 0 false alarms in all four checks.

**Hash links.** They caught every edit, every swap and both deletions from the middle: the record after the gap no longer follows its predecessor, and its signature covers that link. They missed deleting the newest record, because no later record points to it. **Count check.** It caught exactly the 3 deletions and nothing else, so the two checks cover different attacks. **Bundle.** It caught all 10 because it also requires ids 1, 2, 3 without a gap, the right count and final hash, and compares the number of hashes the chain held at export with the number of stored records.

**Limitations.** 10 cases is a small sample, and the checks and the changes were written by the same person. The bundle's `prev_hash` links are built at export time from the current database, so a database changed consistently before export is caught only through the id gap and the chain count. A bundle in which every field, hash and link is rewritten consistently would pass the script, because the record signature (F8) is a shared secret, not a public-key signature, so anyone holding the key could forge a record

## Fix guardrails, AST upgrade, and model benchmark (Member 2)

- **AST guardrail evaluation (`eval/guardrail_eval.py`, `eval/guardrail_results.csv`, Taskbook 4 K4):** **dangerous blocked: 8 of 8, safe wrongly blocked: 0 of 4** (upgraded from 5/5 dangerous and 3/3 safe in Taskbook 2). The 12 cases now verify AST alias resolution (`from os import system`), dynamic imports (`__import__("os").system(...)`), removed `try/except` blocks, and allowing safe `subprocess.run(["echo", x], shell=False)` replacing `os.system`. Note: 12 hand-made cases verify the AST rules work as designed, not every possible code pattern.
- **Fix evaluation re-run with AST guardrails (`eval/run_fix_eval.py`, `eval/fix_results_security.csv`, model `openai/gpt-oss-120b`):** **27 of 30 (90.0%)** findings received a proposal (up from 26 of 30 / 86.7% before K4). The safe `os.system` → `subprocess.run([...], shell=False)` fix on `sample_app1/utils.py:6` (`B605`) that was previously blocked by the regex `"adds subprocess"` rule now proposes, passes tests (`tested-pass`), and resolves the finding. All 3 remaining refusals are secret-redaction refusals (`sample_app1/config.py:1`, `sample_app4/auth.py:1`, `sample_app4/auth.py:2`), with **0** guardrail false positives.
- **Test verification & approval compliance (`eval/fix_results_security.csv`):** **25 of 27 (92.6%)** proposed fixes passed their tests, **25 of 27 (92.6%)** resolved the original finding on re-scan, and **27 of 27 (100.0%)** complied with the approval policy (0 files modified before approval or after rejection). Two fixes (`7.4%` regression rate: `sample_pkg/src/inventory/stock.py:17` and `sample_app3/store.py:2`) broke existing unit tests and were flagged as `tested-fail` by the test runner, confirming why post-apply test verification remains necessary alongside AST guardrails.
- **Live model benchmark telemetry (`eval/model_benchmark.csv`, Taskbook 4 K5 / `GET /ai/metrics`):** Recorded during the 30-finding run on `openai/gpt-oss-120b`: `calls=30`, `avg_latency_s=2.18 s`, `total_tokens=17,911`, `proposals=30`, `guardrails_blocked=0`, `tests_passed=25`.

**Fix risk badge (Member 2, Taskbook 3)**

The risk level is calculated by fixed rules and tested with 3 unit cases (`test_risk.py`). The AI-written proof test (G6) was not built.
