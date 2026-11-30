import { useEffect, useState } from "react";
import { api } from "../api";

export default function AuditPage() {
  const [records, setRecords] = useState([]);
  const [error, setError] = useState("");

  const load = () =>
    api("/audit")
      .then((data) => {
        setRecords(data);
        setError("");
      })
      .catch((e) => setError(e.message));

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
            </tr>
          </thead>
          <tbody>
            {records.map((r) => (
              <tr key={r.record_id}>
                <td>{r.record_id}</td>
                <td>{r.timestamp}</td>
                <td>{r.finding_id}</td>
                <td>{r.decision}</td>
                <td>{r.test_result}</td>
                <td className="hash" title={r.record_hash}>
                  {r.record_hash.slice(0, 12)}…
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
      </div>
    </div>
  );
}