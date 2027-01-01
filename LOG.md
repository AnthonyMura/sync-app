# Project work log

Module-specific implementation histories are routed through the [module index](docs/modules.md).

## 2026-12-22T13:03:18+03:00 - Project foundation and agent routing

- Actions: created the product requirements, architecture, development backlog, router, module specifications and independent work logs.
- Changes: `AGENTS.md`, `README.md`, `docs/`, `logs/`, `backlog/`, `skills/`, `tools/check_docs.py`.
- Decisions: Electron and React/TypeScript desktop, Python core with FastAPI, SQLite metadata, local filesystem adapters only, and manifest exchange between devices. The first implementation milestone is a read-only scan and comparison followed by safe local copies.
- Verification: pending documentation validation.
- Blockers: source code and dependency compatibility have yet to be implemented or tested.
- Next: bootstrap the backend and desktop projects, beginning with domain models and storage.

## 2026-12-22T13:03:58+03:00 - Scaffold verification

- Actions: checked router length, relative links, module contracts, logs, skill registry and dated handoff entries.
- Changes: `tools/check_docs.py`, `.markdownlint.json`, `LOG.md`.
- Decisions: keep validation dependency-free so future agents can run it before installing product dependencies.
- Verification: `python tools/check_docs.py` passed for all 11 modules. Offline markdownlint could not run because its npm package is unavailable in the local cache.
- Blockers: no Git repository is present and the application implementation is pending.
- Next: begin Stage 1 of the implementation backlog.

## 2026-12-22T13:24:25+03:00 - Stage 1 foundation and initial scanning

- Actions: Built the Python project, location registry and persistent SQLite schema, authenticated loopback API, Electron/React workspace and read-only scanner with streaming BLAKE3 hashing.
- Changes: `backend/`, `desktop/`, `README.md`, `backlog/README.md`, `docs/architecture.md`, `docs/modules/`, `logs/`, `.gitignore`.
- Decisions: Python 3.13 compatible with the resolved dependencies. Shared storage owns the SQLite schema infrastructure. Use a simple React CSS design for the initial desktop. No direct cloud APIs.
- Verification: Nine backend tests passed, real HTTP loopback smoke passed, TypeScript/Vite build passed, hidden Electron renderer and Python bridge smoke passed. Dependency locks generated. Documentation validator pending final check.
- Blockers: No Git repository present. Snapshot persistence, comparison, synchronization execution and provider-specific tests remain.
- Next: Proceed with immutable snapshot repository and manifest format, then implement the diff engine and connect scan/capture UI.

## 2026-12-22T13:24:41+03:00 - Foundation verification

- Actions: verified all foundation acceptance tests, including the actual Electron process and renderer.
- Changes: `LOG.md` and stage checkboxes in `backlog/README.md`.
- Decisions: the first foundation stage and scanner milestone are ready for handoff. Continue development from immutable snapshot persistence.
- Verification: nine backend tests passed, live HTTP smoke passed, hidden Electron smoke passed after temporary-data cleanup was corrected, production build passed, and `python tools/check_docs.py` passed for all 11 modules.
- Blockers: no remaining blockers for foundation; the npm postinstall extraction issue was recovered by extracting the checksum-verified Electron archive. A Starlette TestClient deprecation warning remains.
- Next: define and store snapshots, compare two states, then wire those capabilities into the desktop interface.

## 2026-12-22T13:47:15+03:00 - Git baseline and application testing

- Actions: Initialized local Git on main. Added unified test runner, expanded backend and desktop tests, and fixed a Windows fingerprint regression exposed by the tests.
- Changes: `AGENTS.md`, `README.md`, `tools/test_app.py`, `backend/src/sync_app/hashing/__init__.py`, `backend/tests/`, `desktop/tests/smoke.cjs`, `logs/`.
- Decisions: Commit verified code, dependency locks and development logs together. Keep local environments, caches, package installations, build output and databases excluded. Initial Git commit uses a temporary local agent author because the repository has no configured author.
- Verification: `python tools/test_app.py` passed (11 backend tests, documentation checker, production build and actual Electron UI smoke).
- Blockers: No Git remote or personal author identity is configured. Snapshot persistence and comparison remain open.
- Next: Commit the initial project baseline, then proceed with immutable snapshots and comparison.

## 2026-12-22T14:06:50+03:00 - Stage 2 snapshots and comparison

