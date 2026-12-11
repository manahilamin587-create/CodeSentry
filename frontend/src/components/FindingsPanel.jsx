import FindingsFilters from "./FindingsFilters";
import useFindingFilters from "../hooks/useFindingFilters";

export default function FindingsPanel({
  scanned,
  scanInfo,
  findings,
  allClear,
  selected,
  onSelect,
}) {
  const filters = useFindingFilters(findings);
  const shown = filters.visible;

  return (
    <div className="panel">
      <h2>Findings {scanned && `(${findings.length})`}</h2>
      {!scanned && <p className="empty">Scan a project to see its findings.</p>}
      {scanned && scanInfo && (
        <>
          <p className="empty">
            Scanned {scanInfo.files} Python file(s) in {scanInfo.path}
          </p>
          <ul className="tool-status">
            {Object.entries(scanInfo.tools).map(([name, t]) => (
              <li key={name}>
                <strong>{name}</strong>: {t.status}
                {t.status === "ran" && ` (${t.findings} finding(s))`}
                {t.reason && ` - ${t.reason}`}
              </li>
            ))}
          </ul>
        </>
      )}
      {allClear && (
        <div className="success">
          <strong>✓ Everything looks fine.</strong>
          <p>No problems were detected in this project.</p>
          <p className="note">
            No findings is not proof of safety. Use AI review for a deeper check.
          </p>
        </div>
      )}
      {findings.length > 0 && (
        <FindingsFilters filters={filters} total={findings.length} shown={shown.length} />
      )}
      {findings.length > 0 && shown.length === 0 && (
        <p className="empty">No findings match the filters.</p>
      )}
      {shown.map((f) => (
        <div
          key={f.id}
          className={`finding ${selected?.id === f.id ? "active" : ""}`}
          onClick={() => onSelect(f)}
        >
          <div className="top">
            <span className={`badge ${f.severity}`}>{f.severity}</span>
            {(f.owasp || f.cwe) && (
              <span className="badge owasp">
                {[f.owasp, f.cwe].filter(Boolean).join(" · ")}
              </span>
            )}
            <strong>{f.rule_id}</strong>
            <span className={`tool ${f.tool === "ai-review" ? "ai" : ""}`}>{f.tool}</span>
          </div>
          <div className="loc">
            {f.file}:{f.line}
          </div>
          <div className="msg">{f.message}</div>
        </div>
      ))}
    </div>
  );
}