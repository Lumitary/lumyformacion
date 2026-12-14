"""Temarios iniciales (se crean con la cuenta). Organizados por niveles, del más básico al más especializado;
la lección del día empieza por el primer tema del nivel 1.

Cada tema: (título, qué debe cubrir la lección). El índice se puede editar en la app (añadir, reordenar, saltar,
repetir) y la IA puede proponer más temas."""

LEVELS = ["Nivel 1 · Fundamentos", "Nivel 2 · Intermedio", "Nivel 3 · Avanzado", "Nivel 4 · Especializado"]

# Temario único original de Actimize/Archer (hasta la 1.2.0). Ya no se siembra: se conserva para dividir los
# temarios existentes con  py -3 -m lumylearn dividir-temario  (ver study.split_compliance).
LEGACY_COMPLIANCE = {
    "seed": "actimize-archer",
    "title": "Negocio de Actimize y Archer",
    "emoji": "🏦",
    "goal": ("Entender el negocio que hay detrás de las herramientas que gestiono en el banco como manager tecnológico "
             "de Auditoría y Cumplimiento Normativo: NICE Actimize (debida diligencia AML/KYC, fraude interno, FATCA/CRS, "
             "prevención del fraude y abuso de mercado) y RSA/Archer (GRC, gestión de hallazgos, SOX, PCI-DSS, ISO 27001). "
             "Conozco poco la herramienta y el negocio solo por encima; vengo de programar en COBOL."),
    "context": ("Ejemplos prácticos en un banco español (supervisión de Banco de España, SEPBLAC, CNMV y BCE), desde el punto "
                "de vista de quien administra la herramienta y habla con negocio, auditoría y cumplimiento."),
    "levels": LEVELS,
    "topics": [
        # ---------------- Nivel 1 · Fundamentos
        (1, "Qué es el cumplimiento normativo en un banco",
         "Para qué existe Cumplimiento, qué riesgos cubre (sanción, reputación, penal) y cómo se relaciona con Auditoría."),
        (1, "Las tres líneas de defensa",
         "Negocio, segunda línea (Riesgos y Cumplimiento) y tercera (Auditoría Interna): quién hace qué y dónde encajan Actimize y Archer."),
        (1, "Quién vigila a los bancos en España y Europa",
         "BCE/MUS, Banco de España, SEPBLAC, CNMV, EBA, ESMA y la futura AMLA: qué supervisa cada uno."),
        (1, "Riesgo, control, prueba y hallazgo",
         "Vocabulario básico de control interno: riesgo inherente y residual, control clave, prueba de diseño y de eficacia, deficiencia."),
        (1, "Qué es el blanqueo de capitales y la financiación del terrorismo",
         "Fases (colocación, estratificación, integración), por qué los bancos son la primera barrera y la Ley 10/2010."),
        (1, "Conoce a tu cliente (KYC) en pocas palabras",
         "Identificación, verificación, propósito de la relación, titular real y nivel de riesgo del cliente."),
        (1, "Qué es el fraude y sus tipos en banca",
         "Fraude externo e interno, fraude de pagos, suplantación, ingeniería social; diferencia entre prevenir y detectar."),
        (1, "Qué son FATCA y CRS",
         "Intercambio automático de información fiscal: residencia fiscal, cuentas declarables y modelo 290/289 en España."),
        (1, "Qué es el abuso de mercado",
         "Uso de información privilegiada y manipulación de mercado; por qué un banco debe vigilar órdenes y operaciones."),
        (1, "Qué es GRC (Gobierno, Riesgo y Cumplimiento)",
         "Por qué un banco necesita una plataforma GRC, qué problemas resuelve frente a hojas Excel y correos."),
        (1, "Panorama de NICE Actimize",
         "Qué hace la herramienta: datos de entrada, detección (reglas y modelos), alertas, casos y reporting. Vocabulario básico."),
        (1, "Panorama de Archer",
         "Qué hace la herramienta: aplicaciones, registros, cuestionarios, flujos de trabajo, informes y paneles. Casos de uso típicos."),
        # ---------------- Nivel 2 · Intermedio (negocio por módulo)
        (2, "Debida diligencia: simplificada, normal y reforzada",
         "Cuándo se aplica cada una, factores de riesgo de cliente, producto, canal y país; revisión periódica."),
        (2, "PEP, listas de sanciones y filtrado",
         "Personas con responsabilidad pública, listas ONU/UE/OFAC, coincidencias, falsos positivos y bloqueo de operaciones."),
        (2, "Monitorización de transacciones AML",
         "Escenarios típicos (fraccionamiento, cuentas puente, efectivo, países de riesgo), umbrales y segmentación de clientes."),
        (2, "Del aviso a la comunicación por indicio",
         "Investigación de alertas, análisis especial, comunicación al SEPBLAC, prohibición de revelación y conservación de documentos."),
        (2, "Fraude interno: empleados y conflictos",
         "Escenarios de fraude de empleados, accesos indebidos, segregación de funciones y cómo se investiga sin vulnerar derechos."),
        (2, "Prevención del fraude en pagos y banca digital",
         "Fraude con tarjeta, transferencias, APP fraud, SCA de PSD2, puntuación de riesgo en tiempo real y listas negras."),
        (2, "FATCA y CRS en la práctica",
         "Autocertificaciones, indicios de residencia, clasificación de entidades, cuentas preexistentes y reporte anual."),
        (2, "Abuso de mercado: MAR y comunicación de operaciones sospechosas",
         "Reglamento MAR, listas de iniciados, STOR a la CNMV, escenarios de front running, spoofing y wash trades."),
        (2, "SOX y el control interno sobre la información financiera",
         "Secciones 302 y 404, controles clave, ITGC, pruebas de eficacia y por qué afecta a bancos con matriz cotizada en EE. UU."),
        (2, "PCI-DSS: proteger los datos de tarjetas",
         "Los 12 requisitos, alcance (CDE), niveles de comerciante/proveedor, SAQ y ROC, y la versión 4.0."),
        (2, "ISO 27001: el sistema de gestión de seguridad",
         "SGSI, ciclo PDCA, análisis de riesgos, declaración de aplicabilidad y controles del Anexo A (versión 2022)."),
        (2, "Gestión de hallazgos y planes de acción",
         "Ciclo de vida de un hallazgo de auditoría o regulador: registro, criticidad, responsable, plan de acción, evidencias y cierre."),
        # ---------------- Nivel 3 · Avanzado (la herramienta por dentro)
        (3, "Arquitectura de Actimize",
         "Plataforma (AIS/RCM, ActOne), carga de datos, modelo de datos, motores de detección y gestión de alertas y casos."),
        (3, "Actimize SAM: monitorización AML",
         "Políticas, escenarios, perfiles de comportamiento, puntuación de alertas y trabajo del analista."),
        (3, "Actimize CDD y filtrado de listas",
         "Puntuación de riesgo del cliente, refresco de KYC, Watch List Filtering y ajuste de la coincidencia difusa."),
        (3, "Actimize para fraude: detección en tiempo real",
         "Soluciones de fraude de pagos y banca digital (IFM), modelos analíticos, decisiones en línea y fraude de empleados."),
        (3, "Actimize para abuso de mercado",
         "Vigilancia de órdenes y operaciones (SURVEIL-X), comunicaciones, alertas y relación con el STOR."),
        (3, "Actimize y el reporte FATCA/CRS",
         "Cómo se apoya la herramienta en la clasificación de clientes y la generación del reporte regulatorio."),
        (3, "Modelo de datos de Archer",
         "Aplicaciones, cuestionarios, sub-formularios, campos de referencia cruzada, campos calculados y permisos por rol."),
        (3, "Flujos de trabajo y notificaciones en Archer",
         "Advanced Workflow, estados, aprobaciones, recordatorios y notificaciones por correo."),
        (3, "Archer para auditoría y hallazgos",
         "Casos de uso de Audit Management e Issues Management: plan de auditoría, trabajos, hallazgos y seguimiento."),
        (3, "Archer para SOX, PCI-DSS e ISO 27001",
         "Biblioteca de controles, mapeo a normas, campañas de autoevaluación, pruebas y evidencias."),
        (3, "Integraciones y alimentación de datos",
         "Data Feeds de Archer, cargas de Actimize, calidad del dato y qué pasa cuando falla una carga."),
        # ---------------- Nivel 4 · Especializado
        (4, "Ajuste de reglas y umbrales (tuning)",
         "Pruebas por encima y por debajo del umbral (ATL/BTL), reducción de falsos positivos sin perder cobertura."),
        (4, "Gobierno de modelos y validación",
         "Riesgo de modelo, documentación, validación independiente, cambios controlados y lo que pide el supervisor."),
        (4, "Indicadores KPI y KRI de cumplimiento",
         "Productividad de alertas, plazos, atrasos, tasa de comunicación y cuadros de mando para la dirección."),
        (4, "Auditar la propia herramienta",
         "Cómo audita Auditoría Interna o el supervisor una herramienta AML/GRC: cobertura, completitud de datos, accesos y cambios."),
        (4, "Gestión del cambio y versiones de la herramienta",
         "Actualizaciones del fabricante, entornos, pruebas de regresión, segregación entre desarrollo y producción."),
        (4, "Inteligencia artificial en cumplimiento",
         "Aprendizaje automático en detección, explicabilidad, Reglamento Europeo de IA y riesgos de sesgo."),
        (4, "Nueva normativa europea AML (paquete AMLA)",
         "Reglamento único AML, nueva autoridad AMLA y qué cambiará en procesos y herramientas."),
        (4, "DORA y resiliencia operativa digital",
         "Reglamento DORA: riesgo TIC, incidentes, pruebas y terceros; relación con Archer e ISO 27001."),
    ],
}


