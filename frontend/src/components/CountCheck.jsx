import { useCallback, useEffect, useState } from "react";
import { verifyAudit } from "../api";

// G9: "Database N, Chain N" with a green tick; a mismatch shows in red.
export default function CountCheck({ refreshKey = 0 }) {
  const [rep, setRep] = useState(null);
  const [err, setErr] = useState("");

  const load = useCallback(async () => {
    try {
      setErr("");
      setRep(await verifyAudit());
    } catch (e) {
      setErr(e.message);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    verifyAudit()
      .then((data) => {
        if (cancelled) return;
        setErr("");
        setRep(data);
      })
      .catch((e) => {
        if (!cancelled) setErr(e.message);
      });
    return () => { cancelled = true; };
  }, [refreshKey]);

  if (err) return <div style={box("#ff8592", "rgba(255, 93, 108, 0.10)", "rgba(255, 93, 108, 0.45)")}>{err}</div>;
  if (!rep) return <div style={box("#94a3b8", "rgba(148, 163, 184, 0.08)", "rgba(148, 163, 184, 0.3)")}>Checking counts…</div>;

  const unknown = rep.count_match === null || rep.count_match === undefined;
  const good = rep.count_match === true;
  const colour = unknown ? "#94a3b8" : good ? "#4ade80" : "#ff8592";
  const bg = unknown
    ? "rgba(148, 163, 184, 0.08)"
    : good
    ? "rgba(34, 197, 94, 0.09)"
    : "rgba(255, 93, 108, 0.10)";
  const border = unknown
    ? "rgba(148, 163, 184, 0.3)"
    : good
    ? "rgba(34, 197, 94, 0.42)"
    : "rgba(255, 93, 108, 0.45)";
  const icon = unknown ? "?" : good ? "✓" : "✗";
  const word = unknown ? "Chain not reachable" : good ? "Counts match" : "Count mismatch";

  return (
    <div style={box(colour, bg, border)} role="status">
      <div style={{ fontSize: 12, textTransform: "uppercase", letterSpacing: "0.05em", opacity: 0.85 }}>Chain count check</div>
      <div style={{ fontSize: 22, fontWeight: 700, margin: "4px 0" }}>
        {icon} Database {rep.database_count ?? "?"}, Chain {rep.chain_count ?? "?"}
      </div>
      <div style={{ fontSize: 14 }}>
        {word}
        {rep.status === "count-mismatch" && rep.message ? ` – ${rep.message}` : ""}
      </div>
      <button className="btn" onClick={load} style={{ marginTop: 10 }}>Re-check</button>
    </div>
  );
}

const box = (colour, bg, border = colour) => ({
  border: `1px solid ${border}`,
  borderLeft: `4px solid ${colour}`,
  background: bg,
  color: colour,
  borderRadius: 12,
  padding: "14px 18px",
  margin: "14px 0",
});