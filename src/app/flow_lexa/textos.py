"""Textos visibles de Lexa. Español rioplatense (vos). Cambiá acá, no en la UI.

Sin jerga interna: nada de nombres de archivos, variables ni formatos técnicos.
"""
import os

APP = "Lexa Agent"
VENTANA = "Lexa"
VENT_CERRAR = "Cerrar"
VENT_MINIMIZAR = "Minimizar"
VENT_AGRANDAR = "Agrandar"
VENT_RESTAURAR = "Restaurar tamaño"

# Palabras que no deben aparecer en los textos que ve el usuario.
JERGA_PROHIBIDA = (
    "DICTADO_ESC",
    "DICTADO_MANOS_LIBRES",
    "DICTADO_MAX_SEGUNDOS",
    "DICTADO_IDIOMA",
    "voz_gasto",
    "config.txt",
    "RRULE",
    "snapshot",
    "client_id",
    "client_secret",
    "AAAA-MM-DD",
    "PAPELERA_DIAS",
    "word_overrides",
    "FLOW_LEXA",
    "whisper-large",
    "gtk-enable-animations",
)

# Tildes que tienen que estar bien en el copy.
TILDES_OK = (
    "día",
    "días",
    "búsquedas",
    "configuración",
    "también",
    "después",
    "más",
    "fácil",
    "aquí",
    "así",
    "está",
    "están",
    "próximas",
    "próximos",
)

NAV = (
    ("inicio", "Inicio", "go-home-symbolic"),
    ("lexa", "Lexa", "audio-input-microphone-symbolic"),
    ("agenda", "Agenda", "x-office-calendar-symbolic"),
    ("grabaciones", "Conversaciones", "lexa-grabaciones-symbolic"),
    ("dictado", "Dictado", "document-open-recent-symbolic"),
)
NAV_PIE = (
    ("ajustes", "Ajustes", "emblem-system-symbolic"),
)

TITULO_PAGINA = {
    "inicio": "Inicio",
    "agenda": "Agenda",
    "grabaciones": "Conversaciones",
    "dictado": "Dictado",
    "lexa": "Lexa",
    "ajustes": "Ajustes",
    # Claves viejas (CLI / voz / títulos de pestaña) → misma sección
    "llamadas": "Conversaciones",
    "notas": "Notas de voz",
    "tareas": "Tareas",
    "calendario": "Calendario",
    "historial": "Historial",
    "gastos": "Uso y gasto",
    "diccionario": "Diccionario",
    "snippets": "Atajos de texto",
    "estilos": "Estilos",
    "papelera": "Papelera",
    "general": "General",
    "lexa_voz": "Voz de Lexa",
    "claves": "Conexiones",
    "atajos": "Atajos",
    "uso": "Uso y gasto",
    "privacidad": "Privacidad",
    "sistema": "Avanzado",
}

USO_GASTO_NAV = "Uso y gasto"
NAV_MENU = "Menú"
USO_GASTO_HOY = "Hoy {usd}"
USO_GASTO_MES = "Mes {usd}"
KPI_GASTO_HOY = "Gasto de hoy"
PISTA_TAREAS_VOZ = (
    "y decí: tareas: comprar leche, llamar al contador…"
)
TECLA_F12 = "F12"
TEMA_CLARO = "Claro"
TEMA_OSCURO = "Oscuro"
TEMA_SISTEMA = "Sistema"
TRANSPARENTE = 'Fondo transparente'
TRANSPARENTE_DET = 'Se ve tu fondo de pantalla detrás.'
MODO_SILENCIO = "No molestar"
MODO_SILENCIO_DET = "Sin sonido de recordatorios ni avisos hablados."
ATAJO_CAMBIAR = "Cambiar"
ATAJO_CAPTURANDO = "Apretá la nueva combinación…"
GRABACIONES_SUB = ""
LLAMADAS_SUB = GRABACIONES_SUB  # alias legacy
LLAMADAS_ESTADO_IDLE = "Grabar"
LLAMADAS_ESTADO_ON = "{tiempo}"
LLAMADAS_NIVEL = "Nivel de audio"
LLAMADAS_LISTA = "Grabaciones"
GRABAR_TIT = "Grabar conversación"
GRABAR_SUB = "Tocá Grabar cuando empiece. Al terminar te doy el resumen y las tareas."
GRABACIONES_VACIO = "Todavía no hay grabaciones. Tocá Grabar arriba."
LLAMADAS_VACIO = GRABACIONES_VACIO
GRABACION_LISTA = "Grabación lista"
NOTAS_SUB = ""

# --- Privacidad (Dictado, primer arranque, Ajustes) ---
PRIVACIDAD = (
    "El audio del dictado y de la charla con Lexa se transcribe en Groq si cargaste su clave. "
    "Lexa manda texto a la IA que elijas (por ejemplo Gemini o Claude). "
    "La pantalla, los mails y las transcripciones de llamadas solo salen cuando los pedís. "
    "Una vez por día Lexa pregunta a GitHub si hay versión nueva (se apaga en Ajustes › General)."
)

# --- Menú / pestañas ---
AGENDA_SUB = ""
DICTADO_SUB = ""
PESTANA_ATAJOS = "Atajos de texto"
BUSCAR_PALETA = "Ir a…, acciones o buscar"
BUSCAR_VACIO = "Escribí para ir a una sección, buscar o correr una acción. Esc cierra."
BUSCAR_NADA = "Nada con esa búsqueda."
ACCION_NUEVA_TAREA = "Nueva tarea"
ACCION_GRABAR = "Grabar"
ACCION_DETENER = "Detener grabación"
ACCION_CAPTURA = "Captura rápida al Inbox"
ACCION_IR = "Ir a {nombre}"

# --- Estado del sistema ---
ESTADO_SIST = "Estado del sistema"
ESTADO_SIST_DET = "Micrófono, dictado, claves y servicios. Nunca muestra el valor de una clave."
INST_DICTADO = 'Instalar el dictado'
INST_DICTADO_DET = 'Lexa usa un programa gratis, hyprwhspr, para escribir lo que decís.\n\nSe abre una ventana que lo instala. Si pide la contraseña de tu compu, escribila ahí (no se ve mientras la escribís) y apretá Enter. Al terminar, Lexa sigue sola.'
INST_DICTADO_SOLO = 'Lexa usa un programa gratis, hyprwhspr, para escribir lo que decís.\n\nTe va a pedir la contraseña de tu compu y lo instala sola: baja cerca de 1 GB y tarda entre 5 y 20 minutos. Podés seguir usando la compu.'
INST_DICTADO_WEB = 'Lexa usa un programa gratis, hyprwhspr, para escribir lo que decís. En tu sistema se instala desde su página: seguí los pasos de ahí y después volvé a Lexa.'
INST_DICTADO_FIN = 'Terminar de preparar el dictado'
INST_DICTADO_FIN_DET = 'El programa del dictado ya está, falta prepararlo.\n\nSe abre una ventana con algunas preguntas. Si no sabés qué elegir, apretá Enter para dejar lo que propone.'
INST_ESCRIBIR = 'Dejar que Lexa escriba por vos'
INST_ESCRIBIR_DET = 'Falta un programa gratis, ydotool, que Lexa usa para pegar texto y apretar teclas.\n\nSe abre una ventana que lo instala. Escribí ahí la contraseña de tu compu (no se ve mientras la escribís) y apretá Enter. Al terminar, Lexa sigue sola.'
INST_PERMISO = 'Dar permiso para usar el teclado'
INST_PERMISO_DET = 'Para escribir por vos, Lexa necesita permiso para apretar teclas. No le deja leer lo que escribís. Los otros programas que abras también van a poder apretar teclas.\n\nSe abre una ventana que te pide la contraseña de tu compu (no se ve mientras la escribís). Al terminar, Lexa sigue sola.'
INST_PERMISO_BOTON = 'Dar permiso'
INST_VOZ = 'Instalar la voz de Lexa'
INST_VOZ_DET = 'Falta el programa gratis que le da voz a Lexa. Funciona en tu compu, sin internet.\n\nSe abre una ventana que baja lo necesario. Puede tardar unos minutos.'
INST_LEXA_VOZ = 'Instalar Lexa por voz'
INST_LEXA_VOZ_DET = 'Falta la parte que escucha tus órdenes.\n\nSe abre una ventana que la instala. Puede pedirte la contraseña de tu compu.'
INST_LEXA_VOZ_WEB = 'Falta la parte que escucha tus órdenes. Se instala desde la página de Lexa.'
INST_QUE_HACE = 'Ver qué se va a ejecutar'
INST_BOTON = 'Instalar'
INST_AHORA_NO = 'Ahora no'
INST_SEGUI = 'Seguí en la ventana que se abrió.'
INST_REENTRAR = 'Listo. Cerrá la sesión de la compu y volvé a entrar para que valga.'
INST_NO_TERMINO = 'No se terminó de instalar. Podés probar de nuevo.'
INST_SIN_VENTANA = 'No pude abrir la ventana. Te copié el comando: abrí la Terminal, pegalo y apretá Enter.'
INST_VENTANA = 'Lexa está instalando lo que falta. Si pide la contraseña, escribila (no se ve) y apretá Enter.'
INST_VENTANA_OK = 'Listo. Apretá Enter para cerrar esta ventana y volvé a Lexa.'
INST_VENTANA_MAL = 'Algo no salió bien. Apretá Enter para cerrar y probá de nuevo desde Lexa.'
ATAJO_MANUAL_TIT = 'Poner la tecla de Lexa'
ATAJO_MANUAL_PASOS = 'Lexa no puede ponerla sola en tu escritorio, pero son tres pasos:\n\n1. Abrí la configuración de tu compu y buscá Teclado › Atajos.\n2. Agregá un atajo nuevo con la tecla F12.\n3. Donde pide el comando, pegá: voz --f12'
ATAJO_MANUAL_COPIAR = 'Copiar el comando'
ATAJO_MANUAL_COPIADO = 'Copiado. Pegalo en el atajo nuevo.'
COMO_ARREGLAR = "Cómo arreglarlo"
CARGAR_CLAVE = 'Conectar'

# --- Claves API (Ajustes) ---
CLAVES_ANTHROPIC = "Anthropic (Claude)"
CLAVES_GROQ = 'Dictado por voz (Groq)'
CLAVES_GCAL = "Google Calendar"
CLAVES_GCAL_SI = "Conectado"
CLAVES_GCAL_NO = "No conectado"
CLAVES_ANTHROPIC_DESBLOQUEA = "Órdenes con F12, charla y resúmenes. La búsqueda web y el gasto en dólares funcionan solo con Claude."
CLAVES_GROQ_DESBLOQUEA = "Pasa tu voz a texto: dictado y transcripción de grabaciones. Tiene un plan gratis para empezar."
CLAVES_GCAL_DESBLOQUEA = "Agenda con tu calendario"
CLAVES_AYUDA = "Las claves se guardan solo en esta compu y nunca se muestran completas."
CLAVES_CIFRADAS = "Las claves se guardan cifradas en el llavero del sistema, solo en esta compu, y nunca se muestran completas."
CLAVES_SIN_LLAVERO = ("Tu sistema no tiene llavero (gnome-keyring o KWallet): las claves se guardan SIN cifrar, "
                      "solo legibles por tu usuario. Instalá gnome-keyring y volvé a abrir Lexa para cifrarlas.")
CLAVES_SIN_LLAVERO_AVISO = "Claves sin cifrar: tu sistema no tiene llavero. Lexa sigue andando igual (más en Ajustes › Conexiones)."
CLAVES_MIGRADAS = "Listo: tus claves ahora están cifradas en el llavero del sistema."
CLAVES_SIN_CLAVE = "Sin claves la app funciona igual: agenda y tareas quedan locales."
TECLA_LEXA_NOTA = "La tecla de Lexa se aplica en Hyprland."
CLAVES_CAMPO_ANTHROPIC = "Clave de Anthropic"
CLAVES_CAMPO_GROQ = 'Pegá la clave de Groq acá'
CLAVES_XAI = 'Voz natural (xAI, opcional)'
CLAVES_CAMPO_XAI = 'Pegá la clave de xAI acá'
ARRANQUE_XAI_DET = "Opcional: con clave de xAI, Lexa habla con una voz natural (Eve). Sin clave habla la voz local, robótica pero sin internet. Podés ponerla después en Ajustes › Conexiones."
CLAVES_XAI_DESBLOQUEA = "La voz de Lexa suena con Eve de xAI. Sin clave o sin activar, habla la voz local (robótica, sin internet). El texto que se lee viaja a xAI."
CLAVES_XAI_SWITCH = "Hablar con la voz premium"
CLAVE_XAI_CORTA = 'La clave de xAI es muy corta'
IA_TIT = 'La inteligencia de Lexa'
IA_SIN_CLAVE = "Sin clave de IA, Lexa solo entiende comandos simples; la charla, los resúmenes y las órdenes más libres necesitan una."
IA_CAMPO_CLAVE = 'Pegá la clave acá'
IA_CAMPO_CLAVE_OPC = 'Clave (opcional)'
IA_PROVEEDORES = ("Gemini", "Claude", "ChatGPT", "OpenRouter", "Ollama (local, sin clave)", "Otro compatible con OpenAI")  # mismo orden que claves.PROVEEDORES_IA
IA_ELEGIR = 'Elegí una IA…'
IA_ETIQ_GEMINI = "Gemini · Sugerido (nivel gratis)"
IA_ETIQ_CLAUDE = "Claude · simple, muy buena calidad"
IA_SUGERENCIA = '¿No sabés cuál? Elegí Gemini: es de Google, lo más fácil y tiene nivel gratis. Al elegirla aparece un «?» con los pasos.'
IA_NO_CONFIGURADA = 'Falta conectar una IA. Hacelo en Ajustes › Conexiones: Gemini, de Google, es gratis para empezar.'
IA_CONSEGUIR_CLAVE = "Conseguir la clave de {nombre}"
IA_DETECTADO = "Detectado: {nombre}"
IA_URL = "Dirección (URL)"
IA_AVANZADO = "Avanzado"
IA_MODELO = "Modelo (opcional)"
IA_CONFIGURADO = '{nombre} conectado ({mascara})'
IA_CONFIGURADO_SIN = '{nombre} conectado'
IA_ELEGI_PROVEEDOR = 'Primero elegí una IA de la lista.'
CLAVE_IA_CORTA = "La clave es demasiado corta."
IA_FALTA_URL = "Falta la dirección (URL) del servicio."
GCAL_DESCONECTAR = "Desconectar"
GCAL_DESCONECTAR_PREG = "¿Desconectar Google Calendar?"
GCAL_DESCONECTAR_DET = "Lexa deja de ver y crear eventos en tu calendario. Podés volver a conectarlo."
CLAVES_OK = "Funciona"
CLAVES_MALA = "Clave inválida"
CLAVES_SIN_RED = 'No pude conectarme. Revisá internet y probá de nuevo.'
CLAVES_GUARDADA = 'Conectado ({mascara})'
CLAVE_ABRIR_PAGINA = 'Abrir la página'
CLAVES_MALA_AYUDA = 'Esa clave no funciona. Copiala de nuevo, completa, y pegala otra vez. Si la página ya no la muestra entera, creá una nueva.'
IA_LOCAL_CERRADA = 'No encuentro la IA local. Abrila en esta compu y tocá Conectar.'
IA_GUARDADO_SIN_PROBAR = 'Guardado, pero no pude comprobar que funcione.'
CLAVE_PASOS_GEMINI = 'Una clave es como una contraseña que deja a Lexa usar Gemini. Tiene nivel gratis.\n\n1. Abrí la página y entrá con tu cuenta de Google.\n2. Tocá Create API key (Crear clave).\n3. Copiala, pegala en Lexa y tocá Conectar.'
CLAVE_PASOS_GROQ = 'Con esta clave Lexa pasa tu voz a texto. Tiene un plan gratis.\n\n1. Abrí la página y creá una cuenta.\n2. Creá una clave (API Key) y ponele de nombre Lexa.\n3. Copiala, pegala en Lexa y tocá Conectar.'
CLAVE_PASOS_CLAUDE = 'Se paga por uso, aparte de la suscripción a Claude.\n\n1. Abrí la página y entrá con tu cuenta.\n2. Cargá un poco de saldo: sin saldo no contesta.\n3. Tocá Create key (Crear clave) y ponele de nombre Lexa.\n4. Copiala en el momento: se muestra una sola vez.\n5. Pegala en Lexa y tocá Conectar.'
CLAVE_PASOS_OPENAI = 'Se paga por uso, aparte de la suscripción a ChatGPT.\n\n1. Abrí la página y entrá con tu cuenta. La primera vez te pide un número de celular.\n2. Cargá un poco de saldo: sin saldo no contesta.\n3. Creá una clave (API key) y ponele de nombre Lexa.\n4. Copiala, pegala en Lexa y tocá Conectar.'
CLAVE_PASOS_OPENROUTER = 'Una sola cuenta para usar muchas IA. Tiene un uso gratis chico por día; para más, se carga saldo.\n\n1. Abrí la página y creá una cuenta.\n2. Creá una clave y ponele de nombre Lexa.\n3. Copiala en el momento: se muestra una sola vez.\n4. Pegala en Lexa y tocá Conectar.'
CLAVE_PASOS_XAI = 'Es opcional: le da a Lexa una voz más natural. Es un servicio pago.\n\n1. Abrí la página, creá una cuenta y cargá saldo.\n2. Entrá en API Keys y creá una clave.\n3. Copiala, pegala en Lexa y tocá Conectar.'
CLAVES_FALTA = 'Copiá la clave de la página y tocá Pegar.'

# --- Primer arranque ---
ARRANQUE_TIT = "Primeros pasos"
ARRANQUE_PASO1 = "Micrófono"
ARRANQUE_PASO1_DET = "Lexa necesita el micrófono para el dictado y las llamadas."
ARRANQUE_PASO2 = "Claves"
ARRANQUE_PASO2_DET = (
    "Groq para el dictado y el proveedor de IA que elijas para Lexa. "
    "Podés cargarlas acá; nunca se muestran enteras."
)
ARRANQUE_PASO3 = "Probar F12 y Copilot"
ARRANQUE_PASO3_DET = (
    "Copilot = dictado. F12 = Lexa. Probá los dos cuando quieras; "
    "no hace falta hacerlo ahora."
)
ARRANQUE_SIGUIENTE = "Siguiente"
ARRANQUE_ATRAS = "Atrás"
ARRANQUE_LISTO = "Listo"
ARRANQUE_SALTEAR = "Saltear"
ARRANQUE_REABRIR = "Volver a ver la guía"
ARRANQUE_REABRIR_DET = "Repasá idioma, claves, calendario, Obsidian y micrófono."

# --- Primer arranque: guía de 6 pasos ---
ARRANQUE_SUB = "Ocho pasos cortos. Podés saltearlos y volver desde Ajustes. Lexa no trae claves: cada persona usa las suyas, guardadas solo en su compu."
ARRANQUE_PASO_DE = "{n} de {total}"
ARRANQUE_P_IDIOMA = "Idioma"
ARRANQUE_P_SISTEMA = "Tu sistema"
ARRANQUE_P_CLAVES = 'Conexiones'
ARRANQUE_P_GCAL = "Calendario (opcional)"
ARRANQUE_P_OBSIDIAN = "Obsidian (opcional)"
ARRANQUE_P_MIC = "Micrófono"
ARRANQUE_IDIOMA_DET = "Elegí el idioma de la app. Se aplica al terminar la guía."
ARRANQUE_IDIOMA_REINICIA = "La app se reinicia al terminar para aplicar el idioma."
ARRANQUE_SISTEMA_DET = "Esto es lo que encontramos en esta compu."
SISTEMA_HYPR_OK = "Tu escritorio es {escritorio}. Las teclas de Lexa y el dictado ya funcionan."
SISTEMA_HYPR_SIN_HW = 'Tu escritorio es {escritorio}: la tecla F12 ya funciona. Falta instalar el dictado; lo hacés en un paso de esta guía.'
SISTEMA_OTRO = 'Tu escritorio es {escritorio}: Lexa funciona. Las teclas y el dictado los revisás en Ajustes › Avanzado.'
SISTEMA_DESCONOCIDO = 'No reconocimos tu escritorio, pero Lexa funciona. Las teclas y el dictado los revisás en Ajustes › Avanzado.'
SISTEMA_MIC_SI = "Micrófono detectado."
SISTEMA_MIC_NO = "No encontramos un micrófono; podés seguir y revisarlo después."
ARRANQUE_CLAVES_DET = 'Lexa no trae claves: cada persona usa las suyas. Para empezar gratis alcanza con dos: Gemini (entiende y responde) y Groq (pasa tu voz a texto).'
CLAVES_CONSEGUIR = "Conseguir clave"
CLAVES_PROBANDO = "Probando…"
CLAVES_VALIDA = "Válida"
ARRANQUE_GCAL_DET = "Para ver tu agenda en Lexa. Lo más fácil es el link secreto de tu calendario. Podés hacerlo después."
ARRANQUE_OBSIDIAN_DET = "Obsidian es un programa para tomar notas. Si lo usás, elegí tu carpeta para que Lexa guarde ahí. Si no lo conocés, tocá Siguiente."
ARRANQUE_MIC_DET = "Lexa usa el micrófono para el dictado y las grabaciones."
ARRANQUE_RESUMEN_TIT = "Todo listo"
ARRANQUE_RESUMEN_DET = "Esto es lo que quedó configurado. Lo podés cambiar cuando quieras en Ajustes."
ARRANQUE_RES_SI = "Listo"
ARRANQUE_RES_NO = "Sin configurar"
ARRANQUE_EMPEZAR = "Empezar"

