from dataclasses import asdict
from pathlib import Path
from secrets import compare_digest
from threading import Event, Lock

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel

from sync_app.models import LocationRole, SyncMode
from sync_app.api.archive_jobs import ArchiveJobs, archive_formats
from sync_app.api.scan_jobs import ScanJobs
from sync_app.diff import compare_snapshots
from sync_app.executor import SyncExecutor, restore_version_copy
from sync_app.history import SyncHistory
from sync_app.planner import create_plan, validate_locations
from sync_app.snapshots.exchange import SnapshotExchange
from sync_app.snapshots.repository import SnapshotRepository
from sync_app.storage.catalog import Catalog
from sync_app.storage.database import Database


class ProjectInput(BaseModel):
    name: str


class LocationInput(BaseModel):
    name: str
    root: str
    role: LocationRole = LocationRole.OTHER


class CompareInput(BaseModel):
    left_id: str
    right_id: str


class ManifestPath(BaseModel):
    path: str


class ArchiveInput(BaseModel):
    location_id: str
    format: str = "zip"
    include: list[str] | None = None
    destination: str


class PlanInput(BaseModel):
    source_snapshot_id: str
    destination_snapshot_id: str
    mode: SyncMode
    selected_paths: list[str] | None = None


def create_app(database_path: Path, token: str, *, recover_interrupted: bool = False) -> FastAPI:
    if not token:
        raise ValueError("A local API token is required")
    database = Database(database_path)
    catalog = Catalog(database)
    snapshots = SnapshotRepository(database)
    exchange = SnapshotExchange(snapshots)
    jobs = ScanJobs(snapshots)
    archives = ArchiveJobs()
    history = SyncHistory(database)
    executor = SyncExecutor(history)
    coordinator = Lock()
    executions: dict[str, Event] = {}
    if recover_interrupted:
        history.recover()

    def authorize(authorization: str = Header(default="")):
        if not compare_digest(authorization.encode(), f"Bearer {token}".encode()):
            raise HTTPException(status_code=401, detail="Unauthorized")

    app = FastAPI(title="Sync App", docs_url=None, redoc_url=None, openapi_url=None,
                  dependencies=[Depends(authorize)])

    @app.get("/health")
    def health():
        return {"status": "ready", "device": asdict(catalog.device)}

    @app.get("/projects")
    def projects():
        return [asdict(item) for item in catalog.list_projects()]

    @app.post("/projects", status_code=201)
    def create_project(payload: ProjectInput):
        try:
            return asdict(catalog.create_project(payload.name))
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

    @app.get("/projects/{project_id}/locations")
    def locations(project_id: str):
        try:
            return [asdict(item) for item in catalog.list_locations(project_id)]
        except KeyError as error:
            raise HTTPException(status_code=404, detail="Project not found") from error

    @app.post("/projects/{project_id}/locations", status_code=201)
    def register_location(project_id: str, payload: LocationInput):
        try:
            return asdict(catalog.register_location(project_id, payload.name, payload.root, payload.role))
        except KeyError as error:
            raise HTTPException(status_code=404, detail="Project not found") from error
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

    @app.get("/projects/{project_id}/snapshots")
    def list_snapshots(project_id: str):
        try:
            return snapshots.list(project_id)
        except KeyError as error:
            raise HTTPException(status_code=404, detail="Project not found") from error

    @app.post("/projects/{project_id}/locations/{location_id}/scan", status_code=202)
    def start_scan(project_id: str, location_id: str, background_tasks: BackgroundTasks):
        try:
            location = catalog.get_location(project_id, location_id)
            with coordinator:
                if history.active():
                    raise ValueError("Wait for the current synchronization before scanning")
                job = jobs.create(location)
        except KeyError as error:
            raise HTTPException(status_code=404, detail="Location not found") from error
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        background_tasks.add_task(jobs.run, job["id"])
        return job

    @app.get("/scan-jobs/{job_id}")
    def scan_status(job_id: str):
        try:
            return jobs.status(job_id)
        except KeyError as error:
            raise HTTPException(status_code=404, detail="Scan job not found") from error

    @app.get("/projects/{project_id}/scan-jobs")
    def active_scan_jobs(project_id: str):
        return jobs.active_for_project(project_id)

    @app.post("/scan-jobs/{job_id}/cancel")
    def cancel_scan(job_id: str):
        try:
            return jobs.cancel(job_id)
        except KeyError as error:
            raise HTTPException(status_code=404, detail="Scan job not found") from error

    @app.get("/archive-formats")
    def archive_format_list():
        return {"formats": archive_formats()}

    @app.post("/projects/{project_id}/archives", status_code=202)
    def start_archive(project_id: str, payload: ArchiveInput, background_tasks: BackgroundTasks):
        try:
            location = catalog.get_location(project_id, payload.location_id)
            resolved = Path(payload.destination).resolve()
            if not resolved.is_dir():
                raise ValueError("Destination folder does not exist")
            for root in catalog.list_roots():
                try:
                    root_path = Path(root).resolve()
                except OSError:
                    continue
                if resolved == root_path or root_path in resolved.parents:
                    raise ValueError("Export destination must not be inside a registered folder")
            job = archives.create(location, payload.format, payload.include, resolved)
        except KeyError as error:
            raise HTTPException(status_code=404, detail="Location not found") from error
        except (ValueError, OSError) as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        background_tasks.add_task(archives.run, job["id"])
        return job

    @app.get("/archive-jobs/{job_id}")
    def archive_status(job_id: str):
        try:
            return archives.status(job_id)
        except KeyError as error:
            raise HTTPException(status_code=404, detail="Archive job not found") from error

    @app.post("/archive-jobs/{job_id}/cancel")
    def cancel_archive(job_id: str):
        try:
            return archives.cancel(job_id)
        except KeyError as error:
            raise HTTPException(status_code=404, detail="Archive job not found") from error

    @app.get("/projects/{project_id}/locations/{location_id}/entries")
    def location_entries(project_id: str, location_id: str):
        try:
            location = catalog.get_location(project_id, location_id)
        except KeyError as error:
            raise HTTPException(status_code=404, detail="Location not found") from error
        root = Path(location.root)
        entries: list[dict] = []
        truncated = False
        if root.is_dir():
            for path, dirs, files in root.walk(on_error=lambda error: None):
                for name in sorted(dirs) + sorted(files):
                    entries.append({"path": (path / name).relative_to(root).as_posix(),
                                    "kind": "directory" if name in dirs else "file"})
                if len(entries) >= 50000:
                    truncated = True
                    break
        return {"entries": entries, "truncated": truncated}

    @app.post("/projects/{project_id}/compare")
    def compare(project_id: str, payload: CompareInput):
        try:
            left = snapshots.get(payload.left_id, project_id)
            right = snapshots.get(payload.right_id, project_id)
        except KeyError as error:
            raise HTTPException(status_code=404, detail="Snapshot not found") from error
        return {"left": left.summary, "right": right.summary,
                "differences": compare_snapshots(left, right),
                "left_issues": left.issues, "right_issues": right.issues}

    @app.post("/projects/{project_id}/snapshots/{snapshot_id}/export")
    def export_snapshot(project_id: str, snapshot_id: str, payload: ManifestPath):
        target = Path(payload.path)
        try:
            resolved = target.resolve()
        except OSError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        for root in catalog.list_roots():
            try:
                root_path = Path(root).resolve()
            except OSError:
                continue
            if resolved == root_path or root_path in resolved.parents:
                raise HTTPException(status_code=400,
                                    detail="Export destination must not be inside a registered folder")
        try:
            exchange.export(project_id, snapshot_id, target)
        except KeyError as error:
            raise HTTPException(status_code=404, detail="Snapshot not found") from error
        except (ValueError, OSError) as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        return {"exported": True}

    @app.post("/snapshots/import", status_code=201)
    def import_snapshot(payload: ManifestPath):
        try:
            return exchange.import_file(Path(payload.path))
        except (ValueError, OSError) as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

    @app.post("/projects/{project_id}/plans", status_code=201)
    def preview_plan(project_id: str, payload: PlanInput):
        try:
            source = snapshots.get(payload.source_snapshot_id, project_id)
            destination = snapshots.get(payload.destination_snapshot_id, project_id)
            source_location = catalog.get_location(project_id, source.summary.location_id)
            destination_location = catalog.get_location(project_id, destination.summary.location_id)
            plan = create_plan(source, destination, source_location, destination_location,
                               catalog.device.id, payload.mode, payload.selected_paths)
            history.save(plan)
            return plan
        except KeyError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
        except (ValueError, OSError) as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

    @app.get("/projects/{project_id}/plans")
    def list_plans(project_id: str):
        return history.list(project_id)

    @app.get("/projects/{project_id}/plans/{plan_id}")
    def get_plan(project_id: str, plan_id: str):
        try:
            return history.get(project_id, plan_id)
        except KeyError as error:
            raise HTTPException(status_code=404, detail="Synchronization plan not found") from error

    @app.post("/projects/{project_id}/plans/{plan_id}/execute", status_code=202)
    def execute_plan(project_id: str, plan_id: str, background_tasks: BackgroundTasks):
        try:
            with coordinator:
                if jobs.has_active():
                    raise ValueError("Wait for active scans before synchronizing")
                preview = history.get(project_id, plan_id)
                source = catalog.get_location(project_id, preview.source_location_id)
                destination = catalog.get_location(project_id, preview.destination_location_id)
                validate_locations(source, destination, catalog.device.id)
                plan = history.claim(project_id, plan_id)
                cancel = Event()
                executions[plan.id] = cancel
        except KeyError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
        except (ValueError, OSError) as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

        def run():
            try:
                executor.run(plan, source, destination, catalog.device.id, cancel)
            finally:
                with coordinator:
                    executions.pop(plan.id, None)

        background_tasks.add_task(run)
        return plan

    @app.post("/projects/{project_id}/plans/{plan_id}/cancel")
    def cancel_plan(project_id: str, plan_id: str):
        try:
            with coordinator:
                plan = history.get(project_id, plan_id)
                if plan.id in executions:
                    executions[plan.id].set()
                return plan
        except KeyError as error:
            raise HTTPException(status_code=404, detail="Synchronization plan not found") from error

    @app.get("/projects/{project_id}/versions")
    def list_versions(project_id: str):
        return executor.versions.list(project_id)

    @app.post("/projects/{project_id}/versions/{version_id}/restore")
    def restore_version(project_id: str, version_id: str, payload: ManifestPath):
        try:
            with coordinator:
                if history.active() or jobs.has_active():
                    raise ValueError("Wait for active synchronization or scans before restoring a copy")
                version = executor.versions.get(project_id, version_id)
                if version is None:
                    raise HTTPException(status_code=404, detail="Saved version not found")
                restore_version_copy(executor.versions, version, Path(payload.path))
        except (ValueError, OSError) as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        return {"restored": True}

    return app
