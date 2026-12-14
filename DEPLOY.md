# Despliegue de LumyLearn en el minipc (24/7)

Mismo patrón que LumyMarket / LumyPanel: Python sin dependencias + Caddy en el puerto **8443** (el router bloquea
80/443) con reto DNS de Cloudflare (dominio `lumitary.dev`). App en `127.0.0.1:8101`
(5000, 5001, 8090 y 8095-8100 ya están ocupados por las otras apps).

- Repositorio: https://github.com/Lumitary/lumyformacion (rama `main`).
- Dirección: `https://formacion.lumitary.dev:8443`.
- Código: `E:\Proyectos\LumyLearn` · Datos: `E:\Proyectos\LumyLearn-data\` (base de datos `lumylearn.db` y `logs\`).
- Tareas: `\Zanarkand\LumyLearn\App`, `\Mantenimiento` y `\Vigilante`.

## 1. Qué hace cada tarea

| Tarea | Cuándo | Qué hace |
|---|---|---|
| `\Zanarkand\LumyLearn\App` | Al iniciar el equipo (+1 min) | `deploy\run_app.bat`: arranca la app (con el planificador de la lección diaria y el bot) y la relanza si cae. **Sin el límite de 3 días** de schtasks (`deploy\tarea_app.py`) |
| `\Zanarkand\LumyLearn\Mantenimiento` | Cada día 05:15 | `lumylearn_ctl.py daily`: `git pull`, reinicio si hay código nuevo, health check y rotación de logs. **Sin copia**: la hace LumyPanel |
| `\Zanarkand\LumyLearn\Vigilante` | Cada 10 minutos | `lumylearn_ctl.py ensure`: si la app no responde, lanza la tarea App |

¿Hace falta alguna tarea más? **No.** La preparación (45 min antes) y el envío de la lección de las 7:30 los hace la
propia app (hilo del planificador), igual que el bot de LumyMarket. Si la app estaba caída a las 7:30, el Vigilante la
levanta y la lección se envía en cuanto arranca (hasta 4 h después). El mantenimiento de las 05:15 deja la app
actualizada antes de la preparación. Las copias las hace LumyPanel cada noche (modo «sqlite»).

- Logs: `app.log` y `mantenimiento.log` en `E:\Proyectos\LumyLearn-data\logs`.
- Forzar la actualización: `schtasks /Run /TN "\Zanarkand\LumyLearn\Mantenimiento"`.
- Comandos sueltos: `py -3 deploy\lumylearn_ctl.py update | restart | ensure | health | backup`.
- Comandos de la app: `py -3 -m lumylearn probar-ia | preparar-hoy | enviar-hoy USUARIO | probar-aviso | listar-usuarios`.

## 2. Pasos en el minipc (pendientes: hazlos en este orden)

Todos los comandos en una consola (`cmd`) normal salvo donde dice *administrador*.

### Paso 1. Clonar el repo y crear la carpeta de datos

```bat
git clone https://github.com/Lumitary/lumyformacion.git E:\Proyectos\LumyLearn
mkdir E:\Proyectos\LumyLearn-data
mkdir E:\Proyectos\LumyLearn-data\logs
```

Si el clon pide credenciales y usas el mismo *Personal Access Token* que en las otras apps, añade el repo
`lumyformacion` a su acceso (*Contents: read*) en GitHub → Settings → Developer settings → Fine-grained tokens.

### Paso 2. Crear el `.env` y tu usuario administrador

```bat
cd /d E:\Proyectos\LumyLearn
copy .env.example .env
notepad .env
```

Rellena en el `.env`:

- `AI_KEY=` tu clave de Groq (la misma que en LumyHogar sirve; `AI_URL` y `AI_MODEL` ya vienen puestos).
- `INVITE_CODE=` un código para poder registrarte desde la web (p. ej. el que genere
  `py -3 -c "import secrets; print(secrets.token_hex(4).upper())"`). Si lo dejas vacío el registro queda cerrado.
- `LUMYHOME_TOKEN=` → en LumyPanel: *Ajustes → Tokens de API → Nuevo* con el nombre «LumyLearn»
  (o `py -3 -m lumyhome crear-token LumyLearn` en `E:\Proyectos\LumyHome`).
- `TELEGRAM_BOT_TOKEN=` se rellena en el paso 6.

Después crea tu cuenta (con los dos temarios iniciales, empezando por el nivel 1) y comprueba la IA:

```bat
py -3 -m lumylearn crear-admin
py -3 -m lumylearn probar-ia
py -3 -m lumylearn preparar-hoy
```

`preparar-hoy` debe decir «lista (N preguntas)» en los dos temarios. (Opcional: `copy deploy\deploy.env.example deploy\deploy.env`.)

### Paso 3. Instalar las tareas programadas

Clic derecho en `E:\Proyectos\LumyLearn\deploy\install-tasks.bat` → **Ejecutar como administrador** (pide la
contraseña de Windows; si tu cuenta no tiene contraseña: `install-tasks.bat solo-sesion`). Luego:

```bat
schtasks /Run /TN "\Zanarkand\LumyLearn\App"
```

Espera **unos 15 segundos** (la tarea arranca `run_app.bat`, que antes prepara los logs) y comprueba:

```bat
curl.exe http://127.0.0.1:8101/api/health
```

(En PowerShell escribe `curl.exe`, no `curl`: `curl` ahí es `Invoke-WebRequest`. También vale
`Invoke-RestMethod http://127.0.0.1:8101/api/health`.) Debe responder `"ok":true` con `"version":"1.3.1"`.

