import { loadStoredChoice } from "@/utils/localStorageSettings";

export function initialRailOpen() {
  const choice = loadStoredChoice("ti4_activity_rail", ["true", "false"]);
  return choice === null ? typeof window !== "undefined" && window.innerWidth >= 1440 : choice === "true";
}
