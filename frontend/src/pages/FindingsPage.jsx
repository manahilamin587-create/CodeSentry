import { Fragment, useState } from "react";
import { sarifUrl } from "../api";
import FindingsFilters from "../components/FindingsFilters";
import useFindingFilters from "../hooks/useFindingFilters";

const COLUMNS = ["id", "tool", "category", "rule_id", "severity", "owasp", "cwe", "file", "line", "message"];

function toCsv(findings) {
  const esc = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
  const rows = findings.map((f) => COLUMNS.map((c) => esc(f[c])).join(","));
  return [COLUMNS.join(","), ...rows].join("\n");
}

export default function FindingsPage({ session: s }) {
  const filters = useFindingFilters(s.findings);
  const [open, setOpen] = useState(null);

  function exportCsv() {
    const blob = new Blob([toCsv(filters.visible)], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "findings.csv";
    link.click();
    URL.revokeObjectURL(url);
  }

  if (!s.scanned) {
    return (
      <div className="panel">
        <h2>Findings</h2>
        <p className="empty">Scan a project on the Scan page first.</p>
      </div>
    );
  }

  return (
    <div className="panel">
      <h2>Findings ({s.findings.length})</h2>
      <p className="empty">
        Scanned {s.scanInfo?.files ?? s.projectFiles.length} source file(s) in {s.scanInfo?.path || s.scannedPath}
      </p>
      {s.allClear ? (
        <div className="success">
          <strong>✓ Everything looks fine.</strong>
          <p>No problems were detected in this project.</p>
        </div>
      ) : (
        <>
          <FindingsFilters
            filters={filters}
            total={s.findings.length}
            shown={filters.visible.length}
          />
          <div className="actions">
            <button className="btn" onClick={exportCsv} disabled={filters.visible.length === 0}>
              Export CSV ({filters.visible.length})
            </button>
            <button
              className="btn"
              onClick={() => window.open(sarifUrl(s.scannedPath, s.excludeTests), "_blank")}
              disabled={!s.scannedPath || Boolean(s.repoMeta)}
              title={s.repoMeta ? "Clone locally to export SARIF" : "Export SARIF 2.1.0 report"}
            >
              Export SARIF
            </button>
          </div>
          <div className="table-wrap">
            <table className="findings-table">
              <thead>
                <tr>
                  <th>Severity</th>
                  <th>Rule</th>
                  <th>Tool</th>
                  <th>Category</th>
                  <th>Location</th>
                  <th>Message</th>
                </tr>
              </thead>
              <tbody>
                {filters.visible.map((f) => (
                  <Fragment key={f.id}>
                    <tr className="row" onClick={() => setOpen(open === f.id ? null : f.id)}>
                      <td>
                        <span className={`badge ${f.severity}`}>{f.severity}</span>
                        {(f.owasp || f.cwe) && (
                          <>
                            {" "}
                            <span className="badge owasp">
                              {[f.owasp, f.cwe].filter(Boolean).join(" · ")}
                            </span>
                          </>
                        )}
                      </td>
                      <td>{f.rule_id}</td>
                      <td>{f.tool}</td>
                      <td>{f.category}</td>
                      <td className="loc">
                        {f.file}:{f.line}
                      </td>
                      <td>{f.message}</td>
                    </tr>
                    {open === f.id && (
                      <tr>
                        <td colSpan={6}>
                          {f.code_snippet && <pre>{f.code_snippet}</pre>}
                          {f.details && <p>{f.details}</p>}
                          {!f.code_snippet && !f.details && (
                            <p className="empty">No extra details.</p>
                          )}
                        </td>
                      </tr>
                    )}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}