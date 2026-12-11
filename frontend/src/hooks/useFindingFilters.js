import { useMemo, useState } from "react";

const SEVERITY_RANK = { HIGH: 0, MEDIUM: 1, LOW: 2 };

export default function useFindingFilters(findings) {
  const [severity, setSeverity] = useState("all");
  const [tool, setTool] = useState("all");
  const [category, setCategory] = useState("all");
  const [owasp, setOwasp] = useState("all");
  const [sortBy, setSortBy] = useState("file");

  const tools = useMemo(
    () => [...new Set(findings.map((f) => f.tool))].sort(),
    [findings]
  );

  const owaspOptions = useMemo(
    () => [...new Set(findings.map((f) => f.owasp).filter(Boolean))].sort(),
    [findings]
  );

  const visible = useMemo(() => {
    const list = findings.filter(
      (f) =>
        (severity === "all" || f.severity === severity) &&
        (tool === "all" || f.tool === tool) &&
        (category === "all" || f.category === category) &&
        (owasp === "all" || f.owasp === owasp)
    );
    const byFile = (a, b) => a.file.localeCompare(b.file) || a.line - b.line;
    const compare = {
      file: byFile,
      severity: (a, b) =>
        SEVERITY_RANK[a.severity] - SEVERITY_RANK[b.severity] || byFile(a, b),
      tool: (a, b) => a.tool.localeCompare(b.tool) || byFile(a, b),
    }[sortBy];
    return [...list].sort(compare);
  }, [findings, severity, tool, category, owasp, sortBy]);

  const clear = () => {
    setSeverity("all");
    setTool("all");
    setCategory("all");
    setOwasp("all");
  };
  const active = severity !== "all" || tool !== "all" || category !== "all" || owasp !== "all";

  return {
    severity, setSeverity, tool, setTool, category, setCategory,
    owasp, setOwasp, owaspOptions,
    sortBy, setSortBy, tools, visible, clear, active,
  };
}