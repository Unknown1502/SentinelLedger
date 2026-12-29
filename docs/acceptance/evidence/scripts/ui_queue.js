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
  await page.goto("http://127.0.0.1:3000/approvals", { waitUntil: "networkidle" });
  console.log("nav ::", (await page.getByRole("navigation", { name: "Main" }).innerText()).replace(/\s+/g, " "));
  console.log("note ::", await page.locator("main").getByRole("status").first().innerText());
  console.log("cases listed ::", await page.locator("main article").count());
  await page.screenshot({ path: path.join(A, "shots", "36-queue-total.png") });
  await browser.close();
})();
