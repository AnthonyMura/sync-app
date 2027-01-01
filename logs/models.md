# Shared domain models work log

Specification: [module contract](../docs/modules/models.md).

## 2026-12-22T13:03:18+03:00 - Project scaffold

- Actions: established module ownership and initial milestone.
- Changes: `docs/modules/models.md`, `logs/models.md`.
- Decisions: Owns typed project, device, location, file observation, snapshot, difference, plan and operation result contracts. Stable IDs and explicit states are shared across components.
- Verification: documentation structure check is recorded in the project log.
- Blockers: implementation has not started.
- Next: Define minimal contracts for project/location and file observations. Check serialization and invalid relative paths.

## 2026-12-22T13:24:25+03:00 - Initial domain contracts

- Actions: Implemented immutable projects, devices, locations, file observations, scan issues and results.
- Changes: `backend/src/sync_app/models/__init__.py`, `backend/tests/test_catalog.py`.
- Decisions: UUID strings identify entities and Windows-safe slash-separated relative paths are validated at the model boundary.
- Verification: Backend tests passed, including serialization, invalid paths and scanner results.
- Blockers: Snapshot, difference, plan and operation models are pending.
- Next: Define immutable snapshot and manifest contracts before implementing persistence.

## 2026-12-22T14:06:50+03:00 - Snapshot and difference contracts

- Actions: Added immutable snapshot summary, snapshot and difference models, comparison states and remote location availability.
- Changes: `backend/src/sync_app/models/__init__.py`, `desktop/src/shared/contracts.ts`.
- Decisions: Separate absence from uncertain observations and use explicit directional comparison labels. A snapshot stores metadata and observations independently of live files.
- Verification: Seventeen backend tests passed, including comparison and manifest round trips.
- Blockers: Synchronization plan and operation models remain to be defined.
- Next: Design plan operations with explicit source and destination preconditions.

## 2026-12-22T14:52:04+03:00 - Synchronization plan contracts

- Actions: Added update and manual mode, immutable plan and copy operation models, and durable plan and operation statuses.
- Changes: `backend/src/sync_app/models/__init__.py`, `desktop/src/shared/contracts.ts`.
- Decisions: Represent copy and directory creation explicitly with source size/hash and an expected destination hash or absence.
- Verification: Backend plan, API, execution and desktop smoke tests passed.
- Blockers: Deletion policies, baseline models and recoverable prior versions remain pending.
- Next: Extend the contract for mirror deletions and shared-baseline conflict handling.

## 2026-12-22T15:02:46+03:00 - Mirror and versioned backup contracts

- Actions: Added versioned/mirror modes, file and directory removal operations and the saved file version model.
- Changes: `backend/src/sync_app/models/__init__.py`, `desktop/src/shared/contracts.ts`.
- Decisions: Separate destructive actions from copy operations and identify archived contents by the durable operation ID.
- Verification: All 36 backend tests and the desktop smoke passed.
- Blockers: Shared baseline and conflict resolution models remain pending.
- Next: Define baseline identity and two-way conflict outcomes.

## 2027-01-01T19:38:00+03:00 - Location carries its machine name

- Actions: Added `device_name: str = ""` to the `Location` model so every location reports which machine it belongs to.
- Changes: `backend/src/sync_app/models/__init__.py`, `desktop/src/shared/contracts.ts`.
- Decisions: Default empty keeps every existing constructor call valid; imported locations keep the originating device's name from the manifest exchange path.
- Verification: Full runner passed (38 backend tests, docs validator, production build, Electron smoke).
- Blockers: None.
- Next: Surface the machine name in the desktop UI (done in the same session).
