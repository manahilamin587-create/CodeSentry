import { useState } from "react";
import FixPanel from "./FixPanel";
import { api, certificateUrl } from "../api";
function Diff({ text }) {
  return (
    <pre className="diff">
      {text.split("\n").map((line, i) => {
        let cls = "";
        if (line.startsWith("+") && !line.startsWith("+++")) cls = "add";
        else if (line.startsWith("-") && !line.startsWith("---")) cls = "del";
        else if (line.startsWith("@@")) cls = "hunk";
        return (
          <div key={i} className={cls}>
            {line || " "}
          </div>
        );
      })}
    </pre>
  );
}

export default function DetailPanel({
  selected,
  allClear,
  busy,
  isPython,
  isRemote = false,
  clonePrompt = null,
  explanation,
  record,
  decision,
  blocked,
  onExplain,
  onPropose,
  onDecide,
  onStatusChange,
}) {
  const [copiedCmd, setCopiedCmd] = useState("");

  function copyCloneCommand(cmd) {
    navigator.clipboard?.writeText(cmd).then(() => {
      setCopiedCmd(cmd);
      setTimeout(() => setCopiedCmd(""), 2000);
    }).catch(() => {});
  }

  return (
    <div className="panel">
      {!selected && (
        <p className="empty">
          {allClear ? "Nothing to review." : "Select a finding to review it."}
        </p>
      )}

      {selected && (
        <>
          <h2>
            <span className={`badge ${selected.severity}`}>{selected.severity}</span>{" "}
            {(selected.owasp || selected.cwe) && (
              <>
                <span className="badge owasp">
                  {[selected.owasp, selected.cwe].filter(Boolean).join(" · ")}
                </span>{" "}
              </>
            )}
            {selected.rule_id} · {selected.tool}
          </h2>
          <div className="loc">
            {selected.file}:{selected.line}
          </div>
          <p>{selected.message}</p>
          {selected.code_snippet && <pre>{selected.code_snippet}</pre>}

          {selected.details && (
            <div className="card review">
              <h3>Review notes</h3>
              <p>{selected.details}</p>
            </div>
          )}

          <div className="actions">
            <button
              className="btn"
              onClick={onExplain}
              disabled={busy !== ""}
            >
              {busy === "explain" ? "Explaining…" : "Explain"}
            </button>
            <button
              className="btn primary"
              onClick={onPropose}
              disabled={busy !== "" || !isPython}
              title={isPython ? "" : "Automatic fixes support Python files only"}
            >
              {busy === "propose" ? "Generating fix…" : "Propose fix"}
            </button>
          </div>
          {isRemote && (
            <p className="empty">
              GitHub URL scan (preview mode): you can Explain findings and preview proposed fixes. Clone the repository locally before applying fixes or running tests.
            </p>
          )}

          {blocked && (
            <div className="card blocked" role="alert">
              <h3>Blocked by CodeSentry guardrail</h3>
              <p>The AI proposed a fix that was rejected. Nothing was saved and no file was changed.</p>
              <ul>
                {blocked.split("; ").map((r, i) => (
                  <li key={i}>{r}</li>
                ))}
              </ul>
            </div>
          )}

          {explanation && (
            <div className="card">
              <h3>Explanation</h3>
              <p>
                <strong>What:</strong> {explanation.what}
              </p>
              <p>
                <strong>Why it matters:</strong> {explanation.why}
              </p>
              <p>
                <strong>Chance of false positive:</strong> {explanation.likely_false_positive}
              </p>
              <p>
                <strong>Evidence:</strong> {explanation.reasoning}
              </p>
              {explanation.secrets_hidden > 0 && (
                <p className="secrets-note">
                  {explanation.secrets_hidden} secret(s) hidden before sending to AI
                </p>
              )}
            </div>
          )}

          {record && (
            <div className="card">
              <h3>
                Proposed fix <span className={`status ${record.status}`}>{record.status}</span>
              </h3>
              <p>{record.proposal.note}</p>
              {record.proposal.secrets_hidden > 0 && (
                <p className="secrets-note">
                  {record.proposal.secrets_hidden} secret(s) hidden before sending to AI
                </p>
              )}
              {record.proposal.risk && (
                <p className={`risk risk-${record.proposal.risk.toLowerCase()}`}>
                  <strong>Fix risk: {record.proposal.risk}</strong>
                  {" "}
                  {(record.proposal.risk_reasons || []).join(" · ")}
                </p>
              )}
              <Diff text={record.proposal.diff} />
              {(record.status === "pending" || record.status === "preview") && (
                <div className="actions">
                  <button
                    className="btn approve"
                    onClick={() => onDecide("approve")}
                    disabled={busy !== ""}
                  >
                    {busy === "approve" ? "Applying…" : "Approve and apply"}
                  </button>
                  <button
                    className="btn reject"
                    onClick={() => onDecide("reject")}
                    disabled={busy !== ""}
                  >
                    Reject
                  </button>
                </div>
              )}
              {clonePrompt && (
                <div className="clone-prompt" role="status">
                  <strong>Clone this repository locally to apply the fix</strong>
                  <p>
                    GitHub URL scans are read-only because the temporary clone is deleted right after scanning. Clone the repository to your computer, scan that local folder in CodeSentry, and approve the fix there so tests and rollback can run safely.
                  </p>
                  <div className="clone-cmd">
                    <code>{clonePrompt.command}</code>
                    <button
                      className="btn"
                      type="button"
                      onClick={() => copyCloneCommand(clonePrompt.command)}
                    >
                      {copiedCmd === clonePrompt.command ? "Copied!" : "Copy"}
                    </button>
                  </div>
                </div>
              )}
              {decision && <p>{decision.message}</p>}
              {record.status === "tested-pass" && (
                <p>
                  <a
                    className="btn"
                    href={certificateUrl(record.id)}
                    target="_blank"
                    rel="noreferrer"
                  >
                    Fix certificate
                  </a>
                </p>
              )}
              {!record.preview_only &&
                record.id != null &&
                record.status !== "pending" &&
                record.status !== "preview" &&
                record.status !== "rejected" && (
  <FixPanel
    key={record.id}
    api={api}
    proposalId={record.id}
    status={record.status}
    onStatusChange={onStatusChange}
  />
)}
            </div>
          )}
        </>
      )}
    </div>
  );
}