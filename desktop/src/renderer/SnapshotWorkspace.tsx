import { useEffect, useMemo, useState } from "react";
import { ArrowRightLeft, Cloud, Download, File, Folder, FolderOpen, HardDrive, Monitor, ScanLine, X } from "lucide-react";
import type {
  ArchiveFormat, ArchiveJob, Comparison, DifferenceStatus, FileObservation, Location,
  LocationEntry, ScanJob, SnapshotSummary,
} from "../shared/contracts";
import SyncPlanPanel, { copyablePath, type Direction } from "./SyncPlanPanel";

const roles = { working: "Working folder", backup: "Backup", team: "Team folder", other: "Other" };
const labels: Record<DifferenceStatus, string> = {
  left_only: "Left only", right_only: "Right only", modified: "Modified",
  unchanged: "Unchanged", moved: "Moved", unknown: "Unknown",
};
const pageSize = 100;
const isActive = (job: ScanJob) => ["queued", "running", "saving"].includes(job.status);
const SNAPSHOT_ART = "  ┌─────┐\n  │ ░░░ │\n  └─────┘";

function when(snapshot: SnapshotSummary) {
  return new Date(snapshot.created_at).toLocaleString();
}

function size(entry: FileObservation | null) {
  if (!entry || entry.kind !== "file" || entry.size === null) return "";
  if (entry.size < 1024) return `${entry.size} B`;
  if (entry.size < 1024 ** 2) return `${(entry.size / 1024).toFixed(1)} KB`;
  return `${(entry.size / 1024 ** 2).toFixed(1)} MB`;
}

interface Props {
  projectId: string;
  locations: Location[];
  refreshVersion: number;
  connected: boolean;
  addLocation(): void;
}

