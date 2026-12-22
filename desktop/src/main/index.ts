import { app, BrowserWindow, dialog, ipcMain } from "electron";
import { spawn, ChildProcess } from "node:child_process";
import { randomBytes } from "node:crypto";
import { join } from "node:path";
import { createInterface } from "node:readline";
import type { LocationInput } from "../shared/contracts";

let backend: ChildProcess | undefined;
let port: number | undefined;
const token = randomBytes(32).toString("hex");

async function startBackend(): Promise<void> {
  const backendDir = join(app.getAppPath(), "..", "backend");
  const python = process.env.SYNC_APP_PYTHON ?? join(
    backendDir, ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python",
  );
  backend = spawn(python, ["-m", "sync_app.api", "--database",
    join(app.getPath("userData"), "metadata.sqlite3")], {
    cwd: backendDir,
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

async function request(path: string, body?: unknown): Promise<unknown> {
  if (!port) throw new Error("Local engine is unavailable");
  const response = await fetch(`http://127.0.0.1:${port}${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal: AbortSignal.timeout(10000),
  });
  const result = await response.json();
  if (!response.ok) {
    throw new Error(typeof result.detail === "string" ? result.detail : "Request failed");
  }
  return result;
}

function registerHandlers() {
  ipcMain.handle("sync:health", () => request("/health"));
  ipcMain.handle("sync:projects", () => request("/projects"));
  ipcMain.handle("sync:create-project", (_event, name: string) => request("/projects", { name }));
  ipcMain.handle("sync:locations", (_event, id: string) =>
    request(`/projects/${encodeURIComponent(id)}/locations`));
  ipcMain.handle("sync:register-location", (_event, id: string, input: LocationInput) =>
    request(`/projects/${encodeURIComponent(id)}/locations`, input));
  ipcMain.handle("sync:pick-folder", async (event) => {
    const window = BrowserWindow.fromWebContents(event.sender);
    if (!window) return null;
    const result = await dialog.showOpenDialog(window, { properties: ["openDirectory"] });
    return result.canceled ? null : result.filePaths[0];
  });
}

function createWindow() {
  const window = new BrowserWindow({
    width: 1200, height: 800, minWidth: 850, minHeight: 600,
    show: false,
    backgroundColor: "#f6f7f9",
    webPreferences: {
      preload: join(__dirname, "../preload/index.js"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });
  window.webContents.setWindowOpenHandler(() => ({ action: "deny" }));
  window.webContents.on("will-navigate", (event) => event.preventDefault());
  window.once("ready-to-show", () => window.show());
  void window.loadFile(join(app.getAppPath(), "dist", "renderer", "index.html"));
}

app.whenReady().then(async () => {
  registerHandlers();
  try {
    await startBackend();
  } catch (error) {
    console.error(error);
  }
  createWindow();
});
app.on("window-all-closed", () => app.quit());
app.on("before-quit", () => backend?.kill());
