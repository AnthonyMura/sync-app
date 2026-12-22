from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Event
import os
import stat

from blake3 import blake3

from sync_app.hashing import fingerprint, hash_file
from sync_app.history import SyncHistory
from sync_app.models import Location, OperationAction, OperationStatus, SyncOperation, SyncPlan
from sync_app.planner import validate_locations
from sync_app.storage import resolve_entry, unsupported_entry


class TransferCancelled(Exception):
    pass


def _check_cancel(cancel: Event):
    if cancel.is_set():
        raise TransferCancelled("Transfer cancelled")


def _file_info(path: Path):
    info = path.lstat()
    if unsupported_entry(info) or not stat.S_ISREG(info.st_mode):
        raise ValueError(f"Expected a regular accessible file: {path.name}")
    return info


def _destination_hash(path: Path) -> str | None:
    try:
        info = _file_info(path)
    except FileNotFoundError:
        return None
    return hash_file(path, info)


def _publish_new(temporary: Path, destination: Path):
    # Windows rename fails when the destination exists. On POSIX, hard-link
    # publication creates the target atomically without replacing another file.
    if os.name == "nt":
        os.rename(temporary, destination)
    else:
        os.link(temporary, destination)


def copy_file(source_root: Path, destination_root: Path, operation: SyncOperation, cancel: Event) -> str:
    source = resolve_entry(source_root, operation.source_path)
    destination = resolve_entry(destination_root, operation.destination_path)
    source_info = _file_info(source)
    if source_info.st_size != operation.source_size:
        raise ValueError("Source size changed since snapshot")
    current_hash = _destination_hash(destination)
    if current_hash not in (operation.destination_hash, operation.source_hash):
        raise ValueError("Destination changed since snapshot")

    _check_cancel(cancel)
    if current_hash == operation.source_hash:
        if hash_file(source, source_info) != operation.source_hash:
            raise ValueError("Source changed since snapshot")
        return "Destination already matches"

    temporary = None
    digest = blake3()
    expected = fingerprint(source_info)
    try:
        with NamedTemporaryFile(dir=destination.parent, prefix=f".sync-app-transfer-{operation.id}-",
                                suffix=".tmp", delete=False) as staged:
            temporary = Path(staged.name)
            with source.open("rb") as stream:
                if fingerprint(os.fstat(stream.fileno())) != expected:
                    raise ValueError("Source changed before copy")
                while True:
                    _check_cancel(cancel)
                    chunk = stream.read(1024 * 1024)
                    if not chunk:
                        break
                    staged.write(chunk)
                    digest.update(chunk)
                if fingerprint(os.fstat(stream.fileno())) != expected:
                    raise ValueError("Source changed during copy")
            staged.flush()
            os.fsync(staged.fileno())

        if fingerprint(_file_info(source)) != expected or digest.hexdigest() != operation.source_hash:
            raise ValueError("Source content changed since snapshot")
        if hash_file(temporary, _file_info(temporary)) != operation.source_hash:
            raise ValueError("Staged copy verification failed")
        os.utime(temporary, ns=(source_info.st_atime_ns, source_info.st_mtime_ns))
        _check_cancel(cancel)
        # Revalidate paths and on-disk contents immediately before publication.
        if resolve_entry(destination_root, operation.destination_path) != destination:
            raise ValueError("Destination path changed")
        if _destination_hash(destination) != operation.destination_hash:
            raise ValueError("Destination changed during copy")
        _check_cancel(cancel)
        if operation.destination_hash is None:
            _publish_new(temporary, destination)
        else:
            os.replace(temporary, destination)
        return "Copied and verified"
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def create_directory(source_root: Path, destination_root: Path, operation: SyncOperation) -> str:
    source = resolve_entry(source_root, operation.source_path)
    destination = resolve_entry(destination_root, operation.destination_path)
    if not source.is_dir():
        raise ValueError("Source directory is missing or changed")
    try:
        destination.mkdir()
    except FileExistsError:
        if not destination.is_dir() or unsupported_entry(destination.lstat()):
            raise ValueError("Destination directory conflicts with another entry")
        return "Directory already exists"
    return "Directory created"


class SyncExecutor:
    def __init__(self, history: SyncHistory):
        self.history = history

    def run(self, plan: SyncPlan, source: Location, destination: Location, device_id: str, cancel: Event):
        cancelled = False
        try:
            for operation in plan.operations:
                if operation.status == OperationStatus.SUCCEEDED:
                    continue
                if cancel.is_set():
                    cancelled = True
                    break
                self.history.record(operation.id, OperationStatus.RUNNING)
                try:
                    validate_locations(source, destination, device_id)
                    source_root, destination_root = Path(source.root), Path(destination.root)
                    if operation.action == OperationAction.CREATE_DIRECTORY:
                        message = create_directory(source_root, destination_root, operation)
                    else:
                        message = copy_file(source_root, destination_root, operation, cancel)
                    self.history.record(operation.id, OperationStatus.SUCCEEDED, message)
                except TransferCancelled as error:
                    self.history.record(operation.id, OperationStatus.CANCELLED, str(error))
                    cancelled = True
                    break
                except (OSError, ValueError) as error:
                    self.history.record(operation.id, OperationStatus.FAILED, str(error))
        finally:
            self.history.finish(plan.id, cancelled=cancelled)
