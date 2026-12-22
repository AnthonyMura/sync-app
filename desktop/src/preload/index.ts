import { contextBridge, ipcRenderer } from "electron";
import type { SyncBridge } from "../shared/contracts";

const bridge: SyncBridge = {
  health: () => ipcRenderer.invoke("sync:health"),
  projects: () => ipcRenderer.invoke("sync:projects"),
  createProject: (name) => ipcRenderer.invoke("sync:create-project", name),
  locations: (id) => ipcRenderer.invoke("sync:locations", id),
  registerLocation: (id, input) => ipcRenderer.invoke("sync:register-location", id, input),
  pickFolder: () => ipcRenderer.invoke("sync:pick-folder"),
};

contextBridge.exposeInMainWorld("sync", bridge);
