# Directory scanner work log

Specification: [module contract](../docs/modules/scanner.md).

## 2026-12-22T13:03:18+03:00 - Project scaffold

- Actions: established module ownership and initial milestone.
- Changes: `docs/modules/scanner.md`, `logs/scanner.md`.
- Decisions: Enumerates files and directories, captures metadata, reports progress and marks completeness. Supports exclusions and explicit handling of placeholder and inaccessible entries.
- Verification: documentation structure check is recorded in the project log.
- Blockers: implementation has not started.
- Next: Scan a temporary local folder; return deterministic observations with per-entry errors and completeness.

## 2026-12-22T13:24:25+03:00 - Read-only local directory scanner

- Actions: Implemented deterministic recursive scan, bounded hashing futures, progress callbacks, exclusions, cancellation between entries and incomplete result reporting.
- Changes: `backend/src/sync_app/scanner/__init__.py`, `backend/tests/test_scanner.py`, `backend/src/sync_app/storage/__init__.py`.
- Decisions: Treat unreadable, unsupported, missing and cancelled observations as incomplete. Conservatively skip Windows reparse points and placeholder flags. Windows full paths provide stable file identity fields.
- Verification: Scanner tests passed for nested binary and empty files, empty directories, excluded subtree, progress, missing root and cancellation.
- Blockers: Cloud-provider behavior and race handling across filesystem mutations need deeper testing. No API jobs or snapshot persistence yet.
- Next: Connect scan results to transactional snapshot storage and an authenticated capture endpoint.

## 2026-12-22T13:47:15+03:00 - Scan repeat and content-change regression

- Actions: Added a test for repeat scans, same-size content modifications and preservation of file bytes.
- Changes: `backend/tests/test_scanner.py`.
- Decisions: Require complete, stable observations for repeated unchanged scans and different hashes after editing.
- Verification: Regression and full 11-test backend suite passed.
- Blockers: Cloud-provider coverage remains pending.
- Next: Integrate immutable snapshot storage.

## 2026-12-22T14:06:50+03:00 - Portable diagnostics and captured scans

- Actions: Integrated the scanner with background snapshot jobs and removed absolute path strings from filesystem exception diagnostics where the OS supplies a separate error message.
- Changes: `backend/src/sync_app/scanner/__init__.py`, `backend/src/sync_app/api/scan_jobs.py`.
- Decisions: Preserve relative paths in portable snapshot diagnostics. Cancellation prevents snapshot persistence, and unknown or unreadable observations make a scan incomplete.
- Verification: Cancellation test confirms no snapshot is saved. Desktop smoke captured both real temporary folders and compared them.
- Blockers: Cloud reparse point support is conservative. Cancellation during a single large file hash and scan cache remain pending.
- Next: Verify capture behavior on actual cloud-client folders and profile repeated scans.

## 2026-12-22T14:52:04+03:00 - Exclude transfer staging artifacts

- Actions: Ignore reserved transfer temporary filenames and coordinate scan starting with an active synchronization.
- Changes: `backend/src/sync_app/scanner/__init__.py`, `backend/src/sync_app/api/scan_jobs.py`, `backend/tests/test_sync.py`.
- Decisions: Avoid recording incomplete staged files in snapshots. Treat transfers and scans as mutually exclusive through the desktop API.
- Verification: Staging-artifact exclusion and post-copy destination capture passed.
- Blockers: Automatic cleanup of crash-orphaned staging files is pending.
- Next: Profile hash caching and test real cloud folders.

## 2027-01-01T18:57:00+03:00 - Exclude snapshot exchange temporary files

- Actions: Extend scan-time name exclusion to exchange temporary files so exported manifests staged inside a registered folder are never captured.
- Changes: `backend/src/sync_app/scanner/__init__.py`, `backend/tests/test_scanner.py`.
- Decisions: Skip any name starting with `.sync-snapshot-` in addition to the reserved `.sync-app-transfer-` staging names; exact-path exclusion remains available through `excluded_paths`.
- Verification: New scanner test confirms exchange and transfer temporaries are absent from a complete scan; full backend suite passed with 38 tests.
- Blockers: None for this change.
- Next: None; continue profile work on hash caching and real cloud folders.
