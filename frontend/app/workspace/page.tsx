"use client";

import Link from "next/link";
import { ArrowUpRight, Files, MessagesSquare, ShieldCheck } from "lucide-react";
import { dateLabel, outcomes, type Dashboard, type Documents } from "@/lib/api";
import { LoadError, Skeleton, useData } from "@/components/data-state";

export default function Overview() {
  const stats = useData<Dashboard>("/dashboard");
  const docs = useData<Documents>("/documents?limit=5");
  return <>
    <header className="view-heading split"><div><h1>Workspace overview</h1>
      <p>Your documents, recent conversations, and verification outcomes.</p></div>
      <Link className="button primary" href="/workspace/documents">Manage documents <ArrowUpRight size={16} aria-hidden /></Link>
    </header>
    {stats.loading ? <Skeleton /> : stats.error ? <LoadError error={stats.error} retry={stats.reload} /> : stats.data && <>
      <section className="stat-grid" aria-label="Workspace totals">
        <article className="panel stat"><Files aria-hidden /><p>Documents</p><strong>{stats.data.document_count}</strong></article>
        <article className="panel stat"><MessagesSquare aria-hidden /><p>Conversations</p><strong>{stats.data.conversation_count}</strong></article>
        <article className="panel stat"><ShieldCheck aria-hidden /><p>Verified answers</p><strong>{stats.data.outcomes.verified ?? 0}</strong></article>
      </section>
      <div className="dashboard-grid">
        <section className="panel"><h2>Recent conversations</h2>
          {stats.data.recent_conversations.length ? <ul className="rows">
            {stats.data.recent_conversations.map((session) => <li key={session.id}>
              <Link href={`/workspace/chat?session=${session.id}`}>{session.title}</Link>
              <time dateTime={session.updated_at}>{dateLabel(session.updated_at)}</time>
            </li>)}
          </ul> : <p className="muted">Start a conversation from an indexed PDF.</p>}
        </section>
        <section className="panel"><h2>Verification outcomes</h2>
          <dl className="rows metrics">{(Object.keys(outcomes) as (keyof typeof outcomes)[]).map((key) =>
            <div key={key}><dt>{outcomes[key]}</dt><dd>{stats.data?.outcomes[key] ?? 0}</dd></div>)}
          </dl>
        </section>
      </div>
    </>}
    <section className="panel"><h2>Recent documents</h2>
      {docs.loading ? <Skeleton /> : docs.error ? <LoadError error={docs.error} retry={docs.reload} /> : docs.data?.items.length ?
        <ul className="rows">{docs.data.items.map((doc) => <li key={doc.document_id}><span>{doc.filename}</span>
          <span className="badge">{doc.status}</span></li>)}</ul> : <p className="muted">Upload your first text-based PDF.</p>}
    </section>
  </>;
}
