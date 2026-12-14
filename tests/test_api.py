from datetime import datetime

from lumylearn import config, db, scheduler, study
from lumylearn.version import VERSION

from conftest import Client, admin_row


def test_health_public_with_version(server):
    r = Client(server).get("/api/health")
    assert r.status_code == 200
    data = r.json()
    assert data["ok"] and data["version"] == VERSION and data["app"] == "LumyLearn"
    assert data["checks"]["db"] == "ok" and data["checks"]["ai"] == "Groq"


def test_security_headers_and_csrf(server, admin):
    r = admin.get("/api/me")
    assert "default-src 'self'" in r.headers["Content-Security-Policy"]
    assert admin.request("PATCH", "/api/me", {"display_name": "X"}, csrf=False).status_code == 403


def test_login_cookie_flags_and_throttle(server):
    c = Client(server)
    for _ in range(10):
        assert c.post("/api/auth/login", {"username": "admin", "password": "mala"}).status_code == 401
    assert c.post("/api/auth/login", {"username": "admin", "password": "secreto123"}).status_code == 429


def test_cookie_httponly(server):
    import http.client
    import json
    conn = http.client.HTTPConnection("127.0.0.1", server)
    conn.request("POST", "/api/auth/login", body=json.dumps({"username": "admin", "password": "secreto123"}),
                 headers={"Content-Type": "application/json", "X-Lumy": "1"})
    r = conn.getresponse()
    cookie = r.getheader("Set-Cookie")
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie


def test_register_needs_invite(server):
    c = Client(server)
    body = {"username": "laura", "display_name": "Laura", "password": "secreto123"}
    assert c.post("/api/auth/register", {**body, "invite_code": "MAL"}).status_code == 400
    r = c.post("/api/auth/register", {**body, "invite_code": "clave-123"})
    assert r.status_code == 200, r.body
    syl = c.get("/api/syllabi").json()["syllabi"]
    assert len(syl) == 8
    assert [s["title"] for s in syl if s["active"]] == ["Economía e inversiones desde cero"]   # compliance, inactivos


def test_register_closed_without_code(server):
    config.settings.invite_code = ""
    r = Client(server).post("/api/auth/register", {"username": "x12", "display_name": "X", "password": "secreto123",
                                                   "invite_code": "a"})
    assert r.status_code == 403


def test_seeded_syllabi_start_at_most_basic_level(admin):
    syl = admin.get("/api/syllabi").json()["syllabi"]
    titles = [s["title"] for s in syl]
    assert titles == ["Archer", "Actimize", "CDD", "Market Abuse", "Prevención de Fraude", "Fraude Interno", "FATCA/CRS",
                      "Economía e inversiones desde cero"]
    for s in syl:
        assert s["current_level"] == 1 and s["done"] == 0 and len(s["levels"]) == 4
        assert s["next"]["level"] == 1


def test_today_generates_and_saves_lesson(admin, fake_ai):
    r = admin.get("/api/today").json()
    assert all(i["lesson"] is None for i in r["items"])       # GET no genera
    r = admin.post("/api/today/generate").json()
    assert all(i["lesson"] for i in r["items"])
    assert len(fake_ai.calls) == 2
    lid = r["items"][0]["lesson"]["id"]
    les = admin.get(f"/api/lessons/{lid}").json()["lesson"]
    assert les["title"] == "Qué es el cumplimiento normativo en un banco"
    assert les["level_name"].startswith("Nivel 1") and len(les["questions"]) == 3
    assert "answer" not in les["questions"][0]          # la respuesta no se enseña antes de contestar
    assert "Ejemplo práctico" in les["listen"]
    admin.post("/api/today/generate")
    admin.get(f"/api/lessons/{lid}")
    assert len(fake_ai.calls) == 2                       # abrirla otra vez no la regenera


def test_without_ai_app_keeps_working(admin, fake_ai):
    admin.post("/api/today/generate")
    config.settings.ai_key = ""
    r = admin.get("/api/today").json()
    assert all(i["lesson"] for i in r["items"]) and r["ai"] is False
    assert admin.post("/api/syllabi/propose", {"title": "Python"}).status_code == 503


def test_ai_failure_reports_error(admin, fake_ai):
    fake_ai.fail = True
    items = admin.post("/api/today/generate").json()["items"]
    assert all(i["lesson"] is None and "IA" in i["error"] for i in items)


