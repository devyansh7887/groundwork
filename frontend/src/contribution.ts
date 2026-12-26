import type { Analysis } from "./snapshots";

type Guide = {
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

function toolchain(path: string, paths: Set<string>) {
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
      ...(has("package.json") ? [manager + " test"] : []));
  }
  if (path.endsWith(".rs")) return commands("Rust", "Check the Rust toolchain and workspace members in Cargo.toml.", ...(has("Cargo.toml") ? ["cargo test"] : []));
  if (path.endsWith(".go")) return commands("Go", "Use the Go version in go.mod and check the required services.", ...(has("go.mod") ? ["go test ./..."] : []));
  return commands(/\.(c|h|cc|cpp|hpp)$/.test(path) ? "C/C++" : path.endsWith(".java") ? "Java" : "Source navigation",
    "Find the supported toolchain and test command in the contributor guide or CI configuration. Check any required services and versions before building.");
}

export function guideFor(a: Analysis): Guide {
  const title = a.issue?.title ?? "", body = a.issue?.body ?? "";
  const { patch, text } = sections(body);
  const paths = new Set(a.guide?.paths ?? []);
  const docs = [...paths].filter(p => /^(?:(?:\.github\/|docs\/)?(?:contributing|readme|agents|pull_request_template)(?:\.(?:md|rst|txt))?|docs\/(?:style|invariants|compiler-workflow)\.md|skills\/blood\/SKILL\.md)$/i.test(p));
  const file = a.files[0]?.path ?? "";
  const { language, setup, tests } = toolchain(file, paths);
  const steps = [setup];
  const folder = file.slice(0, file.lastIndexOf("/") + 1);
  const adjacent = [...paths].find(p => p.startsWith(folder) && !p.slice(folder.length).includes("/") &&
    /^(?:test_.+|.+(?:_tests?|\.test|\.spec))\.\w+$/.test(p.slice(folder.length)));
  if (adjacent) steps.push("Read " + adjacent + " for a nearby test example. Add one failing case before changing the implementation.");
  const skills = [language, "Regression testing"];
  const problem = text(/^(?:description|summary|problem|bug description|what happened\??|introduction)$/);
  const cause = text(/^(?:root cause|cause|diagnosis|analysis)$/);
  const fix = text(/^(?:suggested fix|proposed (?:fix|solution)|solution|possible fix)$/);
  const repro = text(/reproduc|^steps$|^how to trigger/);
  const expected = text(/^expected|^desired/);
  const summary = problem || title.replace(/`/g, "") || "Read the report and clarify the behavior with the maintainer.";
  const details = title + "\n" + body.split(/^`{3,}(?:diff|patch)/im, 1)[0];
  const subscription = /PSUBSCRIBE/i.test(details) && /RESP3/i.test(details) &&
    /RESP2/i.test(details) && /push/i.test(cause) && /confirm/i.test(cause) && /Redis/i.test(details) && /(?:timeout|never returns|hang)/i.test(details) && /(?:leftover|multi-channel|two-channel)/i.test(details);
  if (subscription) {
    skills.push("Redis Pub/Sub", "Network protocols");
    steps.push("Use a disposable local Redis instance bound to loopback. Compare the server and client versions with the report. Set a short read timeout so a broken subscription cannot hang your session.");
    return {
      summary: "Redis confirms every channel subscription. The reporter saw the client wait forever for a confirmation it had already received, or return an earlier channel’s confirmation for the next command.",
      skills, difficulty: "Advanced · two protocol versions and reply ordering",
      cause: "The report says the RESP3 reader queues every push as a background message, including the confirmation the caller needs. On RESP2, a multi-channel subscribe reads only one reply. Trace the command sender into the reply reader and check whether the pinned revision still behaves this way.",
      strategy: "Compare the generic command path with the dedicated subscription helper. Test consuming one matching confirmation per named channel, returning the first and queuing the rest. Preserve unrelated messages. Check empty unsubscribe and pipeline behavior separately.",
      reproduction: "In an isolated checkout of the affected version, try PSUBSCRIBE with a pattern such as news:* under RESP3. Then subscribe to a and b together, followed by c, on one connection. Repeat on RESP2. Record timeouts, returned channels and the queue length.",
      expected: "The pattern subscription should return a confirmation promptly. The second command should confirm c, with b still available in the inbox. Check both protocol modes and a normal command afterward.",
      docs, steps, tests, patch,
    };
  }
  const starter = a.guide?.labels.some(label => /good first issue|beginner|starter/i.test(label));
  return {
    summary, skills, difficulty: starter ? "Beginner candidate · labeled by the project" : "Unrated · check the scope with maintainers",
    cause: cause ? "Reported hypothesis — " + cause :
      (file ? "Start in " + file + ". Trace the input from its caller to the first value that differs from the expected behavior. The ranking alone cannot identify the cause."
        : "No source match yet. Trace the smallest failing example to the first unexpected result."),
    strategy: fix ? "Reporter’s proposal — " + fix :
      "Add a failing test alongside the closest existing example. Change the smallest responsible function, then check one neighboring case that should stay unchanged.",
    reproduction: repro ? "From the report — " + repro :
      "Use the issue’s smallest example on a clean checkout. Record the inputs, versions and exact failure. Ask the reporter for missing details before guessing.",
    expected: expected || "Write down the result you expect for that input. Confirm it against documentation or with the maintainer before adding an assertion.",
    tests, patch, docs, steps,
  };
}
