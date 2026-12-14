# LumyLearn

PWA de **formación diaria** (antes «LumyFormación»): temarios con su índice por niveles, una lección al día generada
con IA (Groq) y guardada, versión para escuchar con la voz del iPhone, repaso espaciado de las preguntas, progreso y un
bot de Telegram propio que manda la lección a las 7:30 y deja contestar el repaso desde el chat.

Dirección: `https://formacion.lumitary.dev:8443` · Repositorio: `Lumitary/lumyformacion` · Puerto local: `8101`.

**Backend sin dependencias**: solo Python 3.10+ (librería estándar) y SQLite. No hay `pip`, ni entorno virtual, ni
ejecutables de terceros, ni CDN externas. Despliegue en el servidor: ver [DEPLOY.md](DEPLOY.md).

## Arrancar en local

1. `copy .env.example .env` y, para probar sin HTTPS, pon `COOKIE_SECURE=0` y una `DATABASE_PATH` local
   (p. ej. `data\lumylearn.db`). Para generar lecciones, rellena `AI_KEY` (Groq).
2. `py -3 -m lumylearn crear-admin` (crea tu cuenta con los temarios iniciales: los 7 de compliance, inactivos, y Economía e inversiones).
3. `py -3 -m lumylearn` (o doble clic en `iniciar.bat`) y abre http://127.0.0.1:8101.

Tests: `py -3 -m pytest` (usan una IA y un Telegram falsos; no salen a internet).

## Cómo funciona

- **Temarios**: cada uno con niveles (del más básico al más especializado) y temas ordenados. En la app se añade,
  edita, sube/baja (en el borde de un nivel pasa al nivel de al lado), cambia de nivel, salta, repite o borra cada tema.
  Al crear un temario, la IA propone el índice y lo revisas antes de guardarlo (o lo haces a mano).
- **Temarios iniciales** (`lumylearn/seeds.py`), empezando ambos por el nivel 1:
  «Negocio de Actimize y Archer» (43 temas) y «Economía e inversiones desde cero» (39 temas).
- **Lección del día**: por cada temario activo, el siguiente tema pendiente. Se genera una vez (explicación, ejemplo
  práctico en contexto bancario, ideas clave y 3-5 preguntas tipo test) y se guarda en la base de datos; abrirla otra vez
  no la regenera. Si un día no la terminas, al siguiente sigue siendo la misma. Tras terminar una, se deja generada la
  siguiente por si la IA no responde al día siguiente.
- **Escuchar**: lectura en voz alta en la propia PWA con la Web Speech API (voz del dispositivo), por frases, con
  pausa, párrafo anterior/siguiente, velocidad y voz. Opción de mantener la pantalla encendida (Wake Lock). Con la
  pantalla bloqueada iOS para la voz de las webs: para eso, Safari → «aA → Escuchar página» sigue sonando bloqueado.
- **Repaso espaciado** (SM-2 sencillo): al acabar una lección sus preguntas vuelven al día siguiente; si aciertas, el
  intervalo crece (1, 3, 3 × facilidad… días); si fallas, vuelve mañana y baja su facilidad. Máximo `REVIEW_MAX` al día.
- **Progreso**: racha (los días que no son de estudio no la rompen), mejor racha, avance por temario y nivel, aciertos,
  temas flojos y calendario de las últimas 12 semanas.
- **Telegram**: bot propio. Se vincula en *Ajustes → Telegram*. A tu hora y tus días (por defecto 07:30, L-V) manda la
  lección con botones «📝 Preguntas», «🎧 Escuchar» y «Empezar repaso»; las preguntas se contestan con botones.
  Comandos `/hoy`, `/repaso`, `/progreso`, `/ayuda`.
- **Planificador** (`scheduler.py`, dentro de la app): prepara las lecciones 45 min antes de la hora y las envía a su
  hora; si no puede generar alguna, avisa a LumyPanel (`LUMYHOME_TOKEN`). No necesita tareas programadas extra.
- **Seguridad**: contraseñas con scrypt, sesión en cookie `HttpOnly`/`Secure`/`SameSite=Lax` guardada como hash,
  cabecera anti-CSRF (`X-Lumy`) en todo lo que modifica, CSP estricta, límite de intentos de acceso y de registro,
  registro solo con código de invitación (`INVITE_CODE`), la app solo escucha en `127.0.0.1`.
- **Versión**: `lumylearn/version.py` (fuente única) → cabecera de «Hoy», barra lateral, *Ajustes → Novedades*,
  `/api/health` y `CHANGELOG.md` (se genera con `py -3 lumylearn/version.py`).

## Estructura

```
lumylearn/            servidor (paquete Python, se arranca con  py -3 -m lumylearn)
  httpd.py            HTTP sobre http.server: rutas, cookies, cabeceras de seguridad y ficheros de la PWA
  api.py              rutas de la API (/api/health, /api/today, /api/lessons, /api/syllabi, /api/review…)
  study.py            temarios, lección del día, generación con IA, SM-2 y progreso
  seeds.py            temarios iniciales por niveles
  ai.py               cliente de la IA (API compatible con OpenAI; Groq)
  telegram.py         bot de Telegram (long polling, botones para contestar)
  scheduler.py        preparación y envío de la lección del día
  auth.py, db.py, config.py, version.py, lumyhome_notify.py
  static/             PWA (HTML + JS en módulos, sin dependencias)
deploy/               tareas programadas, mantenimiento, vigilante y bloque de Caddy
tests/                pruebas (pytest)
```
