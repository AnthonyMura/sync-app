from datetime import datetime, timezone
from dataclasses import dataclass, replace
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Literal
from uuid import UUID
import os
import re

from pydantic import BaseModel, ConfigDict

from sync_app.models import Device, EntryKind, LocationRole, ObservationState, Project, Snapshot
from sync_app.snapshots.repository import SnapshotRepository
from sync_app.storage.catalog import clean_name


@dataclass(frozen=True)
class ManifestLocation:
    id: str
    name: str
    role: LocationRole


class Manifest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal[1]
    hash_algorithm: Literal["blake3"]
    project: Project
    device: Device
    location: ManifestLocation
    snapshot: Snapshot


def _validate(manifest: Manifest) -> None:
    summary = manifest.snapshot.summary
    for identifier in (manifest.project.id, manifest.device.id, manifest.location.id, summary.id):
        if str(UUID(identifier)) != identifier:
            raise ValueError("Invalid manifest identity")
    for name in (manifest.project.name, manifest.device.name, manifest.location.name):
        clean_name(name)
    if (summary.project_id, summary.device_id, summary.location_id) != (
        manifest.project.id, manifest.device.id, manifest.location.id
    ):
        raise ValueError("Manifest identities do not match")
    if datetime.fromisoformat(summary.created_at).utcoffset() is None:
        raise ValueError("Snapshot date requires a timezone")
    entries, issues = manifest.snapshot.entries, manifest.snapshot.issues
    if summary.entry_count != len(entries) or summary.issue_count != len(issues):
        raise ValueError("Snapshot counts do not match manifest")
    if len({entry.path for entry in entries}) != len(entries):
        raise ValueError("Manifest contains duplicate paths")
    if summary.complete and (issues or any(entry.state != ObservationState.PRESENT for entry in entries)):
        raise ValueError("Incomplete manifest cannot be marked complete")
    for entry in entries:
        if any(value is not None and not -(2 ** 63) <= value < 2 ** 63
               for value in (entry.size, entry.modified_ns)):
            raise ValueError("File metadata exceeds supported numeric range")
        if entry.content_hash is not None and not re.fullmatch(r"[a-f0-9]{64}", entry.content_hash):
            raise ValueError("Invalid BLAKE3 content hash")
        if entry.state == ObservationState.PRESENT and entry.kind == EntryKind.FILE and (
            entry.content_hash is None or entry.size is None
        ):
            raise ValueError("Present file requires size and content hash")
        if entry.state == ObservationState.PRESENT and entry.kind == EntryKind.UNKNOWN:
            raise ValueError("Present entry must have a known type")


class SnapshotExchange:
    def __init__(self, repository: SnapshotRepository):
        self.repository = repository

    def export(self, project_id: str, snapshot_id: str, path: Path) -> None:
        snapshot = self.repository.get(snapshot_id, project_id)
        with self.repository.database.transaction() as connection:
            row = connection.execute(
                "SELECT p.name AS project_name, d.name AS device_name, l.name, l.role "
                "FROM locations l JOIN projects p ON p.id = l.project_id "
                "JOIN devices d ON d.id = l.device_id WHERE l.id = ?", (snapshot.summary.location_id,)
            ).fetchone()
        manifest = Manifest(schema_version=1, hash_algorithm="blake3", project=Project(project_id, row["project_name"]),
                            device=Device(snapshot.summary.device_id, row["device_name"]),
                            location=ManifestLocation(snapshot.summary.location_id, row["name"],
                                                      LocationRole(row["role"])),
                            snapshot=snapshot)
        if path.resolve() == self.repository.database.path.resolve():
            raise ValueError("Cannot overwrite application metadata")
        temporary = None
        try:
            with NamedTemporaryFile(dir=path.parent, prefix=".sync-snapshot-", suffix=".tmp",
                                    mode="w", encoding="utf-8", delete=False) as handle:
                temporary = Path(handle.name)
                handle.write(manifest.model_dump_json())
            os.replace(temporary, path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def import_file(self, path: Path):
        manifest = Manifest.model_validate_json(path.read_bytes())
        _validate(manifest)
        summary = manifest.snapshot.summary
        summary = replace(summary, created_at=datetime.fromisoformat(summary.created_at).astimezone(timezone.utc).isoformat())
        snapshot = Snapshot(summary, tuple(sorted(manifest.snapshot.entries, key=lambda entry: entry.path)),
                            manifest.snapshot.issues)
        with self.repository.database.transaction(write=True) as connection:
            existing = self.repository.read(connection, summary.id)
            if existing is not None:
                if existing != snapshot:
                    raise ValueError("Snapshot ID already exists with different content")
                return existing.summary
            connection.execute("INSERT OR IGNORE INTO projects VALUES (?, ?)",
                               (manifest.project.id, manifest.project.name))
            connection.execute("INSERT OR IGNORE INTO devices VALUES (?, ?)",
                               (manifest.device.id, manifest.device.name))
            connection.execute("INSERT OR IGNORE INTO locations VALUES (?, ?, ?, ?, ?, ?)",
                               (manifest.location.id, summary.project_id, summary.device_id,
                                manifest.location.name, "", manifest.location.role))
            self.repository.insert(connection, snapshot)
        return summary