export default function SnapshotWorkspace({ projectId, locations, refreshVersion, connected, addLocation }: Props) {
  const [snapshots, setSnapshots] = useState<SnapshotSummary[]>([]);
  const [jobs, setJobs] = useState<ScanJob[]>([]);
  const [starting, setStarting] = useState<string[]>([]);
  const [selection, setSelection] = useState({ leftId: "", rightId: "" });
  const { leftId, rightId } = selection;
  const [comparison, setComparison] = useState<Comparison>();
  const [comparing, setComparing] = useState(false);
  const [filter, setFilter] = useState<DifferenceStatus | "all" | "changes">("changes");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(0);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [showHistory, setShowHistory] = useState(false);
  const [direction, setDirection] = useState<Direction>("left_to_right");
  const [selectedPaths, setSelectedPaths] = useState<string[]>([]);
  const [syncRunning, setSyncRunning] = useState(false);
  const [tab, setTab] = useState<"locations" | "snapshots" | "compare" | "export">("locations");

  function locationName(id: string) {
    return locations.find(location => location.id === id)?.name ?? "Unknown location";
  }

  function applySnapshots(items: SnapshotSummary[]) {
    setSnapshots(items);
    setSelection(previous => {
      const left = items.find(item => item.id === previous.leftId) ?? items[0];
      const right = items.find(item => item.id === previous.rightId && item.id !== left?.id) ??
        items.find(item => item.location_id !== left?.location_id) ??
        items.find(item => item.id !== left?.id);
      return { leftId: left?.id ?? "", rightId: right?.id ?? "" };
    });
  }

  useEffect(() => {
    let active = true;
    Promise.all([window.sync.snapshots(projectId), window.sync.activeScanJobs(projectId)])
      .then(([items, activeJobs]) => {
        if (active) {
          applySnapshots(items);
          setJobs(previous => [...activeJobs, ...previous.filter(job =>
            !activeJobs.some(item => item.id === job.id) && isActive(job))]);
        }
      })
      .catch(cause => { if (active) setError(String(cause)); });
    return () => { active = false; };
  }, [projectId, refreshVersion]);

  const activeIds = jobs.filter(isActive).map(job => job.id).sort().join(",");
  useEffect(() => {
    if (!activeIds) return;
    let active = true;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const updates = await Promise.all(activeIds.split(",").map(id => window.sync.scanJob(id)));
        if (!active) return;
        const completed = updates.filter(job => !isActive(job));
        if (completed.length) {
          const items = await window.sync.snapshots(projectId);
          if (!active) return;
          applySnapshots(items);
          for (const job of completed) {
            if (job.status === "failed") setError(job.error ?? "Scan failed");
            else if (job.status === "cancelled") setNotice("Scan cancelled.");
            else if (job.snapshot) setNotice(job.snapshot.complete ?
              "Snapshot saved." : "Incomplete snapshot saved. Review unknown entries before using it.");
          }
        }
        setJobs(previous => previous.map(job => updates.find(item => item.id === job.id) ?? job));
      } catch (cause) {
        if (active) setError(String(cause));
      }
      if (active) timer = setTimeout(poll, 700);
    }
    timer = setTimeout(poll, 250);
    return () => { active = false; clearTimeout(timer); };
  }, [activeIds, projectId]);

  async function capture(location: Location) {
    setStarting(previous => [...previous, location.id]);
    setError("");
    setNotice("");
    try {
      const job = await window.sync.startScan(projectId, location.id);
      setJobs(previous => [...previous.filter(item => item.location_id !== location.id), job]);
    } catch (cause) {
      setError(String(cause));
    } finally {
      setStarting(previous => previous.filter(id => id !== location.id));
    }
  }

  async function cancel(job: ScanJob) {
    try { await window.sync.cancelScan(job.id); }
    catch (cause) { setError(String(cause)); }
  }

  async function exportSnapshot(snapshot: SnapshotSummary) {
    setError("");
    try {
      if (await window.sync.exportSnapshot(projectId, snapshot.id)) setNotice("Snapshot manifest exported.");
    } catch (cause) { setError(String(cause)); }
  }

  async function compare() {
    setComparing(true);
    setComparison(undefined);
    setSelectedPaths([]);
    setError("");
    try {
      setComparison(await window.sync.compare(projectId, leftId, rightId));
      setPage(0);
      setFilter("changes");
    } catch (cause) { setError(String(cause)); }
    finally { setComparing(false); }
  }

  const counts = useMemo(() => {
    const result = Object.fromEntries(Object.keys(labels).map(key => [key, 0])) as Record<DifferenceStatus, number>;
    comparison?.differences.forEach(item => result[item.status]++);
    return result;
  }, [comparison]);
  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase();
    return comparison?.differences.filter(item =>
      (filter === "all" || (filter === "changes" ? item.status !== "unchanged" : item.status === filter)) &&
      (!query || [item.left?.path, item.right?.path].some(path => path?.toLowerCase().includes(query)))) ?? [];
  }, [comparison, filter, search]);
  const pages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const selectedPage = Math.min(page, pages - 1);
  const latest = new Map<string, SnapshotSummary>();
  snapshots.forEach(snapshot => { if (!latest.has(snapshot.location_id)) latest.set(snapshot.location_id, snapshot); });
  const activityCount = jobs.filter(isActive).length + starting.length;
  const eligible = useMemo(() => comparison ? comparison.differences
    .map(item => copyablePath(comparison, item, direction)).filter((path): path is string => path !== undefined) : [],
  [comparison, direction]);

  function changeDirection(value: Direction) {
    setDirection(value);
    setSelectedPaths([]);
  }

  function togglePath(path: string) {
    setSelectedPaths(previous => previous.includes(path) ? previous.filter(item => item !== path) : [...previous, path]);
  }

  function snapshotOptions(exclude: string) {
    return snapshots.map(item => (
      <option key={item.id} value={item.id} disabled={item.id === exclude}>
        {locationName(item.location_id)} · {when(item)} · {item.entry_count} entries{item.complete ? "" : " · incomplete"}
      </option>
    ));
  }

  return (
    <div className="snapshot-workspace">
      {error && <div role="alert" className="error">{error}</div>}
      {notice && <div role="status" className="notice">{notice}<button className="icon-btn" aria-label="Dismiss message" onClick={() => setNotice("")}><X size={15}/></button></div>}
      <nav className="tabs" aria-label="Workflow">
        {([["locations", "Locations"], ["snapshots", "Snapshots"], ["compare", "Compare & sync"], ["export", "Export"]] as const).map(([id, label]) => (
          <button key={id} role="tab" aria-selected={tab === id} className={tab === id ? "tab active" : "tab"}
            onClick={() => setTab(id)}>{label}</button>
        ))}
      </nav>
      <section className="tab-panel" hidden={tab !== "locations"}>
      <div className="section-title"><h2>Locations</h2><span>{locations.length} folders</span></div>
      {locations.length ? (
        <div className="location-list">
          {locations.map(location => {
            const job = jobs.find(item => item.location_id === location.id && isActive(item));
            const snapshot = latest.get(location.id);
            return (
              <article className="location" key={location.id}>
                <div className="location-icon">{location.role === "team" ? <Cloud size={22}/> : <HardDrive size={22}/>}</div>
                <div className="location-main">
                  <h3>{location.name}</h3>
                  <span title={location.root}>{location.root || "Snapshot from another device"}</span>
                  <span className="machine-line" title="Machine this folder was registered on">
                    <Monitor size={13} /> {location.device_name || "unknown machine"}
                  </span>
                  <span className="snapshot-detail">{snapshot ? `Last snapshot: ${when(snapshot)}` : "No snapshot yet"}</span>
                </div>
                <span className="role">{roles[location.role]}</span>
                <span className={"availability " + location.availability}><span/>{location.availability}</span>
                {job ? (
                  <div className="scan-state">
                    <span>{job.status === "saving" ? "Saving…" : `${job.scanned} scanned`}</span>
                    <button className="icon-btn" title="Cancel scan" aria-label="Cancel scan" disabled={job.status === "saving"} onClick={() => void cancel(job)}><X size={17}/></button>
                  </div>
                ) : (
                  <button className="subtle scan-button" aria-label={`Scan ${location.name}`}
                    disabled={!connected || syncRunning || location.availability !== "available" || activityCount >= 2 || starting.includes(location.id)}
                    onClick={() => void capture(location)}><ScanLine size={16}/> Scan</button>
                )}
              </article>
            );
          })}
        </div>
      ) : (
        <div className="empty">
          <FolderOpen size={42}/><h3>No locations registered</h3>
          <p>Add a working folder, local backup or cloud-client directory.</p>
          <button className="primary" onClick={addLocation} disabled={!connected}>Add location</button>
        </div>
      )}

      </section>
      <section className="tab-panel" hidden={tab !== "snapshots"}>
        <div className="section-title"><h2>Snapshots</h2><span>{snapshots.length} saved</span></div>
        {snapshots.length ? (
          <div className="surface snapshot-history">
            {(() => {
              const ordered = [...snapshots].sort((a, b) => b.created_at.localeCompare(a.created_at));
              const visible = showHistory ? ordered : ordered.slice(0, 5);
              const groups: { id: string; name: string; entries: SnapshotSummary[] }[] = [];
              for (const snapshot of visible) {
                const group = groups.find(item => item.id === snapshot.location_id);
                if (group) group.entries.push(snapshot);
                else groups.push({ id: snapshot.location_id, name: locationName(snapshot.location_id), entries: [snapshot] });
              }
              return groups.map(group => (
                <div key={group.id}>
                  <div className="snapshot-group"><span>{group.name}</span><span className="snapshot-group-count">{group.entries.length} snapshots</span></div>
                  {group.entries.map(snapshot => (
                    <div className="snapshot-row" key={snapshot.id}>
                      <div className="location-main">
                        <h3>{locationName(snapshot.location_id)}</h3><span>{when(snapshot)}</span>
                      </div>
                      <span className={snapshot.complete ? "badge complete" : "badge incomplete"}>{snapshot.complete ? "Complete" : "Incomplete"}</span>
                      <span className="entry-count">{snapshot.entry_count} entries</span>
                      <button className="icon-btn" aria-label={`Export snapshot from ${locationName(snapshot.location_id)}`} title="Export manifest" onClick={() => void exportSnapshot(snapshot)}><Download size={18}/></button>
                    </div>
                  ))}
                </div>
              ));
            })()}
            {snapshots.length > 5 && <button className="history-more subtle" onClick={() => setShowHistory(!showHistory)}>{showHistory ? "Show recent only" : "Show all snapshots"}</button>}
          </div>
        ) : <div className="empty compact"><ScanLine size={30}/><pre className="ascii-art" aria-hidden="true">{SNAPSHOT_ART}</pre><p>Scan a location to save its current folder state.</p></div>}
      </section>

      <section className="tab-panel" hidden={tab !== "compare"}>
        <div className="section-title"><h2>Compare &amp; sync</h2></div>
        <div className="surface compare-controls">
          <label>Left snapshot
            <select aria-label="Left snapshot" value={leftId} onChange={event => { setSelection(previous => ({ ...previous, leftId: event.target.value })); setComparison(undefined); setSelectedPaths([]); }} disabled={!snapshots.length || comparing}>
              <option value="">Select a snapshot</option>{snapshotOptions(rightId)}
            </select>
          </label>
          <button className="icon-btn swap" title="Swap sides" aria-label="Swap sides" disabled={!leftId || !rightId || comparing}
            onClick={() => { setSelection({ leftId: rightId, rightId: leftId }); setComparison(undefined); setSelectedPaths([]); }}><ArrowRightLeft size={20}/></button>
          <label>Right snapshot
            <select aria-label="Right snapshot" value={rightId} onChange={event => { setSelection(previous => ({ ...previous, rightId: event.target.value })); setComparison(undefined); setSelectedPaths([]); }} disabled={!snapshots.length || comparing}>
              <option value="">Select a snapshot</option>{snapshotOptions(leftId)}
            </select>
          </label>
          <button className="primary" disabled={!connected || !leftId || !rightId || leftId === rightId || comparing} onClick={() => void compare()}>{comparing ? "Comparing…" : "Compare"}</button>
        </div>
        <SyncPlanPanel projectId={projectId} locations={locations} comparison={comparison} direction={direction}
          selected={selectedPaths} eligible={eligible} connected={connected} scanBusy={activityCount > 0}
          onDirectionChange={changeDirection} onSelectAll={setSelectedPaths} onRunning={setSyncRunning}
          onScanDestination={id => {
            const location = locations.find(item => item.id === id);
            if (location) void capture(location);
          }}/>
        {comparison && (
          <div className="surface comparison-result">
            {(!comparison.left.complete || !comparison.right.complete) && <div className="warning">At least one snapshot is incomplete. Missing entries may be unknown.</div>}
            {[...comparison.left_issues.map(issue => ({ ...issue, side: "Left" })), ...comparison.right_issues.map(issue => ({ ...issue, side: "Right" }))].slice(0, 10).map((issue, index) => (
              <p className="issue" key={index}>{issue.side} · {issue.path}: {issue.message}</p>
            ))}
            <div className="comparison-counts">
              {(Object.keys(labels) as DifferenceStatus[]).map(status => (
                <button className={`count-pill ${status} ${filter === status ? "selected" : ""}`} key={status} onClick={() => { setFilter(filter === status ? "changes" : status); setPage(0); }}>
                  {labels[status]} <strong>{counts[status]}</strong>
                </button>
              ))}
            </div>
            <div className="comparison-toolbar">
              <input aria-label="Search comparison" placeholder="Search paths…" value={search} onChange={event => { setSearch(event.target.value); setPage(0); }}/>
              <select aria-label="Filter differences" value={filter} onChange={event => { setFilter(event.target.value as typeof filter); setPage(0); }}>
                <option value="changes">All changes</option><option value="all">All entries</option>
                {(Object.keys(labels) as DifferenceStatus[]).map(status => <option key={status} value={status}>{labels[status]}</option>)}
              </select>
            </div>
            <div className="comparison-scroll">
              <table className="comparison-table">
                <thead><tr><th className="select-cell" aria-label="Select for copy"/><th>Left · {locationName(comparison.left.location_id)}</th><th>Status</th><th>Right · {locationName(comparison.right.location_id)}</th></tr></thead>
                <tbody>
                  {filtered.slice(selectedPage * pageSize, (selectedPage + 1) * pageSize).map((item, index) => {
                    const copyPath = copyablePath(comparison, item, direction);
                    return (
                    <tr key={selectedPage * pageSize + index}>
                      <td className="select-cell">{copyPath && <input type="checkbox" aria-label={`Select ${copyPath}`}
                        checked={selectedPaths.includes(copyPath)} disabled={syncRunning}
                        onChange={() => togglePath(copyPath)}/>}</td>
                      <td><EntryCell entry={item.left}/></td>
                      <td className="status-cell"><span className={`diff-badge ${item.status}`} title={item.reason ?? undefined}>{labels[item.status]}</span></td>
                      <td><EntryCell entry={item.right}/></td>
                    </tr>
                    );
                  })}
                  {!filtered.length && <tr><td colSpan={4} className="no-results">No matching differences.</td></tr>}
                </tbody>
              </table>
            </div>
            <div className="pagination">
              <span>{filtered.length} matching entries</span>
              <button className="subtle" disabled={selectedPage === 0} onClick={() => setPage(selectedPage - 1)}>Previous</button>
              <span>{selectedPage + 1} / {pages}</span>
              <button className="subtle" disabled={selectedPage >= pages - 1} onClick={() => setPage(selectedPage + 1)}>Next</button>
            </div>
          </div>
        )}
      </section>
      <section className="tab-panel" hidden={tab !== "export"}>
        <ExportPanel projectId={projectId} locations={locations} connected={connected}
          notify={setNotice} fail={setError}/>
      </section>
    </div>
  );
}

