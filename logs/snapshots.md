# Snapshot repository and exchange work log

Specification: [module contract](../docs/modules/snapshots.md).

## 2026-12-22T13:03:18+03:00 - Project scaffold

- Actions: established module ownership and initial milestone.
- Changes: `docs/modules/snapshots.md`, `logs/snapshots.md`.
- Decisions: Persists immutable snapshot metadata and entries in SQLite, manages migrations and imports/exports validated versioned manifests. Owns snapshot query and history of states.
- Verification: documentation structure check is recorded in the project log.
- Blockers: implementation has not started.
- Next: Define initial SQLite schema, transactional creation and round-trip manifest import/export.

## 2026-12-22T13:24:25+03:00 - Persistence dependency established

- Actions: Created snapshot package and documented its dependency on shared SQLite infrastructure.
- Changes: `backend/src/sync_app/snapshots/__init__.py`, `docs/modules/snapshots.md`.
- Decisions: The storage module owns the migration infrastructure and initial project/device/location schema.
- Verification: Schema v1 catalog persistence passed restart and API tests.
- Blockers: Snapshot tables, repository and manifest exchange are pending.
- Next: Add schema v2 for immutable snapshots and entries, then transaction and import/export tests.

## 2026-12-22T14:06:50+03:00 - Immutable snapshot persistence and manifest exchange

- Actions: Implemented transactional capture, listing, retrieval and versioned JSON export/import. Remote snapshot import creates project, device and location identities as needed.
- Changes: `backend/src/sync_app/snapshots/repository.py`, `backend/src/sync_app/snapshots/exchange.py`, `backend/tests/test_snapshots.py`.
- Decisions: Keep metadata in local SQLite; portable manifests have stable IDs, UTC times, relative paths and BLAKE3 hashes. Reject conflicting duplicate IDs and invalid metadata, and publish exports through a temporary sibling file.
- Verification: Migration, immutable history, import round trip, deduplication and invalid manifest tests passed.
- Blockers: Automatic manifest exchange, snapshot content backups and large manifest benchmarking are pending.
- Next: Use snapshot IDs as immutable inputs to synchronization plans.

## 2026-12-22T14:52:04+03:00 - Preserve snapshots through sync upgrade

- Actions: Verified that existing schema v2 observations remain intact when schema v3 adds synchronization history, and exposed destination capture after execution through the desktop workflow.
- Changes: `backend/tests/test_snapshots.py`, `desktop/src/renderer/SyncPlanPanel.tsx`.
- Decisions: Retain immutable snapshots as plan inputs and capture a fresh destination state explicitly after transfer.
- Verification: The v2 migration fixture and Electron post-copy scan and compare test passed.
- Blockers: Automatic snapshot exchange and baseline selection remain pending.
- Next: Use successful captures to design two-way common baselines.

## 2027-01-01T18:57:00+03:00 - Contain snapshot export destinations

- Actions: Reject manifest exports whose destination resolves inside any registered folder of any project, with a clear API error.
- Changes: `backend/src/sync_app/api/__init__.py`, `backend/tests/test_snapshots.py`.
- Decisions: Exchange metadata must not live inside scanned roots, so containment is enforced at the API boundary rather than by trusting user-chosen file names; scanner-side temporary exclusion complements this.
- Verification: New API test asserts 400 for an inside-root destination and 200 for an outside destination; full backend suite passed.
- Blockers: None.
- Next: None.
