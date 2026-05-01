import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { confirmPasswordReset } from "../lib/api";

export function ResetPasswordPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const [username, setUsername] = useState(searchParams.get("username") ?? "");
  const [token, setToken] = useState(searchParams.get("token") ?? "");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");

    if (newPassword !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }
    if (newPassword.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }

    setLoading(true);
    try {
      await confirmPasswordReset({ username: username.trim(), token: token.trim(), new_password: newPassword });
      navigate("/auth?reset=ok");
    } catch {
      setError("Reset failed. The token may be expired or invalid.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="auth-wrap">
      <div aria-labelledby="reset-title" className="auth-card" role="region">
        <h1>Workforce</h1>
        <p className="kicker">Account Recovery</p>
        <h2 id="reset-title">Set New Password</h2>

        <form onSubmit={handleSubmit}>
          <label htmlFor="rp-username">Username</label>
          <input
            autoComplete="username"
            id="rp-username"
            onChange={(e) => setUsername(e.target.value)}
            required
            value={username}
          />

          <label htmlFor="rp-token">Reset Token</label>
          <input
            id="rp-token"
            onChange={(e) => setToken(e.target.value)}
            required
            value={token}
          />

          <label htmlFor="rp-password">New Password</label>
          <input
            autoComplete="new-password"
            id="rp-password"
            minLength={8}
            onChange={(e) => setNewPassword(e.target.value)}
            required
            type="password"
            value={newPassword}
          />

          <label htmlFor="rp-confirm">Confirm Password</label>
          <input
            autoComplete="new-password"
            id="rp-confirm"
            minLength={8}
            onChange={(e) => setConfirmPassword(e.target.value)}
            required
            type="password"
            value={confirmPassword}
          />

          {error && (
            <p aria-live="assertive" className="error" role="alert">
              {error}
            </p>
          )}

          <button disabled={loading} type="submit">
            {loading ? "Resetting…" : "Reset Password"}
          </button>
        </form>

        <p style={{ marginTop: "1.5rem" }}>
          <Link to="/auth">← Back to sign in</Link>
        </p>
      </div>
    </div>
  );
}
