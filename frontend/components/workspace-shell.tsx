"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { usePathname } from "next/navigation";
import Link from "next/link";
import { ChartNoAxesCombined, Files, LayoutDashboard, LogOut, MessagesSquare, Settings, ShieldCheck } from "lucide-react";
import { api, dateLabel, messageOf, type Account } from "@/lib/api";

const AccountContext = createContext<Account | null>(null);
const navigation = [
  { href: "/workspace", label: "Overview", Icon: LayoutDashboard },
  { href: "/workspace/documents", label: "Documents", Icon: Files },
  { href: "/workspace/chat", label: "Conversations", Icon: MessagesSquare },
  { href: "/workspace/evaluation", label: "Evaluation", Icon: ChartNoAxesCombined },
  { href: "/workspace/settings", label: "Settings", Icon: Settings },
];

export function Logout() {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  return <div>
    <button className="secondary" disabled={busy} onClick={async () => {
      setBusy(true);
      setError("");
      try {
        await api("/auth/logout", { method: "POST" });
        // eslint-disable-next-line @next/next/no-location-assign-relative-destination -- Clear the client router cache after logout.
        window.location.assign("/");
      } catch (failure) { setError(messageOf(failure)); setBusy(false); }
    }}><LogOut size={17} aria-hidden />{busy ? "Signing out…" : "Sign out"}</button>
    {error && <p className="alert" role="alert">{error}</p>}
  </div>;
}

export function SettingsView() {
  const account = useContext(AccountContext);
  if (!account) return null;
  return <>
    <header className="view-heading"><h1>Settings</h1><p>Manage your account and workspace appearance.</p></header>
    <section className="panel settings"><h2>Account</h2><dl className="details-grid">
      <div><dt>Email</dt><dd>{account.email}</dd></div>
      <div><dt>Member since</dt><dd>{dateLabel(account.created_at)}</dd></div>
    </dl><Logout /></section>
    <section className="panel settings"><h2>Appearance</h2>
      <label>Theme<select defaultValue="system"
        ref={(node) => { if (node) node.value = localStorage.getItem("verity-theme") || "system"; }}
        onChange={(event) => {
          const value = event.target.value;
          localStorage.setItem("verity-theme", value);
          document.documentElement.dataset.theme = value;
        }}>
        <option value="system">System</option><option value="light">Light</option><option value="dark">Dark</option>
      </select></label>
    </section>
  </>;
}

export default function WorkspaceShell({ account, children }: { account: Account; children: ReactNode }) {
  const pathname = usePathname();
  useEffect(() => { document.documentElement.dataset.theme = localStorage.getItem("verity-theme") || "system"; }, []);
  return <AccountContext.Provider value={account}>
    <div className="workspace-shell">
      <a className="skip-link" href="#workspace-main">Skip to content</a>
      <aside className="sidebar">
        <Link href="/workspace" className="brand"><ShieldCheck size={23} aria-hidden />VerityRAG</Link>
        <nav aria-label="Workspace">{navigation.map(({ href, label, Icon }) =>
          <Link href={href} key={href} aria-current={pathname === href ? "page" : undefined}>
            <Icon size={18} aria-hidden /><span>{label}</span>
          </Link>
        )}</nav>
        <div className="sidebar-account"><span title={account.email}>{account.email}</span><Logout /></div>
      </aside>
      <main id="workspace-main" className="workspace-main">{children}</main>
    </div>
  </AccountContext.Provider>;
}
