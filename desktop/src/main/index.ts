import { app, BrowserWindow, dialog, ipcMain, Menu, shell } from "electron";
import { autoUpdater } from "electron-updater";
import { spawn, ChildProcess } from "node:child_process";
import { randomBytes } from "node:crypto";
import { existsSync } from "node:fs";
import { join, parse } from "node:path";
import { createInterface } from "node:readline";
import type { ArchiveInput, LocationInput, PlanInput } from "../shared/contracts";

let backend: ChildProcess | undefined;
let port: number | undefined;
const token = randomBytes(32).toString("hex");

function backendDir(): string {
  const development = join(app.getAppPath(), "..", "backend");
  if (existsSync(join(development, "src")) || existsSync(join(development, ".venv"))) {
    return development;
  }
  // Packaged builds must ship the backend under resources/backend (see docs/modules/desktop.md).
  return join(process.resourcesPath, "backend");
}

async function startBackend(): Promise<void> {
  const dir = backendDir();
  const database = ["--database", join(app.getPath("userData"), "metadata.sqlite3")];
  const frozen = join(dir, "sync-app-backend",
    process.platform === "win32" ? "sync-app-backend.exe" : "sync-app-backend");
  const usePython = Boolean(process.env.SYNC_APP_PYTHON) || !existsSync(frozen);
  const command = process.env.SYNC_APP_PYTHON ?? (usePython
    ? join(dir, ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python")
    : frozen);
  backend = spawn(command, usePython ? ["-m", "sync_app.api", ...database] : database, {
    cwd: dir,
    env: { ...process.env, SYNC_APP_TOKEN: token },
    stdio: ["ignore", "pipe", "pipe"],
    windowsHide: true,
  });
  const child = backend;
  child.stderr?.on("data", (chunk: Buffer) => console.error(chunk.toString()));
  await new Promise<void>((resolve, reject) => {
    const timeout = setTimeout(() => reject(new Error("Backend startup timed out")), 15000);
    child.once("error", (error) => { clearTimeout(timeout); reject(error); });
    child.once("exit", (code) => {
      clearTimeout(timeout);
      port = undefined;
      reject(new Error(`Backend stopped (code ${code})`));
    });
    if (!child.stdout) {
      clearTimeout(timeout);
      reject(new Error("Backend output unavailable"));
      return;
    }
    const lines = createInterface({ input: child.stdout });
    lines.on("line", (line) => {
      try {
        const ready = JSON.parse(line) as { port?: number };
        if (Number.isInteger(ready.port) && ready.port! > 0) {
          port = ready.port;
          clearTimeout(timeout);
          resolve();
        }
      } catch {
        console.log(line);
      }
    });
  });
  for (let attempt = 0; attempt < 30; attempt++) {
    try {
      await request("/health");
      return;
    } catch {
      await new Promise((resolve) => setTimeout(resolve, 200));
    }
  }
  throw new Error("Backend did not become ready");
}

async function request(path: string, body?: unknown, timeout = 10000): Promise<unknown> {
  if (!port) throw new Error("Local engine is unavailable");
  const response = await fetch(`http://127.0.0.1:${port}${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal: AbortSignal.timeout(timeout),
  });
  const result = await response.json();
  if (!response.ok) {
    throw new Error(typeof result.detail === "string" ? result.detail : "Request failed");
  }
  return result;
}

function registerHandlers() {
  ipcMain.handle("app:version", () => app.getVersion());
  ipcMain.handle("sync:health", () => request("/health"));
  ipcMain.handle("sync:projects", () => request("/projects"));
  ipcMain.handle("sync:create-project", (_event, name: string) => request("/projects", { name }));
  ipcMain.handle("sync:locations", (_event, id: string) =>
    request(`/projects/${encodeURIComponent(id)}/locations`));
  ipcMain.handle("sync:register-location", (_event, id: string, input: LocationInput) =>
    request(`/projects/${encodeURIComponent(id)}/locations`, input));
  ipcMain.handle("sync:snapshots", (_event, id: string) =>
    request(`/projects/${encodeURIComponent(id)}/snapshots`));
  ipcMain.handle("sync:start-scan", (_event, projectId: string, locationId: string) =>
    request(`/projects/${encodeURIComponent(projectId)}/locations/${encodeURIComponent(locationId)}/scan`, {}));
  ipcMain.handle("sync:scan-job", (_event, jobId: string) =>
    request(`/scan-jobs/${encodeURIComponent(jobId)}`));
  ipcMain.handle("sync:active-scans", (_event, projectId: string) =>
    request(`/projects/${encodeURIComponent(projectId)}/scan-jobs`));
  ipcMain.handle("sync:cancel-scan", (_event, jobId: string) =>
    request(`/scan-jobs/${encodeURIComponent(jobId)}/cancel`, {}));
  ipcMain.handle("sync:compare", (_event, projectId: string, leftId: string, rightId: string) =>
    request(`/projects/${encodeURIComponent(projectId)}/compare`, { left_id: leftId, right_id: rightId }, 120000));
  ipcMain.handle("sync:preview-plan", (_event, projectId: string, input: PlanInput) =>
    request(`/projects/${encodeURIComponent(projectId)}/plans`, input, 120000));
  ipcMain.handle("sync:plans", (_event, projectId: string) =>
    request(`/projects/${encodeURIComponent(projectId)}/plans`, undefined, 120000));
  ipcMain.handle("sync:plan", (_event, projectId: string, planId: string) =>
    request(`/projects/${encodeURIComponent(projectId)}/plans/${encodeURIComponent(planId)}`, undefined, 120000));
  ipcMain.handle("sync:execute-plan", (_event, projectId: string, planId: string) =>
    request(`/projects/${encodeURIComponent(projectId)}/plans/${encodeURIComponent(planId)}/execute`, {}));
  ipcMain.handle("sync:cancel-plan", (_event, projectId: string, planId: string) =>
    request(`/projects/${encodeURIComponent(projectId)}/plans/${encodeURIComponent(planId)}/cancel`, {}));
  ipcMain.handle("sync:versions", (_event, projectId: string) =>
    request(`/projects/${encodeURIComponent(projectId)}/versions`));
  ipcMain.handle("sync:restore-version", async (event, projectId: string, versionId: string, originalPath: string) => {
    const window = BrowserWindow.fromWebContents(event.sender);
    if (!window) return false;
    const file = parse(originalPath);
    const result = await dialog.showSaveDialog(window, {
      title: "Restore saved version as a new file",
      defaultPath: `${file.name}-restored${file.ext}`,
    });
    if (result.canceled || !result.filePath) return false;
    await request(`/projects/${encodeURIComponent(projectId)}/versions/${encodeURIComponent(versionId)}/restore`,
      { path: result.filePath }, 120000);
    return true;
  });
  ipcMain.handle("sync:export-snapshot", async (event, projectId: string, snapshotId: string) => {
    const window = BrowserWindow.fromWebContents(event.sender);
    if (!window) return false;
    const result = await dialog.showSaveDialog(window, {
      defaultPath: `snapshot-${snapshotId}.json`,
      filters: [{ name: "Snapshot manifest", extensions: ["json"] }],
    });
    if (result.canceled || !result.filePath) return false;
    await request(`/projects/${encodeURIComponent(projectId)}/snapshots/${encodeURIComponent(snapshotId)}/export`,
      { path: result.filePath }, 120000);
    return true;
  });
  ipcMain.handle("sync:import-snapshot", async (event) => {
    const window = BrowserWindow.fromWebContents(event.sender);
    if (!window) return null;
    const result = await dialog.showOpenDialog(window, {
      properties: ["openFile"], filters: [{ name: "Snapshot manifest", extensions: ["json"] }],
    });
    if (result.canceled || !result.filePaths[0]) return null;
    return request("/snapshots/import", { path: result.filePaths[0] }, 120000);
  });
  ipcMain.handle("sync:pick-folder", async (event) => {
    const window = BrowserWindow.fromWebContents(event.sender);
    if (!window) return null;
    const result = await dialog.showOpenDialog(window, { properties: ["openDirectory"] });
    return result.canceled ? null : result.filePaths[0];
  });
  ipcMain.handle("window:control", (event, action: string) => {
    const window = BrowserWindow.fromWebContents(event.sender);
    if (!window) return;
    if (action === "minimize") window.minimize();
    else if (action === "toggle-maximize") {
      if (window.isMaximized()) window.unmaximize();
      else window.maximize();
    } else if (action === "close") window.close();
  });
  ipcMain.handle("window:state", (event) => {
    const window = BrowserWindow.fromWebContents(event.sender);
    return { maximized: window?.isMaximized() ?? false };
  });
  ipcMain.handle("sync:archive-formats", () => request("/archive-formats"));
  ipcMain.handle("sync:location-entries", (_event, projectId: string, locationId: string) =>
    request(`/projects/${encodeURIComponent(projectId)}/locations/${encodeURIComponent(locationId)}/entries`,
      undefined, 30000));
  ipcMain.handle("sync:start-archive", (_event, projectId: string, input: ArchiveInput) =>
    request(`/projects/${encodeURIComponent(projectId)}/archives`, input));
  ipcMain.handle("sync:archive-job", (_event, jobId: string) =>
    request(`/archive-jobs/${encodeURIComponent(jobId)}`));
  ipcMain.handle("sync:cancel-archive", (_event, jobId: string) =>
    request(`/archive-jobs/${encodeURIComponent(jobId)}/cancel`, {}));
  ipcMain.handle("shell:reveal", (_event, path: string) => shell.openPath(path));
}

function createWindow() {
  const window = new BrowserWindow({
    width: 1200, height: 800, minWidth: 850, minHeight: 600,
    icon: join(app.getAppPath(), "build", "icon.png"),
    frame: false,
    show: false,
    backgroundColor: "#191214",
    webPreferences: {
      preload: join(__dirname, "../preload/index.js"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });
  const sendWindowState = () => window.webContents.send("window:state", { maximized: window.isMaximized() });
  window.on("maximize", sendWindowState);
  window.on("unmaximize", sendWindowState);
  window.webContents.setWindowOpenHandler(() => ({ action: "deny" }));
  window.webContents.on("will-navigate", (event) => event.preventDefault());
  window.once("ready-to-show", () => window.show());
  void window.loadFile(join(app.getAppPath(), "dist", "renderer", "index.html"));
}

app.whenReady().then(async () => {
  Menu.setApplicationMenu(null);
  registerHandlers();
  try {
    await startBackend();
  } catch (error) {
    console.error(error);
  }
  createWindow();
  if (app.isPackaged) {
    autoUpdater.autoDownload = true;
    autoUpdater.autoInstallOnAppQuit = true;
    const check = () => autoUpdater.checkForUpdatesAndNotify().catch((error: unknown) => console.error("update check failed", error));
    void check();
    setInterval(check, 4 * 60 * 60 * 1000);
  }
});
app.on("window-all-closed", () => app.quit());
app.on("before-quit", () => backend?.kill());
