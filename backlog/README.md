# Implementation backlog

Tasks are ordered to deliver a safe vertical slice before broader sync modes. Read each linked module contract and log before working on it.

## Stage 1 - Foundation

- [x] Bootstrap Python project with uv, pytest, domain models and filesystem abstractions.
- [x] Bootstrap Electron, React, TypeScript and FastAPI process integration.
- [x] Implement local location registration and database migrations.

## Stage 2 - Read-only snapshot and compare

- [x] Implement scanner and bounded BLAKE3 hashing with completeness reporting.
- [x] Persist and query immutable snapshots in SQLite.
- [x] Implement snapshot comparison and basic move suggestions.
- [x] Implement versioned snapshot manifest export/import.
- [x] Render projects, locations, scan progress and comparison table.

## Stage 3 - Safe local synchronization

- [ ] Implement update and manual synchronization plans with explicit preconditions.
- [ ] Implement verified staged file copies, cancellation and durable operation history.
- [ ] Add plan preview and execution results in the UI.
- [ ] Validate an end-to-end workflow using working and backup folders on the same drive, including failures and retries.

## Stage 4 - Advanced synchronization

- [ ] Add reviewed mirror deletions.
- [ ] Add baseline-based two-way synchronization and conflict resolution.
- [ ] Add versioned backups with recoverable prior content.
- [ ] Test network shares, removable drives and cloud-client folders.
- [ ] Package the Windows application with the Python backend.

Detailed ownership and module-level status are in the [module router](../docs/modules.md).

A task is complete when its relevant behavior is verified and the responsible module log records results and the next step.
