import CountCheck from "../components/CountCheck";
import DownloadBundle from "../components/DownloadBundle";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "../api";
import "./BlockchainPage.css";

const COLORS = { ok: "#00e5a0", bad: "#ff5d6c", wait: "#f5b942", blue: "#38bdf8", grey: "#8a94a6" };
const DECISION_COLOR = { approved: COLORS.ok, rejected: COLORS.bad, "rolled-back": COLORS.wait };
const TEST_COLOR = { pass: COLORS.ok, fail: COLORS.bad, error: COLORS.bad, "no-tests": COLORS.wait, "not-run": COLORS.grey };
const BAD_STATUS = ["mismatch", "broken-link", "bad-signature"];
const isBad = (s) => BAD_STATUS.includes(s);
const STATUS_TEXT = {
  ok: "Matches the chain",
  mismatch: "ALTERED: does not match the chain",
  "broken-link": "BROKEN LINK: a record before this one was removed",
  "bad-signature": "BAD SIGNATURE: not made by CodeSentry",
};

const fmtTime = (ts) => {
  const d = new Date(ts);
  return isNaN(d) ? ts : d.toLocaleString();
};
const dayKey = (ts) => {
  const d = new Date(ts);
  return isNaN(d) ? "?" : d.toLocaleDateString(undefined, { month: "short", day: "numeric" });
};
const count = (items, key) => {
  const out = {};
  items.forEach((r) => { out[r[key]] = (out[r[key]] || 0) + 1; });
  return out;
};

function Bars({ data, colors }) {
  const max = Math.max(1, ...Object.values(data));
  return Object.entries(data).map(([k, v]) => (
    <div className="bc-row" key={k}>
      <span>{k}</span>
      <div className="bc-track"><div className="bc-fill" style={{ width: `${(v / max) * 100}%`, background: colors[k] || COLORS.blue }} /></div>
      <b>{v}</b>
    </div>
  ));
}

function Donut({ parts }) {
  const total = parts.reduce((s, p) => s + p.value, 0) || 1;
  const R = 38, C = 2 * Math.PI * R;
  const segments = parts
    .filter((p) => p.value > 0)
    .reduce((acc, p) => {
      const len = (p.value / total) * C;
      const prev = acc.length ? acc[acc.length - 1] : null;
      const offset = prev ? prev.offset + prev.len : 0;
      return [...acc, { ...p, len, offset }];
    }, []);
  return (
    <div className="bc-donut">
      <svg width="104" height="104" viewBox="0 0 104 104" role="img" aria-label="Records by chain status">
        <circle cx="52" cy="52" r={R} fill="none" stroke="rgba(127,140,160,.2)" strokeWidth="14" />
        {segments.map((p) => (
          <circle key={p.label} cx="52" cy="52" r={R} fill="none" stroke={p.color} strokeWidth="14"
            strokeDasharray={`${p.len} ${C - p.len}`} strokeDashoffset={-p.offset} transform="rotate(-90 52 52)" />
        ))}
        <text x="52" y="57" textAnchor="middle" fontSize="18" fontWeight="700" fill="currentColor">{total === 1 && !parts.some((p) => p.value) ? 0 : total}</text>
      </svg>
      <div className="bc-legend">
        {parts.map((p) => (<div key={p.label}><i style={{ background: p.color }} />{p.label}: {p.value}</div>))}
      </div>
    </div>
  );
}

