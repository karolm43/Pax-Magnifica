/*
 * Invite registration (T-0837, look T-0882): `/invite/:token` — nick + password. The invite
 * itself is judged by the backend at registration time, so a used, expired or
 * unknown token all land here as the backend's readable error message.
 * Registering logs the new account in (the hook seeds it); success goes to
 * the lobby. Arriving with an account already present goes to the lobby too.
 */
import { useRef, useState } from "react";
import { Navigate, useNavigate, useParams } from "react-router-dom";
import { useAccountMe, useRegister } from "@/domains/account/accountApi";
import { AccountForm, AccountScene } from "@/domains/account/AccountScene";

export function InvitePage() {
  const { token } = useParams<{ token: string }>();
  const navigate = useNavigate();
  const accountQuery = useAccountMe();
  const register = useRegister();
  const [linkError, setLinkError] = useState<Error | null>(null);
  const submitting = useRef(false);

  if (accountQuery.data != null) {
    return <Navigate to="/lobby" replace />;
  }

  const onSubmit = (nick: string, password: string) => {
    if (submitting.current || register.isPending) return;
    if (!token) {
      setLinkError(new Error("This invite link is incomplete."));
      return;
    }
    submitting.current = true;
    register.mutate(
      { inviteToken: token, nick, password },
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
      title="Create your account"
      intro="You were invited to the table. Pick a nick and a password to join."
    >
      <AccountForm
        newAccount
        submitLabel="Register"
        pending={register.isPending}
        error={linkError ?? register.error}
        onSubmit={onSubmit}
      />
    </AccountScene>
  );
}

export default InvitePage;
