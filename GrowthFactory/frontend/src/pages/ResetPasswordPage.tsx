import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";

// Landing page for the emailed reset link (/reset?token=...). On success the
// backend sets the new password and logs the user in; we refresh and go home.
export default function ResetPasswordPage() {
  const [params] = useSearchParams();
  const { refresh } = useAuth();
  const navigate = useNavigate();
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const token = params.get("token") ?? "";

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await api.resetPassword(token, password);
      await refresh();
      navigate("/", { replace: true });
    } catch (err) {
      setError(String(err instanceof Error ? err.message : err));
    } finally {
      setBusy(false);
    }
  };

  if (!token) {
    return (
      <div className="authbox">
        <h2>Reset password</h2>
        <p className="error">Missing reset token.</p>
        <Link to="/forgot">Request a new link</Link>
      </div>
    );
  }

  return (
    <div className="authbox">
      <h2>Set a new password</h2>
      <form onSubmit={submit}>
        <input
          type="password"
          placeholder="New password (8+ characters)"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          minLength={8}
          required
        />
        {error && <p className="error">{error}</p>}
        <button type="submit" disabled={busy}>
          {busy ? "Saving…" : "Reset password"}
        </button>
      </form>
    </div>
  );
}
