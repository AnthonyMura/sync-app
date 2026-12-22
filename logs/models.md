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
