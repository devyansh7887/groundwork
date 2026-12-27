import { declaration } from "./localize";
import type { Analysis } from "./snapshots";

type Guide = {
  testPaths: string[]; scaffold: string;
  summary: string; skills: string[]; difficulty: string; cause: string; strategy: string;
  reproduction: string; expected: string; tests: string[]; patch: string; docs: string[]; steps: string[];
};

// Keep the reporter's code separate from prose. Never put it in a shell command.
function sections(body: string) {
  const parts = new Map<string, string[]>();
  let heading = "introduction", fence = "", gathering = false, patch = "";
  const code: string[] = [];
  for (const line of body.replace(/\r\n?/g, "\n").split("\n")) {
    const marker = /^ {0,3}(`{3,}|~{3,})\s*(.*)$/.exec(line);
    if (fence) {
      if (marker && marker[1][0] === fence[0] && marker[1].length >= fence.length && !marker[2]) {
        if (gathering && code.some(l => l.startsWith("@@ ")) && code.some(l => l.startsWith("+++ "))) {
          patch = code.join("\n") + "\n";
        }
        fence = "";
      } else if (gathering) code.push(line);
      continue;
    }
    if (marker) {
      fence = marker[1];
      gathering = !patch && /^(?:diff|patch)$/i.test(marker[2].trim());
      code.length = 0;
      continue;
    }
    const label = /^(?:#{1,6}\s+(.{1,80})|\*\*(.{1,80}?)\*\*:?)$/.exec(line.trim());
    if (label) {
      heading = (label[1] || label[2]).toLowerCase().replace(/:$/, "").trim();
    } else if (line.trim()) {
      if (!parts.has(heading)) parts.set(heading, []);
      parts.get(heading)!.push(line.trim());
    }
  }
  function text(pattern: RegExp) {
    for (const [key, lines] of parts) {
      if (!pattern.test(key)) continue;
      const prose = lines.join(" ").replace(/[`*]/g, "");
      return prose.length > 420 ? Array.from(prose).slice(0, 417).join("") + "…" : prose;
    }
    return "";
  }
  return { text, patch };
}

function toolchain(path: string, paths: Set<string>, jsTest?: boolean) {
  const has = (file: string) => paths.has(file);
  const commands = (language: string, setup: string, ...tests: string[]) => ({ language, setup, tests });
  if (/\.blood$/.test(path) || (!path && has("package.blood"))) {
    const folder = /^pkg\/[a-zA-Z0-9_-]+(?=\/)/.exec(path)?.[0];
    const scope = folder ? " " + folder : "";
    return commands("Blood", "Use the Blood compiler release specified by the project. Follow the README for installation, then check the workspace instructions before loading the project.",
      "blood test" + scope, "blood check" + scope, "blood lint" + scope);
  }
  if (/\.py$/.test(path) || (!path && has("pyproject.toml"))) {
    return commands("Python", "Create a fresh virtual environment with the supported Python version. Install the project’s test dependencies as described in its contributor guide.",
      paths.has("pytest.ini") || paths.has("pyproject.toml") || paths.has("tox.ini") ? "python -m pytest" : "python -m unittest discover");
  }
  if (/\.[cm]?[jt]sx?$/.test(path) || (!path && has("package.json"))) {
    const manager = has("pnpm-lock.yaml") ? "pnpm" : has("yarn.lock") ? "yarn" : has("bun.lock") ? "bun" : "npm";
    return commands(path.endsWith("ts") || path.endsWith("tsx") ? "TypeScript" : "JavaScript",
      "Check the Node or Bun version and the test script in package.json. Review install scripts before installing dependencies with the project’s package manager.",
      ...(has("package.json") && jsTest ? [manager + " test"] : []));
  }
  if (path.endsWith(".rs")) return commands("Rust", "Check the Rust toolchain and workspace members in Cargo.toml.", ...(has("Cargo.toml") ? ["cargo test"] : []));
  if (path.endsWith(".go")) return commands("Go", "Use the Go version in go.mod and check the required services.", ...(has("go.mod") ? ["go test ./..."] : []));
  if (path.endsWith(".java")) return commands("Java", "Match your JDK to the project and inspect its build configuration before running the unit tests.",
    ...has("pom.xml") ? ["mvn test"] : has("build.gradle") || has("build.gradle.kts") ? ["gradle test"] : []);
  return commands(/\.(c|h|cc|cpp|hpp)$/.test(path) ? "C/C++" : "Source navigation",
    "Find the supported toolchain and test command in the contributor guide or CI configuration. Check any required services and versions before building.");
}

