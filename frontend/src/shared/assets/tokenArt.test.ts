import { fireEvent, render } from "@testing-library/react";
import { createElement } from "react";
import { describe, expect, it } from "vitest";
import manifest from "./assetManifest.json";
import { PLACEHOLDER_URL } from "./resolveAsset";
import { tokenArt, tokenArtFallbackUrl, tokenArtHref, tokenArtNatural, tokenArtUrl } from "./tokenArt";
import { TOKEN_SIZES } from "./tokenSizes.generated";

describe("tokenArt", () => {
  it("returns the sharper copy when the manifest has it, whatever the extension asked for", () => {
    expect(tokenArtUrl("/tokens/token_custodian.png")).toBe("/static/tokens_hd/tokens/token_custodian.webp");
    expect(tokenArtUrl("/tokens/token_frontier.webp")).toBe("/static/tokens_hd/tokens/token_frontier.webp");
    expect(tokenArtUrl("/planet_cards/pc_attribute_combo_CHI.png")).toBe(
      "/static/tokens_hd/planet_cards/pc_attribute_combo_CHI.webp",
    );
  });

  it("returns the original, without a size, when there is no sharper copy", () => {
    const art = tokenArtNatural("/tokens/token_dmz_large.png");
    expect(art.src).toBe("/static/tokens/token_dmz_large.png");
    expect(art.width).toBeUndefined();
    expect(art.height).toBeUndefined();
    expect(tokenArtUrl("/tokens/no_such_token.png")).toBe(PLACEHOLDER_URL);
  });

  it("gives a natural-size token the size of its original, and no size where CSS sets it", () => {
    expect(tokenArtNatural("/command_token/command_blu.png")).toMatchObject({ width: 85, height: 75 });
    expect(tokenArtNatural("/tokens/token_speaker.png")).toMatchObject({ width: 185, height: 118 });
    expect(tokenArt("/tokens/token_speaker.png")).not.toHaveProperty("width");
  });

  it("maps a failed sharper copy to its original, once", () => {
    expect(tokenArtFallbackUrl("/static/tokens_hd/tokens/token_custodian.webp")).toBe(
      "/static/tokens/token_custodian.png",
    );
    expect(tokenArtFallbackUrl("/static/tokens/token_custodian.png")).toBeNull();
    expect(tokenArtFallbackUrl(null)).toBeNull();
  });

  it.each([
    ["img", "src", () => createElement("img", tokenArt("/tokens/token_custodian.png"))],
    ["image", "href", () => createElement("svg", null, createElement("image", tokenArtHref("/tokens/token_custodian.png")))],
  ])("an <%s> draws the original after an error, and a second error changes nothing", (tag, attribute, element) => {
    const image = render(element()).container.querySelector(tag)!;
    expect(image).toHaveAttribute(attribute, "/static/tokens_hd/tokens/token_custodian.webp");
    fireEvent.error(image);
    expect(image).toHaveAttribute(attribute, "/static/tokens/token_custodian.png");
    fireEvent.error(image);
    expect(image).toHaveAttribute(attribute, "/static/tokens/token_custodian.png");
  });

  it("knows the original size of every sharper copy in the manifest", () => {
    const copies = manifest.paths
      .filter((path) => path.startsWith("tokens_hd/"))
      .map((path) => path.replace(/^tokens_hd\/(.+)\.webp$/, "$1"));
    expect(copies.length).toBeGreaterThan(400);
    expect(copies.filter((stem) => !TOKEN_SIZES[stem])).toEqual([]);
  });
});
