import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import { test, expect, type Page, type TestInfo } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { replay, cases, verifiedReplay } from "../src/benchmark.json";
import vercel from "../vercel.json";

const failures = new WeakMap<Page, string[]>();
const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });

test.beforeEach(async ({ page, baseURL }) => {
  const errors: string[] = [];
  failures.set(page, errors);
  page.on("pageerror", error => errors.push(error.message));
  page.on("console", message => { if (message.type() === "error") errors.push(message.text()); });
  page.on("requestfailed", request => errors.push(request.url() + " " + request.failure()?.errorText));
  page.on("response", response => { if (response.status() >= 400) errors.push(response.url()); });
  await page.route("**/*", route => {
    const request = route.request();
    const url = new URL(request.url());
    if (url.origin !== baseURL || request.method() !== "GET" || url.pathname.startsWith("/api/") ||
        ["fetch", "xhr", "eventsource"].includes(request.resourceType())) {
      errors.push(request.url());
      return route.abort();
    }
    return route.continue();
  });
});

test.afterEach(async ({ page }) => {
  expect(failures.get(page)).toEqual([]);
  await fits(page);
});

async function fits(page: Page) {
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
}

async function inspect(page: Page, info: TestInfo, name: string) {
  await page.evaluate(() => document.fonts.ready);
  await fits(page);
  if (process.env.RECORD_UI) await page.screenshot({
    path: "evidence/" + info.project.name + "-" + name + ".png", fullPage: true,
  });
  const report = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
  expect(report.violations.map(v => [v.id, ...v.nodes.map(n => n.target)])).toEqual([]);
}

test("verified xarray replay links the exact 7B diff to isolated controls and source", async ({ page }, info) => {
  await page.goto("/#xarray/0/code/diff");
  await expect(page.getByText(/33\/33 tests passed/)).toBeVisible();
  await expect(page.getByRole("link", { name: /pydata/ })).toHaveAttribute("href", verifiedReplay.issue);
  await expect(page.getByLabel("Unified diff")).toBeInViewport();
  await expect(page.getByLabel("Unified diff")).toContainText("+        return dict(variable_attrs[0])", { useInnerText: true });
  await expect(page.getByText(/2369 tokens across 1 attempt/)).toBeVisible();
  await inspect(page, info, "portfolio");
  const pending = page.waitForEvent("download");
  await page.getByText("Download tested patch").click();
  expect(createHash("sha256").update(await readFile(await (await pending).path())).digest("hex")).toBe(verifiedReplay.patch);
  await button(page, "Source").click();
  await expect(page.getByLabel("Open line 504 on GitHub")).toHaveAttribute("href",
    "https://github.com/pydata/xarray/blob/" + verifiedReplay.sha + "/xarray/core/merge.py#L504");
  await button(page, "Draft diff").click();
  if (info.project.name === "mobile") await button(page, "checks").click();
  for (const name of ["Bug reproduced", "Reference passed", "Regression fixed", "Behavior preserved"]) {
    await page.getByText(name, { exact: true }).click();
  }
  await expect(page.getByText(/accepted change passed all 33/)).toBeVisible();
  await expect(page.getByText(/All 32 preservation tests passed again/)).toBeVisible();
  await expect(page.getByText("Pass", { exact: true })).toHaveCount(6);
  await inspect(page, info, "portfolio-checks");
  await button(page, "Benchmark").click();
  await page.getByText("Compare cohorts, latency and tokens").click();
  await expect(page.getByRole("row", { name: /7B.*2\/5.*1\/5.*12.43 s/ })).toBeVisible();
  await button(page, "Inspect the xarray fix").click();
  await expect(page.getByLabel("Unified diff")).toBeInViewport();
  await button(page, "View pytest replay").click();
  await expect(page.getByText(/A later VM run passed all 73/)).toBeVisible();
});

test("read-only replay exposes a genuine patch, pinned source, measured timing and unavailable tests", async ({ page }, info) => {
  const start = Date.now();
  await page.goto("/#recording/0/code/diff");
  await expect(page.getByLabel("Unified diff")).toBeInViewport();
  await expect(page.getByText("Read-only demo")).toBeVisible();
  await expect(page.getByText(/Analysis 21.72 s · Draft 902 ms/)).toBeVisible();
  await expect(page.getByRole("link", { name: /pytest-dev/ })).toHaveAttribute("href", "https://github.com/pytest-dev/pytest/issues/6189");
  await expect(page.getByLabel("Unified diff")).toContainText("+        return s", { useInnerText: true });
  await button(page, "Source").focus();
  await page.keyboard.press("Enter");
  await expect(page.getByLabel("Pinned source")).toContainText('s.replace(".[", "[")');
  const duration = Date.now() - start;
  console.log(info.project.name, "cold static diff through keyboard source (ms)", duration);
  expect(duration).toBeLessThan(2000);
  await page.goBack();
  await expect(page.getByLabel("Unified diff")).toBeVisible();
  await page.locator("body").click({ position: { x: 2, y: 2 } });
  await inspect(page, info, "pytest-replay");
  const pending = page.waitForEvent("download");
  await page.getByText("Download untested draft").click();
  expect(createHash("sha256").update(await readFile(await (await pending).path())).digest("hex")).toBe(replay.sha256);
  if (info.project.name === "mobile") await button(page, "checks").click();
  await page.getByText("Bug reproduced").click();
  await expect(page.getByText(/No vetted sandbox/).first()).toBeVisible();
  await expect(page.getByText("Unavailable", { exact: true })).toHaveCount(3);
  await inspect(page, info, "pytest-replay-checks");
  await button(page, "Try the Click example").click();
  await expect(page.getByText(/Synthetic draft/)).toBeVisible();
  await expect(page.getByLabel("Open line 470 on GitHub")).toBeVisible();
  await button(page, "Open model replay").click();
  await expect(page.getByLabel("Unified diff")).toBeVisible();
});

