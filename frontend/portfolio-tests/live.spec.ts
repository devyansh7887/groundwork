import { createHash } from "node:crypto";
import { expect, test, type Page } from "@playwright/test";

const repo = "example/demo";
const api = "https://api.github.com/repos/" + repo;
const issue = "https://github.com/" + repo + "/issues/42";
const sha = "a".repeat(40);
const tree = "b".repeat(40);
const path = "src/parser.py";
const source = "def parse_value(text):\n    return text.strip()\n";
const size = Buffer.byteLength(source);
const blob = createHash("sha1").update("blob " + size + "\0" + source).digest("hex");
const raw = "https://raw.githubusercontent.com/" + repo + "/" + sha + "/" + path;
const metadata = new Map<string, object>([
  [api, { full_name: repo, private: false, visibility: "public", default_branch: "main" }],
  [api + "/issues/42", {
    number: 42, title: "parse_value fails on None", body: "See src/parser.py line 2", repository_url: api,
  }],
  [api + "/commits/main", { sha, commit: { tree: { sha: tree } } }],
  [api + "/git/trees/" + tree + "?recursive=1", {
    sha: tree, truncated: false, tree: [{ type: "blob", mode: "100644", path, size, sha: blob }],
  }],
]);

async function mockGitHub(page: Page, baseURL: string, limited = false) {
  const requests: string[] = [];
  await page.route("**/*", async route => {
    const request = route.request();
    const url = new URL(request.url());
    if (url.origin === baseURL && request.method() === "GET" && !url.pathname.startsWith("/api/") &&
        !["fetch", "xhr", "eventsource"].includes(request.resourceType())) return route.continue();
    requests.push(request.url());
    const headers = await request.allHeaders();
    expect(request.method()).toBe("GET");
    expect(headers.authorization).toBeUndefined();
    expect(headers.cookie).toBeUndefined();
    const cors = { "access-control-allow-origin": "*" };
    if (limited && metadata.has(url.href)) {
      return route.fulfill({ status: 429, headers: cors, json: { message: "Rate limit exceeded" } });
    }
    if (url.href === raw) return route.fulfill({ body: source, headers: cors, contentType: "text/plain" });
    const json = metadata.get(url.href);
    if (json) return route.fulfill({ json, headers: cors });
    throw new Error("Unexpected request: " + url.href);
  });
  await page.goto("/");
  return requests;
}

async function submit(page: Page, url: string) {
  await page.getByLabel("GitHub repository or issue URL", { exact: true }).fill(url);
  await page.getByRole("button", { name: "Analyze issue", exact: true }).click();
}

test("a public issue opens live source at the pinned revision without any private API", async ({ page, baseURL }) => {
  const requests = await mockGitHub(page, baseURL!);
  await submit(page, issue);
  await expect(page.getByLabel("Pinned source")).toContainText("return text.strip()");
  await expect(page.getByLabel("Open line 2 on GitHub")).toHaveAttribute(
    "href", "https://github.com/" + repo + "/blob/" + sha + "/" + path + "#L2",
  );
  await expect(page.getByRole("button", { name: "Generate draft" })).toHaveCount(0);
  expect(requests.sort()).toEqual([...metadata.keys(), raw].sort());
});

test("rejects lookalike hosts before contacting GitHub", async ({ page, baseURL }) => {
  const requests = await mockGitHub(page, baseURL!);
  await submit(page, "https://github.com.invalid/example/demo/issues/42");
  await expect(page.getByRole("main").getByRole("alert")).toContainText(/GitHub/i);
  expect(requests).toEqual([]);
});

test("reports a GitHub rate limit without falling back to a recorded result", async ({ page, baseURL }) => {
  const requests = await mockGitHub(page, baseURL!, true);
  await submit(page, issue);
  await expect(page.getByRole("main").getByRole("alert")).toContainText(/rate limit/i);
  await expect(page.getByLabel("Pinned source")).toHaveCount(0);
  await expect(page.getByLabel("Unified diff")).toHaveCount(0);
  expect(requests.length).toBeGreaterThan(0);
  expect(requests).not.toContain(raw);
});

test("unverified file bytes cannot appear as pinned source", async ({ page, baseURL }) => {
  await mockGitHub(page, baseURL!);
  await page.route(raw, route => route.fulfill({
    headers: { "access-control-allow-origin": "*" }, body: source.replace("strip", "lower"),
  }));
  await submit(page, issue);
  await expect(page.getByRole("main").getByRole("alert")).toContainText("No readable source matched");
  await expect(page.getByLabel("Pinned source")).toHaveCount(0);
});

test("a pull request cannot be treated as an issue", async ({ page, baseURL }) => {
  const requests = await mockGitHub(page, baseURL!);
  await page.route(api + "/issues/42", route => route.fulfill({
    headers: { "access-control-allow-origin": "*" }, json: { ...metadata.get(api + "/issues/42"), pull_request: {} },
  }));
  await submit(page, issue);
  await expect(page.getByRole("main").getByRole("alert")).toContainText("pull request");
  expect(requests).toEqual([api]);
});

test("results stay in memory across views and refresh never resubmits an issue", async ({ page, baseURL }) => {
  const requests = await mockGitHub(page, baseURL!);
  await submit(page, issue + "#issuecomment-23");
  await expect(page.getByLabel("Pinned source")).toBeVisible();
  await page.getByRole("button", { name: "Demo", exact: true }).click();
  await expect(page.getByText("Read-only demo")).toBeVisible();
  await page.goBack();
  await expect(page.getByLabel("Pinned source")).toBeVisible();
  await page.reload();
  await expect(page.getByText(/held in memory/)).toBeVisible();
  await expect(page.getByLabel("Pinned source")).toHaveCount(0);
  expect(requests.sort()).toEqual([...metadata.keys(), raw].sort());
});