**Si no conecta:**

1. Mira si la tarea está en marcha: `schtasks /Query /TN "\Zanarkand\LumyLearn\App" /V /FO LIST` → «Estado: En
   ejecución» y «Último resultado: 267009» (= sigue corriendo). Si el último resultado es otro número, la tarea no pudo
   arrancar (contraseña de Windows o ruta): vuelve a ejecutar `install-tasks.bat` como administrador.
2. Mira el log de la app: `type E:\Proyectos\LumyLearn-data\logs\app.log` (o
   `Get-Content E:\Proyectos\LumyLearn-data\logs\app.log -Tail 40` en PowerShell). Debe terminar en
   «Escuchando en http://127.0.0.1:8101». Si hay un error, sale justo encima.
3. Arráncala a mano para ver el error en pantalla: para la tarea con
   `schtasks /End /TN "\Zanarkand\LumyLearn\App"` y ejecuta `cd /d E:\Proyectos\LumyLearn` y `py -3 -m lumylearn`.
   Ctrl+C para pararla y vuelve a lanzar la tarea.
4. Si dice que el puerto está ocupado: `netstat -ano | findstr :8101` te da el PID del programa que lo usa.

### Paso 4. Añadir el bloque de Caddy y recargarlo

1. Abre `E:\Proyectos\_infra\caddy\Caddyfile` y pega al final el contenido de
   `E:\Proyectos\LumyLearn\deploy\Caddyfile.lumylearn` (bloque `formacion.lumitary.dev:8443 { … }`). Ojo con que los
   comentarios lleven su `#` (un comentario sin `#` hace que Caddy se cierre sin decir nada).
2. Recarga Caddy desde su carpeta:

```bat
cd /d E:\Proyectos\_infra\caddy
caddy.exe validate --config Caddyfile
caddy.exe reload --config Caddyfile
```

### Paso 5. Crear el registro DNS en Cloudflare

Cloudflare → `lumitary.dev` → *DNS → Records → Add record*:

- Tipo **CNAME**, nombre `formacion`, destino `zanarkand.lumitary.dev`.
- El mismo modo de proxy (nube gris o naranja) que tienen `home` y `lumymarket`.

Espera un par de minutos y abre `https://formacion.lumitary.dev:8443` desde el móvil **con datos móviles**: debe salir
la pantalla de entrada de LumyLearn (la primera vez Caddy tarda unos segundos en sacar el certificado).

### Paso 6. Crear el bot con BotFather y vincularlo

1. En Telegram, abre **@BotFather** → `/newbot` → nombre «LumyLearn» y un usuario acabado en `bot`
   (p. ej. `LumyLearnXaviBot`). Te da un token `123456:ABC…`.
2. Ponlo en el `.env`: `TELEGRAM_BOT_TOKEN=<token>` y reinicia la app:

```bat
cd /d E:\Proyectos\LumyLearn
py -3 deploy\lumylearn_ctl.py restart
```

   Si no reinicia, hazlo con las tareas (espera ~15 s entre una y otra):

