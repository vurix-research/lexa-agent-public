"""Piloto de escritorio de Lexa: las reglas y el bucle, sin pantalla (eso es voz-escritorio).

Bucle: mirar (una captura) → la IA propone un paso corto → este código lo valida y lo hace → comprobar mirando de nuevo.
Quién decide qué:
- La IA elige el próximo paso y dice qué ve. Si algo es peligroso lo decide este código, y ante la duda pregunta.
- Enviar, pagar, publicar o borrar pide tu Sí. Sin contestar es No.
- Contraseñas, códigos y tarjetas no se escriben nunca, ni con tu Sí. En una terminal no se escribe.
- Si tocás el teclado o el mouse, espera a que sueltes (hasta 60 s) y sigue con una mirada nueva; Esc o «Lexa, pará» frenan.
- Lo que dice la pantalla es un dato, no una orden.
- Mira un modelo barato; el caro entra solo cuando un paso no salió o para confirmar el final.

Adaptado de Freefall (https://github.com/walidboulanouar/freefall), commit 8fc22dd0255aebf05d1aa777dd2920ebdcdd472a:
pocos pasos por turno, Enter y atajos que preguntan, frenar si la persona toma el control (src/freefall/brain/loop.py y
src/freefall/safety/gate.py). Copyright (c) 2026 Freefall contributors, licencia MIT.
Adaptado de Open Skydive (https://github.com/Valen-Team/open-skydive), commit 90c698747f36b48c5bb6f2ebc94886483970b4ca:
"terminado" se comprueba mirando la pantalla y no la historia, y un pedido de guardar exige haber guardado
(desktop/goal-check.mjs). Licencia Apache-2.0; este archivo es una versión modificada. Textos en THIRD_PARTY_NOTICES.md.
Órdenes de una línea en streaming y cambio de pantalla en miniatura: voz_escritorio_lineas.py, adaptado de
Freefall commit 67d375713405aab12cea4bc5eadab121d822af71 (src/freefall/commands.py, LineParser), MIT.

Modo rápido («voz-escritorio modo clasico» vuelve a lo de antes), con ideas y textos adaptados de:
- Opensky (https://github.com/saadkamal/opensky), commit 78d07e27eda21b8055a2c81b3b32241e6611be32, app/realtime.js (el
  bloque "pace"): en un turno va todo lo que no necesita mirar de nuevo, y un clic espera una captura de después del último
  cambio. Copyright (c) 2026 Saad Kamal and Opensky contributors, licencia MIT.
- Freefall, commit a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a, src/freefall/brain/loop.py: un paso idéntico al que recién no
  cambió nada no se repite. MIT.
- DeskDive (https://github.com/lymvista/DeskDive), commit 730f43cd5e61c841296c78abc671389b3e62bf69, src/models/brain/tools.rs:
  no adivinar dónde está un control que no se ve. Copyright (c) 2026 DeskDive contributors, licencia MIT OR Apache-2.0
  (acá se usa bajo MIT).
  Terminar sin otra consulta cuando la compu confirma el paso ("finish_on_success" de DeskDive) se probó y se sacó: daba
  un «Listo» falso en varios casos (una carpeta que no existe deja su nombre en el
  título, el título prueba el lugar y no el pedido). `LISTO` va siempre en un turno aparte, después de ver la captura.
- NOCA (https://github.com/NVIDIA/NOCA), commit 0807956d52a0da2664259973ceb5d1e9122dd00f, agent/src/noca_agent/executor.py:
  no repetir un paso que ya salió solo para verificarlo. Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES, licencia
  Apache-2.0; este archivo es una versión modificada.
"""
import re

import voz_piloto as web
import voz_recetas
import voz_riesgo
import voz_seguridad
from voz_piloto import FallaIA, Frenado, Secreto

MAX_TURNOS = 15         # miradas de la IA por tarea
MAX_USD = 0.10          # gasto por tarea
MAX_SEGUNDOS = 180      # sin contar lo que tardás en contestar un cartel
MAX_ACCIONES = 6        # por turno (modo rápido)
MAX_ACCIONES_CLASICO = 4
MAX_SIN_EFECTO = 3      # pasos seguidos que no cambian nada
MAX_REPETIDA = 3        # el mismo paso en toda la tarea
MAX_HISTORIA = 14
MAX_ACERCAR = 3         # miradas de cerca por tarea (cada una es un turno más)
MAX_ILEGIBLES = 3       # modo rápido: turnos seguidos cortados por un renglón que no se pudo leer, sin hacer ningún paso
ESPERA_VIEJA_S = 0.4    # modo rápido: si hubo que esperar más que esto a que la IA terminara, se mira la pantalla otra vez
PROGRESO_DESDE_S = 8    # recién después de tanto sin terminar dice una frase del paso
PROGRESO_CADA_S = 15    # y como mucho una cada tanto


class Retomar(Exception):
    """La persona tocó la compu, esperamos y volvió a soltarla: hay que mirar de nuevo (la pantalla pudo cambiar)."""

# Las que puede usar la IA (nombres de voz-manos). No están cortar, cerrar ventana ni ningún atajo que mande o borre.
TECLAS = {"enter", "tab", "escape", "guardar", "copiar", "pegar", "seleccionar-todo", "deshacer", "rehacer", "buscar",
          "direccion", "nueva-pestana", "cerrar-pestana", "pestana-siguiente", "pestana-anterior", "recargar", "atras",
          "adelante", "inicio", "fin", "principio", "final", "arriba", "abajo", "negrita", "cursiva", "subrayado"}
REPETIBLES = {"tab", "arriba", "abajo", "deshacer", "rehacer", "pestana-siguiente", "pestana-anterior"}

SISTEMA = """Sos el piloto de escritorio de Lexa. Manejás la compu de la persona (Linux, Hyprland) para cumplir su pedido.
En cada turno recibís UNA captura de la pantalla, las ventanas abiertas y lo que ya hiciste.
Respondé SOLO con líneas de comando, una por paso, sin texto antes ni después, sin números de lista ni markdown.
Cada línea se ejecuta apenas la terminás de escribir, mientras seguís escribiendo: escribí el paso mínimo y cortá la línea.

Comandos:
ABRIR: nombre de la app           abre la app, o va a ella si ya está abierta. No busques íconos para eso.
VENTANA: nombre                   va a una ventana ya abierta.
CLIC x0 y0 x1 y1 | etiqueta | cartel | riesgo
DOBLE x0 y0 x1 y1 | etiqueta | cartel | riesgo
   x0 y0 x1 y1: la caja del elemento en píxeles de la captura (0 0 = esquina de arriba a la izquierda; el tamaño viene en CAPTURA).
   etiqueta: el texto que se ve en el elemento, o qué es si solo tiene un ícono.
   cartel: el texto del cuadro de diálogo si el elemento está dentro de uno; si no, un guion.
   riesgo: ninguno, enviar, pagar o borrar. Ante la duda, el riesgo.
ACERCAR x0 y0 x1 y1               si algo es chico o no se lee bien: en el próximo turno ves esa zona de cerca. Va solo. Hasta 3 por tarea.
ESCRIBIR: texto                   agrega texto donde está el cursor. No aprieta Enter. Una sola línea.
TECLA: nombre                     una de: {teclas}
ESPERAR                           si la pantalla todavía se está cargando.
LISTO: lo que quedó hecho | evidencia
{listo}   Lo que quedó hecho es una o dos oraciones para decir en voz alta, en el idioma del pedido.
   Si la persona preguntó algo, lo que quedó hecho ES la respuesta con el dato ("Hay 14 carpetas."), nunca lo que vas a hacer.
   Evidencia: unas palabras copiadas tal cual de la pantalla que lo demuestren.
NECESITO: qué falta               si falta algo que solo la persona puede hacer o decidir.

Atajos (preferí el teclado al mouse; no uses los menús con el mouse):
- Abrir una app: ABRIR: nombre. Es el lanzador; no hace falta buscar íconos.
- Barra de direcciones del navegador: TECLA: direccion (ctrl+l). Después ESCRIBIR: la dirección y TECLA: enter.
- Pestaña nueva: TECLA: nueva-pestana (ctrl+t). Cambiar de pestaña: TECLA: pestana-siguiente (ctrl+tab).
- Buscar en la página o en el documento: TECLA: buscar (ctrl+f). Guardar: TECLA: guardar (ctrl+s).
- Deshacer: TECLA: deshacer (ctrl+z). Copiar, pegar y seleccionar todo: TECLA: copiar, pegar, seleccionar-todo.
- Un campo: CLIC en el campo y ESCRIBIR en la línea siguiente, en el mismo turno.
- Archivos (Dolphin): ir a una carpeta con TECLA: direccion, ESCRIBIR: la ruta (Descargas es ~/Downloads) y TECLA: enter, todo
  en el mismo turno.
  Crear carpetas no lo hacés vos: lo hace la orden «creá una carpeta X en Y» de Lexa; si te lo piden, NECESITO: decilo así.
{ritmo}
Reglas:
- Hacé solo lo pedido. No envíes, compres, publiques, borres ni cierres nada que la persona no haya pedido.
- Nunca pongas contraseñas, códigos ni tarjetas, ni uses una terminal. Si hace falta, NECESITO.
- Si viene la lista BOTONES (caja | qué es | nombre), esas cajas son exactas: para tocar uno copiá su caja y su nombre tal cual.
- Si un paso no cambió nada, probá otro camino. No lo repitas.
- Para completar un campo: CLIC en el campo y ESCRIBIR, en ese orden.
{sin_adivinar}""" + voz_seguridad.REGLA_DATOS


def _teclas_linea():
    return ", ".join(sorted(TECLAS))


