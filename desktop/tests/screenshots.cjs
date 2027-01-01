// README screenshots for Sync App.
// Run with: node desktop/tests/screenshots.cjs
//
// This file is dual-mode. Under plain Node it acts as the driver: it builds
// sample folders in a temp directory, spawns Electron on this same file and
// verifies the resulting PNGs. Under Electron it acts as the app harness: it
// points userData at the temp directory, loads the built app, drives the real
// UI (project, locations, scans, compare, export) and captures the window.

const { spawnSync } = require("node:child_process");
const { mkdirSync, mkdtempSync, rmSync, statSync, writeFileSync } = require("node:fs");
const { tmpdir } = require("node:os");
const { dirname, join, resolve } = require("node:path");

const SHOTS = resolve(__dirname, "..", "..", "docs", "screenshots");
const SHOT_NAMES = ["00-welcome.png", "01-locations.png", "02-snapshots.png", "03-compare.png", "04-export.png"];
const MIN_PNG_BYTES = 20 * 1024;

if (process.versions.electron) runApp();
else runDriver();

function buildSamples(temporary) {
  const working = join(temporary, "working");
  const backup = join(temporary, "backup");
  const put = (base, relative, content) => {
    const target = join(base, relative);
    mkdirSync(dirname(target), { recursive: true });
    writeFileSync(target, content);
  };
  const readme = "# Website assets\n\nShared source files for the marketing site refresh.\n";
  const todo = Array.from({ length: 42 }, (_, index) =>
    `${index + 1}. Review section ${index + 1} of the landing page copy`).join("\n") + "\n";
  const paragraph = "The refresh focuses on faster load times and clearer calls to action.\n\n";
  put(working, "README.md", readme);
  put(backup, "README.md", readme);
  put(working, "notes/todo.txt", todo);
  put(backup, "notes/todo.txt", todo);
  put(working, "report/q4-summary.md", "# Q4 summary\n\n" + paragraph.repeat(60));
  put(backup, "report/q4-summary.md", "# Q4 summary (draft)\n\n" + paragraph.repeat(30));
  put(working, "assets/logo.svg",
    '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64"><circle cx="32" cy="32" r="30" fill="#4f8cff"/></svg>\n');
  put(working, "exports/bundle.js", "/* production bundle */\n" + "x".repeat(1_400_000));
  put(backup, "archive/old-invoice.txt", "Invoice 2024-118 — archived, do not edit.\n");
}

