# Operation history and baselines

## Ownership

Planned code path: `backend/src/sync_app/history`.

Dependencies: models, snapshots, storage.

Persists plans, sessions, per-operation results and successful baselines. Supports resume/retry accounting and versioned backup metadata.

The initial repository stores plans, current operation status and append-only attempt records. Recovery transitions abandoned running operations after the service acquires exclusive ownership of the local database. Baselines and versioned backup metadata will be added with the corresponding synchronization modes.

## First implementation milestone

Define durable operation states and baseline selection following a successful run.

## Work history

Read the [module log](../../logs/history.md) before changing this module. Record meaningful changes and verification in that log.
