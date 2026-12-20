/* T-0748 — type declarations for `visualFixtures.mjs` (plain ESM so the fixtures CLI runs on Node >= 20). */

export const REPO: string;
export const BASELINES: string;

export type Fixture = { key: string; file: string };
export type FixtureState = { fixtures: Fixture[]; indexPresent: boolean };

export function slugFor(key: string): string;
export function fixtureState(): FixtureState;
export function readFixtures(): Fixture[];
export function generateFixtures(): void;