function runDriver() {
  mkdirSync(SHOTS, { recursive: true });
  const temporary = mkdtempSync(join(tmpdir(), "sync-app-shots-"));
  buildSamples(temporary);
  const environment = { ...process.env, SYNC_APP_SHOTS_DIR: temporary };
  delete environment.ELECTRON_RUN_AS_NODE;
  let status = 1;
  try {
    const electron = require("electron");
    const result = spawnSync(electron, [__filename], {
      env: environment, stdio: "inherit", windowsHide: true, timeout: 150000,
    });
    if (result.error) console.error(result.error);
    status = result.status ?? 1;
  } finally {
    if (dirname(resolve(temporary)) === resolve(tmpdir())) {
      rmSync(temporary, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
    }
  }
  let ok = status === 0;
  for (const name of SHOT_NAMES) {
    const file = join(SHOTS, name);
    try {
      const size = statSync(file).size;
      const good = size > MIN_PNG_BYTES;
      if (!good) ok = false;
      console.log(`${good ? "OK  " : "FAIL"} ${file} (${size} bytes)`);
    } catch {
      ok = false;
      console.log(`FAIL ${file} (missing)`);
    }
  }
  process.exitCode = ok ? 0 : 1;
}

const PRELUDE = `
  const sleep = (ms) => new Promise(resolve => setTimeout(resolve, ms));
  const until = async (condition, description, attempts = 150) => {
    for (let attempt = 0; attempt < attempts; attempt++) {
      if (condition()) return;
      await sleep(100);
    }
    throw new Error("UI did not reach: " + description);
  };
  const button = (text, parent = document) => [...parent.querySelectorAll("button")]
    .find(item => item.textContent.trim() === text && !item.disabled);
  const clickTab = (name) => {
    const tab = [...document.querySelectorAll("button.tab")].find(item => item.textContent.trim() === name);
    if (!tab) throw new Error("Missing tab: " + name);
    tab.click();
  };
  const setInput = (input, value) => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(input, value);
    input.dispatchEvent(new Event("input", { bubbles: true }));
  };
  const form = () => document.querySelector("form");
`;

function runApp() {
  const { app } = require("electron");
  const temporary = process.env.SYNC_APP_SHOTS_DIR;
  if (!temporary) throw new Error("Run the screenshot script through the Node driver (node desktop/tests/screenshots.cjs)");
  app.setPath("userData", join(temporary, "userdata"));
  app.setAppPath(resolve(__dirname, ".."));
  mkdirSync(SHOTS, { recursive: true });

  const working = join(temporary, "working");
  const backup = join(temporary, "backup");
  const projectName = "Website assets";
  const workingName = "Laptop working copy";
  const backupName = "Backup drive";

  let exitCode = 1;
  const timeout = setTimeout(() => {
    console.error("Screenshot run timed out");
    app.quit();
  }, 100000);
  app.on("will-quit", () => {
    clearTimeout(timeout);
    app.exit(exitCode);
  });

  app.once("browser-window-created", (_event, win) => {
    win.setSize(1400, 900);
    win.center();
    win.webContents.once("did-finish-load", async () => {
      const run = (script) => win.webContents.executeJavaScript("(async () => {" + PRELUDE + script + "})()");
      const capture = async (name) => {
        await new Promise(resolve => setTimeout(resolve, 500));
        const image = await win.capturePage();
        writeFileSync(join(SHOTS, name), image.toPNG());
        console.log("captured " + name);
      };
      try {
        // Backend readiness (same signal the smoke test uses), then reveal the workspace bar.
        const health = await run(`
          for (let attempt = 0; attempt < 300; attempt++) {
            try {
              const value = await window.sync.health();
              if (value && value.status === "ready") return value.device?.name ?? "engine";
            } catch {}
            await sleep(200);
          }
          throw new Error("Backend never became ready");
        `);
        console.log("backend ready on device: " + health);
        await run(`
          await until(() => button("Create project"), "enabled Create project button");
          const grip = document.querySelector(".zen-grip");
          if (grip) grip.click();
          await until(() => {
            const bar = document.querySelector("header.topbar");
            return bar && !bar.classList.contains("hidden");
          }, "workspace bar visible");
        `);
        await capture("00-welcome.png");

        // Project + two locations, seeded through the real modals.
        const seeded = await run(`
          button("Create project").click();
          await until(() => form(), "project form");
          setInput(form().querySelector("input"), ${JSON.stringify(projectName)});
          button("Save", form()).click();
          await until(() => document.querySelector("h1")?.textContent === ${JSON.stringify(projectName)}, "project created");
          async function addLocation(name, root, role) {
            button("Add location").click();
            await until(() => form()?.querySelectorAll("input").length === 2, "location form");
            const [nameInput, rootInput] = form().querySelectorAll("input");
            setInput(nameInput, name);
            setInput(rootInput, root);
            const select = form().querySelector("select");
            select.value = role;
            select.dispatchEvent(new Event("change", { bubbles: true }));
            button("Save", form()).click();
            await until(() => !form() && document.body.textContent.includes(name), "saved " + name);
          }
          await addLocation(${JSON.stringify(workingName)}, ${JSON.stringify(working)}, "working");
          await addLocation(${JSON.stringify(backupName)}, ${JSON.stringify(backup)}, "backup");
          const project = (await window.sync.projects())[0];
          const locations = await window.sync.locations(project.id);
          return {
            projectId: project.id,
            workingId: locations.find(item => item.name === ${JSON.stringify(workingName)}).id,
            snapshots: 0,
          };
        `);
        console.log("seeded project " + projectName + " with two locations");

        // Scan both folders through the real Scan buttons.
        await run(`
          await until(() => document.querySelector('button[aria-label="Scan ${workingName}"]:not(:disabled)'), "working scan button");
          document.querySelector('button[aria-label="Scan ${workingName}"]').click();
          await until(() => document.querySelectorAll(".snapshot-row").length === 1, "first snapshot");
          document.querySelector('button[aria-label="Scan ${backupName}"]').click();
          await until(() => document.querySelectorAll(".snapshot-row").length === 2, "second snapshot");
          await until(() => [...document.querySelectorAll(".snapshot-row .badge")]
            .every(badge => badge.textContent === "Complete"), "complete badges");
        `);
        await capture("01-locations.png");

        clickAndSettle(run, "Snapshots");
        await capture("02-snapshots.png");

        clickAndSettle(run, "Compare & sync");
        const compared = await run(`
          await until(() => button("Compare"), "enabled compare button");
          button("Compare").click();
          await until(() => document.querySelector(".comparison-table")?.textContent.includes("q4-summary.md"), "comparison table");
          const text = document.querySelector(".comparison-table").textContent;
          return { rows: document.querySelectorAll(".comparison-table tbody tr").length, modified: text.includes("Modified") };
        `);
        console.log("compare rows: " + compared.rows + ", modified: " + compared.modified);
        await run(`document.querySelector(".comparison-result")?.scrollIntoView({ block: "start" }); await sleep(250);`);
        await capture("03-compare.png");

        clickAndSettle(run, "Export");
        // The entry checklist only renders under the "Selected entries" scope.
        const exported = await run(`
          const select = document.querySelector('select[aria-label="Export location"]');
          await until(() => select && [...select.options].some(option => option.value), "export location options");
          Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value").set.call(select, ${JSON.stringify(seeded.workingId)});
          select.dispatchEvent(new Event("change", { bubbles: true }));
          const scope = [...document.querySelectorAll("button.seg-btn")].find(item => item.textContent.trim() === "Selected entries");
          scope.click();
          let failed = "";
          try {
            await until(() => document.querySelectorAll(".entry-row").length > 0, "entry checklist", 100);
            const boxes = [...document.querySelectorAll(".entry-row input[type=checkbox]")];
            if (boxes.length < 2) throw new Error("not enough entries: " + boxes.length);
            boxes[0].click();
            boxes[1].click();
            await until(() => document.body.textContent.includes("2 selected"), "two entries selected");
          } catch (error) {
            failed = error.message;
          }
          return {
            failed,
            selectValue: select.value,
            entries: document.querySelectorAll(".entry-row").length,
            alert: [...document.querySelectorAll('[role=alert], .error')].map(item => item.textContent).join(" | "),
          };
        `);
        if (exported.failed) throw new Error("Export tab failed: " + exported.failed + " (select=" + exported.selectValue + ", entries=" + exported.entries + ", alert=" + exported.alert + ")");
        console.log("export checklist entries: " + exported.entries);
        await capture("04-export.png");

        exitCode = 0;
        console.log("Screenshots saved to " + SHOTS);
      } catch (error) {
        console.error(error);
      } finally {
        app.quit();
      }
    });
  });

  require("../dist/main/main/index.js");
}

function clickAndSettle(run, tab) {
  return run(`clickTab(${JSON.stringify(tab)}); await sleep(250);`).catch(error => {
    throw new Error("Tab switch failed (" + tab + "): " + error.message);
  });
}