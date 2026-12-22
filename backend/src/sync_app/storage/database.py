from contextlib import contextmanager
from pathlib import Path
import sqlite3

SCHEMA_VERSION = 1

SCHEMA = (
    "CREATE TABLE devices (id TEXT PRIMARY KEY, name TEXT NOT NULL)",
    "CREATE TABLE installation (singleton INTEGER PRIMARY KEY CHECK (singleton = 1), "
    "device_id TEXT NOT NULL REFERENCES devices(id))",
    "CREATE TABLE projects (id TEXT PRIMARY KEY, name TEXT NOT NULL)",
    "CREATE TABLE locations (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id), "
    "device_id TEXT NOT NULL REFERENCES devices(id), name TEXT NOT NULL, root TEXT NOT NULL, "
    "role TEXT NOT NULL CHECK (role IN ('working', 'backup', 'team', 'other')))",
    "CREATE INDEX locations_project_device ON locations(project_id, device_id)",
)


class Database:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.transaction(write=True) as connection:
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                for statement in SCHEMA:
                    connection.execute(statement)
                connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            elif version != SCHEMA_VERSION:
                raise RuntimeError(f"Unsupported database schema version: {version}")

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
