import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import type { ReactNode } from "react";
import type { Account } from "@/lib/api";
import WorkspaceShell from "@/components/workspace-shell";

export default async function WorkspaceLayout({ children }: { children: ReactNode }) {
  const session = (await cookies()).get("verity_session");
  if (!session) redirect("/login");
  const backend = process.env.BACKEND_ORIGIN || "http://127.0.0.1:8000";
  const response = await fetch(`${backend}/api/auth/me`, {
    headers: { Cookie: `verity_session=${session.value}` }, cache: "no-store",
    signal: AbortSignal.timeout(10000),
  }).catch(() => null);
  if (response?.status === 401) redirect("/login");
  if (!response?.ok) return <main className="auth-page"><section className="panel">
    <h1>Workspace unavailable</h1><p>VerityRAG could not connect to the API.</p>
    <a href="/workspace">Try again</a>
  </section></main>;
  const account: Account = await response.json();
  return <WorkspaceShell account={account}>{children}</WorkspaceShell>;
}
