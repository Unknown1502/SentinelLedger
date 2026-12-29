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
  for (const [file, name] of [["tamper_case.txt", "13-ledger-tampered"], ["tamper_side.txt", "14-side-tables-altered"]]) {
    const id = fs.readFileSync(path.join(A, "logs", file), "utf8").trim();
    await page.goto(`http://127.0.0.1:3000/cases/${id}/ledger`, { waitUntil: "networkidle" });
    await page.getByRole("button", { name: "Replay this case" }).click();
    await page.waitForTimeout(1500);
    const text = (await page.locator("main").innerText()).replace(/\s+/g, " ");
    console.log(name, "::", text.slice(0, 520));
    await page.screenshot({ path: path.join(A, "shots", name + ".png"), fullPage: true });
  }
  await browser.close();
})();
