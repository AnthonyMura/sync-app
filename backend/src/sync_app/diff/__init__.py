from collections import Counter, defaultdict

from sync_app.models import Difference, DifferenceStatus as Status, EntryKind, FileObservation, ObservationState, Snapshot


def _index(entries: tuple[FileObservation, ...]) -> dict[str, list[FileObservation]]:
    result = defaultdict(list)
    for entry in entries:
        result[entry.path.casefold()].append(entry)
    return result


def _known(entry: FileObservation) -> bool:
    return entry.state == ObservationState.PRESENT and (
        entry.kind == EntryKind.DIRECTORY or (entry.kind == EntryKind.FILE and bool(entry.content_hash))
    )


def _match(left: FileObservation, right: FileObservation) -> Difference:
    if not _known(left) or not _known(right):
        return Difference(Status.UNKNOWN, left, right, "Content or entry type is unavailable")
    if left.kind != right.kind:
        return Difference(Status.MODIFIED, left, right, "Entry type changed")
    equal_content = left.kind == EntryKind.DIRECTORY or left.content_hash == right.content_hash
    if not equal_content:
        return Difference(Status.MODIFIED, left, right, "Content hash differs")
    if left.path != right.path:
        return Difference(Status.MOVED, left, right, "Path spelling differs")
    return Difference(Status.UNCHANGED, left, right)


def compare_snapshots(left: Snapshot, right: Snapshot) -> tuple[Difference, ...]:
    """Compare two saved observations; incomplete scans never prove absence."""
    if left.summary.project_id != right.summary.project_id:
        raise ValueError("Snapshots belong to different projects")
    left_index = _index(left.entries)
    right_index = _index(right.entries)
    differences = []
    for key in sorted(left_index.keys() | right_index.keys()):
        lhs, rhs = left_index.get(key, []), right_index.get(key, [])
        if len(lhs) > 1 or len(rhs) > 1:
            differences.extend(Difference(Status.UNKNOWN, entry, None, "Ambiguous path casing") for entry in lhs)
            differences.extend(Difference(Status.UNKNOWN, None, entry, "Ambiguous path casing") for entry in rhs)
        elif lhs and rhs:
            differences.append(_match(lhs[0], rhs[0]))
        elif lhs:
            known = right.summary.complete and _known(lhs[0])
            differences.append(Difference(Status.LEFT_ONLY if known else Status.UNKNOWN, lhs[0], None,
                                          None if known else "Right-side absence or file content is uncertain"))
        elif rhs:
            known = left.summary.complete and _known(rhs[0])
            differences.append(Difference(Status.RIGHT_ONLY if known else Status.UNKNOWN, None, rhs[0],
                                          None if known else "Left-side absence or file content is uncertain"))

    if left.summary.complete and right.summary.complete:
        differences = _suggest_moves(differences, left.entries, right.entries)
    return tuple(sorted(differences, key=lambda item: (item.left or item.right).path.casefold()))


def _suggest_moves(differences, left_entries, right_entries):
    def hashes(entries):
        return Counter(entry.content_hash for entry in entries if entry.kind == EntryKind.FILE and _known(entry))

    left_counts, right_counts = hashes(left_entries), hashes(right_entries)
    left_candidates = {}
    right_candidates = {}
    for index, item in enumerate(differences):
        if item.status == Status.LEFT_ONLY and item.left.kind == EntryKind.FILE:
            left_candidates[item.left.content_hash] = index
        elif item.status == Status.RIGHT_ONLY and item.right.kind == EntryKind.FILE:
            right_candidates[item.right.content_hash] = index

    consumed = set()
    moves = []
    for digest in left_candidates.keys() & right_candidates.keys():
        if left_counts[digest] == right_counts[digest] == 1:
            lhs, rhs = left_candidates[digest], right_candidates[digest]
            consumed.update((lhs, rhs))
            moves.append(Difference(Status.MOVED, differences[lhs].left, differences[rhs].right,
                                    "Unique matching content at different paths"))
    return [item for index, item in enumerate(differences) if index not in consumed] + moves
