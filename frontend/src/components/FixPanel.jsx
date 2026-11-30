import { useEffect, useRef, useState } from "react";
import "./FixPanel.css";

const APPLIED = ["applied", "tested-pass", "tested-fail"];

function Counts({ label, run }) {
  if (!run) {
    return (
      <tr>
        <td>{label}</td>
        <td colSpan="4">not recorded</td>
      </tr>
    );
  }
  return (
    <tr>
      <td>{label}</td>
      <td>{run.status}</td>
      <td>{run.passed}</td>
      <td>{run.failed + run.errors}</td>
      <td>{run.duration_s}s</td>
    </tr>
  );
}

export default function FixPanel({ api, proposalId, status, onStatusChange }) {
  const [testReport, setTestReport] = useState(null);
  const [verifyResult, setVerifyResult] = useState(null);
  const [gitResult, setGitResult] = useState(null);
  const [rollbackMsg, setRollbackMsg] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const started = useRef(false);

  const post = (action) =>
    api(`/proposals/${proposalId}/${action}`, { method: "POST" });

  async function step(label, fn) {
    setBusy(label);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy("");
    }
  }

  const runTests = () =>
    step("test", async () => {
      const report = await post("test");
      setTestReport(report);
      onStatusChange(report.status);
    });

  const runVerify = () =>
    step("verify", async () => {
      setVerifyResult(await post("verify"));
    });

  const commit = () =>
    step("commit", async () => {
      setGitResult(await post("commit"));
    });

  const rollback = () =>
    step("rollback", async () => {
      const data = await post("rollback");
      setRollbackMsg(data.message);
      onStatusChange(data.status);
    });

  // Right after Approve: run the tests, then re-scan, with no extra clicks.
  useEffect(() => {
    if (status !== "applied" || started.current) return;
    started.current = true;
    (async () => {
      setBusy("test");
      try {
        const report = await post("test");
        setTestReport(report);
        onStatusChange(report.status);
        setBusy("verify");
        setVerifyResult(await post("verify"));
      } catch (e) {
        setError(e.message);
      } finally {
        setBusy("");
      }
    })();
    // eslint-disable-next-line
  }, []);

  if (status === "rolled-back") {
    return (
      <div className="fix-panel">
        <div className="success">
          <strong>↩ Rolled back.</strong>{" "}
          {rollbackMsg || "The original file was restored."}
        </div>
      </div>
    );
  }
  if (!APPLIED.includes(status)) return null;

  const t = testReport;
  let tone = "neutral";
  let headline = "";
  if (t) {
    if (t.status === "tested-pass") {
      tone = "good";
      headline = "✓ Tests pass after the fix";
    } else if (t.status === "tested-fail") {
      tone = "bad";
      headline = t.regression ? "✗ Regression: the fix broke a passing test" : "✗ Tests fail";
    } else {
      headline = "No tests found: this fix is NOT verified by tests";
    }
  }

  return (
    <div className="fix-panel">
      {error && <div className="error">{error}</div>}

      {!t && busy !== "test" && (
        <p className="note">Tests have not been run after the change yet.</p>
      )}
      {busy === "test" && <div className="info">Running the project's tests…</div>}
      {busy === "verify" && (
        <div className="info">Re-scanning to check the problem is gone…</div>
      )}

      {t && (
        <div className={`result ${tone}`}>
          <strong>{headline}</strong>
          <p>{t.message}</p>
          <table className="runs">
            <thead>
              <tr>
                <th></th>
                <th>Result</th>
                <th>Passed</th>
                <th>Failed</th>
                <th>Time</th>
              </tr>
            </thead>
            <tbody>
              <Counts label="Before the fix" run={t.before} />
              <Counts label="After the fix" run={t.after} />
            </tbody>
          </table>
          {t.after.output && (
            <details>
              <summary>Show test output</summary>
              <pre>{t.after.output}</pre>
            </details>
          )}
        </div>
      )}

      {verifyResult && (
        <div
          className={
            verifyResult.resolved === true
              ? "success"
              : verifyResult.resolved === false
              ? "warn"
              : "info"
          }
        >
          <strong>Re-scan:</strong> {verifyResult.message}
        </div>
      )}

      {gitResult && <div className="success">{gitResult.message}</div>}

      <div className="actions">
        <button className="btn" onClick={runTests} disabled={busy !== ""}>
          Run tests again
        </button>
        <button className="btn" onClick={runVerify} disabled={busy !== ""}>
          Re-scan
        </button>
        <button
          className="btn"
          onClick={commit}
          disabled={busy !== "" || status === "tested-fail" || gitResult !== null}
          title="Commit this fix on its own Git branch"
        >
          {busy === "commit" ? "Committing…" : "Commit to Git"}
        </button>
        <button className="btn reject" onClick={rollback} disabled={busy !== ""}>
          {busy === "rollback" ? "Rolling back…" : "Roll back"}
        </button>
      </div>
    </div>
  );
}