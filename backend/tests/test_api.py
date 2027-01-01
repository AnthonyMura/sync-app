import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

from sync_app.api import create_app


def test_authenticated_project_and_location_workflow(tmp_path):
    database = tmp_path / "metadata.sqlite3"
    work = tmp_path / "work"
    work.mkdir()
    client = TestClient(create_app(database, "test-secret"))
    assert client.get("/health").status_code == 401
    client.headers["Authorization"] = "Bearer test-secret"
    assert client.get("/health").json()["status"] == "ready"
    assert client.get("/projects").json() == []
    assert client.post("/projects", json={"name": " "}).status_code == 400
    project = client.post("/projects", json={"name": "Design"})
    assert project.status_code == 201
    project_id = project.json()["id"]
    route = f"/projects/{project_id}/locations"
    response = client.post(route, json={"name": "Work", "root": str(work), "role": "working"})
    assert response.status_code == 201
    assert client.get(route).json() == [response.json()]
    assert client.post(route, json={"name": "Duplicate", "root": str(work)}).status_code == 400
    assert client.get("/projects/missing/locations").status_code == 404

    restarted = TestClient(create_app(database, "new-secret"))
    restarted.headers["Authorization"] = "Bearer new-secret"
    assert restarted.get("/projects").json() == [project.json()]
    assert restarted.get(route).json() == [response.json()]


def test_invalid_requests_do_not_create_projects_or_locations(tmp_path):
    with TestClient(create_app(tmp_path / "metadata.sqlite3", "secret")) as client:
        assert client.post("/projects", json={"name": "Unauthorized"},
                           headers={"Authorization": "Bearer wrong"}).status_code == 401
        client.headers["Authorization"] = "Bearer secret"
        assert client.get("/projects").json() == []
        project = client.post("/projects", json={"name": "Test"}).json()
        route = f"/projects/{project['id']}/locations"

        assert client.post(route, json={"name": "Invalid path", "root": "relative"}).status_code == 400
        assert client.post(route, json={"name": "Invalid role", "root": str(tmp_path / "new"),
                                       "role": "unsupported"}).status_code == 422
        assert client.post(route, json={"name": "", "root": str(tmp_path / "new")}).status_code == 400
        assert client.get(route).json() == []
        assert not (tmp_path / "new").exists()


def test_archive_endpoint_exports_zip_and_validates_input(tmp_path):
    work = tmp_path / "work"
    (work / "sub").mkdir(parents=True)
    (work / "a.txt").write_text("alpha")
    (work / "sub" / "b.txt").write_text("beta")
    out = tmp_path / "out"
    out.mkdir()
    with TestClient(create_app(tmp_path / "metadata.sqlite3", "secret")) as client:
        client.headers["Authorization"] = "Bearer secret"
        project_id = client.post("/projects", json={"name": "Export"}).json()["id"]
        location_id = client.post(f"/projects/{project_id}/locations",
                                  json={"name": "Work", "root": str(work)}).json()["id"]
        formats = client.get("/archive-formats").json()["formats"]
        assert formats[0]["format"] == "zip" and formats[0]["available"]
        assert formats[1]["format"] == "rar"
        listing = client.get(f"/projects/{project_id}/locations/{location_id}/entries").json()
        assert {item["path"] for item in listing["entries"]} == {"a.txt", "sub", "sub/b.txt"}

        response = client.post(f"/projects/{project_id}/archives", json={
            "location_id": location_id, "format": "zip", "destination": str(out)})
        assert response.status_code == 202
        job = client.get(f"/archive-jobs/{response.json()['id']}").json()
        assert job["status"] == "completed" and job["archived"] == 2
        assert Path(job["archive"]).exists()
        assert set(zipfile.ZipFile(job["archive"]).namelist()) == {"a.txt", "sub/b.txt"}

        selected = client.post(f"/projects/{project_id}/archives", json={
            "location_id": location_id, "format": "zip", "include": ["sub"],
            "destination": str(out)})
        job = client.get(f"/archive-jobs/{selected.json()['id']}").json()
        assert job["archived"] == 1
        assert set(zipfile.ZipFile(job["archive"]).namelist()) == {"sub/b.txt"}

        rejected = client.post(f"/projects/{project_id}/archives", json={
            "location_id": location_id, "format": "zip", "destination": str(work)})
        assert rejected.status_code == 400
        assert client.get("/archive-jobs/missing").status_code == 404
        assert client.post("/archive-jobs/missing/cancel").status_code == 404
