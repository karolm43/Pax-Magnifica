import { Button } from "@/ds";
import { AppModal } from "@/shared/ui/AppModal";
import { useTrainingGameStore } from "./trainingGameStore";
import styles from "./TrainingGamePrompt.module.css";

/**
 * The question before a training game replaces a running one, solo or not (T-0047). Mounted
 * once by `HowToPlayModal`, which both the main menu and the game screen always render, so the
 * menu button and the guide button share it.
 */
export function TrainingGamePrompt() {
  const open = useTrainingGameStore((state) => state.open);
  const busy = useTrainingGameStore((state) => state.busy);
  const error = useTrainingGameStore((state) => state.error);
  const confirm = useTrainingGameStore((state) => state.confirm);
  const cancel = useTrainingGameStore((state) => state.cancel);

  return (
    <AppModal opened={open} onClose={cancel} title="Start a training game?" size={480}>
      <div className={styles.body}>
        <p className={styles.text}>
          A game is already running. A training game replaces it at this table; the running
          game stays in your saves, so you can load it again later.
        </p>
        {error && (
          <p className={styles.error} role="alert">
            {error}
          </p>
        )}
        <div className={styles.actions}>
          <Button variant="default" onClick={cancel} disabled={busy}>
            Keep the game
          </Button>
          <Button variant="primary" onClick={() => void confirm()} loading={busy}>
            Start training game
          </Button>
        </div>
      </div>
    </AppModal>
  );
}