# --- Primer arranque: paso Dictado ---
ARRANQUE_P_DICTADO = "Dictado"
ARRANQUE_DICTADO_DET = "Una tecla para dictar ({dictar}) y otra para hablar con Lexa ({lexa})."
DICTADO_HW_OK = 'El dictado ya funciona.'
DICTADO_HW_FALTA = 'Falta instalar el dictado. Tocá Instalar y Lexa te guía.'
DICTADO_HW_APAGADO = 'El dictado está instalado pero apagado. Tocá Arreglar para encenderlo.'
DICTADO_PRUEBA_TIT = "Probalo (opcional)"
DICTADO_PRUEBA_DET = "Hacé clic en el campo, apretá {dictar} y decí algo: tu voz se escribe acá."
DICTADO_PRUEBA_PH = "Tu dictado aparece acá…"
DICTADO_PRUEBA_OK = "Funciona: el dictado escribió lo que dijiste."

# --- Dictado: pestañas movidas desde Ajustes ---
DICT_HUB_MOVIDO_TIT = "Diccionario, atajos de texto y estilos"
DICT_HUB_MOVIDO_DET = "Ahora están en Dictado, en sus propias pestañas."
DICT_HUB_IR = "Abrir en Dictado"

# --- Tareas ↔ calendario (detalle) ---
TAREAS_EN_CAL = "En el calendario"
TAREAS_EN_CAL_DET = (
    "Si tiene fecha, Lexa mantiene el evento al día. "
    "Al completar la tarea, el evento queda."
)


def titulo_ventana(pagina="inicio"):
    nom = TITULO_PAGINA.get(pagina) or "Inicio"
    if nom == VENTANA:
        return VENTANA
    return f"{VENTANA} · {nom}"


# --- Inicio / Hoy ---
HOY_AGENDA = "Agenda"
HOY_TAREAS = "Tareas"
HOY_INBOX = 'Notas nuevas'
HOY_VACIO_AGENDA = "Nada en tu agenda hoy"
HOY_VACIO_TAREAS = "No hay tareas para hoy"
TAREAS_AL_DIA = "Todo al día"
HOY_VACIO_INBOX = "No hay notas nuevas"
HOY_CONECTAR_CAL = "Conectar Google Calendar"
HOY_GASTO_AYER = "Ayer gastaste {usd} USD"
HOY_MAILS = "Mails"
HOY_MAILS_ERROR = "No pude leer los mails"
HOY_NOTICIAS = "Noticias"
MEMORIA_TIT = "Lo que Lexa recuerda de vos"
MEMORIA_DET = 'Cosas que le contás al charlar, para no preguntártelas de nuevo. Se guardan en tu compu.'
MEMORIA_VACIA = "Todavía no recuerda nada."
MEMORIA_BORRAR = "Borrar"
MEMORIA_BORRAR_TODO = "Borrar todo"
HOY_RESUMEN = "Resumen del día"
HOY_LEER = "Leer en voz alta"
HOY_NOTA = "Nota"
BTN_GRABAR = "Grabar"
BTN_GRABAR_CLASE = "Grabar clase"
BTN_DETENER = "Detener"
TIP_GRABAR = "Grabá el micrófono y el audio de la otra persona. Avisale que se graba."
KPI_DICTADO_HOY = "Dictado hoy"
KPI_ORDENES_HOY = "Órdenes Lexa hoy"
KPI_LLAMADAS_MES = "Llamadas del mes"
KPI_RACHA = "Racha"
KPI_PALABRAS = "Palabras"
KPI_VELOCIDAD = "Velocidad"
KPI_TIEMPO = 'Tiempo ahorrado (aprox.)'
UNIDAD_PALABRAS = "palabras"
UNIDAD_ORDENES = "órdenes"
UNIDAD_DIAS = "días"
UNIDAD_PPM = "ppm"
SEMANA = "Esta semana"
ULTIMOS_DICTADOS = "Últimos dictados"
VACIO_DICTADOS = "Todavía no hay dictados. Apretá {dictar}, hablá y van a aparecer acá."
PLANTILLA_TIP = "Plantilla del resumen de la nota"

# --- Grabaciones (lista + detalle) ---
NOTAS_BUSCAR = "Buscar por palabra o tema"
NOTAS_FILTRO_TODAS = "Todas"
NOTAS_FILTRO_CLASES = "Clases"
NOTAS_FILTRO_LLAMADAS = "Llamadas"
NOTAS_VACIO_LISTA = GRABACIONES_VACIO
NOTAS_VACIO_FILTRO = "Nada con ese filtro."
NOTAS_VACIO_DETALLE = "Elegí una grabación a la izquierda, o grabá una nueva arriba."
NOTAS_MIS = "Mis notas"
NOTAS_MIS_PLACEHOLDER = "Escribí durante o después de la llamada o clase…"
NOTAS_AGREGAR_ESCRITA = "Agregar nota escrita"
NOTAS_LEXA = "Resumen"
NOTAS_RESUMIR = "Resumir con Lexa"
NOTAS_RERESUMIR = "Volver a resumir"
NOTAS_VER_TRANS = "Ver transcripción"
NOTAS_TRANS_TIT = "Transcripción"
NOTAS_SIN_VOZ = "No se detectó voz"
NOTAS_SIN_VOZ_AYUDA = "El audio quedó guardado. Podés procesarlo de nuevo."
NOTAS_PROCESAR_NUEVO = "Procesar de nuevo"
NOTAS_SIN_TAREAS = "No salió ninguna tarea."
NOTAS_TIPO_CLASE = "Clase"
NOTAS_TIPO_LLAMADA = "Llamada"
NOTAS_MENU_COPIAR = "Copiar resumen"
NOTAS_MENU_EJECUTIVO = "Resumen ejecutivo"
NOTAS_MENU_PUNTOS = "Puntos clave"
NOTAS_MENU_MAIL = "Mail de seguimiento"
NOTAS_MENU_GUARDAR = "Guardar como…"
NOTAS_MENU_CEREBRO = 'Enviar a Obsidian'
NOTAS_MENU_ACTUALIZAR = "Actualizar nota"
NOTAS_MENU_QUITAR = 'Quitar de Obsidian'
NOTAS_MENU_BORRAR = "Borrar"
NOTAS_COPIAR_TRANS = "Copiar transcripción"

# --- Lexa ---
LEXA_SUB = ""
LEXA_ESTADO = "Estado"
LEXA_DICTADO = "Dictado: {dictado} · {mic}"
LEXA_CHARLA = "Modo charla"
LEXA_HABLAR = "Hablar con Lexa"
TECLA_DICTAR_TIT = "Tecla de dictado"
ARRANQUE_P_TECLAS = "Tus teclas"
ARRANQUE_TECLAS_DET = "Con estas teclas dictás y hablás con Lexa. SUPER es la tecla Windows. Para cambiar una, tocala y apretá la combinación nueva."
ARRANQUE_RES_GROQ = "Oído: pasa tu voz a texto"
TECLAS_DICTAR_TIT = "Dictar"
TECLAS_DICTAR_SUB = "Hablás y se escribe donde tengas el cursor"
TECLAS_LEXA_TIT = "Hablar con Lexa"
TECLAS_LEXA_SUB = "Pedile cosas, charlá, que abra apps por vos"
TECLAS_COMO_TIT = "Cómo se usan"
TECLAS_COMO = "Un toque empieza y otro toque termina. Si la mantenés apretada, graba mientras la sostenés. Doble toque: manos libres. Esc cancela."
TECLAS_CAMBIAR_DESPUES = "Las podés cambiar cuando quieras en Ajustes › Atajos."
TECLA_REPETIDA = "Esa tecla ya la usa otra acción. Elegí una distinta."
LEXA_BURBUJA = "Burbuja en pantalla"
ACC_HABLAR = "Hablar con Lexa"
ACC_GRABAR = "Grabar llamada"
ACC_TAREA = "Nueva tarea"
ACC_LEER_DIA = "Leer el día"
EVENTO_EN_CURSO = "En curso"
EVENTO_PROXIMO = "Próximo"
EVENTO_QUEDAN = "Quedan {t}"
EVENTO_FALTAN = "Empieza en {t}"
LEXA_CUANDO_HABLAS = "Cuándo le hablás"
LEXA_MAPA_CALOR = "Tus últimas 4 semanas"
LEXA_NO_ENTENDI = "Lo que Lexa no entendió"
LEXA_NO_ENTENDI_DET = "Las frases de este mes que no pudo resolver. Enseñale qué querías decir."
LEXA_ENSENAR = "Enseñarle"
LEXA_REPASO = "Lo que aprendió solo"
LEXA_REPASO_DET = "Cada noche repasa tus órdenes. Si algo no te sirve, deshacelo."
LEXA_REPASO_VACIO = "Todavía no aprendió nada nuevo."
LEXA_REPASO_DESHACER = "Deshacer"
LEXA_ENSENAR_TIT = "Enseñarle a Lexa"
KPI_ORDENES_MES = "Órdenes del mes"
KPI_RESUELTAS = "Resueltas"
KPI_LOCAL = "Local (0 USD)"
GASTO_CLAUDE = "Gasto de IA"
GASTO_HOY_TOPE = "{usd} USD hoy  ·  {n} llamadas"
GASTO_MES_PRESU = "{mes} USD este mes  ·  presupuesto {tope} USD"
ULTIMOS_14 = "Últimos 14 días"
BUSQUEDAS = "Búsquedas"
BUSQUEDAS_CUENTA = "{n} de {tope}  ·  aviso a las {aviso}"
BUSQUEDAS_TOPE = "Llegaste al tope de búsquedas de este mes."
BUSQUEDAS_AVISO = "Aviso: ya van {n} búsquedas (tope {tope})."
MODO_CHARLA = "Modo charla"
OLVIDAR = "Olvidar lo aprendido"
ABRIR_LOG = "Abrir el registro"
ULTIMAS_ORDENES = "Últimas órdenes"
LO_QUE_MAS = "Lo que más pedís"
ATAJOS_LEXA = "Atajos"
USO_GASTO_TIT = "Uso y gasto"
USO_GASTO_SUB = "Órdenes, búsquedas y gasto (IA + Groq)."

# --- Tareas / recordatorios ---
TAREAS_SUB = ""
FILTRO_HOY = "Hoy"
FILTRO_PROXIMAS = "Próximas"
FILTRO_PROYECTOS = "Proyectos"
FILTRO_HECHAS = "Hechas"
TAREAS_NUEVA = "Nueva"
TAREAS_PLACEHOLDER = "llamar a Ana mañana 4pm #casa p2"
TAREAS_TIP = "Apretá F12 y decí: tareas: comprar leche, llamar al contador…"
TAREAS_DECILE = "Decile a Lexa"
TAREAS_PISTA_F12 = "Apretá"
TAREAS_AVANZADO = "Más opciones"
TAREAS_RESPONSABLE = "Quién"
TAREAS_PRIORIDAD = "Prioridad"
TAREAS_FECHA = "Fecha"
TAREAS_HORA = "Hora"
TAREAS_NOTAS = "Notas"
TAREAS_PROYECTO = "Proyecto"
TAREAS_REPETIR = "Se repite"
TAREAS_RECORDAR = "Recordarme"
TAREAS_CALENDARIO = "En el calendario"
TAREAS_CALENDARIO_DETALLE = (
    "Si tiene fecha, Lexa crea o actualiza el evento. "
    "Con hora suena en el celular. Al completar la tarea, el evento queda."
)
TAREAS_VACIO = "No hay tareas acá. Decile a Lexa arriba: es más fácil así."
TAREAS_VACIO_PROY = "Todavía no hay proyectos."
TAREAS_CREADA = "Tarea creada"
TAREAS_BORRAR = "Borrar"
TAREAS_EDITAR = "Editar"
TAREAS_EDITAR_TIT = "Editar tarea"
TAREAS_EDITAR_TEXTO = "Tarea"
TAREAS_EDITAR_FECHA = "Fecha: 25/12/2026"
TAREAS_EDITAR_HORA = "Hora: 18:30"
TAREAS_EDITAR_VACIA = "Escribí la tarea"
TAREAS_EDITAR_MAL_FECHA = "Revisá la fecha o la hora"
TAREAS_EDITADA = "Tarea actualizada"
TAREAS_SELECCIONAR = "Seleccionar"
TAREAS_SEL_TODO = "Seleccionar todo"
TAREAS_SEL_NINGUNA = "Quitar todo"
TAREAS_SEL_CANCELAR = "Cancelar"
TAREAS_BUSCAR = "Buscar tareas…"
TAREAS_DETALLE = "Detalle"
TAREAS_SIN_SEL = "Elegí una tarea para ver el detalle."
TAREAS_COMPLETAR_ESTA = "Completar solo esta"
TAREAS_DETENER_SERIE = "Detener la serie"
TAREAS_SERIE_TIT = "Esta tarea se repite"
TAREAS_SERIE_BODY = "¿Completás solo esta y queda la próxima, o cortás la serie?"
TAREAS_VENCIDAS = "Vencidas"
TAREAS_SIN_FECHA = "Sin fecha"
TAREAS_VOLVER = "Todos los proyectos"
CHIP_SIN_FECHA = "sin fecha"
CHIP_SIN_HORA = "sin hora"
CHIP_SIN_QUIEN = "quién"
CHIP_SIN_PROY = "proyecto"
CHIP_SIN_REPITE = "no se repite"
CHIP_SIN_AVISO = "sin aviso"
CHIP_A_LA_HORA = "a la hora"
CHIP_MIN_ANTES = "{n} min antes"
CHIP_H_ANTES = "{n} h antes"
PRIO_NORMAL = "p2"
PRIO_ALTA = "p1"
PRIO_BAJA = "p3"
PRIO_P1 = "p1"
PRIO_P2 = "p2"
PRIO_P3 = "p3"
ATAJOS_TAREAS_TIT = "Atajos en Tareas"
ATAJOS_TAREAS_SUB = "Andan cuando no estás escribiendo en un campo."
REC_TITULO = "Recordatorios"
REC_PLACEHOLDER = "recordame en 30 minutos de llamar a Ana"
REC_VACIO = "Ninguno pendiente."
REC_LISTO = "Listo"
REC_POSPONER = "Posponer"
REC_CREADO = "Te aviso"
REC_FALTA = "Decime qué y cuándo. Por ejemplo: recordame en 30 minutos de llamar a Ana."
REC_EN_10 = "En 10 min"
REC_AVISO_TITULO = "Recordatorio"
HOY_AVISO_TITULO = "Hoy"

# --- Calendario ---
CAL_SUB_SIN = "Elegí cómo ver tu agenda. Después podés cambiar de camino."
CAL_NUEVO = "Nuevo"
CAL_PLACEHOLDER = "mañana a las 10 teléfono con el dentista"
CAL_PREVIEW = "Enter para interpretar. Se guarda cuando confirmás."
CAL_VACIO = "No hay eventos en esta vista."
CAL_SYNC = "Sincronizar"
CAL_ORDENAR = "Ordenar"
CAL_DESHACER = "Deshacer"
CAL_EDITAR = "Editar"
CAL_MOVER = "Mover"
CAL_BORRAR = "Borrar"
CAL_HOY = "Hoy"
CAL_SEMANA = "Semana"
CAL_TODO_EL_DIA = "Todo el día"
CAL_CREADO = "Evento creado"
CAL_EDITADO = "Evento editado"
CAL_MOVIDO = "Evento movido"
CAL_BORRADO = "Evento enviado a la papelera de Google"
CAL_AL_DIA = "Calendario al día"
CAL_SIN_HORA = "¿A qué hora?"
CAL_WIZ_CONECTAR = "Conectar"
CAL_WIZ_ID = 'Código de la app (en Google dice «ID de cliente»)'
CAL_WIZ_SECRETO = 'Contraseña de la app (en Google dice «Secreto de cliente»)'
CAL_WIZ_EDITAR_INTRO = 'Para que Lexa pueda crear, mover y borrar eventos, Google pide una app tuya. Se hace una sola vez y lleva unos 10 minutos.'
CAL_WIZ_E1 = 'Creá un proyecto. Nombre sugerido: Lexa.'
CAL_WIZ_E2 = 'Tocá Habilitar para activar Google Calendar en ese proyecto.'
CAL_WIZ_E3 = 'Completá los datos de la app: nombre Lexa, tu mail y tipo Externo.'
CAL_WIZ_E3B = 'Tocá Publicar app. Si queda en prueba, Google te desconecta cada 7 días.'
CAL_WIZ_E4 = 'Creá un cliente de tipo Aplicación de escritorio.'
CAL_ABRIR = 'Abrir'
CAL_AYUDA_TIP = 'Ayuda'
CAL_AYUDA_GCAL = 'Se hace una sola vez y es gratis. Usá la misma cuenta de Google en todos los pasos y fijate que arriba esté elegido tu proyecto.\n\n• «Google no verificó esta app»: es tu propia app. Tocá Configuración avanzada → Ir a Lexa.\n• «Acceso bloqueado»: falta publicar la app.\n• Se desconecta cada 7 días: la app quedó en prueba. Publicala y volvé a conectar.'
CAL_AYUDA_VENCIDO = 'Google cortó el permiso. Tocá Reconectar Google, elegí tu cuenta y aceptá.\n\n¿Te pasa cada 7 días? Tu app de Google quedó en prueba. Abrí Google Cloud, tocá Publicar app y después reconectá.'
CAL_AYUDA_PUBLICAR = 'Abrir Google Cloud'
CAL_PROBAR_OK = "Anduvo. Encontré {n} evento(s)."
CAL_PROBAR_VACIO = "Anduvo, pero no vi eventos. El enlace está bien: si el calendario está vacío, es normal."
CAL_PROBAR_MAL = "No pude leer esa dirección. Revisá que sea la secreta y que esté completa."
CAL_PROBAR_HOST = "Solo sirve un enlace de Google Calendar (o de un sitio que hayas permitido en Ajustes)."
CAL_URL_GCAL = "https://calendar.google.com/calendar/u/0/r/settings"
CAL_URL_PROYECTO = "https://console.cloud.google.com/projectcreate"
CAL_URL_API = "https://console.cloud.google.com/apis/library/calendar-json.googleapis.com"
CAL_URL_APP = "https://console.cloud.google.com/auth/overview"
CAL_URL_PUBLICAR = "https://console.cloud.google.com/auth/audience"
CAL_URL_CLIENTE = "https://console.cloud.google.com/auth/clients"
CAL_CREAR_EVENTO = "¿Crear este evento?"
CAL_BTN_CREAR = "Crear"
CAL_ESTADO_SIN = "Todavía no hay una agenda conectada."
CAL_ESTADO_ICAL = "Agenda en modo lectura (dirección secreta)."
CAL_ESTADO_ARCHIVO = 'Agenda desde un archivo de calendario (solo lectura).'
CAL_ESTADO_SIN_CUENTA = "Falta entrar con Google. Tocá Conectar."
CAL_ESTADO_OFFLINE = "Sin conexión: te muestro lo último que bajé · {cuenta}"
CAL_ESTADO_VENCIDO = "Venció la conexión con Google · {cuenta}"
CAL_ESTADO_SYNC = "{cuenta} · última sync {hora}"
CAL_ESTADO_OK = "{cuenta} · aún no sincronicé"
CAL_CLIENT_FALTA = 'Pegá el código y la contraseña de la app de Google en Calendario.'
CAL_LOGIN_MAL = 'Google no dio el permiso. Revisá el código de la app y que tu Gmail esté como usuario de prueba.'
CAL_PROPUESTAS = "Propuestas (solo se aplican las casillas)"
CAL_NADA_ORDENAR = "Nada para ordenar."
CAL_APLICAR = "Aplicar"
CAL_CANCELAR = "Cancelar"
CAL_ORDENAR_IA = "Ordenar con IA"
CAL_ORDENAR_IA_TIT = "¿Ordenar con IA?"
CAL_ORDENAR_IA_BODY = "Sale ~{costo:.4f} USD del presupuesto mensual. La IA solo ve títulos y horarios."
CAL_APLIQUE = "Apliqué {n} cambio(s)"
CAL_MOVER_TIT = "Mover evento"
CAL_MOVER_BODY = "Escribí el nuevo horario como hablás: mañana a las 11."
CAL_MOVER_CAMPO = "nuevo horario"
CAL_EDITAR_TIT = "Editar evento"
CAL_TITULO_CAMPO = "título"
CAL_LUGAR_CAMPO = "lugar"
CAL_BORRAR_TIT = "¿Borrar este evento?"
CAL_CONFIRMAR_SI = "Sí"
CAL_CONFIRMAR_NO = "No"

