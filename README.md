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

The current application supports project and location registration. The core engine can also scan and hash local folders. Snapshot persistence, comparison and synchronization are subsequent milestones.

### Verify

From the project root:

```powershell
python tools/test_app.py
```

Use `python tools/test_app.py --backend-only` for the Python and documentation checks on a machine without a desktop runtime. Tests use isolated temporary folders and databases.
