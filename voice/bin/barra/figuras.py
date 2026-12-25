"""Figuras de las cartas de Memoria: dibujos a todo color de Noto Color Emoji, bien distintos entre sí (uso real, 2026-12-24).
Si esa fuente no está, cada una tiene de respaldo una figura dibujada con Cairo (caja de 20x20)."""
import math

import cairo

from . import colores as C, iconos

_COLOR_DIB = {
    "sol": C._c("#F3D58A"), "luna": C._c("#CDBEFA"), "estrella": C._c("#F6E3B0"), "corazon": C._c("#F2A7A7"),
    "rayo": C._c("#F0B88C"), "gota": C._c("#9CC9F0"), "hoja": C._c("#A5D6A0"), "nube": C._c("#D5DAE3"),
    "flor": C._c("#EBB3D6"), "diamante": C._c("#A9DCD6"), "pez": C._c("#F0A98C"), "planeta": C._c("#B3B4F2"),
}
# nombre -> (emoji, color de la carta, figura dibujada de respaldo)
_FIG = {
    "perro": ("🐶", "#E0B27A", "sol"), "rana": ("🐸", "#9BD07A", "hoja"), "pez": ("🐠", "#F2C14E", "pez"),
    "manzana": ("🍎", "#EF7F7A", "gota"), "uva": ("🍇", "#B79AF0", "luna"), "pizza": ("🍕", "#F3B45F", "estrella"),
    "auto": ("🚗", "#E8736C", "nube"), "cohete": ("🚀", "#9CC9F0", "rayo"), "pelota": ("⚽", "#D5DAE3", "planeta"),
    "corazon": ("💙", "#6FA8F5", "corazon"), "flor": ("🌻", "#F0CF5A", "flor"), "regalo": ("🎁", "#F0A6C8", "diamante"),
}
COLOR = {k: C._c(v[1]) for k, v in _FIG.items()}
FUENTE = "Noto Color Emoji"
_CORTE = (0, 0, 0, .38)          # detalle oscuro (vetas, facetas)
_LUZ = (1, 1, 1, .45)


def _circ(cr, x, y, r):
    cr.new_sub_path()
    cr.arc(x, y, r, 0, 2 * math.pi)


def _linea(cr, col, ancho, *pts):
    cr.new_path()
    cr.move_to(*pts[0])
    for p in pts[1:]:
        cr.line_to(*p)
    cr.set_source_rgba(*col)
    cr.set_line_width(ancho)
    cr.stroke()


def _relleno(cr, d, borde=1.0):
    """Path relleno, con las puntas redondeadas por un borde del mismo color."""
    cr.new_path()
    iconos.trazar_path(cr, d)
    cr.close_path()
    cr.fill_preserve()
    cr.set_line_width(borde)
    cr.stroke()


