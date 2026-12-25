export const ACCURACY = [
  { name: "Bug precision", scanners: 100.0, ai: 66.7 },
  { name: "Bug recall", scanners: 85.7, ai: 100.0 },
  { name: "Security precision", scanners: 86.4, ai: 84.6 },
  { name: "Security recall", scanners: 85.0, ai: 100.0 },
  { name: "False-positive rate", scanners: 8.8, ai: 23.4 },
];

export const TIMES = [
  { project: "sample_app1", files: 6, avg: 2.11 },
  { project: "sample_app2", files: 3, avg: 8.71 },
  { project: "sample_app3", files: 3, avg: 3.16 },
  { project: "sample_app4", files: 3, avg: 3.17 },
  { project: "sample_app5", files: 3, avg: 4.62 },
  { project: "sample_clean", files: 3, avg: 3.10 },
  { project: "sample_pkg", files: 5, avg: 3.17 },
  { project: "itsdangerous", files: 15, avg: 6.12 },
];

// result: null = not measured yet (never write a number you have not measured)
export const EIGHT = [
  { name: "Bug precision and recall", owner: "Member 1", result: "100.0% / 85.7% (scanners); 66.7% / 100.0% (+ AI)" },
  { name: "Security precision and recall", owner: "Member 1", result: "86.4% / 85.0% (scanners); 84.6% / 100.0% (+ AI)" },
  { name: "False-positive rate", owner: "Member 1", result: "8.8% (scanners); 23.4% (+ AI)" },
  {
    name: "Fixes passing tests",
    owner: "Member 2",
    result: "gpt-oss-120b: 30/30 (100.0%); with guardrails: 26/26 (100.0%, 26/30 proposed); qwen3.8-27b: 26/28 (92.9%)",
  },
  {
    name: "Regression rate",
    owner: "Member 2",
    result: "gpt-oss-120b: 0/30 (0.0%); with guardrails: 0/26 (0.0%); qwen3.8-27b: 2/28 (7.1%)",
  },
  { name: "Analysis time", owner: "Member 1", result: "see chart below (scanners only, average of 3 runs)" },
  {
    name: "Approval-policy compliance",
    owner: "Member 2",
    result: "100.0% (30/30 gpt-oss-120b; 28/28 qwen3.8-27b; 26/26 with guardrails)",
  },
  { name: "Audit-record integrity", owner: "Member 3", result: "5 of 5 tampered records detected; 0 false alarms on 15 untouched" },
];

export const SECURITY_PROOF_METRICS = [
  {
    name: "Security recall with secrets scanner",
    owner: "Member 1",
    result: "90.0% (18/20) on original 7 samples (up from 85.0%); 91.3% (21/23) across all 8 samples",
  },
  {
    name: "Secrets in non-Python text files",
    owner: "Member 1",
    result: "6 of 6 detected (.js, .html, .json, .env, .yml); 0 keys visible in output (small test)",
  },
  {
    name: "Second language (JS/TS) & test-noise filter",
    owner: "Member 1",
    result: "sample_js: 2/2 detected (A03/CWE-95); exclude_tests removed 2/3 findings (66.7%) on sample_with_tests",
  },
  {
    name: "Fix guardrails (AST upgrade)",
    owner: "Member 2",
    result: "8 of 8 dangerous blocked (incl. AST aliases); 0 of 4 safe wrongly blocked (12 cases)",
  },
  {
    name: "Fix evaluation with AST guardrails & redaction",
    owner: "Member 2",
    result: "27 of 30 proposed (up from 26); 25 of 27 passed tests (92.6%); 100% approval compliance",
  },
  {
    name: "AI model benchmark (evaluated CSV)",
    owner: "Member 2",
    result: "openai/gpt-oss-120b: 30 calls, 2.18 s avg latency, 17,911 tokens, 30 proposals, 0 guardrail blocks, 25 tests passed",
  },
  {
    name: "Tamper & chain checks",
    owner: "Member 3",
    result: "Hash links 9/10; Count check 3/10 (all 3 deletions); Offline bundle 10/10; 0 false alarms on 20 untouched",
  },
  {
    name: "GitHub URL scan & SARIF 2.1.0 export",
    owner: "Member 3",
    result: "itsdangerous (15.6s) & click (18.9s) cloned/scanned/cleaned; SARIF valid (0 secrets leaked)",
  },
  {
    name: "Automated test suite",
    owner: "Team",
    result: "220 tests passing",
  },
];