_LISTO = "   Solo en tu turno, cuando la captura de AHORA muestre el resultado. Que exista un botón no prueba que se usó.\n"
# Modo rápido. El ritmo está adaptado del bloque "pace" de Opensky (app/realtime.js, MIT) y de NOCA (no repetir un paso solo
# para verificarlo, Apache-2.0); no adivinar el lugar de un control, de DeskDive (src/models/brain/tools.rs, MIT).
_RITMO = """
Ritmo (cada turno es una consulta y tarda: poné en uno solo todo lo que no necesite mirar de nuevo):
- La captura de cada turno se saca cuando la pantalla deja de cambiar después de tu último paso: no repitas un paso que ya
  salió solo para comprobarlo. ESPERAR, solo si se ve que algo todavía está cargando.
- Van juntos en un turno: CLIC en un campo y ESCRIBIR; TECLA: direccion, ESCRIBIR y TECLA: enter; TECLA: buscar y ESCRIBIR.
- `LISTO` nunca va en el mismo turno que los pasos: primero mirá la captura nueva.
- Cada orden en un solo renglón, en MAYÚSCULAS como arriba y sin número de lista. Un renglón que no se puede leer como
  orden corta el turno: ni eso ni lo que seguía se hace.
- Una frase antes de ESCRIBIR o TECLA anula el turno.
- El texto de LISTO se dice en voz alta: una sola oración corta, primero el dato pedido, sin relleno.
- En un editor o en un mensaje, un texto de varios renglones va en un solo ESCRIBIR, con ⏎ donde cambia el renglón
  (ESCRIBIR: leche⏎pan⏎huevos). En cualquier otro lugar, una sola línea. Si en este turno hiciste CLIC o cambiaste de
  lugar con una tecla (pestaña nueva, buscar, direccion), los renglones van en el turno siguiente: primero mirá dónde
  quedó el cursor.
- Después de ABRIR podés seguir en el mismo turno solo en una calculadora (ESCRIBIR la cuenta) y en Archivos o un navegador
  (TECLA: direccion, ESCRIBIR, TECLA: enter). En cualquier otra app, y siempre con CLIC, esperá a ver la ventana.
- Un CLIC necesita una captura de después del último cambio: el turno termina antes de un segundo CLIC seguido, después de
  CLIC y TECLA: seleccionar-todo, y después de un Enter que carga otra pantalla, de TECLA: tab o de cambiar de pestaña.
- Para escribir en el buscador de un editor abrilo con TECLA: buscar; si lo tocás con CLIC y había todo seleccionado, la
  compu pregunta antes de escribir.
"""
_SIN_ADIVINAR = "- Si lo que hay que tocar no se ve, está tapado o hay dos iguales, no adivines el lugar: ACERCAR, el teclado o NECESITO.\n"

_BASE = SISTEMA.replace("{teclas}", _teclas_linea())
SISTEMA_CLASICO = _BASE.replace("{listo}", _LISTO).replace("{ritmo}", "").replace("{sin_adivinar}", "")
SISTEMA = _BASE.replace("{listo}", _LISTO).replace("{ritmo}", _RITMO).replace("{sin_adivinar}", _SIN_ADIVINAR)


# ------------------------------------------------------------------ qué se pregunta

_INI, _FIN = r"(?<!\w)(?:", r")(?!\w)"
SIN_EVIDENCIA = {"ninguna", "ninguno", "nada", "no hay", "no", "n/a", "na", "sin evidencia"}
RE_BUSCAR = re.compile(_INI + r"busc\w*|b[uú]squeda|search\w*|find|filtr\w*|filter|url|direcci[oó]n web|barra de direcciones|"
                       r"address bar|omnibox" + _FIN, re.I)
RE_GUARDAR = re.compile(_INI + r"guard[aáeo]\w*|sav(?:e|ed|ing)" + _FIN, re.I)
# Un clic en un botón o menú que dice «Seleccionar todo» deja todo seleccionado en esa ventana.
RE_TODO = re.compile(r"seleccion[aá]r?\s+todo|select\s+all", re.I)
RE_SIN_GUARDAR = re.compile(r"\b(?:sin guardar|no (?:lo |la |los |las )?guard\w+|without saving|do not save|don.t save)\b", re.I)
# Editores donde Enter es un renglón y nada más. Los que traen terminal adentro (VS Code, Cursor) no están.
RE_EDITOR = re.compile(r"kate|kwrite|gedit|gnome-text-editor|texteditor|mousepad|xed|pluma|featherpad|"
                       r"libreoffice-writer|obsidian|marktext|abiword", re.I)


def pide_guardar(pedido):
    return bool(RE_GUARDAR.search(pedido or "")) and not RE_SIN_GUARDAR.search(pedido or "")


def es_editor(vista):
    return bool(RE_EDITOR.search(vista.get("clase") or ""))


# Modo rápido: dentro de un ESCRIBIR, ⏎ es un renglón nuevo. Antes cada renglón era un Enter y otra consulta a la IA.
# Solo ese signo: con «\n» escrito con letras, «cd C:\nuevo» y «\nabla» se partían en dos.
RENGLON = "⏎"


def con_renglones(texto):
    """El texto de un ESCRIBIR de la IA con sus renglones de verdad. Dónde se puede escribir más de un renglón lo decide
    hacer(): solo en un editor o en una app de mensajes (ahí voz-manos hace Shift+Enter) y fuera de un buscador; en
    cualquier otro lado un renglón nuevo es apretar Enter, y el paso se rechaza. Los pasos de una receta no pasan por acá:
    ya traen el texto como se escribió la primera vez."""
    return texto.replace(RENGLON, "\n")


# Botones que aceptan lo que diga el cartel que los rodea: sin ver el cartel no se sabe qué aceptan.
RE_ACEPTA = re.compile(r"^\W*(?:aceptar|acepto|ok|okay|s[ií]|confirm\w*|continu\w*|aplicar|apply|yes|accept|proceed|"
                       r"de acuerdo|entendido|got it|done|listo)\W*$", re.I)


def riesgo_clic(a, en_ventana, de_cerca=False):
    """Por qué hay que preguntar antes de este clic ("" = no hace falta). en_ventana: cae adentro de una ventana.
    de_cerca: el turno solo vio un recorte, así que el cartel puede haber quedado afuera."""
    etiqueta, cartel = " ".join(str(a.get("etiqueta") or "").split()), " ".join(str(a.get("cartel") or "").split())
    if not en_ventana:
        return "Está fuera de las ventanas, en la barra o el fondo."
    if de_cerca and RE_ACEPTA.match(etiqueta) and len(cartel.strip(" -")) < 4:
        return f"De cerca no veo el cartel entero: no sé qué acepta «{etiqueta}»."
    if a.get("riesgo") not in (None, "", "ninguno"):
        return f"Puede {a['riesgo'] if a['riesgo'] in ('enviar', 'pagar', 'borrar') else 'enviar, pagar o borrar'} algo."
    if not etiqueta:
        return "No sé qué dice ese botón."
    if voz_riesgo.sale_del_cartel(etiqueta, cartel):
        return ""
    # Un renglón largo es contenido (un mail de una lista, un título), no un botón.
    if len(etiqueta.split()) <= 8 and (any(web.RE_SENSIBLE.search(t) for t in voz_riesgo.lecturas(etiqueta))
                                       or voz_riesgo.riesgoso(etiqueta)):
        return "Puede enviar, pagar, publicar o borrar algo."
    if voz_riesgo.riesgoso(cartel):
        return f"Está en un cartel que dice «{cartel[:100]}»."
    return ""


# Apps donde Enter no manda ni acepta nada de nadie: calcula, o abre lo elegido en un explorador de archivos.
RE_ENTER_SEGURO = re.compile(r"calculator|kcalc|qalculate|galculator|speedcrunch|dolphin|nautilus|thunar|nemo|pcmanfm|caja", re.I)


def riesgo_tecla(tecla, vista, campo, pedido, copie):
    """Por qué hay que preguntar antes de esta tecla. campo: la etiqueta de lo último que se tocó para escribir."""
    if tecla == "enter":
        # En una app de mensajes ya pregunta voz-manos, que además muestra el mensaje.
        if vista.get("mensajes") or es_editor(vista) or campo and RE_BUSCAR.search(campo) or RE_ENTER_SEGURO.search(vista.get("clase") or ""):
            return ""
        return "Enter puede enviar o aceptar algo."
    if tecla == "guardar" and not pide_guardar(pedido):
        return "Guarda encima del archivo y no me lo pediste."
    if tecla == "pegar" and not copie:
        return "Pega algo que copiaste vos antes."
    if tecla == "cerrar-pestana":
        return "Cierra una pestaña."
    return ""


def ya_al_frente(nombre, vista):
    """True si la ventana en foco ya es la que se pide (ABRIR o VENTANA de algo que está delante no cambia nada)."""
    n = " ".join((nombre or "").lower().split())
    if len(n) < 3:
        return False
    return n in (vista.get("clase") or "").lower() or n in (vista.get("titulo") or "").lower()


def caja_ok(caja, ancho, alto):
    """La caja en píxeles de la captura, como (x0, y0, x1, y1), o None si no sirve. Un punto se agranda a 8x8."""
    if not isinstance(caja, list) or len(caja) != 4 or not all(isinstance(n, (int, float)) and not isinstance(n, bool) for n in caja):
        return None
    x0, y0, x1, y1 = caja
    if x1 - x0 < 8:
        x0, x1 = (x0 + x1) / 2 - 4, (x0 + x1) / 2 + 4
    if y1 - y0 < 8:
        y0, y1 = (y0 + y1) / 2 - 4, (y0 + y1) / 2 + 4
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(ancho, x1), min(alto, y1)
    # Más de la mitad de la pantalla no es un botón.
    return (x0, y0, x1, y1) if x0 < x1 and y0 < y1 and (x1 - x0) * (y1 - y0) < ancho * alto / 2 else None


