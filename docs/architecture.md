# Software architecture

## Technology stack

| Concern | Technology |
| --- | --- |
| Core engine | Python 3.13 |
| Local API | FastAPI, Pydantic and WebSocket progress events |
| Desktop | Electron with isolated renderer and preload bridge |
| Web interface | React, TypeScript and Vite. Initial CSS styling, with Tailwind CSS and shadcn/ui planned for later shared components |
| Files table | TanStack Table and TanStack Virtual |
| Metadata | SQLite with migrations |
| Content hashes | BLAKE3 |
| Scanning and transfers | pathlib, os, shutil and bounded concurrent.futures |
| Tabular comparison | Polars where benchmarks justify its use |
| Optional filesystem watching | Watchdog |
| Development and testing | uv, pytest, npm and Vitest |
| Packaging | Windows desktop installer containing the packaged Python service |

Electron launches and monitors the Python service. The UI calls a narrowly scoped preload API bridged to the authenticated loopback backend. The core engine is usable independently of Electron and FastAPI, which permits a later CLI without changing its semantics.

## Planned source layout

```text
backend/
  src/sync_app/
    models/
    storage/
    scanner/
    hashing/
    snapshots/
    diff/
    planner/
    executor/
    history/
    api/
  tests/
desktop/
  src/
    main/
    preload/
    renderer/
  tests/
docs/
logs/
backlog/
skills/
tools/
```

Actual ownership, dependency direction and module logs are maintained in the [module router](modules.md). Source paths are planned until bootstrap.

## Data flow

1. Storage exposes an accessible root and reports access errors.
2. Scanner emits file observations. Hasher computes or reuses validated hashes.
3. Snapshots persist an immutable view with completeness and provenance.
4. Diff compares snapshots and an optional shared baseline.
5. Planner converts selected differences into ordered proposed operations with preconditions.
6. Executor rechecks preconditions and performs filesystem changes.
7. History records per-operation outcomes, and snapshots can capture the resulting state.
8. The local API and desktop display results with progress and cancellation controls.

## Persistence and multiple computers

SQLite is local to each installation. Store project and location IDs, device records, snapshot metadata and entries, hash cache data, plans, execution outcomes and successful synchronization baselines in the local database. Use transactional writes, schema migrations and foreign keys.

To compare remote or offline locations, export versioned, immutable snapshot manifests to a user-selected filesystem exchange folder and import them on other PCs. The exchange may be a cloud-client folder, network share or manually transferred directory. Manifest metadata contains project, location, device and snapshot IDs, timestamp, schema version, completeness, hash algorithm and entries. It excludes machine-specific absolute paths and credentials. Use unique filenames, publish completed files atomically, validate imports and deduplicate by ID. The local SQLite database stays local. Project and location identity must be preserved through export and import. The initial workflow may use explicit export/import before automatic exchange is implemented.

Schema v2 adds snapshots, entries and scan issues while preserving all v1 project and location data. The capture job scans outside a write transaction and commits an entire snapshot in one transaction. Imported locations without a local root are displayed as remote. Manifest version 1 uses JSON, UTC timestamps, stable IDs and BLAKE3 hashes. An imported snapshot is immutable and duplicate imports are idempotent.

Schema v3 adds durable synchronization plans, ordered operations and attempt records. The local service acquires an OS-held lock for its metadata database before recovering abandoned running operations after a process restart. Only one synchronization can run at a time, and the API coordinates capture jobs with execution.

Schema v4 adds the version archive catalog while preserving all previous plans and snapshots. Original file bytes are stored locally in a directory adjacent to the SQLite database, with one verified content file per protected operation. The archive path cannot overlap a registered project root.

## Comparison semantics

Relative paths are scoped to a registered location root. Preserve display casing and record normalization rules appropriate to each filesystem. Content hashes determine equality where available; timestamps and sizes are cache hints. Treat missing, unreadable, unsupported, offline and incomplete observations separately. A one-way copy may use two snapshots. A two-way conflict requires a valid common baseline. Identify potential moves by equal content and unambiguous matches; ambiguous matches remain suggestions.

