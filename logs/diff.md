# Snapshot comparison work log

Specification: [module contract](../docs/modules/diff.md).

## 2026-12-22T13:03:18+03:00 - Project scaffold

- Actions: established module ownership and initial milestone.
- Changes: `docs/modules/diff.md`, `logs/diff.md`.
- Decisions: Compares observations without filesystem writes. Classifies added, removed, changed, unchanged, unknown and potential moves. Uses an optional common baseline to find conflicts.
- Verification: documentation structure check is recorded in the project log.
- Blockers: implementation has not started.
- Next: Implement two-snapshot comparison on a small fixture, including unknown and incomplete observations.

## 2026-12-22T14:06:50+03:00 - Directional snapshot comparison

- Actions: Implemented read-only comparison with left-only, right-only, changed, unchanged, moved and unknown states.
- Changes: `backend/src/sync_app/diff/__init__.py`, `backend/tests/test_snapshots.py`.
- Decisions: Case-fold paths to identify spelling differences and surface ambiguous collisions as unknown. Only infer moves with an unambiguous content hash pair in complete snapshots; incomplete scans cannot prove absence.
- Verification: Tests passed for modified, same, unique move, both directions, uncertain absence and ambiguous duplicate names/hashes.
- Blockers: Three-way baselines and conflict detection remain part of advanced synchronization.
- Next: Use directional diff results in the initial update/manual planner.