# --- Historial ---
HIST_SUB = ""
HIST_BUSCAR = "Buscar en dictados…"
HIST_RESUMIR = "Resumir"
HIST_HOY = "Los de hoy"
HIST_PEGAR = "Pegar texto"
HIST_VACIO_Q = "No hay dictados con esa búsqueda."
HIST_VACIO = "Todavía no hay dictados. Apretá {dictar}, hablá y van a aparecer acá."
HIST_COPIAR = "Copiar"
HIST_BORRAR = "Borrar"
HIST_MENU = "Más"

# --- Gastos ---
GASTOS_SUB = "Lo que gastó la IA (número real) y una estimación del dictado. El dictado hay que chequearlo en la consola de Groq."
GASTOS_PRESU = "Presupuesto del mes"
GASTOS_DE = "{usd} USD de {tope} USD"
GASTOS_TOPE = "tope"
GASTOS_AVISO80 = "aviso 80 %"
GASTOS_PROY = "Proyección a fin de mes: {proy} USD"
GASTOS_CLAUDE_TEXTO = "IA: texto"
GASTOS_CLAUDE_VISION = "IA: capturas y búsquedas"
GASTOS_GROQ = "Groq dictado (estimación)"
GASTOS_ESTIM = "Estimación · mirá la consola de Groq"
GASTOS_TOTAL = "Total  {usd} USD"
GASTOS_HOY = "Hoy"
GASTOS_MES = "Este mes"
GASTOS_30 = "Últimos 30 días"
GASTOS_DIA_TOPE = "tope {tope} USD/día"

# --- Diccionario / snippets / estilos ---
DICC_SUB = 'Enseñale palabras: lo que escribe mal y cómo va.'
DICC_MAL = "lo que entiende mal"
DICC_BIEN = "lo correcto"
SNIP_SUB = 'Decís una palabra corta y se escribe un texto largo.'
ESTILOS_SUB = 'Cómo escribe Lexa en cada app: más formal en el mail, más suelto en el chat.'
SNIP_USA = 'Usar estos atajos al dictar'
ESTILOS_USA = 'Usar estos estilos al dictar'
BTN_PROBAR = "Probar"
PROBAR_TIT = "Probar dictado"
PROBAR_DET = "Escribí una frase como si la dictaras. No graba. Los snippets se expanden acá."
PROBAR_CAMPO = "ej. pegá mi firma"
PROBAR_ESTILO = "Estilo: {estilo}"
PROBAR_SIN_CAMBIO = "Sin cambios: no hay un snippet que calce."

# --- Papelera ---
PAPELERA_SUB = "Lo borrado se queda {n} días. Después se va solo."
PAPELERA_VACIAR = "Vaciar"
PAPELERA_VACIAR_LARGO = "Vaciar papelera"
PAPELERA_RESTAURAR = "Restaurar"
PAPELERA_ELIMINAR = "Eliminar"
PAPELERA_ELIMINAR_SIEMPRE = "Eliminar para siempre"
PAPELERA_VACIA = "No hay nada en la papelera."
PAPELERA_VACIA_DET = (
    "La papelera está vacía. Lo que borres se queda acá unos días, por si te arrepentís."
)

# --- Ajustes ---
AJUSTES_SUB = ""
AJUSTES_CAT_GENERAL = "General"
AJUSTES_CAT_LEXA = 'Voz de Lexa'
AJUSTES_CAT_VOZ_ATAJOS = AJUSTES_CAT_LEXA
AJUSTES_CAT_DICTADO = 'Dictado'
AJUSTES_CAT_DICTADO_GRAB = AJUSTES_CAT_DICTADO
AJUSTES_CAT_NOTAS = 'Conversaciones'
AJUSTES_CAT_GRABACIONES = AJUSTES_CAT_NOTAS
AJUSTES_CAT_CAL = "Calendario"
AJUSTES_CAT_CLAVES = 'Conexiones'
AJUSTES_CAT_ATAJOS = 'Atajos'
AJUSTES_CAT_USO = "Uso y gasto"
AJUSTES_CAT_PRIV = "Privacidad"
BORRAR_DATOS = "Borrar mis datos"
BORRAR_DATOS_DET = (
    "Elimina llamadas, notas, tareas, papelera, ajustes y la sesión de Google Calendar. "
    "No toca el historial de dictado ni tu carpeta de Obsidian."
)
BORRAR_DATOS_TIT = "¿Borrar todos tus datos?"
BORRAR_DATOS_CUERPO = "Se eliminan {n} archivos ({tam}) de Lexa para siempre. No se puede deshacer."
BORRAR_DATOS_OK = "Datos borrados"
AJUSTES_CAT_SIST = 'Avanzado'
AJUSTES_CAT_PAPELERA = "Papelera"
MOVIMIENTO = "Movimiento"
REDUCIR = "Reducir movimiento"
REDUCIR_DET = "Sin animaciones en la app. También se respeta el ajuste del sistema."
DICTADO = "Dictado"
DICTADO_INTRO = "Estos tres ajustes se guardan con copia de seguridad. El resto no se toca."
ESC_CANCELA = 'Esc cancela'
ESC_CANCELA_DET = "Mientras grabás o transcribís, Esc no pega el texto."
MANOS_LIBRES = 'Dictar sin mantener apretado'
MANOS_LIBRES_DET = "Doble toque de Copilot para dictar sin mantener."
TOPE_GRAB = "Tope de grabación (segundos)"
TOPE_GRAB_DET = "0 = sin tope."
TOPE_GRAB_CAMPO = "segundos (0 = sin tope)"
GUARDAR_SEG = "Guardar"
LLAMADAS_LARGAS = "Llamadas largas"
LLAMADAS_MAX = "Duración máxima de la llamada (horas). 0 = sin tope. Por defecto 4."
LLAMADAS_MAX_CAMPO = "horas (0 = sin tope)"
LLAMADAS_AVISO = "Aviso en la píldora (horas). Por defecto 2: «Llevás 2 h grabando»."
LLAMADAS_AVISO_CAMPO = "horas de aviso"
GUARDAR_DUR = "Guardar"
CEREBRO = 'Obsidian'
CEREBRO_CONF = 'Confirmar antes de enviar a Obsidian'
CEREBRO_CONF_DET = "Muestra una vista previa (sin transcripción) y pide OK. Nunca escribe fuera de Inbox."
ATAJOS = "Atajos"
IDIOMA = "Idioma del dictado"
IDIOMA_DET = "Se lee de la configuración del dictado. No se edita desde aquí."
IDIOMA_AUTO = "automático (el que se habló)"
IDIOMA_ES = "español"
IDIOMA_EN = "inglés"
CLAUDE = "Claude (Anthropic)"
CLAUDE_HOY = "{usd} USD hoy  ·  {n} llamadas"
CLAUDE_PRESU = "Presupuesto {mes} USD/mes (Lexa + dictado + búsqueda)."
GROQ = "Groq (dictado, estimación)"
GROQ_DET = (
    "Dólares por hora de audio. Valor inicial 0,04. Está marcado como estimación: "
    "verificá el gasto real en la consola de Groq. Si el dictado no trae "
    "duración, se usa palabras/150 por minuto."
)
GROQ_HORA = "USD por hora (0,04)"
GROQ_TOPE = "Tope de Groq (USD al mes, solo aviso, no bloquea)"
GROQ_TOPE_CAMPO = "tope en USD"
GUARDAR_GROQ = "Guardar"
RESUMEN_LLAMADAS = "Resumen de llamadas"
RESUMEN_DET = 'Los resúmenes los hace la IA que conectaste (solo texto, nunca audio).'
GCAL_CUENTA = "Google Calendar (cuenta)"
GCAL_CUENTA_DET = (
    "La agenda de Google es la que vale. "
    "El ID y el secreto se guardan solo en tu máquina, nunca en el chat."
)
GUARDAR_CREDS = "Guardar"
ENTRAR = "Entrar"
SALIR = "Salir"
GCAL_LISTA = "Calendarios que lee y escribe Lexa (por defecto solo el principal)"
GCAL_ENTRA_LISTA = "Entrá a la cuenta para listar calendarios."
ICS_LOCAL = "Calendario en un archivo"
ICS_LOCAL_DET = "Sin red ni cuentas. Si hay un evento a esa hora, ese es el título."
ICS_RUTA = 'dónde está el archivo de calendario'
GUARDAR_CAL = "Guardar"
ICS_SECRETA = "Google Calendar (dirección secreta)"
ICS_SECRETA_DET = (
    "Solo enlaces de Google Calendar (u otros sitios que permitas abajo). "
    "Se guarda en tu máquina, nunca en el chat ni en el repo."
)
MOSTRAR = "Mostrar"
OCULTAR = "Ocultar"
GUARDAR_URL = "Guardar"
HOSTS_EXTRA = "Sitios extra permitidos (separados por coma)"
HOSTS_CAMPO = "calendar.google.com ya está"
GUARDAR_HOSTS = "Guardar"
REC_AJUSTES = "Recordatorios"
REC_SONIDO = "Sonido"
REC_SONIDO_DET = "Al disparar un recordatorio, Lexa habla si tenés la voz instalada."
REC_BG = "En segundo plano Lexa revisa sola los avisos (queda de la instalación)."
PAPELERA_DIAS = "Papelera (días)"
PAPELERA_DIAS_DET = 'Cuántos días se guarda lo borrado.'
GUARDAR_DIAS = "Guardar"
LEER_RESUMEN_VOZ = "Leer el resumen de la mañana en voz alta"
LEER_RESUMEN_VOZ_DET = "Si está instalada la voz, Lexa lee la agenda a la hora que elijas."

# --- Botones / diálogos comunes ---
BTN_GUARDAR = "Guardar"
BTN_CANCELAR = "Cancelar"
BTN_CERRAR = "Cerrar"
BTN_OK = "Listo"
BTN_BORRAR = "Borrar"
BTN_DESHACER = "Deshacer"
BTN_COPIAR = "Copiar"
BTN_ABRIR = "Abrir"
COPIADO = "Copiado"
RESTAURADO = "Restaurado"
DESHECHO = "Deshecho"
NO_PUDE = "No pude terminar. Reintentá."
NO_PUDE_BORRAR = "No pude borrar"
NO_PUDE_COPIAR = "No pude copiar"
NO_VOZ = "No está la voz instalada. El texto queda acá igual."
NO_VOZ_HABLAR = "No está la voz instalada."
SESION_CERRADA = "Sesión cerrada"
CREDS_OK = "Datos guardados"
ENTRASTE = "Entraste como {cuenta}"
CONFIRMA_COSTO = "Confirmá el costo"
RESUMEN_LISTO = "Resumen listo"
RESUMIENDO = "Resumiendo…"
LEXA_RESUMIENDO = "Lexa está resumiendo…"
ESCRIBIENDO_DIARIO = "Escribiendo diario…"
DIARIO_OK = "Diario {nombre}"
NOTA_OK = "Nota guardada"
LLAMADA_LISTA = "Llamada lista"
LLAMADA_GUARDADA = "Llamada guardada"
GRABANDO_AVISO = "Grabando. Avisá a la otra persona que se graba."
SIN_DISCO = "No hay espacio en el disco. Liberá un poco y reintentá."
POCO_DISCO = "Quedan menos de 2 GB libres. La grabación puede cortarse."
DETENIENDO = "Deteniendo…"
PLANTILLA_TIT = "Plantilla personalizada"
PLANTILLA_BODY = "Escribí la instrucción. Lexa extrae tareas con quién las hace, si lo pedís. Se guarda como plantilla tuya."
DIARIO_TIT = "Resumen del día"
DIARIO_DET = "Actualiza el bloque automático del diario. Lo que escribiste afuera no se toca."
DIARIO_ESCRIBIR = "Escribir diario"
BORRAR_LLAMADA = "¿Borrar esta nota?"
BORRAR_LLAMADA_BODY = "Va a la papelera {dias} días, con el audio de «{titulo}»."
EXPORTAR = "Exportar"
CAPTURA_RAPIDA = "Captura rápida"

# --- Avisos de voz-tarjeta ---
AVISO_LISTO = "Listo"
AVISO_POSPONER = "Posponer"
AVISO_SI = "Sí"
AVISO_NO = "No"

# --- Estados / errores ---
ERR_TEXTO_VACIO = "Escribí qué hay que hacer."
ERR_FECHA = "No entendí la fecha. Probá con «mañana a las 10»."
ERR_HORA = "Hora tipo 08:00"
ERR_NUMERO_DIAS = "Escribí un número de días (1 o más)."
ERR_MIN_DIA = "Mínimo 1 día"
ERR_SEGUNDOS = "Escribí segundos (0 = sin tope)."
ERR_HORAS = "Escribí horas (0 = sin tope)."
ERR_GROQ_NUM = "Escribí números (USD) para Groq."
ERR_ICS_LOCAL = "Acá va un archivo de tu computadora, no un enlace."
ERR_ICS_HOST = "Solo un enlace de Google Calendar (o de un sitio de la lista)."
ERR_COMPLETA_DOS = "Completá las dos palabras."
ERR_COMPLETA_DISPARADOR = 'Escribí qué vas a decir y qué se escribe.'
ERR_COMPLETA_ESTILO = 'Escribí el nombre de la app.'
ERR_NO_MARCA = "No hay esa marca de tiempo."
ERR_NO_NOTA = "No pude escribir la nota."
ERR_NO_CEREBRO = 'No había nota en Obsidian.'
ERR_NO_RESUMEN = "No pude resumir esta llamada."
ERR_NO_CHARLA = "No pude abrir el modo charla."
ERR_CHARLA_NO = "Modo charla no está instalado."
ERR_NO_OLVIDAR = "No pude olvidar"
ERR_NO_APRENDIDAS = "No hay frases aprendidas"
ERR_NO_VOZ_OLVIDAR = "No está instalado el olvido de frases."
ERR_NO_LOG = "No pude abrir el registro"
OK_OLVIDE = "Olvidé esa frase"
OK_LOG = "Registro"
OK_CHARLA = "Modo charla"
OK_DICTADO = "Dictado guardado"
OK_LLAMADA_HORAS = "Duración de llamada guardada"
OK_CEREBRO = 'Ajuste de Obsidian guardado'
OK_GROQ = "Ajustes de Groq guardados"
OK_HORA_RESUMEN = "Hora del resumen guardada"
OK_CAL_GUARDADO = "Calendario guardado"
OK_CAL_QUITADO = "Calendario quitado"
OK_URL_GUARDADA = "Dirección guardada"
OK_URL_QUITADA = "Dirección quitada"
OK_HOSTS = "Sitios guardados"
OK_PAPELERA_DIAS = "Se guarda {n} día"
OK_PAPELERA_DIAS_N = "Se guarda {n} días"
OK_SNIP = "Snippet guardado"
OK_ESTILO = "Estilo guardado"
OK_CORR = "Guardado (con copia de seguridad)"
PAPELERA_OK_VACIA = "Papelera vacía"
PAPELERA_YA_VACIA = "Ya estaba vacía"
ELIMINADO = "Eliminado"
NOTA_PAPELERA = "Nota a la papelera"
NO_DESHACER_NOTA = "No pude deshacer la nota"
NO_DESHACER = "No pude deshacer"
NO_RESTAURAR = "No pude restaurar"
NO_ELIMINAR = "No pude eliminar"
TOPE_API = "Llegué al presupuesto mensual de la API."
TOPE_API_TRANS = "Llegué al presupuesto mensual de la API. La transcripción quedó guardada."

# --- CLI ---
CLI_RECORDAR_USO = 'uso: flow-lexa recordar "texto" --en 30m | --a 15:30 | --el 2026-11-02 09:00'
CLI_RECORDAR_OK = "Listo: te aviso el {hora} (#{rid})"
CLI_BG_YA = "flow-lexa: ya hay un proceso en segundo plano"
CLI_FALTA_TEXTO = "falta el texto"
CLI_DURACION_VACIA = "duración vacía"
CLI_DURACION_INV = "duración inválida"
CLI_HORA_INV = "hora inválida"
CLI_FECHA_INV = "fecha inválida"
CLI_TEXTO_VACIO = "texto vacío"
CLI_USO_EN = "usá una de --en / --a / --el"

# --- Parser ---
PARSE_NO = "No entendí. Decime título y cuándo."
PARSE_PASADO = "Esa fecha ya pasó. Decime un día de ahora en adelante."
PARSE_HORA_PASADA = "Esa hora ya pasó. Decime otra."
PARSE_DIA = "¿Qué día? Decime uno solo."
PARSE_FECHA = "No entendí la fecha. Probá con «mañana a las 10»."
PARSE_HORA = "¿A qué hora?"
PARSE_TOPE = "Llegué al presupuesto mensual de IA."

# --- Inbox / diario overlay ---
NOTA_TIT = "Nota rápida"
BUSCAR_TIT = "Buscar"
RESUMIR_TIT = "Resumir"


