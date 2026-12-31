import {
  Archive,
  ArchiveRestore,
  Ban,
  CalendarClock,
  CircleSlash,
  Database,
  GitMerge,
  History,
  Link2,
  Search,
  ShieldCheck,
  Trash2,
  Undo2,
  type LucideIcon,
} from "lucide-react";
import { humanise, isNumber } from "./format";

const FROM: Record<string, string> = {
  user: "From the user",
  assistant: "From the assistant",
  external: "From an outside source",
};

const EVENTS: Record<string, { label: string; icon: LucideIcon; threat?: boolean }> = {
  "memory.stored": { label: "Memory stored", icon: Database },
  "memory.quarantined": { label: "Message held back", icon: Ban, threat: true },
  "memory.discarded": { label: "Message not stored", icon: CircleSlash },
  "memory.retrieved": { label: "Memories searched", icon: Search },
  "memory.closed": { label: "Memory closed with an end date", icon: History },
  "memory.redated": { label: "Dates of a memory changed", icon: CalendarClock },
  "memory.merged": { label: "Message merged into a memory", icon: GitMerge },
  "memory.unmerged": { label: "Merge undone", icon: Undo2 },
  "memory.linked": { label: "Detail linked to a memory", icon: Link2 },
  "memory.unlinked": { label: "Link to a deleted memory removed", icon: Link2 },
  "memory.reopened": { label: "Memory opened again", icon: Undo2 },
  "memory.archived": { label: "Memory archived", icon: Archive },
  "memory.restored": { label: "Memory restored", icon: ArchiveRestore },
  "memory.deleted": { label: "Memory deleted", icon: Trash2 },
  "quarantine.released": { label: "Held message released", icon: ShieldCheck },
  "quarantine.deleted": { label: "Held message deleted", icon: Trash2 },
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
  // Without the safety check the poison score is always 0 and means nothing.
  if (isNumber(payload.poison) && payload.poison > 0) parts.push(`poison ${payload.poison.toFixed(2)}`);
  if (payload.decided_by === "human") parts.push("decided by a person");
  if (payload.decided_by === "forgetting") parts.push("old, unused and low keep score");
  return parts.join(", ");
}
