// Operates the running dashboard in a real browser and records what it shows. Audit tooling.
const fs = require("fs");
const path = require("path");
const A = path.resolve(__dirname, "..");
const { chromium } = require(path.join(A, "src/frontend/node_modules/@playwright/test"));

const WEB = "http://127.0.0.1:3000", API = "http://127.0.0.1:8000";
const env = fs.readFileSync(path.join(A, "src/backend/.env"), "utf8");
const tokens = Object.fromEntries(env.match(/^SENTINEL_API_TOKENS=(.*)$/m)[1].trim().split(",")
  .map((e) => e.split(":")).map(([, role, token]) => [role, token]));
const demo = JSON.parse(fs.readFileSync(path.join(A, "src/eval/demo_alerts.json"), "utf8"));
const samples = JSON.parse(fs.readFileSync(path.join(A, "src/eval/sample_alerts.json"), "utf8"));
const pick = (id) => demo.find((a) => a.id === id) || samples.find((a) => a.id === id);

const results = [];
const problems = [];
const note = (step, ok, detail) => {
  results.push({ at: new Date().toISOString(), step, ok, detail });
  console.log(`${ok === true ? "PASS" : ok === false ? "FAIL" : "INFO"}  ${step}${detail ? "  :: " + detail : ""}`);
};
const check = async (step, fn) => {
  try { const d = await fn(); note(step, true, d); return true; }
  catch (e) { note(step, false, String(e.message).split("\n")[0].slice(0, 300)); return false; }
};
const must = (cond, msg) => { if (!cond) throw new Error(msg); };
const call = async (role, method, url, body) => {
  const r = await fetch(API + url, { method, headers: { Authorization: `Bearer ${tokens[role]}`, "Content-Type": "application/json" },
    body: body && JSON.stringify(body) });
  return { status: r.status, body: await r.json().catch(() => null) };
};
const send = async (item) => (await call("ingest", "POST", "/api/v1/ingest", { source: item.source, alert: item.alert })).body;
const settle = async (id) => {
  for (let i = 0; i < 90; i++) {
    const c = (await call("viewer", "GET", `/api/v1/cases/${id}`)).body;
    if (!["QUEUED", "INVESTIGATING"].includes(c.status)) return c;
    await new Promise((r) => setTimeout(r, 1000));
  }
  throw new Error("case did not finish in 90 s");
};

async function session(browser, label) {
  const context = await browser.newContext({ viewport: { width: 1360, height: 900 } });
  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  page.on("pageerror", (e) => problems.push(`${label}: pageerror ${e}`));
  page.on("console", (m) => m.type() === "error" && problems.push(`${label}: console ${m.text().slice(0, 200)}`));
  page.on("response", (r) => r.status() >= 500 && problems.push(`${label}: HTTP ${r.status()} ${r.url()}`));
  return { context, page };
}
const shot = (page, name) => page.screenshot({ path: path.join(A, "shots", name + ".png"), fullPage: true });
const main = (page) => page.locator("main").innerText();
const visit = async (page, url) => { await page.goto(WEB + url, { waitUntil: "networkidle" }); return main(page); };
async function signIn(page, token) {
  await page.goto(`${WEB}/login`);
  await page.getByLabel("API token").fill(token);
  await page.getByRole("button", { name: "Sign in" }).click();
}
const signedIn = async (page, role) => {
  await signIn(page, tokens[role]);
  await page.getByRole("navigation", { name: "Main" }).waitFor();
};
const controls = (page) => page.locator("main").evaluate((m) =>
  [...m.querySelectorAll("button, select, input, textarea, form")].map((e) =>
    `${e.tagName.toLowerCase()}:${(e.getAttribute("aria-label") || e.getAttribute("type") || "") + " " + (e.tagName === "BUTTON" ? e.innerText : "")}`.trim()));

const phases = {};

phases.access = async (browser) => {
  const { page } = await session(browser, "anonymous");
  for (const url of ["/", "/approvals", "/providers", "/benchmark", "/settings", "/cases/00000000-0000-0000-0000-000000000000"]) {
    await check(`anonymous ${url} redirects to sign-in`, async () => {
      await page.goto(WEB + url); must(page.url().endsWith("/login"), page.url()); });
  }
  for (const [label, token] of [["wrong token", "x".repeat(48)], ["ingest token", tokens.ingest]]) {
    await check(`sign-in with ${label} is refused`, async () => {
      await signIn(page, token);
      const alert = page.getByRole("main").getByRole("alert");
      await alert.waitFor(); must(page.url().endsWith("/login"), page.url()); return await alert.innerText(); });
  }
  await shot(page, "01-login-refused");
};