export default function BlockchainPage() {
  const [records, setRecords] = useState([]);
  const [report, setReport] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [sel, setSel] = useState(null);

  const load = useCallback(async () => {
    setBusy(true);
    try {
      const [recs, rep] = await Promise.all([api("/audit"), api("/audit/verify")]);
      setRecords(recs);
      setReport(rep);
      setError("");
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    Promise.all([api("/audit"), api("/audit/verify")])
      .then(([recs, rep]) => {
        if (cancelled) return;
        setRecords(recs);
        setReport(rep);
        setError("");
      })
      .catch((e) => {
        if (!cancelled) setError(e.message);
      });
    return () => { cancelled = true; };
  }, []);

  const status = useMemo(() => {
    const m = {};
    (report?.results || []).forEach((r) => { m[r.record_id] = r.status; });
    return m;
  }, [report]);

  const info = useMemo(() => {
    const m = {};
    (report?.results || []).forEach((r) => { m[r.record_id] = r; });
    return m;
  }, [report]);

  const stored = records.filter((r) => r.chain_status === "stored").length;
  const pending = records.filter((r) => r.chain_status !== "stored").length;
  const altered = report ? report.mismatches.length : 0;

  const perDay = useMemo(() => {
    const d = {};
    records.forEach((r) => { const k = dayKey(r.timestamp); d[k] = (d[k] || 0) + 1; });
    return d;
  }, [records]);

  const last = records.slice(-7);
  const chosen = records.find((r) => r.record_id === sel) || last[last.length - 1];
  const cls = (id) => (isBad(status[id]) ? "bad" : status[id] === "ok" || !status[id] ? "" : "wait");

  const act = async (path) => {
    try {
      await api(path, { method: "POST" });
    } catch (e) {
      setError(e.message);
      return;
    }
    await load();
  };

  return (
    <div className="panel bc">
      <h2>Blockchain ledger</h2>
      <p className="bc-sub">Every decision is saved in the database. Only its SHA-256 fingerprint goes on the chain, so any later change is detected.</p>

      <div className="bc-steps">
        <div className="bc-step"><b>1. Record</b>Decision saved in SQLite</div>
        <div className="bc-step"><b>2. Hash</b>SHA-256 fingerprint</div>
        <div className="bc-step"><b>3. Chain</b>AuditLog contract stores the hash</div>
        <div className="bc-step"><b>4. Verify</b>Recompute and compare</div>
      </div>
      <CountCheck />
      <DownloadBundle />

      {error && <div className="error">{error}</div>}

      <div className="bc-toolbar">
        <button className="btn primary" onClick={load} disabled={busy}>{busy ? "Checking…" : "Refresh and verify"}</button>
        {report && (
          <span className={`bc-pill ${report.ok ? "ok" : "bad"}`}>
            {report.ok
              ? "All records match the chain"
              : report.mismatches.length > 0
                ? `${report.status === "mismatch" ? "ALTERED" : report.status === "bad-signature" ? "BAD SIGNATURE" : "BROKEN LINK"}: record ${report.mismatches.join(", ")}`
                : report.message || "Count mismatch"}
          </span>
        )}
        {report && <span className={`bc-pill ${report.chain_reachable ? "ok" : "wait"}`}>{report.chain_reachable ? "Chain reachable" : "Chain not reachable"}</span>}
        <button className="btn" onClick={() => chosen && act(`/audit/demo/delete/${chosen.record_id}`)} disabled={!chosen}>Demo: delete selected</button>
        <button className="btn" onClick={() => chosen && act(`/audit/demo/forge/${chosen.record_id}`)} disabled={!chosen}>Demo: forge selected</button>
        <button className="btn" onClick={() => chosen && act(`/audit/demo/tamper/${chosen.record_id}`)} disabled={!chosen}>Demo: edit selected</button>
      </div>

      <div className="bc-cards">
        <div className="bc-card"><div className="n">{records.length}</div><div className="l">Audit records</div></div>
        <div className="bc-card ok"><div className="n">{stored}</div><div className="l">Hashes on chain</div></div>
        <div className="bc-card wait"><div className="n">{pending}</div><div className="l">Waiting for chain</div></div>
        <div className={`bc-card ${altered ? "bad" : "ok"}`}><div className="n">{altered}</div><div className="l">Altered records</div></div>
      </div>

      <h3>Latest ledger entries</h3>
      {records.length === 0 ? (
        <p className="empty">No records yet. Approve or reject a fix to create one.</p>
      ) : (
        <>
          <div className="bc-chain">
            {last.map((r, i) => (
              <div key={r.record_id} style={{ display: "flex" }}>
                {i > 0 && (
                  <div
                    className="bc-link"
                    title={info[r.record_id]?.link === "broken" ? info[r.record_id].reason : "linked"}
                    style={info[r.record_id]?.link === "broken" ? { background: "#ff5d6c", height: 4 } : undefined}
                  />
                )}
                <button className={`bc-block ${cls(r.record_id)} ${chosen?.record_id === r.record_id ? "sel" : ""}`} onClick={() => setSel(r.record_id)}>
                  <div className="id">#{r.record_id}</div>
                  <div className="h">{r.record_hash.slice(0, 10)}…</div>
                  <div>{r.decision}</div>
                  <div style={{ opacity: 0.7 }}>prev {r.prev_hash ? r.prev_hash.slice(0, 6) + "…" : "none"}</div>
                  <div style={{ opacity: 0.7 }}>{isBad(status[r.record_id]) ? status[r.record_id].toUpperCase() : r.chain_status}</div>
                </button>
              </div>
            ))}
          </div>
          {chosen && (
            <div className="bc-detail">
              <dl>
                <dt>Record</dt><dd>#{chosen.record_id}{String(chosen.approver).startsWith("demo") && <span className="bc-demo">DEMO DATA</span>}</dd>
                <dt>Finding</dt><dd>{chosen.finding_id} ({chosen.file})</dd>
                <dt>Decision</dt><dd>{chosen.decision}, tests: {chosen.test_result}, by {chosen.approver}</dd>
                <dt>Time</dt><dd>{fmtTime(chosen.timestamp)}</dd>
                <dt>Record hash</dt><dd className="hash">{chosen.record_hash}</dd>
                <dt>Transaction</dt><dd className="hash">{chosen.chain_tx || "not on chain yet"}</dd>
                <dt>Previous hash</dt><dd className="hash">{chosen.prev_hash || "none (made before hash links)"}</dd>
                <dt>Signature</dt><dd>{info[chosen.record_id]?.signature || "not checked"}</dd>
                <dt>Check</dt><dd>{STATUS_TEXT[status[chosen.record_id]] || status[chosen.record_id] || "not checked"}{info[chosen.record_id]?.reason ? ` (${info[chosen.record_id].reason})` : ""}</dd>
              </dl>
            </div>
          )}

          <h3>Charts</h3>
          <div className="bc-grid">
            <div className="bc-panel"><h4>Chain status</h4>
              <Donut parts={[
                { label: "On chain", value: stored - altered > 0 ? stored - altered : 0, color: COLORS.ok },
                { label: "Altered", value: altered, color: COLORS.bad },
                { label: "Waiting", value: pending, color: COLORS.wait },
              ]} />
            </div>
            <div className="bc-panel"><h4>Decisions</h4><Bars data={count(records, "decision")} colors={DECISION_COLOR} /></div>
            <div className="bc-panel"><h4>Test results</h4><Bars data={count(records, "test_result")} colors={TEST_COLOR} /></div>
            <div className="bc-panel"><h4>Records per day</h4><Bars data={perDay} colors={{}} /></div>
          </div>
        </>
      )}
    </div>
  );
}