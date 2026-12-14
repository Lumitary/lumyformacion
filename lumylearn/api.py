"""Rutas de la API."""
import logging
import re
import shutil
import time

from . import ai, auth, config, db, study, telegram
from .errors import ApiError
from .httpd import Response, clear_cookie, route, session_cookie
from .version import CHANGES, VERSION

log = logging.getLogger("lumylearn.api")
_STARTED = time.monotonic()
_HHMM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def _str(data: dict, key: str, max_len: int, required=True) -> str | None:
    v = data.get(key)
    if v is None and not required:
        return None
    if not isinstance(v, str) or len(v) > max_len:
        raise ApiError(400, "invalid", "Datos no válidos.")
    return v


def _user_row(uid: str):
    return db.query_one("SELECT * FROM users WHERE id=?", (uid,))


# ------------------------------------------------------------------ estado

@route("GET", "/health")
def health(req):
    """Comprobación de que la app está viva (la usan LumyPanel y el mantenimiento diario). Público y sin datos
    personales. 200 + ok:true si la base de datos responde; 503 si no. La IA y Telegram solo se informan."""
    checks, problems = {}, []
    try:
        db.query_one("SELECT COUNT(*) FROM users")
        with db.tx():
            pass
        checks["db"] = "ok"
    except Exception as e:  # noqa: BLE001
        log.warning("Health: la base de datos no responde: %s", e)
        checks["db"] = "error"
        problems.append(f"La base de datos no responde ({str(e)[:120]})")
    try:
        checks["disk_free_mb"] = shutil.disk_usage(config.settings.db_path.parent).free // 2**20
    except OSError:
        checks["disk_free_mb"] = None
    checks["ai"] = ai.provider() if ai.enabled() else "off"
    checks["telegram"] = "on" if telegram.enabled() else "off"
    if not problems:
        checks["lessons"] = db.query_one("SELECT COUNT(*) AS n FROM lessons")["n"]
    data = {"ok": not problems, "app": "LumyLearn", "version": VERSION,
            "uptime_s": int(time.monotonic() - _STARTED), "checks": checks}
    if problems:
        data["message"] = "; ".join(problems)
        return Response(503, data)
    return data


@route("GET", "/version")
def version(req):
    return {"version": VERSION, "changes": [{"version": v, "date": d, "items": i} for v, d, i in CHANGES]}


# ------------------------------------------------------------------ autenticación

@route("POST", "/auth/register")
def register(req):
    data = req.json()
    key = "reg:" + req.ip
    auth.check_throttle(key)
    try:
        auth.check_invite(_str(data, "invite_code", 60))
    except ApiError as err:
        if err.code == "bad_invite":
            auth.record_failure(key)
        raise
    with db.tx() as conn:
        uid = auth.create_user(conn, _str(data, "username", 64), _str(data, "display_name", 80), _str(data, "password", 300))
        study.seed_user(conn, uid)
        token = auth.create_session(conn, uid, req.headers.get("User-Agent"))
    return Response(200, {"user": auth.public_user(_user_row(uid))}, [session_cookie(token)])


@route("POST", "/auth/login")
def login(req):
    data = req.json()
    key = "login:" + req.ip
    auth.check_throttle(key)
    username = _str(data, "username", 64).strip()
    password = _str(data, "password", 300)
    row = db.query_one("SELECT * FROM users WHERE username = ?", (username,))
    if not row:
        auth.fake_verify(password)
    if not row or not auth.verify_password(row["password_hash"], password):
        auth.record_failure(key)
        raise ApiError(401, "bad_credentials", "Usuario o contraseña incorrectos.")
    if not row["active"]:
        raise ApiError(403, "inactive", "Tu cuenta está desactivada.")
    auth.clear_failures(key)
    with db.tx() as conn:
        token = auth.create_session(conn, row["id"], req.headers.get("User-Agent"))
    return Response(200, {"user": auth.public_user(row)}, [session_cookie(token)])


@route("POST", "/auth/logout")
def logout(req):
    if req.token:
        auth.delete_session(req.token)
    return Response(200, {"ok": True}, [clear_cookie()])


@route("GET", "/auth/info")
def auth_info(req):
    return {"register": bool(config.settings.invite_code), "version": VERSION}


# ------------------------------------------------------------------ cuenta

@route("GET", "/me", auth="user")
def me(req):
    return {"user": auth.public_user(req.user), "version": VERSION, "ai": ai.enabled(),
            "telegram": telegram.status(req.user)}


