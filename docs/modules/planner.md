# Synchronization planner

## Ownership

Planned code path: `backend/src/sync_app/planner`.

Dependencies: models, diff, storage.

Generates reviewable, ordered actions and preconditions for selected changes and targets. Handles collisions, manual selection and mode policies.

## First implementation milestone

Implement update/manual plan generation and reject invalid or unsafe destinations.

## Work history

Read the [module log](../../logs/planner.md) before changing this module. Record meaningful changes and verification in that log.
