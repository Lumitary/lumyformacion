"""Acceso a SQLite. Una única conexión compartida protegida por un cerrojo:
para una o dos personas es lo más simple y sobra en rendimiento."""
import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    display_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    is_admin INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    -- Envío de la lección por Telegram: hora (HH:MM, hora del servidor) y días (dígitos ISO, 1 = lunes)
    send_at TEXT NOT NULL DEFAULT '07:30',
    send_days TEXT NOT NULL DEFAULT '12345',
    tg_enabled INTEGER NOT NULL DEFAULT 1,
    telegram_chat_id TEXT NOT NULL DEFAULT '',
    telegram_name TEXT NOT NULL DEFAULT '',
    -- Lectura en voz alta (preferencias de la PWA, se guardan para todos los dispositivos)
    tts_rate REAL NOT NULL DEFAULT 1.0,
    tts_voice TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id),
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    last_seen TEXT NOT NULL,
    user_agent TEXT
);
-- Temarios: cada uno con su índice de temas ordenado por niveles (de básico a especializado).
CREATE TABLE IF NOT EXISTS syllabi (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id),
    title TEXT NOT NULL,
    emoji TEXT NOT NULL DEFAULT '📘',
    goal TEXT NOT NULL DEFAULT '',          -- para qué lo estudio y desde dónde parto (va al prompt de la IA)
    context TEXT NOT NULL DEFAULT '',       -- cómo deben ser los ejemplos (p. ej. «en contexto bancario»)
    levels TEXT NOT NULL DEFAULT '[]',      -- JSON: nombres de los niveles, del más básico al más especializado
    position REAL NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1,      -- 1 = entra en la lección del día
    seed TEXT NOT NULL DEFAULT '',          -- clave del temario inicial del que viene (si viene de uno)
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS topics (
    id TEXT PRIMARY KEY,
    syllabus_id TEXT NOT NULL REFERENCES syllabi(id) ON DELETE CASCADE,
    level INTEGER NOT NULL DEFAULT 1,
    position REAL NOT NULL DEFAULT 0,
    title TEXT NOT NULL,
    summary TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending', -- pending | done | skipped
    done_at TEXT NOT NULL DEFAULT '',
    times INTEGER NOT NULL DEFAULT 0,       -- veces estudiado (repetir suma)
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS topics_syl ON topics(syllabus_id, status, level, position);
-- Lecciones generadas (una por tema; se guardan y no se regeneran al abrirlas).
CREATE TABLE IF NOT EXISTS lessons (
    id TEXT PRIMARY KEY,
    topic_id TEXT NOT NULL UNIQUE REFERENCES topics(id) ON DELETE CASCADE,
    syllabus_id TEXT NOT NULL REFERENCES syllabi(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    explanation TEXT NOT NULL,
    example TEXT NOT NULL DEFAULT '',
    key_points TEXT NOT NULL DEFAULT '[]',  -- JSON: lista de ideas clave
    model TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    first_day TEXT NOT NULL DEFAULT '',     -- primer día en que fue la lección del día
    completed_at TEXT NOT NULL DEFAULT ''
);
-- Preguntas de repaso (tipo test) con su estado de repaso espaciado (SM-2 sencillo).
CREATE TABLE IF NOT EXISTS questions (
    id TEXT PRIMARY KEY,
    lesson_id TEXT NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
    syllabus_id TEXT NOT NULL REFERENCES syllabi(id) ON DELETE CASCADE,
    topic_id TEXT NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
    question TEXT NOT NULL,
    options TEXT NOT NULL,                  -- JSON: 2-4 respuestas
    answer INTEGER NOT NULL,                -- índice de la correcta
    explain TEXT NOT NULL DEFAULT '',
    ef REAL NOT NULL DEFAULT 2.5,
    interval INTEGER NOT NULL DEFAULT 0,
    reps INTEGER NOT NULL DEFAULT 0,
    lapses INTEGER NOT NULL DEFAULT 0,
    ok_count INTEGER NOT NULL DEFAULT 0,
    ko_count INTEGER NOT NULL DEFAULT 0,
    due TEXT NOT NULL DEFAULT '',           -- YYYY-MM-DD; '' = aún no ha entrado en el repaso
    last_at TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS questions_due ON questions(due);
CREATE TABLE IF NOT EXISTS answers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question_id TEXT NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL REFERENCES users(id),
    day TEXT NOT NULL,
    ok INTEGER NOT NULL,
    source TEXT NOT NULL DEFAULT 'app',     -- app | telegram
    kind TEXT NOT NULL DEFAULT 'review',    -- lesson (preguntas al acabar la lección) | review (repaso espaciado)
    at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS answers_user_day ON answers(user_id, day);
-- Actividad por día (para la racha): lecciones terminadas y preguntas repasadas.
CREATE TABLE IF NOT EXISTS activity (
    user_id TEXT NOT NULL REFERENCES users(id),
    day TEXT NOT NULL,
    lessons INTEGER NOT NULL DEFAULT 0,
    reviews INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, day)
);
-- Lección del día ya enviada por Telegram (no se repite el envío).
CREATE TABLE IF NOT EXISTS sent (
    user_id TEXT NOT NULL REFERENCES users(id),
    day TEXT NOT NULL,
    at TEXT NOT NULL,
    PRIMARY KEY (user_id, day)
);
CREATE TABLE IF NOT EXISTS telegram_links (
    code TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id),
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS kv (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

_lock = threading.RLock()
_conn: sqlite3.Connection | None = None
_path: Path | None = None


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def open_db(path: Path) -> None:
    """Abre (o cambia) la base de datos. Crea la carpeta y las tablas si no existen."""
    global _conn, _path
    with _lock:
        if _conn is not None:
            _conn.close()
            _conn = None
        _path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        get_conn()


def get_conn() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        if _path is None:
            raise RuntimeError("Base de datos sin abrir")
        _conn = sqlite3.connect(_path, isolation_level=None, check_same_thread=False)
        _conn.row_factory = sqlite3.Row
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.execute("PRAGMA synchronous=NORMAL")
        _conn.execute("PRAGMA busy_timeout=5000")
        _conn.execute("PRAGMA foreign_keys=ON")
        _conn.executescript(SCHEMA)
        migrate(_conn)
    return _conn


# Columnas añadidas en versiones posteriores: (tabla, columna, definición). Se crean al arrancar (idempotente).
ADDED_COLUMNS: list[tuple[str, str, str]] = [
    # 1.2.0: temarios de idiomas: kind = general | language; lang = idioma que se aprende (en-GB, it-IT…)
    ("syllabi", "kind", "TEXT NOT NULL DEFAULT 'general'"),
    ("syllabi", "lang", "TEXT NOT NULL DEFAULT ''"),
]


def migrate(conn: sqlite3.Connection) -> None:
    for table, column, ddl in ADDED_COLUMNS:
        cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
        if column not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


@contextmanager
def tx():
    """Transacción de escritura. Todo lo que ocurre dentro es atómico."""
    with _lock:
        conn = get_conn()
        conn.execute("BEGIN IMMEDIATE")
        try:
            yield conn
        except BaseException:
            conn.execute("ROLLBACK")
            raise
        else:
            conn.execute("COMMIT")


def query(sql: str, params=()) -> list[sqlite3.Row]:
    with _lock:
        return get_conn().execute(sql, params).fetchall()


def query_one(sql: str, params=()) -> sqlite3.Row | None:
    with _lock:
        return get_conn().execute(sql, params).fetchone()


def kv_get(key: str, default=None):
    row = query_one("SELECT value FROM kv WHERE key=?", (key,))
    return json.loads(row["value"]) if row else default


def kv_set(key: str, value) -> None:
    with tx() as conn:
        conn.execute("INSERT INTO kv (key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                     (key, json.dumps(value)))
