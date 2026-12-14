import http.client
import json as jsonlib
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402

from lumylearn import ai, auth, config, db, study, telegram  # noqa: E402
from lumylearn.httpd import make_server  # noqa: E402


class Resp:
    def __init__(self, status, body, headers):
        self.status_code = status
        self.body = body
        self.headers = headers

    def json(self):
        return jsonlib.loads(self.body) if self.body else None


class Client:
    """Cliente HTTP mínimo con su propia cookie de sesión, contra el servidor real."""

    __test__ = False

    def __init__(self, port):
        self.port = port
        self.cookie = None
        self.me = None

    def request(self, method, path, json=None, csrf=True, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        headers = dict(headers or {})
        body = None
        if json is not None:
            body = jsonlib.dumps(json).encode()
            headers["Content-Type"] = "application/json"
        if csrf:
            headers["X-Lumy"] = "1"
        if self.cookie:
            headers["Cookie"] = self.cookie
        conn.request(method, path, body=body, headers=headers)
        r = conn.getresponse()
        data = r.read()
        for k, v in r.getheaders():
            if k.lower() == "set-cookie":
                pair = v.split(";", 1)[0]
                self.cookie = None if pair.endswith("=") else pair
        conn.close()
        return Resp(r.status, data, dict(r.getheaders()))

    def get(self, path, headers=None):
        return self.request("GET", path, headers=headers)

    def post(self, path, json=None, csrf=True):
        return self.request("POST", path, json if json is not None else {}, csrf)

    def patch(self, path, json=None):
        return self.request("PATCH", path, json or {})

    def delete(self, path):
        return self.request("DELETE", path)



def lesson_json(title="Lección de prueba", n=3):
    return {"title": title,
            "explanation": "Párrafo de explicación con contenido suficiente para la prueba. " * 8 + "\n\nSegundo párrafo.",
            "example": "Ejemplo práctico en un banco.",
            "key_points": ["Idea uno", "Idea dos", "Idea tres"],
            "questions": [{"question": f"Pregunta {i}", "options": ["A0", "A1", "A2", "A3"], "answer": i % 4,
                           "explain": f"Porque sí {i}"} for i in range(n)]}


class FakeAI:
    """Sustituye la llamada a Groq. Devuelve una lección válida (o un índice si se pide proponer)."""

    def __init__(self):
        self.calls = []
        self.fail = False

    def __call__(self, body):
        import json as _j
        self.calls.append(body)
        if self.fail:
            raise OSError("IA caída (prueba)")
        system = body["messages"][0]["content"]
        if "prueba de nivel corta" in system:
            n = 5 if "MCER" in system else 4
            content = {"questions": [{"question": f"Nivel {lv} [[q{k}]]", "options": ["a", "b", "c", "d"], "answer": k % 4,
                                      "level": lv, "explain": "x"} for lv in range(1, n + 1) for k in range(2)]}
        elif "diseñador de planes" in system or "diseña cursos" in system:
            content = {"levels": [{"name": "Básico", "topics": [{"title": "Tema A", "summary": "a"}, {"title": "Tema B"}]},
                                  {"name": "Avanzado", "topics": [{"title": "Tema C"}]}]}
        else:
            user = body["messages"][1]["content"]
            topic = [l for l in user.splitlines() if l.startswith("Tema de hoy:")][0][13:]
            content = lesson_json(topic)
        return {"choices": [{"message": {"content": _j.dumps(content)}}]}


class FakeTelegram:
    def __init__(self):
        self.calls = []

    def __call__(self, method, params=None, timeout=15):
        self.calls.append((method, params or {}))
        if method == "getMe":
            return {"username": "LumyLearnBot"}
        if method == "sendMessage":
            return {"message_id": len(self.calls)}
        return True

    def sent(self):
        return [p for m, p in self.calls if m in ("sendMessage", "editMessageText")]


@pytest.fixture
def fake_ai(monkeypatch):
    fake = FakeAI()
    monkeypatch.setattr(ai, "poster", fake)
    return fake


@pytest.fixture
def tg(monkeypatch):
    fake = FakeTelegram()
    monkeypatch.setattr(telegram, "caller", fake)
    telegram._bot_name["name"] = None
    return fake


@pytest.fixture
def server(tmp_path, fake_ai, tg):
    auth.reset_throttle()
    config.settings = config.Settings(db_path=tmp_path / "test.db", cookie_secure=False, port=0, scheduler=False,
                                      ai_url="https://api.groq.com/openai/v1", ai_key="k", ai_model="openai/gpt-oss-120b",
                                      telegram_token="t", invite_code="CLAVE-123", app_url="https://formacion.lumitary.dev:8443")
    db.open_db(config.settings.db_path)
    with db.tx() as conn:
        uid = auth.create_user(conn, "admin", "Admin", "secreto123", is_admin=True)
        study.seed_user(conn, uid)
        # Los de compliance nacen inactivos; para los tests se activa «Actimize» (empieza por lo más básico).
        conn.execute("UPDATE syllabi SET active=1 WHERE user_id=? AND seed='actimize'", (uid,))
    srv = make_server("127.0.0.1", 0)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        yield srv.server_address[1]
    finally:
        srv.shutdown()
        srv.server_close()


@pytest.fixture
def admin(server):
    c = Client(server)
    r = c.post("/api/auth/login", {"username": "admin", "password": "secreto123"})
    assert r.status_code == 200, r.body
    return c


def admin_row():
    return db.query_one("SELECT * FROM users WHERE username='admin'")
