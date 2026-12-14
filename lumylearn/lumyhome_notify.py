"""Enviar avisos a LumyHome desde cualquier app del servidor. Solo librería estándar.

Copia este fichero a la app (p. ej. junto a app.py) y añade a su .env:

    LUMYHOME_URL=http://127.0.0.1:8097        # directo al puerto local: no pasa por Caddy ni por internet
    LUMYHOME_TOKEN=lh_...                       # LumyHome → Ajustes → Tokens de API → Nuevo token

Uso:

    from lumyhome_notify import notify
    notify("Netflix se renueva el lunes", "12,99 € con la tarjeta acabada en 4417", level="info")
    notify("Copia de LumyTonic fallida", str(err), level="error")
    notify("Lista de la compra actualizada", "Laura ha añadido 3 cosas", to="all")

level: "info" | "warn" | "error".  to: "admins" (por defecto), "all" o un nombre de usuario de LumyHome.
Nunca lanza excepciones: si LumyHome no responde, devuelve False y la app sigue a lo suyo.
También desde consola:  py -3 lumyhome_notify.py "Título" "Texto"
"""
import json
import os
import sys
import urllib.request


def notify(title: str, message: str = "", level: str = "info", url: str = "", to: str = "admins",
           timeout: float = 5) -> bool:
    base = os.environ.get("LUMYHOME_URL", "http://127.0.0.1:8097").rstrip("/")
    token = os.environ.get("LUMYHOME_TOKEN", "")
    if not token:
        print("lumyhome_notify: falta LUMYHOME_TOKEN", file=sys.stderr)
        return False
    body = json.dumps({"title": title, "message": message, "level": level, "url": url, "to": to}).encode()
    req = urllib.request.Request(f"{base}/api/notify", data=body, method="POST", headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status == 200
    except Exception as e:  # noqa: BLE001
        print(f"lumyhome_notify: no se pudo enviar el aviso ({e})", file=sys.stderr)
        return False


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(0 if notify(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "") else 1)
