# Snapshot comparison

## Ownership

Planned code path: `backend/src/sync_app/diff`.

Dependencies: models, snapshots.

Compares observations without filesystem writes. Classifies added, removed, changed, unchanged, unknown and potential moves. Uses an optional common baseline to find conflicts.

## First implementation milestone

Implement two-snapshot comparison on a small fixture, including unknown and incomplete observations.

## Work history

Read the [module log](../../logs/diff.md) before changing this module. Record meaningful changes and verification in that log.
