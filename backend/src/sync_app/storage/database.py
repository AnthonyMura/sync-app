from contextlib import contextmanager
from pathlib import Path
import sqlite3

SCHEMA_VERSION = 4

SCHEMA_V1 = (
    "CREATE TABLE devices (id TEXT PRIMARY KEY, name TEXT NOT NULL)",
    "CREATE TABLE installation (singleton INTEGER PRIMARY KEY CHECK (singleton = 1), "
    "device_id TEXT NOT NULL REFERENCES devices(id))",
    "CREATE TABLE projects (id TEXT PRIMARY KEY, name TEXT NOT NULL)",
    "CREATE TABLE locations (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id), "
    "device_id TEXT NOT NULL REFERENCES devices(id), name TEXT NOT NULL, root TEXT NOT NULL, "
    "role TEXT NOT NULL CHECK (role IN ('working', 'backup', 'team', 'other')))",
    "CREATE INDEX locations_project_device ON locations(project_id, device_id)",
)

SCHEMA_V2 = (
    "CREATE TABLE snapshots (id TEXT PRIMARY KEY, location_id TEXT NOT NULL REFERENCES locations(id), "
    "created_at TEXT NOT NULL, complete INTEGER NOT NULL CHECK (complete IN (0, 1)))",
    "CREATE INDEX snapshots_location_time ON snapshots(location_id, created_at DESC)",
    "CREATE TABLE snapshot_entries (snapshot_id TEXT NOT NULL REFERENCES snapshots(id), "
    "path TEXT NOT NULL, kind TEXT NOT NULL, state TEXT NOT NULL, size INTEGER, modified_ns INTEGER, "
    "content_hash TEXT, error TEXT, PRIMARY KEY (snapshot_id, path))",
    "CREATE TABLE snapshot_issues (snapshot_id TEXT NOT NULL REFERENCES snapshots(id), "
    "position INTEGER NOT NULL, path TEXT NOT NULL, message TEXT NOT NULL, "
    "PRIMARY KEY (snapshot_id, position))",
)

SCHEMA_V3 = (
    "CREATE TABLE sync_plans (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id), "
    "source_snapshot_id TEXT NOT NULL REFERENCES snapshots(id), destination_snapshot_id TEXT NOT NULL REFERENCES snapshots(id), "
    "source_location_id TEXT NOT NULL REFERENCES locations(id), destination_location_id TEXT NOT NULL REFERENCES locations(id), "
    "created_at TEXT NOT NULL, mode TEXT NOT NULL, status TEXT NOT NULL)",
    "CREATE INDEX sync_plans_project ON sync_plans(project_id, created_at DESC)",
    "CREATE TABLE sync_operations (id TEXT PRIMARY KEY, plan_id TEXT NOT NULL REFERENCES sync_plans(id), "
    "position INTEGER NOT NULL, action TEXT NOT NULL, source_path TEXT NOT NULL, destination_path TEXT NOT NULL, "
    "source_size INTEGER, source_hash TEXT, destination_hash TEXT, status TEXT NOT NULL, message TEXT, "
    "UNIQUE(plan_id, position))",
    "CREATE TABLE sync_attempts (id INTEGER PRIMARY KEY AUTOINCREMENT, operation_id TEXT NOT NULL REFERENCES sync_operations(id), "
    "status TEXT NOT NULL, message TEXT, recorded_at TEXT NOT NULL)",
)

SCHEMA_V4 = (
    "CREATE TABLE file_versions (id TEXT PRIMARY KEY REFERENCES sync_operations(id), "
    "project_id TEXT NOT NULL REFERENCES projects(id), location_id TEXT NOT NULL REFERENCES locations(id), "
    "path TEXT NOT NULL, content_hash TEXT NOT NULL, size INTEGER NOT NULL, modified_ns INTEGER NOT NULL, "
    "created_at TEXT NOT NULL, action TEXT NOT NULL)",
    "CREATE INDEX file_versions_project ON file_versions(project_id, created_at DESC)",
)

MIGRATIONS = {1: SCHEMA_V1, 2: SCHEMA_V2, 3: SCHEMA_V3, 4: SCHEMA_V4}


class Database:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.transaction(write=True) as connection:
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version > SCHEMA_VERSION:
                raise RuntimeError(f"Unsupported database schema version: {version}")
            for target in range(version + 1, SCHEMA_VERSION + 1):
                for statement in MIGRATIONS[target]:
                    connection.execute(statement)
                connection.execute(f"PRAGMA user_version = {target}")

    @property
    def version_directory(self) -> Path:
        return self.path.with_name(self.path.name + ".versions")

    @contextmanager
    def transaction(self, *, write=False):
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield connection
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()
