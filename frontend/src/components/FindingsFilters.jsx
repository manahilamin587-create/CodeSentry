import "./FindingsFilters.css";

export default function FindingsFilters({ filters: f, total, shown }) {
  return (
    <div className="filters">
      <label>
        Severity
        <select value={f.severity} onChange={(e) => f.setSeverity(e.target.value)}>
          <option value="all">All</option>
          <option value="HIGH">High</option>
          <option value="MEDIUM">Medium</option>
          <option value="LOW">Low</option>
        </select>
      </label>
      <label>
        Tool
        <select value={f.tool} onChange={(e) => f.setTool(e.target.value)}>
          <option value="all">All</option>
          {f.tools.map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
      </label>
      <label>
        Category
        <select value={f.category} onChange={(e) => f.setCategory(e.target.value)}>
          <option value="all">All</option>
          <option value="bug">Bug</option>
          <option value="security">Security</option>
        </select>
      </label>
      <label>
        OWASP
        <select value={f.owasp} onChange={(e) => f.setOwasp(e.target.value)}>
          <option value="all">All</option>
          {f.owaspOptions.map((o) => (
            <option key={o} value={o}>
              {o}
            </option>
          ))}
        </select>
      </label>
      <label>
        Sort by
        <select value={f.sortBy} onChange={(e) => f.setSortBy(e.target.value)}>
          <option value="file">File and line</option>
          <option value="severity">Severity</option>
          <option value="tool">Tool</option>
        </select>
      </label>
      {f.active && (
        <button className="btn" onClick={f.clear}>
          Clear filters
        </button>
      )}
      <span className="filters-count">
        Showing {shown} of {total}
      </span>
    </div>
  );
}