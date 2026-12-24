"use client";

import { BookOpen, ChartNoAxesColumn, FileDiff } from "lucide-react";
import { useSyncExternalStore } from "react";
import { Benchmark } from "@/components/Benchmark";
import { Review } from "@/components/Review";
import { example, recording } from "@/snapshots";
import { hashRoute, navigate, subscribe } from "@/navigation";
import { xarray } from "@/verified";
import { replay, verifiedReplay, pytest } from "@/benchmark.json";

const home = "#xarray/0/code/diff";

export default function Portfolio() {
  const hash = useSyncExternalStore(subscribe, () => location.hash, () => "");
  const parsed = hashRoute(hash);
  const teaching = parsed.id === "example";
  const results = parsed.id === "benchmark";
  const historical = parsed.id === "recording";
  const verified = !teaching && !historical;
  const route = teaching || historical || parsed.id === "xarray" ? parsed : hashRoute(home);
  const snapshot = teaching ? example.analysis : historical ? recording.analysis : xarray.analysis;
  return <>
    <header className="mast"><div className="bounds">
      <button className="wordmark" onClick={() => navigate(home.slice(1))}>Groundwork</button>
      <nav aria-label="Portfolio">
        <button className="plain" onClick={() => navigate(home.slice(1))} aria-current={!results && !teaching ? "page" : undefined}>
          <FileDiff />Replay
        </button>
        <button className="plain" onClick={() => navigate("benchmark")} aria-current={results ? "page" : undefined}>
          <ChartNoAxesColumn />Benchmark
        </button>
      </nav>
    </div></header>
    <main className="bounds">
      {results ? <Benchmark original={parsed.index === 1} /> : <>
        <section className="intro portfolio-intro">
          <div className="entry">
            <p className="eyebrow">Read-only demo</p>
            <h1>{verified ? "A one-line fix for shared attributes." : "Find where a GitHub issue needs fixing."}</h1>
            <p>{teaching
              ? "Compare a hand-written patch with the source behind a failed file write. No model or tests ran."
              : historical ? "The original pytest replay ended after Git applied the draft. A later VM run passed all " + pytest.total + " selected tests."
              : "The original xarray code failed one regression. The 7B patch fixed it and kept all " + verifiedReplay.preserved + " other selected tests passing in an isolated VM."}</p>
            <div className="record-info">
              {verified && <span>7B · {verifiedReplay.seconds.toFixed(2)} s · {verifiedReplay.total}/{verifiedReplay.total} tests passed</span>}
              {verified && <button className="plain" onClick={() => navigate("recording/0/code/diff")}>View pytest replay</button>}
              {historical && <span>Analysis {(replay.analysisMs / 1000).toFixed(2)} s · Draft {replay.draftMs} ms</span>}
              <button className="plain" onClick={() => navigate(teaching ? home.slice(1) : "example")}>
                <BookOpen />{teaching ? "Open model replay" : "Try the Click example"}
              </button>
            </div>
          </div>
          <div className="drawing" aria-hidden="true" />
        </section>
        <Review key={snapshot.analysis_id} snapshot={snapshot} route={route} />
      </>}
    </main>
  </>;
}
