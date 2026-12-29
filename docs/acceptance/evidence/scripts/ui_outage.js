const fs = require("fs"), path = require("path"), cp = require("child_process"), A = path.resolve(__dirname, "..");
const { chromium } = require(path.join(A, "src/frontend/node_modules/@playwright/test"));
const env = fs.readFileSync(path.join(A, "src/backend/.env"), "utf8");
const tok = Object.fromEntries(env.match(/^SENTINEL_API_TOKENS=(.*)$/m)[1].trim().split(",").map((e) => e.split(":")).map(([, r, t]) => [r, t]));
const PG = "C:/Program Files/PostgreSQL/17/bin/pg_ctl.exe";
const pg = (...a) => cp.spawnSync(PG, ["-D", path.join(A, "pgdata"), ...a], { stdio: "ignore" }).status;
const stack = (...a) => cp.spawnSync("python", [path.join(A, "scripts/stack.py"), ...a], { stdio: "ignore" }).status;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const code = async (u, o) => { try { return (await fetch(u, { ...o, signal: AbortSignal.timeout(20000) })).status; } catch (e) { return "no response"; } };
const ingest = (title) => fetch("http://127.0.0.1:8000/api/v1/ingest", { method: "POST", signal: AbortSignal.timeout(20000),
  headers: { Authorization: `Bearer ${tok.ingest}`, "Content-Type": "application/json" },
  body: JSON.stringify({ source: "generic", alert: { timestamp: new Date().toISOString(), title, severity: "medium", host: "o1" } }) });
const log = (k, v) => console.log(`${new Date().toISOString().slice(11, 19)}  ${k}: ${typeof v === "string" ? v : JSON.stringify(v)}`);
(async () => {
  const browser = await chromium.launch({ channel: "msedge", headless: true });
  const page = await browser.newPage({ viewport: { width: 1360, height: 900 } });
  const text = async () => (await page.locator("main").innerText()).replace(/\s+/g, " ").slice(0, 330);
  const shot = (n) => page.screenshot({ path: path.join(A, "shots", n + ".png"), fullPage: true });
  await page.goto("http://127.0.0.1:3000/login");
  await page.getByLabel("API token").fill(tok.analyst);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("navigation", { name: "Main" }).waitFor(); await sleep(3000);

  // loading state
  await page.route("**/api/sentinel/**", async (r) => { await sleep(3000); await r.continue().catch(() => {}); });
  await page.goto("http://127.0.0.1:3000/"); await sleep(1000); log("loading state", await text()); await shot("15-loading");
  await page.unroute("**/api/sentinel/**"); await sleep(4000);

  // database outage in the middle of an investigation
  fs.writeFileSync(path.join(A, "model_mode.txt"), "slow:8");
  const sent = await (await ingest("R2 database lost during investigation")).json();
  await sleep(2000); log("pg stop", pg("stop", "-m", "fast"));
  await sleep(8000);
  log("healthz during outage", await code("http://127.0.0.1:8000/healthz"));
  log("readyz during outage", await code("http://127.0.0.1:8000/readyz"));
  try { const r = await ingest("R3 sent during outage"); log("ingest during outage", `${r.status} ${(await r.text()).slice(0, 160)}`); }
  catch (e) { log("ingest during outage", "no response: " + e.name); }
  await sleep(6000); log("dashboard during outage", await text()); await shot("16-database-down");
  fs.writeFileSync(path.join(A, "model_mode.txt"), "ok");
  log("pg start", pg("start", "-l", path.join(A, "logs/postgres.log"))); await sleep(15000);
  log("readyz after", await code("http://127.0.0.1:8000/readyz"));
  const after = await (await fetch(`http://127.0.0.1:8000/api/v1/cases/${sent.case_id}`, { headers: { Authorization: `Bearer ${tok.viewer}` } })).json();
  log("interrupted case 15 s after the database returned", { status: after.status, attempts: after.attempts, last_error: after.last_error });
  const fresh = await (await ingest("R4 after database returned")).json(); await sleep(8000);
  log("new alert after recovery", (await (await fetch(`http://127.0.0.1:8000/api/v1/cases/${fresh.case_id}`, { headers: { Authorization: `Bearer ${tok.viewer}` } })).json()).status);
  fs.writeFileSync(path.join(A, "logs/db_outage_case.txt"), sent.case_id);

  // API stopped: stale page, then a fresh page
  await page.goto("http://127.0.0.1:3000/", { waitUntil: "networkidle" });
  log("stop api", stack("stop", "api")); await sleep(12000);
  log("open command centre while API is down (stale data kept?)", await text()); await shot("17-api-down-stale");
  await page.getByRole("link", { name: "Providers" }).first().click(); await sleep(4000);
  log("providers page while API is down", await text()); await shot("18-api-down-fresh");
  await browser.close();
})();