_OLD = {t: s for _, t, s in LEGACY_COMPLIANCE["topics"]}


def _o(level: int, title: str) -> tuple:
    """Tema heredado del temario original (mismo título: al dividir, conserva su lección, preguntas y progreso)."""
    return (level, title, _OLD[title])


_ME = ("Soy manager tecnológico de Auditoría y Cumplimiento Normativo en un banco y gestiono NICE Actimize y Archer; "
       "conozco poco la herramienta y el negocio solo por encima; vengo de programar en COBOL.")
_CTX = ("Ejemplos prácticos en un banco español (supervisión de Banco de España, SEPBLAC, CNMV y BCE), desde el punto "
        "de vista de quien administra la herramienta y habla con negocio, auditoría y cumplimiento.")


def _seed(seed, title, emoji, goal, topics):
    return {"seed": seed, "title": title, "emoji": emoji, "goal": f"{goal} {_ME}", "context": _CTX,
            "levels": LEVELS, "topics": topics, "active": seed in DEFAULT_ACTIVE}


# Temarios de compliance activos de entrada: ninguno (decisión de Xavi, 14/12/2026); se activan desde Temarios.
DEFAULT_ACTIVE: set[str] = set()


ARCHER = _seed("archer", "Archer", "🗂️",
    "Entender el negocio de GRC que hay detrás de Archer (gobierno, riesgo y cumplimiento, auditoría, hallazgos, SOX, "
    "PCI-DSS, ISO 27001, DORA) y cómo funciona la herramienta por dentro.", [
    _o(1, "Qué es GRC (Gobierno, Riesgo y Cumplimiento)"),
    _o(1, "Las tres líneas de defensa"),
    _o(1, "Riesgo, control, prueba y hallazgo"),
    _o(1, "Panorama de Archer"),
    (1, "Normas y marcos que se gestionan en Archer",
     "Para qué sirven SOX, PCI-DSS, ISO 27001 y DORA explicado en sencillo, y qué tienen en común: riesgos, controles y evidencias."),
    _o(2, "Gestión de hallazgos y planes de acción"),
    _o(2, "SOX y el control interno sobre la información financiera"),
    _o(2, "PCI-DSS: proteger los datos de tarjetas"),
    _o(2, "ISO 27001: el sistema de gestión de seguridad"),
    (2, "Gestión de riesgos operacionales y matriz de riesgos y controles",
     "Identificación y evaluación de riesgos, matriz riesgo-control, KRI, eventos de pérdida y autoevaluaciones (RCSA)."),
    _o(3, "Modelo de datos de Archer"),
    _o(3, "Flujos de trabajo y notificaciones en Archer"),
    _o(3, "Archer para auditoría y hallazgos"),
    _o(3, "Archer para SOX, PCI-DSS e ISO 27001"),
    _o(3, "Integraciones y alimentación de datos"),
    (3, "Informes, paneles y permisos en Archer",
     "Búsquedas, informes estadísticos, iViews y paneles para la dirección; roles de acceso y permisos a nivel de registro."),
    _o(4, "DORA y resiliencia operativa digital"),
    (4, "Administrar Archer en producción",
     "Paquetes entre entornos, actualizaciones del fabricante, rendimiento, licencias y cómo auditar la propia plataforma GRC."),
    (4, "Indicadores y reporting GRC a la dirección",
     "Cuadros de mando de riesgos, hallazgos vencidos, estado de controles y cómo contar el riesgo al comité."),
])

