import { createHash } from "node:crypto";
import { expect, test, type Page } from "@playwright/test";

const repo = "example/demo";
const url = "https://github.com/" + repo;
const api = "https://api.github.com/repos/" + repo;
const sha = "a".repeat(40);
const tree = "b".repeat(40);
const path = "src/parser.c";
const source = "int parse_value(int input) {\n    return input + 1;\n}\n";
const size = Buffer.byteLength(source);
const blob = createHash("sha1").update("blob " + size + "\0" + source).digest("hex");
const raw = "https://raw.githubusercontent.com/" + repo + "/" + sha + "/" + path;
const readme = "# Parser\n\n![Image](https://images.invalid/track)\n\nThis parser converts [data](https://example.com) into typed values for embedded systems.";
const docSize = Buffer.byteLength(readme);
const docHash = createHash("sha1").update("blob " + docSize + "\0" + readme).digest("hex");
const docURL = raw.replace(path, "README.md");
const issue = {
  number: 42, title: "parse_value returns the wrong value", body: "See src/parser.c:2",
  repository_url: api, html_url: url + "/issues/42", state: "open", labels: ["good first issue"], comments: 0,
  created_at: "2026-01-01T12:00:00Z", updated_at: "2026-01-02T12:00:00Z",
};
const pull = { ...issue, number: 43, title: "Refactor the parser", html_url: url + "/pull/43", pull_request: {} };

async function explore(page: Page, baseURL: string, empty = false, paginated = false, matches = false) {
  const calls: string[] = [];
  const metadata = new Map<string, object>([
    [api, {
      full_name: repo, private: false, visibility: "public", default_branch: "main", has_issues: true,
      language: "C", description: "A sample C parser", open_issues_count: empty ? 0 : 2, stargazers_count: 10,
    }],
    [api + "/issues/42", issue],
    [api + "/issues/42/timeline?per_page=100", []],
    [api + "/commits/main", { sha, commit: { tree: { sha: tree } } }],
    [api + "/git/trees/" + tree + "?recursive=1", {
      sha: tree, truncated: false, tree: [
        { type: "blob", mode: "100644", path, size, sha: blob },
        { type: "blob", mode: "100644", path: "README.md", size: docSize, sha: empty ? sha : docHash },
        { type: "blob", mode: "100644", path: "CONTRIBUTING.md", size, sha: blob },
      ],
    }],
  ]);
  await page.route("**/*", async route => {
    const request = route.request();
    const target = new URL(request.url());
    expect(request.method()).toBe("GET");
    if (target.origin === baseURL && !target.pathname.startsWith("/api/") &&
        !["fetch", "xhr", "eventsource"].includes(request.resourceType())) return route.continue();
    const headers = await request.allHeaders();
    expect(headers.authorization).toBeUndefined();
    expect(headers.cookie).toBeUndefined();
    calls.push(target.href);
    const cors = { "access-control-allow-origin": "*" };
    if (target.origin + target.pathname === api + "/issues") {
      expect(target.searchParams.get("state")).toBe("open");
      expect(target.searchParams.get("per_page")).toBe("30");
      const page = target.searchParams.get("page");
      expect(paginated ? ["1", "2"] : ["1"]).toContain(page);
      const rows = paginated && page === "1" ? Array(30).fill(pull) : matches ? [
        { ...issue, number: 41, title: "Compiler migration", labels: ["advanced"], assignees: [{login: "someone"}] },
        issue,
        { ...issue, number: 40, title: "Fix spelling in Python tutorial", labels: [{name:"documentation"}], body: "" },
      ] : [pull, issue];
      return route.fulfill({ json: empty ? [] : rows, headers: cors });
    }
    if (target.href === docURL) return route.fulfill({ body: readme, headers: cors, contentType: "text/plain" });
    if (target.href === raw.replace(path, "CONTRIBUTING.md")) return route.fulfill({ body: source, headers: cors, contentType: "text/plain" });
    if (target.href === raw) return route.fulfill({ body: source, headers: cors, contentType: "text/plain" });
    const json = metadata.get(target.href);
    if (json) return route.fulfill({ json, headers: cors });
    throw new Error("Unexpected request: " + target.href);
  });
  await page.goto("/");
  await page.getByLabel("GitHub repository or issue URL", { exact: true }).fill(url);
  await page.getByRole("button", { name: "Explore repository" }).click();
  return calls;
}

