import { useState } from "react";
import {
  api,
  explainRepoFinding,
  getScanHistory,
  proposeRepoFix,
  scanRepo,
  sleep,
  sortFindings,
} from "../api";

const isGithubUrl = (raw) => /^https?:\/\/github\.com\/[^/\s]+\/[^/\s]+/i.test(raw.trim());

const REVIEW_PAUSE_MS = 10000; // keeps us under the free AI token limit
const RECENT_KEY = "codesentry.recentProjects";

function loadRecent() {
  try {
    const list = JSON.parse(localStorage.getItem(RECENT_KEY) || "[]");
    return Array.isArray(list) ? list.slice(0, 5) : [];
  } catch {
    return [];
  }
}

// All scan/fix state lives here so it survives switching tabs.
export default function useScanSession() {
  const [projectPath, setProjectPath] = useState("");
  const [scannedPath, setScannedPath] = useState("");
  const [findings, setFindings] = useState([]);
  const [projectFiles, setProjectFiles] = useState([]);
  const [toolErrors, setToolErrors] = useState({});
  const [scanInfo, setScanInfo] = useState(null);
  const [scanned, setScanned] = useState(false);
  const [selected, setSelected] = useState(null);
  const [explanation, setExplanation] = useState(null);
  const [record, setRecord] = useState(null);
  const [decision, setDecision] = useState(null);
  const [busy, setBusy] = useState("");
  const [progress, setProgress] = useState("");
  const [reviewNotes, setReviewNotes] = useState([]);
  const [reviewSummary, setReviewSummary] = useState(null);
  const [error, setError] = useState("");
  const [blocked, setBlocked] = useState("");
  const [recent, setRecent] = useState(loadRecent);
  const [scoreInfo, setScoreInfo] = useState(null);
  const [initialScore, setInitialScore] = useState(null);
  const [hasRescanned, setHasRescanned] = useState(false);
  const [fixFirst, setFixFirst] = useState([]);
  const [history, setHistory] = useState([]);
  const [excludeTests, setExcludeTests] = useState(false);
  const [dependencyMap, setDependencyMap] = useState({});
  const [repoMeta, setRepoMeta] = useState(null);
  const [clonePrompt, setClonePrompt] = useState(null);

  function rememberProject(path) {
    setRecent((old) => {
      const next = [path, ...old.filter((p) => p !== path)].slice(0, 5);
      try {
        localStorage.setItem(RECENT_KEY, JSON.stringify(next));
      } catch {
        /* storage not available: keep the list in memory only */
      }
      return next;
    });
  }

  function resetDetail() {
    setExplanation(null);
    setRecord(null);
    setDecision(null);
    setBlocked("");
    setClonePrompt(null);
    setError("");
  }

  function select(finding) {
    setSelected(finding);
    resetDetail();
  }

  async function run(label, fn) {
    setBusy(label);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy("");
      setProgress("");
    }
  }

  const scan = () =>
    run("scan", async () => {
      setSelected(null);
      resetDetail();
      setReviewNotes([]);
      setReviewSummary(null);
      // clear the previous result so an error never shows old findings
      setFindings([]);
      setProjectFiles([]);
      setToolErrors({});
      setScanInfo(null);
      setScoreInfo(null);
      setFixFirst([]);
      setHistory([]);
      setDependencyMap({});
      setRepoMeta(null);
      setScanned(false);
      const trimmed = projectPath.trim();
      const fromGithub = isGithubUrl(trimmed);
      const data = fromGithub
        ? await scanRepo(trimmed, excludeTests)
        : await api("/scan", {
            method: "POST",
            body: JSON.stringify({ project_path: projectPath, exclude_tests: excludeTests }),
          });
      setScannedPath(data.scanned_path);
      setFindings(data.findings);
      setDependencyMap(data.project?.local_dependency_map || {});
      setProjectFiles(
        data.project.files
          .filter((f) => !f.skipped)
          .map((f) => f.path)
          .filter((p) => p.endsWith(".py"))
      );
      setToolErrors(data.tool_errors);
      setScanInfo({
        path: fromGithub ? data.repo_url : data.scanned_path,
        files: data.files_scanned,
        tools: data.tool_status,
        skipped: data.skipped_files,
      });
      if (fromGithub) {
        setRepoMeta({
          url: data.repo_url,
          sha: data.commit_sha,
          scanId: data.remote_scan_id,
        });
      }
      const currentScore = {
        score: data.security_score ?? 100,
        grade: data.grade ?? "A",
      };
      setScoreInfo(currentScore);
      setFixFirst(data.fix_first || []);
      if (fromGithub) {
        setHistory([]);
      } else {
        try {
          setHistory(await getScanHistory(data.scanned_path));
        } catch {
          setHistory([]);
        }
      }
      const trackKey = fromGithub ? data.repo_url : data.scanned_path;
      if (!initialScore || initialScore.path !== trackKey) {
        setInitialScore({ path: trackKey, ...currentScore });
        setHasRescanned(false);
      } else {
        setHasRescanned(true);
      }
      setScanned(true);
      if (!fromGithub) {
        rememberProject(data.scanned_path);
      }
    });

  const aiReview = () =>
    run("review", async () => {
      setSelected(null);
      resetDetail();
      setReviewNotes([]);
      setReviewSummary(null);
      let all = findings;
      const startCount = findings.length;
      let reviewed = 0;
      const notes = [];
      for (let i = 0; i < projectFiles.length; i++) {
        const file = projectFiles[i];
        setProgress(`AI review: ${file} (${i + 1}/${projectFiles.length})…`);
        try {
          const found = await api("/ai-review", {
            method: "POST",
            body: JSON.stringify({
              project_path: scannedPath,
              file,
              known_findings: all,
            }),
          });
          reviewed += 1;
          const known = new Set(all.map((f) => f.id));
          all = [...all, ...found.filter((f) => !known.has(f.id))];
          setFindings(sortFindings(all));
        } catch (e) {
          notes.push(`${file}: ${e.message}`);
          if (/rate limit/i.test(e.message)) break;
        }
        if (i < projectFiles.length - 1) await sleep(REVIEW_PAUSE_MS);
      }
      setReviewNotes(notes);
      const added = all.length - startCount;
      setReviewSummary({
        clean: added === 0,
        text:
          added === 0
            ? `AI review finished: no additional problems found in ${reviewed} file(s).`
            : `AI review finished: ${added} additional issue(s) found in ${reviewed} file(s).`,
      });
    });

  const explain = () =>
    run("explain", async () => {
      setExplanation(
        repoMeta?.scanId
          ? await explainRepoFinding(repoMeta.scanId, selected)
          : await api("/explain", {
              method: "POST",
              body: JSON.stringify({ project_path: scannedPath, finding: selected }),
            })
      );
    });

  const proposeFix = () =>
    run("propose", async () => {
      setDecision(null);
      setBlocked("");
      setClonePrompt(null);
      try {
        setRecord(
          repoMeta?.scanId
            ? await proposeRepoFix(repoMeta.scanId, selected)
            : await api("/propose-fix", {
                method: "POST",
                body: JSON.stringify({ project_path: scannedPath, finding: selected }),
              })
        );
      } catch (e) {
        if (e.message.startsWith("Blocked:")) {
          setRecord(null);
          setBlocked(e.message.replace(/^Blocked:\s*/, ""));
        } else {
          throw e;
        }
      }
    });

  const decide = (kind) =>
    run(kind, async () => {
      if (record?.preview_only || (repoMeta && record?.id == null)) {
        if (kind === "approve") {
          const url = record.repo_url || repoMeta?.url || "";
          setClonePrompt({
            repoUrl: url,
            command: url ? `git clone ${url}` : "git clone <repository-url>",
          });
          return;
        }
        if (kind === "reject") {
          setClonePrompt(null);
          setRecord({ ...record, status: "rejected" });
          setDecision({ message: "Fix preview dismissed. Nothing was changed." });
          return;
        }
      }
      const data = await api(`/proposals/${record.id}/${kind}`, { method: "POST" });
      setDecision(data);
      setRecord({ ...record, status: data.status });
    });

  const setRecordStatus = (status) => setRecord((r) => ({ ...r, status }));

  return {
    projectPath,
    setProjectPath,
    scannedPath,
    findings,
    projectFiles,
    toolErrors,
    scanInfo,
    scanned,
    selected,
    explanation,
    record,
    decision,
    busy,
    progress,
    reviewNotes,
    reviewSummary,
    error,
    blocked,
    recent,
    scoreInfo,
    initialScore,
    hasRescanned,
    fixFirst,
    history,
    excludeTests,
    setExcludeTests,
    dependencyMap,
    repoMeta,
    clonePrompt,
    select,
    scan,
    aiReview,
    explain,
    proposeFix,
    decide,
    setRecordStatus,
    isPython: selected?.file.endsWith(".py"),
    allClear: scanned && findings.length === 0,
  };
}