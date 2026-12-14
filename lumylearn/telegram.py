"""Bot de Telegram de LumyLearn.

Un bot propio (se crea con @BotFather; token en TELEGRAM_BOT_TOKEN), separado de los de LumyPanel, LumyHogar y
LumyMarket. Se vincula desde Ajustes → Telegram con un código de un solo uso.

- A la hora de cada persona (por defecto 07:30, lunes a viernes) envía la lección del día de cada temario activo,
  con botones para contestar sus preguntas y para empezar el repaso.
- Comandos: /hoy, /repaso, /progreso, /ayuda.
- Las preguntas se contestan con botones (A, B, C, D); la corrección y la explicación salen en el mismo mensaje.

API HTTP de Telegram con urllib (sin librerías), escucha por getUpdates (long polling), igual que LumyMarket."""
import html
import json
import logging
import re
import secrets
import threading
from datetime import datetime, timedelta, timezone

from . import config, db, study

log = logging.getLogger("lumylearn.telegram")
LINK_MINUTES = 15
MAX_TEXT = 4000
LETTERS = "ABCD"
_stop = threading.Event()
_threads: list = []
_bot_name: dict = {"name": None}

COMMANDS = [
    ("hoy", "La lección de hoy"),
    ("repaso", "Repaso de las preguntas que tocan hoy"),
    ("progreso", "Racha y avance de cada temario"),
    ("ayuda", "Qué puedo hacer"),
]


class TelegramError(Exception):
    pass


