"""Lógica de estudio: temarios, lección del día, preguntas con repaso espaciado (SM-2 sencillo) y progreso.

- La lección del día de cada temario activo es el siguiente tema pendiente (por nivel y posición). Se genera con la IA
  una sola vez y se guarda: abrirla otra vez no la regenera. Si un día no se termina, al siguiente sigue siendo la misma.
- Al acabar una lección, sus preguntas entran en el repaso: vuelven al día siguiente y luego cada vez más espaciadas si
  se aciertan (1, 3, 3×facilidad… días); si se fallan, vuelven al día siguiente y bajan su facilidad.
- Sin IA todo sigue funcionando con lo ya generado; solo no se pueden crear lecciones nuevas."""
import json
import logging
import threading
import uuid
from datetime import date, datetime, timedelta

from . import ai, config, db
from .errors import ApiError
from .seeds import SEEDS

log = logging.getLogger("lumylearn.study")

MAX_SYLLABI = 30
MAX_TOPICS = 300
MIN_EF = 1.3


def today(now: datetime | None = None) -> str:
    return (now or datetime.now()).strftime("%Y-%m-%d")


def _d(day: str) -> date:
    return date.fromisoformat(day)


def add_days(day: str, n: int) -> str:
    return (_d(day) + timedelta(days=n)).isoformat()


def is_study_day(user, day: str) -> bool:
    return str(_d(day).isoweekday()) in (user["send_days"] or "12345")


# ------------------------------------------------------------------ temarios iniciales

def seed_user(conn, uid: str) -> int:
    """Crea los temarios iniciales que la persona aún no tenga. Devuelve cuántos ha creado."""
    have = {r["seed"] for r in conn.execute("SELECT seed FROM syllabi WHERE user_id=?", (uid,))}
    n = 0
    pos = conn.execute("SELECT COALESCE(MAX(position), 0) AS p FROM syllabi WHERE user_id=?", (uid,)).fetchone()["p"]
    for seed in SEEDS:
        if seed["seed"] in have:
            continue
        pos += 1
        create_syllabus(conn, uid, {**seed, "topics": [{"level": lv, "title": t, "summary": s} for lv, t, s in seed["topics"]]},
                        position=pos)
        n += 1
    return n


# ------------------------------------------------------------------ temarios

def _clean_levels(levels) -> list[str]:
    if not isinstance(levels, list) or not levels:
        return ["Nivel 1 · Fundamentos"]
    out = [str(x).strip()[:60] for x in levels if str(x).strip()][:8]
    return out or ["Nivel 1 · Fundamentos"]


def create_syllabus(conn, uid: str, data: dict, position: float | None = None) -> str:
    title = (data.get("title") or "").strip()[:80]
    if not title:
        raise ApiError(400, "invalid", "Ponle un título al temario.")
    if conn.execute("SELECT COUNT(*) AS n FROM syllabi WHERE user_id=?", (uid,)).fetchone()["n"] >= MAX_SYLLABI:
        raise ApiError(400, "too_many", f"Como mucho {MAX_SYLLABI} temarios.")
    levels = _clean_levels(data.get("levels"))
    if position is None:
        position = conn.execute("SELECT COALESCE(MAX(position), 0) + 1 AS p FROM syllabi WHERE user_id=?", (uid,)).fetchone()["p"]
    sid = str(uuid.uuid4())
    conn.execute("INSERT INTO syllabi (id, user_id, title, emoji, goal, context, levels, position, active, seed, created_at)"
                 " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                 (sid, uid, title, (data.get("emoji") or "📘").strip()[:8] or "📘", (data.get("goal") or "").strip()[:2000],
                  (data.get("context") or "").strip()[:1000], json.dumps(levels, ensure_ascii=False), position,
                  0 if data.get("active") is False else 1, data.get("seed") or "", db.now()))
    topics = data.get("topics") or []
    if not isinstance(topics, list) or len(topics) > MAX_TOPICS:
        raise ApiError(400, "invalid", "Índice no válido.")
    for i, t in enumerate(topics):
        if not isinstance(t, dict):
            raise ApiError(400, "invalid", "Índice no válido.")
        _insert_topic(conn, sid, t.get("title"), t.get("summary"), t.get("level"), len(levels), i + 1)
    return sid


def _insert_topic(conn, sid, title, summary, level, nlevels, position) -> str:
    title = (title or "").strip()[:160] if isinstance(title, str) else ""
    if not title:
        raise ApiError(400, "invalid", "Cada tema necesita un título.")
    try:
        level = min(max(int(level or 1), 1), nlevels)
    except (TypeError, ValueError):
        level = 1
    tid = str(uuid.uuid4())
    conn.execute("INSERT INTO topics (id, syllabus_id, level, position, title, summary, status, created_at)"
                 " VALUES (?,?,?,?,?,?, 'pending', ?)",
                 (tid, sid, level, position, title, (summary or "").strip()[:600] if isinstance(summary, str) else "", db.now()))
    return tid


