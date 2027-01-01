# Desktop application

## Ownership

Code path: `desktop`.

Dependencies: API contract.

Owns Electron lifecycle, preload IPC, React renderer, project browser, comparison views, plan review and operation progress. Manages the local Python process. The renderer is a dark glass theme with a monospace accent layer; the project workspace is split into Locations, Snapshots and Compare & sync tabs; the top bar auto-hides until the pointer reaches the top edge (toggle: Ctrl+Shift+B).

## First implementation milestone

Bootstrap and show a health status from the Python service through the restricted bridge.

## Work history

Read the [module log](../../logs/desktop.md) before changing this module. Record meaningful changes and verification in that log.
