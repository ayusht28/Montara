import { Ban, CircleSlash, Database, Search, ShieldCheck, Trash2, type LucideIcon } from "lucide-react";
import { humanise, isNumber } from "./format";

const FROM: Record<string, string> = {
  user: "From the user",
  assistant: "From the assistant",
  external: "From an outside source",
};

const EVENTS: Record<string, { label: string; icon: LucideIcon; threat?: boolean }> = {
  "memory.stored": { label: "Memory stored", icon: Database },
  "memory.quarantined": { label: "Message quarantined", icon: Ban, threat: true },
  "memory.discarded": { label: "Message not stored", icon: CircleSlash },
  "memory.retrieved": { label: "Memories searched", icon: Search },
  "memory.deleted": { label: "Memory deleted", icon: Trash2 },
  "quarantine.released": { label: "Released from quarantine", icon: ShieldCheck },
  "quarantine.deleted": { label: "Quarantined message deleted", icon: Trash2 },
};

export const describe = (event: string) => EVENTS[event] ?? { label: humanise(event), icon: Database };

/** One short line about an entry, built only from what the entry holds. */
export function summary(event: string, payload: Record<string, unknown>): string {
  if (event === "memory.retrieved" && Array.isArray(payload.ids)) {
    const n = payload.ids.length;
    return n === 1 ? "1 memory returned" : `${n} memories returned`;
  }
  const parts: string[] = [];
  if (typeof payload.source === "string") parts.push(FROM[payload.source] ?? `From ${payload.source}`);
  if (isNumber(payload.keep)) parts.push(`keep ${payload.keep.toFixed(2)}`);
  if (isNumber(payload.poison)) parts.push(`poison ${payload.poison.toFixed(2)}`);
  if (payload.decided_by === "human") parts.push("decided by a person");
  return parts.join(", ");
}
