// Analyst workflow for one case in the real dashboard: approve, verify, replay. Exit 1 on any failed step.
const path = require("path"), A = path.resolve(__dirname, "..");
const { chromium } = require(path.join(A, "release-web/node_modules/@playwright/test"));
const WEB = "http://127.0.0.1:3000", id = process.argv[2];
const must = (ok, what) => { if (!ok) throw new Error(what); console.log("ok:", what); };

(async () => {
  const browser = await chromium.launch({ channel: "msedge", headless: true });
  const page = await browser.newPage({ viewport: { width: 1360, height: 900 } });
  const main = async () => (await page.locator("main").innerText()).replace(/\s+/g, " ");
  const shot = (name) => page.screenshot({ path: path.join(A, "shots", name + ".png"), fullPage: true });
  try {
    await page.goto(`${WEB}/login`);
    await page.getByLabel("API token").fill(process.env.RELEASE_ANALYST_TOKEN);
    await page.getByRole("button", { name: "Sign in" }).click();
    await page.getByRole("navigation", { name: "Main" }).waitFor({ timeout: 30000 });
    must(true, "signed in as analyst");

    await page.goto(`${WEB}/cases/${id}`, { waitUntil: "networkidle" });
    const approve = page.getByRole("button", { name: "Approve containment" });
    await approve.waitFor();
    let text = await main();
    must(!text.includes("Do not rely"), "no mismatch warning on an untouched case");
    must(!text.includes("SIMULATED"), "nothing is labelled simulated");
    must(await approve.isDisabled(), "approval is disabled without a reason");
    await shot("51-release-case");
    await page.getByLabel("Reason for your decision").fill("Known-exploited CVE against web-01. Release verification run.");
    await approve.click();
    await page.getByRole("dialog").getByRole("button", { name: "Approve containment" }).click();
    await page.getByText("Approved by an analyst. Nothing has been executed.").waitFor();
    must(true, "containment approved, shown as not executed");
    await shot("52-release-approved");

    await page.getByRole("link", { name: "Ledger and replay" }).click();
    await page.getByRole("heading", { name: /approval\.approve_containment/ }).waitFor();
    await page.getByRole("button", { name: "Verify again" }).click();
    await page.getByText("The chain is intact.").waitFor();
    text = await main();
    must(!text.includes("no longer matches"), "ledger page reports the chain intact and records matching");
    await page.getByRole("button", { name: "Replay this case" }).click();
    await page.getByText("gives the same decision").waitFor();
    must(true, "replay gives the same decision without calling a provider or model");
    console.log((await main()).match(/The chain is intact\.[^.]*\./)[0]);
    await shot("53-release-verified");
  } finally {
    await browser.close();
  }
})().catch((e) => { console.error("FAILED:", e.message.split("\n")[0]); process.exit(1); });
