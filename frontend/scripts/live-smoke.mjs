// Opt-in, read-only GitHub smoke test against the local frontend and API.
import assert from "node:assert/strict";
import { chromium } from "@playwright/test";

const sha = "2247b35ea1c47c727d7a06e51fa280e12a863ff6";
const browser = await chromium.launch({ channel: process.platform === "darwin" ? "chrome" : undefined });
try {
  for (const width of [1440, 390]) {
    const page = await browser.newPage({ viewport: { width, height: 900 } });
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    page.on("console", e => { if (e.type() === "error") errors.push(e.text()); });
    page.on("requestfailed", request => {
      if (request.failure()?.errorText !== "net::ERR_ABORTED") errors.push(request.failure()?.errorText);
    });
    const button = name => page.getByRole("button", { name, exact: true });
    await page.goto("http://127.0.0.1:3001/");
    await page.getByLabel("GitHub issue or repository URL").fill("https://github.com/pallets/click/issues/3903");
    await button("Options").click();
    await page.getByLabel("Commit SHA").fill(sha);
    const start = Date.now();
    await button("Analyze issue").click();
    await page.locator(".review.expanded, main [role='alert']").first().waitFor({ timeout: 115000 });
    assert.equal(await page.locator("main").getByRole("alert").count(), 0, (await page.locator("main").getByRole("alert").allTextContents()).join(" "));
    assert.match(page.url(), /#[a-f0-9]{48}$/);
    const source = page.getByLabel("Pinned source").first();
    await source.waitFor();
    const elapsed = Date.now() - start;
    assert.ok((await source.innerText()).length > 10);
    assert.ok((await source.locator("a").first().getAttribute("href")).includes("/blob/" + sha));
    const cache = await page.locator(".origin").innerText();
    await page.getByText("Ask about this snapshot").click();
    await page.getByLabel("Source question").fill("_AtomicFile close");
    await button("Find evidence").click();
    await page.getByText(/Closest source match/).waitFor();
    await page.reload();
    await source.waitFor();
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
    assert.deepEqual(errors, []);
    console.log(width, sha, cache, elapsed + " ms", "pinned source, lookup and reload OK");
    await page.close();
  }
} finally {
  await browser.close();
}
