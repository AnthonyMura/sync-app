const assert = require("node:assert/strict");
const { mkdirSync, writeFileSync, readFileSync, existsSync } = require("node:fs");
const { join, resolve } = require("node:path");
const { app, dialog } = require("electron");

const temporary = process.env.SYNC_APP_SMOKE_DIR;
if (!temporary) throw new Error("Run the desktop smoke test through run-smoke.cjs");
const work = join(temporary, "work");
const backup = join(temporary, "backup");
mkdirSync(work);
mkdirSync(backup);
writeFileSync(join(work, "report.txt"), "new version");
writeFileSync(join(backup, "report.txt"), "old version");
writeFileSync(join(work, "new.txt"), "new file");
writeFileSync(join(work, "versioned.txt"), "latest version");
writeFileSync(join(backup, "versioned.txt"), "previous version");
writeFileSync(join(backup, "backup-only.txt"), "preserve");
const restored = join(temporary, "restored.txt");
const exportedManifest = join(temporary, "exported.json");
const saveTargets = [restored, exportedManifest];
dialog.showSaveDialog = async () => ({ canceled: false, filePath: saveTargets.shift() });
dialog.showOpenDialog = async () => ({ canceled: false, filePaths: [exportedManifest] });
const slow = join(temporary, "slow");
for (let index = 0; index < 3000; index++) {
  const directory = join(slow, `d${index % 10}`);
  mkdirSync(directory, { recursive: true });
  writeFileSync(join(directory, `f${index}.txt`), "x".repeat(2048));
}
app.setPath("userData", temporary);
app.setAppPath(resolve(__dirname, ".."));
let exitCode = 1;

const timeout = setTimeout(() => {
  console.error("Desktop smoke test timed out");
  app.quit();
}, 45000);

app.on("will-quit", () => {
  clearTimeout(timeout);
  app.exit(exitCode);
});

