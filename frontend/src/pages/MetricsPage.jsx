import { useEffect, useState } from "react";
import { getAiMetrics } from "../api";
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
  const [aiMetrics, setAiMetrics] = useState([]);

  useEffect(() => {
    let cancelled = false;
    getAiMetrics()
      .then((rows) => {
        if (!cancelled && Array.isArray(rows)) setAiMetrics(rows);
      })
      .catch(() => {});
    return () => { cancelled = true; };
  }, []);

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

      <h3>Security, guardrails &amp; proof upgrades (Taskbooks 2–4)</h3>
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

      <h3>Live AI model benchmark (K5)</h3>
      {aiMetrics.length === 0 ? (
        <p className="empty">No live AI calls recorded in this database yet (see evaluated CSV summary above).</p>
      ) : (
        <table className="audit-table metrics-table">
          <thead>
            <tr>
              <th>Model</th>
              <th>Calls</th>
              <th>Avg latency</th>
              <th>Total tokens</th>
              <th>Proposals</th>
              <th>Guardrails blocked</th>
              <th>Tests passed</th>
            </tr>
          </thead>
          <tbody>
            {aiMetrics.map((m) => (
              <tr key={m.model}>
                <td><code>{m.model}</code></td>
                <td>{m.calls}</td>
                <td>{Number(m.avg_latency_s).toFixed(2)} s</td>
                <td>{m.total_tokens}</td>
                <td>{m.proposals}</td>
                <td>{m.guardrails_blocked}</td>
                <td>{m.tests_passed}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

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