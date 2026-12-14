"""Usuarios, contraseñas (scrypt), invitación y sesiones. Solo librería estándar."""
import base64
import hashlib
import hmac
import os
import re
import secrets
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone

from . import config, db
from .errors import ApiError

USERNAME_RE = re.compile(r"^[a-zA-Z0-9._-]{3,32}$")

SCRYPT_N = 2 ** 14
_DUMMY_HASH = None


# ---------- contraseñas ----------

def _b64e(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _b64d(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.scrypt(password.encode(), salt=salt, n=SCRYPT_N, r=8, p=1, dklen=32)
    return f"scrypt${SCRYPT_N}${_b64e(salt)}${_b64e(dk)}"


def verify_password(stored: str, password: str) -> bool:
    try:
        scheme, n, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        dk = hashlib.scrypt(password.encode(), salt=_b64d(salt), n=int(n), r=8, p=1, dklen=32)
        return hmac.compare_digest(dk, _b64d(digest))
    except (ValueError, TypeError):
        return False


def fake_verify(password: str) -> None:
    """Tarda lo mismo que una verificación real (no delata qué usuarios existen)."""
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        _DUMMY_HASH = hash_password("dummy-password")
    verify_password(_DUMMY_HASH, password)


def check_password_rules(password: str) -> None:
    if not isinstance(password, str) or len(password) < 8:
        raise ApiError(400, "weak_password", "La contraseña debe tener al menos 8 caracteres.")
    if len(password) > 200:
        raise ApiError(400, "weak_password", "La contraseña es demasiado larga.")


# ---------- usuarios ----------

def public_user(row) -> dict:
    return {
        "id": row["id"],
        "username": row["username"],
        "display_name": row["display_name"],
        "is_admin": bool(row["is_admin"]),
        "send_at": row["send_at"],
        "send_days": row["send_days"],
        "tg_enabled": bool(row["tg_enabled"]),
        "tts_rate": row["tts_rate"],
        "tts_voice": row["tts_voice"],
    }


def check_invite(code: str) -> None:
    """Registro con código de invitación (INVITE_CODE en el .env). Sin código configurado, el registro está cerrado."""
    expected = config.settings.invite_code
    if not expected:
        raise ApiError(403, "closed", "El registro está cerrado. Pide al administrador que cree tu cuenta.")
    if not isinstance(code, str) or not hmac.compare_digest(code.strip().upper().encode(), expected.upper().encode()):
        raise ApiError(400, "bad_invite", "El código de invitación no es válido.")


def create_user(conn, username: str, display_name: str, password: str, is_admin=False) -> str:
    username = (username or "").strip()
    display_name = (display_name or "").strip()
    if not USERNAME_RE.match(username):
        raise ApiError(400, "bad_username", "El usuario debe tener entre 3 y 32 caracteres: letras, números, punto, guion o guion bajo.")
    if not 1 <= len(display_name) <= 50:
        raise ApiError(400, "bad_name", "El nombre debe tener entre 1 y 50 caracteres.")
    check_password_rules(password)
    if conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
        raise ApiError(409, "username_taken", "Ese nombre de usuario ya existe.")
    uid = str(uuid.uuid4())
    s = config.settings
    conn.execute(
        "INSERT INTO users (id, username, display_name, password_hash, is_admin, active, created_at, send_at, send_days)"
        " VALUES (?,?,?,?,?,1,?,?,?)",
        (uid, username, display_name, hash_password(password), int(is_admin), db.now(), s.send_at, s.send_days),
    )
    return uid


# ---------- sesiones ----------

def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(conn, user_id: str, user_agent: str | None) -> str:
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    conn.execute(
        "INSERT INTO sessions (token_hash, user_id, created_at, expires_at, last_seen, user_agent) VALUES (?,?,?,?,?,?)",
        (_hash_token(token), user_id, now.isoformat(), (now + timedelta(days=config.settings.session_days)).isoformat(),
         now.isoformat(), (user_agent or "")[:200]),
    )
    return token


def delete_session(token: str) -> None:
    with db.tx() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (_hash_token(token),))


def delete_user_sessions(conn, user_id: str, except_token: str | None = None) -> None:
    if except_token:
        conn.execute("DELETE FROM sessions WHERE user_id = ? AND token_hash != ?", (user_id, _hash_token(except_token)))
    else:
        conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))


def user_from_token(token: str | None):
    if not token:
        return None
    th = _hash_token(token)
    row = db.query_one(
        "SELECT u.*, s.expires_at AS s_expires, s.last_seen AS s_seen FROM sessions s JOIN users u ON u.id = s.user_id"
        " WHERE s.token_hash = ?",
        (th,),
    )
    if not row:
        return None
    now = datetime.now(timezone.utc)
    if row["s_expires"] < now.isoformat() or not row["active"]:
        with db.tx() as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (th,))
        return None
    # Caducidad deslizante: como mucho una escritura al día por sesión.
    if row["s_seen"] < (now - timedelta(days=1)).isoformat():
        with db.tx() as conn:
            conn.execute(
                "UPDATE sessions SET last_seen = ?, expires_at = ? WHERE token_hash = ?",
                (now.isoformat(), (now + timedelta(days=config.settings.session_days)).isoformat(), th),
            )
    return row


# ---------- freno a la fuerza bruta (memoria, un solo proceso) ----------

_failures: dict[str, list[float]] = {}
_flock = threading.Lock()
WINDOW = 15 * 60
MAX_FAILURES = 10


def check_throttle(key: str) -> None:
    now = time.time()
    with _flock:
        attempts = [t for t in _failures.get(key, []) if now - t < WINDOW]
        _failures[key] = attempts
    if len(attempts) >= MAX_FAILURES:
        raise ApiError(429, "too_many_attempts", "Demasiados intentos fallidos. Espera unos minutos y vuelve a probar.")


def record_failure(key: str) -> None:
    with _flock:
        _failures.setdefault(key, []).append(time.time())


def clear_failures(key: str) -> None:
    with _flock:
        _failures.pop(key, None)


def reset_throttle() -> None:
    with _flock:
        _failures.clear()
