import { ChevronRight } from "lucide-react";
import type { Repository } from "@/publicAnalysis";

type Issue = Repository["issues"][number];
const languages = {
  Python: /\bpython\b|\.py\b/i,
  JavaScript: /\bjavascript\b|\.[cm]?jsx?\b/i,
  TypeScript: /\btypescript\b|\.[cm]?tsx?\b/i,
  Rust: /\brust\b|\.rs\b/i,
  Go: /\bgolang\b|\.go\b|\bGo (?:test|build|module|runtime)\b/,
  "C / C++": /\bC\+\+|\.(?:cpp|cc|h|c)\b|\bC (?:code|compiler|library)\b/,
  Java: /\bjava\b/i,
  Blood: /\.blood\b|\bblood (?:test|build|run)\b/i,
};
const kinds = {
  "Bug fixes": /\b(?:bug|fails?|failure|crash(?:es)?|broken|incorrect|regression|wrong|error)\b/i,
  Documentation: /\b(?:docs?|documentation|readme|typos?|tutorial|spelling)\b/i,
  Tests: /\b(?:tests?|testing|coverage|fixture|flaky)\b/i,
};
const options = {
  level: ["First contribution", "Some experience", "Ready for a challenge"],
  language: Object.keys(languages),
  time: ["A short session", "A few sessions"],
  kind: Object.keys(kinds),
};
const labels = { level: "Experience", language: "Preferred language", time: "Time available", kind: "Contribution type" };
export type Preferences = Record<keyof typeof options, string>;
export const defaults: Preferences = { level: "", language: "", time: "", kind: "" };

export function IssueFit({ value, update }: { value: Preferences; update: (choice: Preferences) => void }) {
  return <details className="issue-fit">
    <summary><ChevronRight />Find issues that fit my skills</summary>
    <p>Optional. Reorder loaded issues using labels, titles and report clues. Check the discussion for existing work. Time preferences only change the order. For a short session, look for a small edit. With a few sessions, try a reproducible bug.</p>
    <div>
      {(Object.keys(options) as (keyof Preferences)[]).map(key => <label key={key}>{labels[key]}
        <select aria-label={labels[key]} value={value[key]} onChange={event => update({ ...value, [key]: event.target.value })}>
          <option value="">Any</option>
          {options[key].map(item => <option key={item}>{item}</option>)}
        </select>
      </label>)}
    </div>
    <button className="plain" onClick={() => update(defaults)}>Reset preferences</button>
  </details>;
}

const tags = (issue: Issue) => (issue.labels ?? []).map(label => typeof label === "string" ? label : label.name);
export const starter = (issue: Issue) => tags(issue).some(tag => /^good[ _-]+first[ _-]+issue$/i.test(tag));

// Use ordered categories only. No probability of success or time-to-fix is inferred.
export function fit(issue: Issue, choice: Preferences) {
  const labels = tags(issue);
  const title = [issue.title, ...labels].join(" ");
  const text = title + " " + (issue.body ?? "").slice(0,3000);
  const assigned = !!issue.assignees?.length;
  const beginner = starter(issue);
  const challenge = /\b(?:advanced|expert|hard|complex|concurrency|deadlock|race condition|memory leak|compiler|protocol|security|migration|architecture|breaking change)\b/i.exec(title);
  const blocked = labels.some(tag => /\b(?:blocked|duplicate|in progress|wontfix|won't fix)\b/i.test(tag));
  const short = /\b(?:typo|spelling|trivial|quick fix|small change)\b/i.test(title);
  const repro = /\b(?:steps to reproduce|minimal (?:example|repro)|reproduction)\b/i.test(text);
  const reasons: string[] = [];
  const warnings: string[] = [];
  const wantsChallenge = choice.level === "Ready for a challenge";
  if (assigned) warnings.push("Assigned. Ask before starting");
  if (blocked) warnings.push("Check status with the maintainer");
  if (challenge) warnings.push("Potentially advanced · " + challenge[0]);
  if (beginner) reasons.push("Good first issue");
  const languageHint = !!choice.language && (languages[choice.language as keyof typeof languages].test(text) || labels.includes(choice.language));
  const kindHint = !!choice.kind && kinds[choice.kind as keyof typeof kinds].test(title);
  if (choice.language) {
    if (languageHint)
      reasons.push(choice.language + " mentioned");
    else warnings.push("No clear " + choice.language + " signal");
  }
  if (choice.kind) {
    if (kindHint) reasons.push(choice.kind + " clue");
    else warnings.push("Type unclear for " + choice.kind.toLowerCase());
  }
  if (choice.time === "A short session" && short) reasons.push("Small edit suggested");
  if (repro && (choice.level || choice.time)) reasons.push("Reproduction mentioned");
  if (choice.level === "First contribution" && !beginner && !short) warnings.push("Beginner fit uncertain");
  const complex = !!challenge && (!wantsChallenge || choice.time === "A short session");
  const scope = choice.time === "A short session" ? short :
    wantsChallenge ? !!challenge : choice.level === "First contribution" ? beginner :
    choice.time || choice.level ? repro : false;
  return { issue, reasons, warnings, order: [assigned || blocked, complex, !!choice.kind && !kindHint, !!choice.language && !languageHint, !scope, !beginner, !repro] };
}

export function order(a: ReturnType<typeof fit>, b: ReturnType<typeof fit>) {
  for (let i = 0; i < a.order.length; i++) {
    if (a.order[i] !== b.order[i]) return a.order[i] ? 1 : -1;
  }
  return 0;
}
