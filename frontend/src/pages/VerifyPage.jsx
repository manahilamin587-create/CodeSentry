import { useCallback, useEffect, useState } from "react";
import { lookupAudit } from "../api";

// G7: anyone holding a record hash (for example from a fix certificate) can check it here.
// Reads ?verify=<hash> from the page address and checks it on load (handoff H5).
function readInitialVerifyHash() {
  try {
    return new URLSearchParams(window.location.search).get("verify") || "";
  } catch {
    return "";
  }
}

export default function VerifyPage() {
  const [initialHash] = useState(readInitialVerifyHash);
  const [hash, setHash] = useState(initialHash);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const check = useCallback(async (value) => {
    const h = (value || "").trim();
    if (!h) return;
    setBusy(true);
    setErr("");
    try {
      setResult(await lookupAudit(h));
    } catch (e) {
      setResult(null);
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    const h = initialHash.trim();
    if (!h) return;
    let cancelled = false;
    lookupAudit(h)
      .then((data) => {
        if (cancelled) return;
        setErr("");
        setResult(data);
      })
      .catch((e) => {
        if (cancelled) return;
        setResult(null);
        setErr(e.message);
      });
    return () => { cancelled = true; };
  }, [initialHash]);

  const look = {
    ok: { colour: "#4ade80", bg: "rgba(34, 197, 94, 0.09)", border: "rgba(34, 197, 94, 0.42)", icon: "✓", title: "Verified" },
    altered: { colour: "#ff8592", bg: "rgba(255, 93, 108, 0.10)", border: "rgba(255, 93, 108, 0.45)", icon: "✗", title: "Altered" },
    "not-found": { colour: "#cbd5e1", bg: "rgba(148, 163, 184, 0.08)", border: "rgba(148, 163, 184, 0.32)", icon: "?", title: "Not found" },
  };
  const s = result ? look[result.status] || look["not-found"] : null;

  return (
    <div className="panel" style={{ maxWidth: 820, margin: "0 auto" }}>
      <h2 style={{ marginTop: 0 }}>Verify a proof</h2>
      <p className="empty" style={{ marginBottom: 16 }}>
        Paste a record hash (the full hash, or its first 12 characters). This page shows
        hashes, the decision and the test result only. It never shows code.
      </p>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          check(hash);
        }}
        style={{ display: "flex", gap: 10, flexWrap: "wrap" }}
      >
        <input
          value={hash}
          onChange={(e) => setHash(e.target.value)}
          placeholder="Record hash, e.g. 3fa9c1d2b4e6…"
          aria-label="Record hash"
          style={{ flex: "1 1 320px", padding: "11px 14px", fontFamily: "var(--mono)" }}
        />
        <button type="submit" className="btn primary" disabled={busy || !hash.trim()}>
          {busy ? "Checking…" : "Verify"}
        </button>
      </form>

      {err && (
        <div role="alert" style={card("#ff8592", "rgba(255, 93, 108, 0.10)", "rgba(255, 93, 108, 0.45)")}>{err}</div>
      )}

      {result && s && (
        <div style={card(s.colour, s.bg, s.border)} role="status">
          <div style={{ fontSize: 24, fontWeight: 700, marginBottom: 4 }}>
            {s.icon} {s.title}
            {result.status === "altered" && result.record_id != null
              ? ` – record #${result.record_id}`
              : ""}
          </div>
          <div style={{ marginBottom: 14, color: "var(--text)" }}>{result.message}</div>

          {result.status !== "not-found" && (
            <table style={{ borderCollapse: "collapse", width: "100%", color: "var(--text)" }}>
              <tbody>
                {row("Record", `#${result.record_id}`)}
                {row("Decision", result.decision)}
                {row("Test result", result.test_result)}
                {row("File", result.file)}
                {row("Time", result.timestamp
                  ? `${new Date(result.timestamp).toLocaleString()} (${result.timestamp})`
                  : "")}
                {row("Chain status", result.chain_status)}
                {row("Record hash", result.record_hash, true)}
                {row("Hash now", result.recomputed_hash, true)}
                {row("Hash on chain", result.chain_hash || "not available", true)}
                {row("Diff hash", result.diff_hash, true)}
                {row("Signature", result.signature_check || "n/a")}
              </tbody>
            </table>
          )}
        </div>
      )}
    </div>
  );
}

const row = (label, value, mono = false) => (
  <tr>
    <td style={{ padding: "7px 14px 7px 0", color: "var(--muted)", borderBottom: "1px solid var(--border)", whiteSpace: "nowrap", verticalAlign: "top", fontSize: "0.86rem" }}>
      {label}
    </td>
    <td
      style={{
        padding: "7px 0",
        borderBottom: "1px solid var(--border)",
        fontFamily: mono ? "var(--mono)" : "inherit",
        fontSize: mono ? "0.84rem" : "0.9rem",
        wordBreak: "break-all",
      }}
    >
      {value ?? "n/a"}
    </td>
  </tr>
);

const card = (colour, bg, border = colour) => ({
  border: `1px solid ${border}`,
  borderLeft: `4px solid ${colour}`,
  background: bg,
  color: colour,
  borderRadius: 12,
  padding: "18px 20px",
  margin: "18px 0 4px",
});