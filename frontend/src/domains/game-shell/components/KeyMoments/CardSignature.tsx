import { useLayoutEffect, useRef, type CSSProperties } from "react";
import { PromissoryNote } from "@/domains/player/components/PromissoryNote";
import { assetUrl } from "@/shared/assets/resolveAsset";
import { clientRectToLayoutRect, layoutViewportSize } from "@/utils/layoutViewport";
import type { CardFxRecipe } from "./signatureFx";
import s from "./CardSignature.module.css";

type Props = {
  recipe: CardFxRecipe;
  player: string;
  other?: string;
  detail?: string;
  local?: boolean;
  preview?: boolean;
};

// Both relics can award a point. Use the same gold star and laurel in either
// case, including the still frame (relics_passive.py and relics_actions.py).
function Victory() {
  return (
    <g data-part="victory" fill="var(--ds-cta-hi)" stroke="var(--ds-cta-ink)" strokeWidth="2">
      <path d="M0 -36L10 -11L36 -10L16 7L22 34L0 19L-22 34L-16 7L-36 -10L-10 -11Z" />
      <path fill="white" stroke="none" d="M0 -29V1L-8 -10ZM0 1L28 -8L13 5Z" />
      {[-1, 1].map((side) => (
        <path key={side} transform={`scale(${side} 1)`}
          d="M5 46Q39 38 41 13Q49 0 46 -15Q33 -1 36 14L29 21L31 12Q18 20 21 31L15 34L16 27Q4 32 5 46Z" />
      ))}
    </g>
  );
}

const throne = "M-76 25L-38 49L0 37L38 49L76 25L52 76H-52Z";

/** Follow the local hand if it is visible. Never inspect a secret's identity:
 * the card may have left already, or belong to someone else. */