ACTIMIZE = _seed("actimize", "Actimize", "🛡️",
    "Entender NICE Actimize como plataforma (datos, detección, alertas, casos, ajuste y gobierno de modelos) y el "
    "papel de quien la administra en el banco.", [
    _o(1, "Qué es el cumplimiento normativo en un banco"),
    _o(1, "Panorama de NICE Actimize"),
    (1, "Alertas, casos e investigaciones",
     "Qué es una alerta, cómo se agrupa en un caso, quién la revisa, cómo se cierra y por qué hay que dejar rastro de todo."),
    (1, "Los módulos de Actimize y a qué riesgo responde cada uno",
     "CDD y filtrado de listas, SAM (AML), fraude (IFM), fraude de empleados, abuso de mercado (SURVEIL-X) y fiscalidad."),
    _o(2, "Arquitectura de Actimize"),
    (2, "Datos de entrada y calidad del dato",
     "Fuentes del banco (clientes, cuentas, movimientos), cargas por lotes y en tiempo real, conciliaciones y controles de completitud."),
    (2, "Reglas, perfiles y modelos analíticos",
     "Detección por reglas y umbrales, perfiles de comportamiento, puntuaciones y modelos de aprendizaje automático."),
    (2, "ActOne: gestión de alertas y casos",
     "Colas de trabajo, prioridades, flujos de revisión, plazos, escalado y auditoría de las acciones del analista."),
    (3, "Entornos, despliegues y operación diaria",
     "Desarrollo, pruebas y producción, procesos nocturnos, monitorización de cargas y qué hacer cuando falla un proceso."),
    _o(3, "Ajuste de reglas y umbrales (tuning)"),
    _o(3, "Gestión del cambio y versiones de la herramienta"),
    _o(4, "Gobierno de modelos y validación"),
    _o(4, "Indicadores KPI y KRI de cumplimiento"),
    _o(4, "Auditar la propia herramienta"),
    _o(4, "Inteligencia artificial en cumplimiento"),
])

