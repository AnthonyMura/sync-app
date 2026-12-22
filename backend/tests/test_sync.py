from pathlib import Path
from threading import Event

import pytest
from fastapi.testclient import TestClient

from sync_app.api import create_app
from sync_app.executor import SyncExecutor, copy_file
from sync_app.history import SyncHistory
from sync_app.history.versions import VersionStore
from sync_app.models import LocationRole, OperationAction, OperationStatus, PlanStatus, SyncMode
from sync_app.planner import create_plan
from sync_app.scanner import scan_directory
from sync_app.snapshots.repository import SnapshotRepository
from sync_app.storage.catalog import Catalog
from sync_app.storage.database import Database
from sync_app.storage.service_lock import exclusive_service


@pytest.fixture
def workspace(tmp_path):
    database = Database(tmp_path / "metadata.sqlite3")
    catalog = Catalog(database)
    project = catalog.create_project("Project")
    work, backup = tmp_path / "work", tmp_path / "backup"
    work.mkdir()
    backup.mkdir()
    (work / "nested").mkdir()
    (work / "empty").mkdir()
    (work / "nested" / "new.bin").write_bytes(b"new")
    (work / "report.txt").write_bytes(b"new report")
    (backup / "report.txt").write_bytes(b"old report")
    (backup / "backup-only.txt").write_bytes(b"keep")
    source = catalog.register_location(project.id, "Work", str(work), LocationRole.WORKING)
    destination = catalog.register_location(project.id, "Backup", str(backup), LocationRole.BACKUP)
    repository = SnapshotRepository(database)
    left = repository.get(repository.capture(source, scan_directory(work)).id)
    right = repository.get(repository.capture(destination, scan_directory(backup)).id)
    return catalog, source, destination, left, right, SyncHistory(database)


def plan_for(workspace, mode=SyncMode.UPDATE, selected=None):
    catalog, source, destination, left, right, history = workspace
    plan = create_plan(left, right, source, destination, catalog.device.id, mode, selected)
    history.save(plan)
    return plan


def run_plan(workspace, plan, cancel=None):
    catalog, source, destination, _, _, history = workspace
    claimed = history.claim(plan.project_id, plan.id)
    SyncExecutor(history).run(claimed, source, destination, catalog.device.id, cancel or Event())
    return history.get(plan.project_id, plan.id)


def test_update_previews_then_copies_new_and_modified_preserving_backup(workspace):
    _, source, destination, _, _, history = workspace
    work, backup = Path(source.root), Path(destination.root)
    plan = plan_for(workspace)
    assert plan.status == PlanStatus.PREVIEW
    assert (backup / "report.txt").read_bytes() == b"old report"
    assert not (backup / "nested").exists()
    assert len(plan.operations) == 4
    result = run_plan(workspace, plan)
    assert result.status == PlanStatus.COMPLETED
    assert all(operation.status == OperationStatus.SUCCEEDED for operation in result.operations)
    assert (backup / "report.txt").read_bytes() == b"new report"
    assert (backup / "nested" / "new.bin").read_bytes() == b"new"
    assert (backup / "empty").is_dir()
    assert (backup / "backup-only.txt").read_bytes() == b"keep"
    assert (work / "report.txt").read_bytes() == b"new report"
    assert not list(backup.rglob(".sync-app-transfer-*.tmp"))
    assert SyncHistory(Database(history.database.path)).get(plan.project_id, plan.id) == result


def test_manual_selection_adds_parent_directory_only(workspace):
    _, _, destination, _, _, _ = workspace
    backup = Path(destination.root)
    plan = plan_for(workspace, SyncMode.MANUAL, ["nested/new.bin"])
    assert [operation.destination_path for operation in plan.operations] == ["nested", "nested/new.bin"]
    assert run_plan(workspace, plan).status == PlanStatus.COMPLETED
    assert (backup / "nested" / "new.bin").read_bytes() == b"new"
    assert (backup / "report.txt").read_bytes() == b"old report"
    assert not (backup / "empty").exists()
    with pytest.raises(ValueError, match="cannot be copied"):
        plan_for(workspace, SyncMode.MANUAL, ["backup-only.txt"])


def test_changed_destination_and_source_are_rejected_and_retryable(workspace):
    _, source, destination, _, _, _ = workspace
    work, backup = Path(source.root), Path(destination.root)
    plan = plan_for(workspace, SyncMode.MANUAL, ["report.txt"])
    (backup / "report.txt").write_bytes(b"someone else's edit")
    failed = run_plan(workspace, plan)
    assert failed.status == PlanStatus.PARTIAL
    assert failed.operations[0].status == OperationStatus.FAILED
    assert (backup / "report.txt").read_bytes() == b"someone else's edit"
    (backup / "report.txt").write_bytes(b"old report")
    (work / "report.txt").write_bytes(b"bad report")
    failed_again = run_plan(workspace, plan)
    assert failed_again.status == PlanStatus.PARTIAL
    assert (backup / "report.txt").read_bytes() == b"old report"
    (work / "report.txt").write_bytes(b"new report")
    assert run_plan(workspace, plan).status == PlanStatus.COMPLETED
    assert (backup / "report.txt").read_bytes() == b"new report"


