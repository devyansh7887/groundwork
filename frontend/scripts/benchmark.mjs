// Publish only aggregate measurements and public GitHub references. Never copy
// prompts, evaluator diffs, credentials or executable repository data into the site.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";

const read = file => JSON.parse(readFileSync(file, "utf8"));
const data = file => read("../docs/benchmark/" + file);
const digest = value => createHash("sha256").update(value).digest("hex");
const manifest = data("manifest.json");
const tasks = manifest.tasks.filter(task => task.split === "locked");
const retrieval = data("locked.report.json");
const audit = data("locked.audit.json").summary;
const runs = data("release-locked.report.json");
const git = data("release-locked.git.json");
const live = read("../docs/live-model.json");
const replay = read("src/recording.json");
const rows = readFileSync("../docs/benchmark/locked.jsonl", "utf8").trim().split("\n").map(line => JSON.parse(line));
assert.equal(digest(replay.draft.diff), live.patch_sha256);
assert.equal(replay.model, live.model);
assert.equal(replay.tokens, live.tokens);
assert.equal(replay.analysis.sha, live.request.revision);
assert.deepEqual(replay.draft.checks, live.checks);
assert.deepEqual(replay.analysis.files.map(file => file.path), live.top3);
assert.ok(git.checks.some(item => item.patch === live.patch_sha256 && item.applies && item.accepted_line));

