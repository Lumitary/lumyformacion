"""Mantenimiento de LumyLearn en el servidor (solo librería estándar).

    py -3 deploy\\lumylearn_ctl.py daily        # lo que ejecuta la tarea diaria (todo en uno)
    py -3 deploy\\lumylearn_ctl.py update       # git pull --ff-only (+ reinicio si hay cambios)
    py -3 deploy\\lumylearn_ctl.py restart      # reinicia la app (run_app.bat la relanza)
    py -3 deploy\\lumylearn_ctl.py backup       # copia manual de la base de datos (las diarias las hace LumyHome)
    py -3 deploy\\lumylearn_ctl.py ensure       # vigilante: si la app no responde, lanza la tarea App
    py -3 deploy\\lumylearn_ctl.py health       # comprueba /api/health (código de salida 0 = OK)
    py -3 deploy\\lumylearn_ctl.py rotate-logs
    py -3 deploy\\lumylearn_ctl.py log-dir      # imprime la carpeta de logs

Configuración: .env (DATABASE_PATH, APP_PORT) y, opcional, deploy\\deploy.env
(BACKUP_DIR, KEEP, LOG_DIR, GIT_BRANCH, HEALTH_URL). Todo lleva valores por defecto razonables.

Las copias de seguridad diarias NO se hacen aquí: las gestiona LumyHome de forma centralizada
(copia consistente de la base de datos con su modo «sqlite»)."""
import json
import logging
import logging.handlers
import os
import re
import sqlite3
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_LOG = 5 * 1024 * 1024
PREFIX = "lumylearn-"


def read_env(path: Path) -> dict:
    out = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def config() -> dict:
    app = read_env(ROOT / ".env")
    dep = read_env(ROOT / "deploy" / "deploy.env")
    db = Path(app.get("DATABASE_PATH") or "data/lumylearn.db")
    if not db.is_absolute():
        db = ROOT / db
    port = app.get("APP_PORT") or "8101"
    return {
        "db": db,
        "port": int(port),
        "backup_dir": Path(dep.get("BACKUP_DIR") or db.parent / "backups"),
        "keep": int(dep.get("KEEP") or 14),
        "log_dir": Path(dep.get("LOG_DIR") or db.parent / "logs"),
        "branch": dep.get("GIT_BRANCH") or "main",
        "health_url": dep.get("HEALTH_URL") or f"http://127.0.0.1:{port}/api/health",
    }


def logger(cfg) -> logging.Logger:
    log = logging.getLogger("lumylearn-ctl")
    if not log.handlers:
        log.setLevel(logging.INFO)
        cfg["log_dir"].mkdir(parents=True, exist_ok=True)
        h = logging.handlers.RotatingFileHandler(cfg["log_dir"] / "mantenimiento.log", maxBytes=MAX_LOG, backupCount=5, encoding="utf-8")
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        log.addHandler(h)
        log.addHandler(logging.StreamHandler(sys.stdout))
    return log


def backup(cfg, log) -> Path | None:
    """Copia consistente con la API de backup de SQLite (válida con la app en marcha)."""
    if not cfg["db"].is_file():
        log.warning("No existe la base de datos %s; nada que copiar", cfg["db"])
        return None
    cfg["backup_dir"].mkdir(parents=True, exist_ok=True)
    dest = cfg["backup_dir"] / f"{PREFIX}{datetime.now():%Y%m%d-%H%M%S}.db"
    src = sqlite3.connect(cfg["db"].resolve().as_uri() + "?mode=ro", uri=True)
    dst = sqlite3.connect(dest)
    try:
        src.backup(dst)
        ok = dst.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        dst.close()
        src.close()
    if ok != "ok":
        log.error("La copia %s no pasa la comprobación de integridad: %s", dest, ok)
        dest.unlink(missing_ok=True)
        return None
    old = sorted(cfg["backup_dir"].glob(f"{PREFIX}*.db"))[: -cfg["keep"]]
    for f in old:
        f.unlink(missing_ok=True)
    log.info("Copia de seguridad creada: %s (se conservan %d)", dest.name, cfg["keep"])
    return dest


