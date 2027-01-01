# Local backend API

## Ownership

Code path: `backend/src/sync_app/api`.

Dependencies: models, storage, scanner, snapshots, diff, planner, executor, history.

Exposes typed local endpoints and pollable scan and sync progress; orchestrates jobs and cancellation. Archive export jobs (zip via the standard library, rar via WinRAR's Rar.exe when installed) and a lightweight per-location entries listing belong to this module. Keeps transport and access controls outside core domain logic.

## First implementation milestone

Add a health endpoint and a typed scan job contract after the backend bootstrap.

## Work history

Read the [module log](../../logs/api.md) before changing this module. Record meaningful changes and verification in that log.
