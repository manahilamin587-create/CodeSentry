import { useEffect, useState } from "react";
import { api } from "../api";
import "./AuditPage.css";

const LABEL = {
  ok: "✓ matches chain",
  mismatch: "✗ ALTERED",
  pending: "waiting for chain",
  chain_unreachable: "chain not reachable",
};
const CLASS = {
  ok: "status-ok",
  mismatch: "status-bad",
  pending: "status-wait",
  chain_unreachable: "status-wait",
};
const fmtTime = (ts) => {
  const d = new Date(ts);
  return isNaN(d) ? ts : d.toLocaleString();
};
export default function AuditPage() {
  const [records, setRecords] = useState([]);
  const [checks, setChecks] = useState({}); // record_id -> status from /audit/verify
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = () =>
    api("/audit")
      .then((data) => {
        setRecords(data);
        setError("");
      })
      .catch((e) => setError(e.message));

  const verify = async () => {
    setBusy(true);
    try {
      const report = await api("/audit/verify");
      const map = {};
      report.results.forEach((r) => {
        map[r.record_id] = r.status;
      });
      setChecks(map);
      setError("");
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  return (
    <div className="panel">
      <h2>Audit trail</h2>
      {error && <div className="error">{error}</div>}
      {!error && records.length === 0 && (
        <p className="empty">No audit records yet. Approve or reject a fix to create one.</p>
      )}
      {records.length > 0 && (
        <table className="audit-table">
          <thead>
            <tr>
              <th>#</th>
              <th>Time</th>
              <th>Finding</th>
              <th>Decision</th>
              <th>Tests</th>
              <th>Hash</th>
              <th>Check</th>
            </tr>
          </thead>
          <tbody>
            {records.map((r) => (
              <tr key={r.record_id}>
                <td>{r.record_id}</td>
                <td title={r.timestamp}>{new Date(r.timestamp).toLocaleString()}</td>
                <td>{r.finding_id}</td>
                <td><span className={`cs-badge ${r.decision}`}>{r.decision}</span></td>
                <td><span className={`cs-badge ${r.test_result}`}>{r.test_result}</span></td>
                <td className="hash" title={r.record_hash}>
                  {r.record_hash.slice(0, 12)}…
                </td>
                <td className={CLASS[checks[r.record_id]] || ""}>
                  {LABEL[checks[r.record_id]] || "not checked"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <div className="actions">
        <button className="btn" onClick={load}>
          Refresh
        </button>
        <button className="btn primary" onClick={verify} disabled={busy || records.length === 0}>
          {busy ? "Checking…" : "Verify"}
        </button>
      </div>
    </div>
  );
}