import Link from "next/link";
import { ArrowRight, FileSearch, MessagesSquare, ShieldCheck } from "lucide-react";

const features = [
  { Icon: FileSearch, title: "Ask your PDFs", text: "Upload a text-based PDF and keep each conversation scoped to its source document." },
  { Icon: ShieldCheck, title: "Inspect the evidence", text: "Open a citation to see the passage and page range supporting a verified answer." },
  { Icon: MessagesSquare, title: "Keep a research trail", text: "Return to your conversations, review verification decisions, and track evaluation runs." },
];

export default function Home() {
  return <div className="site">
    <header className="site-header">
      <Link href="/" className="brand"><ShieldCheck size={23} aria-hidden />VerityRAG</Link>
      <nav aria-label="Account"><Link className="button secondary" href="/login">Sign in</Link>
        <Link className="button primary" href="/register">Create account</Link></nav>
    </header>
    <main>
      <section className="hero">
        <div>
          <p className="eyebrow">Verified document intelligence</p>
          <h1>Answers backed by your documents.</h1>
          <p>Ask questions about a PDF. VerityRAG checks generated claims against retrieved passages and tells you when the evidence is insufficient.</p>
          <Link className="button primary" href="/register">Open your workspace <ArrowRight size={17} aria-hidden /></Link>
        </div>
        <aside className="hero-process" aria-label="How verification works">
          <ShieldCheck size={36} aria-hidden /><h2>From question to evidence</h2>
          <ol><li>Retrieve relevant document passages</li><li>Check claims and citations</li><li>Release the verified answer or a safe fallback</li></ol>
        </aside>
      </section>
      <section className="feature-grid" aria-label="Workspace features">
        {features.map(({ Icon, title, text }) => <article className="panel" key={title}>
          <Icon size={24} aria-hidden /><h2>{title}</h2><p>{text}</p>
        </article>)}
      </section>
    </main>
  </div>;
}
