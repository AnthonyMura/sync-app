import { useEffect, useState } from "react";
import { ArrowRight, Check, FolderPlus, Copy } from "lucide-react";
import type { Comparison, Difference, Location, SyncMode, SyncPlan } from "../shared/contracts";

export type Direction = "left_to_right" | "right_to_left";

export function copyablePath(comparison: Comparison, item: Difference, direction: Direction): string | undefined {
  const forward = direction === "left_to_right";
  const source = forward ? item.left : item.right;
  const destination = forward ? item.right : item.left;
  if (!source || source.state !== "present") return;
  const sourceOnly = item.status === (forward ? "left_only" : "right_only");
  if (sourceOnly && (source.kind === "directory" || source.kind === "file")) return source.path;
  if (source.kind !== "file" || !source.content_hash) return;
  if (item.status === "modified" && destination?.kind === "file") return source.path;
  if (item.status === "moved" && destination && source.path.toLowerCase() !== destination.path.toLowerCase()
      && (forward ? comparison.right.complete : comparison.left.complete)) return source.path;
}

interface Props {
  projectId: string;
  locations: Location[];
  comparison: Comparison | undefined;
  direction: Direction;
  selected: string[];
  eligible: string[];
  connected: boolean;
  scanBusy: boolean;
  onDirectionChange(direction: Direction): void;
  onSelectAll(paths: string[]): void;
  onRunning(running: boolean): void;
  onScanDestination(locationId: string): void;
}

const operationPageSize = 100;