app.once("browser-window-created", (_event, window) => {
  // The smoke test exercises the real window and preload without showing it.
  window.show = () => {};
  window.webContents.once("did-finish-load", async () => {
    try {
      const state = await window.webContents.executeJavaScript(`
        (async () => {
          const health = await window.sync.health();
          const until = async (condition, description) => {
            for (let attempt = 0; attempt < 50; attempt++) {
              if (condition()) return;
              await new Promise(resolve => setTimeout(resolve, 100));
            }
            throw new Error("Renderer did not show: " + description);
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
          await until(() => button("Create project"), "enabled Create project button");
          button("Create project").click();
          await until(() => form(), "project form");
          setInput(form().querySelector("input"), "Desktop smoke project");
          button("Save", form()).click();
          await until(() => document.querySelector("h1")?.textContent === "Desktop smoke project",
            "created project");
          const project = (await window.sync.projects())[0];

          async function addLocation(name, root, role, expectedError) {
            button("Add location").click();
            await until(() => form()?.querySelectorAll("input").length === 2, "location form");
            const [nameInput, rootInput] = form().querySelectorAll("input");
            setInput(nameInput, name);
            setInput(rootInput, root);
            const select = form().querySelector("select");
            select.value = role;
            select.dispatchEvent(new Event("change", { bubbles: true }));
            button("Save", form()).click();
            if (expectedError) {
              await until(() => form()?.querySelector("[role=alert]")?.textContent.includes(expectedError),
                "duplicate-location error");
              button("Cancel", form()).click();
            } else {
              await until(() => !form() && document.body.textContent.includes(name), "saved " + name);
            }
          }
          await addLocation("Working", ${JSON.stringify(work)}, "working");
          await addLocation("Local backup", ${JSON.stringify(backup)}, "backup");
          await addLocation("Duplicate", ${JSON.stringify(work)}, "other", "overlaps");
          const locations = await window.sync.locations(project.id);
          await until(() => document.querySelector('button[aria-label="Scan Working"]:not(:disabled)'), "working scan button");
          document.querySelector('button[aria-label="Scan Working"]').click();
          await until(() => document.querySelectorAll(".snapshot-row").length === 1, "working snapshot");
          document.querySelector('button[aria-label="Scan Local backup"]').click();
          await until(() => document.querySelectorAll(".snapshot-row").length === 2, "backup snapshot");
          clickTab("Compare & sync");
          await until(() => button("Compare"), "enabled compare button");
          button("Compare").click();
          await until(() => document.querySelector(".comparison-table")?.textContent.includes("report.txt"), "comparison table");
          const differences = document.querySelector(".comparison-table").textContent;
          await until(() => document.querySelector('input[aria-label="Select report.txt"]'), "copy selection");
          document.querySelector('input[aria-label="Select report.txt"]').click();
          await until(() => button("Preview selected (1)"), "manual preview button");
          button("Preview selected (1)").click();
          await until(() => button("Execute copy plan"), "reviewed copy plan");
          const preview = document.querySelector(".plan-table").textContent;
          button("Execute copy plan").click();
          await until(() => document.querySelector(".plan-header .badge")?.textContent === "completed", "manual copy result");
          await until(() => button("Preview versioned backup"), "versioned preview button");
          button("Preview versioned backup").click();
          await until(() => button("Execute versioned backup"), "reviewed versioned plan");
          button("Execute versioned backup").click();
          await until(() => document.querySelector(".plan-header .badge")?.textContent === "completed" &&
            document.querySelector(".version-item")?.textContent.includes("versioned.txt"), "versioned copy result");
          await until(() => button("Preview update (3)"), "update preview button");
          button("Preview update (3)").click();
          await until(() => button("Execute copy plan"), "reviewed update plan");
          button("Execute copy plan").click();
          await until(() => document.querySelector(".plan-header .badge")?.textContent === "completed", "update copy result");
          await until(() => button("Scan destination"), "post-copy scan button");
          button("Scan destination").click();
          await until(() => document.querySelectorAll(".snapshot-row").length === 3, "new destination snapshot");
          const currentSnapshots = await window.sync.snapshots(project.id);
          const currentBackup = currentSnapshots.find(item => item.location_id === locations.find(location => location.name === "Local backup").id);
          const rightSelect = document.querySelector('select[aria-label="Right snapshot"]');
          rightSelect.value = currentBackup.id;
          rightSelect.dispatchEvent(new Event("change", { bubbles: true }));
          button("Compare").click();
          await until(() => {
            const text = document.querySelector(".comparison-table")?.textContent ?? "";
            return text.includes("backup-only.txt") && !text.includes("report.txt") && !text.includes("new.txt");
          }, "post-copy comparison");
          const afterSync = document.querySelector(".comparison-table").textContent;
          await until(() => button("Preview mirror"), "mirror preview button");
          button("Preview mirror").click();
          await until(() => button("Execute mirror plan"), "reviewed mirror plan");
          const mirrorPreview = document.querySelector(".plan-table").textContent;
          button("Execute mirror plan").click();
          await until(() => document.querySelector(".plan-header .badge")?.textContent === "completed" &&
            [...document.querySelectorAll(".version-item")].some(row => row.textContent.includes("backup-only.txt")), "mirror result and saved version");
          const versionRow = [...document.querySelectorAll(".version-item")]
            .find(row => row.textContent.includes("versioned.txt"));
          button("Restore as…", versionRow).click();
          await until(() => document.querySelector("[role=status]")?.textContent.includes("restored") ||
            document.body.textContent.includes("Saved version restored as a new file"), "restored version");
          const exportedSnapshot = currentSnapshots[0];
          await window.sync.exportSnapshot(project.id, exportedSnapshot.id);
          const imported = await window.sync.importSnapshot();
          const slowLocation = await window.sync.registerLocation(project.id,
            { name: "Slow folder", root: ${JSON.stringify(slow)}, role: "other" });
          const job = await window.sync.startScan(project.id, slowLocation.id);
          await window.sync.cancelScan(job.id);
          let finalJob = null;
          for (let attempt = 0; attempt < 50; attempt++) {
            finalJob = await window.sync.scanJob(job.id);
            if (["cancelled", "failed", "completed"].includes(finalJob.status)) break;
            await new Promise(resolve => setTimeout(resolve, 100));
          }
          if (finalJob.status !== "cancelled") throw new Error("Expected a cancelled scan, got " + finalJob.status);
          const snapshotsAfter = (await window.sync.snapshots(project.id)).length;
          const plans = await window.sync.plans(project.id);
          return {
            health: health.status,
            count: locations.length,
            roles: locations.map(location => location.role).sort(),
            visible: document.body.textContent.includes("Desktop smoke project"),
            snapshots: currentSnapshots.length,
            differences,
            preview,
            afterSync,
            mirrorPreview,
            plans: plans.map(plan => ({ status: plan.status, mode: plan.mode })),
            cancelled: finalJob.status,
            importedId: imported ? imported.id : null,
            exportedSnapshotId: exportedSnapshot.id,
            snapshotsAfter,
          };
        })()
      `);
      assert.equal(state.health, "ready");
      assert.equal(state.count, 2);
      assert.deepEqual(state.roles, ["backup", "working"]);
      assert.equal(state.visible, true);
      assert.equal(state.snapshots, 3);
      assert.match(state.differences, /Modified/);
      assert.match(state.differences, /new\.txt/);
      assert.match(state.differences, /Left only|Right only/);
      assert.match(state.preview, /Replace file/);
      assert.doesNotMatch(state.afterSync, /Modified|report\.txt|new\.txt/);
      assert.match(state.mirrorPreview, /Remove file/);
      assert.match(state.mirrorPreview, /backup-only\.txt/);
      assert.deepEqual(state.plans, [
        { status: "completed", mode: "mirror" }, { status: "completed", mode: "update" },
        { status: "completed", mode: "versioned" }, { status: "completed", mode: "manual" },
      ]);
      assert.equal(readFileSync(join(backup, "report.txt"), "utf8"), "new version");
      assert.equal(readFileSync(join(backup, "new.txt"), "utf8"), "new file");
      assert.equal(readFileSync(join(backup, "versioned.txt"), "utf8"), "latest version");
      assert.equal(existsSync(join(backup, "backup-only.txt")), false);
      assert.equal(readFileSync(restored, "utf8"), "previous version");
      assert.equal(state.cancelled, "cancelled");
      assert.equal(state.importedId, state.exportedSnapshotId);
      assert.equal(state.snapshotsAfter, 3);
      const manifest = JSON.parse(readFileSync(exportedManifest, "utf8"));
      assert.equal(manifest.schema_version, 1);
      assert.equal(manifest.hash_algorithm, "blake3");
      console.log("Desktop smoke passed: selective copy, update, versioned backup, mirror, version restoration, manifest export/import and scan cancellation.");
      exitCode = 0;
    } catch (error) {
      console.error(error);
    } finally {
      app.quit();
    }
  });
});

require("../dist/main/main/index.js");
