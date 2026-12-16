"""K7: SARIF 2.1.0 export (GitHub Code Scanning, VS Code SARIF Viewer).

Code snippets are never written, so a raw secret cannot leak. Messages from the
secrets scanner are already masked.
"""
LEVELS = {"HIGH": "error", "MEDIUM": "warning", "LOW": "note"}
SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"


def _value(x) -> str:
    return str(getattr(x, "value", x))


def _uri(project_path: str, file: str) -> str:
    f = str(file).replace("\\", "/")
    base = str(project_path).replace("\\", "/").rstrip("/")
    if base and f.lower().startswith(base.lower() + "/"):
        f = f[len(base) + 1:]
    if len(f) > 1 and f[1] == ":":  # a drive path outside the project: keep only the name
        f = f.rsplit("/", 1)[-1]
    return f.lstrip("/")


def findings_to_sarif(project_path: str, findings: list, tool_version: str = "0.2.0") -> dict:
    rules: list[dict] = []
    index: dict[str, int] = {}
    results: list[dict] = []
    for f in findings:
        level = LEVELS.get(_value(f.severity), "warning")
        rule_id = f"{f.tool}/{f.rule_id}"
        if rule_id not in index:
            tags = [t for t in (_value(f.category), f.owasp, f.cwe) if t]
            index[rule_id] = len(rules)
            rules.append({
                "id": rule_id,
                "name": str(f.rule_id),
                "shortDescription": {"text": f.owasp or f"{f.tool} rule {f.rule_id}"},
                "defaultConfiguration": {"level": level},
                "properties": {"tags": tags, "owasp": f.owasp, "cwe": f.cwe},
            })
        results.append({
            "ruleId": rule_id,
            "ruleIndex": index[rule_id],
            "level": level,
            "message": {"text": f.message},
            "locations": [{
                "physicalLocation": {
                    "artifactLocation": {"uri": _uri(project_path, f.file)},
                    "region": {"startLine": max(1, int(f.line or 1))},
                }
            }],
            "partialFingerprints": {"codesentryFindingId": f.id},
        })
    return {
        "$schema": SCHEMA,
        "version": "2.1.0",
        "runs": [{
            "tool": {"driver": {
                "name": "CodeSentry",
                "version": tool_version,
                "informationUri": "https://github.com/manahilamin587-create/CodeSentry",
                "rules": rules,
            }},
            "results": results,
        }],
    }