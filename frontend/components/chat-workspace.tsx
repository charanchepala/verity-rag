"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Copy, FileText, MessageSquarePlus, Pencil, Send, Trash2 } from "lucide-react";
import ReactMarkdown from "react-markdown";
import {
  api, messageOf, outcomes, percent,
  type DocumentRecord, type Documents, type Message, type Page, type Session,
} from "@/lib/api";
import { LoadError, Skeleton, useData } from "@/components/data-state";
import Confirmation from "@/components/confirmation";

const sessionPath = "/chat/sessions";
const pageSize = 20;

function MessageCard({ message }: { message: Message }) {
  const [copyStatus, setCopyStatus] = useState("");
  const metadata = message.rag_metadata;
  const sources = metadata?.sources ?? [];
  const content = message.content.replace(/\[(S[1-9][0-9]*)\]/g, (token, source: string) => (
    sources.some((item) => item.source_id === source) ? `${token}(#${message.id}-${source})` : token
  ));
  return <article className={`message ${message.role}`}>
    <header className="row-actions">
      <strong>{message.role === "user" ? "You" : "VerityRAG"}</strong>
      {metadata && <span className={`badge ${metadata.status}`}>{outcomes[metadata.status]}</span>}
      {message.role === "assistant" && <button className="icon-button" title="Copy response" aria-label="Copy response"
        onClick={async () => {
          try { await navigator.clipboard.writeText(message.content); setCopyStatus("Copied"); }
          catch { setCopyStatus("Clipboard unavailable"); }
        }}><Copy size={17} aria-hidden /></button>}
      <span className="muted" role="status">{copyStatus}</span>
    </header>
    <div className="markdown">{message.role === "user" ? <p>{message.content}</p> :
      <ReactMarkdown skipHtml components={{
        a: ({ href, children }) => {
          const citation = sources.find((source) => href === `#${message.id}-${source.source_id}`);
          return citation ? <a className="citation" href={href} onClick={() => {
            const details = document.getElementById(`${message.id}-${citation.source_id}`);
            if (details instanceof HTMLDetailsElement) details.open = true;
          }}>{children}</a> : <span>{children}</span>;
        },
        img: () => null,
      }}>{content}</ReactMarkdown>}</div>
    {sources.length > 0 && <section className="source-list" aria-label="Cited evidence">
      {sources.map((source) => <details className="source-card" key={source.source_id} id={`${message.id}-${source.source_id}`}>
        <summary>{source.source_id} · {source.page_end && source.page_end !== source.page_number
          ? `Pages ${source.page_number}–${source.page_end}` : `Page ${source.page_number}`}</summary>
        <blockquote>{source.content}</blockquote>
      </details>)}
    </section>}
    {metadata && <details className="verification-details">
      <summary>Retrieval and verification details</summary>
      <dl className="details-grid">
        <div><dt>Grounding coverage</dt><dd>{metadata.verification.grounding_coverage === null ? "Unavailable" : percent(metadata.verification.grounding_coverage)}</dd></div>
        <div><dt>Decision</dt><dd>{metadata.verification.decision}</dd></div>
        <div><dt>Execution</dt><dd>{metadata.verification.execution_status}</dd></div>
        <div><dt>Retrieval</dt><dd>{metadata.retrieval.method} · {metadata.retrieval.retrieved_chunk_count}/{metadata.retrieval.requested_top_k} chunks</dd></div>
        <div><dt>Total latency</dt><dd>{metadata.latency.total_seconds.toFixed(2)} s</dd></div>
        <div><dt>Verification latency</dt><dd>{metadata.latency.verification_seconds.toFixed(2)} s</dd></div>
        {metadata.model && <div><dt>Model</dt><dd>{metadata.model}</dd></div>}
        {metadata.verification.reasons.length > 0 && <div><dt>Reasons</dt><dd>{metadata.verification.reasons.join(", ").replaceAll("_", " ")}</dd></div>}
      </dl>
    </details>}
  </article>;
}

