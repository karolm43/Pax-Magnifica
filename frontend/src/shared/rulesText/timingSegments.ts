/*
 * A card's rules text is prose with timing windows written into it. Two shapes exist:
 *
 * - the window on its own line, ending with a colon ("After a planet is readied during the action
 *   phase:"), the shape the data field `abilityWindow` holds for most components;
 * - the window opening the paragraph as an ordinary clause ("At the start of a space combat, …" /
 *   "When you are the defender you may …"), the shape PAX texts use when they have no single field.
 *
 * Both are the same thing to a player - when the ability may be used - so both are printed in the
 * window style. A card whose own field already prints the window gets only the explicit window
 * lines highlighted: its prose ("During this invasion, …") is prose. A card without a printed
 * window field uses the prose timing as its window (2RAM, Claire Gibson, unit abilities; T-0232).
 *
 * The field is dropped when the text already prints the same window (Trrakan Aun Zulok repeats it,
 * T-0210 left Claire Gibson and 2RAM without a field), so no window is printed twice.
 */

/** One printable run of a rules text: a window line, a leading timing clause, or prose. */
export type RulesSegment = { kind: "text" | "window" | "clause"; text: string };

/**
 * Openers that make a timing window (RULES.md 54: when/after/before/during/at the end…). The
 * phrase must open the line - "if you do, when your ships…" inside a sentence is prose.
 */
const TIMING_OPENER =
  /^(when|whenever|after|before|during|at the start|at the beginning|at the end|at any time|once per)\b/i;

/** "ACTION:" is its own phrase; "Action cards are adjusted as follows:" is not a window. */
const ACTION_LINE = /^action\s*:$/i;

/** The same, at the head of a paragraph: "ACTION: Commit up to 3 infantry…". */
const ACTION_CLAUSE = /^action\s*:/i;

/**
 * Anaphoric openings ("When you do, remove…" / "After you do so, …") point back at an earlier
 * effect; they name no timing window of their own.
 */
const ANAPHOR = /^(?:when|whenever|after|before)\s+(?:you|they|that player|each player|it)\s+do(?: so)?\b/i;

/** A clause ends at its comma/colon ("At the start of a space combat," / "When you cast votes:"). */
const CLAUSE_BREAK = /[,;:]/;

/**
 * …or, when the card has no comma, where the effect starts ("When you are the defender you may…").
 * Only permission words: they never belong to the trigger itself, so the cut cannot land early.
 */
const EFFECT_START =
  /\b(?:you|that player|they|each player|the active player|players)\s+(?:may|can|cannot|must)\b/i;

/** The window of one line, or null when the line is prose. A window is the line up to its colon. */
export function timingWindowOf(line: string): string | null {
  const trimmed = line.trim();
  if (!trimmed.endsWith(":")) return null;
  const opens = ACTION_LINE.test(trimmed) || TIMING_OPENER.test(trimmed);
  return opens ? trimmed : null;
}

/**
 * The timing clause that opens a paragraph ("At the start of a space combat,"), or null. Only the
 * paragraph's own opening counts: a timing phrase later in a sentence is prose.
 */
export function proseClauseOf(line: string): string | null {
  const trimmed = line.trim();
  if (!trimmed || timingWindowOf(trimmed)) return null;

  // "ACTION: Commit…" - the phrase is the window, the effect follows on the same line.
  const action = ACTION_CLAUSE.exec(trimmed);
  if (action) return action[0].trim();

  if (!TIMING_OPENER.test(trimmed) || ANAPHOR.test(trimmed)) return null;

  const ends: number[] = [];
  const comma = CLAUSE_BREAK.exec(trimmed);
  if (comma) ends.push(comma.index + 1);
  const effect = EFFECT_START.exec(trimmed);
  if (effect) ends.push(effect.index);
  if (!ends.length) return null;

  const clause = trimmed.slice(0, Math.min(...ends)).trim();
  const opener = TIMING_OPENER.exec(trimmed)?.[0].length ?? 0;
  return clause.length > opener ? clause : null;
}

