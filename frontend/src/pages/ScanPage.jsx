import { useState } from "react";
import { reportUrl } from "../api";
import FindingsPanel from "../components/FindingsPanel";
import DetailPanel from "../components/DetailPanel";
import FolderBrowser from "../components/FolderBrowser";
import DependencyGraph from "../components/DependencyGraph";

const shortName = (p) => p.split(/[\\/]/).filter(Boolean).pop() || p;

const GRADE_COLOR = {
  A: "#00e5a0",
  B: "#38bdf8",
  C: "#f5a524",
  D: "#fb923c",
  F: "#ff5370",
};

function ScoreGauge({ score, grade }) {
  const R = 38;
  const C = 2 * Math.PI * R;
  const clamped = Math.max(0, Math.min(100, score));
  const len = (clamped / 100) * C;
  const color = GRADE_COLOR[grade] || GRADE_COLOR.F;
  return (
    <div className="score-gauge">
      <svg width="104" height="104" viewBox="0 0 104 104" role="img" aria-label={`Security grade ${grade}, score ${score} out of 100`}>
        <circle cx="52" cy="52" r={R} fill="none" stroke="rgba(127,140,160,.2)" strokeWidth="12" />
        <circle
          cx="52"
          cy="52"
          r={R}
          fill="none"
          stroke={color}
          strokeWidth="12"
          strokeLinecap="round"
          strokeDasharray={`${len} ${C - len}`}
          transform="rotate(-90 52 52)"
        />
        <text x="52" y="50" textAnchor="middle" fontSize="24" fontWeight="800" fill={color}>
          {grade}
        </text>
        <text x="52" y="68" textAnchor="middle" fontSize="12" fill="currentColor" opacity="0.8">
          {score}/100
        </text>
      </svg>
    </div>
  );
}

function ScoreTrend({ history }) {
  if (!history || history.length < 2) return null;
  const w = 260;
  const h = 64;
  const padX = 24;
  const padY = 16;
  const stepX = (w - padX * 2) / Math.max(1, history.length - 1);
  const coords = history.map((entry, idx) => {
    const x = padX + idx * stepX;
    const y = h - padY - (Math.max(0, Math.min(100, entry.score)) / 100) * (h - padY * 2);
    return { ...entry, x, y };
  });
  const points = coords.map((c) => `${c.x},${c.y}`).join(" ");
  return (
    <div className="score-trend">
      <div className="score-trend-label">
        Score trend: {history.map((e) => `${e.grade} ${e.score}`).join(" → ")}
      </div>
      <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} role="img" aria-label="Security score trend">
        <polyline fill="none" stroke="#38bdf8" strokeWidth="2" points={points} />
        {coords.map((c) => (
          <g key={c.id}>
            <circle cx={c.x} cy={c.y} r="4.5" fill={GRADE_COLOR[c.grade] || "#38bdf8"} />
            <text x={c.x} y={c.y - 7} textAnchor="middle" fontSize="10" fill="currentColor">
              {c.grade} {c.score}
            </text>
          </g>
        ))}
      </svg>
    </div>
  );
}

