# Desktop application work log

Specification: [module contract](../docs/modules/desktop.md).

## 2026-12-22T13:03:18+03:00 - Project scaffold

- Actions: established module ownership and initial milestone.
- Changes: `docs/modules/desktop.md`, `logs/desktop.md`.
- Decisions: Owns Electron lifecycle, preload IPC, React renderer, project browser, comparison views, plan review and operation progress. Manages the local Python process.
- Verification: documentation structure check is recorded in the project log.
- Blockers: implementation has not started.
- Next: Bootstrap and show a health status from the Python service through the restricted bridge.

## 2026-12-22T13:24:25+03:00 - Electron and React workspace

- Actions: Implemented Electron child process and restricted preload, project sidebar, project/location registration and native folder picker, availability summary and refresh.
- Changes: `desktop/package.json`, `desktop/package-lock.json`, `desktop/src/`, `desktop/tests/`, `desktop/tsconfig.*.json`, `desktop/vite.config.ts`.
- Decisions: Use React and TypeScript with custom CSS and Lucide icons for the first interface. The API token remains in the privileged main process. Windows metadata lives in Electron userData.
- Verification: TypeScript and Vite production build passed. Hidden Electron smoke passed against the actual Python service, IPC and renderer. Runtime archive checksum matched its package; extracted it locally after the npm postinstall left incomplete files.
- Blockers: Snapshot capture, compare views and operation progress are pending. Electron runtime test requires a desktop-capable environment.
- Next: Add snapshot capture actions and comparison table once APIs are ready.

## 2026-12-22T13:47:15+03:00 - End-to-end form testing

- Actions: Extended the hidden smoke test to create a project through the renderer, register two same-drive locations, and verify duplicate rejection in the actual dialog.
- Changes: `desktop/tests/smoke.cjs`, `tools/test_app.py`, `README.md`.
- Decisions: Exercise the actual UI, preload bridge and Python process with a disposable database and folder fixtures.
- Verification: Full test runner passed, including TypeScript/Vite build and Electron end-to-end forms.
- Blockers: Snapshot capture, comparison and sync UI remain pending.
- Next: Add end-to-end snapshot capture and compare tests alongside those features.

## 2026-12-22T14:06:50+03:00 - Snapshot history and side-by-side comparison

- Actions: Added Scan controls, progress and cancellation, immutable history, compare selectors, search/filter, paginated difference table, and native JSON import/export dialogs.
- Changes: `desktop/src/main/index.ts`, `desktop/src/preload/index.ts`, `desktop/src/shared/contracts.ts`, `desktop/src/renderer/SnapshotWorkspace.tsx`, `desktop/tests/smoke.cjs`.
- Decisions: Keep the existing project workspace layout. Show remote locations as unavailable for capture, incomplete snapshots and unknown differences explicitly, and separate comparison from later filesystem operations.
- Verification: TypeScript/Vite build and real Electron smoke passed, creating working and backup locations, scanning and comparing changed/new files.
- Blockers: Native dialogs were implemented; actual manifest contents and cross-device import are covered by backend tests. Very large result sets and provider-specific folders have not been benchmarked.
- Next: Add synchronization plan preview, explicit file selection and transfer progress after the core planner is implemented.

## 2026-12-22T14:52:04+03:00 - Selectable synchronization and reviewed transfer results

- Actions: Added copy direction, per-difference checkboxes, preview update and selected-copy workflows, plan review, execution, cancellation, retry, history and destination rescanning.
- Changes: `desktop/src/renderer/SyncPlanPanel.tsx`, `desktop/src/renderer/SnapshotWorkspace.tsx`, `desktop/src/shared/contracts.ts`, `desktop/src/main/index.ts`, `desktop/src/preload/index.ts`, `desktop/tests/smoke.cjs`.
- Decisions: Show source and destination explicitly, display replacement count before approval, and clear stale previews when comparison inputs change. Keep the existing comparison and project layout.
- Verification: Production build and real hidden Electron smoke passed, creating a manual plan, executing update, preserving a destination-only file and verifying a new destination snapshot.
- Blockers: Mirror and two-way controls, recoverable backup UI and detailed per-attempt history are pending.
- Next: Add advanced synchronization modes after their backend contracts and safety tests are ready.

