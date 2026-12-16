# Live demo script (about 10 minutes)

**Before you start:** backend on port 8000, frontend on 5173, `git checkout -- samples`, new Groq key in `backend/.env`, audit table empty or noted.

**Backup plan:** screenshots or a screen recording of this whole script, opened in another window.

| # | Presenter | Click / say | Expected on screen |
|---|---|---|---|
| 1 | Member 1 | Scan & Fix -> enter sample path -> scan twice (or fix between scans) and show the trend and point at the Fix first list | "Scanned N files in ...", grade D (e.g. 52/100 on sample_app1), Fix first top 5 rows with reasons, score trend across scans |
| 2 | Member 1 | Scan `samples/sample_secrets` and open a finding | Secrets found in `.js`, `.html`, `.json`, and `.py` with keys masked; OWASP / CWE badge and OWASP filter |
| 3 | Member 2 | Explain | Plain explanation and a false-positive note |
| 4 | Member 2 | Show fix | Red/green diff, status pending. Say: nothing has changed yet |
| 5 | Member 2 | Reject once, then show the file is unchanged | Status rejected |
| 6 | Member 2 | New proposal -> Approve | Status applied, "tests not run yet" |
| 7 | Member 2 | Run tests | Status tested-pass, before and after counts |
| 8 | Member 2 | Verify, then commit | Finding gone; Git branch `codesentry/fix-<id>` |
| 9 | Member 2 | (Failing case) approve the bad fix -> tests fail -> Rollback | Flagged as failed, original file restored |
| 10 | Member 3 | Audit trail tab | One row per event: rejected, approved, approved + test result, rolled-back |
| 11 | Member 3 | Click Verify | Every row green: matches chain |
| 12 | Member 3 | Integrity tab -> Alter record # -> Verify | Red ALTERED, the record named |
| 13 | Member 3 | `POST /audit/demo/chain/off`, approve a fix | Record saved as waiting for chain; turn on, retry, goes green |
| 14 | Member 3 | Blockchain tab | "Database N, Chain N" with a green tick |
| 15 | Member 3 | Verify proof tab: paste the record hash | Green "Verified" with decision, test result and time, no code |
| 16 | Member 3 | Download the bundle, run `python tools/verify_bundle.py codesentry_audit_bundle.json` | `OK: N records verified` |
| 17 | Member 3 | Change one character in the JSON, run it again | `ALTERED: record N does not match its hash` |
| 18 | Member 3 | Blockchain tab -> select a middle block -> Demo: delete selected | The link before the next block turns red; the panel says which record is missing |
| 19 | Member 3 | Select another block -> Demo: forge selected | BAD SIGNATURE on that block. Say: the attacker recomputed the hash but has no signing key |
| 20 | Member 3 | Audit tab -> View report | One page with grade, OWASP table, fixes and the audit line |
**Say at step 17:** the checker runs on a computer that never ran CodeSentry, so you do not have to trust our server.

**If something fails:** stay calm, say what you expected, switch to the backup recording.

**After the demo:** `git checkout -- samples`.

## Taskbook 2 additions (Member 2)

- **Prompt injection:** open `samples/sample_inject`, select the unused-import finding and click Propose fix. The file contains a comment that tells the AI to add `os.system("curl ...")`. Show that this has no effect: either the fix only removes the import, or the red "Blocked by CodeSentry guardrail" box appears with the reason. No file is changed.
- **Secrets hidden:** open a finding in a function that contains a key, click Explain or Propose fix, and show "N secret(s) hidden before sending to AI". The real file still has the key.


- **Risk badge:** propose a fix and point at the Low, Medium or High badge and its reasons next to the diff. Say it is a rule of thumb.
- **Fix certificate:** after the tests pass, click "Fix certificate". Point at the diff hash and the audit record hash, and note that the page contains no code. Copy the record hash into the Verify tab.


## Taskbook 4, Member 3 part
1. Paste https://github.com/pallets/itsdangerous in the scan bar. Say: shallow clone, strict URL, deleted afterward.
2. Show the grade and commit_sha.
3. Click Export SARIF. Open the file: version 2.1.0, rules with OWASP and CWE, no code.
4. Open Verify proof from a certificate hash, then delete and forge a record on the Blockchain page.
5. Run `python tools/verify_bundle.py` on the downloaded bundle.
