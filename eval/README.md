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