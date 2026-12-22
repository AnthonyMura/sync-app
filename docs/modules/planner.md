# Synchronization planner

## Ownership

Planned code path: `backend/src/sync_app/planner`.

Dependencies: models, diff, storage.

Generates reviewable, ordered actions and preconditions for selected changes and targets. Handles collisions, manual selection and mode policies.

The initial update and manual plans contain only verified copy and directory creation operations, scoped to two registered local roots and immutable snapshot IDs. Existing destination-only entries are preserved.

Versioned update adds recoverable prior contents for replacements. Mirror requires complete snapshots and adds reviewed file and empty-directory removals after the copy operations. Type changes and case-only spelling conflicts are rejected.

## First implementation milestone

Implement update/manual plan generation and reject invalid or unsafe destinations.

## Work history

Read the [module log](../../logs/planner.md) before changing this module. Record meaningful changes and verification in that log.