// A link can contain any validated path. Only simple relative file names are
// allowed in suggested runner arguments. Issue text is never part of a command.
function nearby(a: Analysis, path: string, paths: Set<string>) {
  const base = path.split("/").pop()!.replace(/\.[^.]+$/, "").toLowerCase();
  const folder = path.slice(0, path.lastIndexOf("/") + 1);
  const mentioned = new Set(a.guide?.related.flatMap(pr => pr.mentions));
  const stem = path.split("/").slice(0,-1).filter(x => !["src","lib","pkg","app"].includes(x));
  const tests = [...paths].filter(p => /(?:^|\/)(?:tests?\/|__tests__\/|test_)|[_.](?:tests?|spec)\.|Test\.java$/.test(p) &&
    /\.(blood|py|[cm]?[jt]sx?|rs|go|java|cpp|cc|c)$/i.test(p));
  return tests.map(p => {
    const parts = p.split("/");
    const name = parts.pop()!.toLowerCase();
    return {p, score: (mentioned.has(p) ? 100 : 0) + (base && name.includes(base) ? 30 : 0) +
      (folder && p.startsWith(folder) ? 15 : 0) + stem.filter(x => parts.includes(x)).length * 8};
  }).filter(x => x.score > 0 || tests.length === 1)
    .sort((a,b) => b.score - a.score || a.p.localeCompare(b.p)).slice(0,4).map(x => x.p);
}

function starterTest(language: string, name: string, issue: number, pytest: boolean) {
  const call = name || "FUNCTION_UNDER_TEST";
  switch (language) {
    case "Python": return pytest
      ? `def test_issue_${issue}():\n    actual = ${call}(FAILING_INPUT)\n    assert actual == EXPECTED_RESULT`
      : `class Regression(unittest.TestCase):\n    def test_issue_${issue}(self):\n        self.assertEqual(${call}(FAILING_INPUT), EXPECTED_RESULT)`;
    case "TypeScript":
    case "JavaScript": return `test("issue ${issue}", () => {\n  const actual = ${call}(FAILING_INPUT);\n  expect(actual).toEqual(EXPECTED_RESULT);\n});`;
    case "Rust": return `#[test]\nfn issue_${issue}() {\n    assert_eq!(${call}(FAILING_INPUT), EXPECTED_RESULT);\n}`;
    case "Go": return `func TestIssue${issue}(t *testing.T) {\n    got := ${call}(FAILING_INPUT)\n    if got != EXPECTED_RESULT { t.Errorf("unexpected result: %v", got) }\n}`;
    case "Java": return `@Test void issue${issue}() {\n    assertEquals(EXPECTED_RESULT, ${call}(FAILING_INPUT));\n}`;
    case "C/C++": return `void test_issue_${issue}(void) {\n    assert(${call}(FAILING_INPUT) == EXPECTED_RESULT);\n}`;
    default: return `Case #${issue}\nGiven FAILING_INPUT from the smallest example\nWhen you call ${call} once\nThen compare the actual value with EXPECTED_RESULT`;
  }
}