export default function ScanPage({ session: s }) {
  const [browsing, setBrowsing] = useState(false);
  const toolErrorList = Object.entries(s.toolErrors);
  const highCount = s.findings.filter((f) => f.severity === "HIGH").length;
  const medCount = s.findings.filter((f) => f.severity === "MEDIUM").length;
  const lowCount = s.findings.filter((f) => f.severity === "LOW").length;

  return (
    <>
      <div className="scan-bar">
        <input
          value={s.projectPath}
          onChange={(e) => s.setProjectPath(e.target.value)}
          placeholder="Local folder or GitHub URL, e.g. https://github.com/pallets/itsdangerous"
        />
        <label className="exclude-toggle" title="Skip tests/, test_*, *_test.py, and test specs">
          <input
            type="checkbox"
            checked={s.excludeTests}
            onChange={(e) => s.setExcludeTests(e.target.checked)}
            disabled={s.busy !== ""}
          />
          Exclude tests/
        </label>
        <button
          className="btn"
          onClick={() => setBrowsing((b) => !b)}
          disabled={s.busy !== ""}
        >
          Browse
        </button>
        <button
          className="btn primary"
          onClick={s.scan}
          disabled={s.busy !== "" || !s.projectPath}
        >
          {s.busy === "scan" ? "Scanning…" : "Scan project"}
        </button>
        <button
          className="btn"
          onClick={s.aiReview}
          disabled={s.busy !== "" || !s.scanned || s.projectFiles.length === 0 || Boolean(s.repoMeta)}
          title={s.repoMeta ? "Clone locally to run AI review" : "Ask the AI to look for problems the scanners missed"}
        >
          {s.busy === "review" ? "Reviewing…" : "AI review"}
        </button>
      </div>

      {browsing && (
        <FolderBrowser
          startPath={s.projectPath}
          onChoose={(path) => {
            s.setProjectPath(path);
            setBrowsing(false);
          }}
          onClose={() => setBrowsing(false)}
        />
      )}

      {s.recent.length > 0 && (
        <div className="recent">
          <span className="recent-label">Recent:</span>
          {s.recent.map((p) => (
            <button
              key={p}
              className="btn"
              title={p}
              onClick={() => s.setProjectPath(p)}
              disabled={s.busy !== ""}
            >
              {shortName(p)}
            </button>
          ))}
        </div>
      )}

      {s.progress && <div className="info">{s.progress}</div>}
      {s.error && <div className="error">{s.error}</div>}
      {toolErrorList.length > 0 && (
        <div className="warn">
          Some tools failed:{" "}
          {toolErrorList.map(([tool, msg]) => `${tool} (${msg})`).join("; ")}
        </div>
      )}
            {s.scanInfo && Object.keys(s.scanInfo.skipped || {}).length > 0 && (
        <div className="warn">
          Skipped files:{" "}
          {Object.entries(s.scanInfo.skipped)
            .map(([file, why]) => `${file} (${why})`)
            .join("; ")}
        </div>
      )}
      {s.reviewSummary && (
        <div className={s.reviewSummary.clean ? "success" : "info"}>
          {s.reviewSummary.clean && <strong>✓ </strong>}
          {s.reviewSummary.text}
        </div>
      )}
      {s.reviewNotes.length > 0 && (
        <div className="warn">AI review skipped: {s.reviewNotes.join("; ")}</div>
      )}

      {s.scanned && s.scoreInfo && (
        <div className="panel score-card">
          <ScoreGauge score={s.scoreInfo.score} grade={s.scoreInfo.grade} />
          <div className="score-meta">
            <h2>Security score: Grade {s.scoreInfo.grade} ({s.scoreInfo.score}/100)</h2>
            <p className="empty">
              {highCount} HIGH (-10 each), {medCount} MEDIUM (-5 each), {lowCount} LOW (-1 each)
            </p>
            {s.hasRescanned && s.initialScore && (
              <div className="score-delta">
                Before: {s.initialScore.grade} ({s.initialScore.score}) → Now: {s.scoreInfo.grade} ({s.scoreInfo.score})
              </div>
            )}
            <ScoreTrend history={s.history} />
            {s.repoMeta && (
              <div className="repo-badge">
                GitHub · commit <code>{s.repoMeta.sha}</code> · {s.repoMeta.url}
              </div>
            )}
            {s.scannedPath && !s.repoMeta && (
              <div className="actions">
                <button className="btn" onClick={() => window.open(reportUrl(s.scannedPath, false, s.excludeTests), "_blank")}>
                  View report
                </button>
                <button className="btn" onClick={() => window.open(reportUrl(s.scannedPath, true, s.excludeTests), "_blank")}>
                  Download report
                </button>
              </div>
            )}
          </div>
        </div>
      )}

      {s.scanned && Object.keys(s.dependencyMap || {}).length > 0 && (
        <DependencyGraph
          localMap={s.dependencyMap}
          findings={s.findings}
          onSelectFinding={s.select}
        />
      )}

      {s.scanned && s.fixFirst.length > 0 && (
        <div className="panel fix-first-card">
          <h2>Fix first</h2>
          <div className="fix-first-list">
            {s.fixFirst.map((item, idx) => {
              const target = s.findings.find((f) => f.id === item.finding_id);
              return (
                <button
                  key={item.finding_id}
                  className="fix-first-row"
                  onClick={() => target && s.select(target)}
                  disabled={!target}
                >
                  <span className="fix-first-rank">#{idx + 1}</span>
                  <span className={`badge ${item.severity}`}>{item.severity}</span>
                  <strong>{item.rule_id}</strong>
                  <span className="loc">
                    {item.file}:{item.line}
                  </span>
                  <span className="fix-first-why">{item.why}</span>
                </button>
              );
            })}
          </div>
        </div>
      )}

      <div className="layout">
        <FindingsPanel
          scanned={s.scanned}
          findings={s.findings}
          scanInfo={s.scanInfo}
          allClear={s.allClear}
          selected={s.selected}
          onSelect={s.select}
        />
        <DetailPanel
          selected={s.selected}
          allClear={s.allClear}
          busy={s.busy}
          isPython={s.isPython}
          isRemote={Boolean(s.repoMeta)}
          clonePrompt={s.clonePrompt}
          explanation={s.explanation}
          record={s.record}
          decision={s.decision}
          blocked={s.blocked}
          onExplain={s.explain}
          onPropose={s.proposeFix}
          onDecide={s.decide}
          onStatusChange={s.setRecordStatus}
        />
      </div>
    </>
  );
}