CDD = _seed("cdd", "CDD", "🪪",
    "Entender la debida diligencia de clientes (CDD/KYC) y la prevención del blanqueo de capitales y la financiación "
    "del terrorismo, y cómo lo cubre Actimize (CDD, filtrado de listas y SAM).", [
    _o(1, "Qué es el blanqueo de capitales y la financiación del terrorismo"),
    _o(1, "Quién vigila a los bancos en España y Europa"),
    _o(1, "Conoce a tu cliente (KYC) en pocas palabras"),
    (1, "El titular real",
     "Quién está detrás de una sociedad, el umbral del 25 %, cadenas de control, registros de titularidad real y casos difíciles."),
    _o(2, "Debida diligencia: simplificada, normal y reforzada"),
    _o(2, "PEP, listas de sanciones y filtrado"),
    _o(2, "Monitorización de transacciones AML"),
    _o(2, "Del aviso a la comunicación por indicio"),
    (2, "Evaluación del riesgo de cliente (scoring)",
     "Factores de riesgo, ponderaciones, niveles bajo/medio/alto, revisión periódica y eventos que obligan a revisar."),
    _o(3, "Actimize CDD y filtrado de listas"),
    _o(3, "Actimize SAM: monitorización AML"),
    (3, "Investigar una alerta AML paso a paso",
     "Qué mira el analista, fuentes de información, narrativa del caso, decisión, documentación y control de calidad."),
    _o(4, "Nueva normativa europea AML (paquete AMLA)"),
    (4, "Autoevaluación de riesgos AML del banco",
     "El análisis de riesgos de la entidad, el informe del experto externo, las inspecciones del SEPBLAC y sus recomendaciones."),
])