export default function SyncPlanPanel({
  projectId, locations, comparison, direction, selected, eligible, connected, scanBusy,
  onDirectionChange, onSelectAll, onRunning, onScanDestination,
}: Props) {
  const [history, setHistory] = useState<SyncPlan[]>([]);
  const [plan, setPlan] = useState<SyncPlan>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [page, setPage] = useState(0);
  const [showHistory, setShowHistory] = useState(false);
  const running = history.some(item => item.status === "running") || plan?.status === "running";
  const runningId = plan?.status === "running" ? plan.id : history.find(item => item.status === "running")?.id;

  function locationName(id: string) {
    return locations.find(location => location.id === id)?.name ?? "Unknown location";
  }

  function remember(updated: SyncPlan) {
    setHistory(previous => [updated, ...previous.filter(item => item.id !== updated.id)]
      .sort((a, b) => b.created_at.localeCompare(a.created_at)));
    setPlan(previous => previous?.id === updated.id ? updated : previous);
  }

  useEffect(() => {
    let active = true;
    window.sync.plans(projectId).then(items => {
      if (!active) return;
      setHistory(items);
      setPlan(items.find(item => item.status === "running"));
    }).catch(cause => { if (active) setError(String(cause)); });
    return () => { active = false; };
  }, [projectId]);

  useEffect(() => { onRunning(Boolean(running || busy)); }, [running, busy, onRunning]);

  const selectionKey = selected.join("|");
  useEffect(() => {
    setPlan(previous => previous?.status === "preview" ? undefined : previous);
  }, [comparison?.left.id, comparison?.right.id, direction, selectionKey]);

  useEffect(() => {
    if (!runningId) return;
    let active = true;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const updated = await window.sync.plan(projectId, runningId!);
        if (!active) return;
        remember(updated);
        if (updated.status !== "running") return;
      } catch (cause) {
        if (active) setError(String(cause));
      }
      if (active) timer = setTimeout(poll, 750);
    }
    timer = setTimeout(poll, 200);
    return () => { active = false; clearTimeout(timer); };
  }, [projectId, runningId]);

  async function preview(mode: SyncMode) {
    if (!comparison) return;
    setBusy(true);
    setError("");
    try {
      const source = direction === "left_to_right" ? comparison.left : comparison.right;
      const destination = direction === "left_to_right" ? comparison.right : comparison.left;
      const created = await window.sync.previewPlan(projectId, {
        source_snapshot_id: source.id, destination_snapshot_id: destination.id, mode,
        ...(mode === "manual" ? { selected_paths: selected } : {}),
      });
      setPlan(created);
      setPage(0);
      remember(created);
    } catch (cause) {
      setError(String(cause));
    } finally { setBusy(false); }
  }

  async function execute() {
    if (!plan) return;
    setBusy(true);
    setError("");
    try {
      const started = await window.sync.executePlan(projectId, plan.id);
      remember(started);
      setPlan(started);
    } catch (cause) {
      setError(String(cause));
    } finally { setBusy(false); }
  }

  async function cancel() {
    if (!plan) return;
    try { await window.sync.cancelPlan(projectId, plan.id); }
    catch (cause) { setError(String(cause)); }
  }

  const canPlan = comparison && comparison.left.location_id !== comparison.right.location_id &&
    [comparison.left.location_id, comparison.right.location_id].every(id =>
      locations.some(location => location.id === id && location.availability === "available"));
  const finished = plan?.operations.filter(item => !["pending", "running"].includes(item.status)).length ?? 0;
  const succeeded = plan?.operations.filter(item => item.status === "succeeded").length ?? 0;
  const replacements = plan?.operations.filter(item => item.action === "copy" && item.destination_hash).length ?? 0;
  const pages = Math.max(1, Math.ceil((plan?.operations.length ?? 0) / operationPageSize));
  const currentPage = Math.min(page, pages - 1);
  const retryable = plan && ["partial", "cancelled", "interrupted"].includes(plan.status);

  return (
    <section className="sync-section">
      {error && <div role="alert" className="error">{error}</div>}
      {comparison && (
        <div className="surface sync-controls">
          <div className="section-title"><h2>Synchronize</h2><span>{selected.length} selected</span></div>
          <div className="sync-direction">
            <label>Copy direction
              <select aria-label="Copy direction" value={direction} disabled={!canPlan || running || busy}
                onChange={event => onDirectionChange(event.target.value as Direction)}>
                <option value="left_to_right">{locationName(comparison.left.location_id)} → {locationName(comparison.right.location_id)}</option>
                <option value="right_to_left">{locationName(comparison.right.location_id)} → {locationName(comparison.left.location_id)}</option>
              </select>
            </label>
            <button className="subtle" disabled={!canPlan || !eligible.length || running || busy} onClick={() => onSelectAll(eligible)}>Select all eligible</button>
            <button className="subtle" disabled={!selected.length || running || busy} onClick={() => onSelectAll([])}>Clear</button>
          </div>
          {!canPlan && <p className="sync-hint">Copy plans require two distinct locations available on this computer.</p>}
          <p className="sync-hint">Update copies new and modified entries. Destination-only files are preserved.</p>
          <div className="sync-actions">
            <button className="subtle" disabled={!connected || !canPlan || !eligible.length || running || busy || scanBusy}
              onClick={() => void preview("update")}>Preview update ({eligible.length})</button>
            <button className="primary" disabled={!connected || !canPlan || !selected.length || running || busy || scanBusy}
              onClick={() => void preview("manual")}>Preview selected ({selected.length})</button>
          </div>
        </div>
      )}
      {plan && (
        <div className="surface sync-plan">
          <div className="plan-header">
            <div>
              <h2>{plan.status === "preview" ? "Review copy plan" : "Synchronization results"}</h2>
              <p>{locationName(plan.source_location_id)} <ArrowRight size={14}/> {locationName(plan.destination_location_id)}</p>
            </div>
            <span className={`badge ${plan.status === "completed" ? "complete" : "incomplete"}`}>{plan.status}</span>
          </div>
          <div className="plan-summary">
            <span><strong>{plan.operations.length}</strong> operations</span>
            <span><strong>{replacements}</strong> replacements</span>
            <span><strong>{succeeded}</strong> succeeded</span>
          </div>
          {plan.status === "preview" && replacements > 0 &&
            <div className="warning">Review the listed replacements. Executing will overwrite those destination files if they still match the saved snapshot.</div>}
          {plan.status === "running" && (
            <div className="plan-progress">
              <progress max={plan.operations.length} value={finished}/>
              <span>{finished} / {plan.operations.length} processed</span>
            </div>
          )}
          {["completed", "partial", "cancelled"].includes(plan.status) && (
            <p className="sync-hint plan-result-hint">Rescan the destination to capture its current folder state.</p>
          )}
          <div className="comparison-scroll">
            <table className="plan-table">
              <thead><tr><th>Operation</th><th>Destination path</th><th>Result</th></tr></thead>
              <tbody>
                {plan.operations.slice(currentPage * operationPageSize, (currentPage + 1) * operationPageSize).map(operation => (
                  <tr key={operation.id}>
                    <td><span className="operation-type">{operation.action === "create_directory" ? <FolderPlus size={16}/> : <Copy size={15}/>}
                      {operation.action === "create_directory" ? "Create folder" : operation.destination_hash ? "Replace file" : "Copy file"}</span></td>
                    <td title={operation.source_path}>{operation.destination_path}</td>
                    <td><span className={`operation-status ${operation.status}`}>{operation.status === "succeeded" && <Check size={14}/>}
                      {operation.status}</span>{operation.message && <small className="operation-message">{operation.message}</small>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {pages > 1 && <div className="pagination">
            <span>{plan.operations.length} operations</span>
            <button className="subtle" disabled={currentPage === 0} onClick={() => setPage(currentPage - 1)}>Previous</button>
            <span>{currentPage + 1} / {pages}</span>
            <button className="subtle" disabled={currentPage >= pages - 1} onClick={() => setPage(currentPage + 1)}>Next</button>
          </div>}
          <div className="plan-footer">
            {plan.status === "running" ? <button className="subtle" onClick={() => void cancel()}>Cancel transfer</button> :
              <>
                <button className="subtle" onClick={() => setPlan(undefined)}>Close</button>
                {["completed", "partial", "cancelled"].includes(plan.status) &&
                  <button className="subtle" disabled={!connected || running || scanBusy ||
                    !locations.some(location => location.id === plan.destination_location_id && location.availability === "available")}
                    onClick={() => onScanDestination(plan.destination_location_id)}>Scan destination</button>}
                {(plan.status === "preview" || retryable) && <button className="primary" disabled={!connected || running || busy || scanBusy}
                  onClick={() => void execute()}>{retryable ? "Retry unfinished operations" : "Execute copy plan"}</button>}
              </>}
          </div>
        </div>
      )}
      {history.length > 0 && (
        <div className="surface sync-history">
          <div className="section-title"><h2>Synchronization history</h2><span>{history.length} plans</span></div>
          {(showHistory ? history : history.slice(0, 3)).map(item => (
            <button className="history-item" key={item.id} onClick={() => { setPlan(item); setPage(0); }}>
              <div><strong>{locationName(item.source_location_id)} → {locationName(item.destination_location_id)}</strong>
                <small>{new Date(item.created_at).toLocaleString()} · {item.operations.length} operations</small></div>
              <span className={`badge ${item.status === "completed" ? "complete" : "incomplete"}`}>{item.status}</span>
            </button>
          ))}
          {history.length > 3 && <button className="history-more subtle" onClick={() => setShowHistory(!showHistory)}>{showHistory ? "Show recent only" : "Show all plans"}</button>}
        </div>
      )}
    </section>
  );
}
