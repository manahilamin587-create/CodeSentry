import { useMemo, useState } from "react";

const SEV_RANK = { HIGH: 3, MEDIUM: 2, LOW: 1, CLEAN: 0 };
const SEV_COLOR = {
  HIGH: "#ff5d6c",
  MEDIUM: "#f5a524",
  LOW: "#38bdf8",
  CLEAN: "#22c55e",
};

function shortFile(path) {
  const parts = path.split("/");
  return parts.length <= 2 ? path : `…/${parts.slice(-2).join("/")}`;
}

export default function DependencyGraph({ localMap, findings, onSelectFinding }) {
  const [open, setOpen] = useState(true);

  const model = useMemo(() => {
    const entries = Object.entries(localMap || {});
    if (entries.length === 0) return null;

    const worstByFile = {};
    const topFindingByFile = {};
    for (const f of findings || []) {
      const rank = SEV_RANK[f.severity] || 0;
      if ((SEV_RANK[worstByFile[f.file]] || 0) < rank) {
        worstByFile[f.file] = f.severity;
        topFindingByFile[f.file] = f;
      }
    }

    const dependents = {};
    for (const [file] of entries) dependents[file] = [];
    const edges = [];
    for (const [src, targets] of entries) {
      for (const dst of targets || []) {
        if (!dependents[dst]) dependents[dst] = [];
        dependents[dst].push(src);
        edges.push({ src, dst });
      }
    }

    const nodes = entries
      .map(([file, imports]) => ({
        file,
        imports: imports || [],
        dependents: dependents[file] || [],
        severity: worstByFile[file] || "CLEAN",
        topFinding: topFindingByFile[file] || null,
      }))
      .sort(
        (a, b) =>
          (SEV_RANK[b.severity] - SEV_RANK[a.severity]) ||
          (b.dependents.length - a.dependents.length) ||
          a.file.localeCompare(b.file)
      );

    return { nodes, edges };
  }, [localMap, findings]);

  if (!model || model.nodes.length === 0) return null;

  const shownNodes = model.nodes.slice(0, 12);
  const shownSet = new Set(shownNodes.map((n) => n.file));
  const shownEdges = model.edges.filter((e) => shownSet.has(e.src) && shownSet.has(e.dst));

  const cols = Math.min(4, Math.max(1, shownNodes.length));
  const cellW = 190;
  const cellH = 82;
  const svgW = Math.max(380, cols * cellW + 40);
  const rows = Math.ceil(shownNodes.length / cols);
  const svgH = Math.max(110, rows * cellH + 30);

  const pos = {};
  shownNodes.forEach((n, idx) => {
    const col = idx % cols;
    const row = Math.floor(idx / cols);
    pos[n.file] = {
      x: 20 + col * cellW + cellW / 2,
      y: 20 + row * cellH + 32,
    };
  });

  return (
    <div className="panel dep-graph-card">
      <div className="dep-head">
        <h2>Dependency &amp; blast radius ({model.nodes.length} module(s), {model.edges.length} local link(s))</h2>
        <button className="btn" onClick={() => setOpen((v) => !v)}>
          {open ? "Hide graph" : "Show graph"}
        </button>
      </div>
      {open && (
        <>
          <p className="empty" style={{ marginTop: 0 }}>
            Arrows point from each file to the local module it imports. Click a highlighted node to jump to its top finding.
          </p>
          <div className="dep-svg-wrap">
            <svg width={svgW} height={svgH} viewBox={`0 0 ${svgW} ${svgH}`} role="img" aria-label="Local module dependency graph">
              <defs>
                <marker id="depArrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                  <path d="M 0 1 L 10 5 L 0 9 z" fill="#38bdf8" opacity="0.7" />
                </marker>
              </defs>
              {shownEdges.map((e, idx) => {
                const a = pos[e.src];
                const b = pos[e.dst];
                if (!a || !b) return null;
                return (
                  <line
                    key={`${e.src}-${e.dst}-${idx}`}
                    x1={a.x}
                    y1={a.y}
                    x2={b.x}
                    y2={b.y}
                    stroke="#38bdf8"
                    strokeOpacity="0.45"
                    strokeWidth="1.6"
                    markerEnd="url(#depArrow)"
                  />
                );
              })}
              {shownNodes.map((n) => {
                const p = pos[n.file];
                const color = SEV_COLOR[n.severity] || SEV_COLOR.CLEAN;
                const clickable = Boolean(n.topFinding && onSelectFinding);
                return (
                  <g
                    key={n.file}
                    transform={`translate(${p.x - 78}, ${p.y - 20})`}
                    style={{ cursor: clickable ? "pointer" : "default" }}
                    onClick={() => clickable && onSelectFinding(n.topFinding)}
                  >
                    <rect
                      width="156"
                      height="40"
                      rx="8"
                      fill="#09101b"
                      stroke={color}
                      strokeWidth={n.severity === "CLEAN" ? "1.2" : "2"}
                    />
                    <text x="78" y="16" textAnchor="middle" fontSize="11" fontWeight="600" fill="#e2eaf4">
                      {shortFile(n.file)}
                    </text>
                    <text x="78" y="31" textAnchor="middle" fontSize="10" fill={color}>
                      {n.severity} · {n.dependents.length} dependent(s)
                    </text>
                  </g>
                );
              })}
            </svg>
          </div>
          <div className="dep-list">
            {shownNodes.slice(0, 6).map((n) => (
              <div key={n.file} className="dep-row">
                <span className={`badge ${n.severity === "CLEAN" ? "INFO" : n.severity}`}>{n.severity}</span>
                <strong className="loc">{n.file}</strong>
                <span className="empty">
                  {n.dependents.length > 0
                    ? `imported by ${n.dependents.join(", ")}`
                    : n.imports.length > 0
                    ? `imports ${n.imports.join(", ")}`
                    : "standalone module"}
                </span>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