test("repository exploration excludes pull requests and opens pinned C source for the chosen issue", async ({ page, baseURL }) => {
  const calls = await explore(page, baseURL!);
  const choice = page.getByRole("button", { name: new RegExp(issue.title) });
  await expect(choice).toBeVisible();
  await expect(page.getByText(pull.title, { exact: false })).toHaveCount(0);
  await expect(page.getByLabel("Pinned source")).toHaveCount(0);
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await choice.click();
  await expect(page.getByLabel("Pinned source")).toContainText("return input + 1;");
  await expect(page.getByLabel("Open line 2 on GitHub")).toHaveAttribute("href", url + "/blob/" + sha + "/" + path + "#L2");
  await expect(page.getByLabel("Issue review").getByRole("link", { name: /example\/demo/ })).toHaveAttribute("href", issue.html_url);
  expect(calls).toContain(raw);
});

test("a repository with no open issues never triggers an issue analysis", async ({ page, baseURL }) => {
  const calls = await explore(page, baseURL!, true);
  await expect(page.getByLabel("Repository overview")).toContainText("A sample C parser");
  await expect(page.getByText(/no open issues/i)).toBeVisible();
  await expect(page.getByLabel("Pinned source")).toHaveCount(0);
  expect(calls.some(call => call.startsWith(api + "/issues/"))).toBe(false);
});

test("a page of pull requests still offers the next page and reuses the pinned tree", async ({ page, baseURL }) => {
  const calls = await explore(page, baseURL!, false, true);
  await page.getByRole("button", { name: "Load more issues" }).click();
  await page.getByLabel("Find a file").fill("parser");
  await expect(page.getByRole("link", { name: "src/parser.c" })).toHaveAttribute("href", url + "/blob/" + sha + "/" + path);
  await page.getByRole("button", { name: new RegExp(issue.title) }).click();
  await expect(page.getByLabel("Pinned source")).toBeVisible();
  await page.getByText("Back to open issues", { exact: false }).click();
  await expect(page.getByRole("button", { name: new RegExp(issue.title) })).toBeVisible();
  expect(calls.filter(call => call.includes("/git/trees/"))).toHaveLength(1);
  expect(calls.filter(call => call.includes("/issues?"))).toHaveLength(2);
  expect(calls).not.toContain(api + "/issues/42");
});

test("project introduction uses pinned prose, filters issues and stays visible in the guide", async ({ page, baseURL }) => {
  const calls = await explore(page, baseURL!);
  const intro = page.getByLabel("Repository overview");
  await expect(intro).toContainText("This parser converts data into typed values");
  await expect(intro.getByRole("link", {name: /CONTRIBUTING/})).toHaveAttribute("href", url + "/blob/" + sha + "/CONTRIBUTING.md");
  await expect(intro.getByRole("link", {name: /Explore the implementation/})).toHaveAttribute("href", url + "/tree/" + sha + "/src/");
  await page.getByRole("button", { name: "Good first issue", exact: true }).click();
  await page.getByRole("button", { name: "Unassigned" }).click();
  const query = page.getByLabel("Search loaded issues");
  await query.fill("other");
  await expect(page.getByText(/No matches/)).toBeVisible();
  await query.fill("#42");
  await page.getByRole("button", { name: new RegExp(issue.title) }).click();
  await expect(page.getByLabel("Pinned source")).toBeVisible();
  await expect(intro).toContainText("This parser converts data into typed values");
  expect(calls.filter(call => call === docURL)).toHaveLength(1);
});

test("reading path links to pinned files and issue fit is optional and explained", async ({ page, baseURL }) => {
  const calls = await explore(page, baseURL!, false, false, true);
  await page.getByText("Explore the project map", { exact:true }).click();
  const map = page.locator(".project-map");
  await expect(map.getByRole("link", { name: "CONTRIBUTING.md" })).toHaveAttribute("href", url + "/blob/" + sha + "/CONTRIBUTING.md");
  await map.getByRole("button", {name:/Code$/}).click();
  await expect(map.getByRole("link", {name:path})).toHaveAttribute("href",url + "/blob/" + sha + "/" + path);
  const options = page.locator(".issue-choice");
  await expect(options.first()).toContainText("Compiler migration");
  await expect(options.first()).toContainText("Assigned");
  await expect(options.first()).toContainText("Potentially advanced");
  const count = calls.length;
  await page.getByText("Find issues that fit my skills", {exact:true}).click();
  await page.getByLabel("Experience", {exact:true}).selectOption("First contribution");
  await expect(options.first()).toContainText(issue.title);
  await page.getByLabel("Preferred language").selectOption("Python");
  await page.getByLabel("Time available").selectOption("A short session");
  await page.getByLabel("Contribution type").selectOption("Documentation");
  await expect(options.first()).toContainText("Python mentioned");
  await expect(options.first()).toContainText("Small edit suggested");
  await expect(options.first()).toContainText("Documentation clue");
  await expect(options.last()).toContainText("Assigned");
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.getByRole("button",{name:"Reset preferences"}).click();
  await expect(options.first()).toContainText("Compiler migration");
  expect(calls).toHaveLength(count);
});
