# CodeSentry

**AI finds. The developer approves. CodeSentry guards the AI. Tests verify. Blockchain records. And anyone can check the proof.**

CodeSentry is a web app that checks Python and JavaScript/TypeScript projects (from a local folder or a public GitHub URL, plus secrets across common text/config files) for bugs and security problems, visualizes module dependencies with an interactive graph, filters test noise via `.codesentryignore` and `Exclude tests/`, tags findings with OWASP Top 10 & CWE badges, computes an A–F security score and trend, highlights the top 5 "Fix first" findings, explains each problem in plain language, redacts secrets before AI calls, blocks unsafe AI fixes with AST-based guardrails, benchmarks AI latency/tokens, exports HTML and SARIF 2.1.0 security reports, and changes nothing until you approve. After approval it applies the fix atomically, runs the project's tests, issues a printable Fix certificate (hashes only), and writes a hash-linked, HMAC-signed record to a local blockchain ledger that anyone can verify online or offline.

![Scan and Fix page](docs/screenshots/scan.png)

## How it works

1. **Analyze.** Pick a local project folder or paste a public GitHub URL (`POST /scan-repo`), optionally toggle **Exclude tests/** (plus `.codesentryignore` rules), and click Scan. Python scanners (Bandit, Ruff, mypy, pip-audit), JS/TS scanners (ESLint, npm audit), and the multi-file secrets scanner (`.py`, `.js`, `.jsx`, `.ts`, `.tsx`, `.html`, `.css`, `.json`, `.yml`, `.yaml`, `.txt`, `.cfg`, `.ini`, `.env`) run concurrently, tag OWASP/CWE badges, score the project A–F, rank the top 5 "Fix first" items, build the interactive module dependency graph, record the score trend, and support HTML (`GET /report`) and SARIF 2.1.0 (`GET /report/sarif`) exports.
2. **AI review.** Optionally, the AI reads one Python file at a time (with prompt-injection markers and redacted secrets) and adds problems the tools missed.
3. **Explain.** Open a finding. The AI explains what it is, why it matters and whether it may be a false positive.
4. **Guard & show diff.** Secrets are masked as `[REDACTED]` before AI calls; AST-based fix guardrails block dangerous changes (including aliases and dynamic imports) while recording live model latency/token benchmark telemetry (`GET /ai/metrics`); a Fix risk badge (Low/Medium/High) and red/green diff are shown. Nothing changes yet.
5. **Ask permission.** You approve or reject. Reject changes nothing.
6. **Modify.** On approve, the file hash is checked first (stale proposals are refused), then only that function is replaced atomically and the original is saved for rollback.
7. **Test & certify.** The project's own tests run. Passing fixes can open a printable Fix certificate (`GET /proposals/{id}/certificate`) containing hashes, counts, and a `?verify=` link (no source code).
8. **Verify.** The scanners re-run on the changed file, and rollback is one click.
9. **Audit.** A hash-linked (`prev_hash`), HMAC-SHA256-signed record of the finding, diff hash, test result, decision, and time is stored in SQLite and on the local `AuditLog` smart contract.
10. **Verify proof online or offline.** Check chain links, signatures, and database-vs-chain counts on **Integrity** / **Blockchain**, look up any hash on **Verify proof** (no login), or download the JSON proof bundle and run `python tools/verify_bundle.py <bundle.json>` on any computer.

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
| `CODESENTRY_SIGNING_KEY` | Optional. Shared HMAC-SHA256 secret for signing audit records (auto-generated into `backend/.audit_signing_key` if omitted) |
| `CODESENTRY_DEMO_MODE` | Optional (`true` by default). Set to `false` to disable `/audit/demo/*` endpoints |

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

1. On **Scan & Fix**, enter a local project folder, click **Browse**, or paste a public GitHub URL, optionally enable **Exclude tests/**, then click **Scan project**.
2. Click a finding, then **Explain** or **Propose fix**.
3. Review the diff and click **Approve and apply** or **Reject**.
4. Tests and a re-scan run automatically after an approved fix. You can **Roll back** at any time.
5. On **Findings**, filter results or click **Export CSV** / **Export SARIF** (`GET /report/sarif`).
6. The **Audit trail** and **Integrity** tabs show the recorded decisions and check them against the chain.
7. The **Metrics** tab shows the evaluation results and the live **AI model benchmark** table (`GET /ai/metrics`).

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
  tools/            Standalone offline proof bundle verifier (verify_bundle.py)
  docs/             Architecture, API, metrics, user guide, demo script
```

## Who owns what

| Member | Name | Part |
|---|---|---|
| Member 1 | Aleesha | Analysis and interface: scanning, parser, scanners, AI review, samples, accuracy metrics, Scan, Findings and Metrics pages, theme, README and API docs |
| Member 2 | Manahil Amin | Fix, test and Git: explain, diff, approve, apply, test runner, Git branch, rollback, re-scan, fix metrics |
| Member 3 | Umm e Aimen | Audit chain and reporting: audit records, smart contract, integrity check, Audit and Integrity pages, evaluation runner, architecture doc, report |

## Scope and limits

- Static analysis supports Python and JavaScript/TypeScript projects (plus secrets across common text/config files); AI fix proposals and automated pytest verification target Python projects.
- Free-tier AI limits apply, so the tool works on one finding at a time with small code snippets. Only small snippets are sent to the AI provider, and the provider can be swapped in `.env`.
- The blockchain is a local test chain.
- A VS Code extension is future work.

## Documentation

- [User guide](docs/user_guide.md)
- [Architecture](docs/architecture.md)
- [API reference](docs/api.md)
- [Metrics](docs/metrics.md)
