import json
import sqlite3
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from sync_app.api import create_app
from sync_app.api.scan_jobs import ScanJobs
from sync_app.diff import compare_snapshots
from sync_app.models import (
    DifferenceStatus, EntryKind, FileObservation, LocationRole, ObservationState, Snapshot,
)
from sync_app.scanner import scan_directory
from sync_app.snapshots.exchange import SnapshotExchange
from sync_app.snapshots.repository import SnapshotRepository
from sync_app.storage.catalog import Catalog
from sync_app.storage.database import Database, SCHEMA_V1, SCHEMA_V2, SCHEMA_VERSION


def test_existing_database_migrates_without_losing_projects(tmp_path):
    database_path = tmp_path / "existing.sqlite3"
    with sqlite3.connect(database_path) as connection:
        for statement in SCHEMA_V1:
            connection.execute(statement)
        connection.execute("PRAGMA user_version = 1")
        connection.execute("INSERT INTO devices VALUES ('device', 'Existing PC')")
        connection.execute("INSERT INTO installation VALUES (1, 'device')")
        connection.execute("INSERT INTO projects VALUES ('project', 'Existing project')")
        connection.execute("INSERT INTO locations VALUES ('location', 'project', 'device', 'Work', ?, 'working')",
                           (str(tmp_path / "work"),))
    database = Database(database_path)
    catalog = Catalog(database)
    assert catalog.device.name == "Existing PC"
    assert catalog.list_projects()[0].name == "Existing project"
    assert catalog.list_locations("project")[0].id == "location"
    assert SnapshotRepository(database).list("project") == []
    with database.transaction() as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION


def test_v2_snapshot_data_survives_synchronization_migration(tmp_path):
    database_path = tmp_path / "existing.sqlite3"
    with sqlite3.connect(database_path) as connection:
        for statement in (*SCHEMA_V1, *SCHEMA_V2):
            connection.execute(statement)
        connection.execute("PRAGMA user_version = 2")
        connection.execute("INSERT INTO devices VALUES ('device', 'Existing PC')")
        connection.execute("INSERT INTO installation VALUES (1, 'device')")
        connection.execute("INSERT INTO projects VALUES ('project', 'Existing project')")
        connection.execute("INSERT INTO locations VALUES ('location', 'project', 'device', 'Work', ?, 'working')",
                           (str(tmp_path / "work"),))
        connection.execute("INSERT INTO snapshots VALUES ('snapshot', 'location', '2026-01-01T00:00:00+00:00', 1)")
        connection.execute("INSERT INTO snapshot_entries VALUES ('snapshot', 'old.txt', 'file', 'present', 3, 0, ?, NULL)",
                           ("a" * 64,))
    database = Database(database_path)
    snapshot = SnapshotRepository(database).get("snapshot")
    assert snapshot.summary.project_id == "project"
    assert snapshot.entries[0].path == "old.txt"
    assert snapshot.entries[0].content_hash == "a" * 64


def test_snapshot_capture_comparison_and_immutable_history(tmp_path):
    database = Database(tmp_path / "db.sqlite3")
    catalog = Catalog(database)
    repo = SnapshotRepository(database)
    project = catalog.create_project("Project")
    work, backup = tmp_path / "work", tmp_path / "backup"
    work.mkdir()
    backup.mkdir()
    for path, content in (
        (work / "new.bin", b"new"), (backup / "old.bin", b"old"),
        (work / "same.bin", b"same"), (backup / "same.bin", b"same"),
        (work / "changed.bin", b"first"), (backup / "changed.bin", b"second"),
        (work / "renamed.bin", b"move"), (backup / "original.bin", b"move"),
    ):
        path.write_bytes(content)
    source = catalog.register_location(project.id, "Work", str(work), LocationRole.WORKING)
    target = catalog.register_location(project.id, "Backup", str(backup), LocationRole.BACKUP)
    first = repo.capture(source, scan_directory(work))
    second = repo.capture(target, scan_directory(backup))
    comparison = compare_snapshots(repo.get(first.id), repo.get(second.id))
    assert {item.status for item in comparison} == {
        DifferenceStatus.LEFT_ONLY, DifferenceStatus.RIGHT_ONLY, DifferenceStatus.UNCHANGED,
        DifferenceStatus.MODIFIED, DifferenceStatus.MOVED,
    }
    move = next(item for item in comparison if item.status == DifferenceStatus.MOVED)
    assert move.left.path == "renamed.bin"
    assert move.right.path == "original.bin"
    (work / "new.bin").write_bytes(b"edited")
    newer = repo.capture(source, scan_directory(work))
    old_entry = next(item for item in repo.get(first.id).entries if item.path == "new.bin")
    new_entry = next(item for item in repo.get(newer.id).entries if item.path == "new.bin")
    assert old_entry.content_hash != new_entry.content_hash
    assert len(SnapshotRepository(Database(database.path)).list(project.id)) == 3

    incomplete = replace(repo.get(second.id), summary=replace(second, complete=False))
    result = compare_snapshots(repo.get(first.id), incomplete)
    assert next(item for item in result if item.left and item.left.path == "new.bin").status == DifferenceStatus.UNKNOWN
    unreadable = replace(repo.get(first.id).entries[0], state=ObservationState.UNREADABLE, content_hash=None)
    partial = replace(repo.get(first.id), entries=(unreadable,), summary=replace(first, complete=False))
    assert all(item.status == DifferenceStatus.UNKNOWN for item in compare_snapshots(partial, incomplete))