def syllabus_row(uid: str, sid: str):
    row = db.query_one("SELECT * FROM syllabi WHERE id=? AND user_id=?", (sid, uid))
    if not row:
        raise ApiError(404, "not_found", "Ese temario no existe.")
    return row


def topic_row(uid: str, tid: str):
    row = db.query_one("SELECT t.*, s.user_id, s.levels FROM topics t JOIN syllabi s ON s.id=t.syllabus_id"
                       " WHERE t.id=? AND s.user_id=?", (tid, uid))
    if not row:
        raise ApiError(404, "not_found", "Ese tema no existe.")
    return row


def ordered_topics(sid: str) -> list:
    return db.query("SELECT t.*, l.id AS lesson_id, l.completed_at AS lesson_done FROM topics t"
                    " LEFT JOIN lessons l ON l.topic_id=t.id WHERE t.syllabus_id=? ORDER BY t.level, t.position", (sid,))


def next_topic(sid: str):
    return db.query_one("SELECT * FROM topics WHERE syllabus_id=? AND status='pending' ORDER BY level, position LIMIT 1", (sid,))


def syllabus_public(row, with_topics=False) -> dict:
    counts = db.query_one(
        "SELECT COUNT(*) AS total, SUM(status='done') AS done, SUM(status='skipped') AS skipped FROM topics WHERE syllabus_id=?",
        (row["id"],))
    nt = next_topic(row["id"])
    levels = json.loads(row["levels"] or "[]")
    out = {"id": row["id"], "title": row["title"], "emoji": row["emoji"], "goal": row["goal"], "context": row["context"],
           "levels": levels, "active": bool(row["active"]), "position": row["position"],
           "total": counts["total"] or 0, "done": counts["done"] or 0, "skipped": counts["skipped"] or 0,
           "next": {"id": nt["id"], "title": nt["title"], "level": nt["level"]} if nt else None,
           "current_level": nt["level"] if nt else len(levels)}
    if with_topics:
        out["topics"] = [{"id": t["id"], "level": t["level"], "title": t["title"], "summary": t["summary"],
                          "status": t["status"], "times": t["times"], "lesson_id": t["lesson_id"],
                          "next": bool(nt and t["id"] == nt["id"])} for t in ordered_topics(row["id"])]
    return out


def list_syllabi(uid: str) -> list[dict]:
    return [syllabus_public(r) for r in db.query("SELECT * FROM syllabi WHERE user_id=? ORDER BY position", (uid,))]


def update_syllabus(uid: str, sid: str, data: dict) -> None:
    row = syllabus_row(uid, sid)
    fields = {}
    for key, n in (("title", 80), ("emoji", 8), ("goal", 2000), ("context", 1000)):
        if key in data:
            v = data[key]
            if not isinstance(v, str):
                raise ApiError(400, "invalid", "Datos no válidos.")
            v = v.strip()[:n]
            if key == "title" and not v:
                raise ApiError(400, "invalid", "Ponle un título al temario.")
            fields[key] = v or ("📘" if key == "emoji" else "")
    if "active" in data:
        fields["active"] = 1 if data["active"] else 0
    if "levels" in data:
        levels = _clean_levels(data["levels"])
        maxlv = db.query_one("SELECT COALESCE(MAX(level), 1) AS m FROM topics WHERE syllabus_id=?", (sid,))["m"]
        if len(levels) < maxlv:
            raise ApiError(400, "invalid", "Hay temas en un nivel que quitas: muévelos antes.")
        fields["levels"] = json.dumps(levels, ensure_ascii=False)
    if not fields:
        return
    with db.tx() as conn:
        conn.execute(f"UPDATE syllabi SET {', '.join(k + '=?' for k in fields)} WHERE id=?", (*fields.values(), row["id"]))


def delete_syllabus(uid: str, sid: str) -> None:
    syllabus_row(uid, sid)
    with db.tx() as conn:
        conn.execute("DELETE FROM syllabi WHERE id=?", (sid,))


def move_syllabus(uid: str, sid: str, direction: str) -> None:
    rows = db.query("SELECT id FROM syllabi WHERE user_id=? ORDER BY position", (uid,))
    ids = [r["id"] for r in rows]
    if sid not in ids:
        raise ApiError(404, "not_found", "Ese temario no existe.")
    i = ids.index(sid)
    j = i - 1 if direction == "up" else i + 1
    if 0 <= j < len(ids):
        ids[i], ids[j] = ids[j], ids[i]
    with db.tx() as conn:
        for n, x in enumerate(ids, 1):
            conn.execute("UPDATE syllabi SET position=? WHERE id=?", (n, x))


# ------------------------------------------------------------------ temas (índice editable)

