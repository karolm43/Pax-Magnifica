/**
 * Every live guide, one file per moment (T-0044 step 4). The order here does not matter;
 * the engine picks by `priority`.
 */
import type { Guide } from "./types";
import { strategyPick } from "./strategyPick";
import { tacticalAction } from "./tacticalAction";
import { strategicAction } from "./strategicAction";
import { secondary } from "./secondary";
import { boardChoice } from "./boardChoice";
import { spaceCombat } from "./spaceCombat";
import { invasion } from "./invasion";
import { production } from "./production";
import { exploration } from "./exploration";
import { actionCard } from "./actionCard";
import { passing } from "./passing";
import { status } from "./status";
import { agenda } from "./agenda";
import { transaction } from "./transaction";
import { reactions } from "./reactions";
import { hold } from "./hold";
import { technology } from "./technology";
import { leaders } from "./leaders";
import { relic } from "./relic";

export const GUIDES: Guide[] = [
  spaceCombat,
  secondary,
  agenda,
  status,
  strategyPick,
  invasion,
  production,
  transaction,
  technology,
  reactions,
  hold,
  exploration,
  passing,
  tacticalAction,
  strategicAction,
  boardChoice,
  actionCard,
  leaders,
  relic,
];