def _http(method: str, params: dict | None = None, timeout: int = 15):
    import urllib.error
    import urllib.request
    token = config.settings.telegram_token
    if not token:
        raise TelegramError("Falta TELEGRAM_BOT_TOKEN en el .env")
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/{method}", data=json.dumps(params or {}).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        try:
            data = json.load(e)
        except Exception:  # noqa: BLE001
            raise TelegramError(f"HTTP {e.code}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise TelegramError(f"Sin conexión con Telegram ({e})") from None
    if not data.get("ok"):
        raise TelegramError(data.get("description") or "Telegram rechazó la petición")
    return data.get("result")


caller = _http            # los tests lo sustituyen


def enabled() -> bool:
    return bool(config.settings.telegram_token)


def bot_username() -> str | None:
    if _bot_name["name"] is None and enabled():
        try:
            _bot_name["name"] = (caller("getMe") or {}).get("username")
        except TelegramError as e:
            log.warning("No se pudo consultar el bot: %s", e)
    return _bot_name["name"]


def esc(v) -> str:
    """Escapa para el HTML de Telegram. El texto en otro idioma ([[…]], temarios de idiomas) sale en cursiva."""
    text = html.escape(str(v if v is not None else ""), quote=False)
    return re.sub(r"\[\[(.+?)\]\]", r"<i>\1</i>", text, flags=re.S)


def chunks(text: str, size: int = MAX_TEXT) -> list[str]:
    """Parte un texto largo por párrafos para no pasar del límite de Telegram."""
    out, cur = [], ""
    for para in text.split("\n\n"):
        while len(para) > size:
            out.append(para[:size])
            para = para[size:]
        if cur and len(cur) + 2 + len(para) > size:
            out.append(cur)
            cur = para
        else:
            cur = f"{cur}\n\n{para}" if cur else para
    if cur:
        out.append(cur)
    return out or [""]


def send(chat_id: str, text: str, rows: list | None = None, message_id: int | None = None) -> None:
    parts = chunks(text)
    for i, part in enumerate(parts):
        params = {"chat_id": chat_id, "text": part, "parse_mode": "HTML", "disable_web_page_preview": True}
        if rows and i == len(parts) - 1:
            params["reply_markup"] = {"inline_keyboard": rows}
        if message_id and len(parts) == 1:
            caller("editMessageText", {**params, "message_id": message_id})
        else:
            caller("sendMessage", params)


def _url(path: str) -> str:
    base = config.settings.app_url
    return f"{base}{path}" if base else ""


def app_button(text: str, path: str) -> dict | None:
    u = _url(path)
    return {"text": text, "url": u} if u else None


# ------------------------------------------------------------------ vincular

def start_link(uid: str) -> dict:
    code = secrets.token_hex(4).upper()
    expires = (datetime.now(timezone.utc) + timedelta(minutes=LINK_MINUTES)).isoformat()
    with db.tx() as conn:
        conn.execute("DELETE FROM telegram_links WHERE user_id=? OR expires_at < ?", (uid, db.now()))
        conn.execute("INSERT INTO telegram_links (code, user_id, expires_at) VALUES (?,?,?)", (code, uid, expires))
    bot = bot_username()
    return {"code": code, "bot": bot, "link": f"https://t.me/{bot}?start={code}" if bot else None, "minutes": LINK_MINUTES}


def unlink(uid: str) -> None:
    with db.tx() as conn:
        conn.execute("UPDATE users SET telegram_chat_id='', telegram_name='' WHERE id=?", (uid,))


def status(user) -> dict:
    return {"enabled": enabled(), "bot": bot_username() if enabled() else None, "linked": bool(user["telegram_chat_id"]),
            "name": user["telegram_name"] or "", "send_enabled": bool(user["tg_enabled"]),
            "send_at": user["send_at"], "send_days": user["send_days"]}


# ------------------------------------------------------------------ textos

def help_text() -> str:
    return ("<b>LumyLearn</b> 📚\n"
            "/hoy · la lección de hoy\n"
            "/repaso · las preguntas que tocan hoy\n"
            "/progreso · racha y avance\n"
            "/ayuda · esta ayuda\n\n"
            "Cada día de estudio te mando la lección a tu hora (se cambia en LumyLearn → Ajustes).")


def lesson_text(les: dict) -> str:
    head = f"{les['emoji']} <b>{esc(les['syllabus_title'])}</b> · {esc(les['level_name'])}\n<b>{esc(les['title'])}</b>"
    parts = [head, esc(les["explanation"])]
    if les.get("example"):
        parts.append("💼 <b>Ejemplo práctico</b>\n" + esc(les["example"]))
    if les.get("key_points"):
        parts.append("🔑 <b>Ideas clave</b>\n" + "\n".join(f"• {esc(p)}" for p in les["key_points"]))
    return "\n\n".join(parts)


def lesson_rows(les: dict) -> list:
    pending = sum(1 for q in les["questions"] if not q["answered"])
    row1 = []
    if pending and not les["completed_at"]:
        row1.append({"text": f"📝 Preguntas ({pending})", "callback_data": f"lq:{les['id']}"})
    elif not les["completed_at"]:
        row1.append({"text": "✅ Hecha", "callback_data": f"done:{les['id']}"})
    btn = app_button("🎧 Escuchar", f"/#/leccion/{les['id']}")
    if btn:
        row1.append(btn)
    return [row1] if row1 else []


def question_text(q, header: str = "") -> str:
    opts = json.loads(q["options"]) if isinstance(q["options"], str) else q["options"]
    lines = [header] if header else []
    lines.append(f"❓ <b>{esc(q['question'])}</b>")
    lines += [f"{LETTERS[i]}) {esc(o)}" for i, o in enumerate(opts)]
    return "\n".join(lines)


def question_rows(q, mode: str) -> list:
    opts = json.loads(q["options"]) if isinstance(q["options"], str) else q["options"]
    return [[{"text": LETTERS[i], "callback_data": f"a:{q['id']}:{i}:{mode}"} for i in range(len(opts))]]


def today_messages(user, generate: bool = True) -> list[tuple[str, list]]:
    """Mensajes de la lección del día (uno o varios por temario)."""
    day = study.today()
    out = []
    items = study.today_items(user, day, generate=generate)
    for it in items:
        s = it["syllabus"]
        if it.get("finished"):
            out.append((f"{s['emoji']} <b>{esc(s['title'])}</b>\n🎉 Has terminado todos los temas. Añade más en la app.", []))
        elif it["lesson"]:
            les = study.lesson_public(study.lesson_row(user["id"], it["lesson"]["id"]))
            done = "\n\n✅ <i>Ya la terminaste hoy.</i>" if les["completed_at"] else ""
            out.append((lesson_text(les) + done, lesson_rows(les)))
        else:
            why = f" ({esc(it['error'])})" if it["error"] else ""
            out.append((f"{s['emoji']} <b>{esc(s['title'])}</b>\nHoy toca «{esc(it['topic']['title'])}», pero no he podido "
                        f"preparar la lección{why}. Pruébalo más tarde con /hoy.", []))
    if not items:
        out.append(("No tienes temarios activos. Actívalos en LumyLearn → Temarios.", []))
    n = study.review_count(user["id"], day)
    if n:
        out.append((f"🔁 Hoy tienes <b>{n}</b> pregunta{'s' if n != 1 else ''} de repaso.",
                    [[{"text": "Empezar repaso", "callback_data": "rv"}]]))
    return out


def progress_text(user) -> str:
    p = study.progress(user)
    st = p["streak"]
    lines = [f"🔥 Racha: <b>{st['current']}</b> día{'s' if st['current'] != 1 else ''} (mejor: {st['best']})"]
    for s in p["syllabi"]:
        cur = s["levels"][s["current_level"] - 1] if s["levels"] and 0 < s["current_level"] <= len(s["levels"]) else ""
        lines.append(f"{s['emoji']} {esc(s['title'])}: {s['done']}/{s['total']} temas · {esc(cur)}")
    if p["weak"]:
        lines.append("\n<b>Temas flojos</b>")
        lines += [f"• {esc(w['title'])} ({w['ko']} fallos)" for w in p["weak"][:5]]
    return "\n".join(lines)


# ------------------------------------------------------------------ preguntas

def ask_next(chat_id: str, user, mode: str, lesson_id: str = "") -> None:
    """Manda la siguiente pregunta: de la lección (mode «l») o del repaso (mode «r»)."""
    uid = user["id"]
    if mode == "l":
        q = study.lesson_quiz_next(uid, lesson_id)
        if q:
            return send(chat_id, question_text(q), question_rows(q, "l"))
        n = study.review_count(uid)
        rows = [[{"text": f"🔁 Repaso ({n})", "callback_data": "rv"}]] if n else []
        return send(chat_id, "✅ Lección terminada. ¡Bien!" + ("" if n else " Por hoy no te queda repaso."), rows)
    queue = study.review_queue(uid)
    if not queue:
        done = study.review_done_today(uid)
        return send(chat_id, f"🎉 Repaso de hoy terminado ({done} pregunta{'s' if done != 1 else ''})." if done
                    else "No tienes preguntas de repaso para hoy.")
    q = queue[0]
    header = f"🔁 {q['emoji']} <i>{esc(q['topic_title'])}</i> · quedan {len(queue)}"
    send(chat_id, question_text(q, header), question_rows(q, "r"))


def _toast(cq_id, text: str) -> None:
    try:
        caller("answerCallbackQuery", {"callback_query_id": cq_id, "text": text[:190]})
    except TelegramError:
        pass


def handle_callback(cq: dict) -> None:
    data = cq.get("data") or ""
    msg = cq.get("message") or {}
    chat_id = str((msg.get("chat") or {}).get("id"))
    user = db.query_one("SELECT * FROM users WHERE telegram_chat_id=? AND active=1", (chat_id,))
    if not user:
        return _toast(cq.get("id"), "Vincula primero tu cuenta en LumyLearn → Ajustes → Telegram.")
    uid = user["id"]
    try:
        if data.startswith("a:"):
            _, qid, choice, mode = data.split(":")
            q = study.question_row(uid, qid)
            if mode == "r" and q["due"] > study.today():
                return _toast(cq.get("id"), "Esa pregunta ya la has contestado.")
            if mode == "l" and q["last_at"]:
                return _toast(cq.get("id"), "Esa pregunta ya la has contestado.")
            res = study.answer(uid, qid, int(choice), source="telegram")
            opts = json.loads(q["options"])
            verdict = "✅ <b>¡Correcto!</b>" if res["ok"] else f"❌ <b>No.</b> Era la {LETTERS[res['answer']]}) {esc(opts[res['answer']])}"
            when = "mañana" if res["interval"] == 1 else f"en {res['interval']} días"
            text = question_text(q) + f"\n\n{verdict}\n{esc(res['explain'])}\n<i>Vuelve {when}.</i>"
            try:
                send(chat_id, text, None, message_id=msg.get("message_id"))
            except TelegramError:
                send(chat_id, text)
            _toast(cq.get("id"), "¡Bien!" if res["ok"] else "A repasar")
            return ask_next(chat_id, user, mode, q["lesson_id"])
        if data.startswith("lq:"):
            _toast(cq.get("id"), "Vamos con las preguntas")
            return ask_next(chat_id, user, "l", data[3:])
        if data.startswith("done:"):
            study.complete_lesson(uid, data[5:])
            study.prepare_ahead_async(uid)
            _toast(cq.get("id"), "Lección marcada como hecha")
            return ask_next(chat_id, user, "l", data[5:])
        if data == "rv":
            _toast(cq.get("id"), "Empezamos el repaso")
            return ask_next(chat_id, user, "r")
    except study.ApiError as e:
        return _toast(cq.get("id"), e.message)
    return _toast(cq.get("id"), "Este botón ya no vale.")


# ------------------------------------------------------------------ mensajes

def handle_update(update: dict) -> None:
    if update.get("callback_query"):
        return handle_callback(update["callback_query"])
    msg = update.get("message") or {}
    chat = msg.get("chat") or {}
    text = (msg.get("text") or "").strip()
    if chat.get("type") != "private" or not text:
        return None
    chat_id = str(chat.get("id"))
    who = " ".join(filter(None, [chat.get("first_name"), chat.get("last_name")])) or chat.get("username") or ""
    cmd, _, arg = text.partition(" ")
    cmd = cmd.split("@")[0].lower()
    user = db.query_one("SELECT * FROM users WHERE telegram_chat_id=? AND active=1", (chat_id,))
    if cmd == "/start" and arg.strip():
        code = arg.strip().upper()
        link = db.query_one("SELECT * FROM telegram_links WHERE code=? AND expires_at > ?", (code, db.now()))
        if not link:
            return send(chat_id, "Ese código no vale o ha caducado. Genera otro en LumyLearn → Ajustes → Telegram.")
        with db.tx() as conn:
            conn.execute("UPDATE users SET telegram_chat_id='', telegram_name='' WHERE telegram_chat_id=?", (chat_id,))
            conn.execute("UPDATE users SET telegram_chat_id=?, telegram_name=? WHERE id=?", (chat_id, who[:80], link["user_id"]))
            conn.execute("DELETE FROM telegram_links WHERE code=?", (code,))
        u = db.query_one("SELECT * FROM users WHERE id=?", (link["user_id"],))
        days = " ".join("LMXJVSD"[int(d) - 1] for d in u["send_days"])
        return send(chat_id, f"✅ Listo, {esc(u['display_name'])}. Te mandaré la lección a las {u['send_at']} ({days}).\n\n" + help_text())
    if not user:
        return send(chat_id, "Hola 👋 Este es el bot de LumyLearn. Para vincular tu cuenta entra en "
                             "LumyLearn → Ajustes → Telegram y pulsa «Vincular».")
    try:
        if cmd in ("/hoy", "/leccion", "/lección"):
            for t, rows in today_messages(user):
                send(chat_id, t, rows)
            return None
        if cmd == "/repaso":
            return ask_next(chat_id, user, "r")
        if cmd == "/progreso":
            return send(chat_id, progress_text(user))
        if cmd in ("/ayuda", "/help", "/start"):
            return send(chat_id, help_text())
        return send(chat_id, "No conozco ese comando. Escribe /ayuda para ver los que hay.")
    except TelegramError:
        raise
    except Exception:  # noqa: BLE001 — nunca dejar un comando sin respuesta
        log.exception("Error en el comando %s", cmd)
        return send(chat_id, "⚠️ Algo ha fallado. Queda apuntado en el registro de LumyLearn (app.log).")


# ------------------------------------------------------------------ envío programado

def send_today(user) -> bool:
    """Envía la lección del día a una persona (si tiene el bot vinculado). Devuelve True si se ha enviado."""
    if not enabled() or not user["telegram_chat_id"]:
        return False
    for t, rows in today_messages(user):
        send(user["telegram_chat_id"], t, rows)
    return True


def poll_once(timeout: int = 25) -> int:
    offset = int(db.kv_get("telegram_offset", 0) or 0)
    updates = caller("getUpdates", {"offset": offset, "timeout": timeout, "allowed_updates": ["message", "callback_query"]},
                     timeout=timeout + 10) or []
    for up in updates:
        try:
            handle_update(up)
        except TelegramError as e:
            log.warning("No se pudo responder en Telegram: %s", e)
        except Exception:  # noqa: BLE001
            log.exception("Error procesando un mensaje de Telegram")
        db.kv_set("telegram_offset", int(up["update_id"]) + 1)
    return len(updates)


def sync_commands() -> None:
    try:
        caller("setMyCommands", {"commands": [{"command": c, "description": d} for c, d in COMMANDS]})
    except TelegramError as e:
        log.warning("No se pudo registrar el menú de comandos: %s", e)


def _poll_loop() -> None:
    log.info("Bot de Telegram activo (@%s)", bot_username() or "?")
    sync_commands()
    while not _stop.is_set():
        try:
            poll_once()
        except TelegramError as e:
            log.warning("Telegram: %s; reintento en 30 s", e)
            _stop.wait(30)
        except Exception:  # noqa: BLE001
            log.exception("Error en la escucha de Telegram")
            _stop.wait(30)


def start() -> None:
    if not enabled() or any(t.is_alive() for t in _threads):
        return
    _stop.clear()
    _threads.clear()
    t = threading.Thread(target=_poll_loop, name="telegram", daemon=True)
    t.start()
    _threads.append(t)


def stop() -> None:
    _stop.set()
