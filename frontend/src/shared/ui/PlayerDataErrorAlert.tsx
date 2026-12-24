import { Alert, type AlertProps } from "@/ds";

type PlayerDataErrorAlertProps = Omit<
  AlertProps,
  "title" | "color" | "variant" | "icon"
> & {
  gameId: string;
  /**
   * Override the default message. Default: "Could not load player data for game {gameId}. Please try again later."
   */
  message?: string;
};

export function PlayerDataErrorAlert({
  gameId,
  message = `Could not load player data for game ${gameId}. Please try again later.`,
  ...alertProps
}: PlayerDataErrorAlertProps) {
  return (
    <Alert
      color="red"
      title="Error loading player data"
      {...alertProps}
    >
      {message}
    </Alert>
  );
}
