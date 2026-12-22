from datetime import datetime, timezone
from sqlite3 import Connection

from sync_app.models import (
    EntryKind, FileObservation, Location, ObservationState, ScanIssue, ScanResult,
    Snapshot, SnapshotSummary, new_id,
)
from sync_app.storage.database import Database

SUMMARY_QUERY = """
SELECT s.id, l.project_id, s.location_id, l.device_id, s.created_at, s.complete,
 (SELECT count(*) FROM snapshot_entries e WHERE e.snapshot_id = s.id) AS entry_count,
 (SELECT count(*) FROM snapshot_issues i WHERE i.snapshot_id = s.id) AS issue_count
FROM snapshots s JOIN locations l ON l.id = s.location_id
"""


class SnapshotRepository:
    def __init__(self, database: Database):
        self.database = database

    def capture(self, location: Location, result: ScanResult) -> SnapshotSummary:
        summary = SnapshotSummary(new_id(), location.project_id, location.id, location.device_id,
                                  datetime.now(timezone.utc).isoformat(), result.complete,
                                  len(result.entries), len(result.issues))
        with self.database.transaction(write=True) as connection:
            self.insert(connection, Snapshot(summary, result.entries, result.issues))
        return summary

    def list(self, project_id: str) -> list[SnapshotSummary]:
        with self.database.transaction() as connection:
            if connection.execute("SELECT 1 FROM projects WHERE id = ?", (project_id,)).fetchone() is None:
                raise KeyError("Project not found")
            rows = connection.execute(SUMMARY_QUERY + " WHERE l.project_id = ? ORDER BY s.created_at DESC, s.id",
                                      (project_id,)).fetchall()
        return [self.summary(row) for row in rows]

    def get(self, snapshot_id: str, project_id: str | None = None) -> Snapshot:
        with self.database.transaction() as connection:
            result = self.read(connection, snapshot_id)
        if result is None or (project_id is not None and result.summary.project_id != project_id):
            raise KeyError("Snapshot not found")
        return result

    @staticmethod
    def summary(row) -> SnapshotSummary:
        values = dict(row)
        values["complete"] = bool(values["complete"])
        return SnapshotSummary(**values)

    @classmethod
    def read(cls, connection: Connection, snapshot_id: str) -> Snapshot | None:
        row = connection.execute(SUMMARY_QUERY + " WHERE s.id = ?", (snapshot_id,)).fetchone()
        if row is None:
            return None
        summary = cls.summary(row)
        entries = connection.execute(
            "SELECT path, kind, state, size, modified_ns, content_hash, error "
            "FROM snapshot_entries WHERE snapshot_id = ? ORDER BY path", (snapshot_id,)
        ).fetchall()
        issues = connection.execute(
            "SELECT path, message FROM snapshot_issues WHERE snapshot_id = ? ORDER BY position", (snapshot_id,)
        ).fetchall()
        observations = []
        for entry in entries:
            values = dict(entry)
            values["kind"] = EntryKind(values["kind"])
            values["state"] = ObservationState(values["state"])
            observations.append(FileObservation(**values))
        return Snapshot(summary, tuple(observations), tuple(ScanIssue(**dict(issue)) for issue in issues))

    @staticmethod
    def insert(connection: Connection, snapshot: Snapshot) -> None:
        summary = snapshot.summary
        location = connection.execute(
            "SELECT project_id, device_id FROM locations WHERE id = ?", (summary.location_id,)
        ).fetchone()
        if location is None or (location["project_id"], location["device_id"]) != (
            summary.project_id, summary.device_id
        ):
            raise ValueError("Snapshot location identity does not match the catalog")
        connection.execute("INSERT INTO snapshots VALUES (?, ?, ?, ?)",
                           (summary.id, summary.location_id, summary.created_at, summary.complete))
        connection.executemany(
            "INSERT INTO snapshot_entries VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            ((summary.id, entry.path, entry.kind, entry.state, entry.size, entry.modified_ns,
              entry.content_hash, entry.error) for entry in snapshot.entries),
        )
        connection.executemany(
            "INSERT INTO snapshot_issues VALUES (?, ?, ?, ?)",
            ((summary.id, index, issue.path, issue.message) for index, issue in enumerate(snapshot.issues)),
        )
