# Conventions

## Folders
- backend/app/parser, scanners, ai/reviewer.py: Member 1
- backend/app/ai (client, context, explainer, fixer, applier), runner/, gitops.py, db.py: Member 2
- backend/app/audit, contracts/, eval/, frontend App.jsx and pages/Audit+Integrity: Member 3
- Shared (small commits, pull first): backend/app/main.py, models/finding.py, README.md, docs/, frontend/src/App.jsx
- Never edit another member's folder. Open an issue titled "Change request: file, what and why".

## Naming
- Python: snake_case files and functions. React components: PascalCase.jsx. Branches: member-1, member-2, member-3.

## Commits
- One short line saying what and why, e.g. "Add audit hashing with determinism test".
- Commit small and often. Push your branch every day.

## Never commit
- .env, API keys, codesentry.db, or any private path such as C:\Users\<name>\...
- If a key is ever pasted in chat or committed, delete it in the Groq console and create a new one.

## Merging
- All work reaches main through a pull request with one review. Pull main into your branch before opening it.