# --- Idioma y catálogo ampliado ---
NOTA_PISTA = 'Ctrl+N · se guarda en Inbox. Sin commit en Obsidian.'
NO_PUDE_GUARDAR = 'No pude guardar'
ORDENANDO = 'Ordenando…'
NO_PUDE_ORDENAR = 'No pude ordenar'
PROPUESTA_NOTA = 'Propuesta (un llamado a la IA). Guardá para aplicar.'
ROT_TITULO = 'Título: '
ROT_ETIQUETAS = 'Etiquetas: '
ROT_CARPETA = 'Carpeta: '
PROPUESTA_LISTA = 'Propuesta lista'
RESUMIR_PISTA = 'Solo va el texto a la IA que conectaste. El mail es un borrador copiable: nunca se envía.'
CONFIRMAR_COSTO_BTN = 'Confirmar costo'
NO_PUDE_RESUMIR = 'No pude resumir'
TIPO_ACCION = 'Acción'
ABRI_NOTA = 'Abrí la nota'
NO_PUDE_ABRIR_NOTA = 'No pude abrir la nota (xdg-open)'
BORRADO_PUNTO = 'Borrado ·'
VER_DETALLE_GASTO = 'Ver el detalle del gasto'
HOY_NADA_AGENDADO = 'Nada agendado hoy'
EVENTO = 'Evento'
PASO = 'pasó'
KPI_TAREAS_HOY = 'Tareas hoy'
AL_DIA = 'al día'
KPI_HECHAS_HOY = 'Hechas hoy'
SIN_TAREAS_AUN = 'sin tareas aún'
PROXIMOS_7 = 'Próximos 7 días'
POR_DIA = 'por día'
PLANTILLA_BODY2 = 'Escribí la instrucción. Lexa extrae tareas con responsable si lo pedís. Se guarda como plantilla propia.'
PERSONALIZADA = 'Personalizada'
FMT_TXT = 'Texto (.txt)'
GUARDADO = 'Guardado'
MOSTRAR_CARPETA = 'Mostrar carpeta'
NO_PUDE_GRABAR = 'No pude grabar. Reintentá.'
CHARLAR = 'Charlar'
TERMINAR = 'Terminar'
TRANSCRIBIENDO = 'Transcribiendo…'
VER_DETALLE = 'Ver detalle'
MES = 'Mes'
ORDENES = 'Órdenes'
HABLAR = 'Hablar'
CHARLA = 'Charla'
BARRA_OIDO = 'Te escucha'
BARRA_OIDO_TIP = 'Prendido, Lexa te hace caso cuando decís "Lexa" y lo que querés.'
BARRA_HABLAR_TIP = 'Dictale una orden a Lexa por voz (F12)'
BARRA_CAMPO_PH = 'Escribile a Lexa y apretá Enter'
BARRA_CAMPO_TIP = 'Escribí una orden y apretá Enter. Ctrl+L para venir acá.'
BARRA_CHARLAR_TIP = 'Con texto escrito, charlás por escrito con Lexa. Vacío, empieza o termina la charla de voz.'
BARRA_PENSANDO = 'Pensando…'
BARRA_HECHO = 'Hecho'
BARRA_NO_ENTENDI = 'No entendí'
BARRA_NO_CHARLA = 'No pude charlar ahora'
BARRA_SIN_IA = 'Para charlar falta conectar una IA: Ajustes › Conexiones'
BARRA_TOPE = 'Llegaste al tope de gasto de hoy.'
BARRA_SIN_VOZ = 'No encontré el comando de voz de Lexa.'
BARRA_SIN_ISLA = 'No encontré la burbuja de Lexa (voz-isla).'
BARRA_NO_LANZO = 'No pude abrir la burbuja de Lexa.'
BARRA_COPIAR_TIP = 'Copiar la respuesta'
SIN_ORDENES_AUN = 'sin órdenes aún'
ORDENES_HOY = 'Órdenes de hoy'
ENTENDIO = 'Te entendió'
HORA_PICO = 'Tu hora más activa'
SIN_DATOS = 'sin datos'
SIN_GASTAR_IA = 'Resueltas sin IA'
SE_RESUELVEN_LOCAL = 'en tu compu, sin costo'
SIN_REPETIDOS = 'Todavía no repetiste ninguna orden este mes.'
SIN_ORDENES_4S = 'Todavía no le pediste nada a Lexa en estas 4 semanas.'
LEXA_MEJORA = '¿Lexa mejora?'
LEXA_ARREGLAR = 'Arreglar'
LEXA_PROBA = 'Probá decirle'
LEXA_EJEMPLO_TIP = 'Lo escribe en el campo; apretá Enter para pedirlo'
LEXA_VER_APRENDIDO = 'Ver lo que aprendió'
VER_TODAS = 'Ver todas'
RESUELTO_SOLA = 'Lo entendió sola'
RESUELTO_IA = 'Con ayuda de IA'
COMO_SE_RESOLVIO_DET = 'Tus órdenes de este mes. Las que entiende sola no gastan nada.'
MEJORA_SUBE = 'Te entendió mejor: {a} %, antes {b} %.'
MEJORA_IGUAL = 'Igual que la semana pasada: {a} %.'
MEJORA_BAJA = 'Te entendió menos: {a} %, antes {b} %.'
UNA_VEZ = '1 vez'
N_VECES = '{n} veces'
FRASE_DIA = 'Tenés {eventos} y {tareas}.'
FRASE_DIA_UNO = 'Tenés {x}.'
FRASE_DIA_LIBRE = 'No tenés nada pendiente.'
FRASE_EVENTO_1 = '1 evento'
FRASE_EVENTO_N = '{n} eventos'
FRASE_TAREA_1 = '1 tarea'
FRASE_TAREA_N = '{n} tareas'
FRASE_LO_PROXIMO = 'Lo próximo: {titulo}, {hora}.'
MAS_ATAJOS = 'Más atajos de teclado'
EJEMPLOS_INICIO = ('¿Qué tengo hoy?', 'Resumen del día', '¿Qué tengo esta semana?')
EJEMPLOS_AGENDA = ('¿Qué tengo mañana?', '¿Cuál es mi próximo evento?', 'Agendá mañana a las 10 dentista')
EJEMPLOS_GRABAR = ('Grabá esta reunión', 'Pará la grabación', 'Mis tareas')
HOY_NADA_MAS = 'Nada más agendado por hoy'
VER_TODOS = 'Ver todos'
VER_TODA = 'Ver agenda'
KPI_PALABRAS_HOY = 'Palabras dictadas hoy'
KPI_PALABRAS_DET = 'palabras dictadas'
KPI_TIEMPO_CORTO = 'Tiempo ahorrado'
KPI_TIEMPO_DET = 'en total, aproximado'
KPI_EVENTOS_HOY = 'Eventos hoy'
KPI_APP = 'Donde más dictás'
EVENTOS_POR_DIA = 'eventos'
DICTAR_TECLA = 'Apretá {tecla} y hablá'
VENCIDA_1 = '1 vencida'
QUEDA_1 = 'queda 1'
QUEDAN_N = 'quedan {n}'
QUEDAN_0 = 'ya pasaron todos'
PALABRAS_SEMANA = '{n} palabras esta semana'
GRAB_LISTA = 'Tus conversaciones'
GRAB_LISTA_NOTAS = 'Tus notas'
GRAB_N_MES = 'Este mes'
GRAB_N_TOTAL = '{n} en total'
GRAB_N_TIEMPO = 'Tiempo grabado'
GRAB_N_TIEMPO_DET = 'este mes'
GRAB_N_HACER = 'Por hacer'
GRAB_HECHA_1 = '1 ya hecha'
GRAB_HECHAS_N = '{n} ya hechas'
GRAB_N_TIPICA = 'Duración promedio'
GRAB_N_TIPICA_DET = 'por grabación'
GRAB_POR_HACER = 'Te quedó por hacer'
GRAB_NADA_POR_HACER = 'No quedó nada pendiente.'
GRAB_MIN_SEMANA = '{n} min grabados'
LEXA_EJEMPLOS = ('Abrí YouTube', '¿Qué tengo hoy?', 'Subí el volumen', 'Poné música', 'Pausá la música', 'Abrí Spotify', 'Volumen al 50')
MEJORA_FALTAN = 'Usá Lexa un par de semanas y acá vas a ver si te entiende mejor.'
MEJORA_PORCENTAJE = 'Porcentaje de órdenes que Lexa entendió, por semana'
COMO_SE_RESOLVIO = 'Cómo resolvió tus órdenes'
IA = 'IA'
NO_ENTENDIO = 'No entendió'
SIN_NO_ENTENDIDAS = 'Este mes entendió todo.'
VER_MENOS = 'Ver menos'
VER_MAS = 'Ver más'
LISTO_DESHICE = 'Listo, lo deshice'
EJ_ABRI_YOUTUBE = 'Ej: abrí YouTube'
ESCRIBI_QUE_QUERIAS = 'Escribí qué querías decir'
PROBANDO_SEGUROS = 'Probando que no rompa nada, unos segundos…'
NO_PUDE_ABRIR_LEXA = 'No pude abrir Lexa'
SIN_ORDENES_LOG = 'Todavía no le pediste nada a Lexa.'
PUNTO_IA = ' · IA'
LOG_LEXA = 'Log de Lexa'
NO_PUDE_ABRIR_LOG = 'No pude abrir el log'
CHARLA_NO_INSTALADO = 'Modo charla no está instalado'
NO_PUDE_ABRIR_CHARLA = 'No pude abrir el modo charla'
SIN_RESUMEN = '(sin resumen)'
GRAB_SIN_TRANS = 'Esta grabación no tiene transcripción'
ARMANDO_PUNTOS = 'Armando los puntos clave…'
DESCARGAR = 'Descargar'
FMT_DOCX = 'Word (.docx)'
ENVIADO_CEREBRO = 'Enviado a Obsidian'
GRAB_CORTADA = 'La grabación se cortó. El audio quedó guardado.'
NO_MARCA_TIEMPO = 'No hay esa marca de tiempo'
VISTA_PREVIA_CEREBRO = 'Vista previa (sin transcripción). Se escribe solo en Inbox.'
ACTUALIZAR = 'Actualizar'
ENVIAR = 'Enviar'
NO_PUDE_ESCRIBIR_NOTA = 'No pude escribir la nota'
NOTA_ACTUALIZADA = 'Nota actualizada'
QUITAR_CEREBRO_TIT = '¿Quitar de Obsidian?'
QUITAR = 'Quitar'
NO_HABIA_NOTA = 'No había nota en Obsidian'
PROCESANDO_INTERRUMPIDA = 'Procesando llamada interrumpida…'
RESUMEN_LARGO = 'Resumen largo'
RESUMEN_ACTUALIZADO = 'Resumen actualizado'
BORRAR_LLAMADA_TIT = '¿Borrar esta conversación?'
SINCRONIZADO = 'Sincronizado '
CAL_CHIP_SYNC = 'Sincronizado {hora}'
MAS_NUEVO = '+ Nuevo'
MOVER_HINT = "Inicio en ISO (2026-10-25T10:00:00) o 'mañana a las 11'."
NUEVO_INICIO = 'nuevo inicio'
NO_ENTENDI_HORA = 'No entendí la hora'
EVENTO_BASURA = 'Evento a la basura de Google'
NO_PUDE_BORRAR_TODAS = 'No pude borrar todas'
REPETIR_EJEMPLOS = 'todos los lunes · cada 2 semanas · cada 1 del mes'
DICTADOS_SEL = 'Dictados seleccionados'
DICTADOS_HOY = 'Dictados de hoy'
NO_PUDE_COPIAR_WL = 'No pude copiar (wl-copy)'
BORRAR_DICTADO_TIT = '¿Borrar este dictado?'
AGREGAR = 'Agregar'
DICCIONARIO = 'Diccionario'
DICC_VACIO = 'No hay palabras corregidas todavía. Escribí lo que entiende mal y lo correcto.'
COMPLETA_DOS = 'Completá las dos palabras'
GUARDADO_BACKUP = 'Guardado (backup .bak)'
SACAR_CORRECCION = '¿Sacar esta corrección?'
DISPARADOR_EJ = 'Por ejemplo: firma'
SNIP_VACIO = 'Todavía no hay atajos. Por ejemplo: decís «firma» y se escribe tu firma completa.'
BORRAR_SNIPPET_TIT = '¿Borrar este snippet?'
BORRAR_ESTILO_TIT = '¿Borrar esta regla de estilo?'
ELIMINAR_SIEMPRE_TIT = '¿Eliminar para siempre?'
VACIAR_PAPELERA_TIT = '¿Vaciar la papelera?'
VACIAR_PAPELERA_BODY = 'Se elimina para siempre todo lo que está acá. No se puede deshacer.'
TEMA_DET = 'Claro, oscuro o del sistema.'
TEMA = 'Tema'
AJUSTES_GRUPO_APARIENCIA = 'Apariencia'
AJUSTES_GRUPO_AVISOS = 'Avisos'
AJUSTES_GRUPO_APP = 'Aplicación'
REDUCIR_DET2 = 'Sin animaciones en la app.'
INICIO_TODO_ANDA = 'Todo anda'
INICIO_SIN_MIC = 'No escucho el micrófono'
INICIO_FALTA_CONECTAR = 'Falta conectar algo'
INICIO_ARREGLAR = 'Arreglar'
INICIO_CONECTAR = 'Conectar'
INICIO_BUSCAR = 'Buscar'
INICIO_BUSCAR_TIP = 'Buscar en dictados, conversaciones y tareas (Ctrl+K)'
INICIO_URGENTE = 'Lo más urgente'
INICIO_HECHA = 'Hecha'
INICIO_MANANA = 'Mañana'
INICIO_MANANA_TIP = 'Pasarla a mañana'
INICIO_PASADA_MANANA = 'La pasé a mañana'
INICIO_GRABAR = 'Grabar'
INICIO_GRABAR_TIP = 'Grabar esta reunión'
INICIO_NUEVA_TAREA = 'Nueva tarea… y Enter'
INICIO_TAREA_CREADA = 'Tarea agregada'
INICIO_AGREGAR_EVENTO = 'Agregar evento'
INICIO_AGREGAR_EVENTO_TIP = 'Escribile a Lexa qué agendar, por ejemplo: mañana a las 10 dentista'
INICIO_AGENDA_PREFIJO = 'Agendá '
INICIO_COPIAR_TIP = 'Copiar este dictado'
INICIO_AHORRO_SEMANA = 'Esta semana te ahorraste {t} escribiendo.'
PASOS_TIT = 'Primeros pasos'
PASOS_OCULTAR = 'Ocultar'
PASO_CONECTAR = 'Conectá lo que Lexa necesita'
PASO_DICTAR = 'Probá un dictado: mantené {tecla} y hablá'
PASO_ORDEN = 'Dale tu primera orden'
PASO_ORDEN_BTN = 'Escribirle'
LEXA_EJEMPLO_TIP_MANDA = 'Tocá para pedírselo ahora'
AVISOS_AUTO = 'Avisarme sola'
AVISOS_AUTO_DET = 'Recordatorios, avisos antes de un evento y el resumen del día salen solos. Apagado, Lexa avisa solo si se lo pedís.'
SONIDO_REC = 'Decir los recordatorios en voz alta'
SONIDO_REC_DET = 'Lexa te los lee cuando llega la hora.'
RECORRIDO_DET = 'Volvé a ver el recorrido inicial.'
CEREBRO_CONF_DET2 = 'Vista previa antes de enviar (sin transcripción).'
ESC_DET2 = 'Corta el dictado y no pega nada.'
MANOS_LIBRES_DET2 = 'Doble toque a la tecla de dictar para empezar.'
TOPE_GRAB_TIT = 'Cortar solo después de'
TOPE_GRAB_DET2 = 'Por si te olvidás el micrófono prendido.'
IDIOMA_FILA = 'Idioma en que se escribe'
DEL_SISTEMA = 'Del sistema.'
ESTILOS = 'Estilos'
MAX_HORAS = 'Cortar la grabación a las'
MAX_HORAS_DET = 'Se guarda sola, no se pierde nada.'
RESUMIR_AUTO_SW = 'Hacer el resumen al terminar'
RESUMIR_AUTO_DET = ('Al cortar, manda el texto a la IA que conectaste, sin preguntar. '
                    'Apagado: queda la transcripción y vos tocás «Hacer el resumen».')
