"""Texto con Pango (tamaño absoluto en px lógicos). Reutiliza la elección de fuente de voz_isla:
Figtree si está instalada, si no sans; DM Mono o monospace. Cifras tabulares (tnum) opcionales."""
import os

from . import BIN  # noqa: F401  (deja bin/ en sys.path)
import voz_isla as _isla

HAY_PANGO = _isla.HAY_PANGO
if HAY_PANGO:
    from gi.repository import Pango, PangoCairo

_FUENTE_LEXA = os.path.expanduser("~/.local/share/fonts/lexa")
TRADUCIR = None      # la app en inglés pone acá su traductor (la barra no lo usa)


def familia(mono=False):
    """Nombre real de la familia usada (la que haya instalada o el respaldo)."""
    return _isla.fuente_mono() if mono else _isla.fuente_ui()


def faltan_fuentes():
    """['Figtree', 'DM Mono'] los que NO están instalados (la barra usa respaldo y lo avisa por stderr)."""
    out = []
    if familia() == "sans":
        out.append("Figtree")
    if familia(True) == "monospace":
        out.append("DM Mono")
    return out


def layout(cr, s, px, peso=400, mono=False, tnum=False, ancho=None, elipsis=False, marca=False):
    """Una sola letra, Figtree, en la barra, los menús y los paneles (2026-12-24). `marca` ya no cambia nada."""
    if TRADUCIR is not None:
        s = TRADUCIR(s)
    lo = _isla.layout(cr, s, px, peso, mono, ancho)
    if lo is None:
        return None
    if mono:                           # horas y números: la misma letra, con cifras parejas
        tnum = True
        fd = lo.get_font_description().copy()
        fd.set_family(familia())
        lo.set_font_description(fd)
    if tnum:
        at = Pango.AttrList()
        at.insert(Pango.attr_font_features_new("tnum"))
        lo.set_attributes(at)
    if elipsis:
        lo.set_ellipsize(Pango.EllipsizeMode.END)
    return lo


def medir(cr, s, px, peso=400, mono=False, tnum=False, marca=False):
    """Ancho en px del texto."""
    lo = layout(cr, s, px, peso, mono, tnum, marca=marca)
    if lo is None:
        return _isla.medir(cr, s, px, peso, mono)
    return lo.get_pixel_size()[0]


def dibujar_centrado(cr, s, x, cy, px, color, peso=400, mono=False, tnum=False, marca=False):
    """Texto con su caja centrada verticalmente en cy, esquina izquierda en x. Devuelve el ancho."""
    lo = layout(cr, s, px, peso, mono, tnum, marca=marca)
    cr.save()
    cr.new_path()
    cr.set_source_rgba(*color)
    if lo is None:
        cr.select_font_face("sans", 0, 1 if peso >= 600 else 0)
        cr.set_font_size(px)
        w = cr.text_extents(s).x_advance
        cr.move_to(x, cy + px * .35)
        cr.show_text(s)
        cr.restore()
        return w
    w, h = lo.get_pixel_size()
    # centrado óptico: la línea base cae donde la fuente la pone; se centra la altura de línea
    cr.move_to(x, cy - h / 2)
    PangoCairo.show_layout(cr, lo)
    cr.restore()
    cr.new_path()
    return w
