"use client";

import { BookOpen, ChartNoAxesColumn, FileDiff } from "lucide-react";
import { useSyncExternalStore } from "react";
import { Benchmark } from "@/components/Benchmark";
import { Review } from "@/components/Review";
import { example, recording } from "@/snapshots";
import { hashRoute, navigate, subscribe } from "@/navigation";
import { replay } from "@/benchmark.json";

const home = "#recording/0/code/diff";

export default function Portfolio() {
  const hash = useSyncExternalStore(subscribe, () => location.hash, () => "");
  const parsed = hashRoute(hash);
  const teaching = parsed.id === "example";
  const results = parsed.id === "benchmark";
  const route = teaching || parsed.id === "recording" ? parsed : hashRoute(home);
  const snapshot = teaching ? example.analysis : recording.analysis;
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
            <h1>Find where a GitHub issue needs fixing.</h1>
            <p>{teaching
              ? "Compare a hand-written patch with the source behind a failed file write. No model or tests ran."
              : "Follow a pytest bug from the report to a one-line model edit. Git applied it. The tests never ran."}</p>
            <div className="record-info">
              {!teaching && <span>Analysis {(replay.analysisMs / 1000).toFixed(2)} s · Draft {replay.draftMs} ms</span>}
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
