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
