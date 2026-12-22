import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { ArrowRightLeft, Cloud, Folder, FolderOpen, HardDrive, Plus, RefreshCw, X } from "lucide-react";
import type { Health, Location, LocationInput, Project, Role, SyncBridge } from "../shared/contracts";
import "./styles.css";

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

  async function connect() {
    setError("");
    try {
      const current = await window.sync.health();
      const available = await window.sync.projects();
      setHealth(current);
      setProjects(available);
      setSelected((previous) => available.some((p) => p.id === previous) ? previous : available[0]?.id);
      setRefreshVersion((previous) => previous + 1);
    } catch (cause) {
      setHealth(undefined);
      setError(String(cause));
    }
  }

  useEffect(() => { void connect(); }, []);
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

  return (
    <div className="app">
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
        </footer>
      </aside>

      <main>
        <header className="topbar">
          <span>Workspace <span className="crumb">/</span> {project?.name ?? "Projects"}</span>
          <button className="subtle" onClick={() => void connect()}>
            <RefreshCw size={15} /> Refresh
          </button>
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
              <div className="section-title">
                <h2>Locations</h2>
                <span>{locations.length} folders</span>
              </div>
              {locations.length ? (
                <div className="location-list">
                  {locations.map((item) => (
                    <article className="location" key={item.id}>
                      <div className="location-icon">
                        {item.role === "team" ? <Cloud size={22} /> : <HardDrive size={22} />}
                      </div>
                      <div className="location-main">
                        <h3>{item.name}</h3>
                        <span title={item.root}>{item.root}</span>
                      </div>
                      <span className="role">{roles[item.role]}</span>
                      <span className={"availability " + item.availability}>
                        <span />{item.availability}
                      </span>
                    </article>
                  ))}
                </div>
              ) : (
                <div className="empty">
                  <FolderOpen size={42} />
                  <h3>No locations registered</h3>
                  <p>Add a working folder, local backup or cloud-client directory.</p>
                  <button className="primary" onClick={() => open("location")} disabled={!health}>
                    <Plus size={17} /> Add location
                  </button>
                </div>
              )}
            </>
          ) : (
            <div className="empty welcome">
              <div className="welcome-icon"><FolderOpen size={36} /></div>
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
