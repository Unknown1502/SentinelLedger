import { expect, Page, test } from "@playwright/test";

/** TEST-026: the dashboard against the real API, database and worker, with simulated intelligence. */
const API = process.env.E2E_API_URL ?? "http://127.0.0.1:8000";
const tokens = {
  admin: process.env.E2E_ADMIN_TOKEN!,
  analyst: process.env.E2E_ANALYST_TOKEN!,
  viewer: process.env.E2E_VIEWER_TOKEN!,
};
const run = Date.now().toString(36);
const title = `sshd: brute force ${run}`;
const shots = process.env.E2E_SHOTS;

async function signIn(page: Page, token: string) {
  await page.goto("/login");
  await page.getByLabel("API token").fill(token);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("navigation", { name: "Main" })).toBeVisible();
}

function watchErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  return errors;
}

test.beforeAll(async ({ request }) => {
  const sent = await request.post(`${API}/api/v1/ingest`, {
    headers: { Authorization: `Bearer ${tokens.admin}` },
    data: { source: "wazuh", alert: {
      timestamp: new Date().toISOString(), id: `e2e-${run}`,
      rule: { id: "5712", level: 10, description: title, groups: ["sshd"] },
      agent: { name: `web-${run}` }, data: { srcip: "185.220.101.5", srcuser: "admin" },
    } },
  });
  expect(sent.status()).toBe(202);
  const { case_id } = await sent.json();
  await expect.poll(async () => {
    const got = await request.get(`${API}/api/v1/cases/${case_id}`, {
      headers: { Authorization: `Bearer ${tokens.admin}` } });
    return (await got.json()).status;
  }).toBe("AWAITING_APPROVAL");
});

test("pages need a sign-in and a wrong token is refused", async ({ page }) => {
  await page.goto("/approvals");
  await expect(page).toHaveURL(/\/login$/);
  await page.getByLabel("API token").fill("x".repeat(48));
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("main").getByRole("alert")).toHaveText("That token was not accepted.");
});

test("an analyst investigates, decides, verifies and replays a case", async ({ page, context }) => {
  const errors = watchErrors(page);
  await signIn(page, tokens.analyst);

  await expect(page.getByRole("heading", { level: 1 })).toContainText("waiting for a decision");
  await expect(page.getByRole("note")).toContainText("Simulation is on");
  if (shots) await page.screenshot({ path: `${shots}/command-centre.png`, fullPage: true });

  expect(await page.evaluate(() => document.cookie)).toBe("");
  const cookie = (await context.cookies()).find((c) => c.name.endsWith("sentinel"))!;
  expect(cookie.httpOnly).toBe(true);
  expect(cookie.sameSite).toBe("Strict");

  await page.getByRole("link", { name: title }).first().click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(title);
  await expect(page.getByRole("region", { name: "Evidence" }).getByText("SIMULATED").first()).toBeVisible();
  await expect(page.getByText("Recommendation only. Nothing has been executed.")).toBeVisible();
  if (shots) await page.screenshot({ path: `${shots}/case.png`, fullPage: true });

  const approve = page.getByRole("button", { name: "Approve containment" });
  await expect(approve).toBeDisabled();
  await page.getByLabel("Reason for your decision").fill("Confirmed hostile source address.");
  await approve.click();
  await page.getByRole("dialog").getByRole("button", { name: "Approve containment" }).click();
  await expect(page.getByText("Approved by an analyst. Nothing has been executed.")).toBeVisible();

  await page.getByRole("link", { name: "Ledger and replay" }).click();
  await expect(page.getByText("The chain is intact.")).toBeVisible();
  await expect(page.getByRole("heading", { name: /approval\.approve_containment/ })).toBeVisible();
  await page.getByRole("button", { name: "Replay this case" }).click();
  await expect(page.getByText("No provider and no model was called.")).toBeVisible();
  await expect(page.getByText("gives the same decision")).toBeVisible();
  if (shots) await page.screenshot({ path: `${shots}/ledger.png`, fullPage: true });
  expect(errors).toEqual([]);
});

test("a viewer can read everything but cannot decide or start a benchmark", async ({ page }) => {
  const errors = watchErrors(page);
  await signIn(page, tokens.viewer);
  await page.getByRole("link", { name: title }).first().click();
  await expect(page.getByText("Only analyst and admin tokens can record a decision.")).toBeVisible();
  await expect(page.getByText("The raw payload is shown to analyst and admin tokens only.")).toHaveCount(1);

  const nav = page.getByRole("navigation", { name: "Main" });
  await nav.getByRole("link", { name: "Providers" }).click();
  await expect(page.getByRole("rowheader", { name: /abuseipdb/ })).toBeVisible();
  await nav.getByRole("link", { name: "Benchmark" }).click();
  await expect(page.getByText("Only admin tokens can start a run.")).toBeVisible();
  await nav.getByRole("link", { name: "Settings" }).click();
  await expect(page.getByText("not endorsed or certified by the NVD")).toBeVisible();
  await expect(page.getByText(/ready, version/)).toBeVisible();
  expect(errors).toEqual([]);
});

test("an admin runs the benchmark from the dashboard", async ({ page, request }) => {
  await signIn(page, tokens.admin);
  await page.goto("/benchmark");
  const started = page.waitForResponse((r) => r.url().endsWith("/benchmark/run"));
  await page.getByRole("button", { name: "Run benchmark" }).click();
  const { run_id } = await (await started).json();
  // Wait for this run, so results left over from an earlier one cannot satisfy the test.
  await expect.poll(async () => {
    const got = await request.get(`${API}/api/v1/benchmark/${run_id}`, {
      headers: { Authorization: `Bearer ${tokens.admin}` } });
    return (await got.json()).status;
  }, { timeout: 90_000 }).toBe("COMPLETED");
  await expect(page.getByRole("button", { name: "Run benchmark" })).toBeEnabled();
  await expect(page.getByRole("rowheader", { name: "Hash chains verified" })).toBeVisible({ timeout: 45_000 });
  if (shots) await page.screenshot({ path: `${shots}/benchmark.png`, fullPage: true });
});

test("security headers are set and cross-site writes are refused", async ({ page, request }) => {
  const response = await page.goto("/login");
  const headers = response!.headers();
  expect(headers["content-security-policy"]).toContain("'strict-dynamic'");
  expect(headers["content-security-policy"]).toContain("frame-ancestors 'none'");
  expect(headers["x-frame-options"]).toBe("DENY");

  await signIn(page, tokens.analyst);
  const forged = await page.request.post("/api/sentinel/benchmark/run", {
    headers: { Origin: "https://attacker.example" }, data: {} });
  expect(forged.status()).toBe(403);
  const ingest = await page.request.get("/api/sentinel/ingest");
  expect(ingest.status()).toBe(404);
  const anonymous = await request.get("/api/sentinel/cases");
  expect(anonymous.status()).toBe(401);
});

test("the dashboard server refuses oversized request bodies", async ({ page, baseURL }) => {
  const headers = { Origin: new URL(baseURL!).origin, "Content-Type": "application/json" };
  const big = JSON.stringify({ token: "x".repeat(100_000) });
  const anonymous = await page.request.post("/api/session", { headers, data: big });
  expect(anonymous.status()).toBe(413);
  await signIn(page, tokens.analyst);
  const relayed = await page.request.post("/api/sentinel/benchmark/run", { headers, data: big });
  expect(relayed.status()).toBe(413);
});
