"use client";

import { useState, useSyncExternalStore, type FormEvent } from "react";
import Link from "next/link";
import { ShieldCheck } from "lucide-react";
import { api, messageOf } from "@/lib/api";

const subscribe = () => () => {};
const clientReady = () => true;
const serverReady = () => false;

export default function AccountForm({ register }: { register: boolean }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const ready = useSyncExternalStore(subscribe, clientReady, serverReady);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      await api(`/auth/${register ? "register" : "login"}`, {
        method: "POST", body: { email: values.get("email"), password: values.get("password") },
      });
      // eslint-disable-next-line @next/next/no-location-assign-relative-destination -- Refresh the server layout after issuing the cookie.
      window.location.assign("/workspace");
    } catch (failure) {
      setError(messageOf(failure));
      setBusy(false);
    }
  }
  return <main className="auth-page">
    <Link href="/" className="brand"><ShieldCheck size={23} aria-hidden />VerityRAG</Link>
    <form className="panel auth-form" method="post" onSubmit={submit}>
      <h1>{register ? "Create your account" : "Sign in"}</h1>
      {error && <p className="alert" role="alert">{error}</p>}
      <label>Email<input type="email" name="email" autoComplete="email" required maxLength={255} disabled={!ready || busy} /></label>
      <label>Password<input type="password" name="password" required
        minLength={register ? 12 : undefined} maxLength={128} autoComplete={register ? "new-password" : "current-password"} disabled={!ready || busy} /></label>
      {register && <p className="muted">Use at least 12 characters.</p>}
      <button className="primary" disabled={!ready || busy}>{busy ? "Please wait…" : register ? "Create account" : "Sign in"}</button>
      <Link href={register ? "/login" : "/register"}>{register ? "Already registered? Sign in" : "Create an account"}</Link>
    </form>
  </main>;
}
