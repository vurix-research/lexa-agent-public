"""Panel Apagar (ancla = botón apagar): Bloquear, Suspender, Cerrar sesión, Reiniciar y Apagar. Reiniciar y
Apagar se confirman MANTENIENDO apretado (la fila se llena; si soltás antes, se vacía).
Un toque corto solo muestra la pista. Con teclado sigue el segundo Enter; Esc o tocar otra cosa lo cancela."""
from .. import medidas as M, piezas as P

NOMBRE, ANCHO = "apagar", M.MENUS["apagar"][0]
ACCIONES = {
    "bloquear": ("candado", "Bloquear", ["hyprlock"], False),
    "suspender": ("luna", "Suspender", ["systemctl", "suspend"], False),
    "salir": ("salir", "Cerrar sesión", ["hyprctl", "dispatch", "hl.dsp.exit()"], False),
    "reiniciar": ("reiniciar", "Reiniciar", ["systemctl", "reboot"], True),
    "apagar": ("apagar", "Apagar", ["systemctl", "poweroff"], True),
}


MANTENER = ("reiniciar", "apagar")    # filas que se confirman manteniendo
MANT_DUR = 1.1                        # s apretado para confirmar
M_FILAS = 6                           # aire arriba y abajo de las filas de cada tarjeta


def fixture():
    return {"confirma": None}


def cargar(io=None):
    return fixture()          # estático: no hay fuente de datos


def construir(datos, ahora=None, cr=None):
    L = P.abrir(NOMBRE, cr)
    conf = datos.get("confirma")
    # dos tarjetas (sesión / energía); el rojo aparece solo al pedir la confirmación
    for ids in (("bloquear", "suspender", "salir"), ("reiniciar", "apagar")):
        for k, id_ in enumerate(ids):
            L.zona(id_, "fila", (L.xi + 8, L.y + M_FILAS + k * P.FILA_H + 1, L.wi - 16, P.FILA_H - 2), radio=12)

        def fn(cr, ui, x, y, w, ids=ids):
            for k, id_ in enumerate(ids):
                dib, nombre, _cmd, pide = ACCIONES[id_]
                en = pide and conf == id_
                P.fila(cr, x, y + M_FILAS + k * P.FILA_H, w, dib, nombre, "Mantené apretado · Esc cancela" if en else None, False,
                       ui.get("hover") == id_, ui.get("foco") == id_, peligro=en)
        P.tarjeta(L, 2 * M_FILAS + len(ids) * P.FILA_H, fn)
    return L.fin()


def reducir(datos, accion, io):
    d = dict(datos)
    i = accion.get("id")
    if accion.get("tipo") == "cancelar":
        d["confirma"] = None
        return d
    if i not in ACCIONES:
        return d
    _ic, _n, cmd, pide = ACCIONES[i]
    if pide and accion.get("solo_aviso"):      # toque corto con el mouse: solo la pista (se confirma manteniendo)
        d["confirma"] = i
        return d
    if pide and not accion.get("mantenido") and d.get("confirma") != i:
        d["confirma"] = i                 # primer toque: solo pide confirmación
        return d
    d["confirma"] = None
    d["cerrar"] = True
    io.lanzar(cmd)
    return d
