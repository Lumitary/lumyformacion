"""Servidor HTTP sobre la biblioteca estándar: enrutado, JSON, cookies y ficheros de la PWA."""
import json
import logging
import re
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

from . import auth, config
from .errors import ApiError

log = logging.getLogger("lumylearn.http")

MAX_BODY = 200_000

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json",
    ".webmanifest": "application/manifest+json",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
    ".txt": "text/plain; charset=utf-8",
}

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
        "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    ),
}


class Response:
    def __init__(self, status: int = 200, data=None, cookies: list[str] | None = None):
        self.status = status
        self.data = data
        self.cookies = cookies or []


class Route:
    def __init__(self, method, pattern, fn, auth_level):
        self.method = method
        self.fn = fn
        self.auth = auth_level
        self.rx = re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[A-Za-z0-9_-]+)", pattern) + "$")


ROUTES: list[Route] = []


def route(method: str, pattern: str, auth: str | None = None):
    """auth: None (público), 'user' (sesión iniciada) o 'admin'."""

    def deco(fn):
        ROUTES.append(Route(method, pattern, fn, auth))
        return fn

    return deco


class Request:
    def __init__(self, method, path, headers, body, ip, cookies, query=None):
        self.method = method
        self.query = query or {}
        self.path = path
        self.headers = headers
        self.body = body
        self.ip = ip
        self.cookies = cookies
        self.params: dict = {}
        self.user = None

    @property
    def token(self):
        return self.cookies.get(config.COOKIE_NAME)

    def json(self) -> dict:
        if not self.body:
            return {}
        try:
            data = json.loads(self.body.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise ApiError(400, "invalid", "El cuerpo no es JSON válido.")
        if not isinstance(data, dict):
            raise ApiError(400, "invalid", "Datos no válidos.")
        return data


def session_cookie(token: str) -> str:
    s = config.settings
    parts = [f"{config.COOKIE_NAME}={token}", "Path=/", f"Max-Age={s.session_days * 86400}", "HttpOnly", "SameSite=Lax"]
    if s.cookie_secure:
        parts.append("Secure")
    return "; ".join(parts)


def clear_cookie() -> str:
    return f"{config.COOKIE_NAME}=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax"


def _authenticate(req: Request):
    user = auth.user_from_token(req.token)
    if not user:
        raise ApiError(401, "unauthorized", "Inicia sesión para continuar.")
    return user


def dispatch(req: Request):
    other_method = False
    for r in ROUTES:
        m = r.rx.match(req.path)
        if not m:
            continue
        if r.method != req.method:
            other_method = True
            continue
        req.params = m.groupdict()
        if r.auth:
            req.user = _authenticate(req)
            if r.auth == "admin" and not req.user["is_admin"]:
                raise ApiError(403, "forbidden", "Sólo un administrador puede hacer esto.")
        result = r.fn(req)
        return result if isinstance(result, Response) else Response(200, result)
    if other_method:
        raise ApiError(405, "method", "Método no permitido.")
    raise ApiError(404, "not_found", "No encontrado.")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "LumyLearn"
    sys_version = ""

    def log_message(self, fmt, *args):  # silencia el log por línea de http.server
        log.debug("%s - %s", self.address_string(), fmt % args)

    # ---- utilidades ----
    def _client_ip(self):
        peer = self.client_address[0]
        xff = self.headers.get("X-Forwarded-For")
        if xff and config.settings.trust_proxy:
            return xff.split(",")[-1].strip() or peer
        return peer

    def _cookies(self) -> dict:
        jar = SimpleCookie()
        try:
            jar.load(self.headers.get("Cookie", ""))
        except Exception:  # noqa: BLE001
            return {}
        return {k: v.value for k, v in jar.items()}

    def _send(self, status, body: bytes, ctype: str, extra=None, cookies=()):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in SECURITY_HEADERS.items():
            self.send_header(k, v)
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        for c in cookies:
            self.send_header("Set-Cookie", c)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _send_json(self, status, data, cookies=()):
        body = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
        self._send(status, body, "application/json; charset=utf-8", {"Cache-Control": "no-store"}, cookies)

    # ---- PWA ----
    def _static(self, path):
        if self.command not in ("GET", "HEAD"):
            self.close_connection = True
            return self._send_json(405, {"code": "method", "message": "Método no permitido."})
        rel = unquote(path).lstrip("/") or "index.html"
        root = config.STATIC_DIR.resolve()
        target = (root / rel).resolve()
        if target.is_dir():
            target = target / "index.html"
        if root not in target.parents or not target.is_file():
            return self._send(404, b"No encontrado", "text/plain; charset=utf-8")
        ctype = CONTENT_TYPES.get(target.suffix.lower(), "application/octet-stream")
        extra = {"Cache-Control": "no-cache"}
        if target.name == "sw.js":
            extra["Service-Worker-Allowed"] = "/"
        self._send(200, target.read_bytes(), ctype, extra)

    # ---- entrada principal ----
    def _handle(self):
        try:
            url = urlsplit(self.path)
            path = url.path
            if path.startswith("/api/") and len(path) > 5:
                path = path.rstrip("/")  # /api/health/ es lo mismo que /api/health
            if not path.startswith("/api/"):
                return self._static(path)
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            if length > MAX_BODY:
                self.close_connection = True
                return self._send_json(413, {"code": "too_large", "message": "Petición demasiado grande."})
            body = self.rfile.read(length) if length else b""
            try:
                # Protección CSRF: lo que modifica datos debe llevar una cabecera propia,
                # que un formulario de otra web no puede añadir.
                if self.command not in ("GET", "HEAD", "OPTIONS") and self.headers.get("X-Lumy") != "1":
                    raise ApiError(403, "csrf", "Petición no permitida.")
                req = Request(self.command, path[4:], self.headers, body, self._client_ip(), self._cookies(), parse_qs(url.query))
                resp = dispatch(req)
                status, data, cookies = resp.status, resp.data, resp.cookies
            except ApiError as e:
                status, data, cookies = e.status, {"code": e.code, "message": e.message}, []
            except Exception:  # noqa: BLE001
                log.exception("Error interno en %s %s", self.command, path)
                status, data, cookies = 500, {"code": "error", "message": "Error interno del servidor."}, []
            self._send_json(status, data if data is not None else {"ok": True}, cookies)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = _handle


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128


def make_server(host: str, port: int) -> Server:
    from . import api  # noqa: F401  (registra las rutas)

    return Server((host, port), Handler)
