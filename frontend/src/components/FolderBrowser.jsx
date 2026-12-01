import { useEffect, useState } from "react";
import { api } from "../api";
import "./FolderBrowser.css";

export default function FolderBrowser({ startPath, onChoose, onClose }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  async function open(path, fallback = false) {
    try {
      const result = await api(`/browse?path=${encodeURIComponent(path)}`);
      setData(result);
      setError("");
    } catch (e) {
      if (fallback) return open("");
      setError(e.message);
    }
  }

  useEffect(() => {
    open(startPath || "", true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const sep = data && data.path.includes("\\") ? "\\" : "/";
  const join = (name) => data.path.replace(/[\\/]+$/, "") + sep + name;

  return (
    <div className="panel browser">
      <div className="browser-head">
        <strong>Browse folders</strong>
        <button className="btn" onClick={onClose}>
          Close
        </button>
      </div>
      {error && <div className="error">{error}</div>}
      {data && (
        <>
          <div className="loc">{data.path}</div>
          <div className="actions">
            {data.parent && (
              <button className="btn" onClick={() => open(data.parent)}>
                Up
              </button>
            )}
            <button className="btn primary" onClick={() => onChoose(data.path)}>
              Use this folder{data.has_python ? " (has Python files)" : ""}
            </button>
          </div>
          <ul className="folder-list">
            {data.folders.map((name) => (
              <li key={name}>
                <button className="link" onClick={() => open(join(name))}>
                  {name}
                </button>
              </li>
            ))}
            {data.folders.length === 0 && <li className="empty">No subfolders.</li>}
          </ul>
        </>
      )}
    </div>
  );
}