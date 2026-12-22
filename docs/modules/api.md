# Local backend API

## Ownership

Planned code path: `backend/src/sync_app/api`.

Dependencies: models, storage, scanner, snapshots, diff, planner, executor, history.

Exposes typed local endpoints and progress events; orchestrates jobs and cancellation. Keeps transport and access controls outside core domain logic.

## First implementation milestone

Add a health endpoint and a typed scan job contract after the backend bootstrap.

## Work history

Read the [module log](../../logs/api.md) before changing this module. Record meaningful changes and verification in that log.
