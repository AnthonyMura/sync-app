# Content hashing work log

Specification: [module contract](../docs/modules/hashing.md).

## 2026-12-22T13:03:18+03:00 - Project scaffold

- Actions: established module ownership and initial milestone.
- Changes: `docs/modules/hashing.md`, `logs/hashing.md`.
- Decisions: Computes BLAKE3 hashes in bounded workers and manages metadata-keyed cache decisions. Detects file changes during reads and returns unknown when content cannot be accessed.
- Verification: documentation structure check is recorded in the project log.
- Blockers: implementation has not started.
- Next: Implement streaming hashing and validate unchanged, binary, empty and concurrently modified files.

## 2026-12-22T13:24:25+03:00 - Streaming BLAKE3

- Actions: Implemented chunked hashing with path and descriptor fingerprints before, during and after file reads.
- Changes: `backend/src/sync_app/hashing/__init__.py`, `backend/tests/test_scanner.py`.
- Decisions: Reject changed observations and unsupported placeholder or reparse entries. Do not cache until a reusable persisted fingerprint policy is defined.
- Verification: Scanner tests passed for binary and empty content and stale observations. Fixed Windows DirEntry identity omission using Path.lstat.
- Blockers: Persisted hash cache and cancellation within a large file read are pending.
- Next: Integrate reusable cache through snapshot repository after correctness and benchmarks.

## 2026-12-22T13:47:15+03:00 - Windows timestamp fingerprint correction

- Actions: Corrected the fingerprint after a new test exposed different legacy ctime values between Windows path and descriptor stat after rewriting a file.
- Changes: `backend/src/sync_app/hashing/__init__.py`, `backend/tests/test_scanner.py`.
- Decisions: Use explicit st_birthtime_ns on Windows and st_ctime_ns on POSIX while retaining identity, size and modification time checks.
- Verification: Same-size file replacement was detected and the full 11-test backend suite passed.
- Blockers: None for the regression.
- Next: Continue with snapshot persistence and validate hash caching separately.