MARKET_ABUSE = _seed("market-abuse", "Market Abuse", "📊",
    "Entender el abuso de mercado (información privilegiada y manipulación), el Reglamento MAR y la vigilancia de "
    "órdenes y operaciones con Actimize.", [
    _o(1, "Qué es el abuso de mercado"),
    (1, "Cómo funcionan los mercados y las órdenes",
     "Bolsa, mercados organizados y OTC, tipos de órdenes, libro de órdenes y quién interviene en una operación."),
    (1, "Información privilegiada",
     "Qué la hace privilegiada, quién la tiene, ejemplos y por qué está prohibido usarla o comunicarla."),
    _o(2, "Abuso de mercado: MAR y comunicación de operaciones sospechosas"),
    (2, "Tipologías de manipulación de mercado",
     "Spoofing y layering, wash trades, marking the close, pump and dump, ramping; cómo se ve cada uno en los datos."),
    (2, "Listas de iniciados y operaciones de directivos",
     "Insider lists, áreas separadas, operaciones de personas con responsabilidades de dirección y periodos cerrados."),
    (2, "MiFID II y MiFIR en lo que toca a la vigilancia",
     "Grabación de comunicaciones, reporte de operaciones a la CNMV, mejor ejecución y conservación de registros."),
    _o(3, "Actimize para abuso de mercado"),
    (3, "Vigilancia de comunicaciones",
     "Correo, chat y voz: léxicos, modelos de lenguaje, falsos positivos y relación entre comunicación y operación."),
    (3, "Investigar una alerta de abuso de mercado",
     "Reconstrucción de la operativa, noticias y eventos de precio, perfil del cliente o empleado y decisión de comunicar un STOR."),
    (4, "Calibrar escenarios de vigilancia de mercado",
     "Umbrales por instrumento y liquidez, datos de mercado de referencia y cómo justificar la cobertura ante la CNMV."),
    (4, "Abuso de mercado en criptoactivos y nuevas tendencias",
     "MiCA, manipulación en mercados de criptoactivos y lo que piden ESMA y la CNMV."),
])

