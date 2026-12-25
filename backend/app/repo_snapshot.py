"""Bounded, thread-safe in-memory snapshot store for GitHub URL scan previews.

Allows ``POST /scan-repo/explain`` and ``POST /scan-repo/propose-fix`` to reuse
existing file-based AI analyzers after K6's immediate ``cleanup_temp_repo`` has
deleted the temporary ``cs_repo_*`` clone from disk. Only UTF-8 text of files
referenced by findings is kept, bounded by scan count, file size, total size,
and TTL.
"""
from __future__ import annotations

import threading
import time
import uuid
from collections import OrderedDict
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
import tempfile

from app.ai.risk import has_tests
from app.models.finding import Finding


class SnapshotExpired(Exception):
    """The remote scan snapshot is missing or has expired."""


class SnapshotFileMissing(Exception):
    """The requested file is invalid or was not captured in this snapshot."""


@dataclass
class RemoteSnapshot:
    scan_id: str
    repo_url: str
    commit_sha: str
    has_tests: bool
    files: dict[str, str]
    created_at: float


def _normalize_rel(rel: str) -> str | None:
    if not isinstance(rel, str):
        return None
    norm = rel.replace("\\", "/").lstrip("/")
    if not norm:
        return None
    posix = PurePosixPath(norm)
    if posix.is_absolute() or ".." in posix.parts:
        return None
    # Reject drive prefixes such as "C:/foo"
    if ":" in posix.parts[0]:
        return None
    return posix.as_posix()


class RemoteSnapshotStore:
    MAX_SCANS = 5
    MAX_FILE_BYTES = 512 * 1024
    MAX_SCAN_BYTES = 5 * 1024 * 1024
    TTL_SECONDS = 30 * 60

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._items: OrderedDict[str, RemoteSnapshot] = OrderedDict()

    def _purge_expired(self, now: float) -> None:
        expired = [
            key
            for key, snap in self._items.items()
            if (now - snap.created_at) > self.TTL_SECONDS
        ]
        for key in expired:
            self._items.pop(key, None)

    def capture(
        self,
        folder: Path,
        repo_url: str,
        commit_sha: str,
        findings: Iterable[Finding],
    ) -> str:
        root = Path(folder).resolve()
        repo_has_tests = has_tests(root)
        files: dict[str, str] = {}
        total_bytes = 0

        for finding in findings:
            norm = _normalize_rel(finding.file)
            if not norm or norm in files:
                continue
            try:
                candidate = (root / Path(*PurePosixPath(norm).parts)).resolve()
                if not candidate.is_relative_to(root) or not candidate.is_file():
                    continue
                size = candidate.stat().st_size
                if size > self.MAX_FILE_BYTES or (total_bytes + size) > self.MAX_SCAN_BYTES:
                    continue
                raw = candidate.read_bytes()
            except OSError:
                continue
            if len(raw) > self.MAX_FILE_BYTES or (total_bytes + len(raw)) > self.MAX_SCAN_BYTES:
                continue
            files[norm] = raw.decode("utf-8", errors="replace")
            total_bytes += len(raw)

        now = time.monotonic()
        scan_id = uuid.uuid4().hex
        snap = RemoteSnapshot(
            scan_id=scan_id,
            repo_url=repo_url,
            commit_sha=commit_sha,
            has_tests=repo_has_tests,
            files=files,
            created_at=now,
        )
        with self._lock:
            self._purge_expired(now)
            self._items[scan_id] = snap
            while len(self._items) > self.MAX_SCANS:
                self._items.popitem(last=False)
        return scan_id

    @contextmanager
    def materialize_file(
        self, scan_id: str, rel_file: str
    ) -> Iterator[tuple[Path, RemoteSnapshot]]:
        now = time.monotonic()
        with self._lock:
            self._purge_expired(now)
            snap = self._items.get(scan_id)
        if snap is None:
            raise SnapshotExpired(
                "This GitHub scan session has expired. Please scan the repository URL again."
            )

        norm = _normalize_rel(rel_file)
        if not norm or norm not in snap.files:
            raise SnapshotFileMissing(
                f"File not available in this GitHub scan snapshot: {rel_file}"
            )

        with tempfile.TemporaryDirectory(prefix="cs_snap_") as tmp_dir:
            tmp_root = Path(tmp_dir).resolve()
            target = (tmp_root / Path(*PurePosixPath(norm).parts)).resolve()
            if not target.is_relative_to(tmp_root):
                raise SnapshotFileMissing(
                    f"File not available in this GitHub scan snapshot: {rel_file}"
                )
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(snap.files[norm], encoding="utf-8")
            if snap.has_tests:
                (tmp_root / "tests").mkdir(exist_ok=True)
            yield tmp_root, snap

    def clear(self) -> None:
        with self._lock:
            self._items.clear()


snapshot_store = RemoteSnapshotStore()
