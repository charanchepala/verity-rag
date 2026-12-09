"use client";

import { ChartNoAxesCombined } from "lucide-react";
import { LoadError, Skeleton, useData } from "@/components/data-state";
import { dateLabel, outcomes, percent, type Benchmark } from "@/lib/api";

export default function Evaluation() {
  const runs = useData<{ items: Benchmark[] }>("/evaluation");
  return <>
    <header className="view-heading"><h1>Evaluation</h1><p>Recorded retrieval and verification benchmark results for your documents.</p></header>
    {runs.loading ? <Skeleton /> : runs.error ? <LoadError error={runs.error} retry={runs.reload} /> : runs.data?.items.length ?
      runs.data.items.map((run) => <section className="panel" key={run.id}>
        <header className="split"><div><h2>{run.document_name}</h2><time dateTime={run.created_at}>{dateLabel(run.created_at)}</time></div>
          <span className="badge">Top {run.top_k} retrieval</span></header>
        <dl className="details-grid evaluation-metrics">
          <div><dt>Precision</dt><dd>{percent(run.retrieval_means.precision)}</dd></div>
          <div><dt>Recall</dt><dd>{percent(run.retrieval_means.recall)}</dd></div>
          <div><dt>Mean reciprocal rank</dt><dd>{run.retrieval_means.reciprocal_rank.toFixed(3)}</dd></div>
          <div><dt>Required evidence</dt><dd>{percent(run.retrieval_means.required_evidence_retrieved)}</dd></div>
          <div><dt>Mean retrieval latency</dt><dd>{Math.round(run.retrieval_means.seconds * 1000)} ms</dd></div>
        </dl>
        <details className="evaluation-details"><summary>Retrieval cases ({run.retrieval.length})</summary>
          <ul className="rows">{run.retrieval.map((item) => <li key={item.question}><span>{item.question}</span>
            <span>Recall {percent(item.recall)} · {item.required_evidence_retrieved ? "Required evidence found" : "Evidence missing"}</span></li>)}</ul>
        </details>
        <h3>Generation and verification</h3>
        {run.generation.length ? <>
          <p>{run.generation.filter((item) => item.passed).length} of {run.generation.length} recorded cases passed{run.generation_complete ? "." : " in this incomplete run."}</p>
          <ul className="rows">{run.generation.map((item) => <li key={item.question}><span>{item.question}</span>
            <span><span className={`badge ${item.status}`}>{outcomes[item.status]}</span> · {item.passed ? "Passed benchmark" : "Missed benchmark"} · {item.seconds.toFixed(2)} s</span></li>)}</ul>
        </> : <p className="muted">This was a retrieval-only run. Generation and verification were not evaluated.</p>}
      </section>) : <section className="panel chat-empty"><ChartNoAxesCombined size={32} aria-hidden />
        <h2>No saved evaluations</h2><p>Benchmark runs appear here after an operator saves results for one of your documents.</p>
      </section>}
  </>;
}