@route("PATCH", "/me", auth="user")
def update_me(req):
    data = req.json()
    fields = {}
    name = _str(data, "display_name", 80, required=False)
    if name is not None:
        name = name.strip()
        if not 1 <= len(name) <= 50:
            raise ApiError(400, "bad_name", "El nombre debe tener entre 1 y 50 caracteres.")
        fields["display_name"] = name
    send_at = _str(data, "send_at", 5, required=False)
    if send_at is not None:
        if not _HHMM.match(send_at):
            raise ApiError(400, "invalid", "Hora no válida (HH:MM).")
        fields["send_at"] = send_at
    days = _str(data, "send_days", 7, required=False)
    if days is not None:
        clean = "".join(sorted(set(c for c in days if c in "1234567")))
        if not clean or len(clean) != len(days):
            raise ApiError(400, "invalid", "Elige al menos un día.")
        fields["send_days"] = clean
    if "tg_enabled" in data:
        fields["tg_enabled"] = 1 if data["tg_enabled"] else 0
    if "tts_rate" in data:
        r = data["tts_rate"]
        if isinstance(r, bool) or not isinstance(r, (int, float)) or not 0.5 <= r <= 2.0:
            raise ApiError(400, "invalid", "Velocidad no válida.")
        fields["tts_rate"] = round(float(r), 2)
    voice = _str(data, "tts_voice", 200, required=False)
    if voice is not None:
        fields["tts_voice"] = voice
    if fields:
        with db.tx() as conn:
            conn.execute(f"UPDATE users SET {', '.join(k + '=?' for k in fields)} WHERE id=?", (*fields.values(), req.user["id"]))
    return {"user": auth.public_user(_user_row(req.user["id"]))}


@route("POST", "/me/password", auth="user")
def change_password(req):
    data = req.json()
    if not auth.verify_password(req.user["password_hash"], _str(data, "current", 300)):
        raise ApiError(400, "bad_password", "La contraseña actual no es correcta.")
    new = _str(data, "new", 300)
    auth.check_password_rules(new)
    with db.tx() as conn:
        conn.execute("UPDATE users SET password_hash=? WHERE id=?", (auth.hash_password(new), req.user["id"]))
        auth.delete_user_sessions(conn, req.user["id"], except_token=req.token)
    return {"ok": True}


# ------------------------------------------------------------------ hoy

@route("GET", "/today", auth="user")
def today(req):
    u = req.user
    day = study.today()
    return {"day": day, "study_day": study.is_study_day(u, day), "items": study.today_items(u, day),
            "review": {"due": study.review_count(u["id"], day), "done": study.review_done_today(u["id"], day),
                       "max": config.settings.review_max},
            "streak": study.streak(u, day), "ai": ai.enabled(), "version": VERSION}


@route("POST", "/today/generate", auth="user")
def today_generate(req):
    """Genera ahora las lecciones del día que falten (botón «Preparar ahora» / «Reintentar»)."""
    items = study.today_items(req.user, generate=True)
    return {"items": items}


# ------------------------------------------------------------------ lecciones

@route("GET", "/lessons/{id}", auth="user")
def lesson(req):
    les = study.lesson_public(study.lesson_row(req.user["id"], req.params["id"]))
    les["listen"] = study.listen_text(les)
    return {"lesson": les}


@route("POST", "/lessons/{id}/complete", auth="user")
def lesson_complete(req):
    study.complete_lesson(req.user["id"], req.params["id"])
    study.prepare_ahead_async(req.user["id"])
    return {"lesson": study.lesson_public(study.lesson_row(req.user["id"], req.params["id"]))}


@route("POST", "/lessons/{id}/regenerate", auth="user")
def lesson_regenerate(req):
    row = study.lesson_row(req.user["id"], req.params["id"])
    try:
        study.generate_lesson(row["topic_id"], force=True)
    except ai.AIError as e:
        raise ApiError(502, "ai_error", f"No se ha podido regenerar: {e}")
    les = study.lesson_public(study.lesson_row(req.user["id"], req.params["id"]))
    les["listen"] = study.listen_text(les)
    return {"lesson": les}


@route("POST", "/topics/{id}/lesson", auth="user")
def topic_lesson(req):
    """Lección de un tema concreto (la genera si no existe). Para estudiar un tema fuera de orden."""
    study.topic_row(req.user["id"], req.params["id"])
    try:
        lid = study.generate_lesson(req.params["id"])
    except ai.AIError as e:
        raise ApiError(502, "ai_error", f"No se ha podido generar la lección: {e}")
    return {"lesson_id": lid}


@route("POST", "/questions/{id}/answer", auth="user")
def question_answer(req):
    data = req.json()
    return study.answer(req.user["id"], req.params["id"], data.get("choice"), source="app")


@route("GET", "/review", auth="user")
def review(req):
    q = study.review_queue(req.user["id"])
    return {"questions": [{**study.question_public(x), "topic_title": x["topic_title"], "syllabus_title": x["syllabus_title"],
                           "emoji": x["emoji"], "lang": x["lang"] or ""} for x in q],
            "done": study.review_done_today(req.user["id"]), "max": config.settings.review_max}


