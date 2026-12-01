# Evaluation folder

Everything here is measured, never estimated. A number goes into `docs/metrics.md` only when its CSV is in this folder.

## Files

| File | Owner | What it holds |
|---|---|---|
| `audit_integrity_eval.py` -> `audit_results.csv` | Member 3 | 20 records written, 5 tampered at random: detected, missed, false alarms |
| `run_eval.py` | Member 3 | One command that runs a sample through the backend and writes raw CSVs |
| `run_fix_eval.py` -> `fix_results.csv`, `fix_results.summary.txt` | Member 2 | Propose, approve, test, verify on each finding |
| `bug_results.csv`, `security_results.csv` | Member 1 | Scanner/AI output labelled against `samples/known_bugs.md` |

## Common result format (agreed columns)

Every raw CSV starts with these columns, so one chart can read all of them. Extra columns go after them.

| Column | Meaning |
|---|---|
| `project` | Folder name, e.g. `sample_app1` |
| `finding` | Finding id, e.g. `bandit-B608-db.py-3` |
| `tool` | bandit, ruff, mypy, pip-audit or ai-review |
| `expected` | `yes` if the answer key lists it, else `no` |
| `found` | `yes` if CodeSentry reported it, else `no` |
| `time` | Seconds for that step |
| `test_result` | pass, fail, no-tests, not-run or error |

Labels used when marking rows: **TP** (found and expected), **FP** (found, not expected), **FN** (expected, not found).

## How to run

From the repo root, with the backend venv active:

```
python eval/audit_integrity_eval.py        # writes eval/audit_results.csv
python eval/run_fix_eval.py                # Member 2
git checkout -- samples                    # restore the buggy samples after any run
```

## Rules

- Run only on `samples/` or the agreed outside project.
- Always restore the samples afterwards.
- Never edit a CSV by hand except the labelling columns.

## Raw files written by `run_eval.py` (Member 3)

| File | Rows | Used by |
|---|---|---|
| `raw_scan.csv` | One row per finding, plus one row per answer-key item nobody found. Extra columns after the agreed ones: `key_id`, `category`, `rule_id`, `file`, `line`, `severity`, `suggested_label` (TP, FP or FN from an automatic match; Member 1 checks it) | Member 1 labels it into `bug_results.csv` and `security_results.csv` |
| `raw_timing.csv` | One row per project and timed run (3 runs by default) | Analysis-time metric |
| `raw_pipeline.csv` | Only with `--fix N`: propose, approve, test and rollback seconds and the test result | Step timings for the report |

Run it: `python eval/run_eval.py`. Options: `--samples NAME...`, `--runs 3`, `--ai-review`, `--fix N`, `--outside "path"`.
The runner only accepts folders inside `samples/` or one given with `--outside`. Fix steps run on temporary copies, so samples are never changed.