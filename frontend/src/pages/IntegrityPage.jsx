import { useState } from "react";
import { api } from "../api";

const LABEL = {
  ok: "OK",
  mismatch: "ALTERED",
  "broken-link": "BROKEN LINK",
  "bad-signature": "BAD SIGNATURE",
  pending: "Waiting for chain",
  chain_unreachable: "Chain not reachable",
};
const CLASS = {
  ok: "status-ok",
  mismatch: "status-bad",
  "broken-link": "status-bad",
  "bad-signature": "status-bad",
  pending: "status-wait",
  chain_unreachable: "status-wait",
};

export default function IntegrityPage() {
  const [report, setReport] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [tamperId, setTamperId] = useState("");

  const verify = async () => {
    setBusy(true);
    try {
      setReport(await api("/audit/verify"));
      setError("");
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const tamper = async () => {
    try {
      await api(`/audit/demo/tamper/${Number(tamperId)}`, { method: "POST" });
      await verify();
    } catch (e) {
      setError(e.message);
    }
  };

  return (
    <div className="panel">
      <h2>Integrity check</h2>
      <p>Recomputes every record's hash and compares it with the blockchain.</p>
      <div className="actions">
        <button className="btn primary" onClick={verify} disabled={busy}>
          {busy ? "Checking…" : "Verify all records"}
        </button>
      </div>
      {error && <div className="error">{error}</div>}
      {report && (
        <>
          <div className={report.ok ? "success" : "error"}>
            {report.ok
              ? `All ${report.checked} records match the chain.`
              : report.message || `ALTERED record(s): ${report.mismatches.join(", ")}`}
          </div>
          <table className="audit-table">
            <thead><tr><th>#</th><th>Status</th><th>Reason</th></tr></thead>
            <tbody>
              {report.results.map((r) => (
                <tr key={r.record_id}>
                  <td>{r.record_id}</td>
                  <td className={CLASS[r.status] || "status-bad"}>{LABEL[r.status] || r.status}</td>
                  <td>{r.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
      <h3>Tamper demo</h3>
      <div className="scan-bar">
        <input type="number" placeholder="Record #" value={tamperId} onChange={(e) => setTamperId(e.target.value)} />
        <button className="btn" onClick={tamper} disabled={!tamperId}>Alter this record</button>
      </div>
    </div>
  );
}