"""Arranque del servidor y comandos de administración.

    py -3 -m lumylearn                                # arranca el servidor (planificador y bot incluidos)
    py -3 -m lumylearn crear-admin                    # crea tu cuenta (con los dos temarios iniciales)
    py -3 -m lumylearn resetear-password USUARIO      # cierra también sus sesiones
    py -3 -m lumylearn listar-usuarios
    py -3 -m lumylearn probar-ia                      # comprueba la conexión con Groq
    py -3 -m lumylearn preparar-hoy [USUARIO]         # genera ya la lección de hoy (sin esperar a la hora)
    py -3 -m lumylearn enviar-hoy USUARIO             # envía ya la lección de hoy por Telegram
    py -3 -m lumylearn probar-aviso                   # aviso de prueba a LumyPanel
"""
import argparse
import getpass
import logging
import sys

from . import auth, config, db
from .errors import ApiError
from .version import VERSION

log = logging.getLogger("lumylearn")


def setup() -> None:
    config.load_dotenv()
    config.settings = config.Settings.from_env()
    db.open_db(config.settings.db_path)


def serve() -> int:
    try:
        import hashlib
        import sqlite3  # noqa: F401

        hashlib.scrypt(b"x", salt=b"y", n=16, r=8, p=1, dklen=16)
    except Exception as exc:  # noqa: BLE001
        log.error("Este Python no dispone de un módulo necesario (sqlite3 / scrypt): %s", exc)
        return 1
    from . import ai, scheduler, telegram
    from .httpd import make_server

    s = config.settings
    server = make_server(s.host, s.port)
    users = db.query_one("SELECT COUNT(*) AS n FROM users")["n"]
    log.info("LumyLearn v%s", VERSION)
    log.info("Base de datos: %s (%d usuarios)", s.db_path, users)
    if not users:
        log.warning("No hay usuarios: crea el primero con  py -3 -m lumylearn crear-admin")
    if not s.cookie_secure:
        log.warning("COOKIE_SECURE=0: úsalo solo en pruebas locales sin HTTPS")
    log.info("IA: %s", f"{ai.provider()} · {s.ai_model}" if ai.enabled() else "sin configurar (solo lo ya generado)")
    if not s.lumyhome_token:
        log.info("Sin LUMYHOME_TOKEN: los fallos de generación no avisan a LumyPanel")
    if s.scheduler:
        scheduler.start()
        log.info("Planificador: prepara la lección %d min antes de la hora de cada persona y la envía a su hora", s.prepare_before_min)
        if s.telegram_token:
            telegram.start()
        else:
            log.info("Sin TELEGRAM_BOT_TOKEN: no hay bot (la app funciona igual)")
    log.info("Escuchando en http://%s:%s  (Ctrl+C para parar)", s.host, s.port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log.info("Parando…")
    finally:
        scheduler.stop()
        telegram.stop()
        server.server_close()
    return 0


def ask_password() -> str:
    while True:
        p1 = getpass.getpass("Contraseña (mínimo 8 caracteres): ")
        p2 = getpass.getpass("Repite la contraseña: ")
        if p1 != p2:
            print("No coinciden, prueba otra vez.")
            continue
        try:
            auth.check_password_rules(p1)
        except ApiError as err:
            print(err.message)
            continue
        return p1


def crear_admin(args) -> int:
    from . import study
    username = args.usuario or input("Nombre de usuario: ").strip()
    name = args.nombre or input("Nombre visible: ").strip()
    password = ask_password()
    try:
        with db.tx() as conn:
            uid = auth.create_user(conn, username, name, password, is_admin=True)
            n = study.seed_user(conn, uid)
    except ApiError as err:
        print(err.message)
        return 1
    print(f"Usuario «{username}» creado con {n} temarios iniciales. Ya puedes iniciar sesión.")
    return 0


def _user(username: str):
    row = db.query_one("SELECT * FROM users WHERE username=?", (username,))
    if not row:
        print("Ese usuario no existe.")
    return row


def _first_user(username: str | None):
    if username:
        return _user(username)
    row = db.query_one("SELECT * FROM users WHERE is_admin=1 ORDER BY created_at LIMIT 1")
    if not row:
        print("No hay usuarios: crea el primero con  py -3 -m lumylearn crear-admin")
    return row


def resetear_password(args) -> int:
    row = _user(args.usuario)
    if not row:
        return 1
    password = ask_password()
    with db.tx() as conn:
        conn.execute("UPDATE users SET password_hash=?, active=1 WHERE id=?", (auth.hash_password(password), row["id"]))
        auth.delete_user_sessions(conn, row["id"])
    print("Contraseña cambiada. Se han cerrado sus sesiones abiertas.")
    return 0


def listar_usuarios(args) -> int:
    for r in db.query("SELECT * FROM users ORDER BY created_at"):
        n = db.query_one("SELECT COUNT(*) AS n FROM syllabi WHERE user_id=?", (r["id"],))["n"]
        tg = "Telegram vinculado" if r["telegram_chat_id"] else "sin Telegram"
        print(f"{r['username']:<20} {r['display_name']:<25} {n} temarios  {r['send_at']} días {r['send_days']}  {tg}"
              f"{'  admin' if r['is_admin'] else ''}")
    return 0


def probar_ia(args) -> int:
    from . import ai
    s = config.settings
    if not ai.enabled():
        print("La IA no está configurada: pon AI_URL, AI_KEY y AI_MODEL en el .env.")
        return 1
    print(f"Proveedor: {ai.provider()}  ·  modelo {s.ai_model}  ·  {s.ai_url}")
    try:
        print("Respuesta:", ai.chat("Responde en una frase.", "Di «LumyLearn funciona» y nada más.", max_tokens=30))
    except ai.AIError as e:
        print(f"ERROR: {e}")
        return 1
    return 0


def preparar_hoy(args) -> int:
    from . import study
    user = _first_user(args.usuario)
    if not user:
        return 1
    bad = 0
    for it in study.today_items(user, generate=True):
        s = it["syllabus"]
        if it.get("finished"):
            print(f"{s['title']}: temario terminado")
        elif it["lesson"]:
            print(f"{s['title']}: «{it['lesson']['title']}» lista ({it['lesson']['questions']} preguntas)")
        else:
            print(f"{s['title']}: ERROR {it['error']}")
            bad += 1
    return 1 if bad else 0


def enviar_hoy(args) -> int:
    from . import telegram
    user = _user(args.usuario)
    if not user:
        return 1
    if not telegram.enabled() or not user["telegram_chat_id"]:
        print("Falta TELEGRAM_BOT_TOKEN en el .env o ese usuario no ha vinculado el bot (Ajustes → Telegram).")
        return 1
    try:
        telegram.send_today(user)
    except telegram.TelegramError as e:
        print(f"ERROR: {e}")
        return 1
    print("Enviada.")
    return 0


def probar_aviso(args) -> int:
    from . import scheduler
    if not config.settings.lumyhome_token:
        print("Falta LUMYHOME_TOKEN en el .env (LumyPanel → Ajustes → Tokens de API → Nuevo «LumyLearn»).")
        return 1
    ok = scheduler.notify("Prueba de LumyLearn", "Si ves esto, los avisos de LumyLearn llegan a LumyPanel.", level="info")
    print("Aviso enviado." if ok else "LumyPanel no ha aceptado el aviso.")
    return 0 if ok else 1


def dividir_temario(args) -> int:
    """Divide «Negocio de Actimize y Archer» en los 7 temarios nuevos, conservando el progreso."""
    from . import study
    from .seeds import COMPLIANCE_SEEDS
    active = None
    if args.activos:
        names = {sd["seed"]: sd["seed"] for sd in COMPLIANCE_SEEDS} | {sd["title"].lower(): sd["seed"] for sd in COMPLIANCE_SEEDS}
        wanted = [x.strip().lower() for x in args.activos.split(",") if x.strip()]
        if wanted == ["todos"]:
            active = {sd["seed"] for sd in COMPLIANCE_SEEDS}
        elif wanted == ["ninguno"]:
            active = set()
        else:
            bad = [w for w in wanted if w not in names]
            if bad:
                print(f"No conozco: {', '.join(bad)}. Usa: todos, ninguno o una lista como "
                      f"\"Archer,Actimize\" ({', '.join(sd['title'] for sd in COMPLIANCE_SEEDS)}).")
                return 1
            active = {names[w] for w in wanted}
    users = [_user(args.usuario)] if args.usuario else db.query("SELECT * FROM users ORDER BY created_at")
    if args.usuario and not users[0]:
        return 1
    done = 0
    for user in users:
        with db.tx() as conn:
            r = study.split_compliance(conn, user["id"], active)
        if r is None:
            print(f"{user['username']}: no tiene el temario «Negocio de Actimize y Archer» (ya dividido o borrado).")
            continue
        done += 1
        print(f"{user['username']}: creados {len(r['created'])} temarios ({', '.join(r['created']) or 'ya existían'}); "
              f"{r['moved']} temas con progreso conservado; {r['custom']} temas tuyos movidos a «Actimize».")
        for s in db.query("SELECT title, active FROM syllabi WHERE user_id=? ORDER BY position", (user["id"],)):
            print(f"   {'activo  ' if s['active'] else 'inactivo'}  {s['title']}")
    return 0


def main(argv=None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(prog="py -3 -m lumylearn", description=f"LumyLearn {VERSION}")
    sub = parser.add_subparsers(dest="cmd")
    p = sub.add_parser("crear-admin", help="Crea tu cuenta (administrador) con los temarios iniciales")
    p.add_argument("--usuario")
    p.add_argument("--nombre")
    p.set_defaults(func=crear_admin)
    p = sub.add_parser("resetear-password", help="Cambia la contraseña de un usuario")
    p.add_argument("usuario")
    p.set_defaults(func=resetear_password)
    p = sub.add_parser("listar-usuarios", help="Lista las cuentas")
    p.set_defaults(func=listar_usuarios)
    p = sub.add_parser("probar-ia", help="Comprueba la conexión con la IA (Groq)")
    p.set_defaults(func=probar_ia)
    p = sub.add_parser("preparar-hoy", help="Genera ya las lecciones de hoy")
    p.add_argument("usuario", nargs="?")
    p.set_defaults(func=preparar_hoy)
    p = sub.add_parser("enviar-hoy", help="Envía ya la lección de hoy por Telegram")
    p.add_argument("usuario")
    p.set_defaults(func=enviar_hoy)
    p = sub.add_parser("probar-aviso", help="Envía un aviso de prueba a LumyPanel")
    p.set_defaults(func=probar_aviso)
    p = sub.add_parser("dividir-temario", help="Divide «Negocio de Actimize y Archer» en 7 temarios conservando el progreso")
    p.add_argument("usuario", nargs="?", help="solo esta cuenta (por defecto, todas)")
    p.add_argument("--activos", help="todos, ninguno o lista separada por comas, p. ej. \"Archer,Actimize\" "
                                     "(por defecto, ninguno: se activan desde Temarios)")
    p.set_defaults(func=dividir_temario)
    args = parser.parse_args(argv)
    setup()
    if not getattr(args, "func", None):
        return serve()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
