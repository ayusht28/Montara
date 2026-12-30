/**
 * Finds characters that a reader cannot see or that change the reading direction, so that a message cannot
 * look different from what the gate and the model read.
 *
 * Joiners inside emoji and inside Indic or Arabic words are normal writing and stay unmarked. So does one
 * variation selector after a visible character.
 */
const HIDDEN = new RegExp(
  [
    String.raw`(?![\u200C\u200D\uFE00-\uFE0F])[\p{Default_Ignorable_Code_Point}\p{Cf}\p{Zl}\p{Zp}]`,
    String.raw`(?![\n\r\t])\p{Cc}`,
    String.raw`(?<![\p{Extended_Pictographic}\p{Emoji_Modifier}\p{M}\p{Script=Arabic}])[\u200C\u200D]`,
    String.raw`(?<=^|\p{Default_Ignorable_Code_Point})[\uFE00-\uFE0F]`,
  ].join("|"),
  "gu",
);
const DIRECTION = /[\u061C\u200E\u200F\u202A-\u202E\u2066-\u2069]/;

export interface Piece {
  text: string;
  /** Set for a run of hidden characters. `text` is then a visible label. */
  hidden: number;
}

const code = (char: string) => "U+" + (char.codePointAt(0) ?? 0).toString(16).toUpperCase().padStart(4, "0");

function label(run: string[]): string {
  const kind = run.some((char) => DIRECTION.test(char)) ? "direction change" : "hidden";
  const names = [...new Set(run.map(code))];
  const shown = names.slice(0, 3).join(" ") + (names.length > 3 ? " and more" : "");
  return run.length === 1 ? `${kind} ${shown}` : `${kind} ${shown}, ${run.length} characters`;
}

export function pieces(text: string): Piece[] {
  const out: Piece[] = [];
  let at = 0;
  let run: string[] = [];
  const close = () => {
    if (run.length > 0) out.push({ text: label(run), hidden: run.length });
    run = [];
  };
  for (const match of text.matchAll(HIDDEN)) {
    if (match.index > at) {
      close();
      out.push({ text: text.slice(at, match.index), hidden: 0 });
    }
    run.push(match[0]);
    at = match.index + match[0].length;
  }
  close();
  if (at < text.length) out.push({ text: text.slice(at), hidden: 0 });
  return out;
}

/** Plain text with every hidden character replaced by its label, for places that cannot hold markup. */
export const visible = (text: string): string =>
  pieces(text)
    .map((piece) => (piece.hidden ? `[${piece.text}]` : piece.text))
    .join("");
