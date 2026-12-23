export function subscribe(onChange: () => void) {
  window.addEventListener("hashchange", onChange);
  return () => window.removeEventListener("hashchange", onChange);
}

export function hashRoute(hash: string) {
  const [id, index, pane, view] = hash.slice(1).split("/");
  return {
    id: /^[\w-]{1,128}$/.test(id) ? id : "",
    index: /^\d{1,5}$/.test(index) ? Number(index) : 0,
    pane: pane === "issue" || pane === "checks" ? pane : "code",
    view: view === "diff" ? "diff" : "source",
  } as const;
}

export type Route = ReturnType<typeof hashRoute>;

export function navigate(id: string, position?: Partial<Route>) {
  const hash = position ? [id, position.index || 0, position.pane || "code", position.view || "source"].join("/") : id;
  if (location.hash !== "#" + hash) location.hash = hash;
  if (!position) window.scrollTo(0, 0);
}