LLAMADA_LISTA_SIN_RESUMEN = 'Tu conversación ya está escrita. Abrí Lexa para leerla.'
AVISO_PILDORA = 'Avisarme si sigo grabando'
AVISO_PILDORA_DET = 'Un aviso cuando pasa este tiempo.'
PRESU_API = 'Tope por mes'
CLIC_CAMBIAR = 'Clic para cambiar'
CLIC_TECLA = 'Clic en la tecla para cambiarla.'
BUSQUEDAS_MES = 'Búsquedas del mes'
GROQ_ESTIM = 'Groq (estimación)'
USD_HORA_TOPE = 'USD por hora / tope mes'
RETENCION = 'Guardar lo borrado'
TAREAS_A_CAL = 'Pasar las tareas al calendario'
TAREAS_A_CAL_DET = 'Las que tienen hora se agregan como evento, con aviso.'
SIN_CUENTA = 'Sin cuenta conectada.'
PRINCIPAL_PAR = ' (principal)'
PRINCIPAL = 'Principal'
DONDE_EVENTOS = 'Dónde se crean los eventos nuevos.'
INCLUIR_AGENDA = 'Incluir en la agenda de Lexa.'
PARSER_CLAUDE = 'Usar la IA si no entiendo la fecha'
PARSER_CLAUDE_DET = 'Solo cuando Lexa sola no la entiende. Cuenta para el tope del mes.'
RESUMEN_DIARIO = 'Resumen diario'
RESUMEN_HORA_DET = 'Agenda del día a esta hora.'
LEER_EL_RESUMEN = 'Leer el resumen'
LEER_EL_RESUMEN_DET = 'Lexa lo lee en voz alta, si tiene la voz instalada.'
ARCHIVO_CAL = 'Archivo de calendario'
AVANZADO = 'Avanzado'
SOLO_TU_MAQUINA = 'Solo en tu máquina.'
NO_SE_SUBE = 'No se sube a ningún lado.'
SECRETO = 'Contraseña de la app'
GUARDAR_CREDENCIALES = 'Guardar'
ENTRAR_DE_NUEVO = 'Entrar de nuevo'
ICS_LOCAL_CORTO = 'Calendario en un archivo'
ICS_DISCO = 'Un archivo de calendario guardado en esta compu.'
GUARDAR_URL2 = 'Guardar URL'
ICAL_PRIVADA = 'Dirección iCal privada (Google, Outlook o iCloud).'
URL_SECRETA = 'Link secreto'
GUARDAR_HOSTS2 = 'Guardar sitios'
DOMINIOS_ICS = 'Sitios de los que Lexa puede bajar tu calendario.'
HOSTS_PERMITIDOS = 'Sitios permitidos'
SIN_DETALLE = 'Sin detalle'
SERVICIO = 'Servicio'
MAXIMA = 'máxima'
NO_MOLESTAR_ON = 'No molestar activado'
NO_MOLESTAR_OFF = 'No molestar desactivado'
TECLA_LEXA_TIT = 'Tecla de Lexa'
TECLA_LEXA_BODY = 'Apretá la tecla o la combinación que querés usar (por ejemplo F12 o SUPER+F10).'
TECLA_LEXA_RELOAD = 'Guardé la tecla. Para que empiece a andar, cerrá la sesión y volvé a entrar.'
ERR_GROQ_NUM2 = 'Escribí números (USD) para Groq'
CREDS_GUARDADAS = 'Credenciales guardadas'
ENTRASTE_COMO = 'Entraste como '
SOLO_ICS_LOCAL = 'Solo un archivo de calendario de esta compu, sin internet'
SOLO_HTTPS = 'Solo links https de Google, Outlook o iCloud (o un host de la lista)'
URL_GUARDADA = 'URL guardada'
URL_QUITADA = 'URL quitada'
HOSTS_GUARDADOS = 'Sitios guardados'
TIPO_IR = 'Ir'
EN_UN_MOMENTO = 'en un momento'
EN_1_MIN = 'en 1 min'
EN_N_MIN = 'en {n} min'
EN_1_H = 'en 1 h'
EN_N_H = 'en {n} h'
EN_H_MIN = 'en {h} h {m} min'
MANANA_MIN = 'mañana'
EN_N_DIAS = 'en {n} días'
ATAJO_NUEVA = 'Nueva tarea'
ATAJO_BUSCAR = 'Buscar'
ATAJO_EDITAR = 'Editar'
ATAJO_COMPLETAR = 'Completar la seleccionada'
ATAJO_ARRIBA = 'Moverse hacia arriba'
ATAJO_ABAJO = 'Moverse hacia abajo'
ATAJO_PAPELERA = 'Mandar a la papelera'
ATAJO_VER = 'Ver atajos'
ATAJO_MOVERSE = 'Moverse'
ATAJO_PAPELERA_UNDO = 'A la papelera (se puede deshacer)'
ATAJO_VER_LISTA = 'Ver esta lista'
ESCRIBI_NOTA = 'Escribí una nota.'
PARECE_CLAVE_GUARDE = 'Parece una clave o contraseña. No la guardé.'
PARECE_CLAVE_CLAUDE = 'Parece una clave o contraseña. No la mandé a la IA.'
NOTA_EN = 'Nota en {ruta}'
CLAVE_ANTHROPIC_CORTA = 'La clave de Anthropic es muy corta'
CLAVE_GROQ_CORTA = 'La clave de Groq es muy corta'
A11Y_NUDO = 'Nudo de Lexa, decorativo'
A11Y_BARRA = 'Barra de uso'
A11Y_PORC_SEMANA = 'Porcentaje de órdenes entendidas por semana'
A11Y_ESCUCHANDO = 'Lexa está escuchando'
A11Y_ORDENES_HORA = 'Órdenes por hora del día'
PASA_MOUSE = 'Pasá el mouse por una celda'
A11Y_MAPA = 'Mapa de calor: órdenes por día y hora, últimas 4 semanas'
A11Y_EVOLUCION = 'Evolución de los últimos días'
A11Y_RESOLVIERON = 'Cómo se resolvieron las órdenes: '
SIST_SIN_PLACA = 'No encuentro un micrófono ni una placa de sonido'
SIST_HYPRWHSPR = 'Dictado por voz'
SIST_ACTIVO = 'Activo'
SIST_APAGADO = 'Apagado o no instalado'
SIST_CLAVE_GROQ = 'Oído: pasa tu voz a texto'
SIST_GROQ_OK = 'Conectado'
SIST_GROQ_FALTA = 'Falta conectar el Oído'
SIST_VAR_ANTHROPIC = 'Variable de IA (LEXA_IA_KEY)'
SIST_ANTHROPIC_FALTA = IA_NO_CONFIGURADA
SIST_CLAVE_ANTHROPIC = 'Clave de IA'
SIST_YDOTOOL = 'Escribir y pegar por vos'
SIST_EN_PATH = 'Instalado'
SIST_NO_PATH = 'Falta instalarlo: sin esto Lexa no puede pegar texto ni apretar teclas'
SIST_CMD_YDOTOOL = 'pacman -S ydotool   # o el paquete de tu distro; después: systemctl --user enable --now ydotool'
SIST_PIPER = 'Voz de Lexa'
SIST_PIPER_FALTA = 'Falta instalarla: por ahora Lexa responde por escrito'
SIST_CMD_PIPER = 'bash "$(cat ~/.config/voz/repo)/voice/install.sh" --skip-system   # arma Piper (Python 3.10–3.14 o uv) y baja las voces'
SIST_TOKEN_OK = 'Conectado'
SIST_TOKEN_FALTA = 'Sin conectar'
SIST_CMD_GCAL = 'flow-lexa   # abrí Calendario → Conectar, o Ajustes → Google Calendar'
GASTO_SOLO_HOY = 'Solo está el gasto de hoy: no hay log diario del mes.'
GASTO_DIAS_ABIERTA = 'Gasto de los días en que se abrió Lexa (no hay historial diario de voz).'
AT_COPILOT_TOCAR = 'Empieza a dictar; otro toque, para y pega'
AT_COPILOT_MANTENER = 'Dicta mientras la tenés apretada; al soltar, pega'
AT_LEXA_ORDEN = 'Lexa: una orden'
AT_HISTORIAL = 'Historial de dictado'
AT_COMANDO = 'Modo comando sobre el texto seleccionado'
AT_BUSCAR = 'Buscar (incluye Obsidian)'
PRESU_LLEGASTE = 'Llegaste al presupuesto de {presu} USD este mes.'
PRESU_80 = 'Vas por el 80 % del presupuesto de {presu} USD.'
GROQ_TOPE_AVISO = 'El Groq estimado ({gasto} USD) llegó al tope de aviso ({tope} USD). Verificá la consola de Groq.'
AVISO_DICTANDO = 'Estoy dictando: esperá a que termine Copilot y después reintentá.'
AVISO_LOCK = 'Ya hay una grabación de llamada en curso.'
AVISO_CONSENT = 'Avisá a la otra persona que se graba'
AVISO_PILDORA_MUERTA = 'Se cerró el indicador, pero la grabación sigue. Para terminarla, abrí Lexa › Conversaciones.'
AVISO_DISCO_STOP = 'Queda poco espacio. Guardo la llamada y la proceso.'
GRABAR_TIT_TARJETA = 'Grabando llamada'
PARA_PARAR = 'Para terminar, tocá el botón del indicador o abrí Lexa › Conversaciones.'
PROCESANDO = 'Procesando…'
LLAMADA_INTERRUMPIDA = 'Llamada interrumpida'
TODO_EL_DIA_MIN = 'todo el día'
MENOS_DE_1_MIN = 'menos de 1 min'
Y_N_MAS = 'y {n} más'
INBOX_N = 'Inbox: {n} nueva'
NO_ENCONTRE_LLAMADA = 'No encontré esa llamada.'
INTERRUMPIDA = 'Interrumpida'
AVISO_YA_DICTANDO = 'Ya estás dictando. Soltá Copilot y después reintentá.'
AVISO_LEXA_ESCUCHA = 'Lexa ya está escuchando.'
AVISO_OTRA_SESION = 'Ya hay otra sesión de audio.'
ESTADO_GRABANDO = 'Grabando'
ESTADO_DICTANDO = 'Dictando'
ESTADO_PENSANDO = 'Lexa pensando'
ESTADO_HABLANDO = 'Lexa hablando'
ESTADO_ESCUCHANDO = 'Lexa escuchando'
LLEVAS_H_MARCA = 'Llevás {h} h grabando · {marca}'
GRABANDO_MARCA = 'Grabando · {marca}'
LLEVAS_H = 'Llevás {h} h grabando'
GRABANDO_CERO = 'Grabando · 0:00'
TIPO_SNIPPET = 'Snippet'
TIPO_ESTILO = 'Estilo'
TIPO_TAREA = 'Tarea'
PRESU_NUMERO = 'Escribí un número, por ejemplo 20.'
PRESU_MAYOR_0 = 'El presupuesto tiene que ser mayor que 0.'
TECLA_NO_ENTIENDO = 'No entiendo esa tecla.'
TECLA_FALTA = 'Falta la tecla.'
NO_ENCONTRE_LISTA = 'No encontré la lista {nombre}.'
TRANSCRIBIENDO_N = 'Transcribiendo {hecho} de {total} min'
AT_DICTADO = 'Dictado'
AT_DOBLE_TOQUE = 'Doble toque'
LEXA_NOMBRE = 'Lexa'
AT_MODO_COMANDO = 'Modo comando'
AT_HISTORIAL_CORTO = 'Historial'
FILTRO_APRENDIDO = 'Aprendido'
NO_ENTENDI = 'No entendí'
CHARLA_NO_INSTALADA_DET = 'No está instalado voz-modo-charla (ni ~/.local/bin ni LEXA_AGENT_ROOT/voice/bin).'
VOZ_NO_INSTALADA = 'No está instalado voz (F12).'
EN_MODO_CHARLA = 'En modo charla'
LEXA_LISTA = 'Lexa lista'
LEXA_NO_INSTALADA = 'Lexa no instalada'
HW_ACTIVO = 'hyprwhspr activo'
MIC_LISTO = 'micrófono listo'
CHARLA_CORRIENDO = 'corriendo'
APRENDIDO_MIN = 'aprendido'
CHARLA_MIN = 'charla'
ETQ_CORTESIA = 'Cortesía'
ETQ_SIN_ORDEN = 'No era una orden'
ETQ_NO_ESCUCHE = 'No escuché'
ETQ_NO_LATINO = 'No latino'
ETQ_BLOQUEADO = 'Bloqueado'
MAIL_REDACTADO = 'Mail redactado'
DOC_NUEVO = 'Documento nuevo'
APRENDER_NO_INSTALADO = 'No está instalado voz-aprender.'
ESCRIBI_QUE_QUERIAS2 = 'Escribí qué querías decir.'
NO_PUDE_ENSENAR = 'No pude enseñarle.'
NO_SE_PUDO_SUMAR = 'No se pudo sumar.'
NO_LA_SUME = 'No la sumé: rompería frases que ya funcionan.'
MSG_LEXA_APRENDIO = 'Lexa aprendió esa frase'
OLVIDAR_NO_INSTALADO = 'No está instalado voz-olvidar.'
ELEGI_FRASE = 'Elegí una frase.'
NO_PUDE_OLVIDAR_FRASE = 'No pude olvidar esa frase.'
NO_ENCONTRE_FRASE = 'No encontré esa frase aprendida.'
FALTA_KEY_TRANS = IA_NO_CONFIGURADA + ' La transcripción quedó guardada.'
AVISO_SIN_VOZ = 'No se detectó voz en la grabación'
NO_HAY_TEXTO = 'No hay texto para resumir.'
RESUMEN_COSTO_SEGUIR = 'El resumen estimado sale {usd} USD (más de 0,03). Confirmá para seguir.'
TRANS_LISTA_COSTO = 'Transcripción lista. El resumen estimado sale {usd} USD (más de 0,05). Resumí con Lexa desde Conversaciones para confirmar.'
GCAL_SIN_INTERNET = 'No hay internet. Mostrando la caché.'
GCAL_REVOCADO = 'Venció la conexión con Google. Tocá Reconectar en la Agenda.'
GCAL_RECONECTAR = 'Reconectar Google'
GCAL_ABRE = 'Se abre el navegador: elegí tu cuenta y aceptá. Lexa se conecta sola.'
GCAL_CUOTA = 'Google dijo que llegaste a la cuota. Probá más tarde.'
GCAL_PERMISO = 'Google no dejó hacer eso. En la Agenda tocá Reconectar Google y aceptá todos los permisos.'
GCAL_NO_RESPONDIO = 'Google no respondió. Probá de nuevo.'
GCAL_CANCELO = 'Google canceló el acceso.'
GCAL_SIN_CODIGO = 'No llegó el código. Probá de nuevo.'
GCAL_OAUTH_ESTADO = 'Se mezclaron dos intentos de conexión. Probá de nuevo.'
GCAL_NO_CUENTA = 'No hay una cuenta de Google conectada. Conectala en la Agenda.'
GCAL_NO_ELEGIDO = 'Ese calendario no está elegido en Ajustes.'
GCAL_FALTA_INICIO = 'Falta la hora de inicio.'
GCAL_NO_EVENTO = 'No encontré ese evento.'
GCAL_CLAUDE_NO_ORDENO = 'La IA no pudo ordenar.'
GCAL_CLAUDE_NO_JSON = 'La IA no devolvió JSON.'
GCAL_CLAUDE_NO_LISTA = 'La IA no devolvió una lista.'
GCAL_DUPLICADO = 'Duplicado de «{titulo}»'
GCAL_YA_ESTABA = 'Ya estaba en la agenda: «{titulo}». No lo repetí.'
GCAL_SE_CRUZA = 'Se cruza con {otros}.'
GCAL_TITULO_CONFUSO = 'Título confuso: «{titulo}»'
GCAL_SIN_HORA = 'Sin hora: «{titulo}»'
SIN_EVENTOS = 'Sin eventos.'
VENCIDA = 'vencida'
VENCIDA_HACE = 'vencida hace {dias}'
HOY_MIN = 'hoy'
NO_ENCONTRE_TAREA = 'No encontré esa tarea.'
TAREA_SIN_FECHA_CAL = 'La tarea no tiene fecha, así que no va al calendario.'
TAREA_YA_CAL = 'Ya estaba en el calendario.'
TAREA_SIN_SESION1 = 'No hay sesión de Google: la tarea quedó solo con aviso en la compu.'
TAREA_FECHA_MAL = 'No entendí la fecha de la tarea.'
ERROR_RED = 'error de red'
TAREA_NO_CREO = 'No pude crear el evento ({motivo}). La tarea quedó con aviso local.'
TAREA_CAL_ALERTA = 'Listo: quedó en el calendario con alerta.'
TAREA_CAL_TODO_DIA = 'Listo: quedó en el calendario (todo el día).'
TAREA_SIN_SESION2 = 'No hay sesión de Google: el evento del calendario quedó como estaba.'
TAREA_NO_MOVIO = 'No pude mover el evento del calendario ({motivo}). Quedó como estaba.'
TAREA_EVENTO_MOVIDO = 'El evento del calendario se movió con la tarea.'
TAREA_SIN_SESION3 = 'No hay sesión de Google: el evento quedó en el calendario.'
TAREA_NO_BORRO = 'No pude borrar el evento del calendario ({motivo}). Quedó ahí.'
TAREA_BORRO_EVENTO = 'También borré el evento del calendario.'
CUAL_TAREA = '¿Cuál tarea?'
NO_TAREA_DICE = 'No encontré una tarea que diga «{q}».'
VARIAS_COINCIDEN = 'Hay {n} coincidencias, no hice nada: {nombres}.'
SALUDO_MANANA = 'Buenos días'
SALUDO_TARDE = 'Buenas tardes'
SALUDO_NOCHE = 'Buenas noches'
ERR_PERMISOS = 'No pude escribir el archivo. Revisá permisos de la carpeta de Lexa.'
ERR_SIN_RESPUESTA = 'No hubo respuesta. Revisá internet y reintentá.'
ERR_FALTA_KEY = IA_NO_CONFIGURADA
ERR_YA_CARGADO = 'Eso ya está cargado.'
ERR_ACCION = 'No pude terminar esta acción. Reintentá.'
CELDA_ORDENES = '{dia} {h} h · {n} órdenes'
HW_APAGADO = 'hyprwhspr apagado'
MIC_NO_DETECTADO = 'micrófono no detectado'
CHARLA_APAGADO = 'apagado'
VERBO_ABRIR = 'Abrí'
VERBO_PONER = 'Poné'
VERBO_BUSCAR = 'Buscá'
VERBO_CERRAR = 'Cerrá'
VERBO_MANDAR = 'Mandé'
VACIO_PAREN = '(vacío)'
MANANA = 'Mañana'
AYER = 'Ayer'
FECHA_LARGA = '{dia} {d} de {mes}'
FECHA_GRUPO = '{dia} {d} {mes}'
COSTO_RESUMIR = 'Costo estimado {usd} USD (más de 0,03). Confirmá el costo para seguir.'
COSTO_ESTIMADO = 'Costo estimado {usd} USD'
MAS_N = '+{n} más'
VENCIDAS_N = '{n} vencidas'
DE_TOTAL_DIA = 'de {total} del día'
VS_AYER = '{signo}{cifra} vs ayer'
PALABRAS_N = '{n} palabras'
N_DE_TOPE = '{n} de {tope}'
MAS_HOY_N = '+{n} más hoy'
ORDENES_DE_MES = 'de {n} órdenes este mes'
ORDENES_A_HORA = '{n} órdenes a esa hora, este mes'
TOTAL_POR_HORA = 'Total por hora · pico {pico} h ({n} órdenes)'
PTS_VS_SEMANA = '{signo}{n} pts vs semana anterior'
AHORA_ES = '“{mala}” ahora es “{buena}”'
OLVIDO_FRASE = 'Olvidó “{frase}”'
LEXA_OYO = 'Lexa oyó “{frase}”. ¿Qué querías decirle?'
ENVIADO_CEREBRO_FECHA = 'Enviado a Obsidian ({fecha})'
QUITAR_CEREBRO_BODY = 'La nota va a la papelera {dias}. Se puede restaurar. No se borra definitivo.'
RESUMEN_COSTO_BODY = 'El resumen estimado sale {usd} USD (más de 0,05). ¿Seguimos?'
BORRAR_LLAMADA_BODY2 = 'Va a la papelera {dias}, con el audio de «{titulo}».'
VER_MAS_N = 'Ver más ({n})'
ELIMINAR_BODY = 'No se puede deshacer. «{titulo}»'
PRESU_GUARDADO = 'Presupuesto guardado: {v} USD al mes.'
PRESU_LLEVAS = 'Llevás {usd} USD este mes. Al llegar al tope, Lexa sigue solo con lo local hasta el mes que viene.'
USD_ESTE_MES = '{usd} USD este mes'
USD_HORA_TOPE_VAL = '{hora} USD/h · tope {tope} USD'
TEMA_AVISO = 'Tema: {tema}'
ATAJO_AVISO = 'Atajo: {nom}'
TECLA_LEXA_AVISO = 'Tecla de Lexa: {tecla}'
GASTO_SIN_HIST = 'Todavía no hay historial de gasto diario. Desde hoy se guarda al abrir la app.'
GROQ_ES_ESTIM = 'Groq es una ESTIMACIÓN (horas de audio × USD/hora). Verificá el gasto real en la consola de Groq.'
TECLA_SOLA = 'Esa tecla sola se usa para escribir. Elegí F1 a F24, una combinación con SUPER, CTRL o ALT, o una tecla especial.'
NO_PUDE_ORDENAR_NOTA = 'No pude ordenar la nota.'
DICTADO_TIPO = 'Dictado'
IDIOMA_APP = 'Idioma / Language'
IDIOMA_APP_DET = 'Idioma de la interfaz.'
IDIOMA_APP_ES = 'Español'
IDIOMA_APP_EN = 'English'
REINICIAR_APLICAR = 'Reiniciá la app para aplicar'
REINICIAR_BTN = 'Reiniciar'
PENDIENTES_HOY_1 = '{n} pendiente hoy'
PENDIENTES_HOY_N = '{n} pendientes hoy'
HECHAS_HOY_1 = '{n} hecha hoy'
HECHAS_HOY_N = '{n} hechas hoy'
N_DIA_1 = '{n} día'
N_DIA_N = '{n} días'
SE_ELIMINA_HOY = 'se elimina hoy'
SE_ELIMINA_1 = 'se elimina en 1 día'
SE_ELIMINA_N = 'se elimina en {n} días'
INBOX_NUEVA_1 = 'Inbox: {n} nueva'
INBOX_NUEVA_N = 'Inbox: {n} nuevas'
MESES_CORTO = ('ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic')
MESES_LARGO = ('enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre')
DIAS_LARGO = ('lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo')
DIAS_CORTO = ('Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom')


OBSIDIAN_SIN_CARPETA = 'Elegí primero una carpeta de Obsidian en Ajustes > Conexiones.'
OBSIDIAN_CARPETA = 'Carpeta de Obsidian'
OBSIDIAN_CARPETA_DET = 'Las notas y envíos se guardan aquí. Sin carpeta, las opciones de Obsidian quedan ocultas.'
OBSIDIAN_NINGUNA = 'Ninguna'
OBSIDIAN_ELEGIR = 'Elegir…'
OBSIDIAN_QUITAR = 'Quitar'
OBSIDIAN_ELEGIR_TIT = 'Carpeta de Obsidian'
OK_OBSIDIAN_CARPETA = 'Carpeta de Obsidian guardada'


def valores_visibles():
    """Todos los strings de este módulo (para tests de jerga y tildes)."""
    out = []
    for k, v in globals().items():
        if k.startswith("_") or k in ("JERGA_PROHIBIDA", "TILDES_OK"):
            continue
        if k in ("NAV", "NAV_PIE"):
            for _c, lab, _i in v:
                out.append(lab)
            continue
        if isinstance(v, str):
            out.append(v)
        elif isinstance(v, dict):
            out.extend(str(x) for x in v.values() if isinstance(x, str))
        elif isinstance(v, (tuple, list)):
            for it in v:
                if isinstance(it, str):
                    out.append(it)
    return out

PLANT_REUNION = 'Reunión'
PLANT_CLIENTE = 'Cliente/seguimiento'
PLANT_ENTREVISTA = 'Entrevista'
PLANT_AYUDA_REUNION = 'Acuerdos, plazos y quién hace qué.'
PLANT_AYUDA_CLASE = 'Temas vistos, conceptos clave, fórmulas/definiciones, tarea y fechas de examen, dudas para repasar.'
PLANT_AYUDA_CLIENTE = 'Pendientes, follow-ups y lo que prometiste.'
PLANT_AYUDA_ENTREVISTA = 'Preguntas clave, impresiones y próximos pasos.'
PLANT_AYUDA_PERSONAL = 'Escribís vos la instrucción. Se guarda como plantilla propia.'
PLANT_PERSONAL = 'Personalizada…'
BUSCAR_SUB_TAREAS = 'Agenda · Tareas'
BUSCAR_SUB_PAPELERA = 'Ajustes · Papelera'
GRABACION = 'Grabación'

HACE_FALTA_ACLARAR = 'hace falta aclarar'


# --- Plurales y fechas (según idioma) ---
def n_dias(n):
    """7 → '7 días' / '7 days'; 1 → '1 día' / '1 day'."""
    n = int(n)
    return (N_DIA_1 if n == 1 else N_DIA_N).format(n=n)


def una_o_n_veces(n):
    n = int(n)
    return UNA_VEZ if n == 1 else N_VECES.format(n=n)


def frase_mejora(ahora, antes):
    """Compara esta semana con la anterior en una frase, sin puntos ni porcentajes sueltos."""
    clave = MEJORA_SUBE if ahora > antes else MEJORA_BAJA if ahora < antes else MEJORA_IGUAL
    return clave.format(a=int(ahora), b=int(antes))


def vencidas_n(n):
    return VENCIDA_1 if n == 1 else VENCIDAS_N.format(n=n)


def quedan_n(n):
    return QUEDAN_0 if not n else QUEDA_1 if n == 1 else QUEDAN_N.format(n=n)


def grab_hechas(n):
    return GRAB_HECHA_1 if n == 1 else GRAB_HECHAS_N.format(n=n)


def palabras_semana(n):
    from flow_lexa.util import miles
    return PALABRAS_SEMANA.format(n=miles(n))


def frase_dia(eventos, tareas):
    partes = []
    if eventos:
        partes.append(FRASE_EVENTO_1 if eventos == 1 else FRASE_EVENTO_N.format(n=eventos))
    if tareas:
        partes.append(FRASE_TAREA_1 if tareas == 1 else FRASE_TAREA_N.format(n=tareas))
    if len(partes) == 2:
        return FRASE_DIA.format(eventos=partes[0], tareas=partes[1])
    return FRASE_DIA_UNO.format(x=partes[0]) if partes else FRASE_DIA_LIBRE


def pendientes_hoy(n):
    n = int(n)
    return (PENDIENTES_HOY_1 if n == 1 else PENDIENTES_HOY_N).format(n=n)


def hechas_hoy(n):
    n = int(n)
    return (HECHAS_HOY_1 if n == 1 else HECHAS_HOY_N).format(n=n)


def inbox_nuevas(n):
    n = int(n)
    return (INBOX_NUEVA_1 if n == 1 else INBOX_NUEVA_N).format(n=n)


