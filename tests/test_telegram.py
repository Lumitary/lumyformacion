from lumylearn import db, study, telegram

from conftest import admin_row


def _msg(text, chat=42):
    return {"message": {"chat": {"id": chat, "type": "private", "first_name": "Xavi"}, "text": text}}


def _link(admin):
    code = admin.post("/api/telegram/link").json()["code"]
    telegram.handle_update(_msg(f"/start {code}"))
    return admin_row()


def test_link_with_code(admin, tg):
    r = admin.post("/api/telegram/link").json()
    assert r["link"] == f"https://t.me/LumyLearnBot?start={r['code']}"
    telegram.handle_update(_msg(f"/start {r['code']}"))
    assert admin_row()["telegram_chat_id"] == "42"
    assert "07:30" in tg.sent()[-1]["text"]
    assert admin.get("/api/telegram").json()["linked"]


def test_unknown_chat_gets_help(server, tg):
    telegram.handle_update(_msg("/hoy", chat=99))
    assert "vincular" in tg.sent()[-1]["text"].lower()


def test_hoy_sends_lesson_with_buttons(admin, tg):
    _link(admin)
    telegram.handle_update(_msg("/hoy"))
    texts = [p for p in tg.sent() if "cumplimiento normativo" in p["text"]]
    assert texts
    buttons = texts[-1]["reply_markup"]["inline_keyboard"][0]
    assert buttons[0]["callback_data"].startswith("lq:") and "formacion.lumitary.dev" in buttons[1]["url"]


def test_answer_lesson_questions_from_chat(admin, tg):
    user = _link(admin)
    lid = study.today_items(user, generate=True)[0]["lesson"]["id"]
    telegram.handle_callback({"id": "1", "data": f"lq:{lid}", "message": {"chat": {"id": 42}, "message_id": 5}})
    for _ in range(3):
        last = [p for p in tg.sent() if p.get("reply_markup")][-1]
        data = last["reply_markup"]["inline_keyboard"][0][0]["callback_data"]
        assert data.startswith("a:")
        telegram.handle_callback({"id": "2", "data": data, "message": {"chat": {"id": 42}, "message_id": 6}})
    assert db.query_one("SELECT completed_at FROM lessons WHERE id=?", (lid,))["completed_at"]
    assert any("Lección terminada" in p["text"] for p in tg.sent())


def test_review_from_chat(admin, tg):
    user = _link(admin)
    lid = study.today_items(user, generate=True)[0]["lesson"]["id"]
    for qq in db.query("SELECT * FROM questions WHERE lesson_id=?", (lid,)):
        study.answer(user["id"], qq["id"], qq["answer"], day=study.add_days(study.today(), -1))
    with db.tx() as conn:
        conn.execute("UPDATE questions SET due=? WHERE lesson_id=?", (study.today(), lid))
    telegram.handle_update(_msg("/repaso"))
    last = tg.sent()[-1]
    assert "quedan 3" in last["text"]
    data = last["reply_markup"]["inline_keyboard"][0][0]["callback_data"]
    telegram.handle_callback({"id": "3", "data": data, "message": {"chat": {"id": 42}, "message_id": 7}})
    assert "quedan 2" in tg.sent()[-1]["text"]


def test_progress_command(admin, tg):
    _link(admin)
    telegram.handle_update(_msg("/progreso"))
    assert "Racha" in tg.sent()[-1]["text"]


def test_chunks_split_long_text():
    parts = telegram.chunks("\n\n".join(["x" * 1500] * 5))
    assert len(parts) >= 2 and all(len(p) <= telegram.MAX_TEXT for p in parts)