test("benchmark compares all three arms, exposes misses and restores from history", async ({ page }, info) => {
  await page.goto("/#xarray/0/code/diff");
  await button(page, "Benchmark").focus();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/#benchmark$/);
  await expect(page.getByText(/included an accepted file for 28\/30 issues, up from 27\/30/)).toBeVisible();
  await expect(page.getByRole("row", { name: /Hybrid.*3\/20.*5\/21.*552 ms/ })).toBeVisible();
  await expect(page.getByText("24/30", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("9/30", { exact: true }).first()).toBeVisible();
  await expect(page.getByText(/12 of 113/)).toBeVisible();
  await page.locator("body").click({ position: { x: 2, y: 2 } });
  await inspect(page, info, "benchmark");
  await page.getByText("All seven methods and limitations").click();
  await expect(page.getByText(/Function hits/)).toBeVisible();
  await button(page, "Near miss").click();
  await expect(page.getByText(/sixth to fourth/)).toBeVisible();
  await inspect(page, info, "benchmark-method");
  await button(page, "Historical").click();
  await expect(page.getByText(/24 December 2026 follow-up/)).toContainText("73 selected tests");
  await expect(page.getByText("8/30", { exact: true })).toBeVisible();
  await expect(page.getByText("19/30", { exact: true })).toBeVisible();
  await expect(page.getByText("18/30", { exact: true })).toBeVisible();
  await expect(page.getByRole("option")).toHaveCount(cases.length);
  await page.getByText("Method and limitations").click();
  await expect(page.getByText(/resamples issues/)).toContainText("10,000");
  await button(page, "Sampling miss").click();
  await expect(page.getByText(/Neither target/)).toBeVisible();
  await expect(page.getByText("Miss", { exact: true })).toHaveCount(3);
  await button(page, "Graph regression").click();
  await expect(page.getByText(/pushed it out/)).toBeVisible();
  await expect(page.getByRole("link", { name: "Issue", exact: true })).toHaveAttribute("href", /pytest\/issues\/7126$/);
  await expect(page.getByText("Hit", { exact: true })).toHaveCount(1);
  await fits(page);
  const request = cases.find(row => row.issue.endsWith("/2316"))!;
  await page.getByLabel("Inspect any issue").selectOption(request.issue);
  await expect(page.getByRole("link", { name: "Accepted change" })).toHaveAttribute("href", request.pull);
  await expect(page.getByRole("link", { name: request.results[0].files[0], exact: true }).first()).toHaveAttribute("href",
    "https://github.com/psf/requests/blob/" + request.revision + "/" + request.results[0].files[0]);
  await button(page, "Inspect the pytest draft").click();
  await expect(page.getByLabel("Unified diff")).toBeInViewport();
  await page.goBack();
  await page.reload();
  await expect(page.getByRole("heading", { name: "Top-three file hits" })).toBeVisible();
});

test("paired results separate tested repairs, regression failures and unknown outcomes", async ({ page }, info) => {
  await page.goto("/#benchmark");
  const outcomes = page.getByRole("table", { name: "Outcomes by model" });
  await expect(outcomes.getByRole("row").nth(1).locator("th,td")).toHaveText(["1.5B", "28", "3", "0", "1", "2"]);
  await expect(outcomes.getByRole("row").nth(2).locator("th,td")).toHaveText(["7B", "28", "13", "2", "4", "7"]);
  await expect(page.getByText(/sympy.*12092.*43\/44.*44\/44/)).toBeVisible();
  await expect(page.getByText(/8452.*still failed 1 of 1.*17\/17/)).toBeVisible();
  await page.getByText("Compare cohorts, latency and tokens").click();
  await expect(page.getByRole("row", { name: /7B.*11\/25.*1\/25.*69,073/ })).toBeVisible();
  await expect(page.getByRole("row", { name: /1.5B.*3\/25.*0\/25.*86,333/ })).toBeVisible();
  await expect(page.getByRole("row", { name: /7B.*12.42 s.*83,645/ })).toBeVisible();
  await inspect(page, info, "model-results");
});

test("foreign fragments cannot unlock live tools or issue network requests", async ({ page }) => {
  for (const fragment of ["a".repeat(48), "example/99999/checks/diff", "%00", "constructor", "https://localhost:8000/api/analysis"]) {
    await page.goto("/#" + fragment);
    await expect(page.getByText("Read-only demo")).toBeVisible();
    await expect(page.locator("form,input,textarea,a[href*='/api/']")).toHaveCount(0);
    await expect(button(page, "Refresh")).toHaveCount(0);
    await expect(button(page, "Generate draft")).toHaveCount(0);
  }
});

test("Vercel headers permit the exported app and narrow screens reflow", async ({ page, baseURL }) => {
  const headers = Object.fromEntries(vercel.headers[0].headers.map(({ key, value }) => [key, value]));
  await page.route(baseURL + "/", async route => {
    const original = await route.fetch();
    await route.fulfill({ response: original, headers: { ...original.headers(), ...headers } });
  });
  await page.setViewportSize({ width: 320, height: 700 });
  await page.goto("/#xarray/0/code/diff");
  await button(page, "Source").click();
  await expect(page.getByLabel("Pinned source")).toBeVisible();
  await fits(page);
  await button(page, "Benchmark").click();
  await expect(page.getByText("Top-three file hits")).toBeVisible();
  await fits(page);
});
