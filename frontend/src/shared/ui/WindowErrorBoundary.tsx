import { Component, Fragment, type ErrorInfo, type ReactNode } from "react";
import { buttonClass } from "@/ds";
import { sendAutoReport } from "@/domains/bug-report/autoReport";

export type WindowErrorBoundaryProps = {
  /** Window or route name reported with the crash (e.g. "Battle"). */
  name?: string;
  children?: ReactNode;
};

type State = { error: Error | null; attempt: number };

function describeError(error: unknown): string {
  if (error instanceof Error) return `${error.name}: ${error.message}`;
  return String(error);
}

/**
 * Window-level error boundary (T-0746): a crashed window shows a short
 * fallback with "Reload view" instead of a white screen, the rest of the app
 * stays usable, and the client files an automatic "ui-crash" bug report.
 *
 * Mount it once per app-shell route and per fullscreen scene / floating window
 * host (not inside every individual window).
 */
export class WindowErrorBoundary extends Component<WindowErrorBoundaryProps, State> {
  state: State = { error: null, attempt: 0 };
  private lastReported: string | null = null;

  static getDerivedStateFromError(error: unknown): Partial<State> {
    return {
      error: error instanceof Error ? error : new Error(String(error)),
    };
  }

  componentDidCatch(error: Error, _info: ErrorInfo): void {
    const detail = this.props.name
      ? `${this.props.name}: ${describeError(error)}`
      : describeError(error);
    if (this.lastReported === detail) return;
    this.lastReported = detail;
    void sendAutoReport("ui-crash", detail);
  }

  private reload = (): void => {
    this.setState((state) => ({ error: null, attempt: state.attempt + 1 }));
  };

  render(): ReactNode {
    if (this.state.error) {
      return (
        <div
          role="alert"
          data-window-error-fallback=""
          style={{
            position: "fixed",
            left: "50%",
            top: "50%",
            transform: "translate(-50%, -50%)",
            zIndex: "var(--z-app-modal)",
            display: "grid",
            justifyItems: "center",
            gap: "10px",
            maxWidth: "min(360px, calc(100vw - 32px))",
            padding: "16px 20px",
            border: "1px solid var(--ds-h22)",
            borderRadius: "var(--ds-radius-overlay, 8px)",
            background: "var(--ds-ground-2)",
            color: "var(--ds-ink-hi)",
            boxShadow: "var(--ds-shadow-lg)",
            fontSize: "var(--ds-fz-sm)",
          }}
        >
          <p style={{ margin: 0 }}>This window failed.</p>
          <button
            type="button"
            className={buttonClass("default", "sm")}
            onClick={this.reload}
          >
            Reload view
          </button>
        </div>
      );
    }
    return <Fragment key={this.state.attempt}>{this.props.children}</Fragment>;
  }
}
