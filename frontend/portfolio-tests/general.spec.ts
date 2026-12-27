import { test, expect } from "@playwright/test";
import { guideFor } from "../src/contribution";
import { ranker } from "../src/localize";
import { orientation } from "../src/introduction";
import { example, type Analysis } from "../src/snapshots";

function fixture(path: string, code: string, title: string, body: string, paths: string[]): Analysis {
  const rank = ranker(title, body);
  return {
    ...example.analysis,
    files: [rank.excerpt(path,code,"1".repeat(40)).file],
    issue: { title, body, number: 97 },
    guide: { branch:"main", state:"open", archived:false, related:[], labels:[], assignees:[], paths, timelineRead:true },
  };
}

test("an unfamiliar traceback points at an exact file and suggests its corresponding regression", () => {
  const title = "strip_prefix breaks on an empty value";
  const body = 'File "src/reader/normalize.py", line 31\n## Expected\nPreserve blank strings.';
  const paths = ["pytest.ini", "tests/test_normalize.py", "tests/test_write.py"];
  const code = "\n".repeat(29) + "def strip_prefix(text):\n    return text[0]\n";
  const file = "src/reader/normalize.py";
  const data = fixture(file,code,title,body,paths);
  const {pathScore} = ranker(title,body);
  expect(pathScore(file)).toBeGreaterThan(pathScore("other/normalize.py"));
  expect(data.files[0].focus).toEqual(31);
  data.files.push(ranker(title,body).excerpt("src/reader/wrapper.py","return strip_prefix(v)","1".repeat(40)).file);
  const guide = guideFor(data);
  expect(guide.cause).toContain("wrapper.py line 1");
  expect(guide.cause).toContain("line 31 near strip_prefix");
  expect(guide.testPaths[0]).toBe("tests/test_normalize.py");
  expect(guide.tests[0]).toBe("python -m pytest tests/test_normalize.py");
  expect(guide.scaffold).toContain("strip_prefix(FAILING_INPUT)");
  expect(guide.expected).toBe("Preserve blank strings.");
  expect(guide.strategy).toContain("an empty value");
});

test("the same diagnosis rules handle other toolchains and never execute issue text", () => {
  const data = fixture("lib/queue.ts","export function waitForJob() {}", "waitForJob hangs", "## Steps\n$(untrusted)", ["package.json","yarn.lock"]);
  const guide = guideFor(data);
  expect(guide.scaffold).toContain("waitForJob(FAILING_INPUT)");
  expect(guide.reproduction).toContain("timeout");
  expect(guide.tests).toEqual([]);
  data.overview = {jsTest:true,summary:"",language:"",readme:"",excerpt:false,landmarks:[]};
  expect(guideFor(data).tests).toEqual(["yarn test"]);
  expect(orientation("## Usage", "# Development\nInstall third-party scripts","CONTRIBUTING.md",new Set(["go.mod"])))
    .toBe("In CONTRIBUTING.md, look for “Development”. In README, look for “Usage”. Check go.mod for build requirements before installing dependencies.");
  const unsafe = fixture("text.py", "def remove(value):\n    pass", "remove fails", "", ["pytest.ini","tests/test_remove;echo.py"]);
  expect(guideFor(unsafe).tests).toEqual(["python -m pytest"]);
});

import { previewPatch } from "../src/importPatch";

test("local draft preview refuses stale context, extra hunks and unrelated files",()=>{
  const source=ranker("read","").excerpt("lib.py","def read():\n    return 1\n","a".repeat(40)).file;
  const diff="--- a/lib.py\n+++ b/lib.py\n@@ -2 +2 @@\n-    return 1\n+    return 2\n";
  expect(previewPatch(diff,source)).toBe("def read():\n    return 2\n");
  expect(()=>previewPatch(diff.replace("return 1","return 3"),source)).toThrow();
  expect(()=>previewPatch(diff+diff,source)).toThrow();
  expect(()=>previewPatch(diff.replaceAll("lib.py","file.py"),source)).toThrow();
});
