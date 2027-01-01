import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { ArrowRightLeft, Folder, FolderOpen, Maximize, Minimize, Moon, Plus, RefreshCw, Square, Sun, Upload, X } from "lucide-react";
import type { Health, Location, LocationInput, Project, Role, SyncBridge } from "../shared/contracts";
import SnapshotWorkspace from "./SnapshotWorkspace";
import "./styles.css";

const WELCOME_ART = "  \\ | /\n -- O --\n  / | \\";

declare global {
  interface Window { sync: SyncBridge; }
}

const roles: Record<Role, string> = {
  working: "Working folder", backup: "Backup", team: "Team folder", other: "Other",
};

function App() {
  const [health, setHealth] = useState<Health>();
  const [projects, setProjects] = useState<Project[]>([]);
  const [selected, setSelected] = useState<string>();
  const [locations, setLocations] = useState<Location[]>([]);
  const [refreshVersion, setRefreshVersion] = useState(0);
  const [error, setError] = useState("");
  const [dialog, setDialog] = useState<"project" | "location">();
  const [name, setName] = useState("");
  const [root, setRoot] = useState("");
  const [role, setRole] = useState<Role>("working");
  const [busy, setBusy] = useState(false);
  const [zen, setZen] = useState(true);
  const [maximized, setMaximized] = useState(false);
  const [version, setVersion] = useState("");
  const [light, setLight] = useState(() => localStorage.getItem("sync-app-theme") === "light");

  useEffect(() => {
    document.documentElement.dataset.theme = light ? "light" : "dark";
    localStorage.setItem("sync-app-theme", light ? "light" : "dark");
  }, [light]);

  async function connect(preferredId?: string) {
    setError("");
    try {
      const current = await window.sync.health();
      const available = await window.sync.projects();
      setHealth(current);
      setProjects(available);
      setSelected((previous) => {
        const desired = preferredId ?? previous;
        return available.some((p) => p.id === desired) ? desired : available[0]?.id;
      });
      setRefreshVersion((previous) => previous + 1);
    } catch (cause) {
      setHealth(undefined);
      setError(String(cause));
    }
  }

  useEffect(() => { void connect(); }, []);
  useEffect(() => { window.sync.version().then(setVersion).catch(() => setVersion("")); }, []);
  useEffect(() => window.sync.onWindowState((state) => setMaximized(state.maximized)), []);
  useEffect(() => {
    let active = true;
    setLocations([]);
    if (selected) {
      window.sync.locations(selected).then((value) => {
        if (active) setLocations(value);
      }).catch((cause) => { if (active) setError(String(cause)); });
    }
    return () => { active = false; };
  }, [selected, refreshVersion]);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    const onMove = (event: MouseEvent) => {
      if (event.clientY <= 16) {
        setZen(false);
        clearTimeout(timer);
        timer = setTimeout(() => setZen(true), 2400);
      }
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.ctrlKey && event.shiftKey && event.key.toLowerCase() === "b") setZen(previous => !previous);
    };
    window.addEventListener("mousemove", onMove);
    window.addEventListener("keydown", onKey);
    return () => {
      clearTimeout(timer);
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("keydown", onKey);
    };
  }, []);

  function open(type: "project" | "location") {
    setName("");
    setRoot("");
    setRole("working");
    setError("");
    setDialog(type);
  }

  async function save(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      if (dialog === "project") {
        const project = await window.sync.createProject(name);
        setProjects((previous) => [...previous, project]);
        setSelected(project.id);
      } else if (selected) {
        const input: LocationInput = { name, root, role };
        const location = await window.sync.registerLocation(selected, input);
        setLocations((previous) => [...previous, location]);
      }
      setDialog(undefined);
    } catch (cause) {
      setError(String(cause));
    } finally {
      setBusy(false);
    }
  }

  const project = projects.find((item) => item.id === selected);
  const onlineCount = locations.filter((item) => item.availability === "available").length;

  async function browse() {
    try {
      const path = await window.sync.pickFolder();
      if (path) setRoot(path);
    } catch (cause) {
      setError(String(cause));
    }
  }

  async function importSnapshot() {
    setError("");
    try {
      const imported = await window.sync.importSnapshot();
      if (imported) await connect(imported.project_id);
    } catch (cause) {
      setError(String(cause));
    }
  }

  return (
    <div className="app">
      {zen && <button className="zen-grip" aria-label="Show workspace bar" onClick={() => setZen(false)} />}
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark"><ArrowRightLeft size={23} /></div>
          <span>Sync App</span>
        </div>
        <div className="sidebar-label">WORKSPACE</div>
        <div className="side-heading">
          Projects
          <button className="icon-btn" title="New project" aria-label="New project"
            onClick={() => open("project")} disabled={!health}>
            <Plus size={19} />
          </button>
        </div>
        <nav aria-label="Projects">
          {projects.map((item) => (
            <button key={item.id} className={selected === item.id ? "nav-item active" : "nav-item"}
              onClick={() => setSelected(item.id)}>
              <Folder size={17} />
              <span>{item.name}</span>
            </button>
          ))}
          {!projects.length && <p className="nav-empty">No projects yet</p>}
        </nav>
        <footer>
          <span className={health ? "status-dot connected" : "status-dot"} />
          {health ? health.device.name : "Engine offline"}
          <button className="icon-btn theme-toggle" title="Switch theme" aria-label="Switch theme"
            onClick={() => setLight((previous) => !previous)}>
            {light ? <Moon size={15} /> : <Sun size={15} />}
          </button>
          <span className="version">v{version}</span>
        </footer>
      </aside>

      <main>
        <header className={"topbar" + (zen ? " hidden" : "")}
          onDoubleClick={() => void window.sync.windowControl("toggle-maximize")}>
          <span>Workspace <span className="crumb">/</span> {project?.name ?? "Projects"}</span>
          <div className="topbar-actions">
            <button className="subtle" onClick={() => void importSnapshot()} disabled={!health}>
              <Upload size={15} /> Import snapshot
            </button>
            <button className="subtle" onClick={() => void connect()}>
              <RefreshCw size={15} /> Refresh
            </button>
            <div className="window-controls">
              <button className="win-btn" aria-label="Minimize window" title="Minimize"
                onClick={() => void window.sync.windowControl("minimize")}>
                <Minimize size={15} />
              </button>
              <button className="win-btn" aria-label={maximized ? "Restore window" : "Maximize window"}
                title={maximized ? "Restore" : "Maximize"}
                onClick={() => void window.sync.windowControl("toggle-maximize")}>
                {maximized ? <Square size={13} /> : <Maximize size={14} />}
              </button>
              <button className="win-btn close" aria-label="Close window" title="Close"
                onClick={() => void window.sync.windowControl("close")}>
                <X size={16} />
              </button>
            </div>
          </div>
        </header>
        <section className="content">
          <div className="heading">
            <div>
              <h1>{project?.name ?? "Your projects"}</h1>
              <p>{project ? "Manage the folders associated with this project." :
                "Create a project to organize your working folders and backups."}</p>
            </div>
            <button className="primary" onClick={() => open(project ? "location" : "project")} disabled={!health}>
              <Plus size={17} /> {project ? "Add location" : "New project"}
            </button>
          </div>
          {error && !dialog && <div role="alert" className="error">{error}</div>}
          {project ? (
            <>
              <div className="metrics">
                <article><span>Registered locations</span><strong>{locations.length}</strong></article>
                <article><span>Available now</span><strong>{onlineCount}</strong></article>
                <article><span>Unavailable</span><strong>{locations.length - onlineCount}</strong></article>
              </div>
              <SnapshotWorkspace key={project.id} projectId={project.id} locations={locations}
                refreshVersion={refreshVersion} connected={!!health} addLocation={() => open("location")} />
            </>
          ) : (
            <div className="empty welcome">
              <div className="welcome-icon"><FolderOpen size={36} /></div>
              <pre className="ascii-art" aria-hidden="true">{WELCOME_ART}</pre>
              <h2>Start with a project</h2>
              <p>Group all copies of a folder together, wherever they are stored.</p>
              <button className="primary" onClick={() => open("project")} disabled={!health}>
                <Plus size={17} /> Create project
              </button>
            </div>
          )}
        </section>
      </main>

      {dialog && (
        <div className="overlay">
          <form className="modal" onSubmit={save} role="dialog" aria-modal="true"
            aria-labelledby="modal-heading">
            <div className="modal-header">
              <h2 id="modal-heading">{dialog === "project" ? "New project" : "Add location"}</h2>
              <button type="button" className="icon-btn" aria-label="Close dialog"
                disabled={busy} onClick={() => setDialog(undefined)}>
                <X size={20} />
              </button>
            </div>
            <label>
              Name
              <input value={name} onChange={(event) => setName(event.target.value)} required autoFocus
                placeholder={dialog === "project" ? "Project name" : "Working copy"} />
            </label>
            {dialog === "location" && (
              <>
                <label>
                  Folder
                  <div className="path-field">
                    <input value={root} onChange={(event) => setRoot(event.target.value)} required
                      placeholder="Select or enter a folder path" />
                    <button className="subtle" type="button" onClick={() => void browse()}>Browse</button>
                  </div>
                </label>
                <label>
                  Role
                  <select value={role} onChange={(event) => setRole(event.target.value as Role)}>
                    {Object.entries(roles).map(([value, label]) => (
                      <option key={value} value={value}>{label}</option>
                    ))}
                  </select>
                </label>
              </>
            )}
            {error && <div role="alert" className="error">{error}</div>}
            <div className="modal-footer">
              <button type="button" className="subtle" onClick={() => setDialog(undefined)} disabled={busy}>
                Cancel
              </button>
              <button type="submit" className="primary" disabled={busy}>{busy ? "Saving…" : "Save"}</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