def test_answering_all_questions_completes_lesson_and_schedules_review(admin):
    items = admin.post("/api/today/generate").json()["items"]
    lid = items[0]["lesson"]["id"]
    les = admin.get(f"/api/lessons/{lid}").json()["lesson"]
    for i, q in enumerate(les["questions"]):
        r = admin.post(f"/api/questions/{q['id']}/answer", {"choice": i % 4 if i else 3}).json()
    les = admin.get(f"/api/lessons/{lid}").json()["lesson"]
    assert les["completed_at"]
    assert les["questions"][0]["answer"] == 0 and les["questions"][0]["explain"]
    syl = next(s for s in admin.get("/api/syllabi").json()["syllabi"] if s["title"] == "Actimize")
    assert syl["done"] == 1 and syl["next"]["title"] == "Panorama de NICE Actimize"
    # La lección de hoy sigue siendo la terminada (no salta a la siguiente el mismo día)
    today = admin.get("/api/today").json()
    assert today["items"][0]["lesson"]["id"] == lid and today["items"][0]["lesson"]["completed"]
    assert today["streak"]["current"] == 1
    # Mañana las preguntas vuelven en el repaso
    tomorrow = study.add_days(study.today(), 1)
    assert len(study.review_queue(admin_row()["id"], tomorrow)) == 3


def test_complete_button_and_bad_choice(admin):
    lid = admin.post("/api/today/generate").json()["items"][1]["lesson"]["id"]
    q = admin.get(f"/api/lessons/{lid}").json()["lesson"]["questions"][0]
    assert admin.post(f"/api/questions/{q['id']}/answer", {"choice": 9}).status_code == 400
    assert admin.post(f"/api/lessons/{lid}/complete").json()["lesson"]["completed_at"]


def test_topic_edit_reorder_skip_repeat(admin):
    sid = admin.get("/api/syllabi").json()["syllabi"][1]["id"]
    s = admin.get(f"/api/syllabi/{sid}").json()["syllabus"]
    first, second = s["topics"][0], s["topics"][1]
    s = admin.post(f"/api/topics/{second['id']}/move", {"dir": "up"}).json()["syllabus"]
    assert s["topics"][0]["id"] == second["id"] and s["next"]["id"] == second["id"]
    s = admin.post(f"/api/topics/{second['id']}/skip", {"skip": True}).json()["syllabus"]
    assert s["next"]["id"] == first["id"] and s["skipped"] == 1
    s = admin.post(f"/api/syllabi/{sid}/topics", {"title": "Tema nuevo", "after": first["id"]}).json()["syllabus"]
    ids = [t["id"] for t in s["topics"]]
    new = [t for t in s["topics"] if t["title"] == "Tema nuevo"][0]
    assert ids.index(new["id"]) == ids.index(first["id"]) + 1
    s = admin.patch(f"/api/topics/{new['id']}", {"level": 3, "summary": "algo"}).json()["syllabus"]
    assert [t for t in s["topics"] if t["id"] == new["id"]][0]["level"] == 3
    # moverlo hacia arriba desde el primero de su nivel lo pasa al nivel anterior
    s = admin.get(f"/api/syllabi/{sid}").json()["syllabus"]
    lvl3 = [t for t in s["topics"] if t["level"] == 3]
    for _ in range(len(lvl3)):
        s = admin.post(f"/api/topics/{new['id']}/move", {"dir": "up"}).json()["syllabus"]
    assert [t for t in s["topics"] if t["id"] == new["id"]][0]["level"] == 2
    assert admin.delete(f"/api/topics/{new['id']}").status_code == 200


def test_repeat_topic_becomes_next_again(admin):
    lid = admin.post("/api/today/generate").json()["items"][0]["lesson"]["id"]
    admin.post(f"/api/lessons/{lid}/complete")
    les = admin.get(f"/api/lessons/{lid}").json()["lesson"]
    s = admin.post(f"/api/topics/{les['topic_id']}/repeat").json()["syllabus"]
    assert s["next"]["id"] == les["topic_id"]


def test_create_syllabus_from_ai_proposal(admin, fake_ai):
    p = admin.post("/api/syllabi/propose", {"title": "Python", "goal": "desde cero"}).json()
    assert p["levels"] == ["Básico", "Avanzado"] and len(p["topics"]) == 3
    r = admin.post("/api/syllabi", {"title": "Python", "emoji": "🐍", "levels": p["levels"], "topics": p["topics"]})
    s = r.json()["syllabus"]
    assert s["total"] == 3 and s["topics"][2]["level"] == 2
    assert admin.patch(f"/api/syllabi/{s['id']}", {"active": False}).json()["syllabus"]["active"] is False
    assert admin.delete(f"/api/syllabi/{s['id']}").status_code == 200


def test_other_user_cannot_see_my_syllabus(server, admin):
    sid = admin.get("/api/syllabi").json()["syllabi"][0]["id"]
    c = Client(server)
    c.post("/api/auth/register", {"username": "otra", "display_name": "Otra", "password": "secreto123", "invite_code": "CLAVE-123"})
    assert c.get(f"/api/syllabi/{sid}").status_code == 404


def test_settings_send_time_and_days(admin):
    u = admin.patch("/api/me", {"send_at": "06:45", "send_days": "135", "tts_rate": 1.2}).json()["user"]
    assert u["send_at"] == "06:45" and u["send_days"] == "135" and u["tts_rate"] == 1.2
    assert admin.patch("/api/me", {"send_at": "25:00"}).status_code == 400
    assert admin.patch("/api/me", {"send_days": ""}).status_code == 400