test("closed issues show related work and keep practice separate from submission", async ({page,baseURL})=>{
  await mockGitHub(page,baseURL!);
  const options={headers:{"access-control-allow-origin":"*"}};
  await page.route(api+"/issues/42", route=>route.fulfill({...options,json:{...metadata.get(api+"/issues/42"),
    state:"closed",assignees:[{login:"maintainer"}],body:"**Patch**\n```diff\n--- a/src/parser.py\n+++ b/src/parser.py\n@@ -1 +1 @@\n-a\n+b\n```"}}));
  await page.route(api+"/issues/42/timeline?per_page=100",route=>route.fulfill({...options,json:[
    {event:"cross-referenced",source:{issue:{repository_url:api,title:"Correct parser",number:43,state:"closed",
      body:"See `src/parser.py`",pull_request:{merged_at:"2026-01-01"}}}},
  ]}));
  await submit(page,issue);
  await expect(page.getByText("Practice on a closed issue")).toBeVisible();
  await expect(page.getByText(/Merged PR #43/)).toHaveAttribute("href","https://github.com/example/demo/pull/43");
  await page.getByText("Files mentioned in PR #43").click();
  await expect(page.locator(".lesson details a")).toHaveAttribute("href","https://github.com/example/demo/blob/"+sha+"/src/parser.py");
  await page.getByText("4. Make a fix",{exact:true}).click();
  await page.getByText(/Inspect the reporter/).click();
  await expect(page.getByText("Save proposed patch")).toHaveAttribute("download","reporter.patch");
  await page.getByText("6. Submit",{exact:true}).click();
  await expect(page.getByText(/Choose an open issue/)).toBeVisible();
  await expect(page.locator('a[href*="/compare/"],a[href$="/fork"]')).toHaveCount(0);
});

test("opted-in progress survives refresh, retains edits and never replays GitHub requests", async ({page,baseURL})=>{
  const calls = await mockGitHub(page,baseURL!);
  await submit(page,issue);
  const btn = (name:string)=>page.getByRole("button",{name,exact:true});
  await btn("Save on this device").click();
  await page.getByLabel("Private notes").fill("Try an empty input");
  await btn("3. Reproduce").click();
  await page.getByLabel("Regression test sketch").fill("my regression");
  await page.getByText(/Stuck\?/).click();
  await page.getByLabel(/Paste a short error/).fill("ModuleNotFoundError: private detail");
  await expect(page.getByText(/missing a dependency/)).toBeVisible();
  await btn("4. Make a fix").click();
  await page.getByText("Review a candidate patch").click();
  const patch="--- a/src/parser.py\n+++ b/src/parser.py\n@@ -2 +2 @@\n-    return text.strip()\n+    return text\n";
  await page.getByLabel("Load a local patch").setInputFiles({name:"fix.patch",mimeType:"text/plain",buffer:Buffer.from(patch)});
  await expect(page.getByLabel("Edit source excerpt")).toHaveValue(source.replace("text.strip()","text"));
  await page.getByLabel("Edit source excerpt").fill("first draft");
  await btn("Keep this version").click();
  await page.getByLabel("Edit source excerpt").fill("next draft");
  const count=calls.length;
  await page.reload();
  await expect(page.getByLabel("Edit source excerpt")).toHaveValue("next draft");
  await expect(page.getByLabel("Private notes")).toHaveValue("Try an empty input");
  expect(await page.evaluate(()=>JSON.stringify(localStorage))).not.toContain("private detail");
  page.once("dialog",d=>d.accept());
  await btn("Restore latest").click();
  await expect(page.getByLabel("Edit source excerpt")).toHaveValue("first draft");
  await btn("Groundwork").click();
  await btn("Resume").click();
  await btn("3. Reproduce").click();
  await expect(page.getByLabel("Regression test sketch")).toHaveValue("my regression");
  expect(calls).toHaveLength(count);
  await btn("Groundwork").click();
  page.once("dialog",d=>d.accept());
  await btn("Remove").click();
  await expect(btn("Resume")).toHaveCount(0);
});

test("follow-up separates check runs from local claims and shows commit-specific reviews",async({page,baseURL})=>{
  await mockGitHub(page,baseURL!);
  const fixture = (url:string,json:object)=>page.route(api+url,r=>r.fulfill({json,headers:{"access-control-allow-origin":"*"}}));
  await fixture("/pulls/12",{number:12,state:"open",merged:false,head:{sha}});
  await fixture("/pulls/12/reviews?per_page=100",[{state:"CHANGES_REQUESTED",commit_id:sha,body:"Add a negative case."}]);
  await fixture("/commits/"+sha+"/check-runs?per_page=100",{total_count:2,check_runs:[{name:"lint",conclusion:"success"},{name:"tests",conclusion:"failure"}]});
  await submit(page,issue);
  await page.getByText("Track a public PR").click();
  await page.getByLabel("PR number").fill("12");
  await page.getByText("Check reviews and CI").click();
  await expect(page.getByText(/1 of 2 GitHub checks succeeded/)).toBeVisible();
  await expect(page.getByText(/Add a negative case/)).toBeVisible();
  await expect(page.getByText(/tests · failure/)).toBeVisible();
});