def git(*args) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, timeout=180)


def update(cfg, log) -> bool:
    """Trae los cambios de GitHub. Devuelve True si hay código nuevo."""
    if not (ROOT / ".git").exists():
        log.info("La carpeta no es un clon de git; se omite la actualización")
        return False
    before = git("rev-parse", "HEAD").stdout.strip()
    r = git("pull", "--ff-only", "origin", cfg["branch"])
    for _ in range(3):                         # cada intento puede destapar otro bloqueo distinto
        if r.returncode == 0:
            break
        msg = (r.stderr or r.stdout).strip()
        log.error("git pull falló: %s", msg)
        if not _unblock(msg, log):
            return False
        r = git("pull", "--ff-only", "origin", cfg["branch"])
    if r.returncode != 0:
        log.error("git pull sigue fallando: %s", (r.stderr or r.stdout).strip())
        return False
    after = git("rev-parse", "HEAD").stdout.strip()
    if before == after:
        log.info("Sin cambios en GitHub (%s)", after[:7])
        return False
    log.info("Actualizado %s → %s", before[:7], after[:7])
    return True


def _unblock(msg: str, log) -> bool:
    """Arregla lo que suele bloquear el git pull en el servidor sin perder nada:
    - cambios locales en ficheros del repo → se guardan con git stash (recuperables con «git stash list»);
    - ficheros sin seguimiento que el pull traería → se mueven a _bloqueos_git\\<fecha>\\."""
    low = msg.lower()
    files = [l.strip() for l in msg.splitlines() if l.startswith(("\t", "        ")) and l.strip()]
    fixed = False
    if "your local changes" in low:
        r = git("stash", "push", "-m", f"mantenimiento {time.strftime('%Y-%m-%d %H:%M')}")
        log.warning("Había cambios locales en el clon (%s): guardados con git stash", ", ".join(files) or "?")
        fixed = r.returncode == 0
    if "untracked working tree files" in low:
        dest = ROOT / "_bloqueos_git" / time.strftime("%Y%m%d-%H%M%S")
        for name in files:
            src = ROOT / name
            if src.is_file():
                (dest / name).parent.mkdir(parents=True, exist_ok=True)
                src.replace(dest / name)
                log.warning("Movido %s a %s para poder actualizar", name, dest)
                fixed = True
    return fixed


def listening_pid(port: int) -> list:
    out = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True, errors="replace").stdout
    return parse_listening(out, port)


def parse_listening(out: str, port: int) -> list:
    """PIDs que escuchan en el puerto. Vale para Windows en cualquier idioma («LISTENING», «ESCUCHANDO»…):
    se reconoce la escucha porque la dirección remota es :0."""
    pids = set()
    for line in out.splitlines():
        m = re.search(rf"^\s*TCP\s+\S+:{port}\s+\S+:0\s+\S+\s+(\d+)\s*$", line)
        if m:
            pids.add(m.group(1))
    return sorted(pids)


APP_TASK = r"\Zanarkand\LumyLearn\App"


def start_task(log) -> None:
    """Lanza la tarea del bucle run_app.bat. Si ya está en marcha, Windows no abre otra (no pasa nada)."""
    r = subprocess.run(["schtasks", "/Run", "/TN", APP_TASK], capture_output=True, text=True)
    log.info("Lanzada la tarea %s (%s)", APP_TASK, (r.stdout or r.stderr).strip().splitlines()[-1:] or "")


def restart(cfg, log) -> None:
    """Mata el proceso que escucha en el puerto; el bucle de run_app.bat lo vuelve a lanzar.
    Si no había ningún proceso, el bucle tampoco está: se lanza la tarea App."""
    if os.name != "nt":
        log.info("Reinicio manual (no es Windows)")
        return
    pids = listening_pid(cfg["port"])
    for pid in pids:
        subprocess.run(["taskkill", "/PID", pid, "/F"], capture_output=True)
    if pids:
        log.info("Reinicio de la app (PID %s); run_app.bat la relanza en unos segundos", ", ".join(pids))
    else:
        log.info("La app no estaba en marcha")
        start_task(log)


