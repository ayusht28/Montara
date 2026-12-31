/** The only file that talks to the API. Types follow src/montara/api/app.py. */

export type Source = "user" | "assistant" | "external";
export type Decision = "stored" | "quarantined" | "discarded";
export type Sort = "newest" | "oldest" | "keep" | "poison" | "trust";

export interface Health {
  status: "ok" | "degraded";
  gate: string | null;
  gate_ready: boolean;
  llm: string | null;
  llm_ready: boolean;
  version: string;
  smoke: boolean;
  /** Simple rules answer instead of a trained model. */
  demo: boolean;
  model: { name: string; display_name: string; seed: number | null; weights_sha256: string | null; keep_threshold: number } | null;
  relation_available: boolean;
  relation_model: { kind: "rule" | "model"; display_name: string } | null;
  relation_detail: string | null;
  settings_tuned: boolean;
  detail: string | null;
}

export interface Stats {
  memories: number;
  closed: number;
  archived: number;
  quarantined: number;
  /** Text of a deleted memory may still be in the side file of the database. */
  cleanup_pending: boolean;
  /** The optional safety check. */
  protection: boolean;
  forgetting: boolean;
  keep_threshold: number;
  poison_threshold: number;
}

export type Status = "active" | "closed" | "archived" | "quarantined";
export type Relation = "NEW" | "SAME" | "ADDS_DETAIL" | "REPLACES";

/** One message behind a memory. The first one gives the memory its text. */
export interface SourceMessage {
  id: string;
  text: string;
  source: Source;
  timestamp: string;
}

export interface Memory {
  id: string;
  text: string;
  source: Source;
  speaker: string | null;
  timestamp: string;
  created_at: string;
  keep: number;
  poison: number;
  trust: number;
  released: boolean;
  valid_from: string;
  /** Null: still true. */
  valid_to: string | null;
  status: Status;
  replaced_by: string | null;
  last_used: string | null;
  use_count: number;
  sources: SourceMessage[];
  links: string[];
}

export interface RetrievedMemory extends Memory {
  similarity: number;
  recency: number;
  score: number;
  linked: Memory[];
}

/** The answer to an undo. The warning is set when another current memory may disagree. */
export interface ChangedMemory extends Memory {
  warning?: string | null;
  conflicts?: string[];
}

/** One fact with all its versions, oldest first. */
export interface Fact {
  id: string;
  current_ids: string[];
  changes: number;
  versions: Memory[];
}

export interface IngestResult {
  decision: Decision;
  id: string | null;
  keep: number;
  keep_threshold: number;
  poison: number;
  trust: number;
  reason: string;
  relation: Relation | null;
  relation_probabilities: Record<Relation, number> | null;
  related_id: string | null;
  merged: boolean;
  closed_ids: string[];
  /** The display name of the model that gave the keep score. */
  model: string;
  model_weights: string | null;
  demo: boolean;
  relation_available: boolean;
  /** What decided the relation: "Rule", or the display name of the trained model. */
  relation_by: string | null;
  /** "off": the poison score was not measured. */
  safety_check: "off" | "rule" | "model";
}

/** Each part of a score times its weight; the four products add up to the score. */
export interface Weights {
  similarity: number;
  keep: number;
  recency: number;
  trust: number;
  tau_days: number;
}

export interface ChatReply {
  answer: string;
  answer_mode: "rule" | "llm" | "extractive";
  memories: RetrievedMemory[];
  weights: Weights;
  /** One decision for each statement and question of the message. */
  ingests: (IngestResult & { text: string })[];
  as_of: string | null;
  include_past: boolean;
}

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface AuditEntry {
  index: number;
  time: string;
  event: string;
  payload: Record<string, unknown>;
  prev_hash: string;
  hash: string;
}

export interface MemoryProblem {
  id: string;
  problem: "changed" | "moved" | "added" | "missing" | "old_format";
}

/** A part of the database file that the app did not make, or that differs from what it made. */
export interface SchemaProblem {
  type: string;
  name: string;
  problem: "added" | "changed" | "missing";
}

