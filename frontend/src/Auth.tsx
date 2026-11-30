import { FormEvent, ReactNode, useEffect, useState } from "react";
import { api, post } from "./api";
import { Brand } from "./components";

type User = { id: string; username: string; role: string; admin: number };
type Status = { configured: boolean; user: User | null };
export const appRole = ["elderly", "family"].includes(
  location.pathname.split("/")[1],
)
  ? location.pathname.split("/")[1]
  : "caregiver";

export default function Auth({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<Status | null>(null),
    [error, setError] = useState("");
  const [mode, setMode] = useState("login"),
    [busy, setBusy] = useState(false),
    [manage, setManage] = useState(false);
  const [invite, setInvite] = useState(""),
    [members, setMembers] = useState<User[]>([]);
  const refresh = () =>
    api<Status>("/auth/status")
      .then((value) => {
        if (value.user)
          localStorage.setItem("sevili-account-" + appRole, value.user.id);
        setStatus(value);
      })
      .catch((e) => setError(e.message));
  useEffect(() => {
    void refresh();
    const expired = () => setStatus((s) => (s ? { ...s, user: null } : s));
    window.addEventListener("sevili-sign-in", expired);
    return () => window.removeEventListener("sevili-sign-in", expired);
  }, []);
  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    const data = new FormData(event.currentTarget);
    const body = {
      username: String(data.get("username")),
      password: String(data.get("password")),
      role: appRole,
      code: String(data.get("code") || ""),
    };
    try {
      if (!status?.configured) await post("/auth/setup", body);
      else if (mode === "join") await post("/auth/join", body);
      await post("/auth/login", body);
      await refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Please try again.");
    } finally {
      setBusy(false);
    }
  };
  const signout = async () => {
    try {
      await post("/auth/logout", {});
      setStatus((s) => (s ? { ...s, user: null } : s));
      setManage(false);
    } catch (e) {
      setError(String(e));
    }
  };
  const loadMembers = async () => {
    try {
      const data = await api<{ accounts: User[] }>("/auth/accounts");
      setMembers(data.accounts);
    } catch (e) {
      setError(String(e));
    }
  };
  if (!status)
    return (
      <main className="auth-page">
        <Brand />
        <h1>Connecting to your care circle</h1>
        {error && <p role="alert">{error}</p>}
        <button onClick={() => void refresh()}>Retry connection</button>
      </main>
    );
  if (!status.user)
    return (
      <main className="auth-page">
        <Brand />
        <span className="eyebrow">{appRole} APP</span>
        <h1>
          {!status.configured
            ? "Create your care circle."
            : mode === "join"
              ? "Join your care circle."
              : "Welcome back."}
        </h1>
        <p>
          {!status.configured
            ? "The first caregiver becomes the household owner. Your existing care records stay on this server."
            : "Sign in with the account assigned to this app."}
        </p>
        {!status.configured && appRole !== "caregiver" ? (
          <a className="button primary" href="/caregiver/">
            Set up the caregiver account first
          </a>
        ) : (
          <form onSubmit={submit}>
            {(!status.configured || mode === "join") && (
              <label>
                {!status.configured ? "Local setup code" : "Invitation code"}
                <input name="code" autoComplete="off" required />
                <small>
                  {!status.configured
                    ? "On the Mac, run: docker compose exec backend cat /data/setup-code"
                    : "Ask the household owner for a one-time invitation to this role."}
                </small>
              </label>
            )}
            <label>
              Username
              <input
                name="username"
                autoComplete="username"
                minLength={3}
                maxLength={60}
                required
              />
            </label>
            <label>
              Password
              <input
                name="password"
                type="password"
                autoComplete={
                  !status.configured || mode === "join"
                    ? "new-password"
                    : "current-password"
                }
                minLength={!status.configured || mode === "join" ? 12 : 1}
                maxLength={128}
                required
              />
            </label>
            {error && (
              <p role="alert" className="auth-error">
                {error}
              </p>
            )}
            <button className="button primary" disabled={busy}>
              {busy
                ? "Please wait…"
                : !status.configured
                  ? "Create caregiver account"
                  : mode === "join"
                    ? "Create my account"
                    : "Sign in"}
            </button>
          </form>
        )}
        {status.configured && (
          <button
            onClick={() => {
              setMode(mode === "login" ? "join" : "login");
              setError("");
            }}
          >
            {mode === "login"
              ? "I have an invitation"
              : "I already have an account"}
          </button>
        )}
        <a href="/">Choose another app</a>
        <small>
          One household per server. Use HTTPS when connecting from a phone.
          Passwords stay on your care server.
        </small>
      </main>
    );
  return (
    <>
      <div className="account-bar">
        <span>
          Signed in as <strong>{status.user.username}</strong> · {appRole}
        </span>
        <button
          onClick={() => {
            setManage(!manage);
            setError("");
            if (status.user?.admin) void loadMembers();
          }}
        >
          Account
        </button>
        <button onClick={() => void signout()}>Sign out</button>
      </div>
      {manage && (
        <section className="account-panel" aria-label="Account settings">
          <h2>Your care-circle account</h2>
          {error && <p role="alert">{error}</p>}
          {!!status.user.admin && (
            <>
              <h3>Invite a care-circle member</h3>
              <p>
                Invitation codes are single use and expire after 24 hours. Share
                them privately.
              </p>
              <form
                onSubmit={async (e) => {
                  e.preventDefault();
                  const role = String(
                    new FormData(e.currentTarget).get("role"),
                  );
                  try {
                    const result = await post<{ code: string }>(
                      "/auth/invites",
                      { role },
                    );
                    setInvite(result.code);
                  } catch (e) {
                    setError(String(e));
                  }
                }}
              >
                <label>
                  App access
                  <select name="role">
                    <option value="elderly">Elderly companion</option>
                    <option value="family">Family / secondary contact</option>
                    <option value="caregiver">Additional caregiver</option>
                  </select>
                </label>
                <button className="button primary">Create invitation</button>
              </form>
              {invite && (
                <label>
                  Invitation code
                  <input
                    readOnly
                    value={invite}
                    onFocus={(e) => e.currentTarget.select()}
                  />
                </label>
              )}
              <h3>Household accounts</h3>
              {members.map((user) => (
                <div className="member-line" key={user.id}>
                  <span>
                    {user.username} · {user.role}
                    {user.admin ? " · owner" : ""}
                  </span>
                  {!user.admin && (
                    <button
                      onClick={async () => {
                        try {
                          await api("/auth/accounts/" + user.id, {
                            method: "DELETE",
                          });
                          await loadMembers();
                        } catch (e) {
                          setError(String(e));
                        }
                      }}
                    >
                      Revoke access
                    </button>
                  )}
                </div>
              ))}
            </>
          )}
          <h3>Change password</h3>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              const data = new FormData(e.currentTarget);
              try {
                await post("/auth/password", {
                  current_password: String(data.get("current")),
                  new_password: String(data.get("new")),
                });
                setStatus({ ...status, user: null });
                setManage(false);
              } catch (e) {
                setError(String(e));
              }
            }}
          >
            <label>
              Current password
              <input
                type="password"
                name="current"
                autoComplete="current-password"
                required
              />
            </label>
            <label>
              New password
              <input
                type="password"
                name="new"
                autoComplete="new-password"
                minLength={12}
                maxLength={128}
                required
              />
            </label>
            <button className="button primary">
              Change password and sign out
            </button>
          </form>
          <button onClick={() => setManage(false)}>
            Close account settings
          </button>
        </section>
      )}
      {children}
    </>
  );
}
