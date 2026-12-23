/**
 * Player-facing "What's new" entries (T-0483), newest first.
 *
 * Hand-written as part of each block, checked against the running code (not
 * just the developer log), in plain player language: no file names, no ticket
 * ids, no invented features. Dates are ISO (`YYYY-MM-DD`) for sorting and the
 * machine-readable `<time dateTime>`; the page shows them readably via
 * `formatWhatsNewDate`. The array stays sorted newest first.
 *
 * Seen state is per-entry: localStorage holds the ids of the entries this
 * browser has seen, so a new entry raises the menu dot even when it carries
 * a date that was already seen. A legacy seen-through date (the first
 * version's marker) migrates to the ids of everything up to that date.
 */
export interface WhatsNewEntry {
  /** Stable id of the entry (seen state is tracked per id). */
  id: string;
  /** ISO date (`YYYY-MM-DD`) of the change. */
  date: string;
  /** Short headline. */
  title: string;
  /** One to three plain sentences for players. */
  body: string;
  /** Optional in-app destination (`/codex`, `/library`, `/rules`, `/round`). */
  href?: string;
}

export const WHATS_NEW_ENTRIES: readonly WhatsNewEntry[] = [
  {
    id: "reaction-window-timing",
    date: "2026-12-23",
    title: "Reaction windows wait for you, or close on their own",
    body: "Playing alone against bots, a reaction window now waits until you play or pass — take your time. With other people it closes by itself at a hidden random moment, so nobody can tell from its length who holds a card, and the game does not get longer. Every “Use one shield and wait” gives the others their own chance for Direct Hit, also the second one in the same round, the old window-length, Quick windows and bluff settings are gone, and a server restart is needed to pick this up.",
  },
  {
    id: "reference-pages",
    date: "2026-12-13",
    title: "Reference pages have their own addresses",
    body: "The Faction Codex, the Components library, “How a round works” and this news page can now be opened, bookmarked and shared as web pages. They open as their own pages whether or not a game is running.",
    href: "/codex",
  },
  {
    id: "your-saga",
    date: "2026-12-13",
    title: "Your saga on the home screen",
    body: "Your most recent game now greets you on the home screen as a saga cover, built from your newest saved game's public story. It shows the chapter, the standings and the moments that mattered most — no need to load the save just to peek at it.",
  },
  {
    id: "lobby-browser",
    date: "2026-12-13",
    title: "Find, filter and watch games in the lobby",
    body: "The lobby browser now separates open games, your games and games you can watch, with search and filters. Watching is read-only: you can follow a game without taking a seat at the table.",
  },
  {
    id: "transmission-hero",
    date: "2026-12-13",
    title: "An incoming transmission on the home screen",
    body: "The home screen opens with a faction transmission: a portrait, a quote that types out, and — for many factions — a voice line you can play. Links below the hero lead to the rules, the codex and the round guide.",
  },
  {
    id: "lobby-room",
    date: "2026-12-13",
    title: "Set up the lobby room together",
    body: "In a multiplayer lobby, the host's game settings are shared live with everyone at the table, and every seat is visible before the game starts. The host can start only once everyone is ready.",
  },
  {
    id: "victory-target",
    date: "2026-12-13",
    title: "Choose how long the game lasts",
    body: "When you host, you can now set the victory target to 10, 12 or 14 points. You can also fix who speaks first instead of leaving it to chance.",
    href: "/rules",
  },
  {
    id: "undo-and-faction-deal",
    date: "2026-12-13",
    title: "More say in how your game starts",
    body: "Hosts can decide who may undo moves — everyone, only the host, or nobody. Factions can also be dealt two per seat, so each player picks one of the pair.",
  },
  {
    id: "window-layout",
    date: "2026-12-12",
    title: "Windows stay out of each other’s way",
    body: "Decision windows no longer pile on top of each other: only the newest one shows, and the rest wait as pills until it closes. Windows also stay below the top bar, and a “What just happened” list in decision windows and reaction banners shows the last public moves.",
  },
  {
    id: "reaction-windows",
    date: "2026-12-11",
    title: "Reaction windows are quicker and fairer",
    body: "Reaction windows no longer wait out their full length once everyone has passed: they close at once after manual passes, or at the latest bluff moment when automatic passes are involved. While a window is open, other players see only a neutral waiting line — and when it closes, the activity feed lists who passed, all at once. (Superseded on 2026-12-23: see the entry above.)",
  },
  {
    id: "try-it",
    date: "2026-12-09",
    title: "Try a card before you play it for real",
    body: "Cards and faction abilities with a ready-made practice game now carry a “Try it” button in the Components library. It opens that practice game at the moment the card matters, so you can try it yourself.",
    href: "/library",
  },
];

/** localStorage key holding the JSON list of seen entry ids. */
export const WHATS_NEW_SEEN_KEY = "ti4_whatsNewSeenThrough";

const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;

/** The newest entry date, or an empty string when there are no entries. */
export function latestWhatsNewDate(): string {
  let latest = "";
  for (const entry of WHATS_NEW_ENTRIES) {
    if (entry.date > latest) latest = entry.date;
  }
  return latest;
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** A readable date for an ISO entry date ("2026-12-13" -> "13 Dec 2026"). */
export function formatWhatsNewDate(date: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(date);
  if (!match) return date;
  const [, year, month, day] = match;
  const monthName = MONTHS[Number(month) - 1];
  return monthName ? `${Number(day)} ${monthName} ${year}` : date;
}

/** Whether `value` is a real calendar date in ISO shape. */
function isRealIsoDate(value: string): boolean {
  return (
    ISO_DATE.test(value) &&
    !Number.isNaN(Date.parse(value)) &&
    new Date(`${value}T00:00:00Z`).toISOString().slice(0, 10) === value
  );
}

/**
 * The ids this browser has seen: the stored JSON list, pruned to entries that
 * still exist. A legacy seen-through date migrates to every entry up to that
 * date. Missing, malformed or unavailable storage reads as "nothing seen".
 */
export function readSeenWhatsNewIds(): string[] {
  try {
    const stored = localStorage.getItem(WHATS_NEW_SEEN_KEY);
    if (!stored) return [];
    try {
      const parsed = JSON.parse(stored) as unknown;
      if (Array.isArray(parsed)) {
        const known = new Set(WHATS_NEW_ENTRIES.map((entry) => entry.id));
        return parsed.filter((id): id is string => typeof id === "string" && known.has(id));
      }
    } catch {
      // Not JSON: fall through to the legacy date check below.
    }
    if (isRealIsoDate(stored)) {
      return WHATS_NEW_ENTRIES.filter((entry) => entry.date <= stored).map((entry) => entry.id);
    }
    return [];
  } catch {
    return [];
  }
}

/** Marks the given entries (by default all of them) as seen in this browser. */
export function markWhatsNewSeen(ids: readonly string[] = WHATS_NEW_ENTRIES.map((e) => e.id)): void {
  try {
    const known = new Set(WHATS_NEW_ENTRIES.map((entry) => entry.id));
    const seen = [...new Set([...readSeenWhatsNewIds(), ...ids.filter((id) => known.has(id))])];
    localStorage.setItem(WHATS_NEW_SEEN_KEY, JSON.stringify(seen));
  } catch (error) {
    console.warn("Failed to save seen news to localStorage:", error);
  }
}

/** Whether any entry has not been seen in this browser yet. */
export function hasUnseenWhatsNew(): boolean {
  const seen = new Set(readSeenWhatsNewIds());
  return WHATS_NEW_ENTRIES.some((entry) => !seen.has(entry.id));
}
