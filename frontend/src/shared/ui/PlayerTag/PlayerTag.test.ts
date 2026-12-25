import { readdirSync, readFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { expect, it } from "vitest";

/* `<Tech>` has a title and an icon too: a rule by the shape of the markup took the icon of a folded technology offer away. */
it("only a player's own mark loses its emblem in a sentence, no other titled chip its icon (T-0909)", () => {
  const src = resolve(__dirname, "../../..");
  const byShape = readdirSync(src, { recursive: true, encoding: "utf8" })
    .filter((file) => file.endsWith(".css"))
    .filter((file) => /\[title\]\s*>\s*\[aria-hidden/.test(readFileSync(join(src, file), "utf8")));
  expect(byShape).toEqual([]);
  expect(readFileSync(resolve(__dirname, "PlayerTag.module.css"), "utf8")).toContain("display: var(--player-emblem, grid)");
});
