import { loadStoredChoice } from "@/utils/localStorageSettings";
import { layoutViewportSize } from "@/utils/layoutViewport";

export function initialRailOpen() {
  const choice = loadStoredChoice("ti4_activity_rail", ["true", "false"]);
  // Layout width (T-0703): at 2560px with the 1.33 automatic scale the layout is
  // 1920 wide, and that is the width the player sees.
  return choice === null ? typeof window !== "undefined" && layoutViewportSize().width >= 1440 : choice === "true";
}
