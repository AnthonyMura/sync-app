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
