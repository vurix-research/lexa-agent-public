#!/usr/bin/env python3
"""Lee los botones de la ventana activa como texto (accesibilidad AT-SPI), con su lugar en la pantalla: ~0,3 s, sin captura
y sin IA. Anda en apps Qt abiertas con QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1 y en GTK; las que no contestan dan [] y Lexa
sigue como siempre, con la captura.

  botones(ventana)          [{"rol", "nombre", "caja": (x0, y0, x1, y1)}] en coordenadas de Hyprland. ventana: la de hyprctl
  buscar(nombre, botones)   el único que se llama así, o None (si hay dos iguales, decide la captura)
  python3 voz_botones.py PID ANCHO ALTO [TÍTULO]   lo mismo en JSON, relativo a la ventana (corre aparte: una app colgada no
                                                  traba a Lexa)
"""
import json
import os
import re
import subprocess
import sys
import time
import unicodedata

ROLES = {"push button": "botón", "button": "botón", "toggle button": "botón", "check box": "casilla", "radio button": "opción",
         "entry": "campo", "text": "campo", "link": "link", "menu item": "menú", "check menu item": "menú", "menu": "menú",
         "list item": "ítem", "table cell": "ítem", "tree item": "ítem", "icon": "ítem", "page tab": "pestaña", "combo box": "lista"}
TIMEOUT = 1.5         # segundos en total; después se sigue sin la lista
MAX_NODOS, MAX_SEG = 4000, 0.9
APAGADO = os.environ.get("VOZ_BOTONES") == "0"


def normal(t):
    t = "".join(c for c in unicodedata.normalize("NFKD", str(t or "").lower()) if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w\s]", " ", t.replace("_", "")).split())


def leer(pid, ancho, alto, titulo=""):
    """Corre en su propio proceso."""
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi, GLib
    est, coord = Atspi.StateType, Atspi.CoordType.WINDOW
    marcos = []
    d = Atspi.get_desktop(0)
    for i in range(d.get_child_count()):
        a = d.get_child_at_index(i)
        try:
            if not a or a.get_process_id() != pid:
                continue
            for j in range(a.get_child_count()):
                f = a.get_child_at_index(j)
                e = f.get_extents(coord)
                # Si la app cuenta la sombra o el marco, sus coordenadas no son las de la ventana: no se usa.
                if abs(e.width - ancho) <= 3 and abs(e.height - alto) <= 3:
                    activa = f.get_state_set().contains(est.ACTIVE)
                    marcos.append((bool(titulo) and normal(f.get_name()) == normal(titulo), activa, len(marcos), f, e.x, e.y))
        except GLib.GError:
            continue
    if not marcos:
        return []
    marcos.sort(key=lambda m: m[:3], reverse=True)
    # Dos ventanas iguales y ninguna reconocida: no se adivina.
    if len(marcos) > 1 and marcos[0][:2] == marcos[1][:2]:
        return []
    _, _, _, raiz, ox, oy = marcos[0]
    fin, pila, n, out = time.monotonic() + MAX_SEG, [raiz], 0, []
    while pila:
        n += 1
        if n > MAX_NODOS or time.monotonic() > fin:
            break
        x = pila.pop()
        try:
            estados = x.get_state_set()
            if x is not raiz and not estados.contains(est.SHOWING):
                continue        # lo escondido no se toca, y lo que cuelga de ahí tampoco se ve
            rol = x.get_role_name()
            if rol == "password text":
                continue
            nombre = " ".join((x.get_name() or "").split())
            if rol in ROLES and (nombre or ROLES[rol] == "campo") and estados.contains(est.ENABLED):
                e = x.get_extents(coord)
                x0, y0 = e.x - ox, e.y - oy
                if e.width >= 6 and e.height >= 6 and x0 >= 0 and y0 >= 0 and x0 + e.width <= ancho + 1 and y0 + e.height <= alto + 1:
                    out.append([ROLES[rol], nombre[:80], x0, y0, x0 + e.width, y0 + e.height])
            for j in range(min(x.get_child_count(), 300) - 1, -1, -1):
                h = x.get_child_at_index(j)
                if h:
                    pila.append(h)
        except GLib.GError:
            continue
    return out


def botones(ventana):
    if APAGADO:
        return []
    try:
        falsos = os.environ.get("VOZ_BOTONES_FAKE")
        (wx, wy), (ancho, alto) = ventana["at"], ventana["size"]
        if falsos is not None:
            filas = json.loads(falsos)
        else:
            r = subprocess.run(["/usr/bin/python3", os.path.abspath(__file__), str(int(ventana["pid"])), str(ancho), str(alto),
                                str(ventana.get("title") or "")], capture_output=True, text=True, timeout=TIMEOUT)
            filas = json.loads(r.stdout or "[]")
        return [{"rol": f[0], "nombre": f[1], "caja": (wx + f[2], wy + f[3], wx + f[4], wy + f[5])} for f in filas]
    except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError):
        return []


def buscar(nombre, lista):
    q = normal(re.sub(r"^\s*(?:el |la |los |las |the )?(?:(?:boton|botón|pestaña|pestana|casilla|carpeta|archivo|opci[oó]n|button|tab) )?(?:de |del |que dice )?",
                      "", str(nombre or ""), flags=re.I))
    if not q:
        return None
    iguales = [b for b in lista if normal(b["nombre"]) == q]
    if len(iguales) > 1:    # "Descargas" es una pestaña abierta y también la carpeta del costado: la pestaña, solo si la nombra
        pide = bool(re.search(r"\b(?:pestañ|pestan|tab\b)", str(nombre).lower()))
        iguales = [b for b in iguales if (b["rol"] == "pestaña") == pide]
    return iguales[0] if len(iguales) == 1 else None


def caja_mil(caja, m):
    """[ymin, xmin, ymax, xmax] de 0 a 1000 sobre el monitor (como voz-ojos), o None si cae afuera o el monitor está girado."""
    try:
        if int(m.get("transform") or 0):
            return None
        esc = float(m.get("scale") or 1)
        ancho, alto = m["width"] / esc, m["height"] / esc
        x0, y0, x1, y1 = caja
        r = [(y0 - m["y"]) * 1000 / alto, (x0 - m["x"]) * 1000 / ancho, (y1 - m["y"]) * 1000 / alto, (x1 - m["x"]) * 1000 / ancho]
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return None
    return r if 0 <= r[0] < r[2] <= 1000 and 0 <= r[1] < r[3] <= 1000 else None


def para_ia(lista, m, ancho, alto, maximo=40):
    """Una línea por botón, con la caja en píxeles de la captura de ancho x alto que ve la IA (x0 y0 x1 y1). Los ítems (archivos) van al final."""
    filas, vistos = [], set()
    for b in sorted(lista, key=lambda b: b["rol"] == "ítem"):
        c = caja_mil(b["caja"], m)
        if not c or (b["nombre"], b["rol"]) in vistos and b["rol"] == "ítem":
            continue
        vistos.add((b["nombre"], b["rol"]))
        y0, x0, y1, x1 = c[0] * alto / 1000, c[1] * ancho / 1000, c[2] * alto / 1000, c[3] * ancho / 1000
        filas.append(f"{x0:.0f} {y0:.0f} {x1:.0f} {y1:.0f} | {b['rol']} | {b['nombre'][:50] or '(sin nombre)'}")
        if len(filas) >= maximo:
            break
    return "\n".join(filas)


if __name__ == "__main__":
    try:
        print(json.dumps(leer(int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), " ".join(sys.argv[4:])), ensure_ascii=False))
    except Exception as e:
        print("[]")
        print(f"[botones] {e}", file=sys.stderr)