## 2026-12-22T15:02:46+03:00 - Mirror preview and version recovery UI

- Actions: Added versioned backup and mirror preview/execute options, explicit remove rows and count, protected copy notices, saved version listing and native Restore as dialog.
- Changes: `desktop/src/main/index.ts`, `desktop/src/preload/index.ts`, `desktop/src/renderer/SyncPlanPanel.tsx`, `desktop/src/renderer/styles.css`, `desktop/tests/smoke.cjs`.
- Decisions: Retain the existing update/manual workflow. Make mirror operation review and recovery visibly distinct and restore saved bytes to a new filename.
- Verification: TypeScript/Vite build and actual Electron smoke passed, performing versioned update, mirror removal, and verified restore through the IPC path with an isolated Save dialog destination.
- Blockers: Two-way conflict UI, archive retention management and live storage-provider checks remain pending.
- Next: Build baseline status and per-conflict selection UI after backend support.

## 2027-01-01T18:57:00+03:00 - Packaging-aware backend path and extended smoke coverage

- Actions: Resolve the backend directory from the development layout or `resources/backend` when packaged, extend the Electron smoke test with manifest export/import round-trip and scan cancellation, and clear `ELECTRON_RUN_AS_NODE` for the spawned Electron process.
- Changes: `desktop/src/main/index.ts`, `desktop/tests/run-smoke.cjs`, `desktop/tests/smoke.cjs`.
- Decisions: Packaged builds must ship the backend under `resources/backend`; the development layout wins when `backend/src` or its venv exists. The runner removes `ELECTRON_RUN_AS_NODE` so Electron starts as a GUI process in environments that set it.
- Verification: Full runner passed: 38 backend tests, documentation validator, production build and Electron smoke covering selective copy, update, versioned backup, mirror, restoration, export/import and cancellation.
- Blockers: Windows packaging itself remains pending (backlog Stage 4).
- Next: Implement Windows packaging against the `resources/backend` layout.

## 2027-01-01T19:10:00+03:00 - GUI redesign: dark glass theme, workflow tabs, zen top bar

- Actions: Rebuilt the renderer as a dark glass interface with a monospace accent layer, split the project workspace into Locations, Snapshots and Compare & sync tabs, and made the top bar auto-hide until the pointer reaches the top edge. Updated the smoke test to click the Compare & sync tab before the comparison flow.
- Changes: `desktop/src/renderer/styles.css`, `desktop/src/renderer/main.tsx`, `desktop/src/renderer/SnapshotWorkspace.tsx`, `desktop/tests/smoke.cjs`, `docs/modules/desktop.md`.
- Decisions: Palette taken from the terminal-chat dark reference (near-black base, translucent charcoal glass, soft borders, single green accent). Tabs replace the long vertical flow; the zen bar overlays content instead of pushing it (Zen-browser pattern), toggle Ctrl+Shift+B. Monospace reserved for labels, badges, table headers and section-title markers.
- Verification: Full runner passed: 38 backend tests, documentation validator, production build and Electron smoke including the new tab click, export/import and cancellation.
- Blockers: None.
- Next: Collect user feedback on the visual direction.

## 2027-01-01T19:32:00+03:00 - Sunset palette, deeper glass, zen grip, grouped snapshots

- Actions: Reworked the renderer theme into a sunset palette (twilight plum base, peach-orange accent, pink and sky-blue glows) with more translucent, blurred surfaces; sorted the snapshot history newest-first and grouped it by location with group headers; added a zen-mode grip button to reveal the top bar; generated and applied a synthwave-sunset window icon (`tools/make_icon.py` â†’ `desktop/build/icon.png` and `icon.ico`); hid the default application menu; added ASCII decorations to the welcome and empty-snapshot states.
- Changes: `desktop/src/renderer/styles.css`, `desktop/src/renderer/main.tsx`, `desktop/src/renderer/SnapshotWorkspace.tsx`, `desktop/src/main/index.ts`, `tools/make_icon.py`, `desktop/build/`.
- Decisions: Orange is the primary accent with pink/sky as supporting glows per the user's sunset preference; glass depth comes from lower surface opacity plus backdrop blur over a gradient sky background; the zen grip is a small fixed glass handle at the top edge; the icon is generated with the Python stdlib only to avoid new dependencies.
- Verification: Full runner passed: 38 backend tests, documentation validator, TypeScript/Vite production build and Electron smoke covering selective copy, update, versioned backup, mirror, restoration, export/import and cancellation.
- Blockers: None.
- Next: User review of the sunset visual direction; Windows packaging remains pending.

