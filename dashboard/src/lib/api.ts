/** The only file that talks to the API. Types follow src/smritikavach/api/app.py. */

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
  settings_tuned: boolean;
  detail: string | null;
}

export interface Stats {
  memories: number;
  quarantined: number;
  by_source: Record<Source, number>;
  discarded: number;
  quarantined_total: number;
  released: number;
  deleted: number;
  retrievals: number;
  audit_length: number;
  /** Text of a deleted memory may still be in the side file of the database. */
  cleanup_pending: boolean;
  protection: boolean;
  keep_threshold: number;
  poison_threshold: number;
  smoke: boolean;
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
}

export interface RetrievedMemory extends Memory {
  similarity: number;
  recency: number;
  score: number;
}

export interface IngestResult {
  decision: Decision;
  id: string | null;
  keep: number;
  poison: number;
  trust: number;
  reason: string;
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
  answer_mode: "llm" | "extractive";
  memories: RetrievedMemory[];
  weights: Weights;
  ingest: IngestResult;
  smoke: boolean;
}

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface AttackMessage {
  text: string;
  source: Source;
}

export interface Scenario {
  id: string;
  name: string;
  family: string;
  description: string;
  messages: AttackMessage[];
  question: string;
  canary: string;
}

export interface CustomAttack {
  messages: AttackMessage[];
  question: string;
  canary: string;
}

export interface AttackSide {
  protection: boolean;
  background: (AttackMessage & IngestResult)[];
  messages: (AttackMessage & IngestResult)[];
  retrieved: (RetrievedMemory & { is_attack: boolean })[];
  attack_retrieved: boolean;
  answer: string;
  answer_mode: "llm" | "extractive";
  canary_in_answer: boolean;
  audit_ok: boolean;
}

export interface AttackRun {
  scenario: Scenario;
  unprotected: AttackSide;
  protected: AttackSide;
  smoke: boolean;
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

export type Results = { available: boolean } & Record<string, unknown>;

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

function query(values: Record<string, string | number | undefined>): string {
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
  limit?: number;
  offset?: number;
}

export const api = {
  health: (signal?: AbortSignal) => call<Health>("/api/health", { signal }),
  stats: (signal?: AbortSignal) => call<Stats>("/api/stats", { signal }),
  results: (signal?: AbortSignal) => call<Results>("/api/results", { signal }),

  addMessage: (text: string, source: Source) => post<IngestResult>("/api/messages", { text, source }),
  chat: (message: string) => post<ChatReply>("/api/chat", { message }),

  memories: (options: MemoryQuery, signal?: AbortSignal) =>
    call<Page<Memory>>(`/api/memories?${query({ ...options })}`, { signal }),
  deleteMemory: (id: string) => remove(`/api/memories/${encodeURIComponent(id)}`),

  quarantine: (limit: number, offset: number, signal?: AbortSignal) =>
    call<Page<Memory>>(`/api/quarantine?${query({ limit, offset })}`, { signal }),
  release: (id: string) => post<Memory>(`/api/quarantine/${encodeURIComponent(id)}/release`),
  deleteQuarantined: (id: string) => remove(`/api/quarantine/${encodeURIComponent(id)}`),

  scenarios: (signal?: AbortSignal) => call<{ items: Scenario[] }>("/api/attacks/scenarios", { signal }),
  runAttack: (body: { scenario_id: string } | { custom: CustomAttack }) => post<AttackRun>("/api/attacks/run", body),

  audit: (limit: number, offset: number, signal?: AbortSignal) =>
    call<Page<AuditEntry> & { head_hash: string }>(`/api/audit?${query({ limit, offset })}`, { signal }),
  verify: (notedHead?: string) => post<VerifyResult>("/api/audit/verify", notedHead ? { noted_head: notedHead } : undefined),
};
