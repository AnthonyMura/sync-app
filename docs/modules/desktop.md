# Desktop application

## Ownership

Planned code path: `desktop`.

Dependencies: API contract.

Owns Electron lifecycle, preload IPC, React renderer, project browser, comparison views, plan review and operation progress. Manages the local Python process.

## First implementation milestone

Bootstrap and show a health status from the Python service through the restricted bridge.

## Work history

Read the [module log](../../logs/desktop.md) before changing this module. Record meaningful changes and verification in that log.