Initial comparisons use a case-folded index, report ambiguous casing and uncertain absences as unknown, and suggest moves only for unique matching file hashes across complete snapshots. The desktop retrieves the comparison and paginates filtered rows. Capture jobs expose progress through polling, allow cancellation before snapshot persistence and bound concurrent jobs to two.

## Initial update and manual execution

Plans use two snapshots and registered locations on the same local device. Update plans include eligible source-only files and directories, modified files with known source and target hashes, and unique move suggestions as non-destructive copies. Manual plans use selected source-relative entries and include required parent directory creation. Existing target-only entries, type collisions, unknown changes and ambiguous casing are excluded from copyable candidates.

Each file operation records the intended source hash and size, plus the expected destination hash or an absent destination. The executor checks live paths and contents, stages a sibling temporary file, verifies its BLAKE3 hash, preserves the source modification timestamp, and rechecks the target immediately before publishing. New files are published without clobbering existing destinations. Reviewed replacements use filesystem atomic replacement, with the usual small concurrency window between the final check and publication. Interrupted operations can be retried, and a destination already matching the planned source is treated as satisfied. Other filesystem clients can still change files independently after an operation succeeds.

Cancellation stops between operations and while staging files. Previously completed operations remain recorded. A retry processes unfinished operations only. Staging filenames use the reserved `.sync-app-transfer-*.tmp` pattern, and scans ignore them. An abrupt process exit can leave a staging file in the destination folder. Automatic orphan cleanup and baseline selection are future work.

## Protected mirror and versioned backup

Versioned backup is an update plan with recoverable copies of replaced destination files. Mirror plans require complete observations on both sides. They copy new and changed files, then remove destination-only files and finally empty folders in deepest-first order. Type changes and case-only path conflicts are rejected for explicit resolution. Every file removal and replacement in mirror mode requires successfully archived and verified prior bytes. If an earlier mirror operation fails, later removals are blocked. The executor checks live source absence, including case-equivalent names, and rechecks destination hashes before removing files. Directory removal uses non-recursive removal and fails for unexpected contents.

Archive paths and identifiers are derived from operation IDs. The service publishes verified archive content before recording version metadata, then performs the reviewed mutation. Retry can recover an already-published archive whose metadata transaction was interrupted. Existing archive records and contents are validated before reuse. Versions are recoverable as new files through a no-clobber restore. The archive is local to the current installation, has no automatic retention policy, and is separate from snapshot manifest exchange.

## Execution invariants

- Scans, imported snapshots, diffs and plans are read-only with respect to project files.
- Resolve and validate all paths under their registered roots. Reject unsafe paths, unsupported links, overlapping writable roots and ambiguous destination collisions.
- Treat Windows junctions, symbolic links, reparse points, placeholder files, path length and case sensitivity explicitly.
- Review destructive operations and conflicts before execution. An incomplete scan cannot authorize deletions.
- Recheck source and destination preconditions before each operation. Copy into a temporary sibling file, verify content, then publish with an appropriate atomic replacement. Record failure if the filesystem cannot safely complete the operation.
- Keep operation records durable and support interrupted runs and idempotent retry where possible. Never report success for a partial copy.
- Exclude internal artifacts, temporary files and exchange metadata from scans when they are inside a registered root. Prefer metadata and version stores outside working roots.
- Bound hashing and transfer concurrency, support cancellation and report concrete access errors.
- Secure local API access using a loopback-only random port and per-launch secret. Limit renderer privileges and expose approved operations.

## Verification strategy

Use temporary directory fixtures for scan, diff, plan and execution tests. Cover empty folders, binary files, renames, file changes during hashing or transfer, inaccessible or disconnected roots, Windows-specific path cases, conflicts, failed copies and restart behavior. Test API contracts and UI state transitions separately. Use end-to-end fixtures across two local roots before introducing cloud folders.

## Decisions awaiting implementation

- Define the shared baseline schema and two-way conflict resolution.
- Benchmark initial directory scans and comparison before choosing a Polars-based implementation.
- Confirm Windows packaging and cloud-placeholder handling on real storage providers.
