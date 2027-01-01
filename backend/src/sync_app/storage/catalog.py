from pathlib import Path
import socket

from sync_app.models import Availability, Device, Location, LocationRole, Project, new_id
from sync_app.storage import normalize_root, root_availability, roots_overlap
from sync_app.storage.database import Database


def clean_name(value: str) -> str:
    name = value.strip()
    if not name or len(name) > 200:
        raise ValueError("Name must contain 1 to 200 characters")
    return name


class Catalog:
    def __init__(self, database: Database):
        self.database = database
        with database.transaction(write=True) as connection:
            row = connection.execute(
                "SELECT d.* FROM devices d JOIN installation i ON i.device_id = d.id"
            ).fetchone()
            if row:
                self.device = Device(**dict(row))
            else:
                self.device = Device(new_id(), socket.gethostname())
                connection.execute("INSERT INTO devices VALUES (?, ?)", (self.device.id, self.device.name))
                connection.execute("INSERT INTO installation VALUES (1, ?)", (self.device.id,))

    def list_projects(self) -> list[Project]:
        with self.database.transaction() as connection:
            rows = connection.execute("SELECT * FROM projects ORDER BY name, id").fetchall()
        return [Project(**dict(row)) for row in rows]

    def create_project(self, name: str) -> Project:
        project = Project(new_id(), clean_name(name))
        with self.database.transaction(write=True) as connection:
            connection.execute("INSERT INTO projects VALUES (?, ?)", (project.id, project.name))
        return project

    def list_locations(self, project_id: str) -> list[Location]:
        with self.database.transaction() as connection:
            self._require_project(connection, project_id)
            rows = connection.execute(
                "SELECT l.*, d.name AS device_name FROM locations l JOIN devices d ON d.id = l.device_id "
                "WHERE l.project_id = ? ORDER BY l.name, l.id", (project_id,)
            ).fetchall()
        return [self._location(row) for row in rows]

    def get_location(self, project_id: str, location_id: str) -> Location:
        with self.database.transaction() as connection:
            row = connection.execute(
                "SELECT l.*, d.name AS device_name FROM locations l JOIN devices d ON d.id = l.device_id "
                "WHERE l.project_id = ? AND l.id = ?", (project_id, location_id)
            ).fetchone()
        if row is None:
            raise KeyError("Location not found")
        return self._location(row)

    def register_location(self, project_id: str, name: str, path: str, role: LocationRole) -> Location:
        root = normalize_root(path)
        availability = root_availability(root)
        if availability == Availability.INACCESSIBLE:
            raise ValueError("Location is inaccessible or is not a directory")
        if self.database.path.resolve().is_relative_to(root):
            raise ValueError("Location contains the application metadata database")
        if roots_overlap(root, self.database.version_directory.resolve()):
            raise ValueError("Location overlaps the application version archive")
        location = Location(new_id(), project_id, self.device.id, clean_name(name), str(root),
                            role, availability, self.device.name)
        with self.database.transaction(write=True) as connection:
            self._require_project(connection, project_id)
            rows = connection.execute(
                "SELECT root FROM locations WHERE project_id = ? AND device_id = ? AND root != ''",
                (project_id, self.device.id),
            )
            if any(roots_overlap(root, normalize_root(row["root"])) for row in rows):
                raise ValueError("Location overlaps another registered location in this project")
            connection.execute(
                "INSERT INTO locations VALUES (?, ?, ?, ?, ?, ?)",
                (location.id, location.project_id, location.device_id, location.name,
                 location.root, location.role.value),
            )
        return location

    def list_roots(self) -> list[str]:
        with self.database.transaction() as connection:
            rows = connection.execute(
                "SELECT root FROM locations WHERE root <> '' ORDER BY root"
            ).fetchall()
        return [row["root"] for row in rows]

    def _location(self, row) -> Location:
        values = dict(row)
        values["role"] = LocationRole(values["role"])
        values["availability"] = (
            root_availability(Path(values["root"]))
            if values["device_id"] == self.device.id and values["root"]
            else Availability.REMOTE
        )
        return Location(**values)

    @staticmethod
    def _require_project(connection, project_id):
        if connection.execute("SELECT 1 FROM projects WHERE id = ?", (project_id,)).fetchone() is None:
            raise KeyError("Project not found")
