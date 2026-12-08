/**
 * Leader portraits: official sets ship a local image at `/leaders/<id>.webp`;
 * PAX leaders (Absol, Black Spectrum) keep it too. A source without art (or a
 * missing file, expected outside the repo) falls back as before — no portrait.
 */
const PORTRAIT_SOURCES: ReadonlySet<string> = new Set([
  "base",
  "pok",
  "thunders_edge",
  "absol",
  "black_spectrum",
]);

export const showLeader = (source: string) => PORTRAIT_SOURCES.has(source);
