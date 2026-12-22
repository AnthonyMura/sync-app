from dataclasses import asdict
from pathlib import Path
from secrets import compare_digest

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel

from sync_app.models import LocationRole
from sync_app.storage.catalog import Catalog
from sync_app.storage.database import Database


class ProjectInput(BaseModel):
    name: str


class LocationInput(BaseModel):
    name: str
    root: str
    role: LocationRole = LocationRole.OTHER


def create_app(database_path: Path, token: str) -> FastAPI:
    if not token:
        raise ValueError("A local API token is required")
    catalog = Catalog(Database(database_path))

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

    return app
