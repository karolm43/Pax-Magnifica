/*
 * The first screen of an invited friend (T-0882): the main menu's artwork and wordmark with the
 * sign-in or registration form where the menu stands. The pages own the requests and redirects.
 */
import { useId, useRef, useState, type FormEvent, type ReactNode } from "react";
import { buttonClass } from "@/ds";
import { FetchJsonError } from "@/api/fetchJson";
import styles from "./AccountScene.module.css";

export function AccountScene({
  title,
  intro,
  children,
  foot,
}: {
  title: string;
  intro: string;
  children: ReactNode;
  foot?: string;
}) {
  return (
    <div className={styles.scene}>
      <main className={styles.column}>
        <div className={styles.brand}>
          <p className={styles.logo}>Custodian Engine</p>
          <span className={styles.rule} aria-hidden />
          <p className={styles.tagline}>Twilight Imperium 4, web edition</p>
        </div>
        <div>
          <h1 className={styles.title}>{title}</h1>
          <p>{intro}</p>
        </div>
        {children}
        {foot && <p className={styles.foot}>{foot}</p>}
      </main>
    </div>
  );
}

type FieldName = "nick" | "password";
type Message = { at: FieldName | "form"; text: string; invalid: FieldName[] };

/**
 * Where the server's answer belongs. It carries only a status and a sentence (`src/api/accounts.py`):
 * a refused pair is 401, a blocked account 403, too many attempts 429, and the 422 sentences about
 * a field start with its name. Everything else, the invite link first, is about the whole form.
 */
function serverMessage(error: Error): Message {
  const text = error.message;
  const status = error instanceof FetchJsonError ? error.status : null;
  if (status === 401) return { at: "password", text, invalid: ["nick", "password"] };
  if (status === 403 || (status === 422 && /^(the|that|enter a) nick\b/i.test(text))) {
    return { at: "nick", text, invalid: ["nick"] };
  }
  if (status === 422 && /^the password\b/i.test(text)) {
    return { at: "password", text, invalid: ["password"] };
  }
  return { at: "form", text, invalid: [] };
}

/** Nick and password. An error stands at its field and goes when that field is edited. */
export function AccountForm({
  submitLabel,
  newAccount = false,
  pending,
  error,
  onSubmit,
}: {
  submitLabel: string;
  newAccount?: boolean;
  pending: boolean;
  /** The server's answer to the last try. */
  error: Error | null;
  onSubmit: (nick: string, password: string) => void;
}) {
  const id = useId();
  const nickRef = useRef<HTMLInputElement>(null);
  const passwordRef = useRef<HTMLInputElement>(null);
  const [nick, setNick] = useState("");
  const [password, setPassword] = useState("");
  const [missing, setMissing] = useState<Message | null>(null);
  // The answer the player has already reacted to; the next one is a new object.
  const [settled, setSettled] = useState<Error | null>(null);

  const answer = error && error !== settled ? serverMessage(error) : null;
  const message = missing ?? answer;

  const edited = (field: FieldName) => {
    // Only the error of the field being edited goes; the other field keeps its own (T-0924).
    if (missing?.at === field) setMissing(null);
    if (answer?.invalid.includes(field)) setSettled(error);
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    setSettled(error);
    const noNick = !nick.trim();
    if (noNick || !password) {
      const a = newAccount ? "a" : "your";
      setMissing(
        noNick
          ? {
              at: "nick",
              invalid: ["nick"],
              text: password
                ? `Enter ${a} nick.`
                : `Enter ${a} nick and ${newAccount ? "a " : ""}password.`,
            }
          : { at: "password", invalid: ["password"], text: `Enter ${a} password.` },
      );
      (noNick ? nickRef : passwordRef).current?.focus();
      return;
    }
    setMissing(null);
    onSubmit(nick.trim(), password);
  };

  const messageAt = (place: Message["at"]) =>
    message?.at === place ? (
      <p id={`${id}-error`} className={styles.error} role="alert">
        {message.text}
      </p>
    ) : null;
  const invalid = (field: FieldName) =>
    message?.invalid.includes(field)
      ? { "aria-invalid": true, "aria-describedby": `${id}-error` }
      : {};

  return (
    <form className={styles.form} onSubmit={submit} noValidate>
      <div className={styles.field}>
        <label htmlFor={`${id}-nick`}>Nick</label>
        <input
          ref={nickRef}
          id={`${id}-nick`}
          className={styles.input}
          autoFocus
          autoComplete="username"
          autoCapitalize="none"
          spellCheck={false}
          value={nick}
          onChange={(event) => {
            setNick(event.currentTarget.value);
            edited("nick");
          }}
          {...invalid("nick")}
        />
        {messageAt("nick")}
      </div>
      <div className={styles.field}>
        <label htmlFor={`${id}-password`}>Password</label>
        <input
          ref={passwordRef}
          id={`${id}-password`}
          className={styles.input}
          type="password"
          autoComplete={newAccount ? "new-password" : "current-password"}
          value={password}
          onChange={(event) => {
            setPassword(event.currentTarget.value);
            edited("password");
          }}
          {...invalid("password")}
        />
        {messageAt("password")}
      </div>
      {messageAt("form")}
      <button
        type="submit"
        className={buttonClass("primary", "xl", styles.submit)}
        disabled={pending}
      >
        {submitLabel}
      </button>
    </form>
  );
}
