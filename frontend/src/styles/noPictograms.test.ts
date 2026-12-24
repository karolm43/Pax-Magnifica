import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { describe, expect, it } from "vitest";

/**
 * T-0876 (user decision 77): the game reads as clean text. No icon, emoji,
 * pictogram or arrow inside or before a label, heading, sentence, list row
 * or log line; SVG icons stay on controls (buttons, tabs, menu items) and
 * game symbols stay where the symbol IS the value (a number beside a trade
 * good, a faction emblem, a unit sprite).
 *
 * This guard scans rendered strings, JSX text and CSS `content:` in
 * `frontend/src` for pictogram characters (emoji ranges, dingbats, arrows).
 * Comments, test files and dev pages are skipped. SVG icon components
 * cannot be judged by a character scan — the folder pass removed them from
 * text contexts by hand; this guard keeps the characters out permanently.
 */

/**
 * The one definition of the pictogram ranges (emoji, dingbats, misc
 * symbols/pictographs, arrows). The character regex and the escape decoder
 * both test against these ranges.
 */
const RANGES: ReadonlyArray<readonly [number, number]> = [
  [0x1f000, 0x1faff],
  [0x2300, 0x23ff],
  [0x25a0, 0x25ff],
  [0x2600, 0x27ff],
  [0x2900, 0x297f],
  [0x2b00, 0x2bff],
  [0x2190, 0x21ff],
  [0xfe0f, 0xfe0f],
];

const PICTOGRAM = new RegExp(
  `[${RANGES.map(([lo, hi]) => `\\u{${lo.toString(16)}}-\\u{${hi.toString(16)}}`).join("")}]`,
  "u",
);

const isPictogramCodePoint = (cp: number) =>
  RANGES.some(([lo, hi]) => cp >= lo && cp <= hi);

/**
 * The one whole-file skip: the title emoji lives in a designer-owned file
 * (T-0877/T-0878). Every other designer file carries no pictogram characters
 * in text, so the scan covers them like the rest (attempt 2, T-0876).
 */
const TICKET_EXCEPTIONS: Record<string, string> = {
  "pages/GameMapPage.tsx": "T-0877/T-0878 designer rework owns this file",
};

/** Whole-file skips with a reason: data, not hand-written UI text. */
const FILE_EXCEPTIONS: Record<string, string> = {
  "entities/data/dsCodex.ts": "card texts come from assets/, out of scope (T-0876)",
  "shared/audio/uiSounds.ts": "emoji-matching detector regex, never rendered",
};

/**
 * Lines allowed to carry a control glyph: a tick on the chosen option or an
 * arrow on a button/link. Keyed by file, then a substring that must be on
 * the same line (matched after comment stripping).
 */
const LINE_EXCEPTIONS: Record<string, string[]> = {
  "ds/forms.tsx": ["✓", "▾"], // tick on the selected ToggleChip + select arrow (controls)
  "domains/agenda/VoteStep.tsx": ["✓"], // tick on the picked option (control)
  "domains/setup/StartingTechChoice.tsx": ["✓"], // tick on the chosen card (control)
  "domains/setup/room/LobbyRoom.tsx": ["←", "→"], // back/start buttons (controls)
  "domains/network/LobbyBrowser.tsx": ["←"], // Main menu back link (control)
  "domains/network/LobbyBrowser.module.css": ["→"], // arrow on the solo button (control)
  "pages/public/codex/FactionCodexPage.tsx": ["←", "→"], // prev/next links (controls)
  "domains/setup/preview/FactionPreviewModal.tsx": ["←", "→"], // nav buttons (controls)
  "domains/setup/creator/LobbyCreator.module.css": ["←"], // back button (control)
  "domains/setup/creator/MiltyPreview.module.css": ["←"], // back button (control)
  "domains/setup/room/milty/MiltyDraft.module.css": ["✓"], // tick on the done chip (control)
  "domains/game-shell/components/StrategyCardTable/StrategyCardTable.tsx": ["▢"], // expand/collapse button (control)
  "domains/setup/room/SeatRow.tsx": ["◀", "▶"], // seat move buttons (controls)
  "domains/setup/preview/VoiceStrip.tsx": ["▶"], // play button (control)
  "domains/tabs/components/TabDropdownView.tsx": ["▾"], // current-tab fold mark on the button (control)
};

const LORE_FILES = new Set([
  "entities/lore/cardLore.ts",
  "entities/lore/paxLore.ts",
]);

function isOutOfScopePage(rel: string) {
  // Really skipped: dev-only pages (pages/Dev*) and the main-menu pages
  // (pages/home/*) — both out of scope for T-0876.
  return /^pages\/Dev/.test(rel) || rel.startsWith("pages/home/");
}

function sourceFiles(dir: string): { path: string; rel: string }[] {
  return readdirSync(dir).flatMap((name) => {
    const full = join(dir, name);
    if (name === "node_modules") return [];
    if (statSync(full).isDirectory()) return sourceFiles(full);
    if (/(^|\.)(test|spec)\.[tj]sx?$/.test(name)) return [];
    if (!/\.(ts|tsx|css)$/.test(name)) return [];
    const rel = full.slice(srcDir.length + 1).replace(/\\/g, "/");
    return [{ path: full, rel }];
  });
}

const srcDir = resolve(__dirname, "..");

