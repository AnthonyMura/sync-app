const { spawnSync } = require("node:child_process");
const { mkdtempSync, rmSync } = require("node:fs");
const { tmpdir } = require("node:os");
const { dirname, join, resolve } = require("node:path");
const electron = require("electron");

const temporary = mkdtempSync(join(tmpdir(), "sync-app-smoke-"));
const environment = { ...process.env, SYNC_APP_SMOKE_DIR: temporary };
delete environment.ELECTRON_RUN_AS_NODE;
let status = 1;
try {
  const result = spawnSync(electron, [join(__dirname, "smoke.cjs")], {
    env: environment,
    stdio: "inherit",
    windowsHide: true,
    timeout: 60000,
  });
  if (result.error) console.error(result.error);
  status = result.status ?? 1;
} finally {
  if (dirname(resolve(temporary)) === resolve(tmpdir())) {
    rmSync(temporary, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
  }
}
process.exitCode = status;