## 2027-01-01T19:36:00+03:00 - Frameless window with custom folding title bar

- Actions: Removed the official Windows title bar (`frame: false`) and built a custom one inside the existing top bar: minimize, maximize/restore and close buttons, drag-anywhere region, double-click to maximize, and the maximize/restore icon following the live window state pushed from the main process. The bar keeps its zen auto-hide, so it folds away while no cursor hovers the top edge.
- Changes: `desktop/src/shared/contracts.ts`, `desktop/src/main/index.ts`, `desktop/src/preload/index.ts`, `desktop/src/renderer/main.tsx`, `desktop/src/renderer/styles.css`, `docs/modules/desktop.md`.
- Decisions: Reuse the top bar as the title bar instead of adding a second chrome layer; window controls are regular buttons with `-webkit-app-region: no-drag` inside a drag region; state sync uses a `window:state` IPC event sent on maximize/unmaximize plus an initial `window:state` invoke on subscription.
- Verification: Full runner passed: 38 backend tests, documentation validator, TypeScript/Vite production build and Electron smoke covering selective copy, update, versioned backup, mirror, restoration, export/import and cancellation.
- Blockers: None.
- Next: User review of the frameless chrome; Windows packaging remains pending.

## 2027-01-01T19:38:00+03:00 - Machine line on location cards

- Actions: Added a machine row (Monitor icon + device name, sky-blue monospace) to each location card between the path and the last-snapshot line, using the new `Location.device_name`.
- Changes: `desktop/src/renderer/SnapshotWorkspace.tsx`, `desktop/src/renderer/styles.css`, `desktop/src/shared/contracts.ts`.
- Decisions: One extra row per card instead of a badge, per the user's request; imported locations from other machines will show their originating device name.
- Verification: Full runner passed: 38 backend tests, docs validator, production build and Electron smoke.
- Blockers: None.
- Next: Native cross-machine sync remains a backlog discussion (see LOG.md).

## 2027-01-01T19:40:00+03:00 - Sync-arrows glass icon

- Actions: Replaced the synthwave-sunset icon with four curved sync arrows (alternating pink and orange) circling on a translucent glass rounded rectangle, per the user's request.
- Changes: `tools/make_icon.py`, `desktop/build/icon.png`, `desktop/build/icon.ico`.
- Decisions: Keep stdlib-only generation; render at 2x supersample with distance-field antialiasing; transparent outside the rounded panel so the glass reads on dark taskbars.
- Verification: Generator runs clean; icon visually checked; full runner passed.
- Blockers: None.
- Next: None.

## 2027-01-01T19:41:00+03:00 - Warm palette pass: blue out of the base tones

- Actions: Removed the blue/violet cast from the theme per user feedback (eye strain on long sessions): warm charcoal base `#191214`/`#120d0f`, warm surfaces and text/muted/faint neutrals, `--sky` replaced by warm sand `#f0b489` (machine line and `--info`), background radials de-blued with a warmer bottom stop, window backgroundColor warmed to match.
- Changes: `desktop/src/renderer/styles.css`, `desktop/src/main/index.ts`.
- Decisions: Peach stays the primary accent; pink kept as a secondary glow; no cool hues remain in base tones, glows and info color.
- Verification: Full runner passed: 38 backend tests, docs validator, production build and Electron smoke.
- Blockers: None.
- Next: Further GUI design iteration on user review.

## 2027-01-01T19:45:00+03:00 - Terminal-like direction: mono type, square corners

