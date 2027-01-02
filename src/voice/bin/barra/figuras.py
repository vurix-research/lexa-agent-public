"""Figuras de las cartas de Memoria: objetos 3D de Fluent Emoji (Microsoft, licencia MIT: arte/LICENSE-fluent-emoji), tal
cual vienen, en arte/<nombre>.png de 256 px. Se eligieron midiendo forma y color para que no se confundan entre sí. El dorso
de las cartas lleva el Nudo de Lexa.
Fuente: github.com/microsoft/fluentui-emoji, commit 1ffb34c752ecf5d402f04cfb4b392c77f57c54bc."""
import os

import cairo

from . import colores as C

ARTE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "arte")
# nombre -> tono de la carta: el color que manda en la figura
COLOR = {k: C._c(v) for k, v in {
    "corazon": "#F53A59", "cerezo": "#FE8FAC", "fuego": "#F98A3C", "luna": "#FFD879", "planeta": "#B79AF0", "cactus": "#66B864",
    "gema": "#3BA6F0", "cohete": "#9CC9F0", "velero": "#6FD3E0", "guitarra": "#D8417A", "pavo": "#49E092", "trofeo": "#EEAC4F",
}.items()}
NUDO = "(nudo)"
_SUP = {}                       # (figura, px) -> superficie ya achicada: se arma una vez y al girar la carta solo se pinta


def _superficie(nombre, px):
    k = (nombre, px)
    if k not in _SUP:
        if nombre == NUDO:
            import voz_isla
            img = voz_isla._sprite_nudo(False)
        else:
            img = cairo.ImageSurface.create_from_png(os.path.join(ARTE, nombre + ".png"))
        w, h = img.get_width(), img.get_height()
        sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, px, px)
        cr = cairo.Context(sup)
        z = px / max(w, h)
        cr.translate((px - w * z) / 2, (px - h * z) / 2)
        cr.scale(z, z)
        cr.set_source_surface(img, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_BEST)
        cr.paint()
        sup.flush()
        _SUP[k] = sup
    return _SUP[k]


def dibujar(cr, nombre, x, y, tam, alfa=1.0):
    """Dibuja la figura con la esquina superior izquierda en (x, y) y lado `tam`. False si no existe."""
    if nombre not in COLOR and nombre != NUDO:
        return False
    px = max(8, int(round(tam * 2)))
    cr.save()
    cr.translate(x, y)
    cr.scale(tam / px, tam / px)
    cr.set_source_surface(_superficie(nombre, px), 0, 0)
    cr.paint_with_alpha(alfa)
    cr.restore()
    cr.new_path()
    return True
