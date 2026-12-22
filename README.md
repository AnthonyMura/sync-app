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

For a fresh checkout, install Python 3.13, uv, Node.js 22 or newer and npm, then run:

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

The manifest contains relative paths, file metadata and content hashes. The application will support file transfer and synchronization in the next implementation stage.

### Verify

From the project root:

```powershell
python tools/test_app.py
```

Use `python tools/test_app.py --backend-only` for the Python and documentation checks on a machine without a desktop runtime. Tests use isolated temporary folders and databases.