def test_manifest_roundtrip_and_idempotent_import(tmp_path):
    original = Database(tmp_path / "original.sqlite3")
    catalog = Catalog(original)
    repo = SnapshotRepository(original)
    project = catalog.create_project("Shared project")
    root = tmp_path / "work"
    root.mkdir()
    (root / "file.bin").write_bytes(b"manifest")
    location = catalog.register_location(project.id, "Working", str(root), LocationRole.WORKING)
    summary = repo.capture(location, scan_directory(root))
    manifest_path = tmp_path / "snapshot.json"
    SnapshotExchange(repo).export(project.id, summary.id, manifest_path)
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == 1
    assert "root" not in payload["location"]

    imported_db = Database(tmp_path / "imported.sqlite3")
    imported_catalog = Catalog(imported_db)
    imported_repo = SnapshotRepository(imported_db)
    exchange = SnapshotExchange(imported_repo)
    assert exchange.import_file(manifest_path) == summary
    assert exchange.import_file(manifest_path) == summary
    assert imported_repo.get(summary.id) == repo.get(summary.id)
    assert imported_catalog.list_projects() == [project]
    assert imported_catalog.list_locations(project.id)[0].availability == "remote"
    assert len(imported_repo.list(project.id)) == 1

    payload["snapshot"]["entries"][0]["content_hash"] = "0" * 64
    manifest_path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="different content"):
        exchange.import_file(manifest_path)
    payload["snapshot"]["entries"][0]["path"] = "../escape"
    manifest_path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError):
        exchange.import_file(manifest_path)
    assert imported_repo.get(summary.id) == repo.get(summary.id)


def test_snapshot_api_scans_compares_and_exports(tmp_path):
    root, backup = tmp_path / "work", tmp_path / "backup"
    root.mkdir()
    backup.mkdir()
    (root / "report.txt").write_text("new")
    (backup / "report.txt").write_text("old")
    with TestClient(create_app(tmp_path / "db.sqlite3", "secret")) as client:
        client.headers["Authorization"] = "Bearer secret"
        project = client.post("/projects", json={"name": "Project"}).json()
        project_route = f"/projects/{project['id']}"
        ids = []
        for name, folder in (("Working", root), ("Backup", backup)):
            location = client.post(project_route + "/locations", json={"name": name, "root": str(folder)}).json()
            started = client.post(f"{project_route}/locations/{location['id']}/scan")
            assert started.status_code == 202
            job = client.get(f"/scan-jobs/{started.json()['id']}").json()
            assert job["status"] == "completed"
            assert job["scanned"] == 1
            ids.append(job["snapshot"]["id"])
        assert len(client.get(project_route + "/snapshots").json()) == 2
        comparison = client.post(project_route + "/compare", json={"left_id": ids[0], "right_id": ids[1]})
        assert comparison.status_code == 200
        assert comparison.json()["differences"][0]["status"] == "modified"
        path = tmp_path / "snapshot.json"
        assert client.post(f"{project_route}/snapshots/{ids[0]}/export", json={"path": str(path)}).status_code == 200
        assert client.post("/snapshots/import", json={"path": str(path)}).status_code == 201
        assert len(client.get(project_route + "/snapshots").json()) == 2


def test_export_rejects_destination_inside_registered_root(tmp_path):
    root = tmp_path / "work"
    root.mkdir()
    (root / "report.txt").write_text("new")
    with TestClient(create_app(tmp_path / "db.sqlite3", "secret")) as client:
        client.headers["Authorization"] = "Bearer secret"
        project = client.post("/projects", json={"name": "Project"}).json()
        project_route = f"/projects/{project['id']}"
        location = client.post(project_route + "/locations",
                               json={"name": "Working", "root": str(root)}).json()
        started = client.post(f"{project_route}/locations/{location['id']}/scan")
        job = client.get(f"/scan-jobs/{started.json()['id']}").json()
        snapshot_id = job["snapshot"]["id"]
        inside = client.post(f"{project_route}/snapshots/{snapshot_id}/export",
                             json={"path": str(root / "snapshot.json")})
        assert inside.status_code == 400
        assert "registered folder" in inside.json()["detail"]
        outside = client.post(f"{project_route}/snapshots/{snapshot_id}/export",
                              json={"path": str(tmp_path / "snapshot.json")})
        assert outside.status_code == 200


def test_ambiguous_names_and_duplicate_hashes_do_not_suggest_moves(tmp_path):
    database = Database(tmp_path / "db.sqlite3")
    catalog = Catalog(database)
    repo = SnapshotRepository(database)
    project = catalog.create_project("Project")
    root = tmp_path / "work"
    root.mkdir()
    location = catalog.register_location(project.id, "Work", str(root), LocationRole.WORKING)
    summary = repo.capture(location, scan_directory(root))
    digest = "a" * 64
    def observation(path):
        return FileObservation(path, EntryKind.FILE, size=1, content_hash=digest)

    left = Snapshot(summary, (observation("A.txt"), observation("a.txt"), observation("other.txt")), ())
    right = Snapshot(summary, (observation("A.txt"), observation("renamed.txt")), ())
    result = compare_snapshots(left, right)
    assert sum(item.status == DifferenceStatus.UNKNOWN for item in result) == 3
    assert not any(item.status == DifferenceStatus.MOVED for item in result)


def test_cancelled_scan_does_not_save_snapshot(tmp_path):
    database = Database(tmp_path / "db.sqlite3")
    catalog = Catalog(database)
    repo = SnapshotRepository(database)
    project = catalog.create_project("Project")
    root = tmp_path / "work"
    root.mkdir()
    location = catalog.register_location(project.id, "Working", str(root), LocationRole.WORKING)
    jobs = ScanJobs(repo)
    job = jobs.create(location)
    jobs.cancel(job["id"])
    jobs.run(job["id"])
    assert jobs.status(job["id"])["status"] == "cancelled"
    assert repo.list(project.id) == []