def add_topic(uid: str, sid: str, data: dict) -> str:
    row = syllabus_row(uid, sid)
    levels = json.loads(row["levels"] or "[]")
    if db.query_one("SELECT COUNT(*) AS n FROM topics WHERE syllabus_id=?", (sid,))["n"] >= MAX_TOPICS:
        raise ApiError(400, "too_many", f"Como mucho {MAX_TOPICS} temas por temario.")
    level = data.get("level") or 1
    after = data.get("after")
    with db.tx() as conn:
        if after:
            ref = conn.execute("SELECT * FROM topics WHERE id=? AND syllabus_id=?", (after, sid)).fetchone()
            if not ref:
                raise ApiError(404, "not_found", "Ese tema no existe.")
            level = ref["level"]
            nxt = conn.execute("SELECT position FROM topics WHERE syllabus_id=? AND level=? AND position>? ORDER BY position LIMIT 1",
                               (sid, level, ref["position"])).fetchone()
            pos = (ref["position"] + nxt["position"]) / 2 if nxt else ref["position"] + 1
        else:
            pos = conn.execute("SELECT COALESCE(MAX(position), 0) + 1 AS p FROM topics WHERE syllabus_id=? AND level=?",
                               (sid, level)).fetchone()["p"]
        return _insert_topic(conn, sid, data.get("title"), data.get("summary"), level, max(1, len(levels)), pos)


def update_topic(uid: str, tid: str, data: dict) -> None:
    t = topic_row(uid, tid)
    levels = json.loads(t["levels"] or "[]")
    fields = {}
    if "title" in data:
        v = data["title"].strip()[:160] if isinstance(data["title"], str) else ""
        if not v:
            raise ApiError(400, "invalid", "El tema necesita un título.")
        fields["title"] = v
    if "summary" in data:
        if not isinstance(data["summary"], str):
            raise ApiError(400, "invalid", "Datos no válidos.")
        fields["summary"] = data["summary"].strip()[:600]
    if "level" in data:
        try:
            lv = int(data["level"])
        except (TypeError, ValueError):
            raise ApiError(400, "invalid", "Nivel no válido.")
        if not 1 <= lv <= max(1, len(levels)):
            raise ApiError(400, "invalid", "Nivel no válido.")
        if lv != t["level"]:
            fields["level"] = lv
            fields["position"] = db.query_one("SELECT COALESCE(MAX(position), 0) + 1 AS p FROM topics WHERE syllabus_id=? AND level=?",
                                              (t["syllabus_id"], lv))["p"]
    if fields:
        with db.tx() as conn:
            conn.execute(f"UPDATE topics SET {', '.join(k + '=?' for k in fields)} WHERE id=?", (*fields.values(), tid))


def delete_topic(uid: str, tid: str) -> None:
    topic_row(uid, tid)
    with db.tx() as conn:
        conn.execute("DELETE FROM topics WHERE id=?", (tid,))


def move_topic(uid: str, tid: str, direction: str) -> None:
    """Sube o baja un tema en el índice. En el borde de su nivel pasa al nivel de al lado."""
    t = topic_row(uid, tid)
    nlevels = max(1, len(json.loads(t["levels"] or "[]")))
    same = [r for r in ordered_topics(t["syllabus_id"]) if r["level"] == t["level"]]
    ids = [r["id"] for r in same]
    i = ids.index(tid)
    with db.tx() as conn:
        if direction == "up" and i > 0:
            a, b = same[i - 1], same[i]
            conn.execute("UPDATE topics SET position=? WHERE id=?", (a["position"], b["id"]))
            conn.execute("UPDATE topics SET position=? WHERE id=?", (b["position"], a["id"]))
        elif direction == "down" and i < len(same) - 1:
            a, b = same[i], same[i + 1]
            conn.execute("UPDATE topics SET position=? WHERE id=?", (b["position"], a["id"]))
            conn.execute("UPDATE topics SET position=? WHERE id=?", (a["position"], b["id"]))
        elif direction == "up" and t["level"] > 1:
            p = conn.execute("SELECT COALESCE(MAX(position), 0) + 1 AS p FROM topics WHERE syllabus_id=? AND level=?",
                             (t["syllabus_id"], t["level"] - 1)).fetchone()["p"]
            conn.execute("UPDATE topics SET level=?, position=? WHERE id=?", (t["level"] - 1, p, tid))
        elif direction == "down" and t["level"] < nlevels:
            p = conn.execute("SELECT COALESCE(MIN(position), 1) - 1 AS p FROM topics WHERE syllabus_id=? AND level=?",
                             (t["syllabus_id"], t["level"] + 1)).fetchone()["p"]
            conn.execute("UPDATE topics SET level=?, position=? WHERE id=?", (t["level"] + 1, p, tid))


