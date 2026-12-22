from dataclasses import asdict
from pathlib import Path
from secrets import compare_digest

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel

from sync_app.models import LocationRole
from sync_app.api.scan_jobs import ScanJobs
from sync_app.diff import compare_snapshots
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


def create_app(database_path: Path, token: str) -> FastAPI:
    if not token:
        raise ValueError("A local API token is required")
    database = Database(database_path)
    catalog = Catalog(database)
    snapshots = SnapshotRepository(database)
    exchange = SnapshotExchange(snapshots)
    jobs = ScanJobs(snapshots)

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
        try:
            exchange.export(project_id, snapshot_id, Path(payload.path))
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

    return app
