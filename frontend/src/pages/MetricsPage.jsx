import { ACCURACY, TIMES, EIGHT, SECURITY_PROOF_METRICS } from "../data/metrics";

function Bar({ value, max = 100, kind }) {
  const pct = Math.min(100, (value / max) * 100);
  return (
    <div className="bar-track">
      <div className={`bar-fill ${kind}`} style={{ width: `${pct}%` }} />
    </div>
  );
}

export default function MetricsPage() {
  const maxTime = Math.max(...TIMES.map((t) => t.avg));
  return (
    <div className="panel">
      <h2>Metrics</h2>
      <p className="empty">Measured on the sample projects; itsdangerous is an outside project with no answer key.</p>

      <table className="audit-table metrics-table">
        <thead>
          <tr><th>Metric</th><th>Owner</th><th>Result</th></tr>
        </thead>
        <tbody>
          {EIGHT.map((m) => (
            <tr key={m.name}>
              <td>{m.name}</td>
              <td>{m.owner}</td>
              <td className={m.result ? "" : "status-wait"}>{m.result ?? "not measured yet"}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h3>Security &amp; proof upgrades (Taskbooks 2 &amp; 3)</h3>
      <table className="audit-table metrics-table">
        <thead>
          <tr><th>Metric</th><th>Owner</th><th>Result</th></tr>
        </thead>
        <tbody>
          {SECURITY_PROOF_METRICS.map((m) => (
            <tr key={m.name}>
              <td>{m.name}</td>
              <td>{m.owner}</td>
              <td className={m.result ? "" : "status-wait"}>{m.result ?? "not measured yet"}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h3>Accuracy: scanners only vs scanners + AI review</h3>
      <div className="legend">
        <span><i className="dot scanners" /> Scanners only</span>
        <span><i className="dot ai" /> Scanners + AI review</span>
      </div>
      {ACCURACY.map((a) => (
        <div className="bar-row" key={a.name}>
          <div className="bar-label">{a.name}</div>
          <div className="bar-pair">
            <Bar value={a.scanners} kind="scanners" />
            <Bar value={a.ai} kind="ai" />
          </div>
          <div className="bar-values">
            {a.scanners.toFixed(1)}% / {a.ai.toFixed(1)}%
          </div>
        </div>
      ))}

      <h3>Analysis time per project (average of 3 runs, scanners only)</h3>
      {TIMES.map((t) => (
        <div className="bar-row" key={t.project}>
          <div className="bar-label">{t.project} ({t.files} files)</div>
          <div className="bar-pair">
            <Bar value={t.avg} max={maxTime} kind="scanners" />
          </div>
          <div className="bar-values">{t.avg.toFixed(2)} s</div>
        </div>
      ))}
    </div>
  );
}