/** Comparison key for the header window and a window found in the text. */
function windowKey(value: string): string {
  return value
    .trim()
    .replace(/\s+/g, " ")
    .replace(/[\s,;:.]+$/, "")
    .toLowerCase();
}

/** Whether the text starts with this window, the effect following on the same line. */
function opensWithWindow(text: string, header: string): boolean {
  const key = windowKey(header);
  // A one-word header ("Action", "Combat") is a category, not a phrase that can open a sentence;
  // "Action cards are adjusted as follows:" must not be read as the "Action" window.
  if (key.split(" ").length < 3) return false;
  const flat = text.replace(/\s+/g, " ").trim().toLowerCase();
  if (!flat.startsWith(key)) return false;
  const rest = flat.slice(key.length);
  return rest === "" || !/[a-z0-9]/.test(rest[0]);
}

/**
 * Splits a rules text into prose, window lines and leading clauses. Set `clauses: false` for a card
 * whose own window field is printed: then its prose is prose (T-0232 fix round).
 *
 * Prose keeps its line breaks (renderers print it with `white-space: pre-line`). Whitespace that
 * belongs to the line break after a window is dropped, because a window is printed on a line of its
 * own; the break before a window is kept, so an inline renderer still has a space there.
 */
export function splitTimingSegments(
  text: string | null | undefined,
  { clauses = true }: { clauses?: boolean } = {},
): RulesSegment[] {
  if (!text) return [];
  const lines = text.split("\n");
  const raw: RulesSegment[] = [];

  lines.forEach((line, index) => {
    const parts: RulesSegment[] = [];
    const window = timingWindowOf(line);
    const clause = window || !clauses ? null : proseClauseOf(line);
    if (window) {
      parts.push({ kind: "window", text: window });
    } else if (clause) {
      parts.push({ kind: "clause", text: clause });
      parts.push({ kind: "text", text: line.trim().slice(clause.length) });
    } else {
      parts.push({ kind: "text", text: line });
    }
    // Every line but the last keeps its break, so a clause stays inside its own sentence.
    if (index < lines.length - 1) {
      const tail = parts[parts.length - 1];
      if (tail.kind === "text") tail.text += "\n";
      else parts.push({ kind: "text", text: "\n" });
    }
    raw.push(...parts);
  });

  const merged: RulesSegment[] = [];
  for (const part of raw) {
    const last = merged[merged.length - 1];
    if (part.kind === "text" && last?.kind === "text") last.text += part.text;
    else merged.push({ ...part });
  }

  // The window's block already ends its line: drop the break that follows it, and the text's own
  // outer whitespace. The break before a window stays - that is the separator inline renderers use.
  merged.forEach((segment, index) => {
    if (segment.kind !== "text") return;
    const before = merged[index - 1];
    if (!before || before.kind === "window") segment.text = segment.text.replace(/^\s+/, "");
    if (index === merged.length - 1) segment.text = segment.text.replace(/\s+$/, "");
  });

  return merged.filter((segment) => segment.kind !== "text" || segment.text);
}

/** The component's own window field, unless its text already prints the same window. */
export function headerWindow(
  timing: string | null | undefined,
  text: string | null | undefined,
): string | null {
  const header = timing?.trim();
  if (!header) return null;
  const key = windowKey(header);
  const repeated = splitTimingSegments(text).some(
    (segment) => segment.kind !== "text" && windowKey(segment.text) === key,
  );
  const opens = text ? opensWithWindow(text, header) : false;
  return repeated || opens ? null : header;
}

/**
 * Header window first (when the text does not already hold it), then the text's own segments.
 * Prose clauses are read as windows only for a card that prints no header window of its own.
 */
export function rulesSegments(
  timing: string | null | undefined,
  text: string | null | undefined,
): RulesSegment[] {
  const header = headerWindow(timing, text);
  const segments = splitTimingSegments(text, { clauses: header === null });
  return header ? [{ kind: "window", text: header }, ...segments] : segments;
}
