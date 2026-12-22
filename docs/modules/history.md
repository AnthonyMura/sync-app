# Operation history and baselines

## Ownership

Planned code path: `backend/src/sync_app/history`.

Dependencies: models, snapshots.

Persists plans, sessions, per-operation results and successful baselines. Supports resume/retry accounting and versioned backup metadata.

## First implementation milestone

Define durable operation states and baseline selection following a successful run.

## Work history

Read the [module log](../../logs/history.md) before changing this module. Record meaningful changes and verification in that log.