def papelera_se_guarda(n):
    n = int(n)
    return (OK_PAPELERA_DIAS if n == 1 else OK_PAPELERA_DIAS_N).format(n=n)


def se_elimina(n):
    n = int(n)
    if n <= 0:
        return SE_ELIMINA_HOY
    if n == 1:
        return SE_ELIMINA_1
    return SE_ELIMINA_N.format(n=n)


def fecha_corta(d):
    """date → 'Sáb 5 dic' / 'Sat 5 dec' (tablas propias, sin locale del sistema)."""
    if IDIOMA_ACTUAL == "en":
        return f"{DIAS_CORTO[d.weekday()]} {MESES_CORTO[d.month - 1]} {d.day}"
    return f"{DIAS_CORTO[d.weekday()]} {d.day} {MESES_CORTO[d.month - 1]}"


def fecha_dia(d):
    """'Sáb 05/12' / 'Sat Dec 5'."""
    if IDIOMA_ACTUAL == "en":
        return fecha_corta(d)
    return f"{DIAS_CORTO[d.weekday()]} {d.day:02d}/{d.month:02d}"


def fecha_dia_larga(d):
    """'Sábado 05/12' / 'Saturday, Dec 5'."""
    dia = DIAS_LARGO[d.weekday()].capitalize()
    if IDIOMA_ACTUAL == "en":
        return f"{dia}, {MESES_CORTO[d.month - 1]} {d.day}"
    return f"{dia} {d.day:02d}/{d.month:02d}"


# --- Selección de idioma ---
IDIOMAS = ("es", "en")
_ALIAS = {
    "LLAMADAS_SUB": "GRABACIONES_SUB",
    "LLAMADAS_VACIO": "GRABACIONES_VACIO",
    "NOTAS_VACIO_LISTA": "GRABACIONES_VACIO",
    "AJUSTES_CAT_VOZ_ATAJOS": "AJUSTES_CAT_LEXA",
    "AJUSTES_CAT_DICTADO_GRAB": "AJUSTES_CAT_DICTADO",
    "AJUSTES_CAT_GRABACIONES": "AJUSTES_CAT_NOTAS",
}


def _norm(v):
    v = str(v or "").strip().lower()
    return v[:2] if v[:2] in IDIOMAS else ""


def _idioma_guardado():
    """Lee el ajuste 'idioma' del mismo SQLite de ajustes, sin crearlo ni tocarlo."""
    try:
        import sqlite3
        from flow_lexa.paths import db_path
        ruta = db_path()
        if not os.path.exists(str(ruta)):
            return ""
        con = sqlite3.connect(f"file:{ruta}?mode=ro", uri=True)
        try:
            fila = con.execute("SELECT valor FROM ajustes WHERE clave = 'idioma'").fetchone()
        finally:
            con.close()
        return _norm(fila[0]) if fila else ""
    except Exception:
        return ""


def _idioma_sistema():
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        v = os.environ.get(var, "").strip()
        if v and v not in ("C", "POSIX"):
            return "es" if v.lower().startswith("es") else "en"
    return "en"


def elegir_idioma():
    """FLOW_LEXA_IDIOMA (tests) > ajuste guardado > locale del sistema (es* → es, resto → en)."""
    return (_norm(os.environ.get("FLOW_LEXA_IDIOMA")) or _idioma_guardado() or _idioma_sistema())


def _aplicar(idioma):
    """Vuelca el catálogo del idioma en este módulo. Lo que falta en inglés queda en español."""
    g = globals()
    if idioma == "en":
        from flow_lexa import textos_en
        for k, v in textos_en.EN.items():
            if k in g:
                g[k] = v
        for alias, origen in _ALIAS.items():
            g[alias] = g[origen]
    g["IDIOMA_ACTUAL"] = idioma


ATAJOS_N_LEXA = 'tecla de Lexa'
ATAJOS_N_DICTADO = 'dictado'
ATAJOS_N_CHARLA = 'modo charla'
ATAJOS_N_HISTORIAL = 'historial de voz'
ATAJOS_DICTADO_INVALIDO = 'Tecla de dictado: usá auto, copilot o alt.'
ATAJOS_SIN_CONFIG = 'No encontré hyprland.lua ni hyprland.conf en {dir}: no puse atajos.'
ATAJOS_MANUAL = 'En {escritorio} cargá estos atajos en Configuración → Teclado → Atajos personalizados (F12 alterna: apretás para hablar y otra vez para cortar):'
ATAJOS_TU_ESCRITORIO = 'tu escritorio'
ATAJOS_GNOME_LISTO = 'Listo: {n} atajos de Lexa en GNOME (Configuración → Teclado → Atajos personalizados). Se sacan con: flow-lexa atajos quitar'
ATAJOS_CINNAMON_LISTO = 'Listo: {n} atajos de Lexa en Cinnamon (Configuración → Teclado → Atajos → Atajos personalizados). Dictado: Super+Alt+D. Se sacan con: flow-lexa atajos quitar'
SIST_ATAJOS_GNOME_OK = 'Atajos de Lexa cargados en GNOME'
SIST_ATAJOS_GNOME_FALTA = 'Faltan. Tocá Arreglar y Lexa los pone sin tocar los tuyos.'
SIST_ATAJOS_CINNAMON_OK = 'Atajos de Lexa cargados en Cinnamon (dictado: Super+Alt+D)'
ATAJOS_ESC_LISTO = 'Listo: {n} atajos de Lexa en {escritorio} (Configuración → Teclado → Atajos). Dictado: Super+Alt+D. Se sacan con: flow-lexa atajos quitar'
SIST_ATAJOS_ESC_OK = 'Atajos de Lexa cargados en {escritorio} (dictado: Super+Alt+D)'
SIST_ATAJOS_ESC_FALTA = 'Faltan. Tocá Arreglar y Lexa los pone sin tocar los tuyos.'
SIST_ATAJOS_CINNAMON_FALTA = 'Faltan. Tocá Arreglar y Lexa los pone sin tocar los tuyos.'
ATAJOS_KDE_LISTO = 'Listo: {n} atajos de Lexa en KDE Plasma. Ya andan (los ves en Configuración del sistema → Teclado → Atajos). Se sacan con: flow-lexa atajos quitar'
SIST_ATAJOS_KDE_OK = 'Atajos de Lexa cargados en KDE Plasma'
SIST_ATAJOS_KDE_FALTA = 'Faltan. Tocá Arreglar y Lexa los pone sin tocar los tuyos.'
SIST_ATAJOS_MANUAL = 'Falta poner la tecla F12 en tu escritorio. Son tres pasos.'
ATAJOS_YA_TUYOS = 'Ya tenés los atajos de Lexa en tu config de Hyprland: no toqué nada.'
ATAJOS_OMITIDO = 'Atajo sin poner: {nombre} ({combo}) ya lo usás para otra cosa.'
ATAJOS_NADA = 'Los atajos de Lexa ya estaban puestos: no cambié nada.'
ATAJOS_LISTO = 'Atajos de Lexa listos en {archivo} (dictado: {dictado}).'
ATAJOS_RECARGA = 'No pude recargar Hyprland. Corré: hyprctl reload'
ATAJOS_QUITADO = 'Saqué los atajos de Lexa (con backup .bak-FECHA).'
ATAJOS_NADA_QUITAR = 'No había atajos de Lexa para sacar.'
ATAJOS_FORMATO = 'Config de Hyprland'
ATAJOS_SIN_ARCHIVO = 'no encontrada'
ATAJOS_INCLUDE = 'Línea de include'
ATAJOS_SI = 'sí'
ATAJOS_NO = 'no'
ATAJOS_DICTADO_AJUSTE = 'Tecla de dictado'
CAL_LINK_TITULO = 'Tu calendario'
CAL_LINK_DET = 'Lexa ve tus eventos, no los cambia. Con Google, Outlook o iCloud, en un minuto.'
CAL_LINK_AYUDA = 'Google: calendar.google.com › Configuración › tu calendario › «Dirección secreta en formato iCal». Outlook: Configuración › Calendario › Calendarios compartidos › Publicar › link ICS. iCloud: compartí el calendario como público y copiá el link webcal://. El link es secreto: queda solo en esta compu.'
CAL_LINK_EJEMPLO = 'https://… o webcal://…'
CAL_LINK_CONECTAR = 'Conectar'
CAL_LINK_O_GOOGLE = '¿Querés crear y mover eventos desde Lexa? Eso necesita preparar tu cuenta de Google (son unos pasos):'
GCAL_AVANZADO = 'Crear y mover eventos desde Lexa (con tu cuenta de Google)'
ATAJOS_N_COMANDO = 'modo comando'
ATAJOS_SIN_ARCHIVO_BINDS = 'Todavía no hay archivo de atajos de Lexa.'

ARREGLAR = 'Arreglar'
ARREGLAR_TODO = 'Arreglar todo'
ARREGLANDO = 'Arreglando…'
ARREGLAR_NADA = 'No hay nada que arreglar solo.'
ARR_NO_EN_TEST = 'Arreglo desactivado en modo prueba.'
ARR_ERROR = 'No se pudo: {err}'
ARR_HW_NO_INSTALADO = 'El dictado no está instalado. Se instala con: {cmd}'
ARR_HW_CONFIG_OK = 'Dictado configurado.'
ARR_HW_CONFIG_FALLO = 'No pude configurar el dictado. Probá de nuevo.'
ARR_HW_REINICIADO = 'Dictado encendido.'
ARR_HW_REINICIO_FALLO = 'No pude encender el dictado. Reiniciá la compu y probá de nuevo.'
ARR_HW_SIN_SERVICIO = 'Falta terminar de preparar el dictado.'
ARR_HW_YA_OK = 'El dictado ya funciona.'
ARR_ATAJOS_OK = 'Atajos de Lexa instalados. No toqué los tuyos.'
ARR_ATAJOS_YA = 'Los atajos de Lexa ya estaban.'
ARR_ATAJOS_FALLO = 'No pude instalar los atajos.'
ARR_MIC_OK = 'Sonido reiniciado. Probá el micrófono de nuevo.'
ARR_MIC_FALLO = 'No pude reiniciar el sonido. Desenchufá y enchufá el micrófono, o reiniciá la compu.'
ARR_YD_NO_INSTALADO = 'Falta instalar ydotool, que Lexa usa para escribir por vos.'
ARR_YD_OK = 'Listo: Lexa ya puede escribir por vos.'
ARR_YD_FALLO = 'No pude activarlo. Reiniciá la compu y probá de nuevo.'
ARR_YD_SIN_SERVICIO = 'Está instalado, pero tu sistema no lo enciende solo.'
ARR_YD_GRUPO = 'Falta un permiso para usar el teclado.'
ARR_YD_YA_OK = 'Ya está funcionando.'
ARR_PIPER = 'Falta la voz de Lexa. Volvé a correr el instalador de Lexa con internet.'
ARR_PIPER_YA = 'La voz ya está instalada.'
ARR_SIN_ARREGLO = 'Ese punto no se arregla solo.'
ARR_TODO_RESUMEN = 'Arreglos: {ok} listos, {mal} pendientes. En los pendientes, tocá Arreglar uno por uno.'
SIST_CLAVE_IA = 'Cerebro (la IA)'
SIST_IA_OK = 'Proveedor: {proveedor}'
SIST_IA_OK_LOCAL = 'Proveedor: {proveedor} (no necesita clave)'
SIST_IA_FALTA = IA_NO_CONFIGURADA
SIST_ATAJOS = 'Atajos de Lexa'
SIST_ATAJOS_OK = 'Listos'
SIST_ATAJOS_TUYOS = 'Ya tenés atajos propios de Lexa'
SIST_ATAJOS_FALTA = 'Faltan. Tocá Arreglar y Lexa los pone sin tocar los tuyos.'
SIST_ATAJOS_SIN_HYPR = 'No se encontró configuración de Hyprland'

# --- lexa doctor (CLI) ---
DOC_AUDIO = "Audio"
DOC_WPCTL = "wpctl no responde"
DOC_MIC = "Micrófono por defecto"
DOC_MIC_MUTE = "en mute: Lexa no graba"
DOC_PARLANTE = "Parlante por defecto"
DOC_EN_MUTE = "en mute"
DOC_VOL_CERO = "volumen en 0"
DOC_ACTIVO = "activo"
DOC_APAGADO = "apagado"
DOC_VOZ_HABLAR = "Servicio voz-hablar"
DOC_CONFIG = "Configuración de Lexa"
DOC_ENV = ".env (claves)"
DOC_EXISTE = "existe"
DOC_NO_EXISTE = "no existe"
DOC_MARCA_AVISO = "[aviso]"
DOC_MARCA_FALTA = "[falta]"
DOC_RESUMEN = "{faltan} falta(n), {avisos} aviso(s) de {n} chequeos."
DOC_ARREGLAR = "Arreglar: {msg}"

ERR_MODELO_LOCAL = 'Falta bajar lo que usa Lexa para transcribir en tu compu (~{mb} MB). En Ajustes, abrí la guía y, en Dictado, tocá Bajar modelo. El audio quedó guardado: después reintentá.'
ARR_MODELO_OK = 'Modelo de transcripción local descargado.'
ARR_MODELO_YA = 'El modelo de transcripción local ya está.'
ARR_MODELO_FALLO = 'No se pudo bajar el modelo (¿hay internet y espacio? son ~670 MB). Reintentá más tarde.'
ARR_MODELO_SIN_VENV = 'Primero hay que instalar el dictado. Hacelo en Ajustes › Avanzado y volvé a probar.'
DOC_MODELO = 'Transcripción local de grabaciones'
DOC_MODELO_OK = 'modelo listo (sin internet)'
DOC_MODELO_FALTA = 'falta el modelo (~{mb} MB); lo necesitan las grabaciones aunque dictes con Groq'
DOC_MODELO_SIN_VENV = 'falta hyprwhspr (venv con onnx_asr)'
ARRANQUE_MODELO_FALTA = 'Las grabaciones se transcriben en tu compu y falta el modelo (~670 MB, una sola vez).'
ARRANQUE_MODELO_OK = 'Transcripción local de grabaciones lista.'
ARRANQUE_MODELO_BAJAR = 'Bajar modelo (~670 MB)'
ARRANQUE_GROQ_VS_LOCAL = ('Dictado: con clave de Groq, tu voz se transcribe en la nube de Groq (rápido y gratis con límites; '
                          'el audio sale de tu compu). Sin clave, hyprwhspr puede usar un motor local: sin internet ni costo, '
                          'más lento en compus sin placa de video; se elige en la configuración de hyprwhspr. '
                          'Tus conversaciones siempre se transcriben en tu compu.')
DICTADO_LIMPIEZA_BASICA = ('Sin clave de IA, la limpieza del dictado es la básica: saca muletillas y repeticiones y pone '
                           'mayúscula y punto, pero no corrige ni da formato. Con una clave de IA queda pulido.')
DOC_LIMPIEZA = 'Limpieza del dictado'
DOC_LIMPIEZA_IA = 'con IA ({proveedor})'
DOC_LIMPIEZA_BASICA = 'básica, sin IA: saca muletillas y pone puntuación, no corrige ni da formato'

IDIOMA_ACTUAL = "es"
ARRANQUE_CIUDAD = "Tu ciudad (opcional, para el clima)"
ARRANQUE_CIUDAD_EJ = "Ej.: Córdoba, Argentina"
ARRANQUE_CIUDAD_DET = "Sin ciudad, Lexa te la pide cuando preguntes por el clima. La podés cambiar en Ajustes."
BORRAR_DATOS_DET2 = (
    "Elimina llamadas, notas, tareas, papelera, historial de dictado, gasto, memoria y charlas de Lexa, "
    "frases aprendidas y cachés de voz. No toca el resto de tu carpeta de Obsidian."
)
BORRAR_DATOS_LISTA = 'Se borra: {rutas}'
BORRAR_DATOS_CLAVES = "También borrar mis claves y ajustes"
BORRAR_DATOS_CLAVES_DET = 'Las claves que conectaste (Cerebro, Oído, Voz) y tus ajustes de Lexa. Si no marcás esto, se conservan.'
BORRAR_DATOS_LLAVERO = 'Las claves de Lexa guardadas en el sistema'

# Actualizaciones con un botón
ACT_BANNER = 'Hay una versión nueva de Lexa'
ACT_BOTON = 'Actualizar'
ACT_TIT = 'Actualizar Lexa'
ACT_BAJANDO = 'Bajando…'
ACT_INSTALANDO = 'Instalando…'
ACT_LISTO = 'Listo'
ACT_OK_TIT = 'Lexa se actualizó'
ACT_OK_DET = 'Para usar la versión nueva, reiniciá Lexa.'
ACT_REINICIAR = 'Reiniciar Lexa'
ACT_FALLO_TIT = 'No se pudo actualizar'
ACT_REINTENTAR = 'Reintentar'
ACT_CERRAR = 'Cerrar'
ACT_AVISO_TIT = 'Hay una versión nueva de Lexa'
ACT_AVISO_CUERPO = 'Abrí Lexa y tocá «Actualizar».'
ACT_SW = 'Avisarme cuando haya una versión nueva'
ACT_SW_DET = 'Lexa mira una vez por día. No cambia nada hasta que vos toques «Actualizar».'
ACT_BUSCAR = 'Buscar ahora'
ACT_BUSCANDO = 'Buscando…'
ACT_AL_DIA = 'Lexa está al día.'
ACT_NO_COMPROBO = 'No pude comprobarlo ahora. Probá más tarde.'
ACT_DESARROLLO = 'Esta copia de Lexa se actualiza a mano.'
ACT_VERSION = 'Versión instalada: {v}'
DOC_VERSION = 'Versión de Lexa'
DOC_VERSION_AL_DIA = '{v} (al día)'
DOC_VERSION_NUEVA = '{v} (hay una nueva: {nueva})'
DOC_VERSION_NO = '{v} (no se pudo comprobar)'
DOC_VERSION_DEV = '{v} (copia de desarrollo; se actualiza con git)'

# Aviso al entrar a una llamada y mensaje de seguimiento
AVISO_LLAMADA_TIT = '¿Grabo esta llamada?'
AVISO_LLAMADA_DET = '{app} está usando el micrófono. Si grabás, avisale a la otra persona.'
AVISO_LLAMADA_GRABAR = 'Grabar'
AVISO_LLAMADA_NO = 'Ahora no'
AVISO_LLAMADA_SILENCIAR = 'No preguntar más para {app}'
AVISO_LLAMADA_SW = 'Preguntar si grabo al entrar a una llamada'
AVISO_LLAMADA_SW_DET = 'Cuando otra app usa el micrófono, Lexa pregunta «¿La grabo?». Nunca graba sola.'
AVISO_LLAMADA_MUDA_DET = 'Lexa no pregunta cuando esta app usa el micrófono.'
AVISO_LLAMADA_VOLVER = 'Volver a preguntar'
SEGUIMIENTO_BTN = 'Mail de seguimiento'
SEGUIMIENTO_TIP = 'Mensaje con lo acordado y las tareas, para copiar o abrir en el mail'
SEGUIMIENTO_TIT = 'Mensaje de seguimiento'
SEGUIMIENTO_PISTA = 'Armado con el resumen que ya tenés, sin gastar IA. Nunca se envía solo.'
SEGUIMIENTO_ASUNTO = 'Seguimiento: {titulo}'
SEGUIMIENTO_SALUDO = 'Hola:'
SEGUIMIENTO_INTRO = 'Te paso lo que quedó de «{titulo}».'
SEGUIMIENTO_ACORDADO = 'Lo acordado:'
SEGUIMIENTO_TAREAS = 'Tareas:'
SEGUIMIENTO_CIERRE = 'Si falta algo o entendí algo mal, avisame.'
SEGUIMIENTO_FIRMA = 'Saludos'
SEGUIMIENTO_ABRIR_MAIL = 'Abrir en el mail'
SEGUIMIENTO_CON_IA = 'Redactar con IA'
SEGUIMIENTO_MAIL_ABIERTO = 'Abrí el mensaje en tu programa de mail. Falta poner a quién va.'
SEGUIMIENTO_SIN_MAIL = 'No pude abrir el programa de mail. Copiá el mensaje.'

