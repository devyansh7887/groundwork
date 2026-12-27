import { useEffect, useState, useSyncExternalStore } from "react";
import { z } from "zod";
import { analysis, id, type Analysis } from "@/snapshots";
import { parseProof, type Proof } from "@/proof";
import "./workspace.css";

export const stages = ["Understand", "Set up", "Reproduce", "Make a fix", "Test", "Submit"];
const prefix = "groundwork.v3.";
const files = z.record(z.string(), z.string());
const saved = z.object({
  data: analysis, updated: z.number(), stage: z.number().int().min(0).max(5), login: z.string(),
  notes: z.string(), change: z.string(), pr: z.string(), edits: z.object({title:z.string().optional(),body:z.string().optional()}),
  patches: files, history: z.array(files).max(3), before: z.unknown().optional(), after: z.unknown().optional(), testFile:z.string(), starter: z.string(),
});
type Work = Omit<z.infer<typeof saved>,"updated"|"before"|"after"> & {before?:Proof; after?:Proof};

export function restore(key: string) {
  try {
    if (!id.safeParse(key).success) return;
    const value = saved.parse(JSON.parse(localStorage.getItem(prefix + key) ?? "null"));
    const {data} = value;
    if (data.analysis_id !== key || !data.guide || !data.issue || !data.files.length) return;
    const before = value.before ? parseProof(value.before,data,"before") : undefined;
    const after = value.after ? parseProof(value.after,data,"after",before) : undefined;
    return {...value,before:before || undefined,after:after || undefined};
  } catch { return; }
}

function subscribe(fn: () => void) {
  window.addEventListener("storage", fn);
  window.addEventListener("workspaces", fn);
  return () => { window.removeEventListener("storage",fn); window.removeEventListener("workspaces",fn); };
}
function keys() {
  try { return Object.keys(localStorage).filter(k=>k.startsWith(prefix)).sort().join(","); }
  catch { return ""; }
}
export function Library({resume}: {resume:(data:Analysis)=>void}) {
  const list = useSyncExternalStore(subscribe, keys, () => "");
  if (!list) return null;
  const items = list.split(",").map(k=>restore(k.slice(prefix.length))).filter(v=>!!v).sort((a,b)=>b.updated-a.updated);
  return <section className="library" aria-label="My contributions">
    <h2>My contributions</h2>
    <p>Saved on this device. Resume the pinned revision or start a fresh analysis to check for changes.</p>
    {items.map(({data,stage,updated})=><div key={data.analysis_id}>
      <div><strong>{data.repo_url.slice(19)} #{data.issue!.number}</strong> · {stages[stage]} · {new Date(updated).toLocaleDateString()}
        <p>{data.issue!.title}</p></div>
      <button onClick={()=>resume(data)}>Resume</button>
      <button className="plain" onClick={()=>{
        if (window.confirm("Remove this saved contribution and its local edits from this browser?")) {
          localStorage.removeItem(prefix+data.analysis_id);
          window.dispatchEvent(new Event("workspaces"));
        }
      }}>Remove</button>
    </div>)}
    {!items.length && <p>Could not read the saved data. Start a fresh analysis.</p>}
  </section>;
}

export function Save({work, resumed}: {work:Work; resumed:boolean}) {
  const [enabled,enable] = useState(resumed);
  const [error,alert] = useState("");
  const json = JSON.stringify(work);
  useEffect(()=>{
    if (!enabled) return;
    try {
      localStorage.setItem(prefix+work.data.analysis_id, JSON.stringify({...JSON.parse(json),updated:Date.now()}));
      window.dispatchEvent(new Event("workspaces"));
    } catch {
      queueMicrotask(()=>{enable(false);alert("Storage unavailable or full. Download your work before leaving.");});
    }
  },[enabled,json,work.data.analysis_id]);
  return <section className="save-work">
    <p>Save drafts, notes, excerpts and test reports on this browser. Use a personal device and keep secrets out of commands.</p>
    {enabled ? <p role="status" className="success">Autosave on · Resume from My contributions</p> :
      <button onClick={()=>{alert("");enable(true);}}>Save on this device</button>}
    {error && <p role="alert">{error}</p>}
    <a download={"workspace-"+work.data.issue!.number+".json"} href={"data:application/json;charset=utf-8,"+encodeURIComponent(json)}>Export snapshot</a>
  </section>;
}