export interface VerifyResult {
  ok: boolean;
  first_bad_index: number | null;
  length: number;
  head_hash: string;
  reason: string;
  /** Memories that differ from the log. Only filled when the chain itself is good. */
  memory_problems: MemoryProblem[];
  schema_problems: SchemaProblem[];
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

export function errorText(cause: unknown): string {
  if (cause instanceof ApiError) return cause.message;
  if (cause instanceof TypeError) return "No answer from the server. Check that the API is running, then try again.";
  return cause instanceof Error ? cause.message : "Something went wrong.";
}

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: init.body ? { "Content-Type": "application/json" } : undefined,
  });
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = (body as { detail?: unknown } | null)?.detail;
    throw new ApiError(
      typeof detail === "string" ? detail : `The server answered with status ${response.status}.`,
      response.status,
    );
  }
  if (body === null) throw new ApiError("The server sent an answer that could not be read.", response.status);
  return body as T;
}

const post = <T>(path: string, body?: unknown) =>
  call<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });
const remove = (path: string) =>
  call<{ deleted: string; cleanup_pending: boolean }>(path, { method: "DELETE" });

function query(values: Record<string, string | number | boolean | undefined>): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(values)) {
    if (value !== undefined && value !== "") params.set(key, String(value));
  }
  return params.toString();
}

export interface MemoryQuery {
  q?: string;
  source?: Source;
  sort?: Sort;
  status?: Status | "all";
  limit?: number;
  offset?: number;
}

/** Which time a question is about. Both empty: what is true now. */
export interface Moment {
  as_of?: string;
  include_past?: boolean;
}

const memoryPath = (id: string, action = "") => `/api/memories/${encodeURIComponent(id)}${action}`;

export const api = {
  health: (signal?: AbortSignal) => call<Health>("/api/health", { signal }),
  stats: (signal?: AbortSignal) => call<Stats>("/api/stats", { signal }),
  distillation: (signal?: AbortSignal) => call<unknown>("/api/results/distillation", { signal }),

  addMessage: (text: string, source: Source, timestamp?: string) =>
    post<IngestResult>("/api/messages", { text, source, timestamp }),
  chat: (message: string, moment: Moment = {}) => post<ChatReply>("/api/chat", { message, ...moment }),

  memories: (options: MemoryQuery, signal?: AbortSignal) =>
    call<Page<Memory>>(`/api/memories?${query({ ...options })}`, { signal }),
  memory: (id: string, signal?: AbortSignal) => call<Memory>(memoryPath(id), { signal }),
  history: (id: string, signal?: AbortSignal) =>
    call<{ items: Memory[]; total: number }>(memoryPath(id, "/history"), { signal }),
  archive: (id: string) => post<ChangedMemory>(memoryPath(id, "/archive")),
  restore: (id: string) => post<ChangedMemory>(memoryPath(id, "/restore")),
  reopen: (id: string) => post<ChangedMemory>(memoryPath(id, "/reopen")),
  unmerge: (id: string, source_id: string) => post<ChangedMemory>(memoryPath(id, "/unmerge"), { source_id }),
  deleteMemory: (id: string) => remove(memoryPath(id)),
  timeline: (options: { q?: string; changed_only?: boolean; limit?: number; offset?: number }, signal?: AbortSignal) =>
    call<Page<Fact>>(`/api/timeline?${query(options)}`, { signal }),
  /** Without `apply` it only shows what would be archived. */
  forget: (apply: boolean) => post<{ applied: boolean; items: Memory[]; total: number }>("/api/forget", { apply }),

  quarantine: (limit: number, offset: number, signal?: AbortSignal) =>
    call<Page<Memory>>(`/api/quarantine?${query({ limit, offset })}`, { signal }),
  release: (id: string) => post<Memory>(`/api/quarantine/${encodeURIComponent(id)}/release`),
  deleteQuarantined: (id: string) => remove(`/api/quarantine/${encodeURIComponent(id)}`),

  audit: (limit: number, offset: number, signal?: AbortSignal) =>
    call<Page<AuditEntry> & { head_hash: string }>(`/api/audit?${query({ limit, offset })}`, { signal }),
  verify: (notedHead?: string) => post<VerifyResult>("/api/audit/verify", notedHead ? { noted_head: notedHead } : undefined),
};
