import { useState } from "react";
import { Download } from "lucide-react";
import type { Analysis, Source } from "@/snapshots";
import "./patch.css";

function editable(file: Source) {
  return file.status === "observed" && file.endsFile !== undefined &&
    /^[\w./-]+$/.test(file.path) && !/(^|\/)\.git(\/|$)/i.test(file.path) &&
    !file.quote.includes("\r") && !file.quote.startsWith("\uFEFF");
}

// Context includes every unchanged line around the edit in this pinned excerpt.
// A partial excerpt ends at a line boundary, even if its quote omits the LF.
function hunk(file: Source, value: string) {
  const split = (text: string) => {
    if (file.following !== undefined) text += "\n" + file.following;
    if (file.endsFile && !text) return [];
    const lines = text.split("\n");
    if (file.endsFile && lines.at(-1) === "") lines.pop();
    else if (file.endsFile) lines[lines.length - 1] += "\n\\ No newline at end of file";
    return lines;
  };
  const a = split(file.quote), b = split(value);
  let start = 0, end = 0;
  while (start < Math.min(a.length,b.length) && a[start] === b[start]) start++;
  while (end < Math.min(a.length,b.length) - start && a.at(-1-end) === b.at(-1-end)) end++;
  return [
    "--- a/" + file.path, "+++ b/" + file.path,
    "@@ -" + file.start + "," + a.length + " +" + (b.length ? file.start : file.start - 1) + "," + b.length + " @@",
    ...a.slice(0,start).map(line => " " + line),
    ...a.slice(start,a.length-end).map(line => "-" + line),
    ...b.slice(start,b.length-end).map(line => "+" + line),
    ...a.slice(a.length-end).map(line => " " + line),
  ].join("\n") + "\n";
}

export function PatchEditor({ data }: { data: Analysis }) {
  const files = data.files.filter(editable);
  const [index, select] = useState(0);
  const [edits, setEdits] = useState<Record<string,string>>({});
  const file = files[index];
  if (!file) return <p>Edit the files locally to preserve their paths and line endings.</p>;
  const changed = files.filter(f => Object.hasOwn(edits,f.path) && edits[f.path] !== f.quote);
  const patch = changed.map(f => hunk(f,edits[f.path])).join("");
  return <section className="patch-editor" aria-label="Patch editor">
    <h3>Try your fix here</h3>
    <p>Edit a few lines from the pinned commit. Download the patch before leaving this analysis. You can also work in your own editor.</p>
    <label>Choose a source file
      <select value={index} onChange={e => select(Number(e.target.value))}>
        {files.map((f,i) => <option key={f.path} value={i}>{f.path} · L{f.start}–{f.end}</option>)}
      </select>
    </label>
    <label>Edit source excerpt
      <textarea rows={Math.min(13, Math.max(5,file.end-file.start+2))} spellCheck={false} autoCapitalize="off"
        autoCorrect="off" wrap="off" maxLength={120000} value={Object.hasOwn(edits,file.path) ? edits[file.path] : file.quote}
        onChange={e => setEdits({...edits,[file.path]:e.target.value})} />
    </label>
    <div role="status">{changed.length ? changed.length + " file(s) changed · Untested" : "No edits yet"}</div>
    {patch && <>
      <pre tabIndex={0} aria-label="Patch preview">{patch}</pre>
      <a href={"data:text/plain;charset=utf-8," + encodeURIComponent(patch.toWellFormed())} download="groundwork.patch"><Download />Download my patch</a>
      <p>Put groundwork.patch one folder above the checkout. From the project root, check that it fits, apply it and inspect the changes. Stop if Git reports an error.</p>
      <pre tabIndex={0}>{"git apply --check ../groundwork.patch && git apply ../groundwork.patch\ngit diff"}</pre>
    </>}
  </section>;
}