def _dibujada(cr, nombre, x, y, tam, alfa=1.0):
    """Dibuja la figura con la esquina superior izquierda en (x, y) y lado `tam`. False si no existe."""
    col = _COLOR_DIB.get(nombre)
    if col is None:
        return False
    cr.save()
    cr.translate(x, y)
    cr.scale(tam / 20.0, tam / 20.0)
    cr.set_line_cap(1)
    cr.set_line_join(1)
    if alfa < 1:
        cr.push_group()
    cr.new_path()
    cr.set_source_rgba(*col)
    if nombre == "sol":
        _circ(cr, 10, 10, 4.4)
        cr.fill()
        for i in range(8):
            a = i * math.pi / 4
            _linea(cr, col, 1.8, (10 + 6.7 * math.cos(a), 10 + 6.7 * math.sin(a)), (10 + 8.6 * math.cos(a), 10 + 8.6 * math.sin(a)))
    elif nombre == "luna":
        _relleno(cr, "M17 12.8A7.6 7.6 0 0 1 7.2 3a7.6 7.6 0 1 0 9.8 9.8z", .6)
    elif nombre == "estrella":
        for i in range(10):
            a, r = -math.pi / 2 + i * math.pi / 5, 8.0 if i % 2 == 0 else 3.9
            cr.line_to(10 + r * math.cos(a), 10.6 + r * math.sin(a))
        cr.close_path()
        cr.fill_preserve()
        cr.set_line_width(1.6)
        cr.stroke()
    elif nombre == "corazon":
        cr.move_to(10, 17)
        cr.curve_to(4.5, 13, 2, 10.3, 2, 7.2)
        cr.curve_to(2, 4.8, 3.8, 3, 6.1, 3)
        cr.curve_to(7.7, 3, 9.2, 3.9, 10, 5.4)
        cr.curve_to(10.8, 3.9, 12.3, 3, 13.9, 3)
        cr.curve_to(16.2, 3, 18, 4.8, 18, 7.2)
        cr.curve_to(18, 10.3, 15.5, 13, 10, 17)
        cr.close_path()
        cr.fill()
    elif nombre == "rayo":
        _relleno(cr, "M11.6 2L4.4 11.2H9.4L8.2 18L15.6 8.6H10.6z", 1.4)
    elif nombre == "gota":
        cr.move_to(10, 1.8)
        cr.curve_to(12.6, 5.4, 16, 8.7, 16, 12.2)
        cr.curve_to(16, 15.6, 13.3, 18.2, 10, 18.2)
        cr.curve_to(6.7, 18.2, 4, 15.6, 4, 12.2)
        cr.curve_to(4, 8.7, 7.4, 5.4, 10, 1.8)
        cr.close_path()
        cr.fill()
        cr.new_path()
        cr.arc(10, 12.2, 3.6, math.pi * .55, math.pi * .95)
        cr.set_source_rgba(*_LUZ)
        cr.set_line_width(1.3)
        cr.stroke()
    elif nombre == "hoja":
        cr.move_to(17.4, 2.6)
        cr.curve_to(18, 11, 14, 16.6, 8.4, 16.6)
        cr.curve_to(5, 16.6, 3, 14.2, 3, 11.4)
        cr.curve_to(3, 6.2, 8.8, 3.2, 17.4, 2.6)
        cr.close_path()
        cr.fill()
        _linea(cr, _CORTE, 1.1, (13.2, 6.8), (6.4, 13.4))
        _linea(cr, col, 1.7, (4.8, 15.1), (2.6, 17.6))
    elif nombre == "nube":
        _circ(cr, 6, 12.2, 3.8)
        _circ(cr, 10, 8.8, 4.7)
        _circ(cr, 14.4, 12, 4)
        cr.rectangle(6, 11, 8.4, 5)
        cr.fill()
    elif nombre == "flor":
        for i in range(5):
            a = -math.pi / 2 + i * 2 * math.pi / 5
            _circ(cr, 10 + 4.7 * math.cos(a), 10 + 4.7 * math.sin(a), 3.5)
        cr.fill()
        cr.set_source_rgba(*_COLOR_DIB["sol"])
        _circ(cr, 10, 10, 2.7)
        cr.fill()
    elif nombre == "diamante":
        _relleno(cr, "M5.6 3.8H14.4L18 8.4L10 17.4L2 8.4z", 1)
        _linea(cr, _CORTE, .9, (2.4, 8.4), (17.6, 8.4))
        _linea(cr, _CORTE, .9, (7.2, 8.4), (10, 16.8), (12.8, 8.4), (10, 4.2), (7.2, 8.4))
    elif nombre == "pez":
        cr.move_to(1.8, 10)
        cr.curve_to(4.4, 5, 10, 4.2, 13.6, 9)
        cr.line_to(17.8, 5.6)
        cr.curve_to(17, 8.6, 17, 11.4, 17.8, 14.4)
        cr.line_to(13.6, 11)
        cr.curve_to(10, 15.8, 4.4, 15, 1.8, 10)
        cr.close_path()
        cr.fill_preserve()
        cr.set_line_width(.8)
        cr.stroke()
        cr.set_source_rgba(0, 0, 0, .7)
        _circ(cr, 5.8, 9.1, 1)
        cr.fill()
    elif nombre == "planeta":
        _circ(cr, 10, 10, 5.4)
        cr.fill()
        cr.save()
        cr.translate(10, 10)
        cr.rotate(-.42)
        cr.scale(1, .3)
        cr.new_path()
        cr.arc(0, 0, 8.6, -.12 * math.pi, 1.12 * math.pi)      # el anillo pasa por delante y se corta atrás
        cr.restore()
        cr.set_source_rgba(*C._c("#F6E3B0"))
        cr.set_line_width(1.5)
        cr.stroke()
    if alfa < 1:
        cr.pop_group_to_source()
        cr.paint_with_alpha(alfa)
    cr.restore()
    return True


_HAY = []
_SUP = {}                       # (figura, px) -> superficie: el emoji se arma una vez y al girar la carta solo se pinta


def _hay_emoji():
    if not _HAY:
        try:
            from gi.repository import PangoCairo
            _HAY.append(any(f.get_name() == FUENTE for f in PangoCairo.FontMap.get_default().list_families()))
        except Exception:  # noqa: BLE001
            _HAY.append(False)
    return _HAY[0]


def _superficie(nombre, px):
    k = (nombre, px)
    if k not in _SUP:
        from gi.repository import Pango, PangoCairo
        sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, px, px)
        cr = cairo.Context(sup)
        lo = PangoCairo.create_layout(cr)
        fd = Pango.FontDescription()
        fd.set_family(FUENTE)
        fd.set_absolute_size(px * Pango.SCALE)
        lo.set_font_description(fd)
        lo.set_text(_FIG[nombre][0], -1)
        _, r = lo.get_pixel_extents()
        z = px / max(r.width, r.height, 1)
        cr.translate(px / 2, px / 2)
        cr.scale(z, z)
        cr.translate(-r.x - r.width / 2, -r.y - r.height / 2)
        PangoCairo.show_layout(cr, lo)
        sup.flush()
        _SUP[k] = sup
    return _SUP[k]


def dibujar(cr, nombre, x, y, tam, alfa=1.0):
    """Dibuja la figura con la esquina superior izquierda en (x, y) y lado `tam`. False si no existe."""
    if nombre not in _FIG:
        return False
    if not _hay_emoji():
        return _dibujada(cr, _FIG[nombre][2], x, y, tam, alfa)
    px = max(8, int(round(tam * 2)))
    cr.save()
    cr.translate(x, y)
    cr.scale(tam / px, tam / px)
    cr.set_source_surface(_superficie(nombre, px), 0, 0)
    cr.paint_with_alpha(alfa)
    cr.restore()
    cr.new_path()
    return True
