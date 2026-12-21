/**
 * Short timing word for a hand card (T-0847, D3 of docs/plans/ui-sound-and-dock.md), from an
 * action card's `window` ("Action", "After ...", "When ...", "Before ...", "At the start of ...",
 * "At the end of ..."). Returns `null` when the window names none of these openings, or opens
 * with an ambiguous "At the start or end ..." (the card's full tag stays the fallback).
 */
export type TimingWord = "ACTION" | "AFTER" | "WHEN" | "BEFORE" | "START" | "END";

export function timingWord(window: string): TimingWord | null {
  const text = window.trim();
  if (!text) return null;
  if (/^at the (?:start or end|end or start)\b/i.test(text)) return null;
  if (/^action\b/i.test(text)) return "ACTION";
  if (/^after\b/i.test(text)) return "AFTER";
  if (/^when\b/i.test(text)) return "WHEN";
  if (/^before\b/i.test(text)) return "BEFORE";
  if (/^at the start\b/i.test(text)) return "START";
  if (/^at the end\b/i.test(text)) return "END";
  // A mid-sentence trigger ("During the agenda phase when an outcome would be resolved")
  // still names a WHEN window.
  if (/\bwhen\b/i.test(text)) return "WHEN";
  return null;
}
