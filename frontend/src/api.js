export const API = "http://127.0.0.1:8000";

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