import { useState } from "react";
import "./App.css";
import useScanSession from "./hooks/useScanSession";
import ScanPage from "./pages/ScanPage";
import FindingsPage from "./pages/FindingsPage";
import AuditPage from "./pages/AuditPage";
import IntegrityPage from "./pages/IntegrityPage";

const TABS = [
  { id: "scan", label: "Scan & Fix" },
  { id: "findings", label: "Findings" },
  { id: "audit", label: "Audit trail" },
  { id: "integrity", label: "Integrity" },
];

export default function App() {
  const session = useScanSession(); // lives here so tabs keep their state
  const [tab, setTab] = useState("scan");

  return (
    <div className="app">
      <div className="header">
        <h1>CodeSentry</h1>
        <p>AI finds. The developer approves. Tests verify. Blockchain records.</p>
      </div>

      <nav className="tabs">
        {TABS.map((t) => (
          <button
            key={t.id}
            className={`tab ${tab === t.id ? "active" : ""}`}
            onClick={() => setTab(t.id)}
          >
            {t.label}
          </button>
        ))}
      </nav>

      <div style={{ display: tab === "scan" ? "block" : "none" }}>
        <ScanPage session={session} />
      </div>
      {tab === "findings" && <FindingsPage session={session} />}
      {tab === "audit" && <AuditPage />}
      {tab === "integrity" && <IntegrityPage />}
    </div>
  );
}