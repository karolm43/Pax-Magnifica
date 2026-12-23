/*
 * Login screen (T-0837): nick + password against the T-0836 account hooks.
 * A successful login lands in the lobby; arriving here already logged in goes
 * straight there too (one replace navigation — `/lobby` sends account-less
 * visitors back here, account holders never bounce). Backend errors (wrong
 * password, blocked account, throttling) show inline as returned.
 */
import { useRef, useState, type FormEvent } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { Alert, Box, Button, Stack, Text, TextInput, Title } from "@/ds";
import { useAccountMe, useLogin } from "@/domains/account/accountApi";

export function LoginPage() {
  const navigate = useNavigate();
  const accountQuery = useAccountMe();
  const login = useLogin();
  const [nick, setNick] = useState("");
  const [password, setPassword] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const submitting = useRef(false);

  if (accountQuery.data != null) {
    return <Navigate to="/lobby" replace />;
  }

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    // A double submit (double click, Enter+click) sends one login only.
    if (submitting.current || login.isPending) return;
    if (!nick.trim() || !password) {
      setFormError("Enter your nick and password.");
      return;
    }
    setFormError(null);
    submitting.current = true;
    login.mutate(
      { nick: nick.trim(), password },
      {
        onSuccess: () => navigate("/lobby", { replace: true }),
        onSettled: () => {
          submitting.current = false;
        },
      },
    );
  };

  const error = formError ?? login.error?.message ?? null;

  return (
    <Box component="main" maw={420} mx="auto" p="lg">
      <Stack gap="md">
        <Title order={1}>Sign in</Title>
        <Text>Welcome back to Custodian Engine.</Text>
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
              autoComplete="current-password"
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
              loading={login.isPending}
              disabled={login.isPending}
            >
              Sign in
            </Button>
          </Stack>
        </form>
        <Text size="sm">
          New here? Open the invite link you received to create your account.
        </Text>
      </Stack>
    </Box>
  );
}

export default LoginPage;
