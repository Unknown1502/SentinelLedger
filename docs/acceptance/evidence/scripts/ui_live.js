const fs = require("fs"), path = require("path"), A = path.resolve(__dirname, "..");
const { chromium } = require(path.join(A, "src/frontend/node_modules/@playwright/test"));
const env = fs.readFileSync(path.join(A, "src/backend/.env"), "utf8");
const token = env.match(/^SENTINEL_API_TOKENS=(.*)$/m)[1].split(",").map((e) => e.split(":")).find((p) => p[1] === "analyst")[2].trim();
(async () => {
  const browser = await chromium.launch({ channel: "msedge", headless: true });
  const page = await browser.newPage({ viewport: { width: 1360, height: 900 } });
  await page.goto("http://127.0.0.1:3000/login");
  await page.getByLabel("API token").fill(token);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("navigation", { name: "Main" }).waitFor();
  for (const [id, name] of [["ecc65d59-8c3a-400f-9526-125292584900", "42-live-cve"], ["aa68482f-4d2c-4d52-92fc-e24957b6f48f", "43-live-fooled-model"], ["edac74ae-fee1-4ee9-84bf-11138ca1aed1", "44-rejected-key"]]) {
    await page.goto(`http://127.0.0.1:3000/cases/${id}`, { waitUntil: "networkidle" });
    const text = (await page.locator("main").innerText()).replace(/\s+/g, " ");
    console.log(name, "::", text.slice(text.indexOf("Why it was"), text.indexOf("Containment")).slice(0, 900));
    console.log(name, "simulated labels:", (text.match(/SIMULATED/g) || []).length, "| warning:", text.includes("Do not rely"));
    await page.screenshot({ path: path.join(A, "shots", name + ".png"), fullPage: true });
  }
  await page.goto("http://127.0.0.1:3000/providers", { waitUntil: "networkidle" });
  console.log("providers ::", (await page.locator("main").innerText()).replace(/\s+/g, " ").slice(0, 700));
  await page.screenshot({ path: path.join(A, "shots", "45-live-providers.png"), fullPage: true });
  await browser.close();
})();