- Actions: Implemented persistent immutable snapshots, migration v2, background capture, directional comparison, manifest exchange between devices and the desktop scan/history/comparison workflow.
- Changes: `backend/src/sync_app/`, `backend/tests/test_snapshots.py`, `desktop/src/`, `desktop/tests/smoke.cjs`, `README.md`, `docs/architecture.md`, `backlog/README.md`, `logs/`.
- Decisions: Use manual JSON exchange for cross-PC comparison. Preserve v1 catalog records through migration. Show missing entries as unknown when opposing snapshots are incomplete and suggest moves only on unique hashes.
- Verification: Seventeen backend tests passed, including migration, immutable history, comparison, invalid import and cancellation. The Electron desktop smoke passed with actual folder scans and comparison. Production build and documentation checks passed.
- Blockers: File copy operations and conflict resolution are not implemented. Cloud-specific reparse point handling and large data performance need further validation.
- Next: Begin Stage 3 with update/manual synchronization plans, reviewed operations and verified staged file transfer.

## 2026-12-22T14:52:04+03:00 - Stage 3 local synchronization

- Actions: Implemented update and manual synchronization plans, staged verified file transfer, cancellation and retry, durable synchronization history, desktop plan review and destination rescanning.
- Changes: `backend/src/sync_app/`, `backend/tests/test_sync.py`, `backend/tests/test_snapshots.py`, `desktop/src/`, `desktop/tests/smoke.cjs`, `README.md`, `docs/`, `backlog/README.md`, `logs/`.
- Decisions: Use schema v3 and exclusive local backend ownership. Copy only from two saved local snapshots, preserve destination-only entries, display replacement operations before approval and revalidate live contents. Rescan the target explicitly after synchronization.
- Verification: Full test runner passed: 27 backend tests, documentation validator, TypeScript/Vite build and real hidden desktop workflow. Verified cancellation, stale-file rejection, interrupted retry, same-drive copies, no-clobber publication, and fresh snapshot comparison.
- Blockers: Mirror deletions, two-way conflict resolution, versioned backup recovery and multi-target plans are pending. Cloud-client providers and real network/removable drives require additional checking.
- Next: Start Stage 4 with recoverable version preservation and reviewed mirror deletion, followed by baseline-based two-way synchronization.

## 2026-12-22T15:02:46+03:00 - Protected mirror and versioned backup

- Actions: Implemented mirror synchronization with reviewed deletions, versioned updates, locally archived prior file bytes, verified restore copies, and desktop controls. Added schema v4 migration and regression tests.
- Changes: `backend/src/sync_app/`, `backend/tests/test_sync.py`, `desktop/src/`, `desktop/tests/smoke.cjs`, `README.md`, `docs/`, `backlog/README.md`, `logs/`.
- Decisions: Require complete snapshots for mirror, reject unresolved type and case-spelling conflicts, preserve prior destination file versions before protected mutations, and block removals following failed mirror actions. Archive data remains local and restore only creates a new file.
- Verification: Full test runner passed with 36 backend tests, documentation validator, production build and actual Electron smoke exercising selective copy, update, versioned backup, mirror and version restoration. Existing v3 history survives migration.
- Blockers: Two-way baseline conflict resolution, configurable or shared archive storage and retention, real cloud/removable/network provider testing, and Windows packaging remain pending.
- Next: Implement baseline-based two-way synchronization and explicit conflict choices.

## 2027-01-01T18:57:00+03:00 - Audit follow-up: exchange containment, planner guard, packaging path, docs

- Actions: Implemented all four audit recommendations: scanner excludes `.sync-snapshot-` temporaries, the API rejects exports into registered roots via new `Catalog.list_roots`, the planner raises on duplicate case-folded destination mappings, and the desktop resolves a packaged `resources/backend` layout. Extended the Electron smoke test with export/import and cancellation and fixed its environment leak. Corrected documentation wording (progress polling, code paths, Python version floor).
- Changes: `backend/src/sync_app/`, `backend/tests/`, `desktop/src/main/index.ts`, `desktop/tests/`, `docs/`, `README.md`, `logs/`.
- Decisions: Containment at the API boundary; planner collisions are errors, not silent overwrites; packaging layout documented as `resources/backend`.
- Verification: Full runner passed: 38 backend tests (2 new), documentation validator, production build and extended Electron smoke.
- Blockers: Windows packaging and Stage 4 two-way synchronization remain pending.
- Next: Implement Windows packaging and baseline two-way synchronization.

## 2027-01-01T19:10:00+03:00 - GUI redesign: dark glass theme, tabs, zen top bar