def ensure(cfg, log) -> int:
    """Vigilante (cada 10 min): si la app no responde, lanza la tarea App. En silencio si todo va bien."""
    if health(cfg, None, wait=0):
        return 0
    time.sleep(20)            # puede estar reiniciándose (el bucle tarda ~10 s)
    if health(cfg, None, wait=0):
        return 0
    log.warning("Vigilante: la app no responde")
    if os.name == "nt":
        start_task(log)
    return 0 if health(cfg, log, wait=60) else 1


def health(cfg, log, wait=60) -> bool:
    deadline = time.time() + wait
    last = ""
    while True:
        try:
            with urllib.request.urlopen(cfg["health_url"], timeout=5) as r:
                data = json.load(r)
            if data.get("ok"):
                if log:
                    log.info("Health OK (versión %s)", data.get("version"))
                return True
        except Exception as e:  # noqa: BLE001
            last = str(e)
        if time.time() > deadline:
            if log:
                log.error("Health KO tras %ds: %s", wait, last)
            return False
        time.sleep(3)


def rotate_logs(cfg, log=None) -> None:
    """Rota app.log si supera 5 MB (se llama antes de arrancar cada proceso)."""
    if not cfg["log_dir"].is_dir():
        return
    for f in cfg["log_dir"].glob("*.log"):
        if f.name.startswith("mantenimiento"):
            continue
        try:
            if f.stat().st_size > MAX_LOG:
                bak = f.with_suffix(".log.old")
                bak.unlink(missing_ok=True)
                f.rename(bak)
        except OSError:
            pass


def code_version() -> str | None:
    m = re.search(r'^VERSION\s*=\s*"([^"]+)"', (ROOT / "lumylearn" / "version.py").read_text(encoding="utf-8"), re.M)
    return m.group(1) if m else None


def running_version(cfg) -> str | None:
    try:
        with urllib.request.urlopen(cfg["health_url"], timeout=5) as r:
            return json.load(r).get("version")
    except Exception:  # noqa: BLE001
        return None


def stale(cfg, log) -> bool:
    """True si la app en marcha no es la versión del código descargado (p. ej. tras un git pull a mano)."""
    running, code = running_version(cfg), code_version()
    if running and code and running != code:
        log.info("En marcha v%s pero el código es v%s", running, code)
        return True
    return False


def daily(cfg, log) -> int:
    log.info("=== Mantenimiento diario ===")
    # Sin copia: la base de datos la copia LumyHome cada día (centralizado).
    if update(cfg, log) or stale(cfg, log):
        restart(cfg, log)
        time.sleep(10)
    ok = health(cfg, log)
    if not ok:
        log.error("La app no responde: reintento de reinicio")
        restart(cfg, log)
        ok = health(cfg, log, wait=90)
    rotate_logs(cfg)
    return 0 if ok else 1


def main(argv) -> int:
    cmd = argv[1] if len(argv) > 1 else "daily"
    cfg = config()
    if cmd == "log-dir":
        print(cfg["log_dir"])
        return 0
    if cmd == "rotate-logs":
        rotate_logs(cfg)
        return 0
    log = logger(cfg)
    if cmd == "daily":
        return daily(cfg, log)
    if cmd == "update":
        if update(cfg, log) or stale(cfg, log):
            restart(cfg, log)
            time.sleep(10)
            return 0 if health(cfg, log, wait=60) else 1
        return 0
    if cmd == "restart":
        restart(cfg, log)
        time.sleep(10)
        return 0 if health(cfg, log, wait=60) else 1
    if cmd == "backup":
        return 0 if backup(cfg, log) else 1
    if cmd == "ensure":
        return ensure(cfg, log)
    if cmd == "health":
        return 0 if health(cfg, log, wait=1) else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
