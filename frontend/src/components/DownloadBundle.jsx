import { API } from "../api";

// G8: the browser downloads codesentry_audit_bundle.json (the server sets the file name).
export default function DownloadBundle() {
  return (
    <div style={{ margin: "14px 0" }}>
      <a
        className="btn"
        href={`${API}/audit/export`}
        style={{ borderColor: "rgba(56, 189, 248, 0.45)", color: "#7dd3fc" }}
      >
        ⬇ Download proof bundle
      </a>
      <div className="note" style={{ fontSize: 13, marginTop: 6 }}>
        Check it on any computer: <code>python tools/verify_bundle.py codesentry_audit_bundle.json</code>
      </div>
    </div>
  );
}
