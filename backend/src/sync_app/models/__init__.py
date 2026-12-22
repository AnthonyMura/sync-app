from dataclasses import dataclass
from enum import StrEnum
from ntpath import isreserved
from uuid import uuid4


class LocationRole(StrEnum):
    WORKING = "working"
    BACKUP = "backup"
    TEAM = "team"
    OTHER = "other"


class Availability(StrEnum):
    AVAILABLE = "available"
    MISSING = "missing"
    INACCESSIBLE = "inaccessible"
    REMOTE = "remote"


class EntryKind(StrEnum):
    FILE = "file"
    DIRECTORY = "directory"
    UNKNOWN = "unknown"


class ObservationState(StrEnum):
    PRESENT = "present"
    UNREADABLE = "unreadable"
    UNSUPPORTED = "unsupported"


def validate_relative_path(value: str) -> str:
    """Require a portable, root-relative path made of Windows-safe components."""
    parts = value.split("/")
    invalid = '<>:"\\|?*'
    if not value or any(
        not part or part in {".", ".."} or part.endswith((".", " "))
        or any(ord(char) < 32 or char in invalid for char in part)
        or isreserved(part)
        for part in parts
    ):
        raise ValueError(f"Invalid relative path: {value!r}")
    return value


def new_id() -> str:
    return str(uuid4())


@dataclass(frozen=True, slots=True)
class Project:
    id: str
    name: str


@dataclass(frozen=True, slots=True)
class Device:
    id: str
    name: str


@dataclass(frozen=True, slots=True)
class Location:
    id: str
    project_id: str
    device_id: str
    name: str
    root: str
    role: LocationRole
    availability: Availability


@dataclass(frozen=True, slots=True)
class FileObservation:
    path: str
    kind: EntryKind
    state: ObservationState = ObservationState.PRESENT
    size: int | None = None
    modified_ns: int | None = None
    content_hash: str | None = None
    error: str | None = None

    def __post_init__(self):
        validate_relative_path(self.path)
        if self.size is not None and self.size < 0:
            raise ValueError("File size must be nonnegative")


@dataclass(frozen=True, slots=True)
class ScanIssue:
    path: str
    message: str


@dataclass(frozen=True, slots=True)
class ScanResult:
    entries: tuple[FileObservation, ...]
    issues: tuple[ScanIssue, ...]
    complete: bool


@dataclass(frozen=True, slots=True)
class SnapshotSummary:
    id: str
    project_id: str
    location_id: str
    device_id: str
    created_at: str
    complete: bool
    entry_count: int
    issue_count: int


@dataclass(frozen=True, slots=True)
class Snapshot:
    summary: SnapshotSummary
    entries: tuple[FileObservation, ...]
    issues: tuple[ScanIssue, ...]


class DifferenceStatus(StrEnum):
    LEFT_ONLY = "left_only"
    RIGHT_ONLY = "right_only"
    MODIFIED = "modified"
    UNCHANGED = "unchanged"
    MOVED = "moved"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class Difference:
    status: DifferenceStatus
    left: FileObservation | None
    right: FileObservation | None
    reason: str | None = None
