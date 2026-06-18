import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";

export default function SignupPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  // When SMTP isn't configured the backend returns the link directly so you can
  // verify without a real inbox (dev convenience).
  const [devLink, setDevLink] = useState<string | null>(null);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const res = await api.signup(email, password);
      setDone(true);
      setDevLink(res.dev_verify_url ?? null);
    } catch (err) {
      setError(String(err instanceof Error ? err.message : err));
    }
  };

  if (done) {
    return (
      <div className="authbox">
        <h2>Check your email</h2>
        <p>We sent a verification link to {email}. Click it, then log in.</p>
        {devLink && (
          <p className="empty">
            Dev mode (no SMTP configured): <Link to={devLink.replace(/^.*\/verify/, "/verify")}>verify now</Link>
          </p>
        )}
        <p>
          <Link to="/login">Back to login</Link>
        </p>
      </div>
    );
  }

  return (
    <div className="authbox">
      <h2>Sign up</h2>
      <form onSubmit={submit}>
        <input
          type="email"
          placeholder="Email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />
        <input
          type="password"
          placeholder="Password (8+ characters)"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          minLength={8}
          required
        />
        {error && <p className="error">{error}</p>}
        <button type="submit">Create account</button>
      </form>
      <p>
        Already have an account? <Link to="/login">Log in</Link>
      </p>
    </div>
  );
}
