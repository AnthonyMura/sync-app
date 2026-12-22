# Snapshot repository and exchange

## Ownership

Planned code path: `backend/src/sync_app/snapshots`.

Dependencies: models, scanner, storage.

Persists immutable snapshot metadata and entries in SQLite, manages migrations and imports/exports validated versioned manifests. Owns snapshot query and history of states.

## First implementation milestone

Define initial SQLite schema, transactional creation and round-trip manifest import/export.

## Work history

Read the [module log](../../logs/snapshots.md) before changing this module. Record meaningful changes and verification in that log.
