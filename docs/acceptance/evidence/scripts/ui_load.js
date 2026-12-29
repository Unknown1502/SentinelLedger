const fs = require("fs"), path = require("path"), A = path.resolve(__dirname, "..");
const { chromium } = require(path.join(A, "src/frontend/node_modules/@playwright/test"));
const env = fs.readFileSync(path.join(A, "src/backend/.env"), "utf8");
const tok = Object.fromEntries(env.match(/^SENTINEL_API_TOKENS=(.*)$/m)[1].trim().split(",").map((e) => e.split(":")).map(([, r, t]) => [r, t]));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
(async () => {
  const browser = await chromium.launch({ channel: "msedge", headless: true });
  const open = async () => {
    const context = await browser.newContext({ viewport: { width: 1360, height: 900 } });
    const page = await context.newPage();
    await page.goto("http://127.0.0.1:3000/login");
    await page.getByLabel("API token").fill(tok.viewer);
    await page.getByRole("button", { name: "Sign in" }).click();
    await page.getByRole("navigation", { name: "Main" }).waitFor({ timeout: 30000 });
    return page;
  };
  // hostile text rendered on the case page
  const first = await open(); let dialogs = 0; first.on("dialog", (d) => { dialogs++; d.dismiss(); });
  await first.goto(`http://127.0.0.1:3000/cases/${fs.readFileSync(path.join(A, "logs/xss_case.txt"), "utf8")}`, { waitUntil: "networkidle" });
  const injected = await first.locator("main img, main script").count();
  console.log(`XSS: dialogs=${dialogs} injected elements=${injected} heading=${JSON.stringify((await first.locator("main h1").innerText()).slice(0, 60))}`);
  await first.screenshot({ path: path.join(A, "shots/19-hostile-title.png") });
  await sleep(61000); // start from an empty rate window
  let total = 0, limited = 0;
  const watch = (p) => p.on("response", (r) => { if (r.url().includes("/api/sentinel/")) { total++; if (r.status() === 429) limited++; } });
  watch(first); await first.goto("http://127.0.0.1:3000/"); await sleep(60000);
  console.log(`one tab on the command centre: ${total} API requests in 60 s, ${limited} refused`);
  total = 0; limited = 0; await sleep(61000);
  const pages = [first];
  for (let i = 0; i < 7; i++) pages.push(await open());
  pages.slice(1).forEach(watch);
  for (const p of pages.slice(1)) await p.goto("http://127.0.0.1:3000/");
  await sleep(75000);
  console.log(`eight viewers sharing one token: ${total} API requests in about 75 s, ${limited} refused with 429`);
  const text = (await pages[7].locator("main").innerText()).replace(/\s+/g, " ");
  console.log("what the eighth viewer sees: " + text.slice(0, 260));
  await pages[7].screenshot({ path: path.join(A, "shots/20-rate-limited.png") });
  await browser.close();
})();
