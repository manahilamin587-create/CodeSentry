import { API } from "../api";

// G8: the browser downloads codesentry_audit_bundle.json (the server sets the file name).
export default function DownloadBundle() {
  return (
    <div style={{ margin: "12px 0" }}>
      <a
        href={`${API}/audit/export`}
        style={{
          display: "inline-block",
          padding: "8px 14px",
          border: "2px solid #1b5fbf",
          borderRadius: 8,
          textDecoration: "none",
          fontWeight: 600,
        }}
      >
        ⬇ Download proof bundle
      </a>
      <div style={{ fontSize: 13, opacity: 0.75, marginTop: 4 }}>
        Check it on any computer: <code>python tools/verify_bundle.py codesentry_audit_bundle.json</code>
      </div>
    </div>
  );
}