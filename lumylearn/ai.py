"""IA para proponer índices y generar lecciones, con cualquier API compatible con la de OpenAI (Groq por defecto).

Se configura en el .env (AI_URL, AI_KEY, AI_MODEL), igual que en LumyHogar:
- Groq (gratis):  AI_URL=https://api.groq.com/openai/v1   AI_MODEL=openai/gpt-oss-120b

Sin IA la app sigue funcionando con lo ya generado: lecciones guardadas, repaso y progreso."""
import json
import logging
import re
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from . import config

log = logging.getLogger("lumylearn.ai")


class AIError(Exception):
    pass


def enabled() -> bool:
    s = config.settings
    return bool(s.ai_url and s.ai_key and s.ai_model)


def provider() -> str:
    host = urlsplit(config.settings.ai_url).hostname or ""
    for needle, name in (("groq.com", "Groq"), ("mistral.ai", "Mistral"), ("openai.com", "OpenAI"),
                         ("openrouter.ai", "OpenRouter"), ("127.0.0.1", "Ollama"), ("localhost", "Ollama")):
        if host == needle or host.endswith("." + needle):
            return name
    return host


def _post(body: dict) -> dict:
    s = config.settings
    req = urllib.request.Request(f"{s.ai_url}/chat/completions", data=json.dumps(body).encode(), method="POST", headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {s.ai_key}", "User-Agent": "LumyLearn"})
    with urllib.request.urlopen(req, timeout=s.ai_timeout) as r:
        return json.load(r)


poster = _post            # los tests lo sustituyen


def chat(system: str, user: str, max_tokens: int = 2500, json_mode: bool = False, temperature: float = 0.4) -> str:
    """Una pregunta a la IA. Reintenta si el servicio pide esperar (429) o da un error temporal."""
    if not enabled():
        raise AIError("la IA no está configurada (AI_URL, AI_KEY y AI_MODEL en el .env)")
    s = config.settings
    url = urlsplit(s.ai_url)
    if url.scheme != "https" and url.hostname not in ("127.0.0.1", "localhost"):
        raise AIError("AI_URL debe ser https (o un servicio local en 127.0.0.1)")
    body = {"model": s.ai_model, "temperature": temperature, "max_tokens": max_tokens,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    model = s.ai_model.lower()
    if "gpt-oss" in model:
        # Modelo «que razona»: el razonamiento gasta tokens de la respuesta. Se le pide razonar poco y se deja margen.
        body["reasoning_effort"] = "low"
        body["max_tokens"] = max_tokens + 2000
    elif "qwen3" in model and "groq.com" in s.ai_url:
        body["reasoning_effort"] = "none"
    data = None
    for attempt in (1, 2, 3):
        try:
            data = poster(body)
            break
        except urllib.error.HTTPError as e:
            detail = e.read(300).decode("utf-8", "replace")
            if attempt < 3 and e.code in (429, 500, 502, 503):
                try:
                    wait = float(e.headers.get("Retry-After") or 5)
                except (ValueError, AttributeError):
                    wait = 5
                time.sleep(min(30, max(0, wait)))
                continue
            if e.code == 401:
                raise AIError("la clave de la IA (AI_KEY) no es válida")
            if e.code == 404:
                raise AIError(f"el modelo «{s.ai_model}» no existe en ese servicio (revisa AI_MODEL)")
            raise AIError(f"HTTP {e.code} {detail}".strip())
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
            raise AIError(f"no se puede conectar con la IA ({getattr(e, 'reason', e)})")
    try:
        text = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise AIError("la IA no ha devuelto el formato esperado")
    if not isinstance(text, str):
        raise AIError("la IA ha devuelto una respuesta vacía")
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    if not text:
        raise AIError("la IA ha devuelto una respuesta vacía")
    return text


def chat_json(system: str, user: str, max_tokens: int = 2500) -> dict:
    """Pide JSON a la IA y lo interpreta (tolera ```json … ``` y texto alrededor)."""
    text = chat(system, user, max_tokens=max_tokens, json_mode=True)
    return parse_json(text)


def parse_json(text: str) -> dict:
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    try:
        data = json.loads(t)
    except ValueError:
        m = re.search(r"\{.*\}", t, re.S)
        if not m:
            raise AIError("la IA no ha devuelto JSON")
        try:
            data = json.loads(m.group(0))
        except ValueError:
            raise AIError("la IA ha devuelto un JSON roto")
    if not isinstance(data, dict):
        raise AIError("la IA no ha devuelto un objeto JSON")
    return data
