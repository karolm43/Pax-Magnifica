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
            <path d="M0 -41C-35 -41 -35 41 0 41S35 -41 0 -41Z" stroke="#e1ff9d" strokeWidth="11" fill="none" />
          </g>}
          {mark === "shard" && <g className={s.fall}>
            <path d="M-76 25L-38 49L0 37L38 49L76 25L52 76H-52Z" fill="#70421c" stroke="#ffcf71" strokeWidth="3" />
            <path d="M-17 -88L22 -68L36 -24L11 18L0 48L-31 6L-19 -32Z" fill="#f3a533" stroke="#fff1ac" strokeWidth="3" />
            <path d="M-17 -88L9 -21L-31 6L-19 -32Z" fill="#ffefac" /><path d="M9 -21L36 -24L0 48Z" fill="#9e4622" />
          </g>}
          {mark === "obsidian" && <>
            <g className={discarded ? s.discard : s.draw}>
              <image href={assetUrl("/player_area/cardback_secret.jpg")} x="-55" y="-80" width="110" height="160" />
            </g>
            <path className={s.fall} d="M40 -99L61 -55L-53 77L-26 13Z" fill="#110d23" stroke="#d2a1ff" strokeWidth="3" />
          </>}
          {mark === "silver" && <g className={s.fire}>
            <path d="M-5 -100C33 -52 -12 -38 37 -9L55 -37C94 37 35 82 0 82S-87 39 -44 -47Q-42 -15 -25 -15Q6 -50 -5 -100" fill="#82bbed" />
            <path d="M2 -41Q7 -9 36 7Q56 54 0 79Q-51 49 -28 -2L-15 17Z" fill="white" />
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
      <div className={s.caption}><strong>{title}</strong><span>{caption}</span></div>
    </div>
  );
}
