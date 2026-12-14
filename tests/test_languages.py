from lumylearn import study, telegram



def test_placement_then_adapted_proposal(admin, fake_ai):
    r = admin.post("/api/syllabi/placement", {"title": "Python", "goal": "algo sé"}).json()
    qs = r["questions"]
    assert len(qs) == 8 and qs[0]["level"] == 1 and qs[-1]["level"] == 4
    # acierta los niveles 1 y 2, falla el 3 y el 4 (y una «no lo sé»)
    answers = [{**q, "choice": q["answer"] if q["level"] <= 2 else (q["answer"] + 1) % 4} for q in qs]
    answers[-1]["choice"] = -1
    p = admin.post("/api/syllabi/propose", {"title": "Python", "placement": answers}).json()
    assert p["placement"]["level"] == 2 and p["placement"]["right"] == 4
    prompt = fake_ai.calls[-1]["messages"][1]["content"]
    assert "Nivel alcanzado: intermedio" in prompt and "no lo sabe" in prompt and "MAL" in prompt


def test_placement_result_stops_at_first_failed_level():
    res = study.placement_result([
        {"level": 1, "choice": 0, "answer": 0}, {"level": 1, "choice": 1, "answer": 1},
        {"level": 2, "choice": 0, "answer": 1}, {"level": 2, "choice": 2, "answer": 1},
        {"level": 3, "choice": 0, "answer": 0}, {"level": 3, "choice": 0, "answer": 0}])
    assert res["level"] == 1 and res["right"] == 4


def test_language_syllabus_uses_cefr_and_language_lessons(admin, fake_ai):
    assert admin.post("/api/syllabi", {"title": "Inglés", "kind": "language"}).status_code == 400   # falta el idioma
    r = admin.post("/api/syllabi/placement", {"title": "Inglés", "kind": "language", "lang": "en-GB"}).json()
    assert len(r["questions"]) == 10 and r["levels"] == 5
    s = admin.post("/api/syllabi", {"title": "Inglés", "kind": "language", "lang": "en-GB", "emoji": "🇬🇧",
                                    "topics": [{"title": "Present perfect", "level": 3}]}).json()["syllabus"]
    assert s["kind"] == "language" and s["lang"] == "en-GB" and s["levels"][0].startswith("A1")
    lid = admin.post(f"/api/topics/{s['topics'][0]['id']}/lesson").json()["lesson_id"]
    body = fake_ai.calls[-1]
    assert "profesor de idiomas" in body["messages"][0]["content"]
    assert "Idioma que se aprende: inglés (en-GB)" in body["messages"][1]["content"]
    les = admin.get(f"/api/lessons/{lid}").json()["lesson"]
    assert les["lang"] == "en-GB"
    assert admin.get("/api/syllabi").json()["languages"]["it-IT"] == "italiano"
    # el repaso sabe el idioma de cada pregunta (para resaltar y leer las frases en ese idioma)
    from lumylearn import db
    with db.tx() as c:
        c.execute("UPDATE questions SET due='2000-01-01' WHERE lesson_id=?", (lid,))
    rv = admin.get("/api/review").json()["questions"]
    assert rv and all(q["lang"] == "en-GB" for q in rv if q["lesson_id"] == lid)


def test_telegram_shows_foreign_text_in_italics():
    assert telegram.esc("Di [[I have <been>]] así") == "Di <i>I have &lt;been&gt;</i> así"
