from app.models.finding import Finding

OWASP_MAP: dict[str, tuple[str, str]] = {
    "B608": ("A03 Injection", "CWE-89"),
    "SQL-INJECTION": ("A03 Injection", "CWE-89"),
    "B602": ("A03 Injection", "CWE-78"),
    "B605": ("A03 Injection", "CWE-78"),
    "B404": ("A03 Injection", "CWE-78"),
    "B307": ("A03 Injection", "CWE-95"),
    "B324": ("A02 Cryptographic Failures", "CWE-327"),
    "B311": ("A02 Cryptographic Failures", "CWE-330"),
    "B501": ("A02 Cryptographic Failures", "CWE-295"),
    "SENSITIVE-INFO-LEAK": ("A02 Cryptographic Failures", "CWE-200"),
    "B301": ("A08 Software and Data Integrity Failures", "CWE-502"),
    "B403": ("A08 Software and Data Integrity Failures", "CWE-502"),
    "B506": ("A08 Software and Data Integrity Failures", "CWE-502"),
    "UNSAFE-DESERIALIZATION": ("A08 Software and Data Integrity Failures", "CWE-502"),
    "UNSAFE-LOAD-IMPLEMENTATION": ("A08 Software and Data Integrity Failures", "CWE-502"),
    "B105": ("A07 Identification and Authentication Failures", "CWE-798"),
    "B106": ("A07 Identification and Authentication Failures", "CWE-798"),
    "B107": ("A07 Identification and Authentication Failures", "CWE-798"),
    "HARD-CODED-SECRET": ("A07 Identification and Authentication Failures", "CWE-798"),
    "aws-access-key": ("A07 Identification and Authentication Failures", "CWE-798"),
    "private-key": ("A07 Identification and Authentication Failures", "CWE-798"),
    "hardcoded-secret": ("A07 Identification and Authentication Failures", "CWE-798"),
    "generic-secret-token": ("A07 Identification and Authentication Failures", "CWE-798"),
    "BYPASS-SIGNATURE": ("A07 Identification and Authentication Failures", "CWE-347"),
    "B201": ("A05 Security Misconfiguration", "CWE-489"),
    "B306": ("A01 Broken Access Control", "CWE-377"),
    "PATH-TRAVERSAL": ("A01 Broken Access Control", "CWE-22"),
    "B110": ("A09 Security Logging and Monitoring Failures", "CWE-703"),
    "ZIP-BOMB": ("A04 Insecure Design", "CWE-409"),
    "SEPARATOR-AMBIGUITY": ("A04 Insecure Design", "CWE-20"),
    "PYSEC-2018-28": ("A06 Vulnerable and Outdated Components", "CWE-1104"),
    "PYSEC-2020-96": ("A06 Vulnerable and Outdated Components", "CWE-1104"),
    "PYSEC-2023-62": ("A06 Vulnerable and Outdated Components", "CWE-1104"),
    "no-eval": ("A03 Injection", "CWE-95"),
    "no-implied-eval": ("A03 Injection", "CWE-95"),
    "no-new-func": ("A03 Injection", "CWE-95"),
    "no-unsanitized-innerhtml": ("A03 Injection", "CWE-79"),
}


def lookup_owasp(rule_id: str, tool: str = "") -> tuple[str, str]:
    """Return (owasp, cwe) for a rule_id/tool, or ('', '') when unmapped."""
    if rule_id in OWASP_MAP:
        return OWASP_MAP[rule_id]
    if tool in ("pip-audit", "npm-audit"):
        return ("A06 Vulnerable and Outdated Components", "CWE-1104")
    if tool == "secrets":
        return ("A07 Identification and Authentication Failures", "CWE-798")
    return ("", "")


def apply_owasp(findings: list[Finding]) -> list[Finding]:
    """Populate owasp and cwe fields on findings using OWASP_MAP."""
    enriched: list[Finding] = []
    for f in findings:
        owasp, cwe = lookup_owasp(f.rule_id, f.tool)
        if owasp or cwe:
            enriched.append(f.model_copy(update={"owasp": owasp, "cwe": cwe}))
        else:
            enriched.append(f)
    return enriched
