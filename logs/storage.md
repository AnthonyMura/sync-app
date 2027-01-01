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

## 2026-12-22T14:06:50+03:00 - SQLite v2 migration and remote locations

- Actions: Added transactional sequential migrations for snapshot metadata, entries and issues. Added location lookup and remote availability for imported catalog entries.
- Changes: `backend/src/sync_app/storage/database.py`, `backend/src/sync_app/storage/catalog.py`.
- Decisions: Preserve existing v1 records and installation identity. Imported locations have no local root and cannot be scanned on this device.
- Verification: Migration fixture preserved existing device, project and location; snapshot reopen and import tests passed.
- Blockers: Storage-provider-specific path behavior still needs live testing.
- Next: Add plan and execution history migrations when implementing safe synchronization.

## 2026-12-22T14:52:04+03:00 - Schema v3 and exclusive backend ownership

- Actions: Added plan, operation and attempt tables through a sequential migration, and acquired an OS-held metadata lock during backend process startup.
- Changes: `backend/src/sync_app/storage/database.py`, `backend/src/sync_app/storage/service_lock.py`, `backend/src/sync_app/storage/catalog.py`.
- Decisions: Keep one backend responsible for recovering interrupted executions; reject overlapping or changed roots before writes. Imported rootless locations do not block registering a new local folder.
- Verification: Migration tests preserve v1 catalog and v2 snapshots. Exclusive lock test rejects a second owner and releases after close.
- Blockers: Provider-specific filesystem capabilities and real removable or network drive testing are pending.
- Next: Add future advanced sync policies and version storage to the migration sequence.

## 2026-12-22T15:02:46+03:00 - Version archive schema and location safeguards

- Actions: Added schema v4 with saved version records and an archive directory adjacent to the local metadata database. Reject registering roots that overlap the archive.
- Changes: `backend/src/sync_app/storage/database.py`, `backend/src/sync_app/storage/catalog.py`, `backend/tests/test_sync.py`.
- Decisions: Keep archived contents outside registered project locations. Preserve the existing schema v3 plan and attempt records.
- Verification: Migration tests preserve previous plan history, snapshots and location records.
- Blockers: Configurable archive storage and retention are pending.
- Next: Design shared baseline persistence for two-way synchronization.

## 2027-01-01T18:57:00+03:00 - Expose registered roots for containment checks

- Actions: Add `Catalog.list_roots` returning every non-empty registered location root ordered by path.
- Changes: `backend/src/sync_app/storage/catalog.py`.
- Decisions: A read-only catalog query keeps root enumeration available to the API without new domain state.
- Verification: Full backend suite passed with 38 tests.
- Blockers: None.
- Next: None.

## 2027-01-01T19:38:00+03:00 - Locations report their machine

- Actions: `Catalog.list_locations` and `get_location` now join `devices` and return `device_name`; `register_location` stamps the local device name.
- Changes: `backend/src/sync_app/storage/catalog.py`.
- Decisions: Resolve the name at read time from the devices table instead of storing a duplicate on locations.
- Verification: Full runner passed (38 backend tests).
- Blockers: None.
- Next: None.
