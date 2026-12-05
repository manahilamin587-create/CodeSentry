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
  { name: "Fixes passing tests", owner: "Member 2", result: null },
  { name: "Regression rate", owner: "Member 2", result: null },
  { name: "Analysis time", owner: "Member 1", result: "see chart below (scanners only, average of 3 runs)" },
  { name: "Approval-policy compliance", owner: "Member 2", result: null },
    { name: "Audit-record integrity", owner: "Member 3", result: "5 of 5 tampered records detected; 0 false alarms on 15 untouched" },
];