# Sync App

A desktop application for comparing snapshots and synchronizing folders across multiple PCs, local working folders, backup drives, network locations and cloud-client directories.

## Documentation

- [Product requirements](docs/product.md)
- [Architecture and technical decisions](docs/architecture.md)
- [Module specifications and individual development logs](docs/modules.md)
- [Implementation backlog](backlog/README.md)
- [Project work history](LOG.md)
- [Agent instructions](AGENTS.md)

## Development

The application uses Python, FastAPI, SQLite, Electron, React and TypeScript. The implementation sequence and acceptance criteria are in the backlog.

### Start the desktop app

From the project directory, with dependencies already installed:

```powershell
npm --prefix desktop start
```

For a fresh checkout, install Python 3.13 or newer, uv, Node.js 22 or newer and npm, then run:

```powershell
uv sync --project backend
Set-Location desktop
npm ci
npm start
```

Electron starts the Python API on an authenticated loopback connection and stores metadata in its local application data directory. Create a project and register folders using the location form or native folder picker.

### Compare folders

1. Select a project and register your working folder and backup or team folder.
2. Click **Scan** beside each available location. The application hashes files and saves an immutable snapshot in SQLite.
3. Use **Compare snapshots** to choose any two saved snapshots and click **Compare**.
4. Review the side-by-side file paths, change categories and search/filter controls. An incomplete snapshot indicates that some observations could not be collected.

### Transfer snapshots between computers

Export a saved snapshot using its download button and save the JSON manifest to a shared folder or transfer it manually. On another PC, select **Import snapshot** in the top bar. The application imports the original project and location identities. Register the local working folder within that imported project, scan it and compare with the imported snapshot.

The manifest contains relative paths, file metadata and content hashes.

### Synchronize folders

1. Compare snapshots of two registered locations that are accessible on the same computer.
2. Select the **Copy direction** in the synchronization panel.
3. Use **Preview update** to include all eligible new and modified entries, or check individual entries in the comparison table and use **Preview selected**.
4. Review the proposed folder creations, copies and destination replacements. Click **Execute copy plan** to approve them.
5. Review the persisted results and use **Scan destination** to save its updated state. Select the new snapshot for another comparison.

Update and manual synchronization preserve destination-only files. A suggested move copies to the source name and preserves the previous destination name. If a reviewed source or destination changes before transfer, its operation fails and the result explains why. Retry unfinished operations or create a fresh plan from new snapshots.

### Mirror and versioned backup

- **Preview versioned backup** performs the update workflow while saving previous destination file contents before replacement.
- **Preview mirror** reviews the copies, replacements and destination-only removals needed to match the source. It requires two complete snapshots. Unresolved file/folder type conflicts or case-only path conflicts must be resolved before mirroring.
- **Saved file versions** lists archived contents with location, original relative path, timestamp and size. Click **Restore as…** to save an intact copy under a new filename.

Mirror and versioned backups keep archived bytes and metadata locally, beside the application SQLite database in its version archive directory. Mirror removes only explicitly listed files and empty folders after checking current source absence and destination contents. If an earlier mirror operation fails, later removals are blocked. Existing file versions are verified before restoration. The archive has no automatic retention policy yet and is independent of the cloud client's upload state.

Two-way synchronization and baseline conflict resolution remain subsequent milestones.

### Verify

From the project root:

```powershell
python tools/test_app.py
```

Use `python tools/test_app.py --backend-only` for the Python and documentation checks on a machine without a desktop runtime. Tests use isolated temporary folders and databases.