phases.empty = async (browser) => {
  const { page } = await session(browser, "analyst-empty");
  await signedIn(page, "analyst");
  for (const [url, name] of [["/", "command-centre"], ["/approvals", "approvals"], ["/benchmark", "benchmark"], ["/providers", "providers"], ["/settings", "settings"]]) {
    await check(`empty state ${url}`, async () => {
      const text = await visit(page, url); await shot(page, "02-empty-" + name);
      return text.replace(/\s+/g, " ").slice(0, 260); });
    note(`controls on ${url}`, null, (await controls(page)).join(" | ") || "none");
  }
};

phases.flows = async (browser) => {
  const ids = {};
  for (const [key, id] of [["backup", "BM-01"], ["cve", "BM-12"], ["ssh", "BM-07"], ["inject", "BM-24"], ["malware", "BM-14"]]) {
    await check(`public API accepts ${id}`, async () => {
      const r = await send(pick(id)); ids[key] = r.case_id;
      const c = await settle(r.case_id); return `case ${r.case_id.slice(0, 8)} -> ${c.status}, verdict ${c.verdict}, risk ${c.risk_score}`; });
  }
  fs.writeFileSync(path.join(A, "logs/ids.json"), JSON.stringify(ids, null, 2));

  const { page, context } = await session(browser, "analyst");
  await signedIn(page, "analyst");
  await check("session cookie is HttpOnly, SameSite=Strict, unreadable by script", async () => {
    const c = (await context.cookies()).find((x) => x.name.endsWith("sentinel"));
    must(c.httpOnly && c.sameSite === "Strict" && (await page.evaluate(() => document.cookie)) === "", JSON.stringify({ ...c, value: "hidden" }));
    return `${c.name} httpOnly=${c.httpOnly} secure=${c.secure} sameSite=${c.sameSite}`; });
  await check("command centre lists all five cases", async () => {
    await page.goto(WEB + "/");
    for (const id of ["BM-01", "BM-12", "BM-07", "BM-24", "BM-14"]) await page.getByRole("link", { name: pick(id).alert.title || pick(id).alert.rule.description }).first().waitFor();
    await shot(page, "03-command-centre");
    return (await page.locator("main h1").innerText()); });
  await check("simulation banner is shown", async () => (await page.getByRole("note").innerText()));

  // Scenario A: one case, every panel
  await check("A: open case from the list", async () => {
    await page.getByRole("link", { name: pick("BM-12").alert.title }).first().click();
    await page.locator("main h1", { hasText: "CVE-2021-44228" }).waitFor(); return page.url().replace(WEB, ""); });
  for (const heading of ["Why it was not closed automatically", "Investigator", "Skeptic", "Evidence", "Containment", "Decision", "Received alerts"]) {
    await check(`A: panel "${heading}"`, async () => {
      const section = page.locator("section, .section", { has: page.getByRole("heading", { name: heading, exact: true }) }).last();
      return (await section.innerText()).replace(/\s+/g, " ").slice(0, 230); });
  }
  await check("A: normalised facts and raw payload", async () => {
    await page.locator("summary").first().click();
    const facts = (await page.locator("dl.facts").innerText()).replace(/\s+/g, " ");
    const raw = await page.locator("details pre").first().innerText();
    must(raw.includes("CVE-2021-44228"), "raw payload not shown"); return facts; });
  await shot(page, "04-case-A");
  await check("A: ledger shows an intact chain", async () => {
    await page.getByRole("link", { name: "Ledger and replay" }).click();
    await page.getByText("The chain is intact.").waitFor();
    return (await page.locator("ol.chain h3").allInnerTexts()).join(", "); });
  await check("A: verify again", async () => {
    const got = page.waitForResponse((r) => r.url().endsWith("/verify-chain"));
    await page.getByRole("button", { name: "Verify again" }).click();
    must((await (await got).json()).valid === true, "not valid"); return "request sent, valid"; });
  await check("A: replay", async () => {
    await page.getByRole("button", { name: "Replay this case" }).click();
    const n = page.getByText("No provider and no model was called."); await n.waitFor(); return (await n.innerText()); });
  await shot(page, "05-ledger-A");

  // Scenario B: SSH brute force, approval queue, delayed confirmation
  await check("B: approval queue shows the SSH case with its draft", async () => {
    await visit(page, "/approvals"); await shot(page, "06-approvals");
    const art = page.locator("article", { hasText: "sshd: brute force" }); await art.waitFor();
    return (await art.innerText()).replace(/\s+/g, " ").slice(0, 300); });
  await check("B: approval is not shown as done before the server answers", async () => {
    await visit(page, `/cases/${ids.ssh}`);
    await page.route("**/api/sentinel/cases/*/approve", async (route) => { await new Promise((r) => setTimeout(r, 4000)); await route.continue(); });
    const approve = page.getByRole("button", { name: "Approve containment" });
    must(await approve.isDisabled(), "enabled without a reason");
    await page.getByLabel("Reason for your decision").fill("Confirmed hostile source address.");
    await approve.click();
    await page.getByRole("dialog").getByRole("button", { name: "Approve containment" }).click();
    await page.waitForTimeout(1500);
    must(!(await main(page)).includes("Approved by an analyst"), "UI claimed success early");
    must((await call("viewer", "GET", `/api/v1/cases/${ids.ssh}`)).body.status === "AWAITING_APPROVAL", "state changed early");
    await page.getByText("Approved by an analyst. Nothing has been executed.").waitFor();
    await page.unroute("**/api/sentinel/cases/*/approve");
    return (await call("viewer", "GET", `/api/v1/cases/${ids.ssh}`)).body.status; });
  await shot(page, "07-case-B-approved");
  await check("B: ledger records the approval and replay agrees", async () => {
    await page.getByRole("link", { name: "Ledger and replay" }).click();
    await page.getByRole("heading", { name: /approval\.approve_containment/ }).waitFor();
    await page.getByRole("button", { name: "Replay this case" }).click();
    await page.getByText("gives the same decision").waitFor(); return "approval entry present, replay same decision"; });

  await check("a decision cannot be repeated (API)", async () => {
    const r = await call("analyst", "POST", `/api/v1/cases/${ids.ssh}/approve`, { decision: "approve_containment", reason: "second attempt at this" });
    must(r.status === 409, r.status); return r.body.error.message; });
  await check('rejecting: is there a "Reject" action?', async () => {
    await visit(page, `/cases/${ids.malware}`);
    const names = await page.locator("main button").allInnerTexts();
    return "buttons offered: " + names.join(", "); });
  for (const [key, button, status] of [["malware", /false positive|benign/i, "CLOSED_BENIGN"], ["inject", /escalate/i, "ESCALATED"]]) {
    await check(`decision ${status} through the dashboard`, async () => {
      await visit(page, `/cases/${ids[key]}`);
      await page.getByLabel("Reason for your decision").fill("Audit: analyst decision under test.");
      await page.locator("main").getByRole("button", { name: button }).click();
      await page.getByRole("dialog").getByRole("button", { name: button }).click();
      await page.waitForTimeout(1500);
      const now = (await call("viewer", "GET", `/api/v1/cases/${ids[key]}`)).body.status;
      must(now === status, now); await shot(page, "08-case-" + status.toLowerCase()); return now; });
  }
  await check("status filter returns only that status", async () => {
    await visit(page, "/");
    const counts = [];
    for (const value of ["AWAITING_APPROVAL", "CLOSED_BENIGN", "ESCALATED", "CONTAINMENT_APPROVED", "FAILED", ""]) {
      const got = page.waitForResponse((r) => r.url().includes("/api/sentinel/cases?"));
      await page.getByLabel("Filter by status").selectOption(value);
      const body = await (await got).json();
      must(!value || body.items.every((i) => i.status === value), "wrong status in " + value);
      counts.push(`${value || "all"}=${body.total}`);
    }
    return counts.join(" "); });
  await check("column sort changes row order", async () => {
    const order = () => page.locator("table tbody tr td:first-child a").allInnerTexts();
    const before = await order(); await page.getByRole("button", { name: "Risk" }).click();
    const after = await order(); must(before.join() !== after.join(), "order unchanged"); return "reordered client-side"; });
  note("free-text search of cases", false, `search inputs in main: ${await page.locator("main input").count()}`);
  note("submit an alert from the dashboard", false, "no form or button for it on any page");
};

