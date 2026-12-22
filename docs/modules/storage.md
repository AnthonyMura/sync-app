# Filesystem and locations

## Ownership

Planned code path: `backend/src/sync_app/storage`.

Dependencies: models.

Registers locations, resolves roots, detects availability and validates path containment. Exposes filesystem capabilities and Windows-specific path handling to readers and writers.

Owns the shared SQLite connection and migration infrastructure used by metadata repositories. The initial catalog lives in this module.

## First implementation milestone

Define local root access and tests for missing roots, path collision, traversal and same-drive roots.

## Work history

Read the [module log](../../logs/storage.md) before changing this module. Record meaningful changes and verification in that log.
