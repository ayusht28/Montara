import { useSyncExternalStore } from "react";
import { api, errorText, type ChatReply, type Moment } from "./api";

export interface Turn {
  id: number;
  message: string;
  moment: Moment;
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

async function ask({ id, message, moment }: Turn) {
  const update = (change: Partial<Turn>) => set(turns.map((t) => (t.id === id ? { ...t, ...change } : t)));
  update({ error: null });
  try {
    update({ reply: await api.chat(message, moment) });
  } catch (cause) {
    update({ error: errorText(cause) });
  }
}

export function send(message: string, moment: Moment = {}) {
  const turn: Turn = { id: nextId++, message, moment, reply: null, error: null };
  set([...turns, turn]);
  void ask(turn);
}

export const retry = (turn: Turn) => void ask(turn);
export const clear = () => set([]);
