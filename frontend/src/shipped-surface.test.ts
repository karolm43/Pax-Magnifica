import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const read = (name: string) => readFileSync(fileURLToPath(new URL(name, import.meta.url)), "utf8");

/** Letters that only appear in Polish text; the shipped shell must read as English. */
const POLISH_DIACRITICS =
  /[\u0105\u0107\u0119\u0142\u0144\u00f3\u015b\u017a\u017c\u0104\u0106\u0118\u0141\u0143\u00d3\u015a\u0179\u017b]/;

describe("shipped surface", () => {
  const html = read("../index.html");
  const placeholder = read("../public/placeholder.svg");

  it("index.html ships without developer comments", () => {
    expect(html).not.toContain("<!--");
    expect(html).not.toContain("/*");
  });

  it("index.html is written in English", () => {
    expect(html).not.toMatch(POLISH_DIACRITICS);
  });

  it("index.html describes the game in English", () => {
    expect(html).toContain(
      "Custodian Engine — play Twilight Imperium 4th Edition with friends over your network or against bots.",
    );
  });

  it("placeholder.svg carries English text only", () => {
    expect(placeholder).not.toMatch(POLISH_DIACRITICS);
    expect(placeholder).toContain('aria-label="Image missing"');
    expect(placeholder).not.toContain("brak");
  });
});
