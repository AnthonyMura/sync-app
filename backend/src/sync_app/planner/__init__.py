from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from sync_app.diff import compare_snapshots
from sync_app.models import (
    Availability, DifferenceStatus, EntryKind, Location, ObservationState, OperationAction,
    PlanStatus, Snapshot, SyncMode, SyncOperation, SyncPlan, new_id,
)
from sync_app.storage import roots_overlap, unsupported_entry


def validate_locations(source: Location, destination: Location, device_id: str) -> None:
    if source.id == destination.id or source.project_id != destination.project_id:
        raise ValueError("Select two different locations in the same project")
    if any(location.device_id != device_id or location.availability != Availability.AVAILABLE
           for location in (source, destination)):
        raise ValueError("Both locations must be available on this computer")
    roots = []
    for location in (source, destination):
        root = Path(location.root)
        resolved = root.resolve(strict=True)
        if unsupported_entry(root.lstat()) or resolved != root:
            raise ValueError(f"Location root changed or is unsupported: {location.name}")
        roots.append(resolved)
    if roots_overlap(*roots):
        raise ValueError("Source and destination folders overlap")


def _index(snapshot: Snapshot):
    entries = defaultdict(list)
    for entry in snapshot.entries:
        entries[entry.path.casefold()].append(entry)
    return entries


def create_plan(source: Snapshot, destination: Snapshot, source_location: Location,
                destination_location: Location, device_id: str, mode: SyncMode,
                selected_paths: list[str] | None = None) -> SyncPlan:
    validate_locations(source_location, destination_location, device_id)
    if (source.summary.location_id, destination.summary.location_id) != (
        source_location.id, destination_location.id
    ):
        raise ValueError("Snapshots do not identify the selected locations")
    source_index, destination_index = _index(source), _index(destination)
    if mode == SyncMode.MIRROR:
        if not source.summary.complete or not destination.summary.complete:
            raise ValueError("Mirror requires complete source and destination snapshots")
        if any(len(entries) != 1 for index in (source_index, destination_index) for entries in index.values()):
            raise ValueError("Mirror cannot resolve ambiguous path casing")
        for key in source_index.keys() & destination_index.keys():
            lhs, rhs = source_index[key][0], destination_index[key][0]
            if lhs.kind != rhs.kind or lhs.path != rhs.path:
                raise ValueError(f"Mirror requires resolving the type or case-spelling conflict at {lhs.path}")
    candidates = {}
    for item in compare_snapshots(source, destination):
        entry = item.left
        if entry is None or entry.state != ObservationState.PRESENT:
            continue
        if item.status == DifferenceStatus.LEFT_ONLY and entry.kind in (EntryKind.FILE, EntryKind.DIRECTORY):
            candidates[entry.path] = entry
        elif (item.status == DifferenceStatus.MODIFIED and entry.kind == EntryKind.FILE
              and item.right and item.right.kind == EntryKind.FILE):
            candidates[entry.path] = entry
        elif (item.status == DifferenceStatus.MOVED and entry.kind == EntryKind.FILE and item.right
              and entry.path.casefold() != item.right.path.casefold() and destination.summary.complete):
            # Update copies the source name and preserves the existing differently named file.
            candidates[entry.path] = entry

    if mode == SyncMode.MANUAL:
        if not selected_paths:
            raise ValueError("Select at least one copyable difference")
        if not set(selected_paths).issubset(candidates):
            raise ValueError("Selection includes a difference that cannot be copied safely")
        candidates = {path: candidates[path] for path in selected_paths}
    elif selected_paths is not None:
        raise ValueError("This mode includes all eligible differences")
    if not candidates and mode != SyncMode.MIRROR:
        raise ValueError("No eligible files or directories to copy")

    operations: dict[str, SyncOperation] = {}

    def destination_path(source_path: str) -> str:
        parts = source_path.split("/")
        mapped = []
        for index, name in enumerate(parts):
            relative = "/".join(parts[:index + 1])
            matching_source = source_index[relative.casefold()]
            matching_target = destination_index[relative.casefold()]
            if len(matching_source) != 1 or len(matching_target) > 1:
                raise ValueError(f"Ambiguous path: {relative}")
            entry = matching_source[0]
            target = matching_target[0] if matching_target else None
            mapped.append(target.path.rsplit("/", 1)[-1] if target else name)
            final = index == len(parts) - 1
            if final:
                break
            if entry.kind != EntryKind.DIRECTORY or entry.state != ObservationState.PRESENT:
                raise ValueError(f"Source parent is not an accessible directory: {relative}")
            if target:
                if target.kind != EntryKind.DIRECTORY or target.state != ObservationState.PRESENT:
                    raise ValueError(f"Destination parent conflicts with a file or unknown entry: {relative}")
            else:
                if not destination.summary.complete:
                    raise ValueError(f"Destination parent absence is uncertain: {relative}")
                planned_path = "/".join(mapped)
                operations.setdefault(planned_path.casefold(), SyncOperation(
                    new_id(), OperationAction.CREATE_DIRECTORY, relative, planned_path, None, None, None
                ))
        return "/".join(mapped)

    for path, entry in sorted(candidates.items()):
        target_path = destination_path(path)
        existing = destination_index[path.casefold()]
        target = existing[0] if existing else None
        if entry.kind == EntryKind.DIRECTORY:
            if target is not None:
                raise ValueError(f"Destination directory already exists: {path}")
            operation = SyncOperation(new_id(), OperationAction.CREATE_DIRECTORY, path, target_path, None, None, None)
        else:
            if not entry.content_hash or entry.size is None:
                raise ValueError(f"Missing source hash: {path}")
            if target is not None and (target.kind != EntryKind.FILE or not target.content_hash):
                raise ValueError(f"Destination type or hash is unknown: {path}")
            operation = SyncOperation(new_id(), OperationAction.COPY, path, target_path,
                                      entry.size, entry.content_hash, target.content_hash if target else None)
        key = target_path.casefold()
        existing_operation = operations.get(key)
        if existing_operation is not None and existing_operation.action != OperationAction.CREATE_DIRECTORY:
            raise ValueError(f"Two source entries map to the same destination path: {path}")
        operations[key] = operation

    ordered = tuple(sorted(operations.values(), key=lambda operation: (
        operation.action != OperationAction.CREATE_DIRECTORY,
        operation.destination_path.count("/"), operation.destination_path.casefold(),
    )))
    if mode == SyncMode.MIRROR:
        removals = []
        for key in destination_index.keys() - source_index.keys():
            entry = destination_index[key][0]
            if entry.kind == EntryKind.FILE and entry.content_hash:
                action = OperationAction.DELETE_FILE
            elif entry.kind == EntryKind.DIRECTORY:
                action = OperationAction.DELETE_DIRECTORY
            else:
                raise ValueError(f"Mirror cannot safely remove an unknown entry: {entry.path}")
            removals.append(SyncOperation(new_id(), action, entry.path, entry.path, None, None, entry.content_hash))
        ordered += tuple(sorted(removals, key=lambda operation: (
            operation.action != OperationAction.DELETE_FILE,
            -operation.destination_path.count("/"), operation.destination_path.casefold(),
        )))
    if not ordered:
        raise ValueError("No eligible differences to synchronize")
    return SyncPlan(new_id(), source.summary.project_id, source.summary.id, destination.summary.id,
                    source_location.id, destination_location.id, datetime.now(timezone.utc).isoformat(),
                    mode, PlanStatus.PREVIEW, ordered)
