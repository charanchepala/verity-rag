export type Outcome = "verified" | "insufficient_context" | "verification_rejected" | "verification_failed";
export const outcomes: Record<Outcome, string> = {
  verified: "Verified", insufficient_context: "Insufficient evidence",
  verification_rejected: "Verification rejected", verification_failed: "Verification failed",
};
export type DocumentRecord = { document_id: string; filename: string; status: string; created_at: string };
export type Account = { id: string; email: string; created_at: string };
export type Activity = { id: string; title: string; updated_at: string };
export type Session = Activity & { document_id: string; created_at: string };
export type Page<T> = { items: T[]; total: number; limit: number; offset: number };
export type Documents = { items: DocumentRecord[]; has_more: boolean };
export type Dashboard = {
  document_count: number; conversation_count: number; outcomes: Partial<Record<Outcome, number>>;
  recent_conversations: Activity[];
};
export type Source = { source_id: string; page_number: number; page_end: number | null; content: string };
export type Message = {
  id: string; role: "user" | "assistant"; content: string; sequence_number: number;
  rag_metadata: null | {
    status: Outcome; sources: Source[]; model: string | null;
    retrieval: { method: string; requested_top_k: number; retrieved_chunk_count: number };
    verification: { grounding_coverage: number | null; decision: string; execution_status: string; reasons: string[] };
    latency: Record<"retrieval_seconds" | "generation_seconds" | "verification_seconds" | "total_seconds", number>;
  };
};
export type Benchmark = {
  id: string; document_name: string; created_at: string; top_k: number; generation_complete: boolean;
  retrieval_means: Record<"precision" | "recall" | "reciprocal_rank" | "required_evidence_retrieved" | "seconds", number>;
  retrieval: { question: string; precision: number; recall: number; required_evidence_retrieved: boolean }[];
  generation: { question: string; status: Outcome; passed: boolean; seconds: number }[];
};

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

function errorMessage(data: unknown, fallback: string): string {
  if (!data || typeof data !== "object" || !("detail" in data)) return fallback;
  if (typeof data.detail === "string") return data.detail;
  if (Array.isArray(data.detail)) {
    return data.detail.map((entry) => `${entry.loc?.at(-1) ?? "Input"}: ${entry.msg}`).join(" ");
  }
  return fallback;
}

export async function api<T>(path: string, options: { method?: string; body?: object; signal?: AbortSignal } = {}): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method: options.method ?? "GET", signal: options.signal, cache: "no-store",
    headers: { "X-Verity-Client": "web", ...(options.body ? { "Content-Type": "application/json" } : {}) },
    body: options.body ? JSON.stringify(options.body) : undefined,
  });
  if (response.status === 204) return undefined as T;
  const data: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 401 && window.location.pathname.startsWith("/workspace")) window.location.replace("/login");
    throw new ApiError(response.status, errorMessage(data, `Request failed (${response.status}).`));
  }
  return data as T;
}

export function uploadPdf(file: File, progress: (value: number) => void): Promise<void> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/documents/upload");
    xhr.responseType = "json";
    xhr.setRequestHeader("X-Verity-Client", "web");
    xhr.upload.onprogress = (event) => { if (event.lengthComputable) progress(Math.min(99, Math.round(event.loaded / event.total * 100))); };
    xhr.upload.onload = () => progress(100);
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) return resolve();
      if (xhr.status === 401) window.location.replace("/login");
      reject(new ApiError(xhr.status, errorMessage(xhr.response, `Upload failed (${xhr.status}).`)));
    };
    xhr.onerror = () => reject(new Error("Could not reach the upload service."));
    const form = new FormData();
    form.append("file", file);
    xhr.send(form);
  });
}

export function messageOf(error: unknown) { return error instanceof Error ? error.message : "An unexpected error occurred."; }
export function dateLabel(value: string) { return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(value)); }
export function percent(value: number) { return `${Math.round(value * 100)}%`; }
