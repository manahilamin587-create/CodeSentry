# CodeSentry

**AI finds. The developer approves. Tests verify. Blockchain records.**

CodeSentry is a web app that checks any Python project on your computer for bugs and security problems, explains each problem in plain language, proposes a fix as a before-and-after diff, and changes nothing until you approve. After approval it applies the fix, runs the project's own tests, and writes a tamper-proof record of the decision to a local blockchain ledger.

![Scan and Fix page](docs/screenshots/scan.png)

## How it works

1. **Analyze.** Pick the folder of a Python project and click Scan. The parser lists files, imports and requirements. Bandit, Ruff, mypy and pip-audit run, and every result becomes one common finding.
2. **AI review.** Optionally, the AI reads one file at a time and adds problems the tools missed.
3. **Explain.** Open a finding. The AI explains what it is, why it matters and whether it may be a false positive.
4. **Show diff.** The AI rewrites only the function containing the problem. The diff is shown in red and green. Nothing has changed yet.
5. **Ask permission.** You approve or reject. Reject changes nothing.
6. **Modify.** On approve, the file hash is checked first (a changed file means the proposal is stale and is refused). Then only that function is replaced, and the original is saved for rollback.
7. **Test.** The project's own tests run. The result is shown as it is: pass, fail, or no tests found.
8. **Verify.** The scanners run again on the changed file. If tests fail, you can roll back in one click.
9. **Audit.** A record of the finding, diff hash, test result, decision and time is hashed with SHA-256, and the hash is stored by a smart contract on a local blockchain.
10. **Integrity check.** At any time the app recomputes each record's hash and compares it with the chain. A mismatch proves a record was altered.

## Requirements

- Windows with PowerShell
- Python 3 (check with `python --version`)
- Node.js and npm (check with `node --version`)
- Git
- A free Groq API key from https://console.groq.com (each team member should use their own)

## Setup (Windows, step by step)

### 1. Clone the repository

```powershell
git clone https://github.com/manahilamin587-create/CodeSentry.git
cd CodeSentry
```

### 2. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -r requirements-audit.txt
pip install py-evm --no-deps
Copy-Item .env.example .env
```
The audit and blockchain features need the two extra `pip install` lines. `py-evm` is installed with `--no-deps` because its optional `pysha3` part needs a C++ compiler on Windows and is not required.

If PowerShell says running scripts is disabled, run this once and activate again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Open `backend\.env` in an editor and fill in the values:

| Variable | Meaning |
|---|---|
| `LLM_API_KEY` | Your own Groq API key |
| `LLM_BASE_URL` | Leave as `https://api.groq.com/openai/v1` |
| `LLM_MODEL` | The model name to use (see the model list in the Groq console) |
| `CHAIN_URL` | Optional. A separate persistent chain; leave empty for the built-in test chain |
| `CONTRACT_ADDRESS` | Optional. Only needed with `CHAIN_URL` |

Never commit `.env`, an API key or `codesentry.db`. If a key is ever pasted in chat or committed, delete it in the Groq console and create a new one.

### 3. Frontend

Open a second PowerShell window:

```powershell
cd CodeSentry\frontend
npm install
```

## Run

You need two terminals.

**Terminal 1: backend** (from the `backend` folder, with the virtual environment active):

```powershell
uvicorn app.main:app --reload --port 8000
```

Check it at http://localhost:8000/docs. You should see the list of API endpoints.

**Terminal 2: frontend** (from the `frontend` folder):

```powershell
npm run dev
```

Open http://localhost:5173.

## Using the app

See the [user guide](docs/user_guide.md) for a walkthrough with screenshots. In short:

1. On **Scan & Fix**, type a project folder or click **Browse**, then click **Scan project**.
2. Click a finding, then **Explain** or **Propose fix**.
3. Review the diff and click **Approve and apply** or **Reject**.
4. Tests and a re-scan run automatically after an approved fix. You can **Roll back** at any time.
5. The **Audit trail** and **Integrity** tabs show the recorded decisions and check them against the chain.
6. The **Metrics** tab shows the evaluation results.

The `samples` folder contains small projects with planted bugs for trying the tool. After testing an approve on the samples, restore them so they stay buggy:

```powershell
git checkout -- samples
```

## Tests

From the `backend` folder with the virtual environment active:

```powershell
python -m pytest -q
```

## Evaluation

From the repository root, with the backend running:

```powershell
python eval\run_eval.py                      # scan every sample, 3 timed runs each
python eval\run_eval.py --ai-review          # also run the AI review (uses the AI key)
python eval\run_eval.py --outside "C:\path\to\project"   # add an outside project
python eval\label_results.py                 # label the raw results and compute the metrics
```

Results are written to the `eval` folder. The numbers and how each is measured are in [docs/metrics.md](docs/metrics.md).

## Project layout

```
CodeSentry/
  backend/          FastAPI app: parser, scanners, AI, fix runner, audit
  frontend/         React app (Vite)
  contracts/        Solidity audit contract
  samples/          Sample projects with planted bugs and an answer key
  eval/             Evaluation runner, labelling script and result CSVs
  docs/             Architecture, API, metrics, user guide, demo script
```

## Who owns what

| Member | Name | Part |
|---|---|---|
| Member 1 | Aleesha | Analysis and interface: scanning, parser, scanners, AI review, samples, accuracy metrics, Scan, Findings and Metrics pages, theme, README and API docs |
| Member 2 | Manahil Amin | Fix, test and Git: explain, diff, approve, apply, test runner, Git branch, rollback, re-scan, fix metrics |
| Member 3 | Umm e Aimen | Audit chain and reporting: audit records, smart contract, integrity check, Audit and Integrity pages, evaluation runner, architecture doc, report |

## Scope and limits

- Python projects only.
- Free-tier AI limits apply, so the tool works on one finding at a time with small code snippets. Only small snippets are sent to the AI provider, and the provider can be swapped in `.env`.
- The blockchain is a local test chain.
- A VS Code extension is future work.

## Documentation

- [User guide](docs/user_guide.md)
- [Architecture](docs/architecture.md)
- [API reference](docs/api.md)
- [Metrics](docs/metrics.md)