/** Blank out block comments, keeping newlines so line numbers stay true. */
function stripBlockComments(text: string): string {
  return text.replace(/\/\*[\s\S]*?\*\//g, (m) => m.replace(/[^\n]/g, " "));
}

/** Cut a trailing `//` comment that starts outside any string on the line. */
function stripLineComment(line: string): string {
  let quote: string | null = null;
  for (let i = 0; i + 1 < line.length; i++) {
    const ch = line[i];
    if (quote) {
      if (ch === "\\") i++;
      else if (ch === quote) quote = null;
      continue;
    }
    if (ch === '"' || ch === "'" || ch === "`") quote = ch;
    else if (ch === "/" && line[i + 1] === "/") return line.slice(0, i);
  }
  return line;
}

interface Hit {
  rel: string;
  line: number;
  text: string;
}

/** Named entities that render a pictogram/arrow; numeric ones decode inline. */
const NAMED_ENTITIES: Record<string, number> = {
  rarr: 0x2192, larr: 0x2190, uarr: 0x2191, darr: 0x2193, harr: 0x2194,
  star: 0x2605, check: 0x2713, cross: 0x2717,
};

/**
 * Escaped pictograms hide from the character scan: JS `\u2192` / `\u{2192}`
 * (including surrogate pairs like `\ud83d\ude80`), HTML `&rarr;` / `&#8594;`
 * / `&#x2192;`, and CSS escapes in `content:`. Returns the first offending
 * escape found on the line, if any.
 */
export function findEscape(line: string, isCss: boolean): string | null {
  // Surrogate pair first: neither half alone is a pictogram code point.
  for (const match of line.matchAll(/\\u(d[89ab][0-9a-fA-F]{2})\\u(d[cdef][0-9a-fA-F]{2})/gi)) {
    const hi = parseInt(match[1] ?? "", 16);
    const lo = parseInt(match[2] ?? "", 16);
    const cp = 0x10000 + ((hi - 0xd800) << 10) + (lo - 0xdc00);
    if (isPictogramCodePoint(cp)) return match[0];
  }
  const patterns: { re: RegExp; radix: number | "named" }[] = [
    { re: /\\u\{([0-9a-fA-F]+)\}/g, radix: 16 },
    { re: /\\u([0-9a-fA-F]{4})/g, radix: 16 },
    { re: /&#x([0-9a-fA-F]+);/g, radix: 16 },
    { re: /&#(\d+);/g, radix: 10 },
    { re: /&([a-zA-Z]+);/g, radix: "named" },
  ];
  if (isCss) patterns.push({ re: /\\([0-9a-fA-F]{1,6})\s?/g, radix: 16 });
  for (const { re, radix } of patterns) {
    for (const match of line.matchAll(re)) {
      const raw = match[1];
      if (raw === undefined) continue;
      const cp = radix === "named" ? NAMED_ENTITIES[raw] : parseInt(raw, radix);
      if (cp !== undefined && isPictogramCodePoint(cp)) return match[0];
    }
  }
  return null;
}

function scanFile(path: string, rel: string): Hit[] {
  const raw = readFileSync(path, "utf8");
  const lines = stripBlockComments(raw).split("\n");
  const hits: Hit[] = [];
  const allowed = LINE_EXCEPTIONS[rel] ?? [];
  lines.forEach((rawLine, i) => {
    const isCss = rel.endsWith(".css");
    const line = isCss ? rawLine : stripLineComment(rawLine);
    if (isCss && !/content\s*:/.test(line)) return;
    // Take the exempt control glyphs out of the line first: an emoji sharing
    // the line is still caught. (An escape of an allowed glyph is not a
    // literal snippet, so it stays caught too.)
    const cleaned = allowed.reduce((acc, snippet) => acc.split(snippet).join(""), line);
    if (!PICTOGRAM.test(cleaned) && !findEscape(cleaned, isCss)) return;
    hits.push({ rel, line: i + 1, text: line.trim() });
  });
  return hits;
}

describe("no pictograms in text (T-0876)", () => {
  const files = sourceFiles(srcDir).filter(
    ({ rel }) =>
      !isOutOfScopePage(rel) &&
      !LORE_FILES.has(rel) &&
      !(rel in TICKET_EXCEPTIONS) &&
      !(rel in FILE_EXCEPTIONS),
  );

  it("no emoji, pictogram or arrow stands in a rendered string, JSX text or CSS content", () => {
    const hits = files.flatMap(({ path, rel }) => scanFile(path, rel));
    expect(
      hits.map((h) => `${h.rel}:${h.line} ${h.text}`),
      "pictograms in text (rules: no icon/emoji/arrow in labels, sentences or log lines; controls keep their glyphs)",
    ).toEqual([]);
  });

  it("the scan really covers the shipped surface", () => {
    // Guard against an empty walk silently passing (an empty-suite trap).
    expect(files.length).toBeGreaterThan(500);
    expect(files.some((f) => f.rel === "domains/map/components/FleetPoolWarning.tsx")).toBe(true);
  });
});

describe("findEscape (T-0876 attempt 3)", () => {
  const cases: Array<[string, boolean, string | null]> = [
    // JS escapes
    ['{"\\u2192"}', false, "\\u2192"],
    ['{"\\u{2192}"}', false, "\\u{2192}"],
    ['{"\\u{1F680}"}', false, "\\u{1F680}"],
    ['{"\\ud83d\\ude80"}', false, "\\ud83d\\ude80"],
    ['{"\\u00e9"}', false, null], // é is text, not a pictogram
    ['"plain label"', false, null],
    // HTML entities
    ["<span>&rarr;</span>", false, "&rarr;"],
    ["<span>&#8594;</span>", false, "&#8594;"],
    ["<span>&#x2192;</span>", false, "&#x2192;"],
    ["<span>&amp;</span>", false, null],
    // CSS content escapes (only on CSS lines)
    ['content: "\\2192 ";', true, "\\2192 "],
    ['content: "\\2192 ";', false, null],
    ['content: "\u2192";', true, null], // raw char is the character scan's job
  ];
  it.each(cases)("findEscape(%j, %s) → %j", (line, isCss, expected) => {
    expect(findEscape(line, isCss)).toBe(expected);
  });
});
