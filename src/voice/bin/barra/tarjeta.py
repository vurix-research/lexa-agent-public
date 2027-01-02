"""Piezas de los widgets del panel de Lexa: la tarjeta con su fondo de color (Música) o negra (Correo), la píldora blanca
(la acción que manda) y el logo de Gmail."""
import cairo

from . import caratula, colores as C, iconos, medidas as M, widgets as W

BLANCO = (1.0, 1.0, 1.0, 1.0)
T2, T3 = C.con_alfa(BLANCO, .82), C.con_alfa(BLANCO, .66)      # segundo y tercer nivel de texto (≥ 4,5:1)


def imagen(cr, sf, x, y, a=1.0):
    """Una imagen guardada a caratula.ESC, en (x, y)."""
    cr.save()
    cr.translate(x, y)
    cr.scale(1 / caratula.ESC, 1 / caratula.ESC)
    cr.set_source_surface(sf, 0, 0)
    cr.get_source().set_filter(cairo.FILTER_BILINEAR)
    cr.paint_with_alpha(a)
    cr.restore()


def fondo(cr, x, y, w, h, capas):
    """La tarjeta con sus colores: capas = [(ambiente, opacidad)] de atrás para adelante."""
    W.rect_redondo(cr, x, y, w, h, M.P_RADIO, (*caratula.BASE, 1))
    for amb, a in capas:
        imagen(cr, amb["fondo"], x, y, a)


def negra(cr, x, y, w, h, r=M.P_RADIO):
    """La tarjeta de Música sin color: casi negra, con el mismo canto de luz arriba."""
    g = cairo.LinearGradient(0, y, 0, y + h)
    g.add_color_stop_rgb(0, .098, .098, .106)
    g.add_color_stop_rgb(1, .058, .058, .064)
    cr.new_path()
    caratula._camino(cr, x, y, w, h, r)
    cr.set_source(g)
    cr.fill()
    g = cairo.LinearGradient(0, y, 0, y + h)
    g.add_color_stop_rgba(0, 1, 1, 1, .14)
    g.add_color_stop_rgba(1, 1, 1, 1, .05)
    cr.new_path()
    caratula._camino(cr, x + .5, y + .5, w - 1, h - 1, r - .5)
    cr.set_line_width(1)
    cr.set_source(g)
    cr.stroke()


def _partes(cr, texto, icono, px):
    s = M.Sp(9.5) if icono else 0
    return M.Sp(8.5), s, (s + M.Sp(3.5) if icono else 0), W.medir(cr, texto, px, 600)


def ancho_pildora(cr, texto, icono=None, px=M.P_CHICO):
    pad, _, ic, (tw, _) = _partes(cr, texto, icono, px)
    return 2 * pad + ic + tw


def pildora(cr, x, y, h, texto, icono=None, prim=True, hover=0.0, foco=False, px=M.P_CHICO):
    """Botón píldora: blanco con letra negra si es el que manda; si no, un vidrio claro."""
    pad, s, ic, (tw, th) = _partes(cr, texto, icono, px)
    w = 2 * pad + ic + tw
    col = C.INV if prim else BLANCO
    W.rect_redondo(cr, x, y, w, h, h / 2, C.con_alfa(BLANCO, .92 + .08 * hover if prim else .10 + .08 * hover))
    if icono:
        iconos.dibujar(cr, icono, x + pad, y + (h - s) / 2, s, col, 2)
    W.texto(cr, texto, x + pad + ic, y + (h - th) / 2, px, col, 600, tw + 4)
    if foco:
        W.anillo_foco(cr, x, y, w, h, h / 2)
    return w


def logo_gmail(cr, x, y, h):
    """La M de Gmail (2020), con sus trazos y colores. Mide 4/3 de su alto; devuelve el ancho."""
    k = h / 66
    cr.save()
    cr.translate(x, y)
    cr.scale(k, k)
    cr.translate(-52, -42)
    P = lambda n: cr.set_source_rgb(*((n >> s & 255) / 255 for s in (16, 8, 0)))
    cr.new_path()
    cr.move_to(58, 108); cr.line_to(72, 108); cr.line_to(72, 74); cr.line_to(52, 59); cr.line_to(52, 102)
    cr.curve_to(52, 105.32, 54.69, 108, 58, 108); P(0x4285F4); cr.fill()
    cr.move_to(120, 108); cr.line_to(134, 108); cr.curve_to(137.32, 108, 140, 105.31, 140, 102); cr.line_to(140, 59); cr.line_to(120, 74)
    P(0x34A853); cr.fill()
    cr.move_to(120, 48); cr.line_to(120, 74); cr.line_to(140, 59); cr.line_to(140, 51)
    cr.curve_to(140, 43.58, 131.53, 39.35, 125.6, 43.8); P(0xFBBC04); cr.fill()
    cr.move_to(72, 74); cr.line_to(72, 48); cr.line_to(96, 66); cr.line_to(120, 48); cr.line_to(120, 74); cr.line_to(96, 92)
    P(0xEA4335); cr.fill()
    cr.move_to(52, 51); cr.line_to(52, 59); cr.line_to(72, 74); cr.line_to(72, 48); cr.line_to(66.4, 43.8)
    cr.curve_to(60.46, 39.35, 52, 43.58, 52, 51); P(0xC5221F); cr.fill()
    cr.restore()
    return 88 * k
