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

  if (err) return <div style={box("#b3261e", "#fdecea")}>{err}</div>;
  if (!rep) return <div style={box("#555", "#f2f2f2")}>Checking counts…</div>;

  const unknown = rep.count_match === null || rep.count_match === undefined;
  const good = rep.count_match === true;
  const colour = unknown ? "#555" : good ? "#1b7a3a" : "#b3261e";
  const bg = unknown ? "#f2f2f2" : good ? "#e7f6ec" : "#fdecea";
  const icon = unknown ? "?" : good ? "✓" : "✗";
  const word = unknown ? "Chain not reachable" : good ? "Counts match" : "Count mismatch";

  return (
    <div style={box(colour, bg)} role="status">
      <div style={{ fontSize: 13, opacity: 0.8 }}>Chain count check</div>
      <div style={{ fontSize: 22, fontWeight: 700 }}>
        {icon} Database {rep.database_count ?? "?"}, Chain {rep.chain_count ?? "?"}
      </div>
      <div style={{ fontSize: 14 }}>
        {word}
        {rep.status === "count-mismatch" && rep.message ? ` – ${rep.message}` : ""}
      </div>
      <button onClick={load} style={{ marginTop: 8 }}>Re-check</button>
    </div>
  );
}

const box = (colour, bg) => ({
  border: `2px solid ${colour}`,
  background: bg,
  color: colour,
  borderRadius: 10,
  padding: "12px 16px",
  margin: "12px 0",
});