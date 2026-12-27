// Extract prose only. Never render remote HTML, images or Markdown links.
export function introduction(text: string) {
  const paragraphs: string[] = [];
  let fence = "";
  let paragraph = "";
  for (const line of text.slice(0, 12000).split(/\r?\n/)) {
    const marker = /^\s*(```|~~~)/.exec(line)?.[1];
    if (marker && (!fence || fence === marker)) fence = fence ? "" : marker;
    if (marker || fence || !line.trim() || /^(?:\s{4}|\s*[#>!<|*+-]|https?:|\[!)/.test(line)) {
      if (paragraph.length >= 35) paragraphs.push(paragraph);
      paragraph = "";
      continue;
    }
    paragraph += (paragraph ? " " : "") + line.trim();
  }
  if (paragraph.length >= 35) paragraphs.push(paragraph);
  const prose = paragraphs.map(part => part.replace(/\[([^\]]{1,150})\]\([^)]*\)/g, "$1")
    .replace(/[`*]/g, "")).filter(part => !/https?:|[<>|]/.test(part) && !part.includes("\0") && /\p{L}/u.test(part));
  const summary = prose.find(part => /\b(is|helps|provides|allows|lets|enables)\b/i.test(part)) || prose[0] || "";
  return summary.length > 350 ? summary.slice(0, 350).replace(/\s*\S*$/, "") + "…" : summary;
}

// Reference actual document headings instead of copying build scripts into commands.
export function orientation(readme: string, guide: string, guidePath: string, files: Set<string>) {
  const docs = [[guidePath,guide],["README",readme]];
  const where: string[] = [];
  for (const [name, text] of docs) {
    const headings = [...text.matchAll(/^#{1,5}[ \t]+([\w /()-]{3,64})\r?$/gm)]
      .map(m => m[1].trim())
      .filter(s => /start|develop|setup|install|test|usage|example|contribut|pull request/i.test(s));
    if (headings.length) where.push("In " + name + ", look for " + headings.slice(0,2).map(s => "“" + s + "”").join(" and ") + ".");
  }
  const manifests = ["pyproject.toml","package.json","go.mod","Cargo.toml","package.blood","pom.xml","CMakeLists.txt","build.gradle"].filter(f => files.has(f));
  if (manifests.length) where.push("Check " + manifests.slice(0,3).join(", ") + " for build requirements before installing dependencies.");
  return where.join(" ");
}
