/*
 * Login screen (T-0837, look T-0882): nick + password against the T-0836 account hooks.
 * A successful login lands in the lobby; arriving here already logged in goes
 * straight there too (one replace navigation — `/lobby` sends account-less
 * visitors back here, account holders never bounce). Backend errors (wrong
 * password, blocked account, throttling) show at their field or over the button, as returned.
 */
import { useRef } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { useAccountMe, useLogin } from "@/domains/account/accountApi";
import { AccountForm, AccountScene } from "@/domains/account/AccountScene";

export function LoginPage() {
  const navigate = useNavigate();
  const accountQuery = useAccountMe();
  const login = useLogin();
  const submitting = useRef(false);

  if (accountQuery.data != null) {
    return <Navigate to="/lobby" replace />;
  }

  const onSubmit = (nick: string, password: string) => {
    // A double submit (double click, Enter+click) sends one login only.
    if (submitting.current || login.isPending) return;
    submitting.current = true;
    login.mutate(
      { nick, password },
      {
        onSuccess: () => navigate("/lobby", { replace: true }),
        onSettled: () => {
          submitting.current = false;
        },
      },
    );
  };

  return (
    <AccountScene
      title="Sign in"
      intro="Welcome back. Your tables are waiting."
      foot="New here? Open the invite link you received to create your account."
    >
      <AccountForm
        submitLabel="Sign in"
        pending={login.isPending}
        error={login.error}
        onSubmit={onSubmit}
      />
    </AccountScene>
  );
}

export default LoginPage;