def test_progress_and_weak_topics(admin):
    lid = admin.post("/api/today/generate").json()["items"][0]["lesson"]["id"]
    for q in admin.get(f"/api/lessons/{lid}").json()["lesson"]["questions"]:
        admin.post(f"/api/questions/{q['id']}/answer", {"choice": 3})       # fallos (salvo la 4.ª opción correcta)
    p = admin.get("/api/progress").json()
    assert p["totals"]["lessons"] == 1 and next(x for x in p["syllabi"] if x["title"] == "Actimize")["by_level"][0]["done"] == 1
    assert p["weak"] and p["weak"][0]["title"] == "Qué es el cumplimiento normativo en un banco"


def test_version_endpoint(server):
    r = Client(server).get("/api/version").json()
    assert r["version"] == VERSION and r["changes"][0]["version"] == VERSION


def test_static_pwa_served(server):
    c = Client(server)
    assert c.get("/").status_code == 200
    assert c.get("/manifest.webmanifest").status_code == 200
    assert c.get("/sw.js").status_code == 200


def test_scheduler_prepares_and_sends_once(admin, tg):
    uid = admin_row()["id"]
    with db.tx() as conn:
        conn.execute("UPDATE users SET telegram_chat_id='42' WHERE id=?", (uid,))
    monday = datetime(2026, 12, 14, 7, 0)
    r = scheduler.tick(monday)
    assert r["prepared"] == ["admin"] and not r["sent"]
    r = scheduler.tick(monday.replace(hour=7, minute=30))
    assert r["sent"] == ["admin"]
    assert any("cumplimiento normativo" in p["text"] for p in tg.sent())
    assert scheduler.tick(monday.replace(hour=7, minute=31))["sent"] == []
    saturday = datetime(2026, 12, 19, 7, 30)
    assert scheduler.tick(saturday) == {"prepared": [], "sent": [], "errors": []}


def test_scheduler_notifies_lumypanel_on_failure(admin, fake_ai, monkeypatch):
    sent = []
    monkeypatch.setattr(scheduler, "notify", lambda *a, **k: sent.append(a) or True)
    fake_ai.fail = True
    r = scheduler.tick(datetime(2026, 12, 15, 7, 0))
    assert r["errors"] and sent and "lección" in sent[0][0]


def test_inactive_syllabus_not_studied_reviewed_or_notified(admin, tg):
    from datetime import datetime
    items = admin.post("/api/today/generate").json()["items"]
    lid = items[1]["lesson"]["id"]
    admin.post(f"/api/lessons/{lid}/complete")
    sid = items[1]["syllabus"]["id"]
    assert admin.patch(f"/api/syllabi/{sid}", {"active": False}).json()["syllabus"]["active"] is False
    today = admin.get("/api/today").json()
    assert [i["syllabus"]["id"] for i in today["items"]] == [items[0]["syllabus"]["id"]]
    tomorrow = study.add_days(study.today(), 1)
    assert study.review_queue(admin_row()["id"], tomorrow) == []          # sus preguntas no entran en el repaso
    with db.tx() as conn:
        conn.execute("UPDATE users SET telegram_chat_id='42'")
    scheduler.tick(datetime(2026, 12, 15, 7, 30))
    assert not any("economía" in p["text"].lower() for p in tg.sent())
    assert admin.patch(f"/api/syllabi/{sid}", {"active": True}).json()["syllabus"]["active"] is True
    assert len(study.review_queue(admin_row()["id"], tomorrow)) == 3


def test_create_inactive_syllabus(admin):
    s = admin.post("/api/syllabi", {"title": "Para más adelante", "active": False,
                                    "topics": [{"title": "Tema 1"}]}).json()["syllabus"]
    assert s["active"] is False
    assert all(i["syllabus"]["id"] != s["id"] for i in admin.get("/api/today").json()["items"])


def test_delete_syllabus_removes_lessons_questions_and_review(admin):
    items = admin.post("/api/today/generate").json()["items"]
    lid, sid = items[0]["lesson"]["id"], items[0]["syllabus"]["id"]
    for q in admin.get(f"/api/lessons/{lid}").json()["lesson"]["questions"]:
        admin.post(f"/api/questions/{q['id']}/answer", {"choice": 0})
    n = len(admin.get("/api/syllabi").json()["syllabi"])
    assert admin.delete(f"/api/syllabi/{sid}").json()["ok"] is True
    assert len(admin.get("/api/syllabi").json()["syllabi"]) == n - 1
    assert admin.get(f"/api/lessons/{lid}").status_code == 404
    for table in ("topics", "lessons", "questions"):
        assert db.query_one(f"SELECT COUNT(*) AS n FROM {table} WHERE syllabus_id=?", (sid,))["n"] == 0
    assert db.query_one("SELECT COUNT(*) AS n FROM answers a LEFT JOIN questions q ON q.id=a.question_id"
                        " WHERE q.id IS NULL")["n"] == 0
    assert admin.delete(f"/api/syllabi/{sid}").status_code == 404
