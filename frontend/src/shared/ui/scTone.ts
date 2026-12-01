/**
 * Strategy card initiative -> its signal colour triplet (CSS variable, comma-separated).
 * The one copy: strategy pickers, the card table and event chips all read it from here.
 */
export const SC_TONE: Record<number, string> = {
  1: "var(--gd-red)",
  2: "var(--gd-orange)",
  3: "var(--gd-yellow)",
  4: "var(--gd-green)",
  5: "var(--gd-teal)",
  6: "var(--gd-cyan)",
  7: "var(--gd-blue)",
  8: "var(--gd-purple)",
};