function Conversation({ id, onChange }: { id: string; onChange: () => void }) {
  const router = useRouter();
  const session = useData<Session>(`${sessionPath}/${id}`);
  const [offset, setOffset] = useState(0);
  const history = useData<Page<Message>>(`${sessionPath}/${id}/messages?limit=${pageSize}&offset=${offset}`);
  const [question, setQuestion] = useState("");
  const [pending, setPending] = useState("");
  const [error, setError] = useState("");
  const [renaming, setRenaming] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const document = useData<DocumentRecord>(session.data ? `/documents/${session.data.document_id}` : null);

  async function act(label: string, action: () => Promise<void>) {
    setPending(label); setError("");
    try { await action(); }
    catch (failure) { setError(messageOf(failure)); setDeleting(false); }
    finally { setPending(""); }
  }
  function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!question.trim() || pending) return;
    void act("Checking the document and verifying claims…", async () => {
      const result = await api<{ assistant_message: Message }>(`${sessionPath}/${id}/messages`, {
        method: "POST", body: { question: question.trim() },
      });
      setQuestion("");
      setOffset(Math.floor((result.assistant_message.sequence_number - 1) / pageSize) * pageSize);
      history.reload(); onChange();
    });
  }
  if (session.loading) return <section className="panel"><Skeleton /></section>;
  if (session.error) return <section className="panel"><LoadError error={session.error} retry={session.reload} /></section>;
  const active = session.data;
  if (!active) return null;
  return <section className="panel conversation">
    <header className="conversation-header split">
      {renaming ? <form className="row-actions" method="post" onSubmit={(event) => {
        event.preventDefault();
        const title = new FormData(event.currentTarget).get("title");
        void act("Saving title…", async () => {
          await api(`${sessionPath}/${id}`, { method: "PATCH", body: { title } });
          setRenaming(false); session.reload(); onChange();
        });
      }}><input aria-label="Conversation title" name="title" defaultValue={active.title} required maxLength={255} />
        <button className="primary" disabled={!!pending}>Save</button>
        <button type="button" className="secondary" onClick={() => setRenaming(false)}>Cancel</button></form> :
        <div><h2>{active.title}</h2><p className="document-label"><FileText size={15} aria-hidden />{document.data?.filename ?? "Document conversation"}</p></div>}
      {!renaming && <div className="row-actions">
        <button className="icon-button" aria-label="Rename conversation" disabled={!!pending} onClick={() => setRenaming(true)}><Pencil size={17} aria-hidden /></button>
        <button className="icon-button danger" aria-label="Delete conversation" disabled={!!pending} onClick={() => setDeleting(true)}><Trash2 size={17} aria-hidden /></button>
      </div>}
    </header>
    <section className="message-list" aria-label="Message history">
      {history.loading ? <Skeleton /> : history.error ? <LoadError error={history.error} retry={history.reload} /> : <>
        {history.data?.items.length ? history.data.items.map((item) => <MessageCard key={item.id} message={item} />)
          : <p className="muted">Ask a question about this PDF to start the conversation.</p>}
        <div className="row-actions pagination">
          {offset > 0 && <button className="secondary" onClick={() => setOffset(Math.max(0, offset - pageSize))}>Older messages</button>}
          {history.data && offset + history.data.items.length < history.data.total && <button className="secondary"
            onClick={() => setOffset(offset + pageSize)}>Newer messages</button>}
        </div>
      </>}
    </section>
    <form className="composer" method="post" onSubmit={ask}>
      {error && <p className="alert" role="alert">{error}</p>}
      {pending && <p className="muted" role="status">{pending}</p>}
      <label>Question<textarea placeholder="Ask about this document…" rows={3} value={question}
        onChange={(event) => setQuestion(event.target.value)} required maxLength={2000} /></label>
      <button className="primary" disabled={!!pending || !question.trim()}><Send size={16} aria-hidden />Ask question</button>
    </form>
    {deleting && <Confirmation title="Delete this conversation?" description="This removes the conversation and its messages."
      action="Delete conversation" pending={!!pending} onCancel={() => setDeleting(false)} onConfirm={() => void act("Deleting…", async () => {
        await api(`${sessionPath}/${id}`, { method: "DELETE" });
        onChange(); router.replace("/workspace/chat");
      })} />}
  </section>;
}

export default function ChatWorkspace({ sessionId, documentId }: { sessionId: string; documentId: string }) {
  const router = useRouter();
  const [offset, setOffset] = useState(0);
  const sessions = useData<Page<Session>>(`${sessionPath}?offset=${offset}`);
  const docs = useData<Documents>("/documents?limit=100");
  const [selected, setSelected] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState("");
  const sourceId = selected ?? documentId;
  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setCreating(true); setError("");
    try {
      const session = await api<Session>(sessionPath, { method: "POST", body: { document_id: sourceId } });
      setOffset(0); sessions.reload(); router.push(`/workspace/chat?session=${session.id}`);
    } catch (failure) { setError(messageOf(failure)); }
    finally { setCreating(false); }
  }
  return <>
    <header className="view-heading"><h1>Conversations</h1><p>Ask document-scoped questions and inspect cited evidence.</p></header>
    <div className="chat-layout">
      <aside className="panel conversation-sidebar" aria-label="Conversation list">
        <form className="new-conversation" method="post" onSubmit={create}>
          <label>Chat document<select required value={sourceId} onChange={(event) => setSelected(event.target.value)} disabled={docs.loading || creating}>
            <option value="">Select a PDF</option>
            {documentId && docs.data && !docs.data.items.some((item) => item.document_id === documentId) &&
              <option value={documentId}>Selected document</option>}
            {docs.data?.items.map((doc) => <option value={doc.document_id} key={doc.document_id}>{doc.filename}</option>)}
          </select></label>
          {docs.error && <LoadError error={docs.error} retry={docs.reload} />}
          {error && <p className="alert" role="alert">{error}</p>}
          <button className="primary" disabled={creating || !sourceId}><MessageSquarePlus size={17} aria-hidden />
            {creating ? "Creating…" : "New conversation"}</button>
        </form>
        <h2>Conversation history</h2>
        {sessions.loading && !sessions.data ? <Skeleton /> : sessions.error ? <LoadError error={sessions.error} retry={sessions.reload} /> :
          sessions.data?.items.length ? <nav aria-label="Conversation history">
            {sessions.data.items.map((session) => <Link key={session.id} href={`/workspace/chat?session=${session.id}`}
              aria-current={session.id === sessionId ? "page" : undefined}>{session.title}</Link>)}
          </nav> : <p className="muted">No conversations yet.</p>}
        <div className="row-actions pagination">
          {offset > 0 && <button className="secondary" onClick={() => setOffset(offset - pageSize)}>Previous</button>}
          {sessions.data && offset + sessions.data.items.length < sessions.data.total &&
            <button className="secondary" onClick={() => setOffset(offset + pageSize)}>Next</button>}
        </div>
      </aside>
      {sessionId ? <Conversation key={sessionId} id={sessionId} onChange={sessions.reload} /> :
        <section className="panel chat-empty"><FileText size={32} aria-hidden /><h2>Choose a conversation</h2>
          <p>Open your history or select a PDF and start a new conversation.</p>
          <Link href="/workspace/documents">Go to the document library</Link></section>}
    </div>
  </>;
}
