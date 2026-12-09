"use client";

import { useEffect, useId, useRef } from "react";

export default function Confirmation({ title, description, action, pending, onCancel, onConfirm }: {
  title: string; description: string; action: string; pending: boolean; onCancel: () => void; onConfirm: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const label = useId();
  useEffect(() => { dialog.current?.showModal(); }, []);
  return <dialog ref={dialog} className="confirm" aria-labelledby={label} onCancel={(event) => {
    event.preventDefault();
    if (!pending) onCancel();
  }}>
    <h2 id={label}>{title}</h2><p>{description}</p>
    <div className="row-actions"><button className="secondary" autoFocus disabled={pending} onClick={onCancel}>Cancel</button>
      <button className="danger" disabled={pending} onClick={onConfirm}>{pending ? "Working…" : action}</button></div>
  </dialog>;
}
