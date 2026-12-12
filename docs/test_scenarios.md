# Test scenarios (Taskbook 3)

All earlier scenarios (S1 to S24 from Taskbooks 1 and 2) must still pass.

| # | Owner | What you do | Expected result | Status | Date |
|---|---|---|---|---|---|
| S25 | Member 1 | Scan `samples/sample_secrets/` with a fake key in a `.js` file and an `.html` file | Both are found as secrets; the key never appears in the message or snippet | Pass (`test_secrets_other_files.py`) | 2026-12-11 |
| S26 | Member 1 | Scan the same project twice, fix something in between, scan again | History shows three scans, and the grade trend moves the right way | Pass (`test_history.py`) | 2026-12-11 |
| S27 | Member 1 | Scan a project with mixed severities | The Fix first list shows at most 5 items, HIGH and secrets first, each with a reason | Pass (`test_priority.py`) | 2026-12-11 |
| S28 | Member 2 | Open a HIGH finding in a project without tests, then a LOW finding in a project with tests | The first shows a red High badge with reasons, the second a green Low badge | Pending | — |
| S29 | Member 2 | Take a fix to tested-pass and open its certificate; then try a pending proposal | The certificate has the hashes, counts and statuses but no code and no diff; the pending one returns 409 | Pending | — |
| S30 | Member 2 (stretch) | In a project without tests, generate a proof test | The test fails before the fix and passes after; if it passes before the fix, it is discarded | Pending | — |
| S31 | Member 3 | Look up a real record hash, an altered one and a random one | `ok`, `altered`, `not-found`, in that order | Pending | — |
| S32 | Member 3 | Download the bundle and run `python tools/verify_bundle.py`; then change one character and run it again | `OK: N records verified`, then `ALTERED` naming the record | Pending | — |
| S33 | Member 3 | Delete the newest audit record in a database copy and open the Blockchain page | A red count mismatch, for example "Database 49, Chain 50" | Pending | — |

## Member 3 scenarios (Taskbook 3)

| # | Owner | What you do | Expected result | Result |
|---|---|---|---|---|
| S31 | Member 3 | Look up a real record hash, an altered one and a random one | ok, altered, not-found, in that order | <Pass/Fail, 12 Dec 2026> |
| S32 | Member 3 | Download the bundle and run `python tools/verify_bundle.py`; change one character and run it again | `OK: N records verified`, then `ALTERED` naming the record | <Pass/Fail, 12 Dec 2026> |
| S33 | Member 3 | Delete the newest audit record in a database copy and open the Blockchain page | A red count mismatch, for example "Database 49, Chain 50" | <Pass/Fail, 12 Dec 2026> |