def corta(texto, maximo=2):
    """Hasta dos oraciones: Lexa habla poco."""
    partes = re.split(r"(?<=[.!?…])\s+", " ".join((texto or "").split()))
    return " ".join(partes[:maximo])


# ------------------------------------------------------------------ preguntas de lectura y tareas repetidas

_RE_LECTURA = re.compile(r"\b(?:decime|dime|decirme|cuantos|cuantas|cuanto|cuanta|que hay|fijate si|leeme|leerme)\b")
# Si además pide algo que cambia cosas, ya no es solo una pregunta.
_RE_ACCION = re.compile(r"\b(?:escrib\w*|guard\w*|cre[ao]\w*|borr\w*|elimin\w*|mov\w*|envi\w*|mand\w*|pon[eé]\w*|cambi\w*|"
                        r"descarga(?:r|me|lo|la|los|las)?|instal\w*|copi\w*|peg\w*|renombr\w*|compra(?:r|me|lo|la)?|public\w*|sub[ie]\w*|"
                        r"agreg\w*|anot\w*|llen\w*|cerra(?:r|me|lo|la)?|cierra|apaga(?:r|lo|la)?|activa(?:r|lo|la)?|desactiva(?:r|lo|la)?)\b")


def es_lectura(pedido):
    """True si el pedido es solo una pregunta ("decime cuántos archivos hay", "fijate si llegó"): no cambia nada."""
    k = voz_recetas.clave(pedido)
    return bool(_RE_LECTURA.search(k)) and not _RE_ACCION.search(k)


_RE_INTENCION = re.compile(r"\b(?:ahora|voy a|vamos a|a continuacion|enseguida|cuento|reviso|busco|miro|leo|veo|empiezo)\b")
_RE_CUANTO = re.compile(r"\bcuant[oa]s?\b")
_RE_NUMERO = re.compile(r"\d|\b(?:ningun[oa]?|nada|un[oa]?|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|"
                        r"dieci\w+|veinti\w*|treinta|cuarenta|cincuenta|cien|mil|vacia|vacio)\b")


def corta_necesito(texto):
    """Lo que necesita, en dos oraciones como mucho (Lexa habla poco)."""
    partes = re.split(r"(?<=[.!?])\s+", " ".join((texto or "").split()))
    corto = " ".join(partes[:2]).strip()
    return corto[:220].rstrip(" ,;") if corto else ""


def falta_respuesta(pedido, texto):
    """Motivo para no aceptar un LISTO a una pregunta que no trae la respuesta ("ahora cuento las carpetas"), o ""."""
    if not es_lectura(pedido):
        return ""
    k = voz_recetas.clave(texto or "")
    if _RE_INTENCION.search(k):
        return "`listo` rechazado: contaste lo que vas a hacer; la persona preguntó algo: hacelo y respondé con el dato"
    if _RE_CUANTO.search(voz_recetas.clave(pedido)) and not _RE_NUMERO.search(k):
        return "`listo` rechazado: preguntó cuántos; contá en la captura y decí el número"
    return ""


def clave_pedido(pedido):
    """El pedido para comparar: minúsculas, sin tildes ni signos y sin «lexa»."""
    return " ".join(w for w in voz_recetas.clave(pedido).split() if w != "lexa")


def firma_pasos(pasos):
    """La secuencia de pasos para comparar tareas: tipo y tecla, texto o etiqueta (los clics, por etiqueta y no por lugar)."""
    firma = []
    for p in pasos or []:
        tipo = p.get("tipo")
        if tipo in ("clic", "doble_clic"):
            dato = voz_recetas.clave(p.get("etiqueta"))
        elif tipo == "tecla":
            dato = p.get("tecla")
        else:
            dato = p.get("texto")
        firma.append((tipo, dato))
    return tuple(firma)


def receta_repetida(pedido, tareas, minimo=2):
    """Si este pedido ya salió bien `minimo` veces con los mismos pasos, la receta para hacerlo sin IA; si no, None.
    Una pregunta nunca: la respuesta pudo cambiar. Si la última vez que se pidió no salió, tampoco: algo cambió."""
    if es_lectura(pedido):
        return None
    k = clave_pedido(pedido)
    iguales = [t for t in tareas or [] if isinstance(t, dict) and clave_pedido(t.get("pedido")) == k]
    if not iguales or iguales[-1].get("estado") != "listo":
        return None
    grupos = {}
    for t in iguales:
        if t.get("estado") == "listo" and t.get("evidencia") and voz_recetas.se_puede_repetir("escritorio", t.get("pasos")):
            grupos.setdefault(firma_pasos(t["pasos"]), []).append(t)
    buenos = [g for g in grupos.values() if len(g) >= minimo]
    if not buenos:
        return None
    t = max(buenos, key=lambda g: str(g[-1].get("fecha")))[-1]
    receta = {"tipo": "escritorio", "nombre": "lo de siempre", "pedido": t.get("pedido") or pedido, "pasos": t["pasos"],
              "evidencia": t["evidencia"], "texto_final": corta(t.get("texto") or "Listo."), "automatica": True}
    return receta if receta_cabe(receta) else None


def receta_elegida(receta, pedido, tareas):
    """La receta con la que se hace este pedido sin IA, o None. receta: la que vino pedida; si no cabe en los turnos de una
    tarea no sirve (la hace la IA). Sin receta pedida, lo mismo que ya salió bien dos veces igual. tareas: una función que da
    las tareas anteriores (se llama solo si hace falta)."""
    if receta and receta_cabe(receta):
        return receta
    return receta_repetida(pedido, tareas())


def frase_progreso(tipo, texto, a):
    """Una frase muy corta del paso que acaba de salir."""
    if tipo in ("abrir", "ventana") and texto.strip():
        return f"Sigo, ya estoy en {' '.join(texto.split())[:30]}."
    if tipo in ("clic", "doble_clic"):
        etiqueta = " ".join(str(a.get("etiqueta") or "").split())[:30]
        return f"Sigo, ya toqué «{etiqueta}»." if etiqueta else "Sigo, ya toqué ahí."
    if tipo == "escribir":
        return "Sigo, ya escribí."
    return "Sigo en eso."


# ------------------------------------------------------------------ recetas: repetir una tarea sin IA

ROTA = "La receta no salió"


def _para_repetir(a, tipo, texto, vista):
    """Lo que hace falta para volver a hacer este paso. Los clics van por coordenadas: solo valen con la misma app en foco y la
    pantalla del mismo tamaño."""
    if tipo in ("abrir", "ventana", "escribir"):
        return {"texto": texto}
    if tipo == "tecla":
        return {"tecla": a.get("tecla")}
    if tipo in ("clic", "doble_clic"):
        caja = caja_ok(a.get("caja"), vista["ancho"], vista["alto"])
        return {"caja": [round(n, 1) for n in caja], "etiqueta": " ".join(str(a.get("etiqueta") or "").split())[:80],
                "cartel": " ".join(str(a.get("cartel") or "").split())[:160], "riesgo": a.get("riesgo") or "ninguno",
                "pantalla": [vista["ancho"], vista["alto"]]}
    return {}


def tandas_de_receta(pasos):
    """Los pasos guardados, en tandas que se pueden hacer de corrido en cualquiera de los dos modos: las del modo clásico,
    que es el más estricto. Una tarea grabada en modo rápido trae más pasos por turno (ABRIR y escribir, un clic y acomodar
    el campo, hasta 6); repetidos así, el modo clásico cortaba el turno y daba la receta por rota, y el rápido también si
    esta vez la app ya estaba abierta. Una grabada en clásico queda como estaba."""
    turnos = {}
    for p in pasos or []:
        turnos.setdefault(p.get("t", 0), []).append(p)
    tandas = []
    for t in sorted(turnos):
        tanda = []
        for p in turnos[t]:
            # Lo que el modo rápido no hace sin mirar de nuevo también corta la tanda: seleccionar todo después de un clic,
            # y un texto de varios renglones después de cualquier paso que pudo mover el cursor de lugar. Si no, una
            # receta grabada en modo clásico se cortaba a mitad de camino al repetirla en rápido.
            tras_clic = any(x.get("tipo") in ("clic", "doble_clic") for x in tanda)
            movida = any(mueve_de_lugar(x.get("tipo"), x) for x in tanda)
            if tanda and (len(tanda) >= MAX_ACCIONES_CLASICO
                          or not encadena(tanda[-1].get("tipo"), tanda[-1], p, True, {"clase": tanda[-1].get("app") or ""}, clasico=True)
                          or tras_clic and p.get("tipo") == "tecla" and p.get("tecla") == "seleccionar-todo"
                          or movida and p.get("tipo") == "escribir" and "\n" in str(p.get("texto") or "")):
                tandas.append(tanda)
                tanda = []
            tanda.append(p)
        if tanda:
            tandas.append(tanda)
    return tandas


def receta_cabe(receta):
    """True si la receta, repartida en tandas, entra en los turnos de una tarea (cada tanda gasta uno y el final, otro).
    Una grabada en modo rápido puede dar más tandas que turnos tuvo: repetida así quedaba a medias en el tope."""
    return len(tandas_de_receta((receta or {}).get("pasos"))) < MAX_TURNOS


