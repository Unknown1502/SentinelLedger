const fs = require("fs"), path = require("path"), A = path.resolve(__dirname, "..");
const { chromium } = require(path.join(A, "src/frontend/node_modules/@playwright/test"));
const env = fs.readFileSync(path.join(A, "src/backend/.env"), "utf8");
const token = env.match(/^SENTINEL_API_TOKENS=(.*)$/m)[1].split(",").map((e) => e.split(":")).find((p) => p[1] === "analyst")[2].trim();
const read = (f) => fs.readFileSync(path.join(A, "logs", f), "utf8").trim();
const CASE_WARNING = "no longer matches its ledger", LEDGER_WARNING = "no longer matches it";
(async () => {
  const browser = await chromium.launch({ channel: "msedge", headless: true });
  const page = await browser.newPage({ viewport: { width: 1360, height: 900 } });
  await page.goto("http://127.0.0.1:3000/login");
  await page.getByLabel("API token").fill(token);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("navigation", { name: "Main" }).waitFor();
  let failed = 0;
  const check = (name, ok, detail) => { failed += ok ? 0 : 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}  :: ${detail}`); };
  const main = async () => (await page.locator("main").innerText()).replace(/\s+/g, " ");
  const alerts = async () => (await page.locator("main").getByRole("alert").allInnerTexts()).join(" | ").replace(/\s+/g, " ");
  console.log("banner ::", (await page.getByRole("note").first().innerText()).replace(/\s+/g, " "));
  for (const [file, name, altered] of [["tamper_side.txt", "32-altered-earlier", true], ["retest_status.txt", "33-forged-status", true], ["crash_case.txt", "34-untouched", false]]) {
    const id = read(file);
    await page.goto(`http://127.0.0.1:3000/cases/${id}`, { waitUntil: "networkidle" });
    let text = await alerts();
    check(`${name}: case page ${altered ? "warns" : "has no warning"}`, text.includes(CASE_WARNING) === altered, text.slice(0, 300) || "(no alert)");
    await page.screenshot({ path: path.join(A, "shots", name + "-case.png"), fullPage: true });
    await page.goto(`http://127.0.0.1:3000/cases/${id}/ledger`, { waitUntil: "networkidle" });
    await page.getByRole("button", { name: "Replay this case" }).click();
    await page.getByText("No provider and no model was called.").waitFor();
    text = await main();
    check(`${name}: ledger page ${altered ? "warns" : "has no warning"}`, text.includes(LEDGER_WARNING) === altered, text.slice(0, 380));
    await page.screenshot({ path: path.join(A, "shots", name + "-ledger.png"), fullPage: true });
  }
  await browser.close();
  console.log(`${failed} failed`);
  process.exit(failed ? 1 : 0);
})();
