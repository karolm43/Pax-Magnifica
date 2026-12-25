import { afterEach, expect, it } from "vitest";
import { setVariantData } from "@/entities/lookup/variantData";
import { hintFor } from "./Named";

afterEach(() => setVariantData(null));

it("the hover of a promissory note has the text of the variant in play (T-0909)", () => {
  const official = hintFor("promissory", "favor")?.lines;
  setVariantData({
    variants: ["pax"],
    badges: {},
    decks: {},
    entries: { promissory_notes: { favor: { text: "PAX favor." }, "<color>_ps": { text: "PAX: the <color> player." } } },
  });
  expect(hintFor("promissory", "favor")).toMatchObject({ name: "Political Favor", lines: ["PAX favor."] });
  expect(hintFor("promissory", "red_ps")).toMatchObject({ name: "Political Secret", lines: ["PAX: the Red player."] });
  setVariantData(null);
  expect(hintFor("promissory", "favor")?.lines).toEqual(official);
});
