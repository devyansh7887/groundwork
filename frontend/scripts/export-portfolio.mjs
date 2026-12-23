// Keep the static release self-contained and fail if live client code enters it.
import { cp, readFile, readdir } from "node:fs/promises";
import path from "node:path";

const out = "portfolio/out";
await cp("public", out, { recursive: true });
const files = await readdir(out, { recursive: true });
if (!files.includes("index.html")) throw new Error("Missing portfolio entry");
for (const file of files) {
  if (!/\.(?:js|json|html|txt)$/.test(file)) continue;
  const text = await readFile(path.join(out, file), "utf8");
  if (/localhost:8000|\/api\/(?:analyze|analysis|qa|draft)|NEXT_PUBLIC_API_URL/.test(text)) {
    throw new Error("Live client in static output: " + file);
  }
}
console.log("Inspected", files.length, "export entries. No workbench endpoints.");