FRAUD_PREVENTION = _seed("prevencion-fraude", "Prevención de Fraude", "🔐",
    "Entender la prevención del fraude externo en pagos, tarjetas y banca digital, y cómo detecta Actimize el fraude "
    "en tiempo real.", [
    _o(1, "Qué es el fraude y sus tipos en banca"),
    (1, "Ingeniería social: phishing, smishing y vishing",
     "Cómo engañan al cliente, suplantación del banco, fraude del CEO y por qué el eslabón débil suele ser la persona."),
    (1, "Prevenir, detectar y responder",
     "Controles preventivos y detectivos, bloqueo, contacto con el cliente, recobro y denuncia."),
    _o(2, "Prevención del fraude en pagos y banca digital"),
    (2, "Fraude con tarjetas",
     "Clonación, compras sin tarjeta presente, 3-D Secure, contracargos y el papel de las marcas Visa y Mastercard."),
    (2, "Transferencias inmediatas y fraude APP",
     "Bizum y transferencias inmediatas, pagos autorizados por engaño, verificación del beneficiario y quién asume la pérdida."),
    (2, "Apropiación de cuentas y suplantación de identidad",
     "Account takeover, SIM swapping, alta de cuentas con identidades falsas y mulas de dinero."),
    _o(3, "Actimize para fraude: detección en tiempo real"),
    (3, "Huella del dispositivo y biometría de comportamiento",
     "Datos del dispositivo y la sesión, geolocalización, comportamiento al teclear y cómo alimentan el modelo de riesgo."),
    (3, "Reglas y modelos de fraude: tasa de detección frente a fricción",
     "Falsos positivos, impacto en la experiencia del cliente, desafíos SCA y medición de la eficacia."),
    (4, "PSD3, el Reglamento de servicios de pago y el reparto de responsabilidad",
     "Qué cambia para los bancos en reembolsos, suplantación y compartición de información de fraude."),
    (4, "Fraude organizado y compartición de información entre bancos",
     "Redes de mulas, consorcios de datos, cooperación con las fuerzas de seguridad y relación con AML."),
])

INTERNAL_FRAUD = _seed("fraude-interno", "Fraude Interno", "🕵️",
    "Entender el fraude interno (empleados y conflictos de interés), cómo se previene y se investiga, y cómo lo "
    "detecta Actimize.", [
    (1, "Qué es el fraude interno",
     "Fraude cometido por empleados o con su ayuda, ejemplos reales en banca y por qué es tan dañino para la entidad."),
    (1, "El triángulo del fraude",
     "Presión, oportunidad y racionalización: por qué alguien de dentro comete fraude y qué parte puede controlar el banco."),
    (1, "Código ético, conflictos de interés y canal de denuncias",
     "Normas de conducta, regalos e incentivos, operaciones personales y la Ley 2/2023 de protección del informante."),
    _o(2, "Fraude interno: empleados y conflictos"),
    (2, "Segregación de funciones y control de accesos",
     "Incompatibilidades, privilegios, revisiones periódicas de accesos y accesos de emergencia."),
    (2, "Escenarios típicos de fraude de empleados",
     "Movimientos en cuentas de clientes sin actividad, cambios de datos, desvío de fondos, consultas indebidas y venta de datos."),
    (3, "Actimize para fraude de empleados",
     "Fuentes de datos (accesos, operaciones, RR. HH.), escenarios, perfiles del empleado y tratamiento de alertas."),
    (3, "Investigar a un empleado respetando sus derechos",
     "Protección de datos, proporcionalidad, cadena de custodia de evidencias, papel de RR. HH., Legal y representación sindical."),
    (4, "Fraude interno y ciberseguridad: la amenaza interna",
     "Insider threat, fuga de datos, DLP, actividad privilegiada y coordinación con Seguridad de la Información."),
    (4, "Indicadores y reporte del riesgo de fraude interno",
     "Eventos de pérdida, KRI, informes a la dirección y al comité de auditoría y lecciones aprendidas."),
])

