from collections import deque
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from threading import Event
import os
import stat

from sync_app.hashing import hash_file
from sync_app.models import (
    EntryKind, FileObservation, ObservationState, ScanIssue, ScanResult,
    validate_relative_path,
)
from sync_app.storage import resolve_entry, unsupported_entry


def _error_message(error: OSError | ValueError) -> str:
    if isinstance(error, OSError):
        return error.strerror or str(error)
    return "Unsafe or unsupported filesystem path"


def _observe_file(root: Path, relative: str, info: os.stat_result) -> FileObservation:
    try:
        content_hash = hash_file(resolve_entry(root, relative), info)
    except (OSError, ValueError) as error:
        return FileObservation(relative, EntryKind.FILE, ObservationState.UNREADABLE,
                               info.st_size, info.st_mtime_ns, error=_error_message(error))
    return FileObservation(relative, EntryKind.FILE, size=info.st_size,
                           modified_ns=info.st_mtime_ns, content_hash=content_hash)


def scan_directory(
    root: Path,
    *,
    workers: int = 4,
    excluded_paths: frozenset[str] = frozenset(),
    cancel: Event | None = None,
    progress: Callable[[int], None] | None = None,
) -> ScanResult:
    """Read directory metadata and hashes without modifying the registered folder."""
    if workers < 1:
        raise ValueError("At least one hashing worker is required")
    for relative in excluded_paths:
        validate_relative_path(relative)

    entries: list[FileObservation] = []
    issues: list[ScanIssue] = []
    pending: deque[Future[FileObservation]] = deque()

    def append(observation: FileObservation):
        entries.append(observation)
        if progress:
            progress(len(entries))

    try:
        if unsupported_entry(root.lstat()):
            raise ValueError("Root is a link, reparse point or offline placeholder")
        root = root.resolve(strict=True)
    except (OSError, ValueError) as error:
        return ScanResult((), (ScanIssue(".", _error_message(error)),), False)

    directories = [""]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        while directories and not (cancel and cancel.is_set()):
            parent = directories.pop()
            try:
                directory = resolve_entry(root, parent) if parent else root
                with os.scandir(directory) as children:
                    for child in children:
                        if cancel and cancel.is_set():
                            break
                        relative = f"{parent}/{child.name}" if parent else child.name
                        if relative in excluded_paths:
                            continue
                        if child.name.startswith(".sync-app-transfer-") and child.name.endswith(".tmp"):
                            continue
                        if child.name.startswith(".sync-snapshot-"):
                            continue
                        try:
                            validate_relative_path(relative)
                        except ValueError as error:
                            issues.append(ScanIssue(relative, str(error)))
                            continue
                        try:
                            # Windows DirEntry.stat may omit file identity fields.
                            info = Path(child.path).lstat()
                        except OSError as error:
                            append(FileObservation(relative, EntryKind.UNKNOWN,
                                                   ObservationState.UNREADABLE, error=_error_message(error)))
                            continue
                        if unsupported_entry(info):
                            append(FileObservation(relative, EntryKind.UNKNOWN,
                                                   ObservationState.UNSUPPORTED,
                                                   error="Link, reparse point or offline placeholder"))
                        elif stat.S_ISDIR(info.st_mode):
                            append(FileObservation(relative, EntryKind.DIRECTORY,
                                                   modified_ns=info.st_mtime_ns))
                            directories.append(relative)
                        elif stat.S_ISREG(info.st_mode):
                            pending.append(pool.submit(_observe_file, root, relative, info))
                            if len(pending) >= workers * 2:
                                append(pending.popleft().result())
                        else:
                            append(FileObservation(relative, EntryKind.UNKNOWN,
                                                   ObservationState.UNSUPPORTED,
                                                   error="Unsupported filesystem entry type"))
            except (OSError, ValueError) as error:
                issues.append(ScanIssue(parent or ".", _error_message(error)))

        while pending:
            append(pending.popleft().result())

    if cancel and cancel.is_set():
        issues.append(ScanIssue(".", "Scan cancelled"))
    entries.sort(key=lambda item: item.path)
    issues.sort(key=lambda item: (item.path, item.message))
    complete = not issues and all(entry.state == ObservationState.PRESENT for entry in entries)
    return ScanResult(tuple(entries), tuple(issues), complete)