def test_cancellation_after_staging_preserves_original_and_cleans_temp(workspace, monkeypatch):
    _, _, destination, _, _, _ = workspace
    backup = Path(destination.root)
    plan = plan_for(workspace, SyncMode.MANUAL, ["report.txt"])
    cancel = Event()
    from sync_app import executor
    original_hash_file = executor.hash_file

    def cancel_after_verification(path, info):
        result = original_hash_file(path, info)
        if path.name.startswith(".sync-app-transfer-"):
            cancel.set()
        return result

    monkeypatch.setattr(executor, "hash_file", cancel_after_verification)
    result = run_plan(workspace, plan, cancel)
    assert result.status == PlanStatus.CANCELLED
    assert result.operations[0].status == OperationStatus.CANCELLED
    assert (backup / "report.txt").read_bytes() == b"old report"
    assert not list(backup.glob(".sync-app-transfer-*.tmp"))
    monkeypatch.setattr(executor, "hash_file", original_hash_file)
    assert run_plan(workspace, plan).status == PlanStatus.COMPLETED


def test_interrupted_publication_recovers_and_retry_is_idempotent(workspace):
    _, source, destination, _, _, history = workspace
    plan = plan_for(workspace, SyncMode.MANUAL, ["report.txt"])
    claimed = history.claim(plan.project_id, plan.id)
    operation = claimed.operations[0]
    history.record(operation.id, OperationStatus.RUNNING)
    copy_file(Path(source.root), Path(destination.root), operation, Event())
    recovered = SyncHistory(Database(history.database.path))
    recovered.recover()
    assert recovered.get(plan.project_id, plan.id).status == PlanStatus.INTERRUPTED
    assert recovered.get(plan.project_id, plan.id).operations[0].status == OperationStatus.INTERRUPTED
    result = run_plan(workspace, plan)
    assert result.status == PlanStatus.COMPLETED
    assert result.operations[0].message == "Destination already matches"
    with history.database.transaction() as connection:
        assert connection.execute("SELECT COUNT(*) FROM sync_attempts WHERE operation_id = ?",
                                  (operation.id,)).fetchone()[0] == 4


def test_real_api_plan_preview_execution_and_history(tmp_path):
    work, backup = tmp_path / "work", tmp_path / "backup"
    work.mkdir()
    backup.mkdir()
    (work / "document.txt").write_text("new")
    (backup / "document.txt").write_text("old")
    with TestClient(create_app(tmp_path / "metadata.sqlite3", "secret")) as client:
        client.headers["Authorization"] = "Bearer secret"
        project = client.post("/projects", json={"name": "Sync test"}).json()
        route = f"/projects/{project['id']}"
        ids = []
        for folder in (work, backup):
            location = client.post(f"{route}/locations", json={"name": folder.name, "root": str(folder)}).json()
            started = client.post(f"{route}/locations/{location['id']}/scan").json()
            ids.append(client.get(f"/scan-jobs/{started['id']}").json()["snapshot"]["id"])
        response = client.post(f"{route}/plans", json={
            "source_snapshot_id": ids[0], "destination_snapshot_id": ids[1], "mode": "update",
        })
        assert response.status_code == 201
        plan = response.json()
        assert plan["status"] == "preview"
        assert (backup / "document.txt").read_text() == "old"
        assert client.post(f"{route}/plans/{plan['id']}/execute").status_code == 202
        result = client.get(f"{route}/plans/{plan['id']}").json()
        assert result["status"] == "completed"
        assert result["operations"][0]["status"] == "succeeded"
        assert (backup / "document.txt").read_text() == "new"
        assert client.get(f"{route}/plans").json()[0]["id"] == plan["id"]
        assert client.post(f"{route}/plans/{plan['id']}/execute").status_code == 400


def test_exclusive_local_database_owner(tmp_path):
    path = tmp_path / "metadata.sqlite3"
    with exclusive_service(path):
        with pytest.raises(RuntimeError, match="Another Sync App backend"):
            with exclusive_service(path):
                pytest.fail("Second owner acquired the same database")
    with exclusive_service(path):
        pass


