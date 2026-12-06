"""DEMO DATA ONLY. Posts clearly labelled sample records to a running backend.

Run from the backend folder while uvicorn is running:  python seed_demo.py
Records use approver "demo-seed" and finding ids that start with "demo-".
Back up backend/codesentry.db first; restore it after the presentation.
"""
import hashlib
import json
import urllib.request
from datetime import datetime, timedelta, timezone

API = "http://127.0.0.1:8000"
now = datetime.now(timezone.utc)

# (days ago, finding, file, decision, test_result)
ROWS = [
    (6, "demo-bandit-B301-store.py-8", "store.py", "approved", "not-run"),
    (6, "demo-bandit-B301-store.py-8", "store.py", "approved", "pass"),
    (5, "demo-ruff-F401-utils.py-3", "utils.py", "approved", "not-run"),
    (5, "demo-ruff-F401-utils.py-3", "utils.py", "approved", "pass"),
    (4, "demo-bandit-B608-db.py-21", "db.py", "rejected", "not-run"),
    (4, "demo-bandit-B324-hash.py-12", "hash.py", "approved", "not-run"),
    (4, "demo-bandit-B324-hash.py-12", "hash.py", "approved", "fail"),
    (4, "demo-bandit-B324-hash.py-12", "hash.py", "rolled-back", "not-run"),
    (3, "demo-mypy-arg-api.py-40", "api.py", "approved", "not-run"),
    (3, "demo-mypy-arg-api.py-40", "api.py", "approved", "no-tests"),
    (2, "demo-bandit-B110-timer.py-14", "timer.py", "approved", "not-run"),
    (2, "demo-bandit-B110-timer.py-14", "timer.py", "approved", "pass"),
    (1, "demo-ai-INFO-LEAK-auth.py-8", "auth.py", "rejected", "not-run"),
    (1, "demo-pip-audit-requests", "requirements.txt", "approved", "not-run"),
    (1, "demo-pip-audit-requests", "requirements.txt", "approved", "pass"),
    (0, "demo-bandit-B105-config.py-2", "config.py", "approved", "not-run"),
    (0, "demo-bandit-B105-config.py-2", "config.py", "approved", "pass"),
]

for i, (days, finding, file, decision, tests) in enumerate(ROWS):
    when = (now - timedelta(days=days, minutes=i * 7)).isoformat(timespec="seconds")
    body = {
        "finding_id": finding, "file": file,
        "diff_hash": hashlib.sha256(f"demo-diff-{i}".encode()).hexdigest(),
        "test_result": tests, "decision": decision,
        "approver": "demo-seed", "timestamp": when,
    }
    req = urllib.request.Request(API + "/audit", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req) as r:
        print(r.status, finding, decision, tests)
print("Done. Open the Blockchain tab.")