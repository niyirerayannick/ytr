/*
 * Starts the Django dev server for the Playwright PWA smoke suite.
 *
 * Uses an isolated SQLite database for browser fixtures. Never seed the
 * working database: the demo command can overwrite editorial records.
 */
const { spawnSync, spawn } = require("child_process");
const path = require("path");
const fs = require("fs");

const root = path.resolve(__dirname, "..");
const virtualenv = path.join(root, "venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
const python = process.env.YTR_PYTHON || (fs.existsSync(virtualenv) ? virtualenv : "python");
const fixtureDb = path.join(root, "test-results", "browser-fixtures.sqlite3");
fs.mkdirSync(path.dirname(fixtureDb), { recursive: true });
if (fs.existsSync(fixtureDb)) fs.unlinkSync(fixtureDb);
const fixtureEnv = { ...process.env, DATABASE_URL: `sqlite:///${fixtureDb.replace(/\\/g, "/")}` };

const port = process.env.YTR_E2E_PORT || "8799";

function run(args) {
  const result = spawnSync(python, ["manage.py", ...args], { cwd: root, stdio: "inherit", env: fixtureEnv, windowsHide: true });
  if (result.status !== 0) {
    process.exit(result.status || 1);
  }
}

run(["migrate", "--noinput"]);
run(["seed_demo_content", "--with-admin"]);

const server = spawn(python, ["manage.py", "runserver", `127.0.0.1:${port}`, "--noreload"], {
  cwd: root,
  stdio: "inherit",
  env: fixtureEnv,
  windowsHide: true,
});

server.on("exit", (code) => process.exit(code || 0));
process.on("SIGTERM", () => server.kill());
process.on("SIGINT", () => server.kill());
