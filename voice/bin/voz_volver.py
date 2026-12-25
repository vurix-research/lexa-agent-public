"""Memoria para "volvé como estaba": qué cambió con cada orden de Lexa. Local, sin IA.
voz-ir-a llama a foto() antes de la orden y a anotar() después; voz-volver usa ultimo() y repone SOLO lo que esa orden
cambió, así no toca lo que moviste vos. Vale VIGENCIA segundos y guarda las últimas MAXIMO órdenes."""
import json
import os
import re
import subprocess
import time

VIGENCIA = 900
MAXIMO = 8
_INVERSA = {"voz-media pausa": "voz-media play", "voz-media play": "voz-media pausa", "voz-media siguiente": "voz-media anterior",
            "voz-media anterior": "voz-media siguiente"}
# Órdenes que no cuentan: deshacer, esperar o preguntar no son "lo último que hiciste".
_NO_CUENTAN = ("voz-volver", "voz-luego", "voz-hora", "voz-hablar", "voz-clima")


def carpeta():
    d = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache/voz/run"), "voz")
    os.makedirs(d, mode=0o700, exist_ok=True)
    return d


def _leer(nombre, defecto):
    try:
        with open(os.path.join(carpeta(), nombre), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defecto


def _escribir(nombre, dato):
    ruta = os.path.join(carpeta(), nombre)
    with open(ruta + ".tmp", "w", encoding="utf-8") as f:
        json.dump(dato, f, ensure_ascii=False)
    os.replace(ruta + ".tmp", ruta)


def estado(clientes):
    """Ventanas, foco, volumen y brillo de ahora."""
    def lanzar(*cmd):
        try:
            return subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        except OSError:
            return None

    def salida(p):
        try:
            return p.communicate(timeout=1)[0] if p else ""
        except subprocess.TimeoutExpired:
            p.kill()
            return ""

    vol, bri = lanzar("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"), lanzar("brightnessctl", "-m")
    ventanas = {c["address"]: {"ws": (c.get("workspace") or {}).get("id"), "flota": bool(c.get("floating")), "completa": c.get("fullscreen", 0)}
                for c in clientes if c.get("address")}
    m = re.search(r"([\d.]+)(.*MUTED)?", salida(vol))
    b = re.search(r",(\d+)%,", salida(bri))
    foco = next((c["address"] for c in clientes if c.get("focusHistoryID") == 0), None)
    return {"ventanas": ventanas, "foco": foco, "volumen": float(m.group(1)) if m else None, "mudo": bool(m and m.group(2)),
            "brillo": int(b.group(1)) if b else None}


def cambios(antes, ahora):
    """Lo que hay que reponer: [[qué, dirección o None, valor de antes]]."""
    r = []
    for d, v in antes["ventanas"].items():
        n = ahora["ventanas"].get(d)
        # Una ventana guardada en un workspace especial no tiene número y no se puede reponer.
        for k in ("completa", "ws", "flota"):
            if n and n[k] != v[k] and v[k] is not None:
                r.append([k, d, v[k]])
    for k in ("volumen", "mudo", "brillo"):
        if antes[k] is not None and ahora[k] is not None and antes[k] != ahora[k]:
            r.append([k, None, antes[k]])
    if antes["foco"] and antes["foco"] != ahora["foco"] and antes["foco"] in ahora["ventanas"]:
        r.append(["foco", antes["foco"], None])
    if set(ahora["ventanas"]) - set(antes["ventanas"]):
        r.append(["nueva", None, None])
    return r


def foto(ruta, clientes):
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump({"t": time.time(), "estado": estado(clientes)}, f)


def marcar_calendario():
    """voz-agenda cambió algo de verdad (si dijiste que No, no hay nada que deshacer)."""
    with open(os.path.join(carpeta(), "agenda-hecho"), "w"):
        pass


def anotar(ruta, comandos, clientes):
    """Después de la orden: guarda qué cambió desde la foto."""
    f = _leer(ruta, None)   # join con una ruta absoluta da esa ruta
    comandos = [re.sub(r"^setsid -f\s+", "", c.strip()) for c in comandos if c.strip()]
    if not f or not comandos or all(c.startswith(_NO_CUENTAN) for c in comandos):
        return
    r = cambios(f["estado"], estado(clientes))
    for c in comandos:
        if c in _INVERSA:
            r.append(["orden", None, _INVERSA[c]])
        elif c.startswith(("voz-editar ", "voz-manos escribir ")) and f["estado"]["foco"]:
            r.append(["texto", f["estado"]["foco"], None])
    if any(c.startswith("voz-agenda ") for c in comandos):
        try:
            if os.path.getmtime(os.path.join(carpeta(), "agenda-hecho")) >= f["t"]:
                r.append(["calendario", None, None])
        except OSError:
            pass
    if r:
        pila = _leer("volver.json", [])
        _escribir("volver.json", [*pila, {"t": time.time(), "t0": f["t"], "cambios": r}][-MAXIMO:])


def ultimo(de=None):
    """Saca y devuelve los cambios de la última orden que cambió algo, o None.
    de: el t0 de la orden que se quiere deshacer (botón de la app): si después hubo otra, no se toca nada."""
    pila = _leer("volver.json", [])
    if not pila or time.time() - pila[-1].get("t", 0) > VIGENCIA:
        return None
    if de is not None and pila[-1].get("t0") != de:
        return None
    _escribir("volver.json", pila[:-1])
    return pila[-1]["cambios"]