const arms = Object.entries({ baseline: "Keyword", no_graph: "Lexical", groundwork: "Graph" }).map(([key, name]) => {
  const rank = retrieval.arms[key];
  const check = git.summary[key];
  const model = runs.arms[key];
  const excerpts = audit[key];
  const sample = rows.filter(row => row.arm === key);
  assert.equal(rank.assigned, tasks.length);
  assert.equal(sample.length, tasks.length);
  assert.equal(model.assigned, tasks.length);
  assert.equal(check.assigned, tasks.length);
  assert.equal(rank.hit.yes, sample.filter(row => row.hit).length);
  assert.equal(model.solved.unknown, check.applied_assignments);
  return {
    key, name, hits: rank.hit.yes, sampled: rank.sampled_target.yes,
    quotes: excerpts.quote_labels.supported, visible: excerpts.changed_lines_visible,
    changed: excerpts.changed_lines, rankP50: rank.seconds[50], rankP95: rank.seconds[95],
    apply: check.applied_assignments, line: check.applied_on_accepted_line,
    confirmed: model.solved.yes, unknown: model.solved.unknown,
    p50: model.seconds[50], p95: model.seconds[95], tokens: model.tokens.total, usd: model.usd.total,
  };
});
const cases = tasks.map(task => {
  const entries = arms.map(({ key }) => {
    const matches = rows.filter(row => row.case === task.case && row.arm === key);
    assert.equal(matches.length, 1);
    const [row] = matches;
    assert.equal(row.sha, task.sha);
    assert.equal(row.status, "retrieved");
    assert.equal(typeof row.hit, "boolean");
    return { hit: row.hit, files: row.top3, sampled: row.sampled_target, sample: row.sample };
  });
  assert.equal(new Set(entries.map(row => row.sample)).size, 1);
  assert.match(task.issue, /^https:\/\/github\.com\/[\w.-]+\/[\w.-]+\/issues\/\d+$/);
  assert.match(task.pull, /^https:\/\/github\.com\/[\w.-]+\/[\w.-]+\/pull\/\d+$/);
  return {
    issue: task.issue, pull: task.pull, revision: task.sha,
    sampled: entries[0].sampled,
    results: entries.map(({ hit, files }) => ({ hit, files })),
  };
});
// Held-out ranking uses a separate issue set and a separate scoring protocol.
const fresh = read("../docs/phase2/heldout.json").tasks;
const comparison = read("../docs/phase2/retrieval-heldout.report.json");
const raw = readFileSync("../docs/phase2/retrieval-heldout.jsonl", "utf8");
assert.equal(digest(raw), comparison.rows_sha256);
const ranked = raw.trim().split("\n").map(line => JSON.parse(line));
const methods = Object.entries(comparison.arms).map(([key, arm]) => {
  const subset = ranked.filter(row => row.arm === key);
  assert.equal(subset.length, fresh.length);
  assert.equal(arm.status.complete, fresh.length);
  assert.ok(subset.every(r => r.status === "complete" && r.config === comparison.config));
  for (const metric of ["hit1", "hit3", "hit5", "line_hit", "function_hit", "sampled"]) {
    assert.equal(arm[metric].hits, subset.filter(row => row[metric]).length);
    assert.equal(arm[metric].n, subset.filter(row => row[metric] !== null).length);
  }
  for (const field of ["function_matches", "changed_functions", "lines_visible", "reference_lines"]) {
    assert.equal(arm[field], subset.reduce((sum, row) => sum + row[field], 0));
  }
  const name = key.replace("resample_", "").replace(/^./, letter => letter.toUpperCase());
  return {
    key, name, improved: key.startsWith("resample") || key === "hybrid",
    first: arm.hit1.hits, hits: arm.hit3.hits, fifth: arm.hit5.hits, sampled: arm.sampled.hits,
    fn: arm.function_hit.hits, functions: arm.function_hit.n, line: arm.line_hit.hits, eligible: arm.line_hit.n,
    matched: arm.function_matches, changedFunctions: arm.changed_functions,
    visible: arm.lines_visible, changed: arm.reference_lines, quotes: arm.exact_quotes, observed: arm.observed,
    median: Math.round(arm.seconds[50] * 1000), p95: Math.round(arm.seconds[95] * 1000),
  };
});
const featured = ["keyword", "lexical", "hybrid"];
const heldout = {
  count: fresh.length, repos: new Set(fresh.map(task => task.repo)).size,
  methods, pair: comparison.paired["hybrid-lexical"].hit3,
  cases: fresh.map(task => {
    assert.ok(!manifest.tasks.some(old => old.case === task.case || old.issue === task.issue));
    assert.match(task.issue, /^https:\/\/github\.com\/[\w.-]+\/[\w.-]+\/issues\/\d+$/);
    assert.match(task.pull, /^https:\/\/github\.com\/[\w.-]+\/[\w.-]+\/pull\/\d+$/);
    const entries = featured.map(key => {
      const matches = ranked.filter(row => row.case === task.case && row.arm === key);
      assert.equal(matches.length, 1);
      assert.equal(matches[0].sha, task.sha);
      return matches[0];
    });
    return {
      issue: task.issue, pull: task.pull, revision: task.sha, sampled: entries[2].sampled,
      results: entries.map(row => ({
        hit: row.hit3, files: row.locations.slice(0, 3).map(location => location[0]),
      })),
    };
  }),
};
// Only attach a test verdict when the exact draft digest and all controls agree.
function verified(record, sha) {
  const candidate = record.candidates[sha];
  assert.equal(candidate.outcome, "verified");
  assert.equal(record.fail, 1);
  const total = record.pass + record.fail;
  for (const [index, result] of [record.before, record.accepted, candidate.after].entries()) {
    assert.equal(result.state, "complete");
    assert.equal(result.exit, index === 0 ? 1 : 0);
    assert.equal(result.vector, (index === 0 ? "F" : "P") + "P".repeat(record.pass));
    assert.deepEqual(result.flags, []);
    assert.deepEqual(result.missing_sha256, []);
  }
  return { preserved: record.pass, total };
}
const pytest = verified(read("../docs/phase2/runtime-pytest.json").cases["pytest-dev__pytest-6202"], live.patch_sha256);
const reviewed = read("../docs/phase2/runtime-reviewed.json");
const run = reviewed.cases;
const firstBatch = model => readFileSync("../docs/phase2/models/solver-" + model + "-hybrid.jsonl", "utf8");
assert.equal(reviewed.fresh, digest(firstBatch("7b")));
const paired = read("../docs/phase2/models/results.json");
const xarray = read("src/xarray.json");
// Reproduce both pins offline with python -IB scripts/check_xarray.py and shasum.
assert.equal(digest(JSON.stringify(xarray.files)), "2f43fd188f1b72d375b74449e9fd4db8857ed6a13fb7b9da3f7780687ac6bd43");
assert.equal(digest(readFileSync("public/xarray-license.txt")), "73ba74dfaa520b49a401b5d21459a8523a146f3b7518a833eea5efa85130bf68");
const models = ["1.5b", "7b"].map(model => {
  const sample = firstBatch(model)
    .trim().split("\n").map(line => JSON.parse(line));
  assert.deepEqual(sample.map(r => r.case), fresh.slice(0, 5).map(t => t.case));
  assert.ok(sample.every((r, i) => r.sha === fresh[i].sha && r.model === model && r.arm === "hybrid"));
  const stats = paired[model];
  const applicable = sample.filter(r => r.attempts.at(-1).git_check);
  assert.equal(stats.final_apply, applicable.length);
  assert.equal(stats.cases, sample.length);
  assert.equal(stats.tokens, sample.reduce((sum, r) => sum + r.tokens, 0));
  assert.equal(stats.median_s, sample.map(r => r.seconds).sort((a, b) => a - b)[2]);
  const outcomes = applicable.map(r => run[r.case].candidates[r.attempts.at(-1).patch].outcome);
  assert.deepEqual(outcomes, model === "7b" ? ["verified", "unavailable"] : []);
  return { model: model.toUpperCase(), applied: applicable.length, count: sample.length,
    tokens: stats.tokens, median: stats.median_s, verified: outcomes.filter(o => o === "verified").length };
});
const runtime = read("../docs/phase2/runtime-continuation.json");
const combined = read("../docs/phase2/continuation/results.json");
const rechecks = read("../docs/phase2/continuation/rechecked.json");
const failures = [];
const repairs = [];
function checkCandidate(row, task) {
  const patch = row.attempts.at(-1).patch;
  const checked = rechecks.filter(r => r.case === task.case && r.model === row.model && r.patch === patch);
  assert.equal(checked.length, 1);
  assert.equal(checked[0].applies, true);
  const record = runtime.cases[task.case];
  assert.equal(record.tree, task.tree_sha256);
  assert.equal(record.fail, task.fail_to_pass);
  assert.equal(record.pass, task.pass_to_pass);
  const { before, accepted, pass, fail } = record;
  const { assignments, after, outcome } = record.candidates[patch];
  assert.ok(assignments.some(([arm, index]) => arm === row.model + "-hybrid" && index === row.attempts.length - 1));
  if (["unavailable", "preflight_failed"].includes(outcome)) return "unknown";
  for (const result of [before, accepted, after]) {
    assert.equal(result.state, "complete");
    assert.deepEqual(result.flags, []);
    assert.deepEqual(result.missing_sha256, []);
    assert.equal(result.exit, result.vector.includes("F") ? 1 : 0);
  }
  assert.ok(fail > 0 && pass > 0);
  assert.equal(before.vector, "F".repeat(fail) + "P".repeat(pass));
  assert.equal(accepted.vector, "P".repeat(fail + pass));
  assert.equal(after.vector.length, fail + pass);
  assert.match(after.vector, /^[PF]+$/);
  const missed = after.vector.slice(0, fail).split("F").length - 1;
  const preserved = after.vector.slice(fail).split("P").length - 1;
  assert.equal(outcome, missed ? "regression_failed" : preserved < pass ? "preservation_failed" : "verified");
  if (outcome === "verified") repairs.push({ model: row.model.toUpperCase(), issue: task.issue, total: fail + pass, pass });
  if (missed) failures.push({ model: row.model.toUpperCase(), issue: task.issue, file: checked[0].path,
    fail, missed, pass, preserved });
  return outcome;
}
const totals = models.map(first => {
  const model = first.model.toLowerCase();
  const filename = "solver-" + model + "-hybrid.jsonl";
  const continuation = readFileSync("../docs/phase2/continuation/data/" + filename, "utf8");
  for (const batch of runtime.batches) assert.equal(digest(continuation), batch.continuation[filename]);
  const rows = [firstBatch(model), continuation].flatMap(raw => raw.trim().split("\n").map(line => JSON.parse(line)));
  assert.deepEqual(rows.map(r => r.case), fresh.map(t => t.case));
  const stats = combined[model];
  assert.equal(stats.cases, rows.length);
  assert.equal(stats.tokens, rows.reduce((sum, r) => sum + r.tokens, 0));
  assert.equal(stats.edit_cases, rows.filter(r => r.attempts.some(a => a.action === "edit")).length);
  const times = rows.map(r => r.seconds).sort((a,b) => a-b);
  assert.equal(stats.median_s, (times[14] + times[15]) / 2);
  const outcomes = [];
  for (const [i, row] of rows.entries()) {
    assert.equal(row.model, model);
    assert.equal(row.arm, "hybrid");
    assert.equal(row.sha, fresh[i].sha);
    assert.equal(row.statement, fresh[i].solver_sha256);
    if (i >= first.count && row.attempts.at(-1)?.git_check) outcomes.push(checkCandidate(row, fresh[i]));
  }
  assert.equal(stats.final_apply, first.applied + outcomes.length);
  const verified = first.verified + outcomes.filter(o => o === "verified").length;
  const unknown = first.applied - first.verified + outcomes.filter(o => o === "unknown").length;
  return { model: first.model, count: stats.cases, edited: stats.edit_cases, applied: stats.final_apply,
    verified, unknown, failed: stats.final_apply - verified - unknown, tokens: stats.tokens,
    median: stats.median_s, rss: stats.server_rss_sample_max_mib, usd: stats.usd };
});
assert.equal(rechecks.length, totals.reduce((n,m,i) => n + m.applied - models[i].applied, 0));
const failedReplay = failures.find(f => f.model === "7B") ?? failures[0];
assert.ok(failedReplay);
const task = fresh.find(t => t.case === "pydata__xarray-4629");
const solver = firstBatch("7b")
  .trim().split("\n").map(line => JSON.parse(line)).find(r => r.case === task.case);
