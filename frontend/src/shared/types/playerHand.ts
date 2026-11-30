export type PlayerHandData = {
  actionCards: string[];
  secretObjectives: string[];
  promissoryNotes: string[];
  /**
   * Wiedza o talii agend (tylko właściciel ręki; RULES.md 53.5.a1): znane karty od góry
   * (Insider Information, Politics) i od spodu (Politics; ostatnia = sam spód).
   */
  agendaPeek?: string[];
  agendaPeekBottom?: string[];
  /** Tajne cele pokazane przez Extreme Duress: {właściciel: [cele]}. */
  revealedSecrets?: Record<string, string[]>;
  /**
   * Action/agenda-phase objectives whose condition the holder just met (RULES.md 41.5):
   * private - scored only by the holder's click (`/objectives/claim`), never automatically.
   */
  claimableObjectives?: string[];
};
