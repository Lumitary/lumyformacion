"""Planificador (un hilo, cada 30 s): prepara la lección del día antes de la hora y la envía por Telegram.

Para cada persona y día de estudio (sus días en Ajustes, por defecto de lunes a viernes):
1. PREPARE_BEFORE_MIN minutos antes de su hora genera con la IA las lecciones del día que falten y deja adelantada
   la siguiente. Si alguna no se puede generar, avisa a LumyPanel (una vez al día).
2. A su hora (por defecto 07:30) envía la lección por el bot. Si la app estaba parada a esa hora, la envía en cuanto
   arranca, hasta 4 horas después; más tarde ya no (la lección sigue en la app y con /hoy).
No hace falta ninguna tarea programada aparte: lo hace la propia app (tarea «App»)."""
import logging
import threading
from datetime import datetime, timedelta

from . import ai, config, db, lumyhome_notify, study, telegram

log = logging.getLogger("lumylearn.scheduler")
SEND_WINDOW_H = 4
_stop = threading.Event()
_thread: dict = {"t": None}


def _at(day_dt: datetime, hhmm: str) -> datetime:
    hh, mm = (int(x) for x in hhmm.split(":"))
    return day_dt.replace(hour=hh, minute=mm, second=0, microsecond=0)


def notify(title: str, message: str, level: str = "warn") -> bool:
    s = config.settings
    if not s.lumyhome_token:
        return False
    return lumyhome_notify.notify(title, message, level=level, url=s.app_url, to=s.lumyhome_to)


def prepare(user, day: str) -> list[str]:
    """Genera las lecciones del día que falten. Devuelve los errores (texto) si alguna no se ha podido generar."""
    items = study.today_items(user, day, generate=True)
    errors = [f"{it['syllabus']['title']}: {it['error'] or 'la IA no está configurada'}"
              for it in items if it.get("topic") and not it.get("lesson")]
    if not errors:
        study.prepare_ahead(user["id"])
    return errors


def tick(now: datetime | None = None) -> dict:
    """Una pasada del planificador. Devuelve lo que ha hecho (para los tests y el log)."""
    now = now or datetime.now()
    day = study.today(now)
    done = {"prepared": [], "sent": [], "errors": []}
    for user in db.query("SELECT * FROM users WHERE active=1"):
        if not study.is_study_day(user, day):
            continue
        send_at = _at(now, user["send_at"] or config.settings.send_at)
        prep_at = send_at - timedelta(minutes=config.settings.prepare_before_min)
        key = f"prepared:{user['id']}:{day}"
        if now >= prep_at and not db.kv_get(key):
            errors = prepare(user, day)
            db.kv_set(key, 1)
            done["prepared"].append(user["username"])
            if errors:
                done["errors"] += errors
                log.warning("No se ha podido preparar la lección de hoy: %s", "; ".join(errors))
                if not ai.enabled():
                    msg = "La IA no está configurada (AI_URL, AI_KEY y AI_MODEL en el .env)."
                else:
                    msg = "; ".join(errors)
                notify("LumyLearn: no se ha podido generar la lección del día", msg)
        if (send_at <= now < send_at + timedelta(hours=SEND_WINDOW_H) and user["tg_enabled"] and user["telegram_chat_id"]
                and telegram.enabled()
                and not db.query_one("SELECT 1 FROM sent WHERE user_id=? AND day=?", (user["id"], day))):
            with db.tx() as conn:                       # se apunta antes: si falla, no se repite en bucle
                conn.execute("INSERT OR IGNORE INTO sent (user_id, day, at) VALUES (?,?,?)", (user["id"], day, db.now()))
            try:
                telegram.send_today(user)
                done["sent"].append(user["username"])
                log.info("Lección del día enviada por Telegram a %s", user["username"])
            except Exception as e:  # noqa: BLE001
                log.warning("No se pudo enviar la lección por Telegram: %s", e)
                notify("LumyLearn: no se pudo enviar la lección por Telegram", str(e))
    return done


def _loop() -> None:
    while not _stop.is_set():
        try:
            tick()
        except Exception:  # noqa: BLE001
            log.exception("Error en el planificador")
        _stop.wait(30)


def start() -> None:
    if _thread["t"] and _thread["t"].is_alive():
        return
    _stop.clear()
    _thread["t"] = threading.Thread(target=_loop, name="planificador", daemon=True)
    _thread["t"].start()


def stop() -> None:
    _stop.set()
