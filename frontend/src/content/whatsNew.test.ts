/**
 * "What's new" content and seen state (T-0483, attempt 2): entries are real,
 * dated, newest-first and in player language, and the per-entry seen marker
 * in localStorage drives the menu's unseen flag — including when storage is
 * unavailable, and for a new entry carrying an already-seen date.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  WHATS_NEW_ENTRIES,
  WHATS_NEW_SEEN_KEY,
  formatWhatsNewDate,
  hasUnseenWhatsNew,
  latestWhatsNewDate,
  markWhatsNewSeen,
  readSeenWhatsNewIds,
} from "./whatsNew";

const ALLOWED_HREF_PREFIXES = ["/codex", "/rules", "/library", "/round"];

function isRealCalendarDate(date: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) return false;
  return new Date(`${date}T00:00:00Z`).toISOString().slice(0, 10) === date;
}

describe("whatsNew entries", () => {
  it("seeds 8-12 entries, newest first, with valid dates and player language", () => {
    expect(WHATS_NEW_ENTRIES.length).toBeGreaterThanOrEqual(8);
    expect(WHATS_NEW_ENTRIES.length).toBeLessThanOrEqual(12);

    const ids = WHATS_NEW_ENTRIES.map((entry) => entry.id);
    expect(new Set(ids).size).toBe(ids.length);
    expect(ids.every((id) => id.trim() !== "")).toBe(true);

    for (let i = 0; i < WHATS_NEW_ENTRIES.length; i += 1) {
      const entry = WHATS_NEW_ENTRIES[i];
      expect(isRealCalendarDate(entry.date), entry.date).toBe(true);
      expect(entry.title.trim()).not.toBe("");
      expect(entry.body.trim()).not.toBe("");
      // 1-3 plain sentences, no developer artefacts.
      const sentences = entry.body.match(/[^.!?]+[.!?]/g) ?? [];
      expect(sentences.length, entry.title).toBeGreaterThanOrEqual(1);
      expect(sentences.length, entry.title).toBeLessThanOrEqual(3);
      expect(`${entry.title} ${entry.body}`).not.toMatch(/T-\d{4}/);
      expect(`${entry.title} ${entry.body}`).not.toMatch(/[\w/]+\.(tsx?|css)\b/);
      expect(`${entry.title} ${entry.body}`).not.toMatch(/\bsrc\//);
      if (i > 0) {
        expect(entry.date <= WHATS_NEW_ENTRIES[i - 1].date).toBe(true);
      }
    }
    expect(latestWhatsNewDate()).toBe(WHATS_NEW_ENTRIES[0].date);
  });

  it("only links to known in-app route prefixes", () => {
    for (const entry of WHATS_NEW_ENTRIES) {
      if (!entry.href) continue;
      expect(entry.href).not.toMatch(/^https?:/);
      const known = ALLOWED_HREF_PREFIXES.some(
        (prefix) => entry.href === prefix || entry.href!.startsWith(`${prefix}/`),
      );
      expect(known, `${entry.title} -> ${entry.href}`).toBe(true);
    }
  });

  it("describes the new reaction window timing (54.11)", () => {
    const entry = WHATS_NEW_ENTRIES.find((e) => e.id === "reaction-window-timing");
    expect(entry, "reaction-window-timing entry").toBeDefined();
    expect(entry!.date).toBe("2026-12-23");
    expect(entry!.body).toMatch(/alone against bots[^.]*waits until you play or pass/);
    expect(entry!.body).toMatch(/hidden random moment/);
    expect(entry!.body).toMatch(/Use one shield and wait/);
    expect(entry!.body).toMatch(/Quick windows and bluff settings are gone/);
    // The 2026-12-11 entry is history: it says it was superseded.
    const old = WHATS_NEW_ENTRIES.find((e) => e.id === "reaction-windows");
    expect(old!.body).toMatch(/Superseded on 2026-12-23/);
  });

  it("formats dates readably for players", () => {
    expect(formatWhatsNewDate("2026-12-13")).toBe("13 Dec 2026");
    expect(formatWhatsNewDate("2026-12-09")).toBe("9 Dec 2026");
    expect(formatWhatsNewDate("2026-01-01")).toBe("1 Jan 2026");
  });
});

describe("whatsNew seen state", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  afterEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
  });

  it("flags unseen news until every entry id is marked seen", () => {
    expect(readSeenWhatsNewIds()).toEqual([]);
    expect(hasUnseenWhatsNew()).toBe(true);

    markWhatsNewSeen();
    expect(JSON.parse(localStorage.getItem(WHATS_NEW_SEEN_KEY)!)).toEqual(
      WHATS_NEW_ENTRIES.map((entry) => entry.id),
    );
    expect(readSeenWhatsNewIds()).toEqual(WHATS_NEW_ENTRIES.map((entry) => entry.id));
    expect(hasUnseenWhatsNew()).toBe(false);
  });

  it("still flags a new entry whose date was already seen (per-id marker)", () => {
    // Everything seen except the newest entry — same date as the rest of the
    // newest block, so a date-based marker would wrongly hide the dot.
    const [newest, ...rest] = WHATS_NEW_ENTRIES;
    markWhatsNewSeen(rest.map((entry) => entry.id));
    expect(newest.date).toBe(latestWhatsNewDate());
    expect(hasUnseenWhatsNew()).toBe(true);

    markWhatsNewSeen([newest.id]);
    expect(hasUnseenWhatsNew()).toBe(false);
  });

  it("migrates a legacy seen-through date to the entries up to it", () => {
    localStorage.setItem(WHATS_NEW_SEEN_KEY, "2000-01-01");
    expect(readSeenWhatsNewIds()).toEqual([]);
    expect(hasUnseenWhatsNew()).toBe(true);

    localStorage.setItem(WHATS_NEW_SEEN_KEY, latestWhatsNewDate());
    expect(readSeenWhatsNewIds()).toEqual(WHATS_NEW_ENTRIES.map((entry) => entry.id));
    expect(hasUnseenWhatsNew()).toBe(false);
  });

  it("treats malformed stored values as nothing seen", () => {
    localStorage.setItem(WHATS_NEW_SEEN_KEY, "not-json");
    expect(readSeenWhatsNewIds()).toEqual([]);
    expect(hasUnseenWhatsNew()).toBe(true);

    localStorage.setItem(WHATS_NEW_SEEN_KEY, "2026-02-31");
    expect(readSeenWhatsNewIds()).toEqual([]);
    expect(hasUnseenWhatsNew()).toBe(true);

    localStorage.setItem(WHATS_NEW_SEEN_KEY, JSON.stringify([42, null, "no-such-entry"]));
    expect(readSeenWhatsNewIds()).toEqual([]);
    expect(hasUnseenWhatsNew()).toBe(true);
  });

  it("never throws when storage is unavailable", () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => undefined);
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("storage unavailable");
    });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("storage unavailable");
    });

    expect(readSeenWhatsNewIds()).toEqual([]);
    expect(hasUnseenWhatsNew()).toBe(true);
    expect(() => markWhatsNewSeen()).not.toThrow();
    expect(warn).toHaveBeenCalled();
  });
});