FATCA_CRS = _seed("fatca-crs", "FATCA/CRS", "🌍",
    "Entender FATCA y CRS (intercambio automático de información fiscal) de principio a fin y cómo se apoya en Actimize.", [
    _o(1, "Qué son FATCA y CRS"),
    (1, "Residencia fiscal y nacionalidad",
     "Qué es la residencia fiscal, por qué no es lo mismo que la nacionalidad y el caso especial de los ciudadanos de EE. UU."),
    (1, "Qué es una institución financiera declarante",
     "Por qué el banco tiene obligaciones, el GIIN y el papel de la Agencia Tributaria y el IRS."),
    _o(2, "FATCA y CRS en la práctica"),
    (2, "Autocertificaciones y formularios W-8 y W-9",
     "Qué pide el banco al cliente, validez, razonabilidad y qué pasa si el cliente no la entrega."),
    (2, "Clasificación de entidades",
     "Entidades financieras y no financieras, activas y pasivas, personas que ejercen el control y casos frecuentes."),
    (2, "Cuentas preexistentes y nuevas: procedimientos de diligencia",
     "Búsqueda de indicios en ficheros, umbrales, revisión reforzada de cuentas de alto valor y cambios de circunstancias."),
    _o(3, "Actimize y el reporte FATCA/CRS"),
    (3, "Los modelos 290 y 289 y el calendario de reporte",
     "Qué datos se informan, formato, plazos, correcciones y respuestas de la Agencia Tributaria."),
    (4, "Calidad del dato y controles del reporte fiscal",
     "Conciliaciones, TIN que faltan, errores frecuentes, revisiones de la AEAT y sanciones."),
    (4, "Novedades: DAC7, DAC8 y la revisión de CRS",
     "Nuevas obligaciones de información sobre plataformas y criptoactivos y cambios en el estándar de la OCDE."),
])

COMPLIANCE_SEEDS = [ARCHER, ACTIMIZE, CDD, MARKET_ABUSE, FRAUD_PREVENTION, INTERNAL_FRAUD, FATCA_CRS]

