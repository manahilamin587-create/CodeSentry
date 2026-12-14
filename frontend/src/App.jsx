import { useState } from "react";
import "./App.css";
import useScanSession from "./hooks/useScanSession";
import ScanPage from "./pages/ScanPage";
import FindingsPage from "./pages/FindingsPage";
import AuditPage from "./pages/AuditPage";
import IntegrityPage from "./pages/IntegrityPage";
import MetricsPage from "./pages/MetricsPage";   
import BlockchainPage from "./pages/BlockchainPage";
import VerifyPage from "./pages/VerifyPage";

const TABS = [
  { id: "scan", label: "Scan & Fix" },
  { id: "findings", label: "Findings" },
  { id: "audit", label: "Audit trail" },
  { id: "integrity", label: "Integrity" },
  { id: "blockchain", label: "Blockchain" },
  { id: "verify", label: "Verify proof" },
  { id: "metrics", label: "Metrics" },
];

export default function App() {
  const session = useScanSession(); // lives here so tabs keep their state
 const [tab, setTab] = useState(
  new URLSearchParams(window.location.search).get("verify") ? "verify" : "scan"
);
  return (
    <div className="app">
            <div className="header">
        <div className="brand">
          <svg className="logo" viewBox="0 0 48 48" aria-hidden="true">
            <defs>
              <linearGradient id="csGrad" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0" stopColor="#00e5a0" />
                <stop offset="1" stopColor="#38bdf8" />
              </linearGradient>
            </defs>
            <path
              d="M24 3 L42 10 V23 C42 34 34 42 24 45 C14 42 6 34 6 23 V10 Z"
              fill="rgba(0,229,160,0.08)"
              stroke="url(#csGrad)"
              strokeWidth="2.5"
              strokeLinejoin="round"
            />
            <path
              d="M16 24 L22 30 L33 17"
              fill="none"
              stroke="url(#csGrad)"
              strokeWidth="3.5"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
          <h1>CodeSentry</h1>
        </div>
        <div className="flow">
          <span>AI finds</span>
          <i>→</i>
          <span>Developer approves</span>
          <i>→</i>
          <span>CodeSentry guards</span>
          <i>→</i>
          <span>Tests verify</span>
          <i>→</i>
          <span>Blockchain records</span>
          <i>→</i>
          <span>Anyone verifies</span>
        </div>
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
      {tab === "audit" && <AuditPage session={session} />}
      {tab === "integrity" && <IntegrityPage />}
      {tab === "blockchain" && <BlockchainPage />}
      {tab === "verify" && <VerifyPage />}
      {tab === "metrics" && <MetricsPage />} 
    </div>
  );
}