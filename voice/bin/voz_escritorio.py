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
MAX_ACCIONES = 4        # por turno
MAX_SIN_EFECTO = 3      # pasos seguidos que no cambian nada
MAX_REPETIDA = 3        # el mismo paso en toda la tarea
MAX_HISTORIA = 14
MAX_ACERCAR = 3         # miradas de cerca por tarea (cada una es un turno más)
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
   Solo en tu turno, cuando la captura de AHORA muestre el resultado. Que exista un botón no prueba que se usó.
   Lo que quedó hecho es una o dos oraciones para decir en voz alta, en el idioma del pedido.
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

Reglas:
- Hacé solo lo pedido. No envíes, compres, publiques, borres ni cierres nada que la persona no haya pedido.
- Nunca pongas contraseñas, códigos ni tarjetas, ni uses una terminal. Si hace falta, NECESITO.
- Si viene la lista BOTONES (caja | qué es | nombre), esas cajas son exactas: para tocar uno copiá su caja y su nombre tal cual.
- Si un paso no cambió nada, probá otro camino. No lo repitas.
- Para completar un campo: CLIC en el campo y ESCRIBIR, en ese orden.
""" + voz_seguridad.REGLA_DATOS


def _teclas_linea():
    return ", ".join(sorted(TECLAS))


SISTEMA = SISTEMA.replace("{teclas}", _teclas_linea())


# ------------------------------------------------------------------ qué se pregunta

_INI, _FIN = r"(?<!\w)(?:", r")(?!\w)"
RE_BUSCAR = re.compile(_INI + r"busc\w*|b[uú]squeda|search\w*|find|filtr\w*|filter|url|direcci[oó]n web|barra de direcciones|"
                       r"address bar|omnibox" + _FIN, re.I)
RE_GUARDAR = re.compile(_INI + r"guard[aáeo]\w*|sav(?:e|ed|ing)" + _FIN, re.I)
RE_SIN_GUARDAR = re.compile(r"\b(?:sin guardar|no (?:lo |la |los |las )?guard\w+|without saving|do not save|don.t save)\b", re.I)
# Editores donde Enter es un renglón y nada más. Los que traen terminal adentro (VS Code, Cursor) no están.
RE_EDITOR = re.compile(r"kate|kwrite|gedit|gnome-text-editor|texteditor|mousepad|xed|pluma|featherpad|"
                       r"libreoffice-writer|obsidian|marktext|abiword", re.I)


def pide_guardar(pedido):
    return bool(RE_GUARDAR.search(pedido or "")) and not RE_SIN_GUARDAR.search(pedido or "")


def es_editor(vista):
    return bool(RE_EDITOR.search(vista.get("clase") or ""))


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
    """Lo que necesita, en dos oraciones como mucho (regla del usuario: Lexa habla poco)."""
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
    return {"tipo": "escritorio", "nombre": "lo de siempre", "pedido": t.get("pedido") or pedido, "pasos": t["pasos"],
            "evidencia": t["evidencia"], "texto_final": corta(t.get("texto") or "Listo."), "automatica": True}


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


def repetidor(receta, texto_final="Listo."):
    """Hace de "IA": devuelve los pasos guardados, un turno a la vez. Los frenos, las preguntas y el "no cambió nada" los pone
    correr() igual que con la IA real; si un paso no sale o cambió la app o la pantalla, levanta FallaIA con ROTA.
    ia(mensaje, imagen, fuerte) -> (acciones, 0.0)"""
    turnos = {}
    for p in receta.get("pasos") or []:
        turnos.setdefault(p.get("t", 0), []).append(p)
    cola = [turnos[t] for t in sorted(turnos)]
    estado = {"hechas": 0, "listo": False}

    def ia(mensaje, imagen=None, fuerte=False):
        lineas = mensaje.split("LO QUE YA HICISTE:\n", 1)[-1].split("\n\n", 1)[0].splitlines()
        nuevas = lineas[-(estado["hechas"] + 2):] if estado["hechas"] else []
        if any(re.search(r" → |no cambió nada|no se hicieron|rechazado|no lo des por hecho", l) for l in nuevas):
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
            a = {k: p[k] for k in ("tipo", "texto", "tecla", "caja", "etiqueta", "cartel", "riesgo") if k in p}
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


def armar_mensaje(pedido, hoy, historia, vista, turno):
    hechos = "\n".join(f"- {h}" for h in historia[-MAX_HISTORIA:]) or "- nada todavía"
    d = vista.get("detalle")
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


def correr(pedido, pc, ia, confirmar, hoy="", frenado=lambda: False, reloj=None, hecho_antes=()):
    """Cumple el pedido. Devuelve {estado, texto, usd, turnos, pasos}; estado: listo, necesito, frenado, tope o error.
    pc: ver, abrir, ventana, clic, escribir, tecla, esperar, comprobar, persona, pausa.
    ia(mensaje, imagen, fuerte) -> (acciones | None, usd). confirmar(pregunta, detalle) -> bool."""
    import time
    reloj = reloj or time.monotonic
    inicio, espera = reloj(), 0.0
    historia, pasos, repetidas = list(hecho_antes), [], {}
    esperas = 0  # ESPERAR seguidos
    usd, vacias, sin_efecto, turno = 0.0, 0, 0, 0
    fuerte = False           # el próximo turno lo mira el modelo caro
    dudas, guardado, copie = 0, False, False
    campo, todo = "", False  # lo último que se tocó; si quedó todo seleccionado
    escrito = []

    extra = {}   # la prueba con la que terminó: sirve para guardar la tarea como receta
    ultimo_aviso, frase = None, [""]  # avisos de progreso
    acercadas = [0]
    medidas, flujo = [], [None]  # tiempos por turno; la IA que todavía escribe (ver Flujo en voz-escritorio)

    def fin(estado, texto):
        nonlocal usd
        if flujo[0] is not None:  # la IA siguió escribiendo: se cobra lo que quedó
            usd += flujo[0].cerrar()
            flujo[0] = None
        return {"estado": estado, "texto": corta(texto), "usd": round(usd, 6), "turnos": turno, "pasos": pasos,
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

    def hacer(a, tipo, texto, vista):
        """Un paso. Devuelve (qué hizo, motivo si no salió, si cambió algo: True, False o None si no se sabe)."""
        nonlocal campo, todo, copie, guardado, esperas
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
            campo, todo = "", False
            if not texto.strip():
                return tipo, "falta el nombre", None
            if tipo == "ventana" and ya_al_frente(texto, vista) and pasos and pasos[-1].get("tipo") in ("abrir", "ventana"):
                return (f"fuiste a {texto[:60]}",
                        "ya estaba al frente: no hacía falta; seguí con el próximo paso del pedido", False)
            motivo = pc.abrir(texto) if tipo == "abrir" else pc.ventana(texto)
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
            campo, todo = "", False
            motivo, cambio = pc.clic(caja, vista, tipo == "doble_clic", preguntar)
            if not motivo:
                campo = etiqueta
                guardado = guardado or bool(RE_GUARDAR.search(etiqueta))
            return que, motivo, cambio
        if tipo == "escribir":
            if not texto:
                return tipo, "falta el texto", None
            if campo and web.campo_secreto({"nombre": campo, "busqueda": bool(RE_BUSCAR.search(campo))}):
                raise Secreto("Ahí va una contraseña, un código o una tarjeta. Eso lo escribís vos.")
            if web.es_tarjeta(texto):
                raise Secreto("Eso parece un número de tarjeta y no lo escribo. Ponelo vos.")
            if "\n" in texto and not (es_editor(vista) or vista.get("mensajes")):
                return f"escribir «{texto[:40]}»", "acá cada renglón aprieta Enter: escribilo en una sola línea", None
            # Reemplazar lo seleccionado solo puede perder algo en un documento o un mensaje (no en una calculadora o un buscador).
            if todo and not RE_BUSCAR.search(campo or "") and (es_editor(vista) or vista.get("mensajes")):
                permiso("¿Reemplazo todo lo que está seleccionado?", f"Escribo: «{texto[:160]}»")
            todo = False
            motivo, cambio = pc.escribir(texto, vista)
            if not motivo:
                escrito.append(texto)
            return f"escribiste «{texto[:80]}»", motivo, cambio
        if tipo == "tecla":
            tecla = a.get("tecla")
            if tecla not in TECLAS:
                return f"tecla {str(tecla)[:20]}", "esa tecla no se usa", None
            por = riesgo_tecla(tecla, vista, campo, pedido, copie)
            if por:
                detalle = por + (f" Escribí: «{escrito[-1][:160]}»." if tecla == "enter" and escrito else "")
                permiso("¿Aprieto Enter?" if tecla == "enter" else f"¿Aprieto {tecla.replace('-', ' ')}?", detalle)
            motivo, cambio = pc.tecla(tecla, vista)
            if not motivo:
                copie, guardado = copie or tecla == "copiar", guardado or tecla == "guardar"
                todo = tecla == "seleccionar-todo"
                if tecla in ("direccion", "buscar"):
                    campo = "búsqueda"
                elif tecla not in ("seleccionar-todo", "negrita", "cursiva", "subrayado"):
                    campo = ""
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
                    caro, fuerte = fuerte, False
                    t_turno = reloj()
                    acciones, costo = pensar(armar_mensaje(pedido, hoy, historia, vista, turno), (vista.get("detalle") or vista)["imagen"], caro)
                    usd += costo
                    flujo[0] = acciones if hasattr(acciones, "cerrar") else None
                    cola = Cola(acciones)
                    seguir()
                    if cola.mirar() is None:
                        vacias += 1
                        if vacias >= 2:
                            return fin("error", "No supe cómo seguir.")
                        historia.append("no escribiste ningún comando: escribí las líneas de comando, una por paso")
                        fuerte = True
                        continue
                    vacias = 0
                    n = 0
                    while n < MAX_ACCIONES:
                        a = cola.siguiente()
                        if a is None:
                            break
                        n += 1
                        if n == 1:  # cuánto tardó la IA en dar el primer paso (mide la IA, no la compu)
                            medidas.append({"turno": turno, "desde_pedido_s": round(reloj() - inicio, 2),
                                            "primera_accion_s": round(reloj() - t_turno, 2)})
                        seguir()
                        tipo = a.get("tipo")
                        if vista.get("detalle") and a.get("caja"):
                            a = {**a, "caja": de_cerca(a["caja"], vista["detalle"])}
                        texto = a.get("texto") if isinstance(a.get("texto"), str) else ""
                        if tipo == "necesito":
                            return fin("necesito", corta_necesito(texto) or "Necesito que sigas vos.")
                        if tipo == "listo":
                            if n > 1:  # pensado antes de ver qué pasó: no prueba nada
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
                            if caro or pc.comprobar(a.get("evidencia"), vista):
                                extra["evidencia"] = str(a.get("evidencia") or "")[:300]
                                cerrar = getattr(pc, "cerrar_nuevas", None)
                                if cerrar and es_lectura(pedido):  # una pregunta no deja ventanas abiertas; una acción, nada se cierra
                                    cerrar()
                                return fin("listo", texto.strip() or "Listo.")
                            fuerte = True
                            historia.append("dijiste `listo`, pero la evidencia no se encontró: mirá bien si está TODO hecho; si falta algo, seguí")
                            break
                        firma = (tipo, texto, a.get("tecla"), a.get("etiqueta"), a.get("cartel"))
                        repetidas[firma] = repetidas.get(firma, 0) + 1
                        # Acercar tiene su propio tope (MAX_ACERCAR): acá cortaba la tarea al cuarto intento.
                        if tipo not in ("esperar", "acercar") and a.get("tecla") not in REPETIBLES and repetidas[firma] > MAX_REPETIDA:
                            return fin("tope", "Repetí el mismo paso varias veces, así que frené.")
                        hecho, motivo, cambio = hacer(a, tipo, texto, vista)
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
                        sigue = sig.get("tipo") if sig else None
                        if motivo or not (tipo == "escribir" or tipo == "clic" and sigue == "escribir"
                                          or tipo == "tecla" and a.get("tecla") in ("direccion", "buscar", "seleccionar-todo", "nueva-pestana")
                                          and sigue == "escribir"):
                            if sig is not None:
                                historia.append("no se hicieron los pasos que seguían: mirá la captura nueva")
                            break
                    if flujo[0] is not None:  # lo que la IA siguió escribiendo después de los pasos que hicimos no se usa, pero se cobra
                        usd += flujo[0].cerrar()
                        flujo[0] = None
                    if medidas and medidas[-1]["turno"] == turno:
                        medidas[-1]["turno_s"] = round(reloj() - t_turno, 2)
                    if usd >= MAX_USD:
                        return fin("tope", "Llegué al tope de gasto de esta tarea y frené antes de terminar.")
                return fin("tope", f"Miré {MAX_TURNOS} veces y no terminé, así que frené.")
            except Retomar:
                if flujo[0] is not None:  # lo que la IA seguía escribiendo no se usa, pero se cobra
                    usd += flujo[0].cerrar()
                    flujo[0] = None
                historia.append("no se hicieron los pasos que seguían: la persona usó la compu un momento, mirá la captura nueva")
                desde = max(1, turno)  # el mismo turno otra vez: esperar a la persona no gasta miradas
    except Frenado as e:
        return fin("frenado", str(e) or "Listo, frené.")
    except Secreto as e:
        return fin("necesito", str(e))
    except FallaIA as e:
        return fin("error", str(e))
