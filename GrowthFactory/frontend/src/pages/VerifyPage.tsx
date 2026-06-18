import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";

// Landing page for the emailed verification link (/verify?token=...). The link
// is single-use and logs the user in instantly — on success we refresh auth
// state and send them straight to the dashboard.
export default function VerifyPage() {
  const [params] = useSearchParams();
  const { refresh } = useAuth();
  const navigate = useNavigate();
  const [status, setStatus] = useState<"working" | "error">("working");
  const [message, setMessage] = useState("");
  const ran = useRef(false); // guard StrictMode double-invoke (link is single-use)

  useEffect(() => {
    if (ran.current) return;
    ran.current = true;
    const token = params.get("token");
    if (!token) {
      setStatus("error");
      setMessage("Missing verification token.");
      return;
    }
    api
      .verify(token)
      .then(async () => {
        await refresh(); // session cookie is now set
        navigate("/", { replace: true });
      })
      .catch((err) => {
        setStatus("error");
        setMessage(String(err instanceof Error ? err.message : err));
      });
  }, [params, refresh, navigate]);

  return (
    <div className="authbox">
      <h2>Email verification</h2>
      {status === "working" && <p>Verifying and signing you in…</p>}
      {status === "error" && (
        <>
          <p className="error">{message}</p>
          <Link to="/login">Go to login</Link>
        </>
      )}
    </div>
  );
}