def skip_topic(uid: str, tid: str, skip: bool = True) -> None:
    t = topic_row(uid, tid)
    if skip and t["status"] == "done":
        raise ApiError(400, "invalid", "Ese tema ya está hecho.")
    with db.tx() as conn:
        conn.execute("UPDATE topics SET status=? WHERE id=?", ("skipped" if skip else "pending", tid))
        # Si era la lección de hoy y aún no estaba hecha, deja de serlo.
        conn.execute("UPDATE lessons SET first_day='' WHERE topic_id=? AND completed_at=''", (tid,))


def repeat_topic(uid: str, tid: str) -> None:
    """Vuelve a poner el tema como el siguiente de su temario (se reutiliza la lección guardada)."""
    t = topic_row(uid, tid)
    nxt = next_topic(t["syllabus_id"])
    with db.tx() as conn:
        if nxt and nxt["id"] != tid:
            conn.execute("UPDATE topics SET status='pending', level=?, position=? WHERE id=?",
                         (nxt["level"], nxt["position"] - 0.5, tid))
        else:
            conn.execute("UPDATE topics SET status='pending' WHERE id=?", (tid,))
        conn.execute("UPDATE lessons SET first_day='', completed_at='' WHERE topic_id=?", (tid,))


# ------------------------------------------------------------------ lecciones (IA)

LESSON_SYSTEM = """Eres un profesor experto que prepara lecciones diarias cortas en español de España para un adulto que \
estudia por su cuenta. La lección se lee en el móvil o se escucha con la voz del navegador mientras pasea, así que:
- Escribe en párrafos cortos, frases claras, sin tablas, sin código, sin emojis ni símbolos raros; nada de Markdown salvo \
saltos de línea entre párrafos. Explica las siglas la primera vez.
- Rigor: no inventes artículos de leyes, cifras, versiones ni nombres de pantallas o módulos. Si algo depende de la \
versión de la herramienta o de cómo la haya configurado cada banco, dilo así.
- Ajusta la profundidad al nivel indicado y no repitas lo de las lecciones anteriores; enlaza con ellas si ayuda.
Responde SOLO con un objeto JSON con estas claves:
{"title": "título breve",
 "explanation": "explicación de 450 a 700 palabras en 4-8 párrafos separados por una línea en blanco",
 "example": "un ejemplo práctico concreto de 120 a 220 palabras en el contexto pedido (paso a paso, con nombres y cifras inventados pero realistas)",
 "key_points": ["3 a 5 ideas clave, una frase cada una"],
 "questions": [{"question": "pregunta de repaso", "options": ["4 respuestas posibles"], "answer": 0, "explain": "por qué es la correcta, una o dos frases"}]}
Incluye de 3 a 5 preguntas tipo test que comprueben comprensión (no memoria literal), con una sola respuesta correcta, \
las opciones de longitud parecida y la correcta en posiciones variadas."""


def _lesson_prompt(t, syl, levels: list[str]) -> str:
    done = db.query("SELECT title FROM topics WHERE syllabus_id=? AND status='done' ORDER BY done_at DESC LIMIT 6", (syl["id"],))
    after = db.query("SELECT title FROM topics WHERE syllabus_id=? AND status='pending' AND id!=? ORDER BY level, position LIMIT 3",
                     (syl["id"], t["id"]))
    level = levels[t["level"] - 1] if 0 < t["level"] <= len(levels) else f"Nivel {t['level']}"
    lines = [f"Temario: {syl['title']}",
             f"Objetivo y punto de partida de quien estudia: {syl['goal'] or '(no indicado)'}",
             f"Contexto de los ejemplos: {syl['context'] or 'general'}",
             f"Nivel de esta lección: {level} (niveles del temario: {', '.join(levels)})",
             f"Tema de hoy: {t['title']}"]
    if t["summary"]:
        lines.append(f"Qué debe cubrir: {t['summary']}")
    if done:
        lines.append("Lecciones anteriores (ya vistas): " + "; ".join(r["title"] for r in done))
    if after:
        lines.append("Próximos temas (no los adelantes): " + "; ".join(r["title"] for r in after))
    return "\n".join(lines)


def _clean_questions(raw) -> list[dict]:
    out = []
    for q in raw if isinstance(raw, list) else []:
        if not isinstance(q, dict):
            continue
        text = str(q.get("question") or "").strip()
        opts = [str(o).strip()[:300] for o in (q.get("options") or []) if str(o).strip()][:4]
        try:
            ans = int(q.get("answer"))
        except (TypeError, ValueError):
            continue
        if text and 2 <= len(opts) and 0 <= ans < len(opts):
            out.append({"question": text[:500], "options": opts, "answer": ans, "explain": str(q.get("explain") or "").strip()[:600]})
    return out[:5]