- Actions: Moved the GUI toward a terminal aesthetic per user request: JetBrains Mono first in the type stack and monospace as the global UI font, every border radius zeroed (status dots keep their circle), dashed rules under section titles, `$` prompt prefix on the top bar label, alongside the existing `//` section markers and ASCII art states.
- Changes: `desktop/src/renderer/styles.css`.
- Decisions: Warm palette stays; terminal cues come from type, zero radii and ASCII markers rather than new colors; user confirmed remote-drive folders cover their sync need, so cross-machine work stays out of scope.
- Verification: Full runner passed: 38 backend tests, docs validator, production build and Electron smoke.
- Blockers: None.
- Next: User review of the terminal direction.

## 2027-01-01T19:56:00+03:00 - Export tab

- Actions: Added an Export tab that zips or rars a location folder (everything or selected entries from a filterable checklist) into a user-chosen destination, with job progress polling, cancel and an Open folder button.
- Changes: `desktop/src/renderer/SnapshotWorkspace.tsx`, `desktop/src/renderer/styles.css`, `desktop/src/shared/contracts.ts`, `desktop/src/preload/index.ts`, `desktop/src/main/index.ts`.
- Decisions: Formats come from GET /archive-formats; the preload unwraps the formats envelope; reveal uses shell.openPath.
- Verification: Production build and Electron smoke passed; fixed a render crash caused by the un-unwrapped formats response.
- Blockers: None.
- Next: User review of the Export tab.

## 2027-01-01T19:58:00+03:00 - Export filters and theme

- Actions: Export scope and entry-kind controls are now square segmented buttons matching the app theme; entry checklist gained kind (all/folders/files), extension and path filters plus chunked rendering with Show more; backend entries cap raised to 50000.
- Changes: `desktop/src/renderer/SnapshotWorkspace.tsx`, `desktop/src/renderer/styles.css`, `backend/src/sync_app/api/__init__.py`.
- Decisions: Native round radios replaced by segmented buttons; entries cap raised to 50000.
- Verification: full runner passed.
- Blockers: None.
- Next: None.

## 2027-01-01T20:08:00+03:00 - README screenshots script

- Actions: Added `desktop/tests/screenshots.cjs`, a dual-mode (Node driver / Electron harness) script that seeds a sample project ("Website assets") with two temp folders through the real UI modals, scans both, and captures `docs/screenshots/00-welcome.png`, `01-locations.png`, `02-snapshots.png`, `03-compare.png`, `04-export.png` at 1400x900.
- Changes: `desktop/tests/screenshots.cjs`, `docs/screenshots/*.png` (5 files).
- Decisions: Drive the real UI instead of seeding SQLite directly (same readiness wait pattern as the smoke test); click the zen grip so the workspace bar shows in every shot; scroll `.comparison-result` into view so the diff table fits the frame.
- Verification: All five PNGs are 270-364 KB and visually reviewed; script exits 0 and removes its temp dirs.
- Blockers: None.
- Next: Embed the screenshots in the README.

## 2027-01-01T21:20:00+03:00 - Version in sidebar footer

- Actions: Sidebar footer now shows the app version at the right edge via a new `app:version` IPC handler and `SyncBridge.version()`.
- Changes: `desktop/src/main/index.ts`, `desktop/src/preload/index.ts`, `desktop/src/shared/contracts.ts`, `desktop/src/renderer/main.tsx`, `desktop/src/renderer/styles.css`.
- Decisions: Version read from `app.getVersion()` so packaged and dev builds show their real version.
- Verification: Full runner green; release bumped to 0.1.2.
- Blockers: None.
- Next: Tag v0.1.2.

## 2027-01-01T21:44:00+03:00 - Light theme toggle

- Actions: Sidebar footer toggle switches between dark and light themes, persisted via localStorage key `sync-app-theme` and applied as `data-theme` on the document root.
- Changes: `desktop/src/renderer/styles.css` (`[data-theme="light"]` overrides, `--bg-tail`, `--modal`), `desktop/src/renderer/main.tsx` (toggle button and state).
- Decisions: Hardcoded dark gradient tail and modal backdrop replaced with theme variables so light mode is fully light.
- Verification: Both themes verified visually in the dev app via screenshots.
- Blockers: None.
- Next: Tag v0.1.3.
