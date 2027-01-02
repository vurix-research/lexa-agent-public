"""Menús del panel. `avisos` tiene su propio ciclo en app.py; los demás comparten el contrato:
construir(datos, ahora, cr) -> base.Menu · reducir(datos, accion, io) -> datos · fixture() · cargar(io) (real, puede
tardar: la ventana lo llama en un hilo). Cairo puro, sin GTK."""
import importlib

NUEVOS = ("hoy", "calendario", "correo", "red", "audio", "bateria", "control", "apagar", "buscar")


TODOS = NUEVOS + ("musica",)      # música comparte el contrato pero no está en NUEVOS (los tests cuentan 9)


def es_nuevo(nombre):
    return nombre in TODOS


def modulo(nombre):
    if nombre not in TODOS:
        raise KeyError(nombre)
    return importlib.import_module(f"{__name__}.{nombre}")


def fixture(nombre, ahora=None):
    """Datos de ejemplo del menú (el de batería los fecha respecto de `ahora`)."""
    m = modulo(nombre)
    return m.fixture(ahora) if nombre == "bateria" else m.fixture()


def cargando(nombre, ancho=None):
    """Menú provisional (cabecera + 'Cargando…') con el ancho del menú real, mientras llegan los datos."""
    from .. import colores as C, medidas as M, piezas as P, widgets as W
    if ancho:                                    # pestañas del panel de Lexa: su encabezado de siempre
        from .base import Layout
        L = Layout(nombre, ancho, compacto=True)
        L.cabecera({"correo": "Correo", "musica": "Música"}.get(nombre, nombre.capitalize()))
        L.vacio("Cargando…")
        return L.fin()
    L = P.abrir(nombre)                          # ya con el alto de siempre: al llegar los datos el panel no salta
    h = M.MENUS[nombre][1] - P.ARRIBA - P.PAD

    def fn(cr, m, ui, y):
        tw, th = W.medir(cr, "Cargando…", P.T_TXT)
        W.texto(cr, "Cargando…", (L.w - tw) / 2, y + (h - th) / 2, P.T_TXT, C.C3)
    L.bloque(h, fn)
    return L.fin()