def test_interrupted_transfer_staging_files_are_not_snapshotted(tmp_path):
    (tmp_path / "document.txt").write_text("normal")
    (tmp_path / ".sync-app-transfer-test-123.tmp").write_text("unfinished")
    scan = scan_directory(tmp_path)
    assert scan.complete
    assert [entry.path for entry in scan.entries] == ["document.txt"]


def test_new_destination_created_at_publication_is_never_overwritten(workspace, monkeypatch):
    _, _, destination, _, _, _ = workspace
    plan = plan_for(workspace, SyncMode.MANUAL, ["nested/new.bin"])
    from sync_app import executor
    publish = executor._publish_new

    def competing_publish(temporary, target):
        target.write_bytes(b"created by another program")
        publish(temporary, target)

    monkeypatch.setattr(executor, "_publish_new", competing_publish)
    result = run_plan(workspace, plan)
    assert result.status == PlanStatus.PARTIAL
    assert result.operations[-1].status == OperationStatus.FAILED
    target = Path(destination.root) / "nested" / "new.bin"
    assert target.read_bytes() == b"created by another program"
    assert not list(target.parent.glob(".sync-app-transfer-*.tmp"))


def test_versioned_update_preserves_replaced_content_and_restores_copy(workspace, tmp_path):
    _, _, destination, _, _, history = workspace
    backup = Path(destination.root)
    plan = plan_for(workspace, SyncMode.VERSIONED)
    store = VersionStore(history.database)
    assert store.list(plan.project_id) == []
    assert (backup / "report.txt").read_bytes() == b"old report"
    result = run_plan(workspace, plan)
    assert result.status == PlanStatus.COMPLETED
    assert (backup / "report.txt").read_bytes() == b"new report"
    assert (backup / "backup-only.txt").read_bytes() == b"keep"
    versions = store.list(plan.project_id)
    assert len(versions) == 1
    version = versions[0]
    assert version.path == "report.txt"
    assert store.content_path(version.id).read_bytes() == b"old report"
    from sync_app.executor import restore_version_copy
    restored = tmp_path / "restored.txt"
    restore_version_copy(store, version, restored)
    assert restored.read_bytes() == b"old report"
    with pytest.raises(ValueError, match="new filename"):
        restore_version_copy(store, version, backup / "report.txt")
    assert (backup / "report.txt").read_bytes() == b"new report"


def test_mirror_preserves_removed_files_and_removes_only_empty_directories(workspace):
    catalog, source, destination, left, _, history = workspace
    backup = Path(destination.root)
    (backup / "old").mkdir()
    (backup / "old" / "nested").mkdir()
    (backup / "old" / "nested" / "archive.bin").write_bytes(b"archived")
    repo = SnapshotRepository(history.database)
    right = repo.get(repo.capture(destination, scan_directory(backup)).id)
    workspace = catalog, source, destination, left, right, history
    plan = plan_for(workspace, SyncMode.MIRROR)
    assert any(operation.action == OperationAction.DELETE_FILE for operation in plan.operations)
    assert any(operation.action == OperationAction.DELETE_DIRECTORY for operation in plan.operations)
    assert (backup / "backup-only.txt").exists()
    result = run_plan(workspace, plan)
    assert result.status == PlanStatus.COMPLETED
    assert not (backup / "backup-only.txt").exists()
    assert not (backup / "old").exists()
    assert (backup / "report.txt").read_bytes() == b"new report"
    store = VersionStore(history.database)
    versions = {version.path: store.content_path(version.id).read_bytes() for version in store.list(plan.project_id)}
    assert versions == {"backup-only.txt": b"keep", "old/nested/archive.bin": b"archived", "report.txt": b"old report"}
    from sync_app.diff import compare_snapshots
    from sync_app.models import DifferenceStatus
    current = repo.get(repo.capture(destination, scan_directory(backup)).id)
    assert all(item.status == DifferenceStatus.UNCHANGED for item in compare_snapshots(left, current))


def test_mirror_requires_complete_snapshots_and_rejects_live_source_reappearance(workspace):
    from dataclasses import replace
    catalog, source, destination, left, right, history = workspace
    incomplete = replace(left, summary=replace(left.summary, complete=False))
    with pytest.raises(ValueError, match="complete"):
        create_plan(incomplete, right, source, destination, catalog.device.id, SyncMode.MIRROR)
    plan = plan_for(workspace, SyncMode.MIRROR)
    (Path(source.root) / "backup-only.txt").write_bytes(b"new source")
    result = run_plan(workspace, plan)
    assert result.status == PlanStatus.PARTIAL
    assert (Path(destination.root) / "backup-only.txt").read_bytes() == b"keep"
    assert any(operation.status == OperationStatus.FAILED and "Source now contains" in operation.message
               for operation in result.operations)