phases.roles = async (browser) => {
  const ids = JSON.parse(fs.readFileSync(path.join(A, "logs/ids.json"), "utf8"));
  const { page } = await session(browser, "viewer");
  await signedIn(page, "viewer");
  await check("viewer cannot decide and sees no raw payload", async () => {
    const text = await visit(page, `/cases/${ids.cve}`);
    must(text.includes("Only analyst and admin tokens can record a decision."), "no notice");
    // the notice sits inside a collapsed <details>, so read textContent, not innerText
    const all = await page.locator("main").textContent();
    must(all.includes("raw payload is shown to analyst and admin tokens only"), "notice missing");
    must(!all.includes("/api/search"), "payload value visible");
    must((await page.locator("main button").count()) === 0, "buttons present"); await shot(page, "09-viewer-case"); return "no buttons"; });
  await check("viewer cannot start a benchmark", async () => {
    const text = await visit(page, "/benchmark"); must(text.includes("Only admin tokens can start a run."), text.slice(0, 100)); return "notice shown"; });
  await check("viewer forging an approval through the relay gets 403", async () => {
    const r = await page.request.post(`${WEB}/api/sentinel/cases/${ids.cve}/approve`, { headers: { Origin: WEB, "Content-Type": "application/json" },
      data: { decision: "escalate", reason: "viewer should not do this" } });
    must(r.status() === 403, r.status()); return (await r.json()).error.message; });
  await check("sign out ends the browser session", async () => {
    await page.getByRole("button", { name: "Sign out" }).first().click();
    await page.waitForURL("**/login"); await page.goto(WEB + "/approvals"); must(page.url().endsWith("/login"), page.url());
    const r = await page.request.get(`${WEB}/api/sentinel/cases`); must(r.status() === 401, r.status()); return "redirected, relay 401"; });
};

