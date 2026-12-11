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

**Say at step 12:** the hash of the stored record no longer matches the hash that was written when the decision was made.

**If something fails:** stay calm, say what you expected, switch to the backup recording.

**After the demo:** `git checkout -- samples`.