"""Configuración: variables de entorno o fichero .env en la raíz del proyecto (CLAVE=valor)."""
import os
import re
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = Path(__file__).resolve().parent / "static"


def load_dotenv(path: Path | None = None) -> None:
    """Carga .env sin pisar variables ya definidas en el entorno."""
    p = Path(path) if path else ROOT / ".env"
    if not p.is_file():
        return
    values: dict[str, str] = {}
    for raw in p.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        # Si una clave sale repetida, gana la última con valor: una línea vacía nunca tapa a otra rellena.
        if value or key not in values:
            values[key] = value
    for key, value in values.items():
        os.environ.setdefault(key, value)


def _bool(value: str | None, default: bool) -> bool:
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in ("1", "true", "yes", "si", "sí", "on")


def _int(value: str | None, default: int, lo: int, hi: int) -> int:
    try:
        return min(hi, max(lo, int(value))) if value not in (None, "") else default
    except ValueError:
        return default


def _db_path(raw: str) -> Path:
    path = Path(raw or "data/lumylearn.db")
    return path if path.is_absolute() else ROOT / path


def hhmm(v, default: str) -> str:
    v = (v or "").strip()
    m = re.match(r"^([01]?\d|2[0-3]):([0-5]\d)$", v)
    return f"{int(m.group(1)):02d}:{m.group(2)}" if m else default


def days(v, default: str = "12345") -> str:
    """Días de la semana como cadena de dígitos ISO (1 = lunes … 7 = domingo). Acepta «1-5» o «1,2,3,4,5»."""
    v = (v or "").strip()
    m = re.match(r"^([1-7])\s*-\s*([1-7])$", v)
    if m and int(m.group(1)) <= int(m.group(2)):
        return "".join(str(d) for d in range(int(m.group(1)), int(m.group(2)) + 1))
    out = sorted({c for c in v if c in "1234567"})
    return "".join(out) or default


@dataclass
class Settings:
    db_path: Path = ROOT / "data" / "lumylearn.db"
    host: str = "127.0.0.1"
    port: int = 8101
    cookie_secure: bool = True
    session_days: int = 60
    trust_proxy: bool = True
    app_url: str = ""
    # Código para registrarse (vacío = el registro está cerrado; la cuenta se crea con «crear-admin»).
    invite_code: str = ""
    # IA (cualquier API compatible con la de OpenAI; Groq por defecto, como en LumyHogar).
    ai_url: str = ""
    ai_key: str = ""
    ai_model: str = ""
    ai_timeout: int = 90
    # Bot de Telegram propio. Vacío = sin bot (la app funciona igual).
    telegram_token: str = ""
    # Hora y días por defecto del envío de la lección (cada persona puede cambiarlos en Ajustes).
    send_at: str = "07:30"
    send_days: str = "12345"
    # Minutos antes del envío en que se preparan (generan) las lecciones del día.
    prepare_before_min: int = 45
    # Preguntas como máximo en el repaso diario.
    review_max: int = 10
    # Avisos a LumyPanel (LumyHome). Vacío = sin avisos.
    lumyhome_url: str = "http://127.0.0.1:8097"
    lumyhome_token: str = ""
    lumyhome_to: str = "admins"
    # Solo los tests: el planificador y el bot no arrancan sus hilos.
    scheduler: bool = True

    @classmethod
    def from_env(cls) -> "Settings":
        e = os.environ.get
        return cls(
            db_path=_db_path(e("DATABASE_PATH", "")),
            host=e("APP_BIND", "127.0.0.1") or "127.0.0.1",
            port=int(e("APP_PORT", "8101") or 8101),
            cookie_secure=_bool(e("COOKIE_SECURE"), True),
            session_days=_int(e("SESSION_DAYS"), 60, 1, 365),
            trust_proxy=_bool(e("TRUST_PROXY"), True),
            app_url=(e("APP_URL", "") or "").rstrip("/"),
            invite_code=(e("INVITE_CODE", "") or "").strip(),
            ai_url=(e("AI_URL", "") or "").strip().rstrip("/"),
            ai_key=(e("AI_KEY", "") or "").strip(),
            ai_model=(e("AI_MODEL", "") or "").strip(),
            ai_timeout=_int(e("AI_TIMEOUT"), 90, 10, 600),
            telegram_token=(e("TELEGRAM_BOT_TOKEN", "") or "").strip(),
            send_at=hhmm(e("SEND_AT"), "07:30"),
            send_days=days(e("SEND_DAYS"), "12345"),
            prepare_before_min=_int(e("PREPARE_BEFORE_MIN"), 45, 0, 600),
            review_max=_int(e("REVIEW_MAX"), 10, 3, 50),
            lumyhome_url=(e("LUMYHOME_URL", "http://127.0.0.1:8097") or "").rstrip("/"),
            lumyhome_token=(e("LUMYHOME_TOKEN", "") or "").strip(),
            lumyhome_to=(e("LUMYHOME_TO", "admins") or "admins").strip(),
        )


COOKIE_NAME = "lumylearn_session"

# Valores activos (los fija el arranque; los tests los sustituyen).
settings = Settings()
