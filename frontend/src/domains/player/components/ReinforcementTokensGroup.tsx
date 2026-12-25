import { Group, GroupProps } from "@/ds";
import { assetUrl } from "@/shared/assets/resolveAsset";
import { getTokenImagePath } from "@/entities/lookup/tokens";
import { StackedTokenStrip, type StackedTokenStripProps, type TokenDescriptor } from "./StackedTokenStrip";

type Reinforcements = {
  breachTokensReinf?: number;
  sleeperTokensReinf?: number;
  ghostWormholesReinf?: string[];
  galvanizeTokensReinf?: number;
};

type TokenKind = { name: string; tokens: TokenDescriptor[]; strip?: Omit<StackedTokenStripProps, "tokens"> };

const copies = (count: number, src: string | null | undefined, alt: string): TokenDescriptor[] =>
  src ? Array.from({ length: count }, (_, key) => ({ key, src: assetUrl(src), alt })) : [];

/** The tokens only some factions have, as far as they are not on the board; a kind the player has none of is left out. */
export function reinforcementTokens({
  breachTokensReinf = 0,
  sleeperTokensReinf = 0,
  ghostWormholesReinf = [],
  galvanizeTokensReinf = 0,
}: Reinforcements): TokenKind[] {
  const kinds: TokenKind[] = [
    { name: "Breach tokens", tokens: copies(breachTokensReinf, "/tokens/token_breachActive.webp", "Breach Token") },
    { name: "Sleeper tokens", tokens: copies(sleeperTokensReinf, getTokenImagePath("sleeper"), "Sleeper Token") },
    {
      name: "Wormhole tokens",
      tokens: ghostWormholesReinf.flatMap((id, index) =>
        copies(1, getTokenImagePath(id), `${id} Token`).map((token) => ({ ...token, key: `${id}-${index}` })),
      ),
    },
    {
      name: "Galvanize tokens",
      tokens: copies(galvanizeTokensReinf, "/extra/marker_galvanize.png", "Galvanize Token"),
      strip: { horizontalSpacing: 18, verticalOffset: 10, tokenWidth: 24 },
    },
  ];
  return kinds.filter((kind) => kind.tokens.length > 0);
}

export function ReinforcementTokensGroup({
  breachTokensReinf,
  sleeperTokensReinf,
  ghostWormholesReinf,
  galvanizeTokensReinf,
  ...groupProps
}: Reinforcements & GroupProps) {
  const kinds = reinforcementTokens({ breachTokensReinf, sleeperTokensReinf, ghostWormholesReinf, galvanizeTokensReinf });
  if (kinds.length === 0) return null;
  return (
    <Group gap={0} wrap="wrap" align="flex-start" {...groupProps}>
      {kinds.map(({ name, tokens, strip }) => (
        <StackedTokenStrip key={name} tokens={tokens} {...strip} />
      ))}
    </Group>
  );
}