interface ExportProps {
  projectId: string;
  locations: Location[];
  connected: boolean;
  notify(message: string): void;
  fail(message: string): void;
}

function ExportPanel({ projectId, locations, connected, notify, fail }: ExportProps) {
  const available = locations.filter(location => location.availability === "available");
  const [locationId, setLocationId] = useState("");
  const [formats, setFormats] = useState<ArchiveFormat[]>([]);
  const [format, setFormat] = useState("zip");
  const [scope, setScope] = useState<"all" | "selected">("all");
  const [kind, setKind] = useState<"all" | "folders" | "files">("all");
  const [ext, setExt] = useState("");
  const [shown, setShown] = useState(500);
  const [entries, setEntries] = useState<LocationEntry[]>([]);
  const [truncated, setTruncated] = useState(false);
  const [query, setQuery] = useState("");
  const [picked, setPicked] = useState<string[]>([]);
  const [destination, setDestination] = useState("");
  const [job, setJob] = useState<ArchiveJob>();
  const [starting, setStarting] = useState(false);
  const active = job !== undefined && ["queued", "running"].includes(job.status);

  useEffect(() => {
    let alive = true;
    window.sync.archiveFormats().then(result => { if (alive) setFormats(result); })
      .catch(cause => fail(String(cause)));
    return () => { alive = false; };
  }, [projectId]);

  useEffect(() => {
    if (!locationId) { setEntries([]); setTruncated(false); return; }
    let alive = true;
    window.sync.locationEntries(projectId, locationId)
      .then(result => { if (alive) { setEntries(result.entries); setTruncated(result.truncated); } })
      .catch(cause => fail(String(cause)));
    return () => { alive = false; };
  }, [projectId, locationId]);

  useEffect(() => {
    if (!active || !job) return;
    const jobId = job.id;
    const timer = setInterval(() => {
      window.sync.archiveJob(jobId).then(updated => {
        setJob(updated);
        if (["queued", "running"].includes(updated.status)) return;
        if (updated.status === "completed") notify(`Archive saved: ${updated.archive}`);
        else if (updated.status === "cancelled") notify("Archive cancelled.");
        else if (updated.status === "failed") fail(updated.error ?? "Archive failed");
      }).catch(cause => fail(String(cause)));
    }, 700);
    return () => clearInterval(timer);
  }, [job?.id, active]);

  const extensions = useMemo(() => {
    const found = new Set<string>();
    entries.forEach(entry => {
      if (entry.kind !== "file") return;
      const match = entry.path.match(/\.[^.\\/]+$/);
      if (match) found.add(match[0].toLowerCase());
    });
    return [...found].sort();
  }, [entries]);

  const visible = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return entries.filter(entry =>
      (kind === "all" || (kind === "folders" ? entry.kind === "directory" : entry.kind === "file")) &&
      (!ext || (entry.kind === "file" && entry.path.toLowerCase().endsWith(ext))) &&
      (!needle || entry.path.toLowerCase().includes(needle)));
  }, [entries, kind, ext, query]);

  function toggleEntry(path: string) {
    setPicked(previous => previous.includes(path) ? previous.filter(item => item !== path) : [...previous, path]);
  }

  async function chooseDestination() {
    try {
      const folder = await window.sync.pickFolder();
      if (folder) setDestination(folder);
    } catch (cause) { fail(String(cause)); }
  }

  async function createArchive() {
    setStarting(true);
    fail("");
    notify("");
    try {
      setJob(await window.sync.startArchive(projectId, {
        location_id: locationId, format, destination,
        include: scope === "selected" ? picked : undefined,
      }));
    } catch (cause) { fail(String(cause)); }
    finally { setStarting(false); }
  }

  return (
    <div className="surface export-controls">
      <div className="section-title"><h2>Export archive</h2><span>zip / rar</span></div>
      <div className="export-row">
        <label>Location
          <select aria-label="Export location" value={locationId} disabled={!available.length || active}
            onChange={event => { setLocationId(event.target.value); setPicked([]); setQuery(""); }}>
            <option value="">Select a folder</option>
            {available.map(location => <option key={location.id} value={location.id}>{location.name}</option>)}
          </select>
        </label>
        <label>Format
          <select aria-label="Archive format" value={format} disabled={active} onChange={event => setFormat(event.target.value)}>
            {formats.map(item => (
              <option key={item.format} value={item.format} disabled={!item.available} title={item.detail}>{item.format}</option>
            ))}
          </select>
        </label>
        <label>Destination
          <span className="destination-line">
            <button className="subtle" disabled={active} onClick={() => void chooseDestination()}>Choose folder…</button>
            <span className="archive-path" title={destination}>{destination || "not chosen"}</span>
          </span>
        </label>
      </div>
      <div className="export-row scope-row">
        <div className="seg" role="group" aria-label="Export scope">
          <button className={scope === "all" ? "seg-btn active" : "seg-btn"} disabled={active} onClick={() => setScope("all")}>Everything</button>
          <button className={scope === "selected" ? "seg-btn active" : "seg-btn"} disabled={active} onClick={() => setScope("selected")}>Selected entries</button>
        </div>
      </div>
      {scope === "selected" && (
        <>
          <div className="export-row filter-row">
            <div className="seg" role="group" aria-label="Entry kind">
              {(["all", "folders", "files"] as const).map(value => (
                <button key={value} className={kind === value ? "seg-btn active" : "seg-btn"}
                  onClick={() => { setKind(value); setShown(500); }}>
                  {value === "all" ? "All" : value === "folders" ? "Folders" : "Files"}
                </button>
              ))}
            </div>
            <select aria-label="Extension filter" value={ext} disabled={!extensions.length}
              onChange={event => { setExt(event.target.value); setShown(500); }}>
              <option value="">All extensions</option>
              {extensions.map(value => <option key={value} value={value}>{value}</option>)}
            </select>
            <input aria-label="Filter entries" placeholder="Search paths…" value={query}
              onChange={event => { setQuery(event.target.value); setShown(500); }}/>
          </div>
          <div className="entry-checklist">
            {visible.slice(0, shown).map(entry => (
              <label className="entry-row" key={entry.path}>
                <input type="checkbox" checked={picked.includes(entry.path)} disabled={active} onChange={() => toggleEntry(entry.path)}/>
                {entry.kind === "directory" ? <Folder size={13}/> : <File size={13}/>}
                <span title={entry.path}>{entry.path}</span>
              </label>
            ))}
            {visible.length > shown && (
              <button className="subtle show-more" onClick={() => setShown(previous => previous + 500)}>
                Show more ({visible.length - shown} left)
              </button>
            )}
            {!visible.length && <span className="no-results">No entries match.</span>}
          </div>
          {truncated && <div className="warning">Over 50000 entries — narrow with filters to reach the rest.</div>}
          <span className="export-hint">{picked.length} selected · folders include everything inside them</span>
        </>
      )}
      <div className="export-row">
        <button className="primary" disabled={!connected || !locationId || !destination || active || starting || (scope === "selected" && !picked.length)}
          onClick={() => void createArchive()}>{starting ? "Starting…" : "Create archive"}</button>
        {active && job && (
          <span className="archive-progress">
            <span>{job.status === "queued" ? "Queued…" : `${job.archived} files archived`}</span>
            <button className="icon-btn" aria-label="Cancel archive" onClick={() => void window.sync.cancelArchive(job.id).catch(cause => fail(String(cause)))}><X size={16}/></button>
          </span>
        )}
        {job?.status === "completed" && job.archive && (
          <span className="archive-progress">
            <span className="archive-path">{job.archive}</span>
            <button className="subtle" onClick={() => void window.sync.revealPath(job.archive!).catch(cause => fail(String(cause)))}>Open folder</button>
          </span>
        )}
        {job?.status === "failed" && <span className="issue">{job.error}</span>}
      </div>
    </div>
  );
}

function EntryCell({ entry }: { entry: FileObservation | null }) {
  if (!entry) return <span className="missing-entry">—</span>;
  return <div className="entry-cell"><span title={entry.path}>{entry.path}{entry.kind === "directory" ? "/" : ""}</span><small>{entry.error || size(entry)}</small></div>;
}
