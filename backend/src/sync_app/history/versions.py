from pathlib import Path
from uuid import UUID

from sync_app.models import FileVersion, OperationAction
from sync_app.storage import roots_overlap, unsupported_entry
from sync_app.storage.database import Database


class VersionStore:
    def __init__(self, database: Database):
        self.database = database

    @staticmethod
    def _version(row) -> FileVersion:
        values = dict(row)
        values["action"] = OperationAction(values["action"])
        return FileVersion(**values)

    def list(self, project_id: str) -> list[FileVersion]:
        with self.database.transaction() as connection:
            rows = connection.execute(
                "SELECT * FROM file_versions WHERE project_id = ? ORDER BY created_at DESC, id", (project_id,)
            ).fetchall()
        return [self._version(row) for row in rows]

    def get(self, project_id: str, version_id: str) -> FileVersion | None:
        with self.database.transaction() as connection:
            row = connection.execute(
                "SELECT * FROM file_versions WHERE project_id = ? AND id = ?", (project_id, version_id)
            ).fetchone()
        return self._version(row) if row else None

    def save(self, version: FileVersion):
        with self.database.transaction(write=True) as connection:
            connection.execute("INSERT INTO file_versions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (
                version.id, version.project_id, version.location_id, version.path, version.content_hash,
                version.size, version.modified_ns, version.created_at, version.action,
            ))

    def content_path(self, version_id: str, *, create: bool = False) -> Path:
        if str(UUID(version_id)) != version_id:
            raise ValueError("Invalid version identity")
        root = self.database.version_directory.resolve(strict=False)
        expected = self.database.path.parent.resolve(strict=True) / self.database.version_directory.name
        if root != expected:
            raise ValueError("Version archive path changed")
        if create:
            with self.database.transaction() as connection:
                roots = connection.execute("SELECT root FROM locations WHERE root != ''").fetchall()
            if any(roots_overlap(root, Path(row["root"]).resolve(strict=False)) for row in roots):
                raise ValueError("Version archive overlaps a registered project location")
            root.mkdir(exist_ok=True)
        if root.exists() and (not root.is_dir() or unsupported_entry(root.lstat())):
            raise ValueError("Version archive is not a regular directory")
        return root / (version_id + ".bin")
