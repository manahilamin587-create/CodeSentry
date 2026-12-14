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
    ok: { colour: "#1b7a3a", bg: "#e7f6ec", icon: "✓", title: "Verified" },
    altered: { colour: "#b3261e", bg: "#fdecea", icon: "✗", title: "Altered" },
    "not-found": { colour: "#555", bg: "#f2f2f2", icon: "?", title: "Not found" },
  };
  const s = result ? look[result.status] || look["not-found"] : null;

  return (
    <div className="panel" style={{ maxWidth: 760, margin: "0 auto" }}>
      <h2 style={{ marginTop: 0 }}>Verify a proof</h2>
      <p style={{ opacity: 0.8 }}>
        Paste a record hash (the full hash, or its first 12 characters). This page shows
        hashes, the decision and the test result only. It never shows code.
      </p>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          check(hash);
        }}
        style={{ display: "flex", gap: 8, flexWrap: "wrap" }}
      >
        <input
          value={hash}
          onChange={(e) => setHash(e.target.value)}
          placeholder="Record hash, e.g. 3fa9c1d2b4e6…"
          aria-label="Record hash"
          style={{ flex: "1 1 320px", padding: 10, fontFamily: "monospace" }}
        />
        <button type="submit" className="btn primary" disabled={busy || !hash.trim()}>
          {busy ? "Checking…" : "Verify"}
        </button>
      </form>

      {err && (
        <div role="alert" style={card("#b3261e", "#fdecea")}>{err}</div>
      )}

      {result && s && (
        <div style={card(s.colour, s.bg)} role="status">
          <div style={{ fontSize: 26, fontWeight: 700 }}>
            {s.icon} {s.title}
            {result.status === "altered" && result.record_id != null
              ? ` – record #${result.record_id}`
              : ""}
          </div>
          <div style={{ marginBottom: 8 }}>{result.message}</div>

          {result.status !== "not-found" && (
            <table style={{ borderCollapse: "collapse", width: "100%", color: "inherit" }}>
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
    <td style={{ padding: "4px 8px 4px 0", opacity: 0.75, whiteSpace: "nowrap", verticalAlign: "top" }}>
      {label}
    </td>
    <td
      style={{
        padding: "4px 0",
        fontFamily: mono ? "monospace" : "inherit",
        wordBreak: "break-all",
      }}
    >
      {value ?? "n/a"}
    </td>
  </tr>
);

const card = (colour, bg) => ({
  border: `2px solid ${colour}`,
  background: bg,
  color: colour,
  borderRadius: 10,
  padding: "14px 18px",
  margin: "16px 0",
});