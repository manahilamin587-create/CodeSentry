# CodeSentry user guide

This guide walks through one complete session: scanning a project, reviewing a finding, approving a fix, checking the tests, and looking at the audit record. For installation and start-up, see the [README](../README.md).

Before you start, make sure the backend (port 8000) and the frontend (port 5173) are both running, then open http://localhost:5173.

## 1. Scan a project

![Scan and Fix page](screenshots/scan.png)

1. On the **Scan & Fix** tab, type the full path of a Python project in the box, for example `D:\projects\my-app`. You can also click **Browse** to pick a folder, or click one of the **Recent** buttons to reuse a project you scanned before.
2. Click **Scan project**.

When the scan finishes, the **Findings** panel shows a summary line, for example "Scanned 1 Python file(s) in D:\testpro", followed by the status of every tool:

- **ran**: the tool ran, with the number of findings it reported.
- **skipped**: the tool did not run, with the reason (for example, pip-audit is skipped when the project has no `requirements.txt`).
- **failed**: the tool could not run, with the reason.

This means zero findings is never ambiguous: you can always see which tools actually checked the project.

If the folder does not exist, is a file, or contains no Python files, a plain message explains it and nothing is scanned.

## 2. Look through the findings

Each finding card shows its severity (HIGH, MEDIUM or LOW), the rule, the tool that reported it, the file and line, and a short message.

Use the **Severity**, **Tool** and **Category** filters and the **Sort by** menu to narrow the list. The line "Showing 3 of 3" tells you how many findings match.

The **Findings** tab shows the same results as a table. Click a row to see the code snippet, and use **Export CSV** to save the filtered list.

## 3. Ask the AI for a second opinion (optional)

Click **AI review**. The AI reads the project one file at a time (about 10 seconds per file because of the free-tier rate limit) and adds problems the scanners missed. These findings are marked with the tool name `ai-review` and include review notes.

The AI review is a second opinion, not a verdict: it can be wrong, and some of its suggestions are false positives. If it finds nothing, the page says "Everything looks fine".

## 4. Understand a finding

![Explanation and proposed fix](screenshots/fix.png)

Click a finding. The right-hand panel shows its details and two buttons.

Click **Explain**. The AI answers four questions:

- **What** the problem is.
- **Why it matters.**
- **Chance of false positive.**
- **Evidence** from the code.

## 5. Review and approve a fix

Click **Propose fix**. The AI rewrites only the function that contains the problem, and the panel shows the change as a diff: lines starting with `-` in red are removed, lines starting with `+` in green are added. The proposal has the status **pending**. Nothing in your project has changed yet.

Then you decide:

- **Approve and apply**: the file is checked first. If it was edited after the proposal was made, the fix is refused as stale and nothing changes. Otherwise only that function is replaced, and the original is saved for rollback.
- **Reject**: nothing changes, and the decision is recorded.

## 6. Check the result

![Test and re-scan result](screenshots/tests.png)

After you approve, CodeSentry runs the project's own tests and then re-scans the changed file, with no extra clicks:

- **Tests pass after the fix** (green): the fix did not break the tests.
- **Tests fail** (red): the fix broke something. If the tests passed before the fix, it is flagged as a regression.
- **No tests found**: the fix is not verified by tests. Success is never assumed.

The table compares the test run before and after the fix, with passed and failed counts and the time. **Show test output** displays the full pytest output.

The **Re-scan** result tells you whether the original problem is gone and whether new findings appeared.

Buttons under the result:

- **Run tests again** and **Re-scan** repeat those steps.
- **Commit to Git** commits the fix on its own branch, if the project is a Git repository.
- **Roll back** restores the original file exactly, byte for byte.

## 7. Audit trail and integrity

![Audit trail](screenshots/audit.png)

Every decision (approve, reject, test result, rollback) creates an audit record containing the finding, the hash of the diff, the test result, the decision and the time. The record is hashed with SHA-256 and the hash is stored on the blockchain.

- The **Audit trail** tab lists the records. Click **Verify** to compare each one with the chain: green means it matches, red means it was altered.
- The **Integrity** tab runs the same check and names any altered record. The **Tamper demo** lets you alter a stored record on purpose, so you can see the check fail and point at it.

## 8. Metrics

The **Metrics** tab shows how well the tool performs: bug and security precision and recall, false-positive rate and analysis time, with and without the AI review. Metrics that have not been measured yet say "not measured yet". The definitions and the honest discussion of each number are in [metrics.md](metrics.md).

## Tips

- Always review the diff before approving. The AI can be wrong.
- Test your own project's tests first: a project with failing or missing tests cannot show you whether a fix is safe.
- The tool only supports Python files for automatic fixes.
- If the AI says it is rate limited or has no key, nothing is changed. Wait a minute, or check `LLM_API_KEY` in `backend\.env`.
- If you try the tool on the `samples` folder, restore the sample projects afterwards with `git checkout -- samples`.
