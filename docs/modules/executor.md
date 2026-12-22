# Synchronization executor

## Ownership

Planned code path: `backend/src/sync_app/executor`.

Dependencies: models, storage, hashing, planner, history.

Executes approved operations, rechecks preconditions, stages and verifies copies, publishes results and records failures and cancellation. Owns filesystem mutation.

Initial transfers use verified sibling temporary files and revalidate the destination before atomic publication. Failed, cancelled and interrupted operations can be retried while keeping successful operations in history.

## First implementation milestone

Copy between two temporary roots and prove that an interrupted copy preserves the original destination.

## Work history

Read the [module log](../../logs/executor.md) before changing this module. Record meaningful changes and verification in that log.
