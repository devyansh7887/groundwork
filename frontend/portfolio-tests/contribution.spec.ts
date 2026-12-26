import { expect, test } from "@playwright/test";
import { createHash } from "node:crypto";
import { execFileSync, spawnSync } from "node:child_process";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import AxeBuilder from "@axe-core/playwright";

test("a real local regression and fix unlock only the matching fork comparison", async ({page, baseURL}, testInfo) => {
  const cwd = testInfo.outputPath("checkout");
  mkdirSync(cwd, { recursive: true });
  const env = { ...process.env, GIT_CONFIG_GLOBAL: "/dev/null", GIT_CONFIG_NOSYSTEM: "1" };
  const git = (...args: string[]) => execFileSync("git", args, {cwd, env, encoding:"utf8"}).trim();
  git("init", "-q", "-b", "fix-42");
  git("config", "user.name", "Fixture");
  git("config", "user.email", "fixture@example.invalid");
  git("remote", "add", "upstream", "https://github.com/example/demo.git");
  const source = "def add_one(n):\n    return n\n";
  const path = "maths.py";
  writeFileSync(resolve(cwd,path), source);
  git("add",path); git("commit","-qm","Baseline");
  const sha = git("rev-parse","HEAD"), tree = git("rev-parse","HEAD^{tree}");
  const blob = createHash("sha1").update("blob " + source.length + "\0" + source).digest("hex");
  const url = "https://github.com/example/demo";
  const api = "https://api.github.com/repos/example/demo";
  const info = {full_name:"example/demo",visibility:"public",private:false,default_branch:"main"};
  const metadata = new Map<string,object>([
    [api,info],
    [api+"/issues/42",{number:42,state:"open",repository_url:api,title:"add_one returns its input",body:"A".repeat(416) + "🙂 more context\n## Expected\nReturn n + 1.",labels:[{name:"good first issue"}]}],
    [api+"/issues/42/timeline?per_page=100",[]],
    [api+"/commits/main",{sha,commit:{tree:{sha:tree}}}],
    [api+"/git/trees/"+tree+"?recursive=1",{sha:tree,tree:[{type:"blob",path,size:source.length,mode:"100644",sha:blob}]}],
    ["https://api.github.com/repos/helper/demo",{...info,full_name:"helper/demo",parent:{full_name:info.full_name}}],
  ]);
  const ref = "https://api.github.com/repos/helper/demo/git/ref/heads/fix-42";
  const raw = "https://raw.githubusercontent.com/example/demo/"+sha+"/"+path;
  await page.route("**/*", async route => {
    const req = route.request(), u = req.url();
    expect(req.method()).toBe("GET");
    if (u.startsWith(baseURL+"/") && !u.includes("/api/")) return route.continue();
    const headers={"access-control-allow-origin":"*"};
    if(u===raw) return route.fulfill({body:source,headers});
    if(metadata.has(u)) return route.fulfill({json:metadata.get(u),headers});
    throw new Error("Unexpected outbound request "+u);
  });
  await page.goto("/");
  await page.getByLabel("GitHub repository or issue URL").fill(url+"/issues/42");
  const button = (name:string) => page.getByRole("button",{name,exact:true});
  await button("Analyze issue").click();
  await expect(page.getByText(/Beginner candidate/)).toBeVisible();
  await expect(page.getByText("Plan your contribution")).toBeVisible();
  const report = await new AxeBuilder({page}).withTags(["wcag2a","wcag2aa","wcag21aa"]).analyze();
  expect(report.violations.map(v => v.id)).toEqual([]);
  await button("6. Submit").click();
  await expect(page.getByText("Before you submit")).toBeVisible();
  await expect(page.locator('a[href*="/compare/"]')).toHaveCount(0);
  await button("1. Understand").click();
  await page.getByLabel(/I checked the discussion/).check();
  await button("2. Set up").click();
  await page.getByLabel("GitHub username").fill("helper");
  await expect(page.locator(".lesson pre")).toContainText("git clone https://github.com/helper/demo.git");
  await button("3. Reproduce").click();
  writeFileSync(resolve(cwd,"test_case.py"),"from maths import add_one\nassert add_one(5) == 6\n");
  git("add","test_case.py");
  function run(phase:string) {
    const out = testInfo.outputPath(phase+".json");
    const result=spawnSync("python3",["-I",resolve("public/groundwork-check.py"),"--base",sha,"--phase",phase,
      "--repo","example/demo","--issue","42","--out",out,"--","python3","-B","test_case.py"],{cwd,env});
    expect(result.status, result.stderr?.toString()).toBe(phase==="before"?1:0);
    return out;
  }
  const before = run("before");
  await page.getByLabel("Import before report").setInputFiles(before);
  await page.getByLabel(/I saw the reported bug/).check();
  await button("4. Make a fix").click();
  await page.getByLabel(/Explain your change/).fill("Increment the argument before returning.");
  writeFileSync(resolve(cwd,path),source.replace("return n","return n + 1"));
  git("commit","-qam","Add one and cover it with a regression");
  await button("5. Test").click();
  const after=run("after");
  const control=page.getByLabel("Import after report");
  await control.setInputFiles(before);
  await expect(page.locator(".lesson [role=alert]")).toContainText("Wrong phase");
  const wrong = {...JSON.parse(readFileSync(after,"utf8")),command:["true"]};
  await control.setInputFiles({name:"other.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify(wrong))});
  await expect(page.locator(".lesson [role=alert]")).toContainText("same regression command");
  await control.setInputFiles(after);
  await expect(page.getByText(/Local command exited 0/)).toBeVisible();
  await page.getByLabel(/I verified the regression/).check();
  await button("6. Submit").click();
  metadata.set(ref,{object:{sha}});
  await button("Check published commit").click();
  await expect(page.locator(".lesson [role=alert]")).toContainText("differs");
  await expect(page.locator('a[href*="/compare/"]')).toHaveCount(0);
  metadata.set(ref,{object:{sha:git("rev-parse","HEAD")}});
  await button("Check published commit").click();
  await expect(page.getByText("Open GitHub comparison")).toHaveAttribute("href",url+"/compare/main...helper:fix-42?expand=1");
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
});
