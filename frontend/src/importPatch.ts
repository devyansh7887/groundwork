import type { Source } from "./snapshots";

// Accept one ordinary unified replacement hunk. Never use a submitted path to
// access a filesystem or silently discard another file or a second hunk.
export function previewPatch(input:string, file:Source) {
  const rows = input.replaceAll("\r\n","\n").split("\n");
  if (rows.at(-1)==="") rows.pop();
  if (rows[0] === "diff --git a/"+file.path+" b/"+file.path) rows.shift();
  if (/^index [a-f0-9]+\.\.[a-f0-9]+(?: 100(?:644|755))?$/.test(rows[0])) rows.shift();
  if (rows.shift()!=="--- a/"+file.path || rows.shift()!=="+++ b/"+file.path)
    throw new Error("Choose the same file as the patch. Only a single existing file is supported.");
  const positions = /^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(?: .*)?$/.exec(rows.shift()??"");
  if (!positions || positions[1]!==positions[3] || !rows.every(line=>/^[ +\-]/.test(line)) ||
    !rows.some(line=>line.startsWith("-")) || !rows.some(line=>line.startsWith("+")) || input.includes("\0"))
    throw new Error("Use one replacement block with original lines and new lines. Review larger patches locally.");
  const start=Number(positions[1])-file.start;
  const original=file.quote.split("\n");
  const before=rows.filter(l=>!l.startsWith("+")).map(l=>l.slice(1));
  const after=rows.filter(l=>!l.startsWith("-")).map(l=>l.slice(1));
  if (before.length!==Number(positions[2]??1) || after.length!==Number(positions[4]??1) ||
      start<0 || before.some((l,i)=>l!==original[start+i]))
    throw new Error("Original lines do not match this pinned excerpt. Check the revision and line numbers.");
  return [...original.slice(0,start),...after,...original.slice(start+before.length)].join("\n");
}
