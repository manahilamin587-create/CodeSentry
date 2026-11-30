export default function FindingsPanel({
  scanned,
  findings,
  projectFiles,
  allClear,
  selected,
  onSelect,
}) {
  return (
    <div className="panel">
      <h2>Findings {scanned && `(${findings.length})`}</h2>
      {!scanned && <p className="empty">Scan a project to see its findings.</p>}
      {scanned && <p className="empty">Scanned {projectFiles.length} Python file(s).</p>}
      {allClear && (
        <div className="success">
          <strong>✓ Everything looks fine.</strong>
          <p>No problems were detected in this project.</p>
          <p className="note">
            No findings is not proof of safety. Use AI review for a deeper check.
          </p>
        </div>
      )}
      {findings.map((f) => (
        <div
          key={f.id}
          className={`finding ${selected?.id === f.id ? "active" : ""}`}
          onClick={() => onSelect(f)}
        >
          <div className="top">
            <span className={`badge ${f.severity}`}>{f.severity}</span>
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