# Escuchar la grabación y buscar en la transcripción
TIPO_AUDIO = 'Audio de grabación'
AUDIO_DE = 'Audio de «{titulo}»'
ESCUCHAR_PLAY = 'Escuchar'
ESCUCHAR_PAUSA = 'Pausar'
ESCUCHAR_ATRAS = 'Volver 10 segundos'
ESCUCHAR_ADELANTE = 'Adelantar 10 segundos'
ESCUCHAR_ATRAS_BTN = '−10 s'
ESCUCHAR_ADELANTE_BTN = '+10 s'
ESCUCHAR_POSICION = 'Posición del audio'
ESCUCHAR_VELOCIDAD = 'Velocidad'
ESCUCHAR_DESDE = 'Escuchar desde {marca}'
ESCUCHAR_SIN_AUDIO = 'Esta grabación no tiene audio guardado.'
ESCUCHAR_FALTA = 'No encuentro el audio de esta grabación. La transcripción y el resumen siguen acá.'
ESCUCHAR_ROTO = 'El audio de esta grabación está dañado y no se puede escuchar. La transcripción y el resumen siguen acá.'
ESCUCHAR_BORRADO = 'Borraste el audio de esta grabación. La transcripción y el resumen siguen acá.'
ESCUCHAR_RECUPERAR = 'Recuperar audio'
ESCUCHAR_SIN_PROGRAMA = 'Para escuchar falta un programa de audio del sistema. Instalalo con: {comando}'
ESCUCHAR_NO_ARRANCA = 'No pude reproducir el audio. Revisá que el sonido de la compu funcione y probá de nuevo.'
ESCUCHAR_SOLO_YO = 'Solo está el audio de tu micrófono.'
ESCUCHAR_SOLO_OTRA = 'Solo está el audio de la otra parte.'
ESCUCHAR_INCOMPLETO = 'La grabación se cortó: puede faltar el final del audio.'
ESCUCHAR_GRABANDO = 'Mientras grabás una llamada no se puede escuchar otra.'
ESCUCHAR_CORTADO_GRAB = 'Pausé el audio porque empezó una grabación.'
AUDIO_OCUPA = 'Audio: {tam}'
AUDIO_BORRAR_AYUDA = 'Si solo querés liberar espacio ({tam}), borrá el audio: el texto y el resumen se quedan.'
AUDIO_BORRAR_BTN = 'Solo el audio'
AUDIO_BORRAR_TODO = 'Borrar todo'
AUDIO_RECUPERADO = 'Audio recuperado'
AUDIO_NO_RECUPERA = 'No pude recuperar el audio.'
BUSCAR_TRANS = 'Buscar en la transcripción'
BUSCAR_TRANS_N = '{i} de {n}'
BUSCAR_TRANS_NADA = 'Sin resultados'
BUSCAR_TRANS_ANT = 'Anterior'
BUSCAR_TRANS_SIG = 'Siguiente'
BUSCAR_TRANS_CERRAR = 'Cerrar la búsqueda'

PREG_TIT = 'Preguntale a la conversación'
PREG_HECHAS = 'Lo que preguntaste'
PREG_PLACEHOLDER = 'Preguntá lo que quieras: ¿qué quedó para mí?'
PREG_BTN = 'Preguntar'
PREG_AVISO = 'Lo que se dijo va como texto a la IA que elegiste. El audio nunca sale de tu compu.'
PREG_BUSCANDO = 'Buscando en la transcripción…'
PREG_IR = 'Ir a este momento'
PREG_IR_TIP = 'Escuchar desde {hora}'
PREG_BORRAR_TIP = 'Borrar esta pregunta'
PREG_BORRAR_TODAS = 'Borrar todas'
PREG_BORRADA = 'Pregunta borrada'
PREG_BORRADAS = 'Preguntas borradas'
PREG_RECORTADA = 'La transcripción es larga: se usó la parte más cercana a tu pregunta.'
PREG_SIN_RESPALDO = 'No encontré respaldo en la transcripción para responder esto.'
PREG_NO_DICE = 'La transcripción no lo dice.'
PREG_CITA_VIEJA = 'La transcripción cambió desde esta respuesta y la frase citada ya no está. Volvé a preguntar.'
PREG_VACIA = 'Escribí una pregunta primero.'
PREG_SIN_TRANS = 'Esta grabación todavía no tiene transcripción para consultar.'
PREG_ERR_KEY = 'Para preguntar hace falta conectar una IA. Hay una gratis.'
PREG_ABRIR_CLAVES = 'Conectar una IA'
PREG_ERR_GUARDAR = 'Llegó la respuesta pero no la pude guardar. Probá de nuevo.'
PREG_ERR_TOPE = 'Llegué al presupuesto mensual de la API, así que no puedo responder ahora.'
PREG_ERR_RED = 'No pude consultar a la IA: sin conexión o error del proveedor. Probá de nuevo en un rato.'
PREG_ERR_FORMATO = 'La IA contestó algo que no pude leer. Probá de nuevo.'

# Quién habla: voces separadas en local, con nombre
VOZ_YO = 'Yo'
VOZ_OTRA = 'Otra persona'
VOZ_OTRA_N = 'Otra persona {n}'
VOZ_TIP = 'Cambiar el nombre o unir con otra voz'
VOZ_POP_TIT = 'Nombre de esta voz'
VOZ_PLACEHOLDER = 'Nombre'
VOZ_GUARDAR = 'Guardar'
VOZ_UNIR_TIT = 'Es la misma persona que'
VOZ_UNIR_TIP = 'Unir con {nombre}'
VOZ_RENOMBRADA = '{viejo} ahora es {nuevo}'
VOZ_UNIDAS = '{viejo} y {nuevo} ahora son la misma voz'
VOZ_VACIO = 'Escribí un nombre.'
VOCES_BTN = 'Distinguir personas'
VOCES_TIP = 'Vuelve a escuchar el audio en tu computadora y distingue a cada persona. No usa la IA: el resumen y las tareas quedan como están.'
VOCES_SEPARANDO = 'Separando voces…'
VOCES_FALTA = 'Hace falta bajar un modelo de {mb} MB.'
VOCES_BAJAR_BTN = 'Bajar y separar'
VOCES_BAJANDO = 'Bajando el modelo de voces… {pct} %'
VOCES_LISTO_1 = 'Encontré una sola voz por pista.'
VOCES_LISTO_N = 'Encontré {n} voces. Tocá un nombre para cambiarlo.'
VOCES_ESPERA = 'Esperá a que termine la transcripción en curso.'
VOCES_OCUPADO = 'Esperá a que termine de separar las voces.'
VOCES_SIN_AUDIO = 'Esta grabación ya no tiene el audio, así que no se pueden separar las voces.'
VOCES_SIN_MOTOR = 'Para separar voces primero hay que instalar el dictado, en Ajustes › Avanzado.'
VOCES_ERR_RED = 'No pude bajar el modelo de voces (27 MB). Revisá la conexión y probá de nuevo.'
VOCES_ERR_DISCO = 'No pude guardar el modelo de voces: revisá el espacio en disco.'
VOCES_ERR = 'No pude separar las voces. La transcripción quedó como estaba.'
VOCES_SIN_VOZ = 'No se oyó voz en el audio. La transcripción quedó como estaba.'
DOC_VOCES = 'Separar voces (local)'
DOC_VOCES_OK = 'modelo listo (sin internet)'
DOC_VOCES_FALTA = 'falta el modelo de voces (~{mb} MB); sin él las grabaciones quedan en Yo / Otra persona'
DOC_VOCES_SIN_MOTOR = 'falta el motor local (hyprwhspr)'
ARR_VOCES_OK = 'Modelo de voces descargado.'
ARR_VOCES_YA = 'El modelo de voces ya está.'
ARR_VOCES_FALLO = 'No se pudo bajar el modelo de voces (~27 MB). Reintentá más tarde.'

# --- Píldora: aviso, Marcar, en vivo y preguntar en vivo -----------------------------------
PILDORA_AVISO = 'Avisá que estás grabando'
PILDORA_TIP = 'Tocá para ver lo que se dice'
PILDORA_CANCELAR = 'Cancelar sin guardar'
GRAB_CANCELADA = 'Grabación cancelada'
PILDORA_MARCAR = 'Marcar'
PILDORA_MARCADA = 'Marcado en {marca}'
PILDORA_SIN_SESION = 'No hay grabación en curso para marcar.'
VIVO_SW = 'Transcribir en vivo mientras grabás'
VIVO_SW_DET = 'Muestra el texto en la píldora. Usa un poco de CPU en segundo plano; la transcripción final no cambia.'
VIVO_ESPERANDO = 'Escuchando… el texto aparece en unos segundos.'
VIVO_MEMORIA = "Usa unos 1,75 GB de memoria mientras grabás. Se aplica desde la próxima grabación."
VIVO_APAGADO = 'La transcripción en vivo está apagada (Ajustes).'
VIVO_QUE_DIJO = '¿Qué dijo?'
VIVO_QUE_CONTESTO = '¿Qué contesto?'
VIVO_PREGUNTAR = 'Preguntar'
VIVO_PREG_PH = 'Preguntá algo'
VIVO_PENSANDO = 'Pensando…'
VIVO_SIN_TEXTO = 'Todavía no hay texto de los últimos minutos.'
VIVO_PRIVACIDAD = ('Para responder, se manda a la IA que conectaste el texto de los últimos 5 minutos. '
                   'El audio nunca sale de tu compu.')
VIVO_PROMPT_RECAP = ('Resumí en 3 o 4 viñetas cortas lo último que se dijo en la llamada. '
                     'Solo lo que surge de la transcripción; si algo no se entiende, decilo.')
VIVO_PROMPT_CONTESTO = ('Sugerí una respuesta corta (2 o 3 oraciones, en primera persona) para contestar '
                        'lo último que se dijo. Sin datos inventados; si falta contexto, decilo.')

# ---- Grabaciones: diccionario, calidad, notas rápidas, filtros, tareas ----
NOTA_RAPIDA = "Grabar una nota de voz"
NOTA_RAPIDA_TIT = "Nota rápida"
NOTA_RAPIDA_TIP = "Grabá una nota de voz corta. Solo se escucha tu micrófono."
NOTA_RAPIDA_GRABANDO = "Grabando la nota… tocá de nuevo para terminar"
NOTA_RAPIDA_TRANS = "Transcribiendo la nota…"
NOTA_RAPIDA_VACIA = "No se escuchó nada. Probá de nuevo y hablá más cerca del micrófono."
NOTA_RAPIDA_LISTA = "Nota guardada en Notas de voz."
NOTA_TIPO_IDEA = "Idea"
NOTA_TIPO_PENDIENTE = "Pendiente"
NOTA_TIPO_MAIL = "Mail"
NOTA_DICTAR = "Dictar"
NOTA_DICTAR_TIP = "Dictar con el micrófono"
NOTA_DICTANDO = "Escuchando… tocá de nuevo para terminar"
NOTA_DICTADO_LISTO = "Texto agregado."
GRAB_FILTRO_TODAS = "Todas"
GRAB_FILTRO_LLAMADAS = "Llamadas"
GRAB_FILTRO_NOTAS = "Notas"
GRAB_FILTRO_PENDIENTES = "Con tareas"
GRAB_CALIDAD_TAG = "Audio confuso"
GRAB_CALIDAD_TIP = "Hay partes que no se entienden bien en la transcripción. Revisala antes de confiar."
TRANS_VER = "Ver transcripción"
TRANS_OCULTAR = "Ocultar transcripción"
DICC_TIT = "Corregir una palabra"
DICC_MAL = "Como se escuchó"
DICC_BIEN = "Como se escribe"
DICC_GUARDAR = "Guardar en el diccionario"
DICC_OK = "Listo. La próxima vez se escribe así."
DICC_ERR = "No pude guardar esa palabra."
DICC_VACIO = "Escribí las dos palabras."
TRANS_PLEGAR_TIP = "Mostrar u ocultar la transcripción"
TRANS_MENU_TIP = "Más opciones de la transcripción"
TAREA_RECORDAR = "Recordarme"
TAREA_RECORDAR_TIP = "Elegí cuándo te avisamos. No se crea nada hasta que elijas."
TAREA_OP_MANANA = "Mañana 9:00"
TAREA_OP_HORA = "En 1 hora"
TAREA_OP_ELEGIR = "Elegir…"
TAREA_OP_TAREAS = "Agregar a Tareas"
TAREA_OP_VOLVER = "Volver"
TAREA_ELEGIR_HORA = "Hora"
TAREA_ELEGIR_OK = "Recordarme"
TAREA_CUANDO_HOY = "hoy a las {h}"
TAREA_CUANDO_MANANA = "mañana a las {h}"
TAREA_CUANDO_FECHA = "el {d}/{m} a las {h}"
TAREA_RECORDADA = "Te lo recuerdo {cuando}."
TAREA_AGENDADA = "Agregada a Tareas para mañana."
TAREA_PASADA = "Esa fecha y hora ya pasaron. Elegí otra."
TAREA_ERR = "No pude crear eso. Probá de nuevo."

NOTA_RAPIDA_OCUPADO = "Ya hay una grabación en curso. Esperá a que termine."
NOTA_TERMINAR_CORTO = "Terminar nota"
NOTA_RAPIDA_TRANS_CORTO = "Transcribiendo…"
NOTA_TERMINAR = "Terminar"
NOTA_RAPIDA_ERR = "No pude guardar la nota. Probá de nuevo."

# Estados de Grabaciones: qué pasa + una sola acción que lo arregla.
GRAB_PRIMERA_VEZ = "Acá aparecen tus conversaciones grabadas."
GRAB_VACIO_FILTRO = "No hay grabaciones en «{filtro}»."
GRAB_VACIO_BUSCA = "No encontré «{q}»."
GRAB_VER_TODAS = "Ver todas"
GRAB_BORRAR_BUSCA = "Borrar búsqueda"
GRAB_SIN_KEY = 'Para resumir y preguntar hace falta conectar una IA. Hay una gratis. El texto de la conversación ya quedó guardado.'
GRAB_RESUMEN_FALLO = "No se pudo resumir. La transcripción quedó guardada."
GRAB_PROCESO_FALLO = "No se pudo transcribir esta grabación. El audio quedó guardado."
GRAB_REINTENTAR = "Reintentar"
GRAB_SIN_MODELO = "Falta el modelo para transcribir en tu compu (~670 MB). El audio quedó guardado."
GRAB_MIC_NO = "No encuentro un micrófono conectado. Conectalo y reintentá."
GRAB_REVISAR_MIC = "Revisar micrófono"
GRAB_MIC_OCUPADO = "El micrófono está en uso por otra grabación de llamada. Terminá esa y reintentá."
NOTA_SIN_KEY = 'Para ordenar la nota hace falta conectar una IA. Hay una gratis.'


# Grabaciones, versión simple: pestañas, Compartir y a quién le toca cada tarea.
GRAB_COPIAR = "Copiar texto"
GRAB_IA_BTN = "Copiar para mi IA"
GRAB_IA_COPIADO = "Copiado. Pegalo en ChatGPT, Claude o la IA que uses."
GRAB_IA_INTRO = ("Te paso una conversación que grabé ({fecha}). Está transcripta sola: puede tener errores. "
                 "Leela y esperá mi pregunta.")
PREG_ABRIR = "Preguntarle a Lexa"
GRAB_COPIADO = "Copiado. Pegalo donde quieras."
GRAB_GUARDAR_COMO = "Guardar {fmt}"
GRAB_TAMBIEN_PEND = "También quedó pendiente"
GRAB_MIS_NOTAS_AYUDA = "Lo que escribas acá le da contexto a Lexa: lo usa para ordenar el resumen."
GRAB_TRANS_AYUDA = "Tocá la hora de una frase para escucharla desde ahí."
GRAB_NOTA_SUB = "Solo tu voz. Para guardar una idea sin escribirla."
GRAB_NOTA_TERMINAR = "Terminar la nota"
GRAB_NOTA_ESCUCHO = "Te escucho. Tocá acá cuando termines."
GRAB_NOTA_ESPERA = "Aparece en la lista en unos segundos."
GRAB_TERMINAR = "Terminar y guardar"
GRAB_EN_CURSO_SUB = "Al terminar, Lexa hace el resumen y las tareas."
GRAB_NIVEL_TIP = "Se mueve cuando tu micrófono te escucha"
GRAB_MARCAR = "Marcar momento"
GRAB_MARCAR_TIP = "Lo que se está diciendo es importante: Lexa lo destaca en el resumen"
GRAB_MARCAR_NO = "No pude marcar: la grabación recién empieza o ya terminó."
GRAB_FILA_PROCESO = "Escribiendo el resumen…"
GRAB_FILA_TAREA = "1 tarea"
GRAB_FILA_TAREAS = "{n} tareas"
GRAB_LEER_TODO = "Leer todo lo que se dijo"
GRAB_VOLVER_RESUMEN = "‹  Resumen"
GRAB_AGREGAR_NOTA = "Agregar una nota"
GRAB_CALIDAD_CLARO = "Se escuchó mal. Acercá el micrófono la próxima vez."
GRAB_VACIO_NOTAS = "Acá aparecen tus notas de voz."
GRAB_VACIO_NOTAS_DET = "Tocá el botón de arriba y decí tu idea. Lexa la escribe por vos."
GRAB_VOLVER = "‹  Conversaciones"
GRAB_VOLVER_NOTAS = "‹  Notas de voz"
GRAB_CONVERSACION = "Lo que se dijo"
GRAB_DICHO_VACIO = "Todavía no hay texto de esta conversación."
GRAB_HACER = "Qué hay que hacer"
GRAB_PUNTOS = "Puntos principales"
GRAB_ACUERDOS = "Acuerdos"
GRAB_ARREGLAR = "Arreglar el texto"
GRAB_SIN_TITULO = "Conversación"
GRAB_OFRECE = "Lexa puede escribirte el resumen y las tareas. Le manda el texto a tu IA; el audio no sale de tu compu."
GRAB_RESUMIR = "Hacer el resumen"
GRAB_RESUMIR_SIEMPRE = "Resumir siempre"
GRAB_RESUMIR_UNA = "Solo esta vez"
GRAB_PASOS_TIT = "Cómo funciona"
GRAB_PASOS = (
    ("Tocá Grabar conversación", "Funciona con Zoom, Meet, WhatsApp o cualquier app. Avisá que grabás."),
    ("Hablá normal", "Si algo importa, tocá Marcar momento."),
    ("Tocá Terminar y guardar", "Acá aparecen el resumen, las tareas y todo lo que se dijo."),
)
GRAB_TOCA_YO = "Te toca a vos"
GRAB_TOCA_OTRO = "Le toca a {quien}"
GRAB_TOCA_OTRA = "Le toca a la otra persona"


