export const NOT_MEASURED = "Not measured";

const whole = new Intl.NumberFormat("en-GB", { maximumFractionDigits: 0 });
const stamp = new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeStyle: "short" });
const day = new Intl.DateTimeFormat("en-IN", { dateStyle: "medium" });

export const isNumber = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);

export const count = (v: unknown) => (isNumber(v) ? whole.format(v) : NOT_MEASURED);
export const score = (v: unknown, digits = 2) => (isNumber(v) ? v.toFixed(digits) : NOT_MEASURED);

type Time = string | null | undefined;

function show(value: Time, format: Intl.DateTimeFormat): string {
  if (!value) return "Unknown time";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : format.format(date);
}
export const when = (value: Time) => show(value, stamp);
export const onDay = (value: Time) => show(value, day);

/** The end of a calendar day of the reader, for a question about that day. Null if it is not a date. */
export function endOfDay(value: string): string | null {
  const date = /^\d{4}-\d{2}-\d{2}$/.test(value) ? new Date(`${value}T23:59:59.999`) : null;
  return date && !Number.isNaN(date.getTime()) ? date.toISOString() : null;
}

/** "hidden_standing_instruction" becomes "Hidden standing instruction". */
export function humanise(name: string): string {
  const words = name.replace(/[_.-]+/g, " ").trim();
  return words.charAt(0).toUpperCase() + words.slice(1);
}
