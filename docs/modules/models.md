# Shared domain models

## Ownership

Planned code path: `backend/src/sync_app/models`.

Dependencies: None.

Owns typed project, device, location, file observation, snapshot, difference, plan and operation result contracts. Stable IDs and explicit states are shared across components.

## First implementation milestone

Define minimal contracts for project/location and file observations. Check serialization and invalid relative paths.

## Work history

Read the [module log](../../logs/models.md) before changing this module. Record meaningful changes and verification in that log.