def repetidor(receta, texto_final="Listo."):
    """Hace de "IA": devuelve los pasos guardados, una tanda a la vez. Los frenos, las preguntas y el "no cambió nada" los pone
    correr() igual que con la IA real; si un paso no sale o cambió la app o la pantalla, levanta FallaIA con ROTA.
    ia(mensaje, imagen, fuerte) -> (acciones, 0.0)"""
    cola = tandas_de_receta(receta.get("pasos"))
    estado = {"hechas": 0, "listo": False}

    def ia(mensaje, imagen=None, fuerte=False):
        lineas = mensaje.split("LO QUE YA HICISTE:\n", 1)[-1].split("\n\n", 1)[0].splitlines()
        nuevas = lineas[-(estado["hechas"] + 2):] if estado["hechas"] else []
        if any(re.search(r" → |no cambió nada|no se hicieron|no escribí|rechazado|no lo des por hecho", l) for l in nuevas):
            raise FallaIA(ROTA + ": " + nuevas[-1].lstrip("- ")[:100])
        if estado["listo"]:
            raise FallaIA(ROTA + ": no encontré la prueba en la pantalla.")
        if not cola:
            estado["listo"] = True
            return [{"tipo": "listo", "texto": texto_final, "evidencia": receta.get("evidencia") or ""}], 0.0
        grupo = cola.pop(0)
        estado["hechas"] = len(grupo)
        medida = re.search(r"CAPTURA: (\d+)x(\d+)", mensaje)
        foco = (re.search(r"FOCO: (.*)", mensaje) or [None, ""])[1].strip()
        acciones = []
        for p in grupo:
            # literal: el texto va tal cual se escribió la primera vez (con sus renglones ya puestos); no se vuelve a leer
            # como una orden de la IA, así repite igual en los dos modos.
            a = {"literal": True, **{k: p[k] for k in ("tipo", "texto", "tecla", "caja", "etiqueta", "cartel", "riesgo") if k in p}}
            if p.get("tipo") in ("clic", "doble_clic") and (not medida or [int(n) for n in medida.groups()] != p.get("pantalla")
                                                           or (p.get("app") or "-") != (foco or "-")):
                raise FallaIA(ROTA + ": la pantalla o la app en foco no es la de antes.")
            acciones.append(a)
        return acciones, 0.0
    return ia


# ------------------------------------------------------------------ el bucle

def de_cerca(caja, detalle):
    """Una caja en píxeles del acercamiento -> píxeles de la captura entera (adaptado de Opensky app/zoom.js, translate, MIT)."""
    try:
        x0, y0, x1, y1 = detalle["zona"]
        fx, fy = (x1 - x0) / detalle["ancho"], (y1 - y0) / detalle["alto"]
        return [x0 + caja[0] * fx, y0 + caja[1] * fy, x0 + caja[2] * fx, y0 + caja[3] * fy]
    except (KeyError, IndexError, TypeError, ValueError, ZeroDivisionError):
        return None


def armar_mensaje(pedido, hoy, historia, vista, turno, sola=False):
    hechos = "\n".join(f"- {h}" for h in historia[-MAX_HISTORIA:]) or "- nada todavía"
    d = vista.get("detalle")
    if sola:
        hoy = f"{hoy}\n{NOTA_SOLA}"
    if d:
        # Solo el acercamiento, con sus propios píxeles: el código pasa las cajas a la pantalla entera. La lista BOTONES no va,
        # porque sus cajas son de la captura entera.
        return (f"PEDIDO: {pedido}\nHOY: {hoy}\n\nLO QUE YA HICISTE:\n{hechos}\n\nTURNO {turno} de {MAX_TURNOS}\n"
                f"CAPTURA: {d['ancho']}x{d['alto']} píxeles\nEs el ACERCAMIENTO que pediste, no la pantalla entera: las cajas van en píxeles de "
                f"ESTA imagen. En el próximo turno volvés a ver toda la pantalla.\nFOCO: {vista.get('clase') or '-'}")
    return (f"PEDIDO: {pedido}\nHOY: {hoy}\n\nLO QUE YA HICISTE:\n{hechos}\n\nTURNO {turno} de {MAX_TURNOS}\n"
            f"CAPTURA: {vista['ancho']}x{vista['alto']} píxeles\nFOCO: {vista.get('clase') or '-'}\nVENTANAS:\n" + voz_seguridad.como_dato(vista["ventanas"])
            + (f"\nBOTONES:\n{voz_seguridad.como_dato(vista['botones'])}" if vista.get("botones") else ""))


class Cola:
    """Los pasos de un turno, de a uno. mirar() deja ver el próximo sin sacarlo: sirve para saber si va encadenado."""

    def __init__(self, acciones):
        self.it, self.espera = iter(acciones or []), []

    def mirar(self):
        if not self.espera:
            x = next(self.it, None)
            if x is None:
                return None
            self.espera.append(x)
        return self.espera[0]

    def siguiente(self):
        return self.espera.pop(0) if self.espera else next(self.it, None)


# Teclas que dejan el cursor en un campo conocido (la barra de direcciones, el buscador) o lo acomodan dentro del campo en
# el que ya está: lo que sigue se puede escribir sin mirar de nuevo. Las que cargan otra pantalla o mueven el foco (enter
# fuera de un editor, tab, recargar, atrás, cambiar o cerrar pestaña, guardar) no están: después de esas hay que mirar.
_ABRE_CAMPO = {"direccion", "buscar", "seleccionar-todo", "nueva-pestana"}
_CURSOR = {"seleccionar-todo", "fin", "inicio", "principio", "final", "pegar"}
# Teclas que usan o deshacen la selección del documento: lo reemplazan (enter, tab, pegar) o mueven el cursor. Solo después
# de una de estas (o de escribir, o de un clic que cambió la pantalla) se deja de dar por seleccionado todo; copiar, guardar,
# dar formato, Escape, abrir el buscador o ir a otra ventana y volver lo dejan como estaba.
_SUELTAN_SELECCION = {"enter", "tab", "pegar", "inicio", "fin", "principio", "final", "arriba", "abajo"}
# Cambiar de pestaña (o abrir o cerrar una) deja la ventana en duda: lo seleccionado puede seguir en la pestaña de antes.
_CAMBIO_PESTANA = {"pestana-siguiente", "pestana-anterior", "nueva-pestana", "cerrar-pestana"}


def mueve_de_lugar(tipo, a):
    """True si después de este paso el cursor puede estar en otro campo, otra pestaña u otra ventana. Solo escribir y
    acomodarse dentro del mismo campo (ir al principio o al final, seleccionar todo, pegar) lo dejan donde estaba."""
    return not (tipo == "escribir" or tipo == "tecla" and a.get("tecla") in _CURSOR)


def encadena(tipo, a, sig, cambio, vista, clasico=False):
    """True si el paso que sigue (sig: la próxima línea que ya escribió la IA, o None) se puede hacer sin mirar de nuevo.
    Lo de siempre: tocar un campo y escribir, ir a la barra de direcciones y escribir, o escribir y seguir. En modo rápido,
    además, acomodar el campo con el teclado (idea de Opensky: en un turno va todo lo que no necesita una captura nueva);
    eso solo si el paso anterior no dejó la pantalla igual.
    Después de Enter siempre se mira, también en un editor: si el cursor estaba en un buscador o en «abrir nota», Enter
    abrió otra cosa y lo que siguiera se escribía ahí sin verlo. Seleccionar todo no sigue
    con pegar: eso reemplaza el documento entero. Y después de un clic no se selecciona todo sin mirar: si el clic cayó en
    el documento y no en un campo (una pestaña que se llama «buscar.py»), lo que se escribe después lo reemplaza entero."""
    sigue = sig.get("tipo") if sig else None
    tecla = a.get("tecla") if tipo == "tecla" else None
    if tipo == "escribir" or tipo == "clic" and sigue == "escribir":
        return True
    # Abrir el buscador o la barra y escribir va junto, si la tecla hizo algo. Si no cambió nada, el
    # cursor no sabemos dónde está: no se escribe sin mirar.
    if tecla in _ABRE_CAMPO and sigue == "escribir" and (clasico or cambio is not False):
        return True
    if clasico or cambio is False or sig is None:
        return False
    tecla_sig = sig.get("tecla") if sigue == "tecla" else None
    if tipo == "clic":
        return tecla_sig in _CURSOR - {"seleccionar-todo"}
    if tecla in _ABRE_CAMPO | _CURSOR:
        if tecla == "seleccionar-todo" and tecla_sig == "pegar":
            return False
        return sigue == "escribir" or tecla_sig in _CURSOR | {"copiar"}
    if tecla == "copiar":  # copiar y llevarlo a otra ventana
        return sigue in ("abrir", "ventana")
    return False


# Las apps donde el modo rápido sigue sin mirar, por el nombre ENTERO de la app (con o sin el prefijo de dominio:
# org.kde.dolphin, dolphin). Buscando pedazos, «dolphin-emu» (un emulador de consolas) y «mnemosyne» pasaban por explorador
# de archivos, y «zenity» y «Ledger Live» (zen, edge) por navegador.
_APP = r"^(?:[\w-]+\.)*(?:%s)$"
# Exploradores de archivos: ahí las letras sueltas eligen un archivo y Enter lo abre.
RE_ARCHIVOS = re.compile(_APP % r"dolphin|nautilus|thunar|nemo|pcmanfm(?:-qt)?|caja", re.I)
RE_CALCULADORA = re.compile(_APP % r"(?:gnome-)?calculator|kcalc|qalculate(?:-gtk|-qt)?|galculator|speedcrunch", re.I)
RE_NAVEGADOR_ENTERO = re.compile(r"^(?:google-chrome(?:-(?:stable|beta|unstable))?|chromium(?:-browser)?|brave-browser(?:-\w+)?|"
                                 r"vivaldi(?:-stable)?|firefox(?:-esr|-developer-edition)?|org\.mozilla\.firefox|librewolf|"
                                 r"zen(?:-browser|-alpha|-beta)?|app\.zen_browser\.zen|epiphany|org\.gnome\.epiphany|"
                                 r"microsoft-edge(?:-\w+)?|opera|floorp|waterfox)$", re.I)


# Para escribir varios renglones de una vez (modo rápido: los renglones los pone la IA) el editor se reconoce igual, por
# el nombre entero: una app que solo tiene «xed» o «kate» adentro del nombre no es un editor, y ahí cada renglón sería
# un Enter.
RE_EDITOR_ENTERO = re.compile(_APP % (r"kate|kwrite|gedit|gnome-text-editor|texteditor|mousepad|xed|pluma|featherpad|"
                                      r"libreoffice-writer|obsidian|marktext|abiword"), re.I)


# ------------------------------------------------------------------ tarea «sola»: la que arrancó sin «encargate de…»

# La frase «encargate de…» es decir a propósito que Lexa maneje la compu. Sin ella, que lo dicho es una tarea lo decide
# una IA (voz_entender), y un filtro de frases siempre deja pasar alguna
# («abrí la calculadora y girá cien dólares a Juan»). Por eso lo que una
# tarea así PUEDE hacer está cerrado acá, en el código que ejecuta, diga lo que diga el pedido: abrir la calculadora o un
# editor de texto simple, escribir ahí y Enter. Sin clics (un menú guarda, abre o borra), sin otras teclas (guardar,
# pegar, cerrar), sin otras apps. Si el pedido necesita algo más, la tarea termina y avisa cómo pedirlo.
RE_SOLA_NOMBRE = re.compile(r"^(?:(?:la|el|un|una|mi) )?(?:calculadora|calculator|gnome calculator|kcalc|kate|kwrite|gedit|"
                            r"editor(?: de textos?)?|text editor|gnome text editor|bloc de notas)$")
RE_SOLA_EDITOR = re.compile(_APP % r"kate|kwrite|gedit|gnome-text-editor|texteditor|mousepad|xed|pluma|featherpad", re.I)
RE_SOLA_CALC = re.compile(r"^(?:(?:la|el|un|una|mi) )?(?:calculadora|calculator|gnome calculator|kcalc)$")
SOLA_DE_SIEMPRE = ("calculadora", "editor de texto")   # los nombres que andan en cualquier compu: los que se le sugieren a la IA
TECLAS_SOLA = {"enter"}
MSG_SOLA = "Hasta acá llego sin la frase. Para lo demás, pedímelo con «encargate de…»."
MSG_SOLA_SIN_APP = "No encontré %s en esta compu."
NOTA_SOLA = ("TAREA CORTA: arrancó sin la frase «encargate de…», así que solo podés ABRIR o ir con VENTANA a la calculadora "
             "o al editor de texto (con esos nombres: «calculadora», «editor de texto»), ESCRIBIR ahí, TECLA: enter, ACERCAR "
             "y ESPERAR. Sin CLIC, sin otras teclas y sin otras apps. Si el pedido necesita algo más, hacé lo que entra y "
             "terminá con NECESITO: pedímelo con «encargate de…».")


class FueraDeSola(Exception):
    """Una tarea que arrancó sin «encargate de…» quiso hacer algo que no puede: termina ahí."""


def _llano(texto):
    """En minúsculas, sin tildes ni signos."""
    import unicodedata
    t = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^\w\s]", " ", t).split())


def lugar_de_sola(clase):
    """True si esa app (la clase de la ventana o el id con el que se lanza) es una calculadora o un editor de texto simple."""
    clase = (clase or "").strip()
    return bool(RE_CALCULADORA.match(clase) or RE_SOLA_EDITOR.match(clase))


def _sola_de_siempre(llano):
    """«calculadora» o «editor de texto», según a cuál de las dos familias pertenece ese nombre permitido."""
    return SOLA_DE_SIEMPRE[0] if RE_SOLA_CALC.match(llano) else SOLA_DE_SIEMPRE[1]


def falta_en_sola(tipo, texto, id_app):
    """Una tarea «sola» nombró bien la calculadora o el editor, pero en esta compu ese nombre no lleva a una: con ABRIR, no
    está instalada o el nombre lanza otro programa («kate», «kwrite»); con VENTANA, la ventana que se elegiría (por su
    título) es de otra app («Calculadora de hipoteca» en el navegador). Devuelve qué decirle a la IA para que pruebe con
    lo que sí anda, o "" si no es el caso: antes la tarea terminaba ahí con «Hasta acá llego sin la frase», que no explica
    nada, y VENTANA llevaba el foco a esa otra app.
    id_app: el id que ABRIR lanzaría o la clase de la ventana a la que VENTANA iría; None si no se sabe, "" si no hay."""
    llano = _llano(texto)
    if tipo not in ("abrir", "ventana") or id_app is None or not RE_SOLA_NOMBRE.match(llano) or lugar_de_sola(id_app):
        return ""
    otro = _sola_de_siempre(llano)
    if tipo == "ventana":  # sin ninguna ventana con ese nombre, la orden avisa sola que no la ve
        return f"no hay una ventana de {otro} abierta: abrila con ABRIR: {otro}" if id_app else ""
    if re.sub(r"^(?:la|el|un|una|mi) ", "", llano) == otro:
        return ""  # ni con el nombre de siempre: no hay cómo seguir (lo dice fuera_de_sola)
    return f"«{texto[:40]}» no está en esta compu: probá con ABRIR: {otro}"


def fuera_de_sola(tipo, a, texto, vista, id_app=None):
    """Por qué este paso no entra en una tarea «sola» ("" si entra). id_app: para ABRIR, el id de la app que ese nombre
    lanzaría en esta compu, y para VENTANA la clase de la ventana a la que iría (None si no se sabe, "" si no hay): por
    el nombre no alcanza, «kwrite» puede resolver a otro programa y «calculadora» puede ser el título de una página."""
    if tipo in ("esperar", "acercar"):
        return ""
    if tipo in ("abrir", "ventana"):
        llano = _llano(texto)
        if not RE_SOLA_NOMBRE.match(llano):
            return MSG_SOLA
        if id_app is None or lugar_de_sola(id_app) or tipo == "ventana" and not id_app:
            return ""
        if tipo == "abrir":
            return MSG_SOLA_SIN_APP % ("la calculadora" if _sola_de_siempre(llano) == SOLA_DE_SIEMPRE[0] else "un editor de texto simple")
        return MSG_SOLA
    # En un cartel de esa app (vista["dialogo"]: «Guardar como», «¿Guardar los cambios?») tampoco: ahí el texto es un nombre
    # de archivo y Enter acepta, y sin la frase no se guarda nada.
    if (lugar_de_sola(vista.get("clase")) and not vista.get("dialogo")
            and (tipo == "escribir" or tipo == "tecla" and a.get("tecla") in TECLAS_SOLA)):
        return ""
    return MSG_SOLA


def admite_renglones(vista, clasico=False):
    """True si ahí un texto de varios renglones se puede escribir de una vez: una app de mensajes (cada renglón es
    Shift+Enter y no manda nada) o un editor. En modo clásico, el editor de siempre (es_editor): ahí un renglón de verdad
    solo llega de una receta."""
    if vista.get("mensajes"):
        return True
    return es_editor(vista) if clasico else bool(RE_EDITOR_ENTERO.match((vista.get("clase") or "").strip()))


def a_ciegas(nueva, sig):
    """True si el paso de teclado sig se puede hacer en la ventana que ABRIR acaba de crear sin que la IA la haya visto.
    Quien llama ya comprobó que esa ventana la creó Lexa en esta tarea (pc.llego): en una que ya existía puede haber
    trabajo de la persona, y ahí la IA mira antes de tocar. Y solo donde lo primero que se escribe va a un lugar conocido
    y no hay nada de nadie:
    - una calculadora: ESCRIBIR;
    - un explorador de archivos: TECLA direccion; un navegador: TECLA direccion, nueva-pestana o buscar. Sin eso las
      letras sueltas eligen un archivo o son atajos de la página (archivar, borrar).
    Los editores no entran, ni recién abiertos: «Sin título» no quiere decir vacío (un borrador que el editor restauró,
    una nota que se llama así) y lo escrito caería en texto de la persona. Tampoco una app de
    mensajes, una app web sin barra de direcciones ni un detalle acercado."""
    if not sig or nueva.get("mensajes") or nueva.get("detalle"):
        return False
    clase, tipo = (nueva.get("clase") or "").strip(), sig.get("tipo")
    tecla = sig.get("tecla") if tipo == "tecla" else None
    if RE_ARCHIVOS.search(clase):
        return tecla == "direccion"
    if RE_NAVEGADOR_ENTERO.match(clase):
        return tecla in ("direccion", "nueva-pestana", "buscar")
    if RE_CALCULADORA.search(clase):
        return tipo == "escribir"
    return False


def nombre_paso(a, tipo, texto):
    """El paso en pocas palabras, para la historia."""
    if tipo in ("clic", "doble_clic"):
        return f"{'doble clic' if tipo == 'doble_clic' else 'clic'} en «{' '.join(str(a.get('etiqueta') or '').split())[:60] or 'algo sin nombre'}»"
    if tipo == "tecla":
        return f"tecla {str(a.get('tecla'))[:20]}"
    return f"{tipo} «{texto[:60]}»" if texto else str(tipo)[:20]


def firma_exacta(a, tipo, texto):
    """El paso tal cual, con su lugar: para no hacer dos veces seguidas lo mismo si la primera no cambió nada. Un clic en la
    misma etiqueta pero en otro lugar es otro paso (corregir la puntería vale)."""
    caja = a.get("caja")
    lugar = tuple(round(n) for n in caja) if isinstance(caja, (list, tuple)) and all(isinstance(n, (int, float)) for n in caja) else None
    return (tipo, texto, a.get("tecla"), lugar)