const [attempt] = solver.attempts;
assert.equal(solver.attempts.length, 1);
assert.equal(solver.statement, task.solver_sha256);
assert.equal(run[task.case].tree, task.tree_sha256);
assert.equal(attempt.patch, digest(xarray.diff));
assert.equal(attempt.git_check, true);
const rankedCase = ranked.find(r => r.case === task.case && r.arm === "hybrid");
assert.equal(solver.sample, rankedCase.sample);
assert.deepEqual(xarray.files.map(f => [f.path, f.start, f.end]), rankedCase.locations.slice(0, 3));
assert.ok(xarray.files.every(file => file.sha === task.sha));
const [anchor] = attempt.ranges;
const [excerpt] = xarray.files;
assert.equal(anchor.path, excerpt.path);
assert.equal(anchor.sha, task.sha);
const quote = excerpt.quote.split("\n").slice(anchor.start - excerpt.start, anchor.end - excerpt.start + 1).join("\n");
assert.equal(digest(quote), anchor.digest);
const verifiedReplay = {
  ...verified(run[task.case], attempt.patch), sha: task.sha, issue: task.issue, patch: attempt.patch,
  tokens: solver.tokens, modelSeconds: attempt.model_s, seconds: solver.seconds,
  citation: { path: anchor.path, sha: task.sha, start: anchor.start, end: anchor.end, quote },
};
const report = {
  verifiedReplay, models, totals, repairs, failedReplay, pytest,
  heldout,
  retrieval: {
    count: tasks.length, repos: new Set(tasks.map(task => task.repo)).size, limit: manifest.ranking_limit,
    method: retrieval.bootstrap, graphVsLexical: retrieval.paired.groundwork_minus_no_graph.hit,
  },
  replay: { analysisMs: live.analysis_ms, draftMs: live.draft_ms, model: live.model, sha256: live.patch_sha256 },
  arms, cases,
};
const target = "src/benchmark.json";
const encoded = JSON.stringify(report, null, 2) + "\n";
if (process.argv.includes("--write")) writeFileSync(target, encoded);
assert.ok(readFileSync(target, "utf8") === encoded, "Stale portfolio data. Run npm run evidence:refresh and inspect the diff.");
console.log("Checked", rows.length, "rankings,", git.checks.length, "applying drafts, the live replay and", ranked.length, "held-out rankings. Checked 60 model assignments, 14 additional drafts and xarray and pytest controls.");
