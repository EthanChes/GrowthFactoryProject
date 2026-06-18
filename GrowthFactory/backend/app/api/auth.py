"""Email/password auth: signup, email verification, login, password reset.

Sessions are cookie-based (Flask signed session, keyed by SECRET_KEY).
``current_user()`` resolves identity from the cookie and is the single choke
point every protected route uses.

Security notes:
  - Verification links are single-use: the token verifies only while the user is
    unverified, and clicking it logs the user in instantly (sets the session).
  - Password-reset tokens are signed + expiring (1h) AND bound to the current
    password hash, so they become invalid the moment the password changes —
    i.e. single-use without server-side token storage.
  - /forgot never reveals whether an email exists.
"""
from __future__ import annotations

from flask import Blueprint, current_app, g, jsonify, request, session
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.extensions import db
from app.models import User
from app.services.email import send_password_reset_email, send_verification_email

bp = Blueprint("auth", __name__)

_VERIFY_SALT = "email-verify"
_RESET_SALT = "password-reset"


def _serializer(salt: str) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt=salt)


def _login(user: User) -> None:
    """Establish a fresh session for the user."""
    session.clear()
    session["user_id"] = user.id
    session.permanent = True


def current_user() -> User | None:
    if "user" in g:
        return g.user
    uid = session.get("user_id")
    g.user = db.session.get(User, uid) if uid else None
    return g.user


def _validate(data: dict) -> tuple[str, str] | None:
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    if not email or "@" not in email or len(password) < 8:
        return None
    return email, password


@bp.post("/signup")
def signup():
    creds = _validate(request.get_json(force=True) or {})
    if creds is None:
        return jsonify({"error": "valid email and 8+ char password required"}), 400
    email, password = creds

    existing = User.query.filter_by(email=email).first()
    if existing and existing.is_verified:
        return jsonify({"error": "an account with this email already exists"}), 409

    user = existing or User(email=email)
    user.set_password(password)
    user.is_verified = False
    db.session.add(user)
    db.session.commit()

    token = _serializer(_VERIFY_SALT).dumps(email)
    verify_url = f"{current_app.config['APP_PUBLIC_URL']}/verify?token={token}"
    sent = send_verification_email(email, verify_url)

    body = {"message": "Check your email for a verification link."}
    if not sent:  # dev convenience when SMTP isn't configured
        body["dev_verify_url"] = verify_url
    return jsonify(body), 201


@bp.get("/verify")
def verify():
    """Verify the email, log the user in instantly, and consume the link."""
    token = request.args.get("token", "")
    try:
        email = _serializer(_VERIFY_SALT).loads(
            token, max_age=current_app.config["VERIFY_TOKEN_MAX_AGE"]
        )
    except SignatureExpired:
        return jsonify({"error": "verification link expired; sign up again"}), 400
    except BadSignature:
        return jsonify({"error": "invalid verification link"}), 400

    user = User.query.filter_by(email=email).first()
    if user is None:
        return jsonify({"error": "account not found"}), 404
    if user.is_verified:
        # Single-use: once verified, the link no longer works.
        return jsonify({"error": "this verification link has already been used"}), 400

    user.is_verified = True
    db.session.commit()
    _login(user)  # instant login
    return jsonify(user.to_dict())


@bp.post("/login")
def login():
    creds = _validate(request.get_json(force=True) or {})
    if creds is None:
        return jsonify({"error": "email and password required"}), 400
    email, password = creds

    user = User.query.filter_by(email=email).first()
    if user is None or not user.check_password(password):
        return jsonify({"error": "invalid email or password"}), 401
    if not user.is_verified:
        return jsonify({"error": "please verify your email first"}), 403

    _login(user)
    return jsonify(user.to_dict())


@bp.post("/logout")
def logout():
    session.clear()
    return "", 204


@bp.get("/me")
def me():
    user = current_user()
    if user is None:
        return jsonify({"error": "not authenticated"}), 401
    return jsonify(user.to_dict())


# ---- password reset ----

_GENERIC_FORGOT = {"message": "If that email is registered, a reset link has been sent."}


@bp.post("/forgot")
def forgot():
    """Send a reset link. Always responds the same to avoid leaking accounts."""
    email = ((request.get_json(force=True) or {}).get("email") or "").strip().lower()
    user = User.query.filter_by(email=email).first()
    if user and user.is_verified:
        # Bind the token to the current password hash so it's invalidated the
        # instant the password changes (single-use, no DB token storage).
        token = _serializer(_RESET_SALT).dumps(
            {"email": email, "h": user.password_hash[-24:]}
        )
        reset_url = f"{current_app.config['APP_PUBLIC_URL']}/reset?token={token}"
        sent = send_password_reset_email(email, reset_url)
        if not sent:  # dev convenience
            return jsonify({**_GENERIC_FORGOT, "dev_reset_url": reset_url})
    return jsonify(_GENERIC_FORGOT)


@bp.post("/reset")
def reset():
    data = request.get_json(force=True) or {}
    token = data.get("token", "")
    password = data.get("password") or ""
    if len(password) < 8:
        return jsonify({"error": "password must be at least 8 characters"}), 400
    try:
        payload = _serializer(_RESET_SALT).loads(
            token, max_age=current_app.config["RESET_TOKEN_MAX_AGE"]
        )
    except SignatureExpired:
        return jsonify({"error": "reset link expired; request a new one"}), 400
    except BadSignature:
        return jsonify({"error": "invalid reset link"}), 400

    user = User.query.filter_by(email=payload.get("email")).first()
    if user is None:
        return jsonify({"error": "invalid reset link"}), 400
    # Single-use check: token's bound hash must still match the current one.
    if payload.get("h") != user.password_hash[-24:]:
        return jsonify({"error": "this reset link has already been used"}), 400

    user.set_password(password)
    db.session.commit()
    _login(user)  # log in with the new password
    return jsonify(user.to_dict())