- Actions: Redesigned the desktop interface on user request: dark glass theme derived from the terminal-chat palette, tabbed workspace (Locations, Snapshots, Compare & sync) replacing the single vertical flow, and a zen-style auto-hiding top bar revealed by pointer at the top edge or Ctrl+Shift+B.
- Changes: `desktop/src/renderer/`, `desktop/tests/smoke.cjs`, `docs/modules/desktop.md`, `logs/desktop.md`.
- Decisions: Translucent surfaces with backdrop blur over a near-black base; one green accent; monospace for structural labels; zen bar overlays content (Zen-browser pattern) rather than shifting layout.
- Verification: Full runner passed: 38 backend tests, documentation validator, production build and Electron smoke with tab navigation.
- Blockers: None.
- Next: Iterate on the visual direction after user review.

## 2027-01-01T19:32:00+03:00 - Sunset theme, grouped snapshots, zen grip, app icon

- Actions: Completed the six UI fixes requested after the redesign: snapshot history sorted newest-first and grouped by location, sunset palette (peach-orange accent, pink/sky glows) with stronger glass translucency, generated synthwave-sunset app icon replacing the default Electron icon, hidden default menu, zen grip to reveal the top bar, and ASCII/terminal decorations.
- Changes: `desktop/src/renderer/`, `desktop/src/main/index.ts`, `tools/make_icon.py`, `desktop/build/`, `docs/modules/desktop.md`, `logs/`.
- Decisions: Orange primary with pink and sky-blue support per the user's sunset preference; glass depth via translucent surfaces over a gradient sky; stdlib-only icon generation.
- Verification: Full runner passed: 38 backend tests, documentation validator, production build and Electron smoke.
- Blockers: None.
- Next: User review of the visual direction; Windows packaging and Stage 4 two-way sync remain pending.

## 2027-01-01T19:36:00+03:00 - Frameless window with custom folding title bar

- Actions: Removed the official Windows title bar and moved chrome into the app: `frame: false`, custom minimize/maximize/close buttons, drag-anywhere top bar, double-click to maximize, live maximize-state sync pushed over IPC. The bar keeps zen auto-hide so it folds while no cursor hovers the top edge.
- Changes: `desktop/src/shared/contracts.ts`, `desktop/src/main/index.ts`, `desktop/src/preload/index.ts`, `desktop/src/renderer/main.tsx`, `desktop/src/renderer/styles.css`, `docs/modules/desktop.md`, `logs/`.
- Decisions: Reuse the existing top bar as the title bar instead of a second chrome layer; controls are no-drag buttons inside a drag region; maximize state arrives via a `window:state` IPC event plus an initial invoke on subscription.
- Verification: Full runner passed: 38 backend tests, documentation validator, production build and Electron smoke.
- Blockers: None.
- Next: User review of the frameless chrome; Windows packaging and Stage 4 two-way sync remain pending.

## 2027-01-01T19:38:00+03:00 - Machine identity on location cards

- Actions: Location cards now show which machine a folder belongs to (new `Location.device_name`, resolved by joining the devices table in the catalog). Discussion started about native cross-machine sync; no implementation yet.
- Changes: `backend/src/sync_app/models/__init__.py`, `backend/src/sync_app/storage/catalog.py`, `desktop/src/renderer/SnapshotWorkspace.tsx`, `desktop/src/renderer/styles.css`, `desktop/src/shared/contracts.ts`, `logs/`.
- Decisions: Resolve device name at read time; single extra row per card.
- Verification: Full runner passed: 38 backend tests, docs validator, production build and Electron smoke.
- Blockers: None.
- Next: Decide the cross-machine sync direction (network transport vs relay) in the backlog.

## 2027-01-01T19:57:00+03:00 - Export archive tab

- Actions: New Export tab archives a location folder to zip (stdlib) or rar (WinRAR Rar.exe) with everything/selected-entry scope, destination picker, progress, cancel and reveal; backend gained archive jobs, formats and entries endpoints.
- Changes: `backend/src/sync_app/api/archive_jobs.py`, `backend/src/sync_app/api/__init__.py`, `backend/tests/test_api.py`, `desktop/src/renderer/SnapshotWorkspace.tsx`, `desktop/src/renderer/styles.css`, `desktop/src/shared/contracts.ts`, `desktop/src/preload/index.ts`, `desktop/src/main/index.ts`, `docs/`, `logs/`.
- Decisions: Keep archives read-only exports outside registered folders; rar availability detected at runtime.
- Verification: Full runner passed: 39 backend tests, documentation validator, production build and Electron smoke.
- Blockers: None.
- Next: User review; packaging and Stage 4 two-way sync remain pending.

## 2027-01-01T19:59:00+03:00 - Export tab refinements