function traceHint(a: Analysis, symbol: string) {
  if (symbol) {
    // Require a literal call, exclude the definition itself. Similar names
    // can still refer to different objects, so ask the contributor to verify.
    const call = new RegExp("\\b" + symbol + "\\s*\\(");
    for (const file of a.files) {
      const offset = file.quote.split("\n").findIndex(line =>
        !/^\s*(?:#|\/\/|\*)/.test(line) && call.test(line) && declaration(line) !== symbol);
      if (offset >= 0) return "Check whether " + file.path + " line " + (file.start + offset) +
        " calls this same " + symbol + ". Compare its arguments with the report.";
    }
  }
  return "Follow the input from the caller and note the first unexpected value.";
}

export function guideFor(a: Analysis): Guide {
  const title = a.issue?.title ?? "", body = a.issue?.body ?? "";
  const { patch, text } = sections(body);
  const paths = new Set(a.guide?.paths ?? []);
  const docs = [...paths].filter(p => /^(?:(?:\.github\/|docs\/)?(?:contributing|readme|agents|pull_request_template)(?:\.(?:md|rst|txt))?|docs\/(?:style|invariants|compiler-workflow)\.md)$/i.test(p));
  const file = a.files[0]?.path ?? "";
  const { language, setup, tests } = toolchain(file, paths, a.overview?.jsTest);
  const testPaths = nearby(a, file, paths);
  const steps = [setup];
  const adjacent = testPaths[0];
  const pytest = tests[0] === "python -m pytest";
  if (adjacent) {
    steps.push("Inspect " + adjacent + " for test setup, fixtures and assertions. Confirm that it covers the same behavior before adding your case.");
    if (pytest && /^[\w][\w./-]{0,239}\.py$/.test(adjacent)) tests.unshift("python -m pytest " + adjacent);
  }
  if (!tests.length) steps.push("There is no confirmed runner here. Check the contributor guide and CI workflow before replacing YOUR_TEST_COMMAND.");
  const source = a.files[0], line = source?.focus ?? source?.start;
  const symbol = source?.symbol && /^[A-Za-z_]\w{0,75}$/.test(source.symbol) ? source.symbol : "";
  const scaffold = starterTest(language, symbol, a.issue?.number ?? 0, pytest);
  const skills = [language, "Regression testing"];
  const problem = text(/^(?:description|summary|problem|bug description|what happened\??|introduction)$/);
  const cause = text(/^(?:root cause|cause|diagnosis|analysis)$/);
  const fix = text(/^(?:suggested fix|proposed (?:fix|solution)|solution|possible fix)$/);
  const repro = text(/reproduc|^steps$|^how to trigger/);
  const expected = text(/^expected|^desired/);
  const summary = problem || title.replace(/`/g, "") || "Read the report and clarify the behavior with the maintainer.";
  const starter = a.guide?.labels.some(label => /good[ _-]first[ _-]issue|beginner|starter/i.test(label));
  const location = file ? file + " line " + line : "the first call in the report";
  const target = symbol || "the affected operation";
  const cases = [
    [/\b(null|undefined|none|missing|empty|blank)\b/i, "Compare an absent value, an empty value and a normal input. Check validation before the first conversion."],
    [/\b(timeout|hangs?|hangs? indefinitely|never returns|deadlock)\b/i, "Set a short timeout in the test. Trace where execution stops and verify a normal request still completes."],
    [/\b(unicode|utf-?8|encoding|emoji|characters?)\b/i, "Compare one ASCII input with one affected character. Check where the text is encoded or measured."],
    [/\b(order|sorted|duplicate|twice|cache|mutat\w*)\b/i, "Run the operation twice. Compare outputs and check whether the first input or shared state changed."],
    [/\b(index|offset|boundary|off.by.one|overflow)\b/i, "Try values just below, at and just above the boundary. Check the last included element."],
  ] as const;
  const investigation = cases.find(([pattern]) => pattern.test(title + " " + problem))?.[1] ??
    "Compare one failing input with one working input. Change a single condition at a time.";
  const start = source?.reason === "Path and sample priority" ? "Only a path or sample hint is available. Confirm the match before editing." :
    (source?.reason ?? "No matched source") + ".";
  return {
    summary, skills, difficulty: starter ? "Beginner candidate · labeled by the project" : "Unrated · check the scope with maintainers",
    cause: (cause ? "Reporter’s hypothesis — " + cause + " " : "") + start + " Inspect " + location +
      (symbol ? " near " + symbol : "") + ". " + traceHint(a, symbol),
    strategy: (fix ? "Reporter’s proposal — " + fix + " " : "") + "Check " + location + " against the failing test. " +
      investigation + " Change only the branch that produces the wrong result.",
    reproduction: (repro ? "From the report — " + repro + " " : "") +
      "Isolate the smallest example that reaches " + target + ". " + investigation,
    expected: expected || "Look up the documented behavior of " + target + ". If the report is ambiguous, ask the maintainer which value the test should assert.",
    tests, patch, docs, steps, testPaths, scaffold,
  };
}
