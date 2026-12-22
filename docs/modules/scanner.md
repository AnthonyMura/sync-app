# Directory scanner

## Ownership

Planned code path: `backend/src/sync_app/scanner`.

Dependencies: models, storage, hashing.

Enumerates files and directories, captures metadata, reports progress and marks completeness. Supports exclusions and explicit handling of placeholder and inaccessible entries.

## First implementation milestone

Scan a temporary local folder; return deterministic observations with per-entry errors and completeness.

## Work history

Read the [module log](../../logs/scanner.md) before changing this module. Record meaningful changes and verification in that log.
