import { useEffect, useRef } from "react";
import { create } from "zustand";

/** The viewer drags a card from the hand or fills in its form (`BottomHandDock` says so). */
export const useHandBusy = create<{ busy: boolean }>(() => ({ busy: false }));

/**
 * Asks the server once a second whether the open reaction window is over (RULES.md 54.11). Only the
 * server knows the moment, so the client neither counts down nor guesses; "still open" is a normal
 * answer.
 *
 * @param key Key of the open window; `null` = nothing to ask.
 */
export function useWindowRelease(key: string | null, onAsk: () => void): void {
  const askRef = useRef(onAsk);
  useEffect(() => {
    askRef.current = onAsk;
  });
  useEffect(() => {
    if (!key) return;
    const timer = window.setInterval(() => askRef.current(), 1000);
    return () => window.clearInterval(timer);
  }, [key]);
}

/**
 * Picking up a card or opening its form asks for more time by itself, once per window (54.11).
 *
 * @param key Key of the window while the viewer is playing a card in it; `null` = nothing to ask.
 */
export function useAutoMoreTime(key: string | null, onAsk: () => void): void {
  const askRef = useRef(onAsk);
  const askedFor = useRef<string | null>(null);
  useEffect(() => {
    askRef.current = onAsk;
  });
  useEffect(() => {
    if (!key || askedFor.current === key) return;
    askedFor.current = key;
    askRef.current();
  }, [key]);
}
