/*
 * Invite registration (T-0837): `/invite/:token` — nick + password. The invite
 * itself is judged by the backend at registration time, so a used, expired or
 * unknown token all land here as the backend's readable error message.
 * Registering logs the new account in (the hook seeds it); success goes to
 * the lobby. Arriving with an account already present goes to the lobby too.
 */
import { useRef, useState, type FormEvent } from "react";
import { Navigate, useNavigate, useParams } from "react-router-dom";
import { Alert, Box, Button, Stack, Text, TextInput, Title } from "@/ds";
import { useAccountMe, useRegister } from "@/domains/account/accountApi";

export function InvitePage() {
  const { token } = useParams<{ token: string }>();
  const navigate = useNavigate();
  const accountQuery = useAccountMe();
  const register = useRegister();
  const [nick, setNick] = useState("");
  const [password, setPassword] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const submitting = useRef(false);

  if (accountQuery.data != null) {
    return <Navigate to="/lobby" replace />;
  }

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    if (submitting.current || register.isPending) return;
    if (!token) {
      setFormError("This invite link is incomplete.");
      return;
    }
    if (!nick.trim() || !password) {
      setFormError("Enter a nick and a password.");
      return;
    }
    setFormError(null);
    submitting.current = true;
    register.mutate(
      { inviteToken: token, nick: nick.trim(), password },
      {
        onSuccess: () => navigate("/lobby", { replace: true }),
        onSettled: () => {
          submitting.current = false;
        },
      },
    );
  };

  const error = formError ?? register.error?.message ?? null;

  return (
    <Box component="main" maw={420} mx="auto" p="lg">
      <Stack gap="md">
        <Title order={1}>Create your account</Title>
        <Text>You were invited. Pick a nick and a password to join.</Text>
        <form onSubmit={onSubmit} noValidate>
          <Stack gap="sm">
            <TextInput
              label="Nick"
              aria-label="Nick"
              autoComplete="username"
              value={nick}
              onChange={(event) => setNick(event.currentTarget.value)}
            />
            <TextInput
              label="Password"
              aria-label="Password"
              type="password"
              autoComplete="new-password"
              value={password}
              onChange={(event) => setPassword(event.currentTarget.value)}
            />
            {error ? (
              <Alert color="red" role="alert">
                {error}
              </Alert>
            ) : null}
            <Button
              type="submit"
              variant="primary"
              fullWidth
              loading={register.isPending}
              disabled={register.isPending}
            >
              Register
            </Button>
          </Stack>
        </form>
      </Stack>
    </Box>
  );
}

export default InvitePage;
