# Desktop application

## Ownership

Code path: `desktop`.

Dependencies: API contract.

Owns Electron lifecycle, preload IPC, React renderer, project browser, comparison views, plan review and operation progress. Manages the local Python process. The renderer is a terminal-like warm dark-glass theme (charcoal base with no blue cast, monospace JetBrains-first type, square corners, ASCII markers like `//` section prefixes and `$` prompt, peach-orange accent, pink and sand glows, translucent blurred surfaces); the project workspace is split into Locations, Snapshots, Compare & sync and Export tabs; the window is frameless and the top bar doubles as a custom title bar (drag region, minimize/maximize/close buttons, double-click to maximize) that auto-hides until the pointer reaches the top edge or the zen grip is clicked (toggle: Ctrl+Shift+B). Snapshots are sorted newest first and grouped by location. The window uses the generated icon from `desktop/build/` (glass rounded panel with four pink/orange sync arrows, `tools/make_icon.py`).

## First implementation milestone

Bootstrap and show a health status from the Python service through the restricted bridge.

## Work history

Read the [module log](../../logs/desktop.md) before changing this module. Record meaningful changes and verification in that log.
