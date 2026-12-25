export const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

export const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export const sortFindings = (list) =>
  [...list].sort((a, b) => a.file.localeCompare(b.file) || a.line - b.line);

export async function api(path, options = {}) {
  let res;
  try {
    res = await fetch(API + path, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
  } catch {
    throw new Error("Cannot reach the backend. Is uvicorn running on port 8000?");
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail =
      typeof data.detail === "string"
        ? data.detail
        : JSON.stringify(data.detail ?? data);
    throw new Error(detail || `Request failed (${res.status})`);
  }
  return data;
}
// ---- Audit endpoints (Member 3) ----
export const listAudit = () => api("/audit");
export const createAuditRecord = (record) =>
  api("/audit", { method: "POST", body: JSON.stringify(record) });
export const verifyAudit = () => api("/audit/verify");
export const retryAudit = () => api("/audit/retry", { method: "POST" });
export const tamperRecord = (id) =>
  api(`/audit/demo/tamper/${id}`, { method: "POST" });
export const setChain = (on) =>
  api(`/audit/demo/chain/${on ? "on" : "off"}`, { method: "POST" });
export const lookupAudit = (hash) =>
  api(`/audit/lookup/${encodeURIComponent(hash.trim())}`);

// ---- Scan history (Member 1) ----
export const getScanHistory = (projectPath) =>
  api(`/history?project_path=${encodeURIComponent(projectPath)}`);


// ---- Hash links, signatures and report (Member 3) ----
export const deleteRecord = (id) => api(`/audit/demo/delete/${id}`, { method: "POST" });
export const forgeRecord = (id) => api(`/audit/demo/forge/${id}`, { method: "POST" });
export const reportUrl = (path, download = false, excludeTests = false) =>
  `${API}/report?project_path=${encodeURIComponent(path)}${download ? "&download=true" : ""}${excludeTests ? "&exclude_tests=true" : ""}`;
export const certificateUrl = (id) => `${API}/proposals/${id}/certificate`;
export const getAiMetrics = () => api("/ai/metrics");

// ---- Taskbook 4: GitHub URL scan and SARIF (Member 3) ----
export const scanRepo = (repoUrl, excludeTests = false) =>
  api("/scan-repo", {
    method: "POST",
    body: JSON.stringify({ repo_url: repoUrl, exclude_tests: excludeTests }),
  });
export const explainRepoFinding = (remoteScanId, finding) =>
  api("/scan-repo/explain", {
    method: "POST",
    body: JSON.stringify({ remote_scan_id: remoteScanId, finding }),
  });
export const proposeRepoFix = (remoteScanId, finding) =>
  api("/scan-repo/propose-fix", {
    method: "POST",
    body: JSON.stringify({ remote_scan_id: remoteScanId, finding }),
  });
export const sarifUrl = (projectPath, excludeTests = false) =>
  `${API}/report/sarif?project_path=${encodeURIComponent(projectPath)}&exclude_tests=${excludeTests}`;