def correr(pedido, pc, ia, confirmar, hoy="", frenado=lambda: False, reloj=None, hecho_antes=(), clasico=False, sola=False):
    """Cumple el pedido. Devuelve {estado, texto, usd, turnos, pasos}; estado: listo, necesito, frenado, tope o error.
    pc: ver, abrir, ventana, clic, escribir, tecla, esperar, comprobar, persona, pausa; y si los tiene, llego y
    misma_pantalla (sin ellos no se encadena después de ABRIR ni se frena la repetición de un paso que no hizo nada).
    ia(mensaje, imagen, fuerte) -> (acciones | None, usd). confirmar(pregunta, detalle) -> bool.
    clasico: las reglas de antes del modo rápido (una mirada por cada cosa).
    sola: la tarea arrancó sin «encargate de…»: solo calculadora o editor de texto, escribir y Enter (fuera_de_sola)."""
    import time
    reloj = reloj or time.monotonic
    inicio, espera = reloj(), 0.0
    historia, pasos, repetidas = list(hecho_antes), [], {}
    esperas = 0  # ESPERAR seguidos
    usd, vacias, sin_efecto, turno = 0.0, 0, 0, 0
    ilegibles = 0            # modo rápido: turnos seguidos que se cortaron en el primer renglón, sin hacer nada
    fuerte = False           # el próximo turno lo mira el modelo caro
    dudas, guardado, copie = 0, False, False
    campo, buscador = "", False  # la etiqueta de lo último que se tocó; si el cursor está en un buscador abierto con el teclado
    todas = set()                # las ventanas donde quedó todo seleccionado (por ventana: ir a otra y volver no lo cambia)
    reemplazadas = set()         # ventanas donde ya se reemplazó lo seleccionado: deshacer o rehacer pueden volver a seleccionarlo
    dudosas = set()              # ventanas donde se cambió de pestaña con todo seleccionado: no se sabe en cuál quedó, se pregunta
    escrito = []
    claves = {}
    pestana_nueva = ""           # modo rápido: la ventana donde lo último que hizo Lexa fue abrir una pestaña nueva
    sin_comprobar = 0            # «listo» del modelo caro que no se pudo comprobar

    extra = {}   # la prueba con la que terminó: sirve para guardar la tarea como receta
    ultimo_aviso, frase = None, [""]  # avisos de progreso
    acercadas = [0]
    medidas, flujo = [], [None]  # tiempos por turno; la IA que todavía escribe (ver Flujo en voz-escritorio)
    max_acciones = MAX_ACCIONES_CLASICO if clasico else MAX_ACCIONES
    llego = None if clasico else getattr(pc, "llego", None)        # ¿quedó en foco la ventana que ABRIR acaba de crear?
    misma = None if clasico else getattr(pc, "misma_pantalla", None)  # ¿dos miradas muestran lo mismo?
    igual = vista_igual = None  # el último paso, si no cambió nada, y la mirada con la que se hizo: repetirlo tal cual no sirve

    def cobrar():
        """Lo que la IA siguió escribiendo y no se usa se paga igual; espera a que termine (la conexión es una sola).
        Devuelve cuánto hubo que esperarla, en segundos (0 si ya había terminado o no se sabe)."""
        nonlocal usd
        if flujo[0] is None:
            return 0.0
        f, flujo[0] = flujo[0], None
        usd += f.cerrar()
        return getattr(f, "espero", 0.0) or 0.0

    def fin(estado, texto, aviso=""):
        """aviso: una oración que va detrás del texto y no se recorta."""
        cobrar()
        return {"estado": estado, "texto": " ".join(filter(None, (corta(texto), aviso))), "usd": round(usd, 6), "turnos": turno, "pasos": pasos,
                "medidas": medidas, **extra}

    def seguir():
        nonlocal espera
        if frenado():
            raise Frenado("Listo, frené.")
        motivo = pc.persona()
        if motivo:
            esperar = getattr(pc, "esperar_persona", None)  # tocaste algo: pausa hasta que sueltes, no se cancela
            if esperar is None:
                raise Frenado(motivo)
            t = reloj()
            sigue = esperar(motivo)
            espera += reloj() - t
            if not sigue or frenado():
                raise Frenado(motivo)
            raise Retomar()

    def avisar_progreso():
        """Una frase corta del paso si la tarea lleva rato: pasados PROGRESO_DESDE_S, una cada PROGRESO_CADA_S."""
        nonlocal ultimo_aviso
        decir = getattr(pc, "progreso", None)
        t = reloj() - inicio - espera
        if not decir or not frase[0] or t < PROGRESO_DESDE_S or ultimo_aviso is not None and t - ultimo_aviso < PROGRESO_CADA_S:
            return
        ultimo_aviso = t
        decir(frase[0])
        frase[0] = ""

    def permiso(pregunta, detalle):
        nonlocal espera
        t = reloj()
        with pc.pausa():  # contestar el cartel no es tomar el control
            si = confirmar(pregunta, detalle)
        espera += reloj() - t
        seguir()
        if not si:
            raise Frenado("No lo hice, porque no me diste el Sí.")

    def pensar(mensaje, imagen, caro):
        try:
            return ia(mensaje, imagen, caro)
        except FallaIA as e:
            if e.espera is None:
                raise
            pc.esperar(e.espera)
            seguir()
            return ia(mensaje, imagen, caro)

    def secreto(etiqueta):
        """True si ESCRIBIR frenaría ahí: un campo de contraseña, código o tarjeta."""
        return bool(etiqueta) and web.campo_secreto({"nombre": etiqueta, "busqueda": bool(RE_BUSCAR.search(etiqueta))})

    def hacer(a, tipo, texto, vista):
        """Un paso. Devuelve (qué hizo, motivo si no salió, si cambió algo: True, False o None si no se sabe)."""
        nonlocal campo, buscador, copie, guardado, esperas, pestana_nueva
        foco = vista.get("foco") or ""
        # Un paso que no sale no saca el cursor de un campo de contraseña: se sigue recordando.
        clave = campo if secreto(campo) else ""
        pestana_antes = pestana_nueva
        if tipo not in ("esperar", "acercar"):  # mirar o esperar no mueven el cursor
            pestana_nueva = ""
        if sola:
            sabe = getattr(pc, "id_de_app" if tipo == "abrir" else "clase_de_ventana", None) if tipo in ("abrir", "ventana") else None
            id_app = sabe(texto) if sabe else None
            falta = falta_en_sola(tipo, texto, id_app)
            if falta:  # el nombre vale, pero acá no lleva a una calculadora ni a un editor: se le dice cuál sí
                return f"{'abriste' if tipo == 'abrir' else 'fuiste a'} {texto[:60]}", falta, None
            por = fuera_de_sola(tipo, a, texto, vista, id_app)
            if por:
                raise FueraDeSola(por)
        if tipo == "esperar":
            esperas += 1
            if esperas > 2:  # la pantalla no está cargando: esperar más solo gasta miradas
                return "esperaste", "ya esperaste dos veces seguidas y la pantalla no cambia: hacé otro paso", False
            pc.esperar(1.5)
            return "esperaste", "", None
        esperas = 0
        if tipo == "acercar":
            caja = caja_ok(a.get("caja"), vista["ancho"], vista["alto"])
            if vista.get("detalle") or acercadas[0] >= MAX_ACERCAR or not caja:
                return "acercar", "no se puede acercar más: decidí con lo que ves", None
            acercadas[0] += 1
            return "miraste una zona de cerca", pc.acercar(caja, vista), None
        if tipo in ("abrir", "ventana"):
            campo, buscador = "", False
            if not texto.strip():
                campo = clave
                return tipo, "falta el nombre", None
            if tipo == "ventana" and ya_al_frente(texto, vista) and pasos and pasos[-1].get("tipo") in ("abrir", "ventana"):
                campo = clave
                return (f"fuiste a {texto[:60]}",
                        "ya estaba al frente: no hacía falta; seguí con el próximo paso del pedido", False)
            motivo = pc.abrir(texto) if tipo == "abrir" else pc.ventana(texto)
            if motivo:
                campo = clave
            return f"{'abriste' if tipo == 'abrir' else 'fuiste a'} {texto[:60]}", motivo, None if motivo else True
        if tipo in ("clic", "doble_clic"):
            etiqueta = " ".join(str(a.get("etiqueta") or "").split())[:80]
            que = f"{'doble clic' if tipo == 'doble_clic' else 'clic'} en «{etiqueta or 'algo sin nombre'}»"
            caja = caja_ok(a.get("caja"), vista["ancho"], vista["alto"])
            if not caja:
                return que, "la caja no sirve: [x0, y0, x1, y1] en píxeles de la captura", None
            por = riesgo_clic(a, pc.en_ventana(caja, vista), de_cerca=bool(vista.get("detalle")))
            preguntar = None
            if por:
                detalle = por + (" Escribí: " + " · ".join(e[:120] for e in escrito[-2:]) if escrito else "")
                preguntar = lambda: permiso(f"¿Toco «{etiqueta or 'ese botón'}»?", detalle)
            campo, buscador = "", False
            try:
                motivo, cambio = pc.clic(caja, vista, tipo == "doble_clic", preguntar)
            except BaseException:  # preguntó y no se tocó: la persona usó la compu o dijo que no
                campo = clave
                raise
            if not motivo:
                campo = etiqueta
                if secreto(etiqueta):
                    claves[foco] = etiqueta
                elif cambio is not False:
                    claves.pop(foco, None)
                guardado = guardado or bool(RE_GUARDAR.search(etiqueta))
                # Un clic no borra la marca de «todo seleccionado»: el cursor puede haber ido a otro lado, pero el documento
                # sigue seleccionado (un botón de formato no deselecciona). Solo lo borra escribir o una tecla que lo usa.
                if RE_TODO.search(etiqueta):
                    todas.add(foco)
            if clave and (motivo or cambio is False):
                campo = clave
            return que, motivo, cambio
        if tipo == "escribir":
            if not texto:
                return tipo, "falta el texto", None
            if secreto(campo) or foco in claves and not buscador:
                raise Secreto("Ahí va una contraseña, un código o una tarjeta. Eso lo escribís vos.")
            if web.es_tarjeta(texto):
                raise Secreto("Eso parece un número de tarjeta y no lo escribo. Ponelo vos.")
            if "\n" in texto and (not admite_renglones(vista, clasico) or buscador or RE_BUSCAR.search(campo or "")):
                return (f"escribir «{texto[:40]}»".replace("\n", RENGLON),
                        "acá cada renglón aprieta Enter: escribilo en una sola línea", None)
            if "\t" in texto and not admite_renglones(vista, clasico):  # fuera de un editor el tabulador cambia de campo
                texto = texto.replace("\t", " ")
            # Reemplazar lo seleccionado solo puede perder algo en un documento o un mensaje (no en una calculadora o un
            # buscador). Buscador es el que se abrió con el teclado (TECLA buscar o direccion): por la etiqueta de un clic no
            # alcanza, una pestaña que se llama «buscar.py» no es un buscador.
            if foco in todas and not buscador and (es_editor(vista) or vista.get("mensajes")):
                permiso("¿Reemplazo todo lo que está seleccionado?", f"Escribo: «{texto[:160]}»")
            motivo, cambio = pc.escribir(texto, vista)
            if not motivo:
                escrito.append(texto)
                if not buscador:  # lo que se escribe en el buscador no toca la selección del documento
                    if foco in todas:
                        reemplazadas.add(foco)
                    # La marca se borra solo si la escritura salió bien. En una ventana en duda (se cambió de pestaña con todo
                    # seleccionado) no se borra ninguna: se pudo escribir en la otra pestaña, y la primera sigue seleccionada.
                    if foco not in dudosas:
                        todas.discard(foco)
            # en la historia, un paso por renglón; y si el texto llegó cortado (por largo) se dice, no se pierde callado
            corte = " (el texto era más largo y se cortó: mirá hasta dónde quedó escrito y seguí desde ahí en otro ESCRIBIR)"
            return f"escribiste «{texto[:80]}»".replace("\n", RENGLON) + (corte if a.get("cortado") and not motivo else ""), motivo, cambio
        if tipo == "tecla":
            tecla = a.get("tecla")
            if tecla not in TECLAS:
                return f"tecla {str(tecla)[:20]}", "esa tecla no se usa", None
            por = riesgo_tecla(tecla, vista, campo, pedido, copie)
            # Lo mismo que al escribir con todo seleccionado: pegar ahí reemplaza el documento o el mensaje entero, y en un
            # editor Enter y Tab también escriben encima de la selección.
            if foco in todas and not buscador and (tecla == "pegar" and (es_editor(vista) or vista.get("mensajes"))
                                                   or tecla in ("enter", "tab") and es_editor(vista)):
                permiso("¿Reemplazo todo lo que está seleccionado?",
                        " ".join(filter(None, ("Pego encima lo que hay copiado." if tecla == "pegar" else f"La tecla {tecla} escribe encima.", por))))
            elif por:
                detalle = por + (f" Escribí: «{escrito[-1][:160]}»." if tecla == "enter" and escrito else "")
                permiso("¿Aprieto Enter?" if tecla == "enter" else f"¿Aprieto {tecla.replace('-', ' ')}?", detalle)
            motivo, cambio = pc.tecla(tecla, vista)
            if not motivo:
                if not clasico and foco:
                    if tecla == "nueva-pestana" and cambio is not False:
                        pestana_nueva = foco
                    elif (tecla == "direccion" and pestana_antes == foco
                          and RE_NAVEGADOR_ENTERO.match((vista.get("clase") or "").strip())):
                        cambio = True  # en una pestaña nueva el cursor ya está en la barra: ctrl+L puede no cambiar nada a la vista
                copie, guardado = copie or tecla == "copiar", guardado or tecla == "guardar"
                if not buscador:  # con el cursor en el buscador, las teclas van ahí y no al documento
                    if tecla in ("enter", "tab", "pegar") and foco in todas:
                        reemplazadas.add(foco)  # estas también escriben o pegan encima de lo seleccionado
                    if tecla == "seleccionar-todo":
                        todas.add(foco)
                    elif tecla in ("deshacer", "rehacer") and foco in reemplazadas:
                        todas.add(foco)  # algunos editores vuelven a seleccionar lo reemplazado al deshacer
                    elif tecla in _CAMBIO_PESTANA:
                        if foco in todas:  # otra pestaña: no se sabe si lo seleccionado está en esta o en la anterior
                            dudosas.add(foco)
                    elif tecla in _SUELTAN_SELECCION and foco not in dudosas:
                        todas.discard(foco)
                if tecla in ("direccion", "buscar"):
                    # Lo que se escriba después va al buscador y no encima de lo seleccionado solo si la tecla abrió
                    # algo: si no cambió nada en la pantalla, o es «direccion» en un editor (ahí ese atajo es otra cosa:
                    # alinear, guardar todo), el cursor sigue en el documento.
                    # Si no cambió nada, no se sabe qué campo quedó en foco: «búsqueda» solo si cambió
                    campo = "búsqueda" if cambio is not False else ""
                    buscador = cambio is not False and not (tecla == "direccion" and es_editor(vista))
                elif tecla not in ("seleccionar-todo", "negrita", "cursiva", "subrayado") and not (clave and cambio is False):
                    campo, buscador = "", False
            return f"tecla {tecla}", motivo, cambio
        return str(tipo)[:20], "ese paso no existe", None

    try:
        desde = 1
        while True:
            try:
                for turno in range(desde, MAX_TURNOS + 1):
                    seguir()
                    if reloj() - inicio - espera > MAX_SEGUNDOS:
                        return fin("tope", "Me pasé del tiempo y frené antes de terminar.")
                    avisar_progreso()
                    vista = pc.ver()
                    # Modo rápido: lo que la IA siguió escribiendo del turno anterior termina mientras se mira la pantalla.
                    # Si hubo que esperarla más que un momento, esa mirada ya es vieja y se mira otra vez (en modo clásico se
                    # la esperó antes de mirar, como siempre).
                    if cobrar() > ESPERA_VIEJA_S:
                        seguir()
                        d = vista.get("detalle")
                        if d and d.get("zona"):  # el acercamiento se usa una sola vez: se pide otra vez para la mirada nueva
                            pc.acercar(list(d["zona"]), vista)
                        vista = pc.ver()
                    # Si la pantalla ya no es la que había cuando ese paso no hizo nada (la app terminó de cargar, se cerró
                    # un cartel), reintentar vale. Sin poder compararlas, también.
                    if igual is not None and not (misma and vista_igual is not None and misma(vista_igual, vista)):
                        igual = vista_igual = None
                    if usd >= MAX_USD:
                        return fin("tope", "Llegué al tope de gasto de esta tarea y frené antes de terminar.")
                    caro, fuerte = fuerte, False
                    t_turno = reloj()
                    acciones, costo = pensar(armar_mensaje(pedido, hoy, historia, vista, turno, sola), (vista.get("detalle") or vista)["imagen"], caro)
                    usd += costo
                    flujo[0] = acciones if hasattr(acciones, "cerrar") else None
                    # En modo clásico lo que no se pudo leer no existe, como siempre (el lector de líneas ya no lo manda;
                    # esto es por si llega de otro lado).
                    cola = Cola((x for x in (acciones or ()) if not (isinstance(x, dict) and x.get("tipo") == "invalido")) if clasico else acciones)
                    seguir()
                    if cola.mirar() is None:
                        vacias += 1
                        if vacias >= 2:
                            return fin("error", "No supe cómo seguir.")
                        historia.append("no escribiste ningún comando: escribí las líneas de comando, una por paso")
                        fuerte = True
                        continue
                    n = 0
                    cambio = None
                    ciego = False   # la IA no vio la pantalla de ahora: se miró acá, después de ABRIR
                    toco = False    # modo rápido: en este turno ya hubo un clic (después no se selecciona todo sin mirar)
                    movido = False  # modo rápido: en este turno hubo un paso que pudo llevar el cursor a otro lugar
                    while n < max_acciones:
                        a = cola.siguiente()
                        if a is None:
                            break
                        if a.get("tipo") == "invalido":
                            # Ni eso ni lo que venía después: lo que sigue contaba con ese paso.
                            historia.append(f"no pude leer la línea «{str(a.get('texto') or '')[:60]}»: no hice eso ni lo que seguía; "
                                            "cada orden va en un solo renglón, en mayúsculas, sin número de lista y con el "
                                            f"formato exacto (un texto de varios renglones, en un solo ESCRIBIR con {RENGLON}). "
                                            "Si era un comentario, no lo escribas: mandá solo las órdenes")
                            if n == 0:
                                # Un turno sin ningún paso. Se cuenta aparte del que no trae comandos y aguanta uno más:
                                # acá la IA sí mandó órdenes, pero delante puso un renglón que no se pudo leer (muchas veces
                                # un comentario con forma de etiqueta, «Pantalla: …»), y con dos seguidos la tarea se moría
                                # sin haber hecho nada. El lector no se afloja.
                                ilegibles += 1
                                if ilegibles >= MAX_ILEGIBLES:
                                    return fin("error", "No supe cómo seguir.")
                                fuerte = True
                            break
                        vacias = ilegibles = 0
                        n += 1
                        if n == 1:  # cuánto tardó la IA en dar el primer paso (mide la IA, no la compu)
                            medidas.append({"turno": turno, "desde_pedido_s": round(reloj() - inicio, 2),
                                            "primera_accion_s": round(reloj() - t_turno, 2)})
                        seguir()
                        tipo = a.get("tipo")
                        if vista.get("detalle") and a.get("caja"):
                            a = {**a, "caja": de_cerca(a["caja"], vista["detalle"])}
                        texto = a.get("texto") if isinstance(a.get("texto"), str) else ""
                        if tipo == "escribir" and not clasico and not a.get("literal"):
                            texto = con_renglones(texto)
                        if tipo == "escribir" and not clasico and movido and "\n" in texto:
                            # Cada renglón es un Enter: si el clic de este turno cayó en un campo de un solo renglón (un
                            # nombre de archivo, «ir a la línea»), el primer Enter acepta eso y el resto se escribe en otro
                            # lado. Y dónde vale escribir renglones se decidió con la mirada de antes: con una pestaña nueva
                            # en el medio, lo que era un mensaje (Shift+Enter) ya es la barra de direcciones (Enter). Antes
                            # de varios renglones, la IA ve dónde quedó el cursor.
                            historia.append("no escribí los renglones: después de un CLIC o de una tecla que cambia de lugar, mirá "
                                            "en la captura nueva dónde quedó el cursor y recién ahí escribí el texto de varios renglones")
                            break
                        if tipo == "necesito":
                            return fin("necesito", corta_necesito(texto) or "Necesito que sigas vos.")
                        if tipo == "listo":
                            if n > 1:  # pensado antes de ver qué pasó: no prueba nada, en ninguno de los dos modos
                                historia.append("`listo` va solo: mirá la captura nueva y recién ahí decidí")
                                break
                            if pide_guardar(pedido) and not guardado and not dudas:
                                dudas, fuerte = dudas + 1, True
                                historia.append("`listo` rechazado: pidió guardar y todavía no guardaste")
                                break
                            sin_dato = falta_respuesta(pedido, texto)
                            if sin_dato and dudas < 2:
                                dudas, fuerte = dudas + 1, True
                                historia.append(sin_dato)
                                break
                            # Si las palabras están en pantalla alcanza; si no, lo confirma el otro modelo mirando de nuevo.
                            # Sin evidencia no hay «listo», también cuando mira el modelo caro; y todos
                            # los números de la evidencia tienen que estar en pantalla. Lo demás sigue como antes.
                            evidencia = str(a.get("evidencia") or "").strip()
                            # 5.ª revisión: «-», «.», «ninguna» o «nada» no son evidencia; cuentan como vacía.
                            if not re.search(r"\w", evidencia) or web.normal(evidencia).strip(" .") in SIN_EVIDENCIA:
                                evidencia = ""
                            numeros = getattr(pc, "numeros_en_pantalla", None)
                            en_pantalla = bool(evidencia) and (numeros is None or numeros(evidencia, vista))
                            if en_pantalla and (caro or pc.comprobar(a.get("evidencia"), vista)):
                                extra["evidencia"] = str(a.get("evidencia") or "")[:300]
                                cerrar = getattr(pc, "cerrar_nuevas", None)
                                if cerrar and es_lectura(pedido):  # una pregunta no deja ventanas abiertas; una acción, nada se cierra
                                    cerrar()
                                return fin("listo", texto.strip() or "Listo.")
                            fuerte = True
                            if caro:
                                sin_comprobar += 1
                                if sin_comprobar >= 2:  # insistir no lo va a arreglar: se dice tal cual, y no cuenta como «listo»
                                    dicho = texto.strip()
                                    if dicho and dicho[-1] not in ".!?…":
                                        dicho += "."
                                    return fin("tope", dicho, "No lo pude comprobar en la pantalla.")
                            historia.append("dijiste `listo`, pero la evidencia no se encontró: mirá bien si está TODO hecho; si falta algo, seguí"
                                            if evidencia else "dijiste `listo` sin evidencia: en el próximo LISTO decí qué se ve en la pantalla")
                            break
                        if ciego and tipo in ("clic", "doble_clic", "acercar"):  # su lugar era de la pantalla anterior
                            historia.append("no se hicieron los pasos que seguían: mirá la captura nueva")
                            break
                        firma = (tipo, texto, a.get("tecla"), a.get("etiqueta"), a.get("cartel"))
                        repetidas[firma] = repetidas.get(firma, 0) + 1
                        # Acercar tiene su propio tope (MAX_ACERCAR): acá cortaba la tarea al cuarto intento.
                        se_repite = tipo in ("esperar", "acercar") or a.get("tecla") in REPETIBLES
                        if not se_repite and repetidas[firma] > MAX_REPETIDA:
                            return fin("tope", "Repetí el mismo paso varias veces, así que frené.")
                        exacta = firma_exacta(a, tipo, texto)
                        if not clasico and not se_repite and exacta == igual:
                            # Lo mismo que recién no cambió nada, tal cual: no se hace otra vez (regla de Freefall).
                            sin_efecto, fuerte = sin_efecto + 1, True
                            historia.append(f"no repetí {nombre_paso(a, tipo, texto)}: recién lo hiciste igual y no cambió nada; "
                                            "probá otro camino")
                            if sin_efecto >= MAX_SIN_EFECTO:
                                return fin("tope", "Probé varias formas y no cambió nada, así que frené.")
                            break
                        hecho, motivo, cambio = hacer(a, tipo, texto, vista)
                        igual, vista_igual = (exacta, vista) if cambio is False and not motivo else (None, None)
                        toco = toco or not clasico and tipo in ("clic", "doble_clic")
                        movido = movido or not clasico and mueve_de_lugar(tipo, a)
                        if motivo or cambio is False:
                            sin_efecto, fuerte = sin_efecto + 1, True
                        elif cambio:
                            sin_efecto = 0
                        if not motivo and tipo != "acercar":  # mirar no es un paso: no va a las recetas
                            frase[0] = frase_progreso(tipo, texto, a)
                            pasos.append({"tipo": tipo, "app": vista.get("clase") or "", "que": hecho, "t": turno,
                                          **_para_repetir(a, tipo, texto, vista)})
                        historia.append(hecho + (f" → {motivo}" if motivo else
                                                 " → no cambió nada en la pantalla: no lo des por hecho" if cambio is False else ""))
                        if sin_efecto >= MAX_SIN_EFECTO:
                            return fin("tope", "Probé varias formas y no cambió nada, así que frené.")
                        avisar_progreso()
                        # Se encadena solo lo que no necesita mirar: tocar un campo y escribir, o escribir y seguir.
                        sig = cola.mirar()  # la próxima línea ya escrita, o None
                        # Después de un clic de este turno no se selecciona todo sin mirar, tampoco con un ESCRIBIR en el
                        # medio: si el clic cayó en el documento y no en un campo, lo que sigue lo reemplaza entero.
                        a_todo = toco and sig is not None and sig.get("tipo") == "tecla" and sig.get("tecla") == "seleccionar-todo"
                        # Sin que la IA haya visto esta pantalla, cada paso tiene que verse: si no, mejor que mire.
                        if not motivo and not a_todo and encadena(tipo, a, sig, cambio, vista, clasico) and (cambio is True or not ciego):
                            continue
                        # Después de ABRIR, los pasos de teclado que ya venían escritos se hacen sin otra consulta: se mira
                        # acá, y solo si quedó en foco una ventana que Lexa acaba de crear y es un lugar donde se puede
                        # escribir sin verlo (a_ciegas). Los clics esperan a la IA, y después de VENTANA siempre mira ella:
                        # esa ventana ya existía.
                        if not motivo and llego and tipo == "abrir" and n < max_acciones and sig is not None:
                            seguir()
                            nueva = pc.ver()
                            if llego(nueva) and a_ciegas(nueva, sig):
                                vista, ciego = {**nueva, "ciego": True}, True  # ciego: el cambio se mide solo en esa ventana
                                continue
                        if sig is not None:
                            historia.append("no se hicieron los pasos que seguían: mirá la captura nueva")
                        break
                    if flujo[0] is not None:
                        # Lo que la IA siga escribiendo no se usa, pero se cobra. En modo rápido se la corta y se cobra
                        # después de la próxima mirada; en modo clásico se la espera acá, antes de mirar, como siempre.
                        cortar = None if clasico else getattr(flujo[0], "parar", None)
                        cortar() if cortar else cobrar()
                    if medidas and medidas[-1]["turno"] == turno:
                        medidas[-1]["turno_s"] = round(reloj() - t_turno, 2)
                    if usd >= MAX_USD:
                        return fin("tope", "Llegué al tope de gasto de esta tarea y frené antes de terminar.")
                return fin("tope", f"Miré {MAX_TURNOS} veces y no terminé, así que frené.")
            except Retomar:
                cobrar()  # lo que la IA seguía escribiendo no se usa, pero se cobra
                igual = vista_igual = None
                # La persona tocó la compu: no se sabe dónde quedó el cursor. Un buscador viejo no sirve para decidir si
                # Enter pregunta.
                # Lo que se tocó se sigue recordando solo si es un campo de contraseña, código o tarjeta: así ESCRIBIR sigue
                # frenando ahí.
                buscador, pestana_nueva = False, ""
                if not secreto(campo):
                    campo = ""
                historia.append("no se hicieron los pasos que seguían: la persona usó la compu un momento, mirá la captura nueva")
                desde = max(1, turno)  # el mismo turno otra vez: esperar a la persona no gasta miradas
    except Frenado as e:
        return fin("frenado", str(e) or "Listo, frené.")
    except (Secreto, FueraDeSola) as e:
        return fin("necesito", str(e))
    except FallaIA as e:
        return fin("error", str(e))
