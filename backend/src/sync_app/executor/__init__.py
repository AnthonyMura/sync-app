from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Event
import os
import stat

from blake3 import blake3

from sync_app.hashing import fingerprint, hash_file
from sync_app.history import SyncHistory
from sync_app.history.versions import VersionStore
from sync_app.models import (
    FileVersion, Location, OperationAction, OperationStatus, SyncMode, SyncOperation, SyncPlan,
    validate_relative_path,
)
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


@contextmanager
def _staged_copy(source: Path, source_info, destination_parent: Path,
                 expected_hash: str, cancel: Event, prefix: str):
    temporary = None
    digest = blake3()
    expected = fingerprint(source_info)
    try:
        with NamedTemporaryFile(dir=destination_parent, prefix=prefix,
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

        if fingerprint(_file_info(source)) != expected or digest.hexdigest() != expected_hash:
            raise ValueError("Source content changed since snapshot")
        if hash_file(temporary, _file_info(temporary)) != expected_hash:
            raise ValueError("Staged copy verification failed")
        os.utime(temporary, ns=(source_info.st_atime_ns, source_info.st_mtime_ns))
        _check_cancel(cancel)
        yield temporary
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _verify_version(store: VersionStore, version: FileVersion) -> Path:
    archive = store.content_path(version.id)
    if _destination_hash(archive) != version.content_hash or _file_info(archive).st_size != version.size:
        raise ValueError("Saved version is missing or failed content verification")
    return archive


def preserve_version(store: VersionStore, plan: SyncPlan, operation: SyncOperation,
                     destination: Path, cancel: Event):
    expected_hash = operation.destination_hash
    if not expected_hash:
        raise ValueError("Expected destination hash is required for version preservation")
    existing = store.get(plan.project_id, operation.id)
    if existing is not None:
        if (existing.content_hash, existing.location_id, existing.path) != (
            expected_hash, plan.destination_location_id, operation.destination_path
        ):
            raise ValueError("Saved version does not match the reviewed operation")
        _verify_version(store, existing)
        return
    info = _file_info(destination)
    if hash_file(destination, info) != expected_hash:
        raise ValueError("Destination changed before version preservation")
    archive = store.content_path(operation.id, create=True)
    if archive.exists():
        if _destination_hash(archive) != expected_hash:
            raise ValueError("An interrupted archive contains unexpected content")
    else:
        with _staged_copy(destination, info, archive.parent, expected_hash, cancel,
                          f".sync-app-transfer-{operation.id}-") as temporary:
            _publish_new(temporary, archive)
    if _destination_hash(archive) != expected_hash:
        raise ValueError("Saved version failed verification")
    store.save(FileVersion(operation.id, plan.project_id, plan.destination_location_id,
                           operation.destination_path, expected_hash, info.st_size, info.st_mtime_ns,
                           datetime.now(timezone.utc).isoformat(), operation.action))


def copy_file(source_root: Path, destination_root: Path, operation: SyncOperation, cancel: Event,
              *, version_store: VersionStore | None = None, plan: SyncPlan | None = None) -> str:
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
        if version_store and plan:
            existing = version_store.get(plan.project_id, operation.id)
            if existing is not None:
                _verify_version(version_store, existing)
        return "Destination already matches"

    with _staged_copy(source, source_info, destination.parent, operation.source_hash, cancel,
                      f".sync-app-transfer-{operation.id}-") as temporary:
        if version_store and plan and operation.destination_hash:
            preserve_version(version_store, plan, operation, destination, cancel)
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
        return "Copied; prior version saved" if version_store and operation.destination_hash else "Copied and verified"


def _verify_source_absent(source_root: Path, relative: str):
    candidate = resolve_entry(source_root, relative)
    try:
        candidate.lstat()
    except FileNotFoundError:
        # Snapshot comparisons use case-folded paths across filesystems. If a
        # case-sensitive directory gained a differently spelled path, do not
        # treat that as confirmed absence.
        current = source_root
        for component in relative.split("/"):
            child = current / component
            try:
                info = child.lstat()
            except FileNotFoundError:
                with os.scandir(current) as siblings:
                    if any(sibling.name.casefold() == component.casefold() for sibling in siblings):
                        raise ValueError("Source now contains a case-equivalent path. Rescan before mirroring")
                return
            if unsupported_entry(info):
                raise ValueError("Source path became unsupported")
            current = child
    raise ValueError("Source now contains this path. Rescan before mirroring")


def delete_entry(source_root: Path, destination_root: Path, plan: SyncPlan,
                 operation: SyncOperation, store: VersionStore, cancel: Event) -> str:
    _verify_source_absent(source_root, operation.source_path)
    destination = resolve_entry(destination_root, operation.destination_path)
    _check_cancel(cancel)
    try:
        info = destination.lstat()
    except FileNotFoundError:
        existing = store.get(plan.project_id, operation.id)
        if existing is not None:
            _verify_version(store, existing)
        return "Destination already absent"
    if unsupported_entry(info):
        raise ValueError("Destination is an unsupported entry")
    if operation.action == OperationAction.DELETE_DIRECTORY:
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError("Destination is no longer a directory")
        _verify_source_absent(source_root, operation.source_path)
        destination.rmdir()
        return "Empty folder removed"
    if _destination_hash(destination) != operation.destination_hash:
        raise ValueError("Destination changed since snapshot")
    preserve_version(store, plan, operation, destination, cancel)
    _check_cancel(cancel)
    _verify_source_absent(source_root, operation.source_path)
    if resolve_entry(destination_root, operation.destination_path) != destination:
        raise ValueError("Destination path changed")
    if _destination_hash(destination) != operation.destination_hash:
        raise ValueError("Destination changed during version preservation")
    _check_cancel(cancel)
    destination.unlink()
    return "Removed; prior version saved"


def restore_version_copy(store: VersionStore, version: FileVersion, destination: Path):
    archive = _verify_version(store, version)
    if not destination.is_absolute():
        raise ValueError("Restore requires an absolute destination path")
    validate_relative_path(destination.name)
    parent = destination.parent.resolve(strict=True)
    if parent != destination.parent or unsupported_entry(parent.lstat()):
        raise ValueError("Restore destination parent changed or is unsupported")
    target = parent / destination.name
    if target.is_relative_to(store.database.version_directory.resolve(strict=False)):
        raise ValueError("Restore cannot write inside the version archive")
    if target.exists() or target.is_symlink():
        raise ValueError("Choose a new filename to avoid overwriting an existing file")
    with _staged_copy(archive, _file_info(archive), parent, version.content_hash, Event(),
                      f".sync-app-transfer-{version.id}-") as temporary:
        _publish_new(temporary, target)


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
        self.versions = VersionStore(history.database)

    def run(self, plan: SyncPlan, source: Location, destination: Location, device_id: str, cancel: Event):
        cancelled = False
        failed = False
        versioned = plan.mode in (SyncMode.VERSIONED, SyncMode.MIRROR)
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
                    elif operation.action in (OperationAction.DELETE_FILE, OperationAction.DELETE_DIRECTORY):
                        if failed:
                            raise ValueError("Deletion blocked because an earlier mirror operation failed")
                        message = delete_entry(source_root, destination_root, plan, operation, self.versions, cancel)
                    else:
                        message = copy_file(source_root, destination_root, operation, cancel,
                                            version_store=self.versions if versioned else None, plan=plan)
                    self.history.record(operation.id, OperationStatus.SUCCEEDED, message)
                except TransferCancelled as error:
                    self.history.record(operation.id, OperationStatus.CANCELLED, str(error))
                    cancelled = True
                    break
                except (OSError, ValueError) as error:
                    self.history.record(operation.id, OperationStatus.FAILED, str(error))
                    failed = True
        finally:
            self.history.finish(plan.id, cancelled=cancelled)