- Actions: Themed segmented scope/kind controls, extension+kind+path filters, chunked checklist, entries cap raised to 50000 so the truncation warning is a last resort.
- Changes: `desktop/src/renderer/SnapshotWorkspace.tsx`, `desktop/src/renderer/styles.css`, `backend/src/sync_app/api/__init__.py`, `logs/`.
- Decisions: Segmented buttons keep the theme square; cap raised so truncation is a last resort.
- Verification: full runner passed.
- Blockers: None.
- Next: User review.

## 2027-01-01T20:15:00+03:00 - Release pipeline

- Actions: PyInstaller frozen backend (backend/sync-app-backend.spec, frozen-entry.py), packaged spawn path in the Electron main process, electron-builder config (win nsis/portable, mac dmg/zip, linux AppImage/deb), GitHub Actions release workflow on v* tags, README rewrite with problem statement, screenshots and onboarding.
- Changes: `backend/sync-app-backend.spec`, `backend/frozen-entry.py`, `backend/pyproject.toml`, `desktop/src/main/index.ts`, `desktop/package.json`, `.github/workflows/release.yml`, `README.md`, `docs/screenshots/`, `desktop/tests/screenshots.cjs`, `.gitignore`.
- Decisions: Backend ships as a frozen PyInstaller exe under resources/backend so releases need no Python install; macOS builds stay unsigned until a certificate exists.
- Verification: Windows portable and dir builds launched with the frozen backend; markdownlint clean; full runner green.
- Blockers: None.
- Next: Tag v0.1.0 and watch the release workflow.

## 2027-01-01T20:25:00+03:00 - Release CI fixes

- Actions: Added homepage and repository metadata to desktop/package.json; upscaled build icon to 512x512 and rebuilt icon.ico.
- Changes: `desktop/package.json`, `desktop/build/icon.png`, `desktop/build/icon.ico`.
- Decisions: Keep the v0.1.0 tag name and recreate it on the fixed commit because the tag never produced a successful release.
- Verification: Local `electron-builder --win --publish never` built NSIS and portable targets; CI failures were missing homepage (Linux), null publish provider (Windows), 256px icon (macOS).
- Blockers: None.
- Next: Retag v0.1.0 and watch the workflow.

## 2027-01-01T20:48:00+03:00 - Linux release scope

- Actions: Reduced Linux release targets to the Ubuntu .deb only; removed AppImage from the workflow artifact patterns and the README.
- Changes: `desktop/package.json`, `.github/workflows/release.yml`, `README.md`.
- Decisions: User asked for Ubuntu-only Linux packaging; .deb is the Ubuntu package format.
- Verification: v0.1.0 release published; retag rebuild in progress.
- Blockers: None.
- Next: Remove the stale AppImage asset from the release after the rebuild.

## 2027-01-01T20:58:00+03:00 - Auto-update

- Actions: Added electron-updater with GitHub Releases feed; packaged builds check for updates on launch and every 4 hours, download in background and install on quit; CI uploads latest.yml and blockmap.
- Changes: `desktop/src/main/index.ts`, `desktop/package.json`, `.github/workflows/release.yml`.
- Decisions: Updates replace the installed NSIS app in place; portable builds skip updater logic (app.isPackaged guard only disables dev runs, portable has no updater support by design).
- Verification: typecheck, full runner and desktop smoke green.
- Blockers: None.
- Next: Retag v0.1.0 so the release carries the update feed.

## 2027-01-01T21:20:00+03:00 - Version footer + v0.1.2

- Actions: App version shown in the sidebar footer; version bumped to 0.1.2 for the release that carries it.
- Changes: `desktop/src/renderer/main.tsx`, `desktop/src/main/index.ts`, `desktop/package.json`, `backend/pyproject.toml`.
- Decisions: New patch release instead of re-tagging v0.1.1.
- Verification: Full runner green.
- Blockers: None.
- Next: Tag v0.1.2 and watch the release.

## 2027-01-01T21:44:00+03:00 - Light theme toggle

- Actions: Added a light theme with a sidebar footer toggle persisted in localStorage; fixed hardcoded dark gradient tail and modal background so light mode renders fully light; bumped version to 0.1.3.
- Changes: `desktop/src/renderer/styles.css`, `desktop/src/renderer/main.tsx`, `desktop/package.json`, `backend/pyproject.toml`.
- Decisions: Theme via `[data-theme="light"]` variable overrides; new `--bg-tail` and `--modal` variables replace hardcoded dark colors.
- Verification: Typecheck, full runner and desktop smoke green; light and dark themes verified visually in the running app.
- Blockers: None.
- Next: Tag v0.1.3 and watch the release.
