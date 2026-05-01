import { useState } from "react";
import { Link } from "react-router-dom";

import { requestPasswordReset } from "../lib/api";

export function ForgotPasswordPage() {
  const [username, setUsername] = useState("");
  const [result, setResult] = useState<{ token: string | null } | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setResult(null);
    setLoading(true);
    try {
      const data = await requestPasswordReset(username.trim());
      setResult({ token: data.reset_token });
    } catch {
      setError("Request failed. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="auth-wrap">
      <div aria-labelledby="forgot-title" className="auth-card" role="region">
        <h1>Workforce</h1>
        <p className="kicker">Account Recovery</p>
        <h2 id="forgot-title">Reset Password</h2>

        {!result && (
          <form onSubmit={handleSubmit}>
            <label htmlFor="username">Username</label>
            <input
              autoComplete="username"
              id="username"
              onChange={(e) => setUsername(e.target.value)}
              required
              value={username}
            />
            {error && (
              <p aria-live="assertive" className="error" role="alert">
                {error}
              </p>
            )}
            <button disabled={loading} type="submit">
              {loading ? "Sending…" : "Send Reset Link"}
            </button>
          </form>
        )}

        {result && (
          <div>
            <p aria-live="polite" className="status" role="status">
              Reset request accepted. In production this would be delivered by email.
            </p>
            {result.token && (
              <div>
                <p>Your reset token (dev only):</p>
                <code className="reset-token">{result.token}</code>
                <p style={{ marginTop: "1rem" }}>
                  <Link to={`/reset-password?username=${encodeURIComponent(username)}&token=${encodeURIComponent(result.token)}`}>
                    Continue to reset password →
                  </Link>
                </p>
              </div>
            )}
          </div>
        )}

        <p style={{ marginTop: "1.5rem" }}>
          <Link to="/auth">← Back to sign in</Link>
        </p>
      </div>
    </div>
  );
}