def validate_lesson(data: dict) -> dict:
    explanation = str(data.get("explanation") or "").strip()
    if len(explanation) < 200:
        raise ai.AIError("la IA ha devuelto una lección demasiado corta")
    questions = _clean_questions(data.get("questions"))
    if len(questions) < 2:
        raise ai.AIError("la IA no ha devuelto preguntas válidas")
    kp = [str(x).strip()[:300] for x in (data.get("key_points") or []) if str(x).strip()][:6]
    return {"title": str(data.get("title") or "").strip()[:160], "explanation": explanation[:12000],
            "example": str(data.get("example") or "").strip()[:4000], "key_points": kp, "questions": questions}


_gen_lock = threading.Lock()


def generate_lesson(tid: str, force: bool = False) -> str:
    """Genera (o devuelve) la lección del tema. Lanza ai.AIError si no se puede."""
    with _gen_lock:                     # una generación a la vez (evita duplicados y respeta el límite de Groq)
        t = db.query_one("SELECT * FROM topics WHERE id=?", (tid,))
        if not t:
            raise ApiError(404, "not_found", "Ese tema no existe.")
        old = db.query_one("SELECT * FROM lessons WHERE topic_id=?", (tid,))
        if old and not force:
            return old["id"]
        syl = db.query_one("SELECT * FROM syllabi WHERE id=?", (t["syllabus_id"],))
        levels = json.loads(syl["levels"] or "[]")
        data = validate_lesson(ai.chat_json(LESSON_SYSTEM, _lesson_prompt(t, syl, levels), max_tokens=3500))
        with db.tx() as conn:
            if old:
                lid = old["id"]
                conn.execute("UPDATE lessons SET title=?, explanation=?, example=?, key_points=?, model=?, created_at=? WHERE id=?",
                             (data["title"] or t["title"], data["explanation"], data["example"],
                              json.dumps(data["key_points"], ensure_ascii=False), config.settings.ai_model, db.now(), lid))
                conn.execute("DELETE FROM questions WHERE lesson_id=?", (lid,))
            else:
                lid = str(uuid.uuid4())
                conn.execute("INSERT INTO lessons (id, topic_id, syllabus_id, title, explanation, example, key_points, model, created_at)"
                             " VALUES (?,?,?,?,?,?,?,?,?)",
                             (lid, tid, syl["id"], data["title"] or t["title"], data["explanation"], data["example"],
                              json.dumps(data["key_points"], ensure_ascii=False), config.settings.ai_model, db.now()))
            for q in data["questions"]:
                conn.execute("INSERT INTO questions (id, lesson_id, syllabus_id, topic_id, question, options, answer, explain)"
                             " VALUES (?,?,?,?,?,?,?,?)",
                             (str(uuid.uuid4()), lid, syl["id"], tid, q["question"], json.dumps(q["options"], ensure_ascii=False),
                              q["answer"], q["explain"]))
        log.info("Lección generada: %s · %s", syl["title"], t["title"])
        return lid


def lesson_row(uid: str, lid: str):
    row = db.query_one("SELECT l.*, s.user_id, s.title AS syllabus_title, s.emoji, s.levels, t.level, t.title AS topic_title,"
                       " t.status AS topic_status FROM lessons l JOIN syllabi s ON s.id=l.syllabus_id"
                       " JOIN topics t ON t.id=l.topic_id WHERE l.id=? AND s.user_id=?", (lid, uid))
    if not row:
        raise ApiError(404, "not_found", "Esa lección no existe.")
    return row


def question_public(q, reveal=False) -> dict:
    out = {"id": q["id"], "question": q["question"], "options": json.loads(q["options"]), "lesson_id": q["lesson_id"],
           "answered": bool(q["last_at"])}
    if reveal:
        out.update(answer=q["answer"], explain=q["explain"])
    return out


def lesson_public(row) -> dict:
    levels = json.loads(row["levels"] or "[]")
    qs = db.query("SELECT * FROM questions WHERE lesson_id=? ORDER BY rowid", (row["id"],))
    return {"id": row["id"], "title": row["title"], "topic_title": row["topic_title"], "topic_id": row["topic_id"],
            "syllabus_id": row["syllabus_id"], "syllabus_title": row["syllabus_title"], "emoji": row["emoji"],
            "level": row["level"], "level_name": levels[row["level"] - 1] if 0 < row["level"] <= len(levels) else "",
            "explanation": row["explanation"], "example": row["example"], "key_points": json.loads(row["key_points"] or "[]"),
            "created_at": row["created_at"], "completed_at": row["completed_at"], "first_day": row["first_day"],
            "questions": [question_public(q, reveal=bool(q["last_at"])) for q in qs]}


def listen_text(les: dict) -> str:
    """Texto para escuchar: título, explicación, ejemplo e ideas clave."""
    parts = [les["title"] + ".", les["explanation"]]
    if les.get("example"):
        parts += ["Ejemplo práctico.", les["example"]]
    if les.get("key_points"):
        parts += ["Ideas clave."] + [p.rstrip(".") + "." for p in les["key_points"]]
    return "\n\n".join(parts)