export function CardSignature({ recipe: { mark, ms }, player, other, detail, local, preview }: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const pact = mark === "darkPact" ? "dark_pact" : mark === "bloodPact" ? "blood_pact" : null;
  const discarded = detail === "discarded 1 secret objective";
  const roll = /^rolled (10|[1-9])$/.exec(detail ?? "")?.[1];
  useLayoutEffect(() => {
    if (!local || !ref.current) return;
    const anchor = pact
      ? document.querySelector(`[data-fx-note="${pact}"]`) ?? document.querySelector('[data-hand-tab="notes"]')
      : mark === "obsidian" ? document.querySelector('[data-hand-tab="secrets"]')
      : mark === "telepathic" ? document.querySelector('section[data-tutorial-id="own-strategy-card"]')
      : null;
    if (!anchor?.getClientRects().length) return;
    const rect = clientRectToLayoutRect(anchor.getBoundingClientRect());
    const { width, height } = layoutViewportSize();
    ref.current.style.left = `${Math.max(190, Math.min(width - 190, rect.left + rect.width / 2))}px`;
    ref.current.style.top = `${Math.max(145, Math.min(height - 145, rect.top + rect.height / 2 - (pact || mark === "obsidian" ? 108 : 0)))}px`;
  }, [local, mark, pact]);

  const title = {
    darkPact: "+1 TG each", bloodPact: "+4 votes", telepathic: "First in initiative",
    shard: "Shard of the Throne", alliance: "Yin Ascendant",
    obsidian: discarded ? "Secret discarded" : "Secret drawn",
    silver: "The Silver Flame", returnFrame: "Absolute Synergy",
  }[mark];
  const caption = {
    darkPact: [other, player].filter(Boolean).join("  ·  "),
    bloodPact: player, telepathic: player, obsidian: player,
    shard: other ? `${player} takes it from ${other}, +1 VP` : `${player} +1 VP`,
    alliance: detail?.replace(/^alliance: /, "") ?? player,
    silver: roll ? `${player} · ${roll === "10" ? "+1 VP" : "Home system purged"}` : player,
    returnFrame: `${player} · Card returned`,
  }[mark];
  return (
    <div ref={ref} className={s.stage} data-card-fx={mark} data-preview={preview || undefined}
      style={{ "--life": `${ms}ms` } as CSSProperties} role="status" aria-label={`${title}: ${caption}`}>
      <div className={s.art} aria-hidden="true" inert>
        <svg viewBox="-180 -105 360 210">
          <g className={s.halo} stroke="currentColor" fill="none">
            <circle r="82" strokeDasharray="1 6" strokeWidth="5" />
            <circle r="75" strokeDasharray="40 7" />
          </g>
          {pact && (mark === "darkPact" ? [-1, 1].map((side) => (
            <g key={side} transform={`scale(${side} 1)`}>
              <g className={s.coin}>
                <circle r="25" fill="#66371a" stroke="#ffca66" strokeWidth="4" />
                <path d="M-17 0L0 -18L17 0L0 18Z" fill="#ffb940" />
                <path d="M-12 0L0 -13V12Z" fill="#fff3ab" />
              </g>
            </g>
          )) : [-3,-1,1,3].map((i) => (
            <g key={i} transform={`translate(${i * 21} 0)`}>
              <path className={s.vote} d="M-16 0V-59L0 -78L16 -59V0Z" fill="#ae2345" stroke="#ffb29f" strokeWidth="2" />
            </g>
          )))}
          {mark === "telepathic" && <g className={s.fall}>
            <path fill="#123739" stroke="currentColor" strokeWidth="2" d="M-54 -81H40L54 -64V81H-54Z" />
            <path fill="none" stroke="#569985" d="M-44 -70H33L44 -59V70H-44Z" />
            <circle r="55" fill="#14251c" stroke="#d4ffa2" strokeWidth="5" />
            {/* Telepathic (cardLore.ts:517): the squadron banks with its lead pilot. */}
            <path fill="#e1ff9d" d="M0 -44L19 4L0 -8L-19 4Z M-24 -9L-8 32L-24 22L-40 32Z M24 -9L40 32L24 22L8 32Z" />
          </g>}
          {mark === "shard" && <>
            {other && <g data-part="empty-throne" transform="translate(-124 0)" stroke="currentColor" fill="none">
              <path d={throne} transform="translate(0 -14) scale(.54)" strokeWidth="5" opacity=".65" />
              <path d="M-22 -13H48M33 -26L49 -13L33 0" strokeWidth="5" />
            </g>}
            <g className={s.fall}>
              <path d={throne} fill="#70421c" stroke="#ffcf71" strokeWidth="3" />
              <path d="M-17 -88L22 -68L36 -24L11 18L0 48L-31 6L-19 -32Z" fill="#f3a533" stroke="#fff1ac" strokeWidth="3" />
              <path d="M-17 -88L9 -21L-31 6L-19 -32Z" fill="#ffefac" /><path d="M9 -21L36 -24L0 48Z" fill="#9e4622" />
            </g>
            <g transform="translate(127 0) scale(.84)"><g className={s.fall}><Victory /></g></g>
          </>}
          {mark === "obsidian" && <>
            <g className={discarded ? s.discard : s.draw}>
              <image href={assetUrl("/player_area/cardback_secret.jpg")} x="-55" y="-80" width="110" height="160" />
            </g>
            <path className={s.fall} d="M40 -99L61 -55L-53 77L-26 13Z" fill="#110d23" stroke="#d2a1ff" strokeWidth="3" />
          </>}
          {mark === "silver" && <g className={s.fire}>
            <path d="M-5 -100C33 -52 -12 -38 37 -9L55 -37C94 37 35 82 0 82S-87 39 -44 -47Q-42 -15 -25 -15Q6 -50 -5 -100" fill="#82bbed" />
            <path d="M2 -41Q7 -9 36 7Q56 54 0 79Q-51 49 -28 -2L-15 17Z" fill="white" />
            <g transform="translate(0 39)">
              {roll === "10" ? <Victory /> : roll && (
                // The purged home hex no longer exists on the map (cardLore.ts:863).
                <g data-part="broken-hex" fill="var(--ds-cta-ink)" stroke="var(--ds-cta-deep)" strokeWidth="3">
                  <path d="M-7 -40L-41 -20V19L-16 36L-2 8L-18 4L-4 -14Z" />
                  <path d="M7 -37L42 -19V21L4 42L12 3L-2 0L14 -15Z" />
                  <path fill="currentColor" stroke="none" d="M-14 -18A22 22 0 0 0 -15 20L-10 12L-27 6ZM14 -17A22 22 0 0 1 17 20L20 -2L9 -4Z" />
                </g>
              )}
            </g>
          </g>}
          {mark === "returnFrame" && <g className={s.discard}>
            <rect x="-55" y="-78" width="110" height="156" rx="8" fill="#144538" stroke="currentColor" strokeWidth="3" />
            <path d="M-32 0L0 -38L32 0L0 38Z" fill="none" stroke="#afffea" strokeWidth="8" />
          </g>}
          {mark === "alliance" && [-1, 1].map((side) => (
            <g key={side} transform={`scale(${side} 1)`}>
              <g className={s.join}>
                <path d="M0 -78L66 -58L57 25L0 85Z" fill="#432a26" stroke="#ffce78" strokeWidth="3" />
                <path d="M0 -55L48 -38L39 0L0 43L24 -24L0 -10Z" fill="#ffd786" />
              </g>
            </g>
          ))}
          <circle className={s.shock} r="61" fill="none" stroke="currentColor" strokeWidth="3" />
        </svg>
        {pact && <div className={s.note}><PromissoryNote promissoryNoteId={pact} showDetails={false} /></div>}
      </div>
    </div>
  );
}
