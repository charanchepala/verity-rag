"use client";

import { useEffect, useState } from "react";
import { api, messageOf } from "@/lib/api";

export function useData<T>(path: string | null) {
  const [result, setResult] = useState<{ path: string; data?: T; error?: string; revision: number }>();
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    api<T>(path, { signal: controller.signal }).then(
      (data) => { if (!controller.signal.aborted) setResult({ path, data, revision }); },
      (error) => {
        if (!controller.signal.aborted) setResult({ path, error: messageOf(error), revision });
      },
    );
    return () => controller.abort();
  }, [path, revision]);
  const matching = result?.path === path ? result : undefined;
  return {
    data: matching?.data,
    error: matching?.revision === revision ? matching.error : undefined,
    loading: path !== null && matching?.revision !== revision,
    reload: () => setRevision((value) => value + 1),
  };
}

export function Skeleton() {
  return <div className="skeletons" aria-busy="true" aria-label="Loading data"><i /><i /><i /></div>;
}

export function LoadError({ error, retry }: { error: string; retry: () => void }) {
  return <div className="alert" role="alert">{error} <button className="secondary" onClick={retry}>Try again</button></div>;
}
