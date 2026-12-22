# Filesystem and locations work log

Specification: [module contract](../docs/modules/storage.md).

## 2026-12-22T13:03:18+03:00 - Project scaffold

- Actions: established module ownership and initial milestone.
- Changes: `docs/modules/storage.md`, `logs/storage.md`.
- Decisions: Registers locations, resolves roots, detects availability and validates path containment. Exposes filesystem capabilities and Windows-specific path handling to readers and writers.
- Verification: documentation structure check is recorded in the project log.
- Blockers: implementation has not started.
- Next: Define local root access and tests for missing roots, path collision, traversal and same-drive roots.

## 2026-12-22T13:24:25+03:00 - Location registry and SQLite foundation

- Actions: Implemented root validation, availability, overlapping-root detection, safe entry resolution, project/location catalog and schema v1.
- Changes: `backend/src/sync_app/storage/`, `backend/tests/test_catalog.py`, `docs/modules/storage.md`.
- Decisions: Keep metadata locally and persist the device ID across restarts. Allow missing roots to be registered without creating them. Own shared migrations in storage so snapshot code can depend on it.
- Verification: Backend tests passed for duplicate, nested and relative roots, same-drive copies, persisted device ID and unavailable roots. Real loopback workflow passed.
- Blockers: Provider-specific reparse point support and validation on remote drives remain pending.
- Next: Add snapshot schema migration and verify Windows cloud-client behavior.
