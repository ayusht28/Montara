import { useSyncExternalStore } from "react";
import { api, errorText, type ChatReply } from "./api";

export interface Turn {
  id: number;
  message: string;
  reply: ChatReply | null;
  error: string | null;
}

// Kept outside the page, so the conversation and a pending answer survive a visit to another page.
let turns: Turn[] = [];
let nextId = 1;
const listeners = new Set<() => void>();

function set(next: Turn[]) {
  turns = next;
  listeners.forEach((notify) => notify());
}

function subscribe(notify: () => void) {
  listeners.add(notify);
  return () => {
    listeners.delete(notify);
  };
}

export const useTurns = () => useSyncExternalStore(subscribe, () => turns);

async function ask(id: number, message: string) {
  const update = (change: Partial<Turn>) => set(turns.map((t) => (t.id === id ? { ...t, ...change } : t)));
  update({ error: null });
  try {
    update({ reply: await api.chat(message) });
  } catch (cause) {
    update({ error: errorText(cause) });
  }
}

export function send(message: string) {
  const id = nextId++;
  set([...turns, { id, message, reply: null, error: null }]);
  void ask(id, message);
}

export const retry = (turn: Turn) => void ask(turn.id, turn.message);
export const clear = () => set([]);
