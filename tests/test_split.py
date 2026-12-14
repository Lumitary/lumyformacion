"""División del temario antiguo «Negocio de Actimize y Archer» en los 7 temarios nuevos (1.3.0)."""
from lumylearn import __main__ as cli, auth, db, seeds, study


def _legacy_user(name="xavi"):
    with db.tx() as conn:
        uid = auth.create_user(conn, name, "Xavi", "secreto123")
        for pos, sd in enumerate([seeds.LEGACY_COMPLIANCE, seeds.INVESTING], 1):
            study.create_syllabus(conn, uid, {**sd, "topics": [{"level": lv, "title": t, "summary": s}
                                                                for lv, t, s in sd["topics"]]}, position=pos)
        sid = conn.execute("SELECT id FROM syllabi WHERE user_id=? AND seed='actimize-archer'", (uid,)).fetchone()["id"]
        study._insert_topic(conn, sid, "Mi tema propio", "", 2, 4, 99)
    return uid, sid


def _topic(sid, title):
    return db.query_one("SELECT * FROM topics WHERE syllabus_id=? AND title=?", (sid, title))


def test_split_keeps_progress_and_places_topics(server, fake_ai):
    uid, old = _legacy_user()
    t1 = _topic(old, "Qué es el cumplimiento normativo en un banco")
    lid = study.generate_lesson(t1["id"])
    study.complete_lesson(uid, lid)
    study.skip_topic(uid, _topic(old, "Panorama de Archer")["id"])
    t3 = _topic(old, "Qué son FATCA y CRS")
    lid3 = study.generate_lesson(t3["id"])
    qid = db.query_one("SELECT id FROM questions WHERE lesson_id=?", (lid3,))["id"]
    study.answer(uid, qid, 0)
    # Lo que cree seed_user antes de dividir no duplica los temarios nuevos
    with db.tx() as conn:
        assert study.seed_user(conn, uid) == 0
    with db.tx() as conn:
        r = study.split_compliance(conn, uid)
    assert len(r["created"]) == 7 and r["moved"] == 3 and r["custom"] == 1
    syl = db.query("SELECT * FROM syllabi WHERE user_id=? ORDER BY position", (uid,))
    assert [s["title"] for s in syl] == [sd["title"] for sd in seeds.COMPLIANCE_SEEDS] + ["Economía e inversiones desde cero"]
    assert [s["title"] for s in syl if s["active"]] == ["Economía e inversiones desde cero"]       # todos inactivos
    by = {s["seed"]: s["id"] for s in syl}
    # La lección hecha sigue hecha, con sus preguntas, ahora en «Actimize»
    moved = db.query_one("SELECT * FROM topics WHERE id=?", (t1["id"],))
    assert moved["syllabus_id"] == by["actimize"] and moved["status"] == "done"
    assert db.query_one("SELECT syllabus_id FROM lessons WHERE id=?", (lid,))["syllabus_id"] == by["actimize"]
    assert {q["syllabus_id"] for q in db.query("SELECT syllabus_id FROM questions WHERE lesson_id=?", (lid,))} == {by["actimize"]}
    assert len(db.query("SELECT 1 FROM topics WHERE syllabus_id=? AND title=?", (by["actimize"], t1["title"]))) == 1
    assert _topic(by["archer"], "Panorama de Archer")["status"] == "skipped"
    # La respuesta y el repaso de FATCA siguen ahí
    fat = _topic(by["fatca-crs"], "Qué son FATCA y CRS")
    assert fat["id"] == t3["id"]
    assert db.query_one("SELECT COUNT(*) AS n FROM answers WHERE question_id=?", (qid,))["n"] == 1
    assert _topic(by["actimize"], "Mi tema propio")["level"] == 2
    # Cada temario nuevo empieza por su nivel más básico
    for sd in seeds.COMPLIANCE_SEEDS:
        nt = study.next_topic(by[sd["seed"]])
        assert nt["level"] == 1
    # Ya no queda el antiguo; repetir no hace nada
    assert not db.query_one("SELECT 1 FROM syllabi WHERE id=?", (old,))
    with db.tx() as conn:
        assert study.split_compliance(conn, uid) is None


def test_split_command_with_actives(server, capsys):
    _legacy_user("ana")
    assert cli.dividir_temario(type("A", (), {"usuario": "ana", "activos": "Archer, cdd"})()) == 0
    out = capsys.readouterr().out
    assert "creados 7 temarios" in out
    uid = db.query_one("SELECT id FROM users WHERE username='ana'")["id"]
    act = [s["seed"] for s in db.query("SELECT seed FROM syllabi WHERE user_id=? AND active=1 ORDER BY position", (uid,))]
    assert act == ["archer", "cdd", "economia-inversiones"]
    assert cli.dividir_temario(type("A", (), {"usuario": None, "activos": "nada"})()) == 1


def test_every_legacy_topic_has_a_new_home():
    homes = [t for sd in seeds.COMPLIANCE_SEEDS for _, t, _ in sd["topics"] if t in seeds._OLD]
    assert sorted(homes) == sorted(seeds._OLD)