INVESTING = {
    "seed": "economia-inversiones",
    "title": "Economía e inversiones desde cero",
    "emoji": "📈",
    "goal": ("Aprender economía e inversiones desde cero absoluto, con la idea de pasar en el futuro a trabajar en el "
             "sector de inversiones. Trabajo en banca (tecnología de Auditoría y Cumplimiento)."),
    "context": ("Ejemplos con números sencillos, en euros y con el mercado español y europeo cuando sea posible; "
                "si hay un caso del día a día bancario, mejor."),
    "levels": LEVELS,
    "topics": [
        # ---------------- Nivel 1 · Fundamentos
        (1, "Qué es la economía y por qué importa",
         "Escasez, oferta y demanda, precios; microeconomía frente a macroeconomía."),
        (1, "El dinero y la inflación",
         "Qué es el dinero, cómo se mide la inflación (IPC) y por qué el dinero parado pierde valor."),
        (1, "Interés simple e interés compuesto",
         "Cálculo de ambos con ejemplos, la regla del 72 y por qué el tiempo es el gran aliado."),
        (1, "PIB, empleo y ciclo económico",
         "Qué mide el PIB, expansión y recesión, paro y cómo se relacionan con las inversiones."),
        (1, "Bancos centrales y tipos de interés",
         "Qué hace el BCE, cómo mueve los tipos y cómo afecta a hipotecas, depósitos y bolsa."),
        (1, "Ahorrar frente a invertir",
         "Fondo de emergencia, horizonte temporal y por qué no todo el ahorro debe invertirse."),
        (1, "Rentabilidad y riesgo",
         "Relación entre ambos, volatilidad explicada sin fórmulas y rentabilidad real frente a nominal."),
        (1, "Diversificación",
         "No poner todos los huevos en la misma cesta: por activos, sectores, países y tiempo."),
        (1, "Productos bancarios básicos",
         "Cuenta, depósito a plazo, letras del Tesoro y fondo garantizado de depósitos (FGD)."),
        (1, "Los grandes tipos de activos",
         "Liquidez, renta fija, renta variable, inmuebles y materias primas: qué es cada uno."),
        # ---------------- Nivel 2 · Intermedio
        (2, "Renta fija: bonos y letras",
         "Cupón, nominal, vencimiento, TIR, precio frente a tipos y riesgo de crédito (rating)."),
        (2, "Renta variable: acciones y dividendos",
         "Qué es ser accionista, capitalización, dividendos, ampliaciones y cómo se forma el precio."),
        (2, "Índices bursátiles",
         "IBEX 35, Euro Stoxx 50, S&P 500, MSCI World: cómo se construyen y para qué sirven."),
        (2, "Fondos de inversión",
         "Cómo funcionan, valor liquidativo, tipos de fondos, traspasos sin impuestos y la CNMV."),
        (2, "ETF y gestión pasiva",
         "Fondos indexados y ETF, réplica física y sintética, gestión activa frente a pasiva."),
        (2, "Comisiones y costes",
         "TER, comisiones de custodia y de compraventa, y su efecto compuesto a largo plazo."),
        (2, "Fiscalidad básica de la inversión en España",
         "Base del ahorro del IRPF, tramos, plusvalías, dividendos, compensación de pérdidas y planes de pensiones."),
        (2, "Perfil inversor y MiFID II",
         "Test de idoneidad y conveniencia, productos complejos y protección del inversor minorista."),
        (2, "Divisas y materias primas",
         "Tipo de cambio, riesgo divisa, oro y petróleo como activos y cómo se invierte en ellos."),
        (2, "Psicología del inversor",
         "Sesgos (aversión a pérdidas, efecto rebaño, exceso de confianza) y por qué cuesta mantener el plan."),
        # ---------------- Nivel 3 · Avanzado
        (3, "Leer los estados financieros",
         "Balance, cuenta de resultados y estado de flujos de efectivo con una empresa de ejemplo."),
        (3, "Ratios fundamentales",
         "PER, BPA, ROE, margen, deuda neta/EBITDA, EV/EBITDA y rentabilidad por dividendo."),
        (3, "Valorar una empresa",
         "Descuento de flujos de caja (DCF), múltiplos comparables y margen de seguridad."),
        (3, "Análisis técnico: lo básico",
         "Tendencias, soportes y resistencias, medias móviles y sus límites."),
        (3, "Construir una cartera",
         "Asignación de activos, perfiles conservador/moderado/dinámico, rebalanceo y aportaciones periódicas."),
        (3, "Teoría moderna de carteras",
         "Frontera eficiente, correlación, ratio de Sharpe y beta, explicados con ejemplos."),
        (3, "Estilos de inversión",
         "Value, growth, dividendos, calidad, momentum y factores."),
        (3, "Derivados: futuros y opciones",
         "Qué son, para qué se usan (cobertura y especulación), apalancamiento y riesgos."),
        (3, "Macro y mercados",
         "Cómo leer un dato de inflación o empleo, curva de tipos y reacción de los mercados."),
        (3, "Riesgos de mercado y su medición",
         "Volatilidad, caída máxima, VaR y pruebas de estrés."),
        # ---------------- Nivel 4 · Especializado (sector)
        (4, "Mapa del sector de inversiones",
         "Gestoras, banca privada, banca de inversión, brokers, private equity, hedge funds y family offices."),
        (4, "Gestión de activos por dentro",
         "Front, middle y back office, el comité de inversiones, benchmark y tracking error."),
        (4, "Banca de inversión y mercados de capitales",
         "Salidas a bolsa, emisiones de deuda, fusiones y adquisiciones, sales & trading."),
        (4, "Private equity y capital riesgo",
         "Cómo funcionan los fondos, TIR y múltiplo, apalancamiento en compras (LBO)."),
        (4, "Inversión sostenible (ESG)",
         "Criterios ESG, Reglamento SFDR (artículos 6, 8 y 9) y riesgo de greenwashing."),
        (4, "Regulación del sector: UCITS, MiFID II y abuso de mercado",
         "Marco regulatorio de fondos y servicios de inversión y su relación con Cumplimiento."),
        (4, "Riesgos y cumplimiento en una gestora",
         "Control de riesgos, límites, conflictos de interés, best execution y vigilancia de operaciones."),
        (4, "Certificaciones y salidas profesionales",
         "EFA, EFP, CFA, CAIA y FRM; qué piden y cómo encaja un perfil de tecnología y cumplimiento."),
        (4, "Tecnología en el sector de inversiones",
         "Sistemas de gestión de carteras, datos de mercado, robo-advisors e IA aplicada a la inversión."),
    ],
}

SEEDS = [*COMPLIANCE_SEEDS, INVESTING]