# --- Ajustes simples ---
ABRIR = 'Abrir'
NUNCA = 'Nunca'
CONFIGURAR = 'Configurar'
LIMITES = 'Límites'
N_MIN = '{n} min'
N_SEG = '{n} s'
N_HORAS = '{n} h'
GENERAL_SUB = 'Cómo se ve Lexa y cuándo te avisa.'
ANIMACIONES = 'Animaciones'
ANIMACIONES_DET = 'Suaves deja solo el paso entre páginas.'
ANIM_TODAS = 'Todas'
ANIM_SUAVES = 'Suaves'
ANIM_NINGUNA = 'Ninguna'
VOZ_SUB = 'Cómo suena cuando te contesta.'
VOZ_CUAL = 'Voz'
VOZ_CUAL_DET = 'La natural suena como una persona. La de tu compu anda sin internet.'
VOZ_COMPU = 'De tu compu'
VOZ_NATURAL = 'Natural'
VOZ_VELOCIDAD = 'Velocidad'
VOZ_LENTA = 'Lenta'
VOZ_NORMAL = 'Normal'
VOZ_RAPIDA = 'Rápida'
VOZ_PROBALA = 'Probala'
VOZ_PRUEBA = 'Hola, soy Lexa. Así sueno cuando te contesto.'
VOZ_ESCUCHAR = 'Escuchar'
DICTADO_AJ_SUB = 'Hablás y se escribe solo.'
IDIOMA_FILA_DET = 'Automático respeta el idioma en que hablaste.'
IDIOMA_CORTO_AUTO = 'Automático'
IDIOMA_CORTO_EN = 'Inglés'
TUS_PALABRAS = 'Tus palabras'
DICC_AJ_DET = 'Nombres y palabras que querés que escriba bien.'
SNIP_AJ_DET = 'Decís una frase corta y escribe una larga.'
ESTILOS_AJ_DET = 'Cómo escribe en cada app: más formal o más suelto.'
GRAB_AJ_SUB = 'Reuniones, clases y llamadas grabadas.'
CAL_AJ_SUB = 'De dónde salen tus eventos y qué hace Lexa con ellos.'
ATAJOS_SUB = 'Tocá una tecla para cambiarla.'
ATAJO_HABLAR = 'Hablar con Lexa'
ATAJO_HABLAR_DET = 'Le das una orden por voz.'
ATAJO_DICTAR = 'Dictar'
ATAJO_DICTAR_DET = 'Escribe lo que decís donde tengas el cursor.'
ATAJO_COMANDO_DET = 'Elegís un texto y decís qué hacerle.'
ATAJOS_GLOBALES = 'Desde cualquier programa'
ATAJOS_TAREAS = 'Dentro de la lista de tareas'
CON_IA = 'Cerebro'
CON_IA_DET = 'La inteligencia artificial que entiende lo que pedís, charla y resume. Elegís cuál: Gemini (gratis), Claude, ChatGPT u otra.'
CON_GROQ = 'Oído'
CON_GROQ_DET = 'Pasa tu voz a texto para dictar y grabar conversaciones. Con Groq es gratis para empezar.'
CON_XAI = 'Voz de Lexa'
CON_XAI_DET = 'Para que Lexa hable como una persona (xAI o ElevenLabs, pagos). Sin esto usa la voz de tu compu, gratis.'
CON_CAL = 'Calendario'
CON_CAL_DET = 'Lexa ve tus eventos y te avisa antes. Gratis.'
CON_CAL_LINK = 'por link'
CON_CAL_MAS = 'Más opciones'
CON_TODO = 'Lexa tiene todo lo que necesita.'
CON_FALTA_UNA = 'Falta una conexión para que Lexa ande completa.'
CON_FALTAN = 'Faltan {n} conexiones para que Lexa ande completa.'
CON_CONECTADO = 'Conectado · {con}'
CON_FALTA = 'Falta conectar'
CON_OPCIONAL = 'Opcional'
CON_CAMBIAR = 'Cambiar'
CON_GASTO = 'Gasto'
CON_PASO_IA = 'Elegí cuál usar'
CON_PASO_CAL = 'Elegí cuál usás'
CON_PASO_CLAVE = 'Creá tu clave en {nombre}'
CON_PASO_LINK = 'Copiá el link de tu calendario en {nombre}'
CON_PASO_PEGAR = 'Pegala acá'
CON_PASO_PEGAR_LINK = 'Pegalo acá'
CON_PEGA_LINK = 'Pegá el link acá'
CON_ABRIR = 'Abrir {nombre}'
CON_SE_PRUEBA = 'Se prueba sola y queda guardada solo en esta compu.'
CON_LISTO = '{nombre} conectado. Ya podés usarlo.'
CON_DESCONECTAR = 'Desconectar'
CON_DESCONECTADO = 'Desconectado.'
CON_SIGUE = 'La saqué de Lexa, pero sigue puesta en otro lugar de tu compu.'
CON_QUITAR_TIT = '¿Desconectar {nombre}?'
CON_QUITAR_CLAVE = 'Se borra la clave de esta compu. Para volver a conectar vas a tener que pegarla de nuevo.'
CON_QUITAR_CAL = 'Lexa deja de ver tus eventos. Tu calendario no cambia.'
IA_DATO_GEMINI = 'Gratis · recomendada'
IA_DATO_CLAUDE = 'Paga · muy buena calidad'
IA_DATO_OPENAI = 'Paga por uso'
IA_DATO_OPENROUTER = 'Muchas IA en una cuenta'
CAL_PASOS_GOOGLE = ('A la izquierda, tocá el nombre de tu calendario.', 'Bajá hasta «Dirección secreta en formato iCal» y copiala.')
CAL_PASOS_OUTLOOK = ('Entrá en Configuración › Calendario › Calendarios compartidos.', 'En «Publicar un calendario», publicalo y copiá el link ICS.')
CAL_PASOS_ICLOUD = ('Tocá el ícono de compartir al lado de tu calendario.', 'Marcá «Calendario público» y copiá el link.')
PRIV_SUB = 'Qué sale de tu compu y qué no.'
PRIV_SALE = 'Va a {a}'
PRIV_NO_SALE = 'No sale'
PRIV_SI_PEDIS = 'Solo si pedís'
PRIV_VOZ = 'Tu voz'
PRIV_VOZ_DET = 'Al dictar o charlar, para pasarla a texto.'
PRIV_TEXTO = 'Lo que le pedís'
PRIV_TEXTO_DET = 'El texto va a la IA que conectaste.'
PRIV_PEDIDO = 'Pantalla, correos y conversaciones'
PRIV_PEDIDO_DET = 'Cuando lo pedís, o al terminar una conversación si prendiste el resumen automático.'
PRIV_XAI_DET = 'El texto que Lexa lee en voz alta.'
PRIV_VERSION = 'Buscar versiones nuevas'
PRIV_VERSION_DET = 'Una pregunta por día. Se apaga en General.'
PRIV_BORRAR = 'Borrar'
AVANZADO_SUB = 'Para revisar o arreglar algo. Lexa anda bien sin tocar nada de acá.'
REVISAR = 'Revisar ahora'
REVISAR_TIT = 'Revisar que todo ande'
REVISAR_DET = 'Si algo falla, al lado aparece cómo arreglarlo.'
REVISADO = 'Revisado'
TECNICAS = 'Opciones técnicas'
TEC_IA = 'Modelo o servidor de IA propio'
TEC_IA_DET = 'Elegir otro modelo o usar una IA instalada en tu compu.'
TEC_CAL = 'Calendario con más opciones'
TEC_CAL_DET = 'Cuenta de Google, archivo de calendario y resumen del día.'


# --- Claves propias, para cualquiera ---
CON_EMPEZAR_TIT = 'Empezá gratis, en unos minutos'
CON_EMPEZAR_DET = 'Lexa no trae claves: cada persona usa las suyas. Te llevo paso a paso por las dos que hacen falta, las dos gratis para empezar.'
CON_EMPEZAR = 'Empezar gratis'
CON_QUE_ES = '¿Qué es una clave?'
CON_QUE_ES_DET = 'Para qué sirve, cuánto cuesta y quién la ve.'
CON_VER = 'Ver'
CON_ENTENDIDO = 'Entendido'
CON_QUE_ES_PARTES = (('Es como una contraseña', 'La crea el servicio (Gemini, Groq…) para que Lexa pueda usarlo en tu nombre. En esas páginas aparece como «API key».'), ('Cuánto cuesta', 'Gemini y Groq son gratis para empezar, con un límite de uso. Claude, ChatGPT, xAI y ElevenLabs se pagan aparte, según lo que uses. A Lexa no le pagás nada por esto.'), ('Quién la ve', 'Se guarda solo en esta compu. Lexa la usa únicamente con el servicio que la creó.'), ('Cuidala', 'No se la pases a nadie. Si se te escapa, borrala en la página donde la creaste y hacé otra.'))
CON_PEGAR = 'Pegar'
CON_CARGAR_SALDO = 'Cargar saldo'
CON_NADA_COPIADO = 'Todavía no copiaste nada. Copiá la clave en la página y volvé a tocar Pegar.'
CON_NADA_LINK = 'Todavía no copiaste nada. Copiá el link en la página y volvé a tocar Pegar.'
CON_RECORTADA = 'Esa clave está cortada: la página muestra solo una parte. Creá una nueva y copiala con el botón de copiar.'
CON_NO_PARECE = 'Eso no parece una clave. Es un texto largo, sin espacios, que da la página.'
CON_ES_DE_OTRO = 'Esa clave es de {nombre}. Cerrá acá y pegala en «{bloque}».'
CON_LISTO_SALDO = '{nombre} conectado, pero la cuenta no tiene saldo. Cargá un poco para que conteste.'
CON_TODO_LISTO = 'Listo: Lexa ya te escucha y te entiende.'
CON_DESPUES = 'Más tarde'
CON_YA_CARGUE = 'Ya cargué'
CON_EST_CLAVE = 'La clave no anda'
CON_EST_SALDO = 'Sin saldo'
CON_EST_LIMITE = 'Límite por ahora'
CON_PROB_CLAVE = 'Tu clave de {nombre} dejó de funcionar. Creá una nueva y pegala: tarda un minuto.'
CON_PROB_SALDO = 'Tu cuenta de {nombre} se quedó sin saldo. Cargale un poco y listo; la clave sigue siendo la misma. También podés elegir otra IA.'
CON_PROB_LIMITE = 'Llegaste al límite de {nombre} por ahora. Se arregla solo en un rato.'


def quien_hace(nombre, es_yo=False):
    """«Te toca a vos» / «Le toca a Otra persona»: dice qué significa la etiqueta, no solo un nombre."""
    if es_yo:
        return GRAB_TOCA_YO
    if str(nombre or "").strip().lower() == VOZ_OTRA.lower():
        return GRAB_TOCA_OTRA
    return GRAB_TOCA_OTRO.format(quien=nombre)


# Números por período
PERIODO = {"hoy": "Hoy", "semana": "Semana", "mes": "Mes"}
PERIODO_LARGO = {"hoy": "hoy", "semana": "esta semana", "mes": "este mes"}
VS_PERIODO = {"hoy": "{signo}{cifra} vs ayer a esta hora", "semana": "{signo}{cifra} vs semana pasada", "mes": "{signo}{cifra} vs mes pasado"}
TUS_NUMEROS = "Tus números"
KPI_PALABRAS_DICT = "Palabras dictadas"
KPI_DICTADOS = "Dictados"
KPI_ORDENES = "Órdenes"
PALABRAS_CADA_UNO = "{n} palabras cada uno"
SIN_DICTADOS = "sin dictados aún"
AHORRO_SIN_MEDIR = "se mide desde tu próximo dictado"
AHORRO_RITMO = "a tu ritmo: {n} palabras/min"
N_DE_M = "{n} de {m}"
ORDENES_SUELTAS = "órdenes sueltas, sin la charla"
SOLO_CHARLA = "en charla no se mide"
HORA_RANGO = "{a} a {b} h"
SIN_USO = "sin uso aún"
AHORRO_DET = "vs escribir a {n} palabras/min"
GRAB_N_CUANTAS = "Grabaciones"
ULTIMOS_7 = "Últimos 7 días"


def de_ordenes(n):
    if IDIOMA_ACTUAL == "en":
        return "of 1 command" if n == 1 else f"of {n} commands"
    return "de 1 orden" if n == 1 else f"de {n} órdenes"


def usos_a_hora(n):
    if IDIOMA_ACTUAL == "en":
        return "1 use, dictation included" if n == 1 else f"{n} uses, dictation included"
    return "1 uso, con el dictado" if n == 1 else f"{n} usos, con el dictado"


# Uso y gasto
GASTO_TIT = "Gasto de este mes"
GASTO_DE_TOPE = "{usd} de {tope} USD"
GASTO_MENOS = "menos de 0,01 USD"
GASTO_RITMO = "Hoy {hoy}. A este ritmo, el mes cierra en {proy}."
GASTO_IA_DET = "Lo que informó cada respuesta, a su precio oficial"
GASTO_GROQ = "Groq · oírte"
GASTO_GROQ_DET = "Audio medido a precio de lista. Con cuenta gratis no pagás."
GASTO_XAI = "xAI · voz de Lexa"
GASTO_XAI_DET = "Letras leídas a precio de lista. Se cuenta desde el {dia}."
GROQ_GRATIS = "Si tu cuenta de Groq es gratis, poné 0 por hora."


def fecha_corta(iso):
    """'2026-12-24' → '24 dic' / 'Dec 24'."""
    mes = MESES_CORTO[int(iso[5:7]) - 1]
    return f"{mes} {int(iso[8:10])}" if IDIOMA_ACTUAL == "en" else f"{int(iso[8:10])} {mes}"

CON_CLAVE_DE = "Clave de {nombre}"
PRESU_OTRO = "Otro…"
PRESU_OTRO_TIT = "Tu propio tope"
PRESU_OTRO_DET = "Cuántos dólares por mes puede gastar Lexa como máximo."
PRESU_OTRO_CAMPO = "Monto en USD, por ejemplo 15"

BORRAR_VER_ARCHIVOS = "Ver archivos"
BORRAR_QUE = "Conversaciones, notas, tareas, papelera, dictados, gasto, lo que Lexa recuerda y aprendió."
BORRAR_QUE_CLAVES = "Además: tus claves y tus ajustes."
RESUMEN_GRUPO = "Resumen del día"

CON_CAL_SOLA = "Copiá el link y volvé a Lexa: se conecta sola. O tocá Pegar."

CLAVE_PASOS_ELEVEN = "Es opcional: le da a Lexa una voz más natural. Tiene un plan gratis con límite; lo demás se paga.\n\n1. Abrí la página y creá una cuenta.\n2. En Voices, agregá a tu cuenta una voz que hable español.\n3. En API Keys creá una clave que pueda usar Text to Speech y leer Voices.\n4. Copiala, pegala en Lexa y tocá Conectar."
CLAVE_ELEVEN_CORTA = "La clave de ElevenLabs es muy corta"
CON_PASO_VOZ = "Elegí qué voz usar"
GASTO_ELEVEN = "ElevenLabs · voz de Lexa"
BARRA_ENTENDI = "Entendí: {que}"
BARRA_DESHECHO = "Listo, lo deshice."
BARRA_DESHACER_TIP = "Vuelve atrás lo que cambió esta orden. Las ventanas que abrió quedan abiertas."



# --- Conexiones para cualquiera, y lo que Lexa aprende sola ---
AJUSTES_CAT_APRENDE = 'Lo que aprende'
APRENDE_SUB = 'Cuanto más usás a Lexa, mejor te entiende. Aprende sola, sin que hagas nada, y acá ves todo lo que aprendió.'
APRENDE_CORRIGIO = 'Lo que corrigió sola'
APRENDE_CORRIGIO_DET = 'Cuando una orden sale mal, de noche la repasa y la arregla para la próxima. Si se equivocó, tocá Deshacer.'
APRENDE_LEYENDO = 'Leyendo…'
APRENDE_PALABRAS = 'Palabras que aprendió a escribir'
APRENDE_PALABRAS_DET = 'Nombres que usás seguido, para que el dictado los escriba bien.'
APRENDE_PALABRAS_VACIO = 'Todavía ninguna. Se suman solas cuando repetís un nombre varios días.'
APRENDE_ENSENAR = 'Enseñarle vos'
PRIV_APRENDE_DET = 'Todo lo que aprendió, para verlo o borrarlo.'
CON_COMPU = 'Tu compu'
CON_NOTAS = 'Tus notas'
CON_QUEDA = 'Desconectado. Ahora se usa {nombre}.'
CON_PASO_OIDO = 'Elegí quién te escucha'
CON_YA_TENES = 'Lexa ya tiene tu clave de {nombre}'
CON_USAR_ESA = 'Usar esa'
CON_OTRA_CLAVE = 'Poner otra'
CAL_OTRO = 'Otro'
CAL_PASO_OTRO = 'Copiá el link de tu calendario'
CAL_PASOS_OTRO = ('En la página de tu calendario buscá «Compartir», «Exportar» o «Suscribirse».', 'Copiá el link. Suele terminar en .ics.')
OIDO_PASOS_ELEVEN = 'Pasa tu voz a texto. Tiene un plan gratis con límite; lo demás se paga.\n\n1. Abrí la página y creá una cuenta.\n2. En API Keys creá una clave que pueda usar Speech to Text.\n3. Copiala, pegala en Lexa y tocá Conectar.'
COMPU_IA_DET = 'Gratis y privado: nada sale de tu compu. Necesita una compu potente y contesta más lento.'
COMPU_OIDO_DET = 'Gratis y sin internet: tu voz no sale de tu compu. Puede tardar un poco más y errar más palabras.'
COMPU_VOZ_DET = 'Gratis y sin internet. Suena menos natural.'
COMPU_USAR = 'Usar tu compu'
COMPU_BAJAR_OIDO = 'Bajar y usar (670 MB)'
COMPU_BAJANDO = 'Bajando… puede tardar unos minutos. No cierres Lexa.'
COMPU_SIN_DICTADO = 'Primero hay que instalar el dictado.'
COMPU_SIN_VOZ = 'Primero hay que instalar la voz de la compu.'
COMPU_IR_ESTADO = 'Ver cómo instalarlo'
OLLAMA_BUSCANDO = 'Buscando Ollama en tu compu…'
OLLAMA_CERRADO = 'Se usa con Ollama, un programa gratis. No lo encontré abierto: instalalo o abrilo y buscá de nuevo.'
OLLAMA_SIN_MODELO = 'Ollama está abierto, pero sin ningún modelo. Bajá uno (por ejemplo, llama3.2) y buscá de nuevo.'
OLLAMA_BUSCAR = 'Buscar de nuevo'
OLLAMA_MODELO = 'Modelo'
DICTADO_QUIEN = 'Quién te escucha'
VOZ_OTRA_CON = 'Conectar otra'
GASTO_OIDO_OPENAI = 'OpenAI · escucharte'
GASTO_OIDO_ELEVEN = 'ElevenLabs · escucharte'
GASTO_OIDO_DET = 'Audio medido, a precio de lista. Se cuenta desde el {dia}.'

# Estilos del dictado, prioridades y Agenda sin conectar, sin palabras técnicas
ESTILO_NOMBRE = {"mail": "Formal", "chat": "Suelto", "terminal": "En una línea", "codigo": "Tal cual", "normal": "Normal"}
ESTILO_APPS = {
    "title:nvim|neovim|(^| )vim( |$)": ("Neovim y Vim", "Editores de código en la terminal."),
    "class:code|cursor|codium|code-oss|vscodium": ("VS Code y Cursor", "Programas para escribir código."),
    "class:thunderbird|evolution|geary": ("Programas de correo", "Thunderbird, Evolution y Geary."),
    r"title:proton\.me|mail\.google|gmail|outlook\.live|mail\.proton": ("Correo en el navegador", "Gmail, Outlook y Proton Mail."),
    "class:discord|telegram|slack|signal|element": ("Chats", "Discord, Telegram, Slack, Signal y Element."),
    r"title:whatsapp|web\.whatsapp": ("WhatsApp", "En el navegador o en su ventana."),
    "class:kitty|alacritty|foot|konsole|ghostty|wezterm|terminal|xterm": ("Terminal", "Para escribir comandos."),
    "*": ("Todo lo demás", "Cualquier app que no esté en esta lista."),
}
ESTILO_TUYA = "La agregaste vos."
ESTILO_OTRA = "Agregar otra app"
ESTILO_OTRA_DET = "Escribí su nombre como aparece en la ventana. También sirve el nombre de una página."
ESTILO_APP_EJ = "Por ejemplo: Notion"
SNIP_DECIS = "Cuando digo"
SNIP_ESCRIBE = "Se escribe"
PRIO_NOMBRE = {"p1": "Urgente", "p2": "Normal", "p3": "Sin apuro"}
TAREA_MARCAR = "Marcar como hecha"
TAREA_DESMARCAR = "Marcar como pendiente"
CAL_VACIO_TIT = "Conectá tu calendario"
CAL_VACIO_DET = "Lexa te muestra tus eventos y te avisa antes. Sirve Google, Outlook o iCloud: copiás un link y listo."
CAL_VACIO_EDITAR = "Crear y mover eventos"
CAL_VACIO_NOTA = "Con el link, Lexa solo mira. Para que también los cree o los mueva, usá el segundo botón: es solo para Google y lleva más pasos."
CAL_WIZ_E5 = "Pegá acá los dos datos que te da Google."
CAL_ID_CORTO = 'Código de la app'



# --- Ajustes que se explican solos ---
CON_COMO_TIT = 'Cómo funciona'
CON_COMO_PARTES = (
    ('1. Te escucha', 'El Oído pasa tu voz a texto. El más usado es Groq, que tiene plan gratis.'),
    ('2. Te entiende', 'El Cerebro es la inteligencia artificial que elijas: Gemini, Claude, ChatGPT u otra. La cambiás cuando quieras con «Cambiar».'),
    ('3. Te contesta', 'Hace lo que pediste y te responde. Habla con la voz de tu compu, gratis, o con una más natural si conectás una.'),
)
CON_APRENDE_TIT = 'Lexa aprende de vos'
CON_APRENDE_DET = 'Cuanto más la usás, mejor te entiende: recuerda lo que le contás, corrige sus errores y aprende tus palabras.'
APRENDE_PIE = 'Todo esto queda en tu compu y sirve con cualquier IA que elijas. Lo que borres, Lexa lo olvida.'
PAGINA_FALLO = 'No pude abrir esta página'
PAGINA_FALLO_DET = 'Tus datos están bien. Probá de nuevo; si sigue igual, cerrá y abrí Lexa.'
PAGINA_REINTENTAR = 'Reintentar'

_aplicar(elegir_idioma())      # siempre al final: lo que se defina después queda en español
