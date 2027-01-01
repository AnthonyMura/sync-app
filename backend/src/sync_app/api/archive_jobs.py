import re
import shutil
import subprocess
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from threading import Event, Lock

from sync_app.models import Availability, Location, new_id

RAR_CANDIDATES = (shutil.which("rar"), Path(r"C:\Program Files\WinRAR\Rar.exe"))


def archive_formats() -> list[dict]:
    formats = [{"format": "zip", "available": True, "detail": "built into the app"}]
    exe = rar_path()
    formats.append({"format": "rar", "available": exe is not None,
                    "detail": str(exe) if exe else "WinRAR was not found on this machine"})
    return formats


def rar_path() -> Path | None:
    return next((exe for exe in RAR_CANDIDATES if exe and Path(exe).exists()), None)


def archive_name(location: Location, fmt: str) -> str:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", location.name).strip("-") or "archive"
    return f"{safe}-{stamp}.{fmt}"


def collect_files(root: Path, include: list[str] | None, cancelled: Event):
    """Yield (absolute_path, arcname) pairs; a None include means the whole folder."""
    if include:
        for raw in include:
            target = (root / raw).resolve()
            if target != root and root not in target.parents:
                continue  # outside the location root; skip silently
            if target.is_file():
                yield target, target.relative_to(root).as_posix()
            elif target.is_dir():
                for path, _directories, files in target.walk(on_error=lambda error: None):
                    for name in files:
                        if cancelled.is_set():
                            return
                        item = path / name
                        yield item, item.relative_to(root).as_posix()
    else:
        for path, _directories, files in root.walk(on_error=lambda error: None):
            for name in files:
                if cancelled.is_set():
                    return
                item = path / name
                yield item, item.relative_to(root).as_posix()


@dataclass
class ArchiveJob:
    id: str
    location: Location
    format: str
    destination: Path
    include: list[str] | None = None
    status: str = "queued"
    archived: int = 0
    skipped: int = 0
    archive: str | None = None
    error: str | None = None
    cancelled: Event = field(default_factory=Event)

    def payload(self):
        return {"id": self.id, "location_id": self.location.id, "format": self.format,
                "status": self.status, "archived": self.archived, "skipped": self.skipped,
                "archive": self.archive, "error": self.error}


class ArchiveJobs:
    def __init__(self):
        self.jobs: dict[str, ArchiveJob] = {}
        self.lock = Lock()

    def create(self, location: Location, fmt: str, include: list[str] | None, destination: Path) -> dict:
        if location.availability != Availability.AVAILABLE:
            raise ValueError("This location is currently unavailable for exporting")
        if fmt == "rar" and rar_path() is None:
            raise ValueError("RAR export requires WinRAR, which was not found on this machine")
        if not destination.is_dir():
            raise ValueError("Destination folder does not exist")
        with self.lock:
            active = [job for job in self.jobs.values() if job.status in ("queued", "running")]
            if any(job.location.id == location.id for job in active):
                raise ValueError("An export is already running for this location")
            if len(active) >= 2:
                raise ValueError("Two exports are already running")
            if len(self.jobs) >= 100:
                expired = next((key for key, job in self.jobs.items() if job not in active), None)
                if expired:
                    del self.jobs[expired]
            job = ArchiveJob(new_id(), location, fmt, destination, include)
            job.archive = str(destination / archive_name(location, fmt))
            self.jobs[job.id] = job
            return job.payload()

    def status(self, job_id: str) -> dict:
        with self.lock:
            return self.jobs[job_id].payload()

    def cancel(self, job_id: str) -> dict:
        with self.lock:
            job = self.jobs[job_id]
            if job.status in ("queued", "running"):
                job.cancelled.set()
            return job.payload()

    def run(self, job_id: str):
        with self.lock:
            job = self.jobs[job_id]
            job.status = "running"

        def progress(count):
            with self.lock:
                job.archived = count

        root = Path(job.location.root)
        try:
            if job.format == "zip":
                self._run_zip(job, root, progress)
            else:
                self._run_rar(job, root)
            with self.lock:
                if job.cancelled.is_set():
                    job.status = "cancelled"
                    Path(job.archive).unlink(missing_ok=True)
                else:
                    job.status = "completed"
        except Exception as error:
            with self.lock:
                job.status = "failed"
                job.error = str(error)

    def _run_zip(self, job: ArchiveJob, root: Path, progress):
        count = 0
        with zipfile.ZipFile(job.archive, "w", zipfile.ZIP_DEFLATED) as archive:
            for path, arcname in collect_files(root, job.include, job.cancelled):
                if job.cancelled.is_set():
                    break
                try:
                    archive.write(path, arcname)
                except OSError:
                    with self.lock:
                        job.skipped += 1
                    continue
                count += 1
                if count % 16 == 0:
                    progress(count)
        with self.lock:
            job.archived = count

    def _run_rar(self, job: ArchiveJob, root: Path):
        exe = rar_path()
        targets: list[str] = [str(root)]
        if job.include:
            selected = []
            for raw in job.include:
                target = (root / raw).resolve()
                if target != root and root not in target.parents:
                    continue
                if target.exists():
                    selected.append(str(target))
            targets = selected or targets
        result = subprocess.run([str(exe), "a", "-idq", "-ep1", job.archive, *targets],
                                capture_output=True, text=True)
        count = sum(1 for _ in collect_files(root, job.include, job.cancelled))
        with self.lock:
            job.archived = count
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip() or f"RAR exited with code {result.returncode}")