import { contextBridge, ipcRenderer, type IpcRendererEvent } from "electron";
import type { SyncBridge } from "../shared/contracts";

const bridge: SyncBridge = {
  health: () => ipcRenderer.invoke("sync:health"),
  projects: () => ipcRenderer.invoke("sync:projects"),
  createProject: (name) => ipcRenderer.invoke("sync:create-project", name),
  locations: (id) => ipcRenderer.invoke("sync:locations", id),
  registerLocation: (id, input) => ipcRenderer.invoke("sync:register-location", id, input),
  pickFolder: () => ipcRenderer.invoke("sync:pick-folder"),
  snapshots: (id) => ipcRenderer.invoke("sync:snapshots", id),
  startScan: (projectId, locationId) => ipcRenderer.invoke("sync:start-scan", projectId, locationId),
  scanJob: (id) => ipcRenderer.invoke("sync:scan-job", id),
  activeScanJobs: (id) => ipcRenderer.invoke("sync:active-scans", id),
  cancelScan: (id) => ipcRenderer.invoke("sync:cancel-scan", id),
  compare: (projectId, leftId, rightId) => ipcRenderer.invoke("sync:compare", projectId, leftId, rightId),
  exportSnapshot: (projectId, snapshotId) => ipcRenderer.invoke("sync:export-snapshot", projectId, snapshotId),
  importSnapshot: () => ipcRenderer.invoke("sync:import-snapshot"),
  previewPlan: (projectId, input) => ipcRenderer.invoke("sync:preview-plan", projectId, input),
  plans: (projectId) => ipcRenderer.invoke("sync:plans", projectId),
  plan: (projectId, planId) => ipcRenderer.invoke("sync:plan", projectId, planId),
  executePlan: (projectId, planId) => ipcRenderer.invoke("sync:execute-plan", projectId, planId),
  cancelPlan: (projectId, planId) => ipcRenderer.invoke("sync:cancel-plan", projectId, planId),
  versions: (projectId) => ipcRenderer.invoke("sync:versions", projectId),
  restoreVersion: (projectId, versionId, originalPath) =>
    ipcRenderer.invoke("sync:restore-version", projectId, versionId, originalPath),
  windowControl: (action) => ipcRenderer.invoke("window:control", action),
  windowState: () => ipcRenderer.invoke("window:state"),
  onWindowState: (callback) => {
    const listener = (_event: IpcRendererEvent, state: { maximized: boolean }) => callback(state);
    ipcRenderer.on("window:state", listener);
    void ipcRenderer.invoke("window:state").then(callback);
    return () => ipcRenderer.removeListener("window:state", listener);
  },
};

contextBridge.exposeInMainWorld("sync", bridge);
