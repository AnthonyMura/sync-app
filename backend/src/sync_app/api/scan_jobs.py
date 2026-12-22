from dataclasses import dataclass, field
from pathlib import Path
from threading import Event, Lock

from sync_app.models import Availability, Location, SnapshotSummary, new_id
from sync_app.scanner import scan_directory
from sync_app.snapshots.repository import SnapshotRepository


@dataclass
class ScanJob:
    id: str
    location: Location
    status: str = "queued"
    scanned: int = 0
    snapshot: SnapshotSummary | None = None
    error: str | None = None
    cancelled: Event = field(default_factory=Event)

    def payload(self):
        return {"id": self.id, "location_id": self.location.id, "status": self.status,
                "scanned": self.scanned, "snapshot": self.snapshot, "error": self.error}


class ScanJobs:
    def __init__(self, repository: SnapshotRepository):
        self.repository = repository
        self.jobs: dict[str, ScanJob] = {}
        self.lock = Lock()

    def create(self, location: Location) -> dict:
        if location.availability != Availability.AVAILABLE:
            raise ValueError("This location is currently unavailable for scanning")
        with self.lock:
            active = [job for job in self.jobs.values() if job.status in ("queued", "running", "saving")]
            if any(job.location.id == location.id for job in active):
                raise ValueError("A scan is already running for this location")
            if len(active) >= 2:
                raise ValueError("Two scans are already running")
            if len(self.jobs) >= 100:
                expired = next((key for key, job in self.jobs.items() if job not in active), None)
                if expired:
                    del self.jobs[expired]
            job = ScanJob(new_id(), location)
            self.jobs[job.id] = job
            return job.payload()

    def status(self, job_id: str) -> dict:
        with self.lock:
            return self.jobs[job_id].payload()

    def active_for_project(self, project_id: str) -> list[dict]:
        with self.lock:
            return [job.payload() for job in self.jobs.values()
                    if job.location.project_id == project_id and job.status in ("queued", "running", "saving")]

    def has_active(self) -> bool:
        with self.lock:
            return any(job.status in ("queued", "running", "saving") for job in self.jobs.values())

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
                job.scanned = count

        try:
            result = scan_directory(Path(job.location.root), cancel=job.cancelled, progress=progress)
            with self.lock:
                if job.cancelled.is_set():
                    job.status = "cancelled"
                    return
                job.status = "saving"
            snapshot = self.repository.capture(job.location, result)
            with self.lock:
                job.snapshot = snapshot
                job.status = "completed"
        except Exception as error:
            with self.lock:
                job.status = "failed"
                job.error = str(error)