def complete_lesson(uid: str, lid: str, day: str | None = None) -> bool:
    """Marca la lección como hecha. Sus preguntas entran en el repaso (las no contestadas, a partir de mañana)."""
    row = lesson_row(uid, lid)
    if row["completed_at"]:
        return False
    day = day or today()
    with db.tx() as conn:
        conn.execute("UPDATE lessons SET completed_at=?, first_day=CASE WHEN first_day='' THEN ? ELSE first_day END WHERE id=?",
                     (db.now(), day, lid))
        conn.execute("UPDATE topics SET status='done', done_at=?, times=times+1 WHERE id=?", (db.now(), row["topic_id"]))
        conn.execute("UPDATE questions SET due=? WHERE lesson_id=? AND due=''", (add_days(day, 1), lid))
        _activity(conn, uid, day, lessons=1)
    return True


def _activity(conn, uid, day, lessons=0, reviews=0) -> None:
    conn.execute("INSERT INTO activity (user_id, day, lessons, reviews) VALUES (?,?,?,?) ON CONFLICT(user_id, day) DO UPDATE"
                 " SET lessons=lessons+excluded.lessons, reviews=reviews+excluded.reviews", (uid, day, lessons, reviews))


# ------------------------------------------------------------------ lección del día

def today_items(user, day: str | None = None, generate: bool = False) -> list[dict]:
    """Lección del día de cada temario activo. Con generate=True, crea con la IA las que falten."""
    day = day or today()
    out = []
    for syl in db.query("SELECT * FROM syllabi WHERE user_id=? AND active=1 ORDER BY position", (user["id"],)):
        les = db.query_one("SELECT l.* FROM lessons l WHERE l.syllabus_id=? AND l.first_day=? ORDER BY l.completed_at LIMIT 1",
                           (syl["id"], day))
        t = db.query_one("SELECT * FROM topics WHERE id=?", (les["topic_id"],)) if les else next_topic(syl["id"])
        item = {"syllabus": {"id": syl["id"], "title": syl["title"], "emoji": syl["emoji"]}, "topic": None, "lesson": None,
                "error": ""}
        if not t:
            item["finished"] = True
            out.append(item)
            continue
        levels = json.loads(syl["levels"] or "[]")
        item["topic"] = {"id": t["id"], "title": t["title"], "level": t["level"],
                         "level_name": levels[t["level"] - 1] if 0 < t["level"] <= len(levels) else ""}
        if not les:
            les = db.query_one("SELECT * FROM lessons WHERE topic_id=?", (t["id"],))
        if not les and generate:
            try:
                generate_lesson(t["id"])
                les = db.query_one("SELECT * FROM lessons WHERE topic_id=?", (t["id"],))
            except ai.AIError as e:
                item["error"] = str(e)
        if les:
            if not les["first_day"]:
                with db.tx() as conn:
                    conn.execute("UPDATE lessons SET first_day=? WHERE id=? AND first_day=''", (day, les["id"]))
            nq = db.query_one("SELECT COUNT(*) AS n, SUM(last_at='') AS pending FROM questions WHERE lesson_id=?", (les["id"],))
            item["lesson"] = {"id": les["id"], "title": les["title"], "completed": bool(les["completed_at"]),
                              "questions": nq["n"] or 0, "pending_questions": nq["pending"] or 0}
        out.append(item)
    return out


def prepare_ahead(uid: str) -> None:
    """Deja generada la lección del siguiente tema de cada temario (por si mañana la IA no responde)."""
    if not ai.enabled():
        return
    for syl in db.query("SELECT id FROM syllabi WHERE user_id=? AND active=1", (uid,)):
        t = next_topic(syl["id"])
        if t and not db.query_one("SELECT 1 FROM lessons WHERE topic_id=?", (t["id"],)):
            try:
                generate_lesson(t["id"])
            except Exception as e:  # noqa: BLE001
                log.info("No se pudo adelantar la lección de «%s»: %s", t["title"], e)


def prepare_ahead_async(uid: str) -> None:
    if config.settings.scheduler:
        threading.Thread(target=prepare_ahead, args=(uid,), name="adelantar", daemon=True).start()


# ------------------------------------------------------------------ preguntas y repaso espaciado

