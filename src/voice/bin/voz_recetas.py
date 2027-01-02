"""Recetas de Lexa: una tarea del piloto que salió bien, guardada con su nombre para repetirla sin IA.

Qué se guarda: los pasos que hizo el piloto (web o escritorio) y la prueba con la que terminó. Repetirla es pasarle esos
mismos pasos al mismo bucle del piloto, con la misma comprobación y los mismos frenos de siempre (ver voz_piloto.repetidor y
voz_escritorio.repetidor): si un paso no sale, o la prueba final no aparece, el piloto sigue con la IA.
Enviar, pagar, publicar o borrar vuelve a pedir tu Sí en cada repetición: la receta no lo aprueba de antemano.
Todo local, 0600, en ~/.local/share/lexa-recetas/recetas.json (VOZ_RECETAS_DIR lo cambia, para pruebas).
"""
import json
import os
import re
import time
import unicodedata

DIR = os.environ.get("VOZ_RECETAS_DIR") or os.path.expanduser("~/.local/share/lexa-recetas")
MAX_RECETAS = 60
MAX_PASOS = 60
# Nombres que no se pueden usar: son palabras de las propias órdenes.
RESERVADOS = {"eso", "esto", "esa", "esta", "algo", "todo", "lista", "recetas", "receta", "mi voz", "aprende", "para", "segui"}


def _archivo():
    return os.path.join(os.environ.get("VOZ_RECETAS_DIR") or DIR, "recetas.json")


def clave(nombre):
    """El nombre para comparar: sin tildes, mayúsculas ni signos."""
    s = unicodedata.normalize("NFKD", (nombre or "").casefold())
    return " ".join(re.sub(r"[^\w\s]|_", " ", "".join(c for c in s if not unicodedata.combining(c))).split())


def nombre_valido(nombre):
    """"" si sirve; si no, por qué no."""
    k = clave(nombre)
    if len(k) < 2 or len(k.split()) > 5:
        return "El nombre tiene que tener de una a cinco palabras."
    if k in RESERVADOS:
        return "Ese nombre no sirve, elegí otro."
    return ""


def cargar():
    try:
        with open(_archivo(), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def _escribir(d):
    os.makedirs(os.path.dirname(_archivo()), mode=0o700, exist_ok=True)
    fd = os.open(_archivo() + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(_archivo() + ".tmp", _archivo())


def buscar(nombre):
    """La receta con ese nombre (como dict) o None."""
    return cargar().get(clave(nombre))


def nombres():
    """Los nombres guardados, tal cual se escribieron."""
    return [r.get("nombre", k) for k, r in cargar().items()]


def borrar(nombre):
    d = cargar()
    if clave(nombre) not in d:
        return False
    del d[clave(nombre)]
    _escribir(d)
    return True


def guardar(nombre, receta):
    """Guarda (o reemplaza) la receta. (ok, mensaje)."""
    por_que = nombre_valido(nombre)
    if por_que:
        return False, por_que
    d = cargar()
    if clave(nombre) not in d and len(d) >= MAX_RECETAS:
        return False, f"No puedo guardar más de {MAX_RECETAS} recetas."
    d[clave(nombre)] = {**receta, "nombre": " ".join(nombre.split()), "creada": time.strftime("%F %T")}
    _escribir(d)
    return True, ""


# ------------------------------------------------------------------ de dónde sale la receta

def _carpeta(tipo):
    if tipo == "web":
        return os.environ.get("VOZ_PILOTO_DIR") or os.path.expanduser("~/.local/share/lexa-piloto")
    return os.environ.get("VOZ_ESCRITORIO_DIR") or os.path.expanduser("~/.local/share/lexa-escritorio")


def ultima_tarea():
    """(tipo, tarea) de la última tarea de los dos pilotos, la más nueva por fecha; (None, None) si no hay."""
    mejor = (None, None)
    for tipo in ("web", "escritorio"):
        try:
            with open(os.path.join(_carpeta(tipo), "tareas.jsonl"), encoding="utf-8") as f:
                filas = [json.loads(l) for l in f if l.strip()]
        except (OSError, ValueError):
            continue
        if filas and isinstance(filas[-1], dict) and (mejor[1] is None or str(filas[-1].get("fecha")) >= str(mejor[1].get("fecha"))):
            mejor = (tipo, filas[-1])
    return mejor


def se_puede_repetir(tipo, pasos):
    """Los pasos traen lo necesario para hacerse de nuevo (las tareas viejas guardaban solo un resumen)."""
    if not isinstance(pasos, list) or not 1 <= len(pasos) <= MAX_PASOS:
        return False
    for p in pasos:
        if not isinstance(p, dict) or "t" not in p:
            return False
        t = p.get("tipo")
        if tipo == "web" and (t in ("clic", "escribir", "elegir") and not p.get("linea") or t == "ir" and not p.get("url")
                              or t == "tecla" and not p.get("tecla")):
            return False
        if tipo == "escritorio" and (t in ("abrir", "ventana", "escribir") and not p.get("texto")
                                     or t in ("clic", "doble_clic") and not (p.get("caja") and p.get("pantalla"))
                                     or t == "tecla" and not p.get("tecla")):
            return False
    return True


def desde_ultima(nombre):
    """Arma la receta con la última tarea. (receta, mensaje): receta es None si no se puede, y el mensaje dice por qué."""
    tipo, t = ultima_tarea()
    if not t:
        return None, "Todavía no hice ninguna tarea para guardar."
    if t.get("estado") != "listo":
        return None, "La última tarea no salió bien, así que no la guardo."
    if not se_puede_repetir(tipo, t.get("pasos")):
        return None, "Esa tarea no guardó sus pasos. Pedímela de nuevo y ahí la guardo."
    # sola: la tarea arrancó por voz sin «encargate de…» (solo calculadora o editor de texto). La receta lo conserva: si un
    # día no sale igual y sigue la IA, sigue con ese mismo límite y no con todos los permisos.
    r = {"tipo": tipo, "pedido": t.get("pedido") or "", "pasos": t["pasos"], "evidencia": t.get("evidencia") or "",
         "inicio": t.get("inicio") or "", "en": t.get("en") or "", **({"sola": True} if t.get("sola") else {})}
    ok, por_que = guardar(nombre, r)
    return (r, "") if ok else (None, por_que)