def test_mirror_blocks_removals_after_failed_copy_and_preserves_changed_target(workspace):
    _, source, destination, _, _, history = workspace
    work, backup = Path(source.root), Path(destination.root)
    plan = plan_for(workspace, SyncMode.MIRROR)
    (work / "report.txt").write_bytes(b"unexpected source change")
    result = run_plan(workspace, plan)
    assert result.status == PlanStatus.PARTIAL
    assert (backup / "backup-only.txt").read_bytes() == b"keep"
    assert any(operation.action == OperationAction.DELETE_FILE and "blocked" in operation.message
               for operation in result.operations)
    (work / "report.txt").write_bytes(b"new report")
    (backup / "backup-only.txt").write_bytes(b"new destination edit")
    result = run_plan(workspace, plan)
    assert result.status == PlanStatus.PARTIAL
    assert (backup / "backup-only.txt").read_bytes() == b"new destination edit"
    assert not any(version.path == "backup-only.txt" for version in VersionStore(history.database).list(plan.project_id))


def test_archive_failure_refuses_replacement_and_retry_recovers_staged_version(workspace, monkeypatch):
    _, _, destination, _, _, history = workspace
    backup = Path(destination.root)
    plan = plan_for(workspace, SyncMode.VERSIONED)
    original_save = VersionStore.save

    def fail_save(*args):
        raise OSError("Simulated metadata write failure")

    monkeypatch.setattr(VersionStore, "save", fail_save)
    result = run_plan(workspace, plan)
    assert result.status == PlanStatus.PARTIAL
    assert (backup / "report.txt").read_bytes() == b"old report"
    assert VersionStore(history.database).list(plan.project_id) == []
    monkeypatch.setattr(VersionStore, "save", original_save)
    result = run_plan(workspace, plan)
    assert result.status == PlanStatus.COMPLETED
    store = VersionStore(history.database)
    version = store.list(plan.project_id)[0]
    assert store.content_path(version.id).read_bytes() == b"old report"
    assert (backup / "report.txt").read_bytes() == b"new report"


def test_restore_api_preserves_archived_bytes(workspace, tmp_path):
    catalog, _, _, _, _, history = workspace
    plan = plan_for(workspace, SyncMode.VERSIONED)
    assert run_plan(workspace, plan).status == PlanStatus.COMPLETED
    with TestClient(create_app(history.database.path, "secret")) as client:
        client.headers["Authorization"] = "Bearer secret"
        route = f"/projects/{plan.project_id}/versions"
        version = client.get(route).json()[0]
        target = tmp_path / "restored-report.txt"
        assert client.post(f"{route}/{version['id']}/restore", json={"path": str(target)}).status_code == 200
        assert target.read_bytes() == b"old report"
        assert client.post(f"{route}/{version['id']}/restore", json={"path": str(target)}).status_code == 400
        assert target.read_bytes() == b"old report"


def test_v3_plan_history_survives_version_archive_migration(workspace):
    _, _, _, _, _, history = workspace
    plan = plan_for(workspace, SyncMode.MANUAL, ["report.txt"])
    result = run_plan(workspace, plan)
    with history.database.transaction(write=True) as connection:
        connection.execute("DROP TABLE file_versions")
        connection.execute("PRAGMA user_version = 3")
    migrated = SyncHistory(Database(history.database.path))
    assert migrated.get(plan.project_id, plan.id) == result
    assert VersionStore(migrated.database).list(plan.project_id) == []


def test_mirror_never_recursively_removes_new_destination_content(workspace):
    catalog, source, destination, left, _, history = workspace
    backup = Path(destination.root)
    removed = backup / "old-folder"
    removed.mkdir()
    repo = SnapshotRepository(history.database)
    right = repo.get(repo.capture(destination, scan_directory(backup)).id)
    workspace = catalog, source, destination, left, right, history
    plan = plan_for(workspace, SyncMode.MIRROR)
    unexpected = removed / "new-after-scan.txt"
    unexpected.write_bytes(b"keep")
    result = run_plan(workspace, plan)
    assert result.status == PlanStatus.PARTIAL
    assert unexpected.read_bytes() == b"keep"
    assert any(item.destination_path == "old-folder" and item.status == OperationStatus.FAILED
               for item in result.operations)


def test_corrupt_archive_cannot_be_restored(workspace, tmp_path):
    _, _, _, _, _, history = workspace
    plan = plan_for(workspace, SyncMode.VERSIONED)
    assert run_plan(workspace, plan).status == PlanStatus.COMPLETED
    store = VersionStore(history.database)
    version = store.list(plan.project_id)[0]
    store.content_path(version.id).write_bytes(b"corrupted")
    from sync_app.executor import restore_version_copy
    path = tmp_path / "restored.txt"
    with pytest.raises(ValueError, match="failed content verification"):
        restore_version_copy(store, version, path)
    assert not path.exists()
