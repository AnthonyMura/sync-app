import json
from dataclasses import asdict
from uuid import UUID

import pytest

from sync_app.models import Availability, EntryKind, FileObservation, LocationRole
from sync_app.storage import resolve_entry
from sync_app.storage.catalog import Catalog
from sync_app.storage.database import Database


def test_catalog_persists_same_drive_locations_and_device(tmp_path):
    database_path = tmp_path / "metadata.sqlite3"
    work = tmp_path / "work"
    backup = tmp_path / "backup"
    work.mkdir()
    backup.mkdir()

    catalog = Catalog(Database(database_path))
    project = catalog.create_project("Design")
    source = catalog.register_location(project.id, "Work", str(work), LocationRole.WORKING)
    target = catalog.register_location(project.id, "Backup", str(backup), LocationRole.BACKUP)
    assert source.id != target.id
    assert source.availability == Availability.AVAILABLE
    assert UUID(source.id)

    restarted = Catalog(Database(database_path))
    assert restarted.device.id == catalog.device.id
    assert restarted.list_projects() == [project]
    assert set(restarted.list_locations(project.id)) == {source, target}

    backup.rmdir()
    locations = {item.id: item for item in restarted.list_locations(project.id)}
    assert locations[target.id].availability == Availability.MISSING


def test_rejects_duplicate_nested_relative_or_file_locations(tmp_path):
    catalog = Catalog(Database(tmp_path / "metadata.sqlite3"))
    project = catalog.create_project("Project")
    root = tmp_path / "work"
    root.mkdir()
    child = root / "child"
    child.mkdir()
    file = tmp_path / "document.txt"
    file.write_text("test")
    catalog.register_location(project.id, "Work", str(root), LocationRole.WORKING)
    for path in (str(root), str(child), "relative", str(file), str(tmp_path)):
        with pytest.raises(ValueError):
            catalog.register_location(project.id, "Invalid", path, LocationRole.BACKUP)
    assert len(catalog.list_locations(project.id)) == 1


def test_observation_serialization_and_containment(tmp_path):
    observation = FileObservation("assets/a.png", EntryKind.FILE, size=1)
    assert json.loads(json.dumps(asdict(observation)))["kind"] == "file"
    assert resolve_entry(tmp_path, observation.path) == tmp_path / "assets" / "a.png"
    for value in ("../escape", "/absolute", "C:/file", "a\\b", "a//b", "CON.txt", "a."):
        with pytest.raises(ValueError):
            FileObservation(value, EntryKind.FILE)


def test_unavailable_root_can_be_registered_for_later(tmp_path):
    catalog = Catalog(Database(tmp_path / "metadata.sqlite3"))
    project = catalog.create_project("Project")
    missing = tmp_path / "not-mounted"
    registered = catalog.register_location(project.id, "Backup", str(missing), LocationRole.BACKUP)
    assert registered.availability == Availability.MISSING
    assert not missing.exists()


def test_unknown_project_is_rejected(tmp_path):
    catalog = Catalog(Database(tmp_path / "metadata.sqlite3"))
    with pytest.raises(KeyError):
        catalog.register_location("missing", "Work", str(tmp_path / "work"), LocationRole.WORKING)
