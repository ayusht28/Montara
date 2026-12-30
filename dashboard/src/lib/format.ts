export const NOT_MEASURED = "Not measured";

const whole = new Intl.NumberFormat("en-GB", { maximumFractionDigits: 0 });
const stamp = new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeStyle: "short" });

export const isNumber = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);

export const count = (v: unknown) => (isNumber(v) ? whole.format(v) : NOT_MEASURED);
export const score = (v: unknown, digits = 2) => (isNumber(v) ? v.toFixed(digits) : NOT_MEASURED);
export const percent = (v: unknown, digits = 1) =>
  isNumber(v) ? `${(v * 100).toFixed(digits)}%` : NOT_MEASURED;

export function when(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === "") return "Unknown time";
  const date = typeof value === "number" ? new Date(value * 1000) : new Date(value);
  return Number.isNaN(date.getTime()) ? String(value) : stamp.format(date);
}

/** "hidden_standing_instruction" becomes "Hidden standing instruction". */
export function humanise(name: string): string {
  const words = name.replace(/[_.-]+/g, " ").trim();
  return words.charAt(0).toUpperCase() + words.slice(1);
}