@route("GET", "/progress", auth="user")
def progress(req):
    return study.progress(req.user)


# ------------------------------------------------------------------ temarios

@route("GET", "/syllabi", auth="user")
def syllabi(req):
    return {"syllabi": study.list_syllabi(req.user["id"]), "ai": ai.enabled(), "languages": study.LANGUAGES}


@route("POST", "/syllabi", auth="user")
def syllabus_create(req):
    data = req.json()
    with db.tx() as conn:
        sid = study.create_syllabus(conn, req.user["id"], data)
    return {"syllabus": study.syllabus_public(study.syllabus_row(req.user["id"], sid), with_topics=True)}


@route("POST", "/syllabi/placement", auth="user")
def syllabus_placement(req):
    """Prueba de nivel inicial para ajustar el índice que propondrá la IA."""
    return study.placement(req.json())


@route("POST", "/syllabi/propose", auth="user")
def syllabus_propose(req):
    return study.propose(req.json())


@route("POST", "/syllabi/seed", auth="user")
def syllabus_seed(req):
    """Vuelve a crear los temarios iniciales que se hayan borrado."""
    with db.tx() as conn:
        n = study.seed_user(conn, req.user["id"])
    return {"created": n}


@route("GET", "/syllabi/{id}", auth="user")
def syllabus_get(req):
    return {"syllabus": study.syllabus_public(study.syllabus_row(req.user["id"], req.params["id"]), with_topics=True)}


@route("PATCH", "/syllabi/{id}", auth="user")
def syllabus_update(req):
    study.update_syllabus(req.user["id"], req.params["id"], req.json())
    return syllabus_get(req)


@route("DELETE", "/syllabi/{id}", auth="user")
def syllabus_delete(req):
    study.delete_syllabus(req.user["id"], req.params["id"])
    return {"ok": True}


@route("POST", "/syllabi/{id}/move", auth="user")
def syllabus_move(req):
    study.move_syllabus(req.user["id"], req.params["id"], (req.json().get("dir") or ""))
    return {"syllabi": study.list_syllabi(req.user["id"])}


@route("POST", "/syllabi/{id}/topics", auth="user")
def topic_add(req):
    study.add_topic(req.user["id"], req.params["id"], req.json())
    return syllabus_get(req)


def _topic_syllabus(req):
    t = study.topic_row(req.user["id"], req.params["id"])
    return {"syllabus": study.syllabus_public(study.syllabus_row(req.user["id"], t["syllabus_id"]), with_topics=True)}


@route("PATCH", "/topics/{id}", auth="user")
def topic_update(req):
    study.update_topic(req.user["id"], req.params["id"], req.json())
    return _topic_syllabus(req)


@route("DELETE", "/topics/{id}", auth="user")
def topic_delete(req):
    sid = study.topic_row(req.user["id"], req.params["id"])["syllabus_id"]
    study.delete_topic(req.user["id"], req.params["id"])
    return {"syllabus": study.syllabus_public(study.syllabus_row(req.user["id"], sid), with_topics=True)}


@route("POST", "/topics/{id}/move", auth="user")
def topic_move(req):
    d = req.json().get("dir")
    if d not in ("up", "down"):
        raise ApiError(400, "invalid", "Dirección no válida.")
    study.move_topic(req.user["id"], req.params["id"], d)
    return _topic_syllabus(req)


@route("POST", "/topics/{id}/skip", auth="user")
def topic_skip(req):
    study.skip_topic(req.user["id"], req.params["id"], skip=bool(req.json().get("skip", True)))
    return _topic_syllabus(req)


@route("POST", "/topics/{id}/repeat", auth="user")
def topic_repeat(req):
    study.repeat_topic(req.user["id"], req.params["id"])
    return _topic_syllabus(req)


# ------------------------------------------------------------------ Telegram

@route("GET", "/telegram", auth="user")
def tg_status(req):
    return telegram.status(req.user)


@route("POST", "/telegram/link", auth="user")
def tg_link(req):
    if not telegram.enabled():
        raise ApiError(400, "no_bot", "El bot no está configurado (TELEGRAM_BOT_TOKEN en el .env del servidor).")
    return telegram.start_link(req.user["id"])


@route("DELETE", "/telegram/link", auth="user")
def tg_unlink(req):
    telegram.unlink(req.user["id"])
    return telegram.status(_user_row(req.user["id"]))


@route("POST", "/telegram/test", auth="user")
def tg_test(req):
    """Envía ahora la lección del día por Telegram (para probar)."""
    if not telegram.enabled() or not req.user["telegram_chat_id"]:
        raise ApiError(400, "not_linked", "Vincula primero el bot de Telegram.")
    try:
        telegram.send_today(req.user)
    except telegram.TelegramError as e:
        raise ApiError(502, "telegram", f"Telegram no ha aceptado el mensaje: {e}")
    return {"ok": True}
