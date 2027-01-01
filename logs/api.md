# Local backend API work log

Specification: [module contract](../docs/modules/api.md).

## 2026-12-22T13:03:18+03:00 - Project scaffold

- Actions: established module ownership and initial milestone.
- Changes: `docs/modules/api.md`, `logs/api.md`.
- Decisions: Exposes typed local endpoints and progress events; orchestrates jobs and cancellation. Keeps transport and access controls outside core domain logic.
- Verification: documentation structure check is recorded in the project log.
- Blockers: implementation has not started.
- Next: Add a health endpoint and a typed scan job contract after the backend bootstrap.

## 2026-12-22T13:24:25+03:00 - Authenticated local service

- Actions: Implemented health, project creation/listing and location registration/listing endpoints and an executable service bound to a random loopback port.
- Changes: `backend/src/sync_app/api/`, `backend/tests/test_api.py`, `backend/pyproject.toml`, `backend/uv.lock`.
- Decisions: Require bearer authentication on all routes and pass a per-launch secret from Electron to the child process.
- Verification: API tests and a real loopback service smoke test passed, including two same-drive locations. Electron bridge smoke passed.
- Blockers: One Starlette TestClient deprecation warning about httpx. Scan job progress and cancellation are pending.
- Next: Expose snapshot capture and retrieval after the repository is implemented.

## 2026-12-22T13:47:15+03:00 - Invalid-request regression tests

- Actions: Added tests for unauthorized mutations, invalid roles and names, invalid paths and unchanged catalog after failures.
- Changes: `backend/tests/test_api.py`.
- Decisions: Check both HTTP responses and persistence, including that registration validation does not create directories.
- Verification: Full suite passed with 11 backend tests.
- Blockers: Starlette TestClient emits its existing httpx deprecation warning.
- Next: Add snapshot API tests when capture endpoints are introduced.

## 2026-12-22T14:06:50+03:00 - Snapshot capture, comparison and exchange routes

- Actions: Exposed authenticated capture-job start/status/cancel, listing, comparison and manifest import/export endpoints.
- Changes: `backend/src/sync_app/api/__init__.py`, `backend/src/sync_app/api/scan_jobs.py`, `backend/tests/test_snapshots.py`.
- Decisions: Run captures in background workers with progress polling, allow at most two active jobs, and commit complete or explicitly incomplete snapshots after scanning.
- Verification: API tests captured two locations, compared them, exported a manifest and reimported it. Cancel-before-start test passed.
- Blockers: Capture jobs are process-local, and a crash interrupts active scans. WebSocket progress and large compare paging are pending.
- Next: Add plan creation and execution endpoints with durable operation history.

## 2026-12-22T14:52:04+03:00 - Synchronization plan and execution endpoints

- Actions: Exposed authenticated preview, plan list/details, execute/retry and cancel routes. Coordinated background transfers with scan jobs and recovered interrupted state at service startup.
- Changes: `backend/src/sync_app/api/__init__.py`, `backend/src/sync_app/api/__main__.py`, `backend/src/sync_app/api/scan_jobs.py`, `backend/tests/test_sync.py`.
- Decisions: Persist the plan before allowing execution by ID. Serialize active execution and scan scheduling. The service lock prevents two processes from recovering or writing the same local metadata simultaneously.
- Verification: Full API preview and copy workflow passed; the Electron smoke exercised real HTTP and IPC, including destination rescanning.
- Blockers: Cloud-provider testing, granular byte progress and baseline-driven conflict routes remain open.
- Next: Add advanced synchronization policies without compromising plan review.

## 2026-12-22T15:02:46+03:00 - Saved version listing and restore endpoint

- Actions: Exposed authenticated project-scoped version listing and no-clobber restore-copy routes under the scan/sync coordinator.
- Changes: `backend/src/sync_app/api/__init__.py`, `backend/tests/test_sync.py`.
- Decisions: Restore through a separate explicit destination path, block when scans or synchronization are active, and verify archive content before publication.
- Verification: Backend restore endpoint and hidden Electron restore action passed, including refusal to overwrite an existing destination.
- Blockers: Detailed version progress and retention endpoints remain pending.
- Next: Introduce a baseline comparison and explicit two-way conflict resolution API.

## 2027-01-01T18:57:00+03:00 - Validate export destination against registered roots

- Actions: Check export target paths against all registered location roots before delegating to the exchange and return 400 on containment.
- Changes: `backend/src/sync_app/api/__init__.py`, `backend/tests/test_snapshots.py`.
- Decisions: Keep the guard in the transport layer so domain code stays focused; the catalog exposes roots for containment checks.
- Verification: New API containment test passed; documentation validator passed after wording fixes (endpoints report pollable progress, not events).
- Blockers: None.
- Next: None.

## 2027-01-01T19:55:00+03:00 - Archive export endpoints

- Actions: Added in-memory archive jobs (zip via zipfile, rar via WinRAR Rar.exe) with create/status/cancel/run, plus GET /archive-formats, POST /projects/{id}/archives, GET /archive-jobs/{id}, POST /archive-jobs/{id}/cancel and a lightweight GET /projects/{id}/locations/{id}/entries listing capped at 2000 entries.
- Changes: `backend/src/sync_app/api/archive_jobs.py`, `backend/src/sync_app/api/__init__.py`, `backend/tests/test_api.py`.
- Decisions: Export destinations must not sit inside registered folders; rar is offered only when Rar.exe exists; the include list holds relative paths (null means everything); unreadable files are skipped and counted.
- Verification: 39 backend tests pass, including whole-folder and selected-path zips and containment rejection.
- Blockers: None.
- Next: None.