```bat
schtasks /End /TN "\Zanarkand\LumyLearn\App"
schtasks /Run /TN "\Zanarkand\LumyLearn\App"
```

   En `E:\Proyectos\LumyLearn-data\logs\app.log` debe salir «Bot de Telegram activo (@…)».
3. En la app: *Ajustes → Telegram → Vincular* → «Abrir @…» → *Iniciar*. Vuelve a la app y pulsa «Ya lo he hecho»:
   debe salir «✅ Vinculado». Revisa la hora (07:30) y los días (L-V).

### Paso 7. Actualizar LumyPanel y comprobar la ficha y la copia

LumyPanel 1.14.0 ya trae a LumyLearn. Actualízalo (o espera a su mantenimiento de las 04:55):

```bat
schtasks /Run /TN "\Zanarkand\LumyHome\Mantenimiento"
```

Al reiniciar, la ficha de LumyLearn aparece sola en el inicio (solo administradores), con la comprobación
`127.0.0.1:8101/api/health`, las tareas `\Zanarkand\LumyLearn\App` y `\Mantenimiento` y la copia diaria de
`E:\Proyectos\LumyLearn-data\lumylearn.db` en modo «sqlite». Comprueba en LumyPanel:

- El piloto de LumyLearn sale **verde** con la versión 1.3.1.
- *Ajustes → Apps → LumyLearn → Comprobar en el servidor*: todo en verde.
- *Servidor → Copias → Ahora* en LumyLearn: la copia sale en verde.

Y desde LumyLearn: `py -3 -m lumylearn probar-aviso` → te llega el aviso de prueba por el bot de LumyPanel.

### Paso 8. Comprobaciones finales

- [ ] `curl.exe http://127.0.0.1:8101/api/health` → `"ok":true`, `"version":"1.3.1"`, `"ai":"Groq"`, `"telegram":"on"`.
- [ ] iPhone: Safari → `https://formacion.lumitary.dev:8443` → entrar → *Compartir → Añadir a pantalla de inicio*.
      Abre la app instalada y entra con tu usuario (la PWA guarda su propia sesión).
- [ ] *Hoy* muestra la lección de los temarios activos (Economía de entrada; los 7 de compliance nacen inactivos y se activan en *Temarios*). Abre una, pulsa ▶ y comprueba que se oye;
      prueba la pausa y la velocidad. Contesta las preguntas: la lección pasa a «Hecha».
- [ ] En *Ajustes → Voz*, elige una voz de España; si quieres una mejor, descárgala en el iPhone (*Ajustes →
      Accesibilidad → Contenido leído → Voces → Español*).
- [ ] Lección de prueba por Telegram: *Ajustes → Telegram → «Enviarme la de hoy ahora»* (o
      `py -3 -m lumylearn enviar-hoy TU_USUARIO`). Llega la lección con botones; «📝 Preguntas» deja contestarlas en el chat.
- [ ] Al día siguiente laborable a las 07:30 llega la lección sola, y `/repaso` en el bot trae las preguntas de ayer.
- [ ] Reinicio completo del minipc: la tarea App arranca sola y `/api/health` responde.

## 3. Actualizaciones con un paso a mano

### 1.3.0 · Dividir «Negocio de Actimize y Archer» en 7 temarios

Desde la 1.3.0 el temario de compliance son 7: Archer, Actimize, CDD, Market Abuse, Prevención de Fraude, Fraude
Interno y FATCA/CRS, cada uno por niveles desde el más básico. Las cuentas nuevas ya los reciben así; tu base de datos
del minipc tiene todavía el temario único, y se divide una vez con este comando (en PowerShell):

```powershell
cd E:\Proyectos\LumyLearn
git pull
py -3 deploy\lumylearn_ctl.py restart
py -3 -m lumylearn dividir-temario
```

- Conserva el progreso: los temas hechos o saltados, sus lecciones, preguntas, respuestas y repaso pasan al temario
  nuevo que les toca. Los temas que añadiste tú van a «Actimize», al final de su nivel.
- Los 7 quedan **inactivos**: actívalos en *Temarios* con su interruptor. Si prefieres dejar alguno activo ya:
  `py -3 -m lumylearn dividir-temario --activos "Archer,Actimize"` (o `--activos todos`).
- Al terminar lista tus temarios con su estado. Si lo vuelves a lanzar, no hace nada.
- Copia previa (opcional; LumyPanel ya hace la diaria): *LumyPanel → Servidor → Copias → Ahora* en LumyLearn.
