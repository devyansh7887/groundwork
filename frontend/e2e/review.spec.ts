import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import live from "../../docs/live-model.json";
import { test, expect, type Page, type Route, type TestInfo } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import example from "../src/example.json";

const endpoint = "http://localhost:8000";
const url = "https://github.com/pallets/click/issues/3903";
const analysisId = "abc123".repeat(8);
const draftId = "d".repeat(48);
const snapshot = {
  ...example.analysis, analysis_id: analysisId, from_cache: true, revision: null,
  files: example.analysis.files.map(file => ({ ...file, sha: example.analysis.sha })),
  provider: true, arm: "hybrid", edges: [{ source: "utils.py", target: "_compat.py" }],
};
const issueInput = (page: Page) => page.getByLabel("GitHub issue or repository URL");
const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });
const errors = new WeakMap<Page, string[]>();
const headers = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "Content-Type" };

test.beforeEach(async ({ page }) => {
  const findings: string[] = [];
  errors.set(page, findings);
  page.on("pageerror", error => findings.push(error.message));
  page.on("console", event => {
    if (event.type() === "error") findings.push(event.text());
  });
  page.on("requestfailed", request => {
    if (request.failure()?.errorText !== "net::ERR_ABORTED") findings.push(request.url());
  });
});

test.afterEach(async ({ page }) => {
  expect(errors.get(page)).toEqual([]);
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

async function capture(page: Page, info: TestInfo, name: string) {
  await page.evaluate(() => document.fonts.ready);
  if (process.env.RECORD_UI) await page.screenshot({
    path: "evidence/" + info.project.name + "-" + name + ".png", fullPage: true,
  });
}

async function audit(page: Page) {
  const findings = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
  expect(findings.violations.map(v => [v.id, ...v.nodes.map(n => n.target)])).toEqual([]);
}

async function stub(page: Page, handle: (route: Route) => Promise<void>) {
  await page.route(endpoint + "/**", async route => {
    if (route.request().method() === "OPTIONS") return route.fulfill({ status: 204, headers });
    await handle(route);
  });
}

function events(route: Route, ...messages: unknown[]) {
  return route.fulfill({
    headers, contentType: "text/event-stream",
    body: messages.map(message => "data: " + JSON.stringify(message) + "\r\n\r\n").join(""),
  });
}

async function analyze(page: Page) {
  await page.goto("/");
  await issueInput(page).fill(url);
  await button(page, "Analyze issue").click();
}

test("offline example, provenance, navigation, keyboard, contrast and download", async ({ page }, info) => {
  const requests: string[] = [];
  await page.route("**/*", route => {
    if (new URL(route.request().url()).origin === "http://127.0.0.1:3191") return route.continue();
    requests.push(route.request().url());
    return route.abort();
  });
  await page.goto("/");
  await expect(button(page, "Open example")).toBeInViewport();
  await capture(page, info, "home");
  await audit(page);
  await button(page, "How it works").click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  await issueInput(page).focus();
  await page.keyboard.press("Tab");
  await expect(button(page, "Analyze issue")).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(button(page, "Open example")).toBeFocused();
  const started = Date.now();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/#example$/);
  await expect(page.getByLabel("Open line 470 on GitHub")).toHaveAttribute("href",
    snapshot.repo_url + "/blob/" + snapshot.sha + "/src/click/_compat.py#L470");
  console.log(info.project.name, "interactive example after Enter (ms)", Date.now() - started);
  const mobile = info.project.name === "mobile";
  if (mobile) await button(page, "issue").click();
  await page.getByRole("button", { name: /utils.py/ }).click();
  await expect(page.getByLabel("Pinned source")).toContainText("open_stream");
  await button(page, "Draft diff").click();
  await expect(page.getByLabel("Unified diff")).toContainText("os.unlink");
  await page.goBack();
  await expect(page.getByLabel("Pinned source")).toContainText("open_stream");
  await page.goForward();
  await expect(page.getByLabel("Unified diff")).toBeVisible();
  await capture(page, info, "diff");
  await audit(page);
  const download = page.waitForEvent("download");
  await page.getByText("Download untested draft").click();
  expect((await download).suggestedFilename()).toBe("groundwork-untested.patch");
  if (mobile) await button(page, "checks").click();
  await expect(page.getByText("Fail", { exact: true })).toBeVisible();
  await expect(page.getByText("Not run").first()).toBeVisible();
  await page.getByText("Patch applies").click();
  await expect(page.getByText(/git apply --check/)).toBeVisible();
  await capture(page, info, "checks");
  await audit(page);
  expect(requests).toEqual([]);
});

test("issue stream, exact follow-ups, draft, source lookup, refresh and restart", async ({ page }, info) => {
  const calls: unknown[] = [];
  await stub(page, async route => {
    const request = route.request();
    calls.push(request.postDataJSON());
    switch (new URL(request.url()).pathname) {
      case "/api/analyze":
        return events(route, { type: "progress", message: "Mapping repository" }, { type: "result", data: snapshot });
      case "/api/draft": return route.fulfill({ headers, json: { ...example.draft, sha: snapshot.sha, draft_id: draftId } });
      case "/api/qa": return route.fulfill({ headers, json: { files: snapshot.files, answer: "Ranked matches" } });
      case "/api/analysis/" + analysisId: return route.fulfill({ headers, json: snapshot });
      default: throw new Error(request.url());
    }
  });
  await analyze(page);
  await expect(page.getByText(/Cache hit/)).toBeVisible();
  await page.getByText("Ask about this snapshot").click();
  await page.getByLabel("Source question").fill("Which class?");
  await button(page, "Find evidence").click();
  await expect(page.getByText("Ranked matches")).toBeVisible();
  await page.getByText("Static connections").click();
  await expect(page.locator(".edge")).toContainText("utils.py");
  await button(page, "Draft diff").click();
  await button(page, "Generate draft").click();
  await expect(page.getByLabel("Unified diff")).toContainText("os.unlink");
  await expect(page.getByText("Download untested draft")).toHaveAttribute("href", endpoint + "/api/analysis/" + analysisId + "/draft/" + draftId);
  await button(page, "Refresh").click();
  await expect(page.getByText(/Cache hit/)).toBeVisible();
  expect(calls).toEqual([{ repo_url: url, arm: "hybrid" }, { analysis_id: analysisId, question: "Which class?" },
    { analysis_id: analysisId }, { analysis_id: analysisId }]);
  if (info.project.name === "mobile") await button(page, "issue").click();
  await page.getByRole("button", { name: /types.py/ }).click();
  await page.reload();
  await expect(page.getByLabel("Pinned source")).toContainText("self.atomic");
  await expect(page.getByText(/Cache hit/)).toBeVisible();
});

test("reject credentials, invalid SHA and issue number before any request", async ({ page }) => {
  await stub(page, async route => { throw new Error(route.request().url()); });
  await page.goto("/");
  await issueInput(page).fill("https://secret@github.com/owner/name");
  await button(page, "Analyze issue").click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("public GitHub URL");
  await button(page, "Options").click();
  await issueInput(page).fill("https://github.com/owner/name");
  await page.getByLabel("Commit SHA").fill("abc");
  await button(page, "Analyze").click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("40 hexadecimal");
  await page.getByLabel("Commit SHA").fill(snapshot.sha);
  await page.getByLabel("Issue number").fill("-10");
  await button(page, "Analyze").click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("positive issue number");
});

test("partial repository analysis, unavailable model and no source", async ({ page }) => {
  const calls: unknown[] = [];
  await stub(page, async route => {
    calls.push(route.request().postDataJSON());
    return events(route, { type: "result", data: {
      ...snapshot, revision: snapshot.sha, files: [], warnings: ["File limit reached"], provider: false,
    } });
  });
  await page.goto("/");
  await issueInput(page).fill(snapshot.repo_url);
  await button(page, "Options").click();
  await page.getByLabel("Commit SHA").fill(snapshot.sha);
  await page.getByLabel("Issue number").fill("3903");
  await button(page, "Analyze").click();
  await page.getByText(/Partial analysis/).click();
  await expect(page.getByText("File limit reached")).toBeVisible();
  await expect(page.getByText(/No matching source/)).toBeVisible();
  await button(page, "Draft diff").click();
  await expect(page.getByText(/No model provider/)).toBeVisible();
  expect(calls).toEqual([{ repo_url: snapshot.repo_url, arm: "hybrid", revision: snapshot.sha, issue_number: 3903 }]);
});

for (const [code, message] of [[429, "Rate limit"], [503, "provider is unavailable"], [504, "timed out"], [410, "expired"]] as const) {
  test("service error " + code + " with retry", async ({ page }) => {
    let attempts = 0;
    await stub(page, route => ++attempts === 1 ? events(route, { type: "error", code, message: "Internal detail" })
      : events(route, { type: "result", data: snapshot }));
    await analyze(page);
    await expect(page.getByRole("main").getByRole("alert")).toContainText(message);
    await button(page, "Retry").click();
    await expect(page.getByText(/Cache hit/)).toBeVisible();
  });
}

test("unexpected end of stream", async ({ page }) => {
  await stub(page, route => events(route, { type: "progress", message: "Reading" }));
  await analyze(page);
  await expect(page.getByRole("main").getByRole("alert")).toContainText("before analysis completed");
});

test("cancel slow connection and ignore a late success", async ({ page }) => {
  let release!: () => void;
  const wait = new Promise<void>(resolve => { release = resolve; });
  await stub(page, async route => {
    await wait;
    await events(route, { type: "result", data: snapshot });
  });
  await analyze(page);
  await expect(page.getByRole("status")).toContainText("Connecting");
  await button(page, "Cancel").click();
  release();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("cancelled");
  await expect(page.getByText(/Cache hit/)).toHaveCount(0);
});

test("cold navigation to the offline diff", async ({ page }, info) => {
  await stub(page, async route => { throw new Error(route.request().url()); });
  const start = Date.now();
  await page.goto("/");
  await button(page, "Open example").click();
  await button(page, "Draft diff").click();
  await expect(page.getByLabel("Unified diff")).toBeVisible();
  console.log(info.project.name, "navigation through usable offline diff (ms)", Date.now() - start);
});

test("rejected draft preserves citations and the first failure", async ({ page }, info) => {
  const check = { name: "Citations", status: "pass", reason: "Source quote matched.", ms: 1 };
  await stub(page, route => route.request().url().endsWith("/api/analyze")
    ? events(route, { type: "result", data: { ...snapshot, checks: [check] } })
    : route.fulfill({ headers, json: {
      draft_id: "", diff: "", sha: snapshot.sha,
      checks: [{ name: "Generated", status: "fail", reason: "Bad edit", ms: 5 }],
      attempts: [{ diff: "", error: "No anchor", applies: false }, { diff: "", error: "Bad edit", applies: false }],
    } }));
  await analyze(page);
  await expect(page.getByText(/Cache hit/)).toBeVisible();
  await button(page, "Draft diff").click();
  await button(page, "Generate draft").click();
  await expect(page.getByRole("status")).toContainText("Bad edit");
  await expect(page.getByText("Download untested draft")).toHaveCount(0);
  await page.getByText("First attempt").click();
  await expect(page.getByText("No anchor")).toBeVisible();
  if (info.project.name === "mobile") await button(page, "checks").click();
  await expect(page.getByText("Citations")).toBeVisible();
  await expect(page.getByText("Fail", { exact: true })).toBeVisible();
});

test("TypeScript results explain the source-only scope", async ({ page }) => {
  await stub(page, route => events(route, { type: "result", data: {
    ...snapshot, provider: false, files: [{ ...snapshot.files[0], path: "main.ts" }],
  } }));
  await analyze(page);
  await expect(page.getByText(/Cache hit/)).toBeVisible();
  await button(page, "Draft diff").click();
  await expect(page.getByText(/TypeScript support source review only/)).toBeVisible();
  await expect(button(page, "Generate draft")).toHaveCount(0);
});

test("reject a lexical result for a hybrid request", async ({ page }) => {
  await stub(page, route => events(route, { type: "result", data: { ...snapshot, arm: "lexical" } }));
  await analyze(page);
  await expect(page.getByRole("main").getByRole("alert")).toContainText("does not match");
  await expect(page.getByLabel("Pinned source")).toHaveCount(0);
});

test("reject a result from a different repository", async ({ page }) => {
  await stub(page, route => events(route, { type: "result", data: {
    ...snapshot, repo_url: "https://github.com/other/repo",
  } }));
  await analyze(page);
  await expect(page.getByRole("main").getByRole("alert")).toContainText("does not match");
  await expect(page.getByText(/Cache hit/)).toHaveCount(0);
});

test("stale excerpt rejected, manual example recovers without leaking the failure", async ({ page }) => {
  await stub(page, route => events(route, { type: "result", data: {
    ...snapshot, files: [{ ...snapshot.files[0], sha: "b".repeat(40) }],
  } }));
  await analyze(page);
  const alert = page.getByRole("main").getByRole("alert");
  await expect(alert).toContainText("incomplete data");
  await expect(page.getByLabel("Pinned source")).toHaveCount(0);
  await button(page, "Open example").click();
  await expect(page.getByLabel("Pinned source")).toBeVisible();
  await expect(alert).toHaveCount(0);
});

test("live excerpts always require an explicit matching revision", async ({ page }) => {
  await stub(page, route => events(route, { type: "result", data: { ...snapshot, files: example.analysis.files } }));
  await analyze(page);
  await expect(page.getByRole("main").getByRole("alert")).toContainText("incomplete data");
  await expect(page.getByLabel("Pinned source")).toHaveCount(0);
});

test("refresh refuses a different issue and keeps the previous source", async ({ page }) => {
  let calls = 0;
  await stub(page, route => events(route, { type: "result", data: calls++ ? {
    ...snapshot, issue: { ...snapshot.issue, number: 8888 }, analysis_id: "e".repeat(48),
  } : snapshot }));
  await analyze(page);
  await button(page, "Refresh").click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("does not match");
  await expect(page.getByLabel("Pinned source")).toBeVisible();
  expect(page.url()).toContain(analysisId);
});

test("recorded model run has the exact live draft and no external calls", async ({ page }, info) => {
  const external: string[] = [];
  await page.route("**/*", route => {
    if (new URL(route.request().url()).origin === "http://127.0.0.1:3191") return route.continue();
    external.push(route.request().url());
    return route.abort();
  });
  const start = Date.now();
  await page.goto("/");
  await expect(button(page, "Model replay")).toBeInViewport();
  await button(page, "Model replay").click();
  await expect(page.getByLabel("Unified diff")).toContainText("+        return s", { useInnerText: true });
  console.log(info.project.name, "navigation through model replay (ms)", Date.now() - start);
  await expect(page.getByText(/Recorded · Qwen/)).toContainText(String(live.tokens));
  await expect(button(page, "Refresh")).toHaveCount(0);
  await expect(page.getByText("Source license")).toHaveAttribute("href", "/pytest-license.txt");
  await capture(page, info, "replay");
  await audit(page);
  const pending = page.waitForEvent("download");
  await page.getByText("Download untested draft").click();
  const artifact = await pending;
  expect(createHash("sha256").update(await readFile(await artifact.path())).digest("hex")).toBe(live.patch_sha256);
  await button(page, "Source").click();
  await expect(page.getByLabel("Open line 289 on GitHub")).toHaveAttribute("href",
    "https://github.com/pytest-dev/pytest/blob/" + live.request.revision + "/src/_pytest/python.py#L289");
  await page.reload();
  await expect(page.getByLabel("Pinned source")).toBeVisible();
  if (info.project.name === "mobile") await button(page, "checks").click();
  await expect(page.getByText("Unavailable", { exact: true })).toHaveCount(3);
  await expect(page.getByText("Pass", { exact: true })).toHaveCount(3);
  expect(external).toEqual([]);
});

test("benchmark stays offline in the local workbench", async ({ page }) => {
  await stub(page, async route => { throw new Error(route.request().url()); });
  await page.goto("/");
  await button(page, "Benchmark").click();
  await expect(page.getByText("Top-three file hits")).toBeVisible();
  await expect(page.getByLabel("Inspect any issue")).toBeVisible();
  await page.reload();
  await expect(page.getByText(/The advantage is inconclusive/)).toBeVisible();
  await audit(page);
  await button(page, "Inspect the xarray fix").click();
  await expect(page.getByText("Download tested patch")).toHaveAttribute("href", /^data:text\/x-diff/);
  await expect(button(page, "Refresh")).toHaveCount(0);
  await page.reload();
  await expect(page.getByLabel("Unified diff")).toContainText("dict(variable_attrs[0])");
  await audit(page);
  await button(page, "← New analysis").click();
  await expect(issueInput(page)).toBeVisible();
});

for (const stale of [false, true]) {
  test(stale ? "a stale draft citation stops the download" : "structured draft keeps the inference separate from cited bytes", async ({ page }) => {
    const file = snapshot.files[0];
    const excerpt = file.quote.split("\n")[0];
    const attempt = {
      diff: example.draft.diff, error: null, applies: true, model_s: 1.34,
      edit: { summary: "<b>Possible cause</b>" }, reason: "applicable",
      citations: [{ path: file.path, start: file.start, end: file.start, quote: excerpt,
        sha: stale ? "e".repeat(40) : snapshot.sha, kind: "excerpt", status: "observed" }],
    };
    await stub(page, route => route.request().url().endsWith("/api/analyze")
      ? events(route, { type: "result", data: snapshot })
      : route.fulfill({ headers, json: {
        ...example.draft, sha: snapshot.sha, draft_id: draftId, attempts: [attempt], tokens: 1030,
      } }));
    await analyze(page);
    await button(page, "Draft diff").click();
    await button(page, "Generate draft").click();
    if (stale) {
      await expect(page.getByRole("main").getByRole("alert")).toContainText("does not match");
      await expect(page.getByText("Download untested draft")).toHaveCount(0);
    } else {
      await expect(page.getByText("Model suggestion · Unverified")).toBeVisible();
      await expect(page.getByText("<b>Possible cause</b>")).toBeVisible();
      await expect(page.getByText(/Last model call/)).toContainText("1.34 s · 1030 tokens");
      await page.getByText(/Original lines ·/).click();
      await expect(page.getByLabel("Original lines")).toContainText(excerpt);
      await expect(page.getByText("View on GitHub")).toHaveAttribute("href",
        snapshot.repo_url + "/blob/" + snapshot.sha + "/" + file.path + "#L" + file.start + "-L" + file.start);
    }
  });
}
