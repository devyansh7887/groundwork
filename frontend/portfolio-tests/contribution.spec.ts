import { expect, test } from "@playwright/test";
import { createHash } from "node:crypto";
import { execFileSync, spawnSync } from "node:child_process";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import {parseProof, proofLabel} from "../src/proof";
import type {Analysis} from "../src/snapshots";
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
  await page.getByLabel("Edit source excerpt").fill(source.replace("return n","return n + 1"));
  const patch = testInfo.outputPath("groundwork.patch");
  const started = page.waitForEvent("download");
  await page.getByText("Download my patch",{exact:true}).click();
  await (await started).saveAs(patch);
  git("apply","--check",patch);
  git("apply",patch);
  expect(readFileSync(resolve(cwd,path),"utf8")).toBe(source.replace("return n","return n + 1"));
  git("commit","-qam","Add one and cover it with a regression");
  await button("5. Test").click();
  const after=run("after");
  const control=page.getByLabel("Import after report");
  await control.setInputFiles(before);
  await expect(page.locator(".lesson [role=alert]")).toContainText("Wrong phase");
  const wrong = {...JSON.parse(readFileSync(after,"utf8")),command:["true"]};
  await control.setInputFiles({name:"other.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify(wrong))});
  await expect(page.locator(".lesson [role=alert]")).toContainText("same regression command");
  const missingTest = JSON.parse(readFileSync(after,"utf8"));
  missingTest.files.find((f:{path:string})=>f.path==="test_case.py").sha256 = "0".repeat(64);
  await control.setInputFiles({name:"modified.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify(missingTest))});
  await expect(page.locator(".lesson [role=alert]")).toContainText("regression file changed");
  await control.setInputFiles(after);
  await expect(page.getByText(/Local command exited 0/)).toBeVisible();
  await page.getByLabel(/I verified the regression/).check();
  await button("6. Submit").click();
  const title = "Fix user's value $(printf injection) --help";
  const description = "Regression for #42 with private notes for review";
  await page.getByLabel("PR title").fill(title);
  await page.getByLabel("PR description").fill(description);
  await button("5. Test").click();
  await button("6. Submit").click();
  await expect(page.getByLabel("PR title")).toHaveValue(title);
  await expect(page.getByLabel("PR description")).toHaveValue(description);
  metadata.set(ref,{object:{sha}});
  await button("Check published commit").click();
  await expect(page.locator(".lesson [role=alert]")).toContainText("differs");
  await expect(page.locator('a[href*="/compare/"]')).toHaveCount(0);
  await expect(page.getByText("Create a draft with GitHub CLI")).toHaveCount(0);
  metadata.set(ref,{object:{sha:git("rev-parse","HEAD")}});
  await button("Check published commit").click();
  await expect(page.getByText("Open GitHub comparison")).toHaveAttribute("href",url+"/compare/main...helper:fix-42?expand=1");
  const saving = page.waitForEvent("download");
  await page.getByText("Save PR draft",{exact:true}).click();
  const draft = await saving;
  expect(draft.suggestedFilename()).toBe("pull-request.md");
  await draft.saveAs(testInfo.outputPath("pull-request.md"));
  expect(readFileSync(testInfo.outputPath("pull-request.md"),"utf8")).toBe(description);
  await page.getByText("Create a draft with GitHub CLI").click();
  const draftCommand = page.locator(".lesson details pre");
  const line = await draftCommand.innerText();
  // Substitute a shell function for gh. No network, credentials, or external executables.
  const args = execFileSync("/bin/bash",["--noprofile","--norc","-c",'gh() { printf "%s\\n" "$@"; }\n'+line],
    {cwd,env:{PATH:"/nonexistent",NODE_ENV:"test"},encoding:"utf8"}).trimEnd().split("\n");
  expect(args).toEqual(["pr","create","--draft","--repo=github.com/example/demo","--base=main","--head=helper:fix-42",
    "--title="+title,"--body-file=./pull-request.md"]);
  await page.getByLabel("PR title").fill("hidden\u202echaracters");
  await expect(draftCommand).toHaveCount(0);
  await page.getByLabel("PR title").fill(title);
  const submission = await new AxeBuilder({page}).withTags(["wcag2a","wcag2aa","wcag21aa"]).analyze();
  expect(submission.violations.map(v => v.id)).toEqual([]);
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
});

test("local evidence rejects missing, renamed, skipped or modified regressions", () => {
  const base = "1".repeat(40), head = "2".repeat(40);
  const data = {repo_url:"https://github.com/sample/test",issue:{number:42},sha:base} as Analysis;
  const testFile = {path:"test_case.py",sha256:"a".repeat(64)};
  const source = {path:"core.py",sha256:"b".repeat(64)};
  const before = parseProof({
    version:1,repo:"sample/test",issue:42,base,head:base,phase:"before",clean:false,branch:"fix-42",
    command:["python","-m","pytest"],exitCode:1,changed:[testFile.path],files:[testFile],diffSha256:"c".repeat(64),
    evidence:{mode:"junit",testFile:null,cases:[{id:"regression",result:"failed"},{id:"control",result:"passed"}]},
  },data,"before");
  const regression = {id:"regression",result:"passed"};
  const control = {id:"control",result:"passed"};
  const after = {...before,phase:"after",head,clean:true,exitCode:0,diffSha256:"d".repeat(64),
    files:[testFile,source],changed:[testFile.path,source.path],evidence:{...before.evidence,cases:[regression,control]}};
  const validate = (value:unknown) => parseProof(value,data,"after",before);
  expect(proofLabel(validate(after))).toContain("2 passed");
  for (const cases of [
    [control], [regression,regression], [control,{...regression,id:"other"}],
    [control,{...regression,result:"skipped"}], [control,{...regression,result:"failed"}],[],
  ]) expect(() => validate({...after,evidence:{...after.evidence,cases}})).toThrow();
  expect(()=>validate({...after,files:[source],changed:[source.path]})).toThrow(/regression file/);
  expect(()=>validate({...after,files:[testFile],changed:[testFile.path]})).toThrow(/separate fix/);
});
