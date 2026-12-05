import { create } from "zustand";

/**
 * The refusal a window already shows next to its own action. `PhaseNoticePanel` does not repeat it;
 * every other message still comes as a notice.
 */
export const useInlineRefusal = create<{ text: string | null }>(() => ({ text: null }));

export const setInlineRefusal = (text: string | null) => useInlineRefusal.setState({ text });