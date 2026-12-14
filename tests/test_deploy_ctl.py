import importlib.util
import logging
import sqlite3
from pathlib import Path

from lumylearn import version

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("lumylearn_ctl", ROOT / "deploy" / "lumylearn_ctl.py")
ctl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ctl)


def test_backup_keeps_last_n(tmp_path):
    db = tmp_path / "x.db"
    c = sqlite3.connect(db)
    c.execute("CREATE TABLE t (a)")
    c.execute("INSERT INTO t VALUES (1)")
    c.commit()
    c.close()
    cfg = {"db": db, "backup_dir": tmp_path / "b", "keep": 3}
    (tmp_path / "b").mkdir()
    for i in range(5):
        (tmp_path / "b" / f"lumylearn-2000010{i}-000000.db").write_bytes(b"old")
    out = ctl.backup(cfg, logging.getLogger("t"))
    files = sorted((tmp_path / "b").glob("lumylearn-*.db"))
    assert out in files and len(files) == 3
    assert sqlite3.connect(out).execute("SELECT a FROM t").fetchone()[0] == 1


def test_rotate_logs(tmp_path):
    big = tmp_path / "app.log"
    big.write_bytes(b"x" * (ctl.MAX_LOG + 1))
    ctl.rotate_logs({"log_dir": tmp_path})
    assert not big.exists() and (tmp_path / "app.log.old").exists()


def test_config_reads_env(tmp_path, monkeypatch):
    monkeypatch.setattr(ctl, "ROOT", tmp_path)
    (tmp_path / "deploy").mkdir()
    (tmp_path / ".env").write_text("DATABASE_PATH=datos/n.db\nAPP_PORT=9999\n", encoding="utf-8")
    cfg = ctl.config()
    assert cfg["port"] == 9999 and cfg["db"] == tmp_path / "datos" / "n.db"
    assert cfg["health_url"] == "http://127.0.0.1:9999/api/health"


def test_changelog_up_to_date():
    assert (ROOT / "CHANGELOG.md").read_text(encoding="utf-8") == version.changelog_md(), \
        "Ejecuta: py -3 lumylearn/version.py"


def test_sw_cache_follows_version():
    sw = (ROOT / "lumylearn" / "static" / "sw.js").read_text(encoding="utf-8")
    assert f"lumylearn-{version.VERSION}" in sw, "Sube el nombre de la caché de sw.js con la versión"


def test_code_version_matches_package():
    assert ctl.code_version() == version.VERSION


def test_default_port_is_8101(tmp_path, monkeypatch):
    monkeypatch.setattr(ctl, "ROOT", tmp_path)
    (tmp_path / "deploy").mkdir()
    assert ctl.config()["port"] == 8101


def test_daily_does_not_backup(monkeypatch):
    """Las copias las hace LumyHome: el mantenimiento diario no copia la base de datos."""
    monkeypatch.setattr(ctl, "backup", lambda *a: (_ for _ in ()).throw(AssertionError("no debe copiar")))
    monkeypatch.setattr(ctl, "update", lambda *a: False)
    monkeypatch.setattr(ctl, "stale", lambda *a: False)
    monkeypatch.setattr(ctl, "health", lambda *a, **k: True)
    monkeypatch.setattr(ctl, "rotate_logs", lambda *a: None)
    assert ctl.daily({}, logging.getLogger("t")) == 0


def test_update_unblocks_local_changes_and_untracked(tmp_path, monkeypatch):
    import subprocess

    def run(*a, cwd):
        subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True)
    origin, server, dev = tmp_path / "origin.git", tmp_path / "server", tmp_path / "dev"
    run("init", "--bare", "-b", "main", str(origin), cwd=tmp_path)
    run("clone", str(origin), str(dev), cwd=tmp_path)
    for d in (dev,):
        run("config", "user.email", "t@t", cwd=d); run("config", "user.name", "t", cwd=d)
    (dev / "a.txt").write_text("1")
    run("add", ".", cwd=dev); run("commit", "-m", "1", cwd=dev); run("push", "origin", "main", cwd=dev)
    run("clone", str(origin), str(server), cwd=tmp_path)
    run("config", "user.email", "t@t", cwd=server); run("config", "user.name", "t", cwd=server)
    # en el desarrollo: cambia a.txt y añade b.txt
    (dev / "a.txt").write_text("2"); (dev / "b.txt").write_text("nuevo")
    run("add", ".", cwd=dev); run("commit", "-m", "2", cwd=dev); run("push", "origin", "main", cwd=dev)
    # en el servidor: a.txt tocado a mano y un b.txt suelto
    (server / "a.txt").write_text("tocado"); (server / "b.txt").write_text("suelto")
    monkeypatch.setattr(ctl, "ROOT", server)
    assert ctl.update({"branch": "main"}, logging.getLogger("t")) is True
    assert (server / "a.txt").read_text() == "2" and (server / "b.txt").read_text() == "nuevo"
    assert list((server / "_bloqueos_git").rglob("b.txt"))


def test_listening_pid_any_language():
    out = """
  Proto  Dirección local          Dirección remota        Estado           PID
  TCP    127.0.0.1:8101         0.0.0.0:0              ESCUCHANDO       4242
  TCP    127.0.0.1:8101         127.0.0.1:50000        ESTABLECIDA      4242
  TCP    127.0.0.1:81010        0.0.0.0:0              ESCUCHANDO       999
  TCP    0.0.0.0:8100           0.0.0.0:0              LISTENING        77
"""
    assert ctl.parse_listening(out, 8101) == ["4242"]
    assert ctl.parse_listening(out, 8100) == ["77"]