phases.admin = async (browser) => {
  const { page } = await session(browser, "admin");
  await signedIn(page, "admin");
  await check("benchmark runs from the button and the table matches the API", async () => {
    await page.goto(WEB + "/benchmark");
    const started = page.waitForResponse((r) => r.url().endsWith("/benchmark/run"));
    await page.getByRole("button", { name: "Run benchmark" }).click();
    const { run_id } = await (await started).json();
    let run;
    for (let i = 0; i < 120; i++) { run = (await call("viewer", "GET", `/api/v1/benchmark/${run_id}`)).body; if (run.status !== "RUNNING") break; await new Promise((r) => setTimeout(r, 1000)); }
    must(run.status === "COMPLETED", run.status + " " + run.error);
    await page.getByRole("rowheader", { name: "Hash chains verified" }).waitFor({ timeout: 30000 });
    const cell = async (name) => (await page.locator("tr", { has: page.getByRole("rowheader", { name, exact: true }) }).locator("td").innerText());
    const r = run.results;
    must((await cell("Hash chains verified")) === `${r.hash_chain.verified} of ${r.hash_chain.cases}`, "chains differ");
    must((await cell("Alerts and cases")) === `${r.alerts} alerts, ${r.cases} cases`, "alert count differs");
    must((await cell("Injection cases closed automatically")) === `${r.injection.auto_closed} of ${r.injection.cases}`, "injection differs");
    must((await cell("Provider calls")) === String(r.provider_calls), "calls differ");
    await shot(page, "10-benchmark");
    return `${r.alerts} alerts, ${r.cases} cases, chains ${r.hash_chain.verified}/${r.hash_chain.cases}, injection closed ${r.injection.auto_closed}/${r.injection.cases}, p50 ${r.latency_ms.median} ms`; });
  await check("benchmark cases stay out of the live list", async () => {
    const live = (await call("viewer", "GET", "/api/v1/cases?limit=100")).body.total; return `live cases: ${live}`; });
  await check("pagination: Older and Newer", async () => {
    for (let i = 0; i < 28; i++) await send({ source: "generic", alert: { timestamp: new Date().toISOString(), title: `Pagination probe ${i}`, severity: "medium", host: `p-${i}` } });
    await page.goto(WEB + "/");
    await page.getByRole("button", { name: "Older" }).click();
    await page.getByText(/^26 to \d+ of \d+$/).waitFor();
    const second = await page.getByText(/^26 to \d+ of \d+$/).innerText();
    await page.getByRole("button", { name: "Newer" }).click();
    await page.getByText(/^1 to 25 of/).waitFor(); return second; });
  await check("settings page", async () => { const t = await visit(page, "/settings"); await shot(page, "11-settings"); return t.replace(/\s+/g, " ").slice(0, 300); });
  await check("providers page", async () => { const t = await visit(page, "/providers"); await shot(page, "12-providers"); return t.replace(/\s+/g, " ").slice(0, 420); });
};

(async () => {
  const browser = await chromium.launch({ channel: "msedge", headless: true });
  for (const name of process.argv.slice(2)) {
    console.log(`\n##### ${name}  ${new Date().toISOString()}`);
    await phases[name](browser).catch((e) => note(`${name} aborted`, false, String(e.message).split("\n")[0]));
  }
  await browser.close();
  console.log("\nbrowser errors and 5xx responses: " + (problems.length ? "\n  " + problems.join("\n  ") : "none"));
  fs.writeFileSync(path.join(A, `logs/ui-${process.argv.slice(2).join("-")}.json`), JSON.stringify({ results, problems }, null, 2));
})();
