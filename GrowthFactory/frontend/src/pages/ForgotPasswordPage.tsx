import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [done, setDone] = useState(false);
  const [devLink, setDevLink] = useState<string | null>(null);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    // The endpoint always responds the same way (no account-existence leak).
    const res = await api.forgotPassword(email).catch(() => null);
    setDevLink(res?.dev_reset_url ?? null);
    setDone(true);
  };

  if (done) {
    return (
      <div className="authbox">
        <h2>Check your email</h2>
        <p>If that email is registered, a password-reset link is on its way.</p>
        {devLink && (
          <p className="empty">
            Dev mode (no SMTP):{" "}
            <Link to={devLink.replace(/^.*\/reset/, "/reset")}>reset now</Link>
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
      <h2>Forgot password</h2>
      <form onSubmit={submit}>
        <input
          type="email"
          placeholder="Your email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />
        <button type="submit">Send reset link</button>
      </form>
      <p>
        <Link to="/login">Back to login</Link>
      </p>
    </div>
  );
}