def sm2(q: dict, ok: bool, day: str) -> dict:
    """SM-2 simplificado con dos notas: acierto (calidad 4) o fallo (calidad 1)."""
    ef, interval, reps, lapses = float(q["ef"]), int(q["interval"]), int(q["reps"]), int(q["lapses"])
    quality = 4 if ok else 1
    ef = max(MIN_EF, ef + 0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
    if ok:
        reps += 1
        interval = 1 if reps == 1 else 3 if reps == 2 else max(interval + 1, round(interval * ef))
    else:
        reps, interval, lapses = 0, 1, lapses + 1
    interval = min(interval, 365)
    return {"ef": round(ef, 3), "interval": interval, "reps": reps, "lapses": lapses, "due": add_days(day, interval)}


def question_row(uid: str, qid: str):
    q = db.query_one("SELECT q.* FROM questions q JOIN syllabi s ON s.id=q.syllabus_id WHERE q.id=? AND s.user_id=?", (qid, uid))
    if not q:
        raise ApiError(404, "not_found", "Esa pregunta no existe.")
    return q


def answer(uid: str, qid: str, choice: int, source: str = "app", day: str | None = None) -> dict:
    """Corrige una respuesta y programa el siguiente repaso de la pregunta."""
    q = question_row(uid, qid)
    opts = json.loads(q["options"])
    if not isinstance(choice, int) or isinstance(choice, bool) or not 0 <= choice < len(opts):
        raise ApiError(400, "invalid", "Respuesta no válida.")
    day = day or today()
    ok = choice == q["answer"]
    # Antes de terminar la lección, las respuestas son de la lección; después, del repaso espaciado.
    done = db.query_one("SELECT completed_at FROM lessons WHERE id=?", (q["lesson_id"],))
    kind = "review" if done and done["completed_at"] else "lesson"
    nxt = sm2(dict(q), ok, day)
    with db.tx() as conn:
        conn.execute("UPDATE questions SET ef=?, interval=?, reps=?, lapses=?, due=?, last_at=?, ok_count=ok_count+?,"
                     " ko_count=ko_count+? WHERE id=?",
                     (nxt["ef"], nxt["interval"], nxt["reps"], nxt["lapses"], nxt["due"], db.now(), int(ok), int(not ok), qid))
        conn.execute("INSERT INTO answers (question_id, user_id, day, ok, source, kind, at) VALUES (?,?,?,?,?,?,?)",
                     (qid, uid, day, int(ok), source, kind, db.now()))
        _activity(conn, uid, day, reviews=1)
    # Contestadas todas las preguntas de una lección, la lección queda hecha.
    les = db.query_one("SELECT completed_at FROM lessons WHERE id=?", (q["lesson_id"],))
    finished = False
    if les and not les["completed_at"] and not db.query_one("SELECT 1 FROM questions WHERE lesson_id=? AND last_at=''", (q["lesson_id"],)):
        finished = complete_lesson(uid, q["lesson_id"], day)
        prepare_ahead_async(uid)
    return {"ok": ok, "answer": q["answer"], "explain": q["explain"], "next_due": nxt["due"], "interval": nxt["interval"],
            "lesson_completed": finished}


def review_done_today(uid: str, day: str | None = None) -> int:
    return db.query_one("SELECT COUNT(*) AS n FROM answers WHERE user_id=? AND day=? AND kind='review'",
                        (uid, day or today()))["n"]


def review_queue(uid: str, day: str | None = None, limit: int | None = None) -> list:
    """Preguntas que tocan hoy (vencidas), las más atrasadas y más falladas primero. Máximo REVIEW_MAX al día."""
    day = day or today()
    left = (limit if limit is not None else config.settings.review_max) - review_done_today(uid, day)
    if left <= 0:
        return []
    return db.query("SELECT q.*, t.title AS topic_title, s.title AS syllabus_title, s.emoji FROM questions q"
                    " JOIN syllabi s ON s.id=q.syllabus_id JOIN topics t ON t.id=q.topic_id"
                    " WHERE s.user_id=? AND s.active=1 AND q.due!='' AND q.due<=?"
                    " ORDER BY q.due, q.lapses DESC, q.ef LIMIT ?", (uid, day, left))


def review_count(uid: str, day: str | None = None) -> int:
    return len(review_queue(uid, day))


def lesson_quiz_next(uid: str, lid: str):
    lesson_row(uid, lid)
    return db.query_one("SELECT * FROM questions WHERE lesson_id=? AND last_at='' ORDER BY rowid LIMIT 1", (lid,))


# ------------------------------------------------------------------ progreso

def streak(user, day: str | None = None) -> dict:
    """Racha: días de estudio seguidos con actividad (lección o repaso). Los días que no son de estudio no la rompen."""
    day = day or today()
    active = {r["day"] for r in db.query("SELECT day FROM activity WHERE user_id=? AND (lessons>0 OR reviews>0)", (user["id"],))}
    n, d = 0, _d(day)
    if day not in active:
        d -= timedelta(days=1)          # hoy aún hay tiempo: se cuenta desde ayer
    for _ in range(3650):
        ds = d.isoformat()
        if ds in active:
            n += 1
        elif is_study_day(user, ds):
            break
        d -= timedelta(days=1)
    best = db.kv_get(f"best_streak:{user['id']}", 0) or 0
    if n > best:
        db.kv_set(f"best_streak:{user['id']}", n)
        best = n
    return {"current": n, "best": best, "today_done": day in active}


def progress(user, day: str | None = None) -> dict:
    uid = user["id"]
    day = day or today()
    syl = []
    for s in db.query("SELECT * FROM syllabi WHERE user_id=? ORDER BY position", (uid,)):
        pub = syllabus_public(s)
        levels = pub["levels"]
        by_level = []
        for i, name in enumerate(levels, 1):
            c = db.query_one("SELECT COUNT(*) AS total, SUM(status='done') AS done FROM topics WHERE syllabus_id=? AND level=?",
                             (s["id"], i))
            by_level.append({"level": i, "name": name, "total": c["total"] or 0, "done": c["done"] or 0})
        acc = db.query_one("SELECT SUM(ok_count) AS ok, SUM(ko_count) AS ko FROM questions WHERE syllabus_id=?", (s["id"],))
        pub.update(by_level=by_level, ok=acc["ok"] or 0, ko=acc["ko"] or 0)
        syl.append(pub)
    weak = db.query("SELECT t.id, t.title, s.title AS syllabus_title, s.emoji, SUM(q.ok_count) AS ok, SUM(q.ko_count) AS ko,"
                    " (SELECT id FROM lessons WHERE topic_id=t.id) AS lesson_id"
                    " FROM questions q JOIN topics t ON t.id=q.topic_id JOIN syllabi s ON s.id=q.syllabus_id"
                    " WHERE s.user_id=? GROUP BY t.id HAVING SUM(q.ko_count) > 0"
                    " ORDER BY CAST(SUM(q.ko_count) AS REAL) / (SUM(q.ok_count) + SUM(q.ko_count)) DESC, SUM(q.ko_count) DESC LIMIT 8",
                    (uid,))
    since = add_days(day, -83)
    days = {r["day"]: {"lessons": r["lessons"], "reviews": r["reviews"]}
            for r in db.query("SELECT * FROM activity WHERE user_id=? AND day>=?", (uid, since))}
    totals = db.query_one("SELECT SUM(lessons) AS l, SUM(reviews) AS r FROM activity WHERE user_id=?", (uid,))
    return {"streak": streak(user, day), "syllabi": syl,
            "weak": [{"topic_id": w["id"], "title": w["title"], "syllabus_title": w["syllabus_title"], "emoji": w["emoji"],
                      "ok": w["ok"], "ko": w["ko"], "lesson_id": w["lesson_id"]} for w in weak],
            "calendar": {"from": since, "to": day, "days": days},
            "totals": {"lessons": totals["l"] or 0, "answers": totals["r"] or 0}}


# ------------------------------------------------------------------ propuesta de índice (IA)

PROPOSE_SYSTEM = """Eres un diseñador de planes de estudio. Propón el índice de un temario de formación diaria (una \
lección de unos 5 minutos al día) en español de España, organizado en niveles del más básico al más especializado. \
Cada tema debe poder explicarse en una lección corta; ordénalos para que cada uno se apoye en los anteriores. No \
inventes nombres de productos o normas que no existan.
Responde SOLO con un objeto JSON:
{"levels": [{"name": "Nivel 1 · Fundamentos", "topics": [{"title": "título del tema", "summary": "qué debe cubrir, una frase"}]}]}
Entre 3 y 5 niveles y entre 6 y 12 temas por nivel."""


def propose(data: dict) -> dict:
    title = (data.get("title") or "").strip()[:80]
    if not title:
        raise ApiError(400, "invalid", "Escribe de qué quieres el temario.")
    if not ai.enabled():
        raise ApiError(503, "no_ai", "La IA no está configurada: crea el índice a mano.")
    prompt = (f"Temario: {title}\nObjetivo y punto de partida: {(data.get('goal') or '').strip()[:2000] or '(no indicado)'}\n"
              f"Contexto de los ejemplos: {(data.get('context') or '').strip()[:1000] or 'general'}\n"
              "Empieza desde el nivel más básico.")
    try:
        raw = ai.chat_json(PROPOSE_SYSTEM, prompt, max_tokens=3500)
    except ai.AIError as e:
        raise ApiError(502, "ai_error", f"La IA no ha podido proponer el índice: {e}")
    levels, topics = [], []
    for i, lv in enumerate(raw.get("levels") or [], 1):
        if not isinstance(lv, dict):
            continue
        levels.append(str(lv.get("name") or f"Nivel {i}").strip()[:60])
        for t in lv.get("topics") or []:
            if isinstance(t, dict) and str(t.get("title") or "").strip():
                topics.append({"level": len(levels), "title": str(t["title"]).strip()[:160],
                               "summary": str(t.get("summary") or "").strip()[:600]})
    if not topics:
        raise ApiError(502, "ai_error", "La IA no ha devuelto un índice válido. Prueba otra vez.")
    return {"levels": levels[:8], "topics": topics[:MAX_TOPICS]}
