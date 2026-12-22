const assert = require("node:assert/strict");
const { mkdirSync, writeFileSync } = require("node:fs");
const { join, resolve } = require("node:path");
const { app } = require("electron");

const temporary = process.env.SYNC_APP_SMOKE_DIR;
if (!temporary) throw new Error("Run the desktop smoke test through run-smoke.cjs");
const work = join(temporary, "work");
const backup = join(temporary, "backup");
mkdirSync(work);
mkdirSync(backup);
writeFileSync(join(work, "report.txt"), "new version");
writeFileSync(join(backup, "report.txt"), "old version");
writeFileSync(join(work, "new.txt"), "new file");
app.setPath("userData", temporary);
app.setAppPath(resolve(__dirname, ".."));
let exitCode = 1;

const timeout = setTimeout(() => {
  console.error("Desktop smoke test timed out");
  app.quit();
}, 30000);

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
          await until(() => button("Compare"), "enabled compare button");
          button("Compare").click();
          await until(() => document.querySelector(".comparison-table")?.textContent.includes("report.txt"), "comparison table");
          const differences = document.querySelector(".comparison-table").textContent;
          return {
            health: health.status,
            count: locations.length,
            roles: locations.map(location => location.role).sort(),
            visible: document.body.textContent.includes("Desktop smoke project"),
            snapshots: (await window.sync.snapshots(project.id)).length,
            differences,
          };
        })()
      `);
      assert.equal(state.health, "ready");
      assert.equal(state.count, 2);
      assert.deepEqual(state.roles, ["backup", "working"]);
      assert.equal(state.visible, true);
      assert.equal(state.snapshots, 2);
      assert.match(state.differences, /Modified/);
      assert.match(state.differences, /new\.txt/);
      assert.match(state.differences, /Left only|Right only/);
      console.log("Desktop smoke passed: project, location forms, duplicate rejection, scans and comparison.");
      exitCode = 0;
    } catch (error) {
      console.error(error);
    } finally {
      app.quit();
    }
  });
});

require("../dist/main/main/index.js");
