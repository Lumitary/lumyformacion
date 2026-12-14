"""Versión de la aplicación (fuente única) y registro de cambios.

Sube VERSION y añade la entrada al principio de CHANGES en cada entrega; CHANGELOG.md (raíz del
proyecto) se genera con `py -3 lumylearn/version.py` y un test comprueba que está al día.
La versión se ve en la app (cabecera de «Hoy» y Ajustes → Novedades) y en /api/health."""

VERSION = "1.3.1"

# (versión, fecha, [cambios]) — la más reciente primero.
CHANGES = [
    ("1.3.1", "2026-12-14", [
        "Eliminar temarios: cada tarjeta de Temarios tiene una papelera (también en el menú ⋯ de cada temario). Pide confirmación y borra el temario con sus temas, lecciones, preguntas y repaso.",
        "Arreglo: en «Nuevo temario» de tipo General salía el selector «Idioma que quieres aprender». Ahora solo aparece al elegir el tipo Idioma.",
    ]),
    ("1.3.0", "2026-12-14", [
        "El temario «Negocio de Actimize y Archer» se divide en 7 temarios, cada uno por niveles desde el más básico: Archer, Actimize, CDD, Market Abuse, Prevención de Fraude, Fraude Interno y FATCA/CRS. Cada uno trae temas nuevos propios además de los del temario original.",
        "Nuevo comando  py -3 -m lumylearn dividir-temario  para dividir el temario que ya tienes conservando el progreso: los temas hechos o saltados, sus lecciones, preguntas y repaso pasan al temario nuevo que les toca. Los 7 quedan inactivos hasta que los actives en Temarios (o con --activos).",
        "Las cuentas nuevas reciben directamente los 7 temarios (inactivos) y «Economía e inversiones desde cero» (activo).",
    ]),
    ("1.2.0", "2026-12-14", [
        "Prueba de nivel al crear un temario: la IA prepara unas preguntas rápidas de varios niveles (de lo más fácil a lo más difícil, con opción «No lo sé»). Con tus respuestas estima tu nivel y propone un índice acorde: resume lo que ya dominas y empieza donde toca. También se puede proponer sin prueba o hacerlo a mano.",
        "Temarios de idiomas (inglés, italiano, francés, alemán, portugués, catalán, neerlandés, japonés y chino): al crear un temario eliges «Idioma» y la lengua. El índice sigue los niveles del Marco Europeo (A1 a C1) y las lecciones explican en español con vocabulario, frases de ejemplo y preguntas en el idioma que aprendes.",
        "Las frases en el idioma que aprendes se ven resaltadas en la lección, el repaso y Telegram, y al escuchar la lección se leen con una voz de ese idioma (si el iPhone la tiene instalada; si no, avisa de cómo descargarla).",
    ]),
    ("1.1.0", "2026-12-14", [
        "Temarios activos e inactivos: puedes tener temarios preparados sin seguirlos. Solo los activos tienen lección del día, entran en el repaso y se envían por Telegram; los inactivos se guardan con todo su progreso hasta que los actives.",
        "En Temarios salen separados en «Activos» e «Inactivos», cada uno con su interruptor. También en el índice de cada temario y al crear uno nuevo («Activo desde ya»).",
        "Arreglo: las preguntas de una lección marcada como «Hecha» sin contestarlas no entraban nunca en el repaso. Ahora entran al día siguiente.",
    ]),
    ("1.0.2", "2026-12-14", [
        "Nuevo icono de LumyLearn (birrete, libro abierto y botón de reproducir): en la pestaña del navegador, en la pantalla de entrada, en el menú lateral y en el iPhone al añadirla a la pantalla de inicio.",
        "Los enlaces al icono llevan versión para que el navegador no siga enseñando el anterior. En el iPhone, si sigue saliendo el viejo, quita la app de la pantalla de inicio y vuelve a añadirla.",
    ]),
    ("1.0.1", "2026-12-14", [
        "Mantenimiento: «lumylearn_ctl.py restart» (y el reinicio tras actualizar) no encontraba la app en un Windows en español, porque netstat dice «ESCUCHANDO» y no «LISTENING». Ahora la encuentra en cualquier idioma y la reinicia.",
        "DEPLOY.md: espera tras lanzar la tarea, curl.exe en PowerShell, qué mirar si la app no responde y otra forma de reiniciar con schtasks.",
    ]),
    ("1.0.0", "2026-12-14", [
        "Primera versión de LumyLearn: formación diaria en formacion.lumitary.dev, instalable en el iPhone como app (PWA).",
        "Temarios con su índice de temas organizado por niveles, del más básico al más especializado. Se puede añadir, editar, reordenar, cambiar de nivel, saltar y repetir cada tema. Al crear un temario nuevo, la IA (Groq) propone el índice y tú lo revisas antes de guardarlo.",
        "Dos temarios iniciales, empezando por el nivel más básico: «Negocio de Actimize y Archer» (AML/KYC, fraude interno, FATCA/CRS, prevención del fraude, abuso de mercado, GRC, hallazgos, SOX, PCI-DSS e ISO 27001) y «Economía e inversiones desde cero».",
        "Lección del día de cada temario activo, generada con la IA siguiendo el orden del índice y guardada (abrirla otra vez no la regenera): explicación, ejemplo práctico en contexto bancario, ideas clave y de 3 a 5 preguntas. Se prepara antes de la hora de envío y se deja adelantada la siguiente, por si la IA no responde.",
        "Escuchar la lección: lectura en voz alta desde la propia app con la voz del iPhone (pausa, párrafo anterior y siguiente, velocidad y voz).",
        "Repaso espaciado (SM-2 sencillo): las preguntas de lecciones pasadas vuelven al día siguiente y cada vez más separadas si las aciertas; si fallas, vuelven pronto. Repaso corto diario (10 preguntas como máximo).",
        "Progreso: racha de días, mejor racha, lecciones hechas por temario y por nivel, aciertos y temas flojos (los más fallados).",
        "Bot de Telegram propio de LumyLearn: a la hora elegida (por defecto 07:30, de lunes a viernes; se cambia en Ajustes) envía la lección del día, y las preguntas de la lección y el repaso se contestan desde el chat con botones. Comandos /hoy, /repaso, /progreso y /ayuda.",
        "Avisos a LumyPanel si no se puede generar la lección del día. /api/health con la versión para el piloto de LumyPanel.",
        "Cuenta con registro por código de invitación, contraseñas con hash scrypt, cookie de sesión HttpOnly/Secure/SameSite, cabecera anti-CSRF, CSP estricta y límite de intentos.",
    ]),
]


def changelog_md() -> str:
    out = ["# Historial de cambios", ""]
    for version, date, items in CHANGES:
        out += [f"## {version} · {date}", ""]
        out += [f"- {item}" for item in items]
        out.append("")
    return "\n".join(out)


if __name__ == "__main__":
    from pathlib import Path

    (Path(__file__).resolve().parent.parent / "CHANGELOG.md").write_text(changelog_md(), encoding="utf-8")
    print("CHANGELOG.md actualizado")
