import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { useAuth } from "../auth/AuthContext";

export function AuthPage() {
  const { login, register } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const resetOk = searchParams.get("reset") === "ok";

  const [mode, setMode] = useState<"login" | "register">("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<"employee" | "manager" | "admin">("employee");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setIsSubmitting(true);
    try {
      if (mode === "register") {
        await register(username, password, role);
      } else {
        await login(username, password);
      }
      navigate("/employee", { replace: true });
    } catch (err) {
      setError("Authentication failed. Confirm credentials and try again.");
      console.error(err);
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <section className="auth-wrap">
      <div aria-labelledby="auth-title" className="auth-card" role="region">
        <p className="kicker">Workforce System</p>
        <h2 id="auth-title">{mode === "login" ? "Sign in" : "Create your account"}</h2>
        {resetOk && (
          <p aria-live="polite" className="status" role="status">
            Password reset successfully. You can sign in now.
          </p>
        )}
        <form onSubmit={handleSubmit}>
          <label htmlFor="username">Username</label>
          <input autoComplete="username" id="username" onChange={(e) => setUsername(e.target.value)} required value={username} />

          <label htmlFor="password">Password</label>
          <input
            autoComplete={mode === "login" ? "current-password" : "new-password"}
            id="password"
            minLength={8}
            onChange={(e) => setPassword(e.target.value)}
            required
            type="password"
            value={password}
          />

          {mode === "register" ? (
            <>
              <label htmlFor="role">Role</label>
              <select id="role" onChange={(e) => setRole(e.target.value as typeof role)} value={role}>
                <option value="employee">Employee</option>
                <option value="manager">Manager</option>
                <option value="admin">Admin</option>
              </select>
            </>
          ) : null}

          {error ? (
            <p aria-live="assertive" className="error" role="alert">
              {error}
            </p>
          ) : null}

          <button disabled={isSubmitting} type="submit">
            {isSubmitting ? "Working..." : mode === "login" ? "Sign in" : "Create account"}
          </button>
        </form>

        <button
          className="link-button"
          onClick={() => setMode(mode === "login" ? "register" : "login")}
          type="button"
        >
          {mode === "login" ? "Need an account? Register" : "Already have one? Sign in"}
        </button>

        {mode === "login" && (
          <p style={{ marginTop: "0.75rem", textAlign: "center" }}>
            <Link to="/forgot-password">Forgot password?</Link>
          </p>
        )}
      </div>
    </section>
  );
}
