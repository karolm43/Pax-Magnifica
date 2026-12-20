/*
 * T-0748 — shared paths, fixture-index reading and local fixture generation for the visual-approval
 * spec and its summary reporter.
 *
 * Plain ESM (`.mjs`), not TypeScript, so `npm run e2e:visual:fixtures` runs on Node >= 20 without a
 * type-stripping runtime; the typed surface lives in `visualFixtures.d.mts`.
 *
 * Fixture saves are local-only generated artefacts (git-ignored). `npm run e2e:visual:fixtures`
 * picks one local save per official window kind (the smallest variant from the official fuzz
 * `fuzz_reports/windows/official/index.json`) into `saves/official/`, ready for `--seed-saves`.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
export const REPO = path.resolve(HERE, "../../..");
export const BASELINES = path.join(HERE, "__baselines__");
const VISUAL_SAVES = path.join(HERE, "saves");
const SAVES_INDEX = path.join(VISUAL_SAVES, "official", "index.json");

const SOURCE_INDEX = path.join(REPO, "fuzz_reports", "windows", "official", "index.json");
const MAX_FIXTURE_BYTES = 15 * 1024 * 1024;

/**
 * All setup-related keys render the same legacy "Game setup" dialog (`setup.stage !== "HOME"`):
 * keep one representative (`setup=CUSTODIANS`) instead of six byte-identical shots.
 */
const SKIPPED_DUPLICATE_KEYS = new Set([
  "setup=OBJECTIVES",
  "setup=SECRETS",
  "pendingWindow=REACTION|setup=CUSTODIANS",
  "pendingWindow=REACTION|setup=OBJECTIVES",
  "pendingWindow=REACTION|setup=SECRETS",
]);

/** Filesystem-safe baseline name; matches Playwright's own snapshot filename sanitisation. */
export function slugFor(key) {
  return key.replace(/[^A-Za-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
}

function parseFixtures(keys) {
  const fixtures = Object.entries(keys).map(([key, entry]) => {
    const file = entry.files?.[0];
    if (!file) throw new Error(`visual fixture index: "${key}" has no save file`);
    return { key, file };
  });
  const slugs = new Set(fixtures.map((fixture) => slugFor(fixture.key)));
  if (slugs.size !== fixtures.length) throw new Error("visual fixture index: duplicate baseline slugs");
  return fixtures;
}

export function fixtureState() {
  if (!fs.existsSync(SAVES_INDEX)) return { fixtures: [], indexPresent: false };
  const doc = JSON.parse(fs.readFileSync(SAVES_INDEX, "utf8"));
  return { fixtures: parseFixtures(doc.keys ?? {}), indexPresent: true };
}

export function readFixtures() {
  return fixtureState().fixtures;
}

function sourceFiles(entry) {
  const names = new Set();
  for (const name of entry.files ?? []) names.add(name);
  for (const variant of entry.variants ?? []) {
    if (variant.file) names.add(variant.file);
  }
  return [...names];
}

/** Recreates `saves/official/index.json` and its `.db` files from the official fuzz catalogue. */
export function generateFixtures() {
  if (!fs.existsSync(SOURCE_INDEX)) {
    throw new Error(
      `visual fixtures: official window catalogue is missing at ${path.relative(REPO, SOURCE_INDEX)}; ` +
        "generate it first with the official fuzz --dump-windows command (docs/audit/2026-12-09/FUZZ_OFFICIAL.md)",
    );
  }
  const doc = JSON.parse(fs.readFileSync(SOURCE_INDEX, "utf8"));
  const sourceDir = path.dirname(SOURCE_INDEX);
  const keys = {};
  let total = 0;
  for (const [key, entry] of Object.entries(doc.keys ?? {})) {
    if (SKIPPED_DUPLICATE_KEYS.has(key)) continue;
    const candidates = sourceFiles(entry)
      .map((file) => ({ file, size: fs.statSync(path.join(sourceDir, file)).size }))
      .sort((a, b) => a.size - b.size || a.file.localeCompare(b.file));
    const best = candidates[0];
    if (best === undefined) throw new Error(`visual fixtures: source key "${key}" has no save file`);
    keys[key] = { files: [best.file] };
    total += best.size;
  }
  if (Object.keys(keys).length === 0) throw new Error("visual fixtures: source index has no keys");
  parseFixtures(keys);
  if (total > MAX_FIXTURE_BYTES) {
    throw new Error(`visual fixtures: ${total} bytes exceeds the 15 MB fixture cap`);
  }

  const destDir = path.dirname(SAVES_INDEX);
  fs.mkdirSync(destDir, { recursive: true });
  const wanted = new Set(
    Object.values(keys)
      .map((entry) => entry.files[0])
      .filter((name) => name !== undefined),
  );
  for (const name of fs.readdirSync(destDir)) {
    if (name.endsWith(".db") && !wanted.has(name)) {
      fs.rmSync(path.join(destDir, name), { force: true });
    }
  }
  for (const name of wanted) {
    const from = path.join(sourceDir, name);
    const to = path.join(destDir, name);
    if (!fs.existsSync(to) || fs.statSync(to).size !== fs.statSync(from).size) {
      fs.copyFileSync(from, to);
    }
  }
  fs.writeFileSync(
    SAVES_INDEX,
    `${JSON.stringify(
      {
        _comment:
          "T-0748: one official save per decision-window kind (smallest variant from fuzz_reports/windows/official/index.json; setup=CUSTODIANS represents the shared legacy Game setup dialog). Local-only fixture copy, git-ignored; generated by npm run e2e:visual:fixtures.",
        content: "official",
        keys,
      },
      null,
      1,
    )}\n`,
    "utf8",
  );
  console.log(
    `[visual-fixtures] ${Object.keys(keys).length} saves, ${total} bytes -> ${path.relative(REPO, SAVES_INDEX)}`,
  );
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  generateFixtures();
}
