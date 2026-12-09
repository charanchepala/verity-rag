"use client";

import { useRef, useState } from "react";
import Link from "next/link";
import { FileText, Trash2, UploadCloud } from "lucide-react";
import { api, dateLabel, messageOf, uploadPdf, type DocumentRecord, type Documents } from "@/lib/api";
import { LoadError, Skeleton, useData } from "@/components/data-state";
import Confirmation from "@/components/confirmation";

const pageSize = 20;

export default function DocumentLibrary() {
  const [offset, setOffset] = useState(0);
  const [progress, setProgress] = useState<number | null>(null);
  const [dragging, setDragging] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [pendingRemoval, setPendingRemoval] = useState<DocumentRecord | null>(null);
  const [removing, setRemoving] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const docs = useData<Documents>(`/documents?limit=${pageSize}&offset=${offset}`);

  async function upload(file?: File) {
    if (!file || progress !== null || removing) return;
    setError(""); setNotice("");
    if (!file.name.toLowerCase().endsWith(".pdf")) { setError("Select a PDF file."); return; }
    setProgress(0);
    try {
      await uploadPdf(file, setProgress);
      setNotice(`${file.name} is indexed and ready for chat.`);
      setOffset(0); docs.reload();
    } catch (failure) { setError(messageOf(failure)); }
    finally { setProgress(null); if (input.current) input.current.value = ""; }
  }

  async function remove() {
    if (!pendingRemoval) return;
    setRemoving(true); setError(""); setNotice("");
    try {
      await api(`/documents/${pendingRemoval.document_id}`, { method: "DELETE" });
      setNotice(`${pendingRemoval.filename} was removed from your library.`);
      setPendingRemoval(null);
      if (docs.data?.items.length === 1 && offset) setOffset(offset - pageSize);
      docs.reload();
    } catch (failure) { setError(messageOf(failure)); setPendingRemoval(null); }
    finally { setRemoving(false); }
  }

  return <>
    <header className="view-heading"><h1>Documents</h1><p>Upload PDFs and choose a source for your next conversation.</p></header>
    {error && <p className="alert" role="alert">{error}</p>}
    {notice && <p className="notice" role="status">{notice}</p>}
    <section className={`panel drop-zone ${dragging ? "dragging" : ""}`}
      onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
      onDragLeave={() => setDragging(false)}
      onDrop={(event) => { event.preventDefault(); setDragging(false); void upload(event.dataTransfer.files[0]); }}>
      <UploadCloud size={32} aria-hidden /><h2>Upload a PDF</h2>
      <p className="muted">Drop a text-based PDF here or choose a file.</p>
      <input ref={input} type="file" accept=".pdf,application/pdf" hidden onChange={(event) => void upload(event.target.files?.[0])} />
      <button className="primary" disabled={progress !== null || removing} onClick={() => input.current?.click()}>Choose PDF</button>
      {progress !== null && <div className="upload-progress" role="status">
        <label>{progress === 100 ? "Extracting text and indexing passages…" : `Uploading ${progress}%`}
          <progress value={progress === 100 ? undefined : progress} max={100} />
        </label>
      </div>}
    </section>
    <section className="panel"><h2>Document library</h2>
      {docs.loading ? <Skeleton /> : docs.error ? <LoadError error={docs.error} retry={docs.reload} /> : docs.data?.items.length ?
        <ul className="rows document-list">{docs.data.items.map((doc) => <li key={doc.document_id}>
          <div className="document-name"><FileText aria-hidden size={20} /><div><strong>{doc.filename}</strong>
            <time dateTime={doc.created_at}>{dateLabel(doc.created_at)}</time></div></div>
          <div className="row-actions"><span className="badge">{doc.status}</span>
            <Link className="button secondary" href={`/workspace/chat?document=${doc.document_id}`}>Chat</Link>
            <button className="icon-button danger" onClick={() => setPendingRemoval(doc)}
              disabled={removing || progress !== null} aria-label={`Delete ${doc.filename}`}><Trash2 size={17} aria-hidden /></button>
          </div>
        </li>)}</ul> : <p className="muted">Your library is empty. Upload a PDF to get started.</p>}
      <div className="row-actions pagination">
        {offset > 0 && <button className="secondary" disabled={docs.loading} onClick={() => setOffset(offset - pageSize)}>Previous</button>}
        {docs.data?.has_more && <button className="secondary" disabled={docs.loading} onClick={() => setOffset(offset + pageSize)}>Next</button>}
      </div>
    </section>
    {pendingRemoval && <Confirmation title="Remove this document?"
      description={`${pendingRemoval.filename} will be removed from your library. Delete linked conversations first.`}
      action="Remove document" pending={removing} onCancel={() => setPendingRemoval(null)} onConfirm={remove} />}
  </>;
}
