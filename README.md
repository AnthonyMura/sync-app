# Sync App

Local-first desktop app for comparing and synchronizing project folders across multiple PCs, local working folders, backup drives, network shares and cloud-client directories.

## The problem it solves

Keeping one project folder honest across several machines (laptop, desktop, backup drive, cloud-client folder) usually forces a bad trade:

- **Cloud clients** upload everything blindly — no review, silent conflict resolution, and history you don't control.
- **One-way backup scripts** overwrite destinations without a plan and without versioning.

Sync App sits between the two:

- **Hashed snapshots** of every registered folder, stored immutably in a local SQLite database. Scanning and comparing never write to any destination.
- **Side-by-side comparison** of any two snapshots: new, modified and missing entries in both directions, with counts and filters.
- **Reviewed copy plans**: update, mirror and versioned backup are previewed as explicit operations before anything is written; a file that changed since review fails instead of overwriting.
- **Versioned backup** saves previous destination contents before replacement; individual files can be restored later.
- **Archive export** (zip / rar) of a whole folder or selected entries to a destination outside the ecosystem.
- **Snapshot manifests** transfer a folder's state between computers without sharing the folders themselves.

Everything stays local: metadata, hashes and file versions live beside the application database.

## Screenshots

| | |
| --- | --- |
| ![Welcome](docs/screenshots/00-welcome.png) | ![Locations](docs/screenshots/01-locations.png) |
| Welcome and project overview | Registered locations with availability and scan state |
| ![Snapshots](docs/screenshots/02-snapshots.png) | ![Compare](docs/screenshots/03-compare.png) |
| Immutable snapshots per location | Side-by-side comparison with change categories |
| ![Export](docs/screenshots/04-export.png) | |
| Archive export with entry-level selection | |

## Features

- Register local folders, network shares and cloud-client directories as locations.
- Scan locations into complete or incomplete snapshots (unreadable files are reported, not fatal).
- Compare any two snapshots; copy, mirror or versioned-backup from the comparison.
- Saved file versions with restore-as.
- Zip/rar archive export of folders or selected entries.
- Manifest export/import to move project state between machines.
- Terminal-styled UI with a frameless window and a dark/light theme toggle; Windows, macOS and Linux.

## Themes

The app ships with two themes: the dark terminal look is the default, and a light theme is available through the toggle in the sidebar footer (next to the version label). The choice is stored per machine in the app's local storage, so each computer keeps its own preference across restarts and updates.

## Install

Download from [GitHub Releases](https://github.com/AnthonyMura/sync-app/releases):

- **Windows**: NSIS installer or portable `.exe`.
- **macOS**: `.dmg` / `.zip`. Builds are not notarized yet — right-click the app and choose *Open* the first time.
- **Linux**: `.deb` (Ubuntu and Debian).

The application stores its database and file versions in the per-user application data directory; nothing else is touched.

## Run from source

Requires Python 3.13+, Node.js 22+ and [uv](https://docs.astral.sh/uv/):

```powershell
uv sync --project backend
npm ci --prefix desktop
npm --prefix desktop start
```

Package the desktop app for the current platform with `npm run dist:clean` followed by `npx electron-builder` from `desktop/` after building the frozen backend (`uv run --project backend --group packaging pyinstaller backend/sync-app-backend.spec --distpath desktop/resources/backend`). Artifact names carry the `package.json` version, so always clean before rebuilding after a version bump. Pushing a `v*` tag builds Windows, macOS and Linux artifacts and publishes them to GitHub Releases via the release workflow.

## Verify

```powershell
python tools/test_app.py
```

Backend tests, documentation checks, the desktop production build and the Electron smoke test run in one pass; `--backend-only` skips the desktop runtime.

## Documentation

- [Product requirements](docs/product.md)
- [Architecture and technical decisions](docs/architecture.md)
- [Module specifications and development logs](docs/modules.md)
- [Implementation backlog](backlog/README.md)
- [Project work history](LOG.md)

## License

MIT — see [LICENSE](LICENSE).
