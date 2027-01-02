"""Piezas de los paneles de la barra: un panel es una pila de tarjetas lisas sobre negro, todas con los mismos
márgenes, la misma letra y los mismos controles. Cairo puro, sin GTK.

Reglas: la tarjeta es concéntrica con la esquina del panel (28 - 10 = 18) y sus esquinas son continuas, como las de Apple;
todo borde recto cae en un píxel entero de la pantalla; lo encendido es claro con el dibujo oscuro; el verde, el ámbar y el
rojo solo informan (cargando, atención, queda poco)."""
import math

import cairo

from . import anim, apps_indice as AI, colores as C, forma as F, iconos, medidas as M, texto as T, widgets as W
from .avisos import vista as V
from .menus.base import Layout

PAD, ARRIBA, GAP, RADIO, DENTRO = 10, 8, 10, 18, 16      # margen del panel, aire bajo la barra, entre tarjetas, esquina, margen interior
T_CHICO, T_TXT, T_SUB, T_TIT = 15, 16, 18, 23            # detalle, texto, título de tarjeta, título de panel
DESL_H, FILA_H, CIRC = 34, 52, 36                        # deslizador, fila de lista, círculo con ícono

TARJETA, CONTROL, CONTROL_2 = C._c("#1C1C1E"), C._c("#2C2C2E"), C._c("#3A3A3C")
ELEGIDO = C._c("#48484A")                                # opción elegida de un segmentado
CLARO, PERILLA, TINTA = C._c("#DADADF"), C._c("#FFFFFF"), C._c("#1C1C1E")    # encendido, perilla y dibujo sobre lo claro
RIEL = C._c("#FFFFFF", .11)
VERDE, AMBAR, ROJO = C.VERDE_APPLE, C.AMBAR, C.ROJO_APPLE


# ------------------------------------------------------------------ geometría
def _derecho(cr):
    m = cr.get_matrix()
    return m if abs(m.xx - 1) < 1e-9 and abs(m.yy - 1) < 1e-9 and not m.xy and not m.yx else None


def nitido(cr, x, y, w, h):
    """El mismo rectángulo con sus cuatro bordes en píxeles enteros de la pantalla (si `cr` está escalado, tal cual)."""
    m = _derecho(cr)
    if m is None:
        return x, y, w, h
    a, b = F.a_pixel(m.x0 + x), F.a_pixel(m.x0 + x + w)
    c, d = F.a_pixel(m.y0 + y), F.a_pixel(m.y0 + y + h)
    return a - m.x0, c - m.y0, b - a, d - c


# esquina continua de iOS: la curva empieza 1,53 radios antes de la esquina y no deja el quiebre del cuarto de círculo
_ESQ = (((1.08849, 0), (.868407, 0), (.669934, .065496)), ((.631494, .074911),) * 3,
        ((.372824, .169059), (.16906, .372824), (.074912, .631494)), ((0, .868407), (0, 1.08849), (0, 1.528665)))
_ESQ_L = 1.528665


def camino(cr, x, y, w, h, r):
    """Trazado del rectángulo de esquinas continuas (píldora: medio círculo de siempre)."""
    cr.new_path()
    lado = min(w, h) / 2
    if r >= lado - .01:
        r = lado
        cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
        cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
        cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
        cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
        cr.close_path()
        return
    r = min(r, lado / _ESQ_L)
    l = _ESQ_L * r
    cr.move_to(x + l, y)
    for px, py, sx, sy, girada in ((x + w, y, -1, 1, False), (x + w, y + h, -1, -1, True), (x, y + h, 1, -1, False), (x, y, 1, 1, True)):
        def pt(p):
            a, b = (p[1], p[0]) if girada else p
            return px + sx * a * r, py + sy * b * r
        cr.line_to(*pt((_ESQ_L, 0)))
        for a, b, c in _ESQ:
            cr.curve_to(*pt(a), *pt(b), *pt(c))
    cr.close_path()


def lleno(cr, x, y, w, h, r, col):
    """Rectángulo relleno de esquinas continuas, con los bordes en píxeles enteros."""
    camino(cr, *nitido(cr, x, y, w, h), r)
    cr.set_source_rgba(*col)
    cr.fill()


def linea(cr, x, y, w, alfa=.10):
    """Separador de un píxel físico."""
    m = _derecho(cr)
    if m is not None:
        y = F.a_pixel(m.y0 + y) - m.y0
    cr.new_path()
    cr.rectangle(x, y, w, 1 / F.ESCALA[0])
    cr.set_source_rgba(1, 1, 1, alfa)
    cr.fill()


def realce(cr, x, y, w, h, r, hover, alfa=.06):
    """Fondo al pasar el puntero, con fundido."""
    k = anim.nivel(("p", round(x), round(y), round(w), round(h)), bool(hover))
    if k > .002:
        lleno(cr, x, y, w, h, r, (1, 1, 1, alfa * k))


# ------------------------------------------------------------------ letra
def _capa(cr, s, px, peso, track=0.0, tnum=False, ancho=None):
    lo = T.layout(cr, s, px, peso, False, False, ancho, elipsis=ancho is not None)
    if lo is not None and (track or tnum):
        at = T.Pango.AttrList()
        if tnum:
            at.insert(T.Pango.attr_font_features_new("tnum"))
        if track:
            at.insert(T.Pango.attr_letter_spacing_new(int(track * T.Pango.SCALE)))
        lo.set_attributes(at)
    return lo


def letra(cr, s, x, y, px, col, peso=400, ancho=None, track=0.0, tnum=False, der=False, base=False):
    """Un renglón. `der`: x es el borde derecho. `base`: y es la línea base (para apoyar dos tamaños juntos). `track`: aire
    entre letras en px (los números grandes van apretados). Devuelve el ancho."""
    s = str(s)
    lo = _capa(cr, s, px, peso, track, tnum, ancho)
    if lo is None:
        w, _h = W.medir(cr, s, px, peso)
        W.texto(cr, s, x - w if der else x, y - px if base else y, px, col, peso, ancho or 10 ** 4)
        return w
    w = lo.get_pixel_size()[0]
    cr.save()
    cr.new_path()
    cr.set_source_rgba(*col)
    cr.move_to(x - w if der else x, y - (lo.get_baseline() / T.Pango.SCALE if base else 0))
    T.PangoCairo.show_layout(cr, lo)
    cr.restore()
    cr.new_path()
    return w


def grande(cr, s, x, base, px, col=C.TEXTO_C, unidad="", peso=600, pxu=None, colu=C.C2):
    """Número protagonista, apretado, con el borde izquierdo de la tinta justo en x y la unidad más chica al lado. Devuelve
    la x donde termina."""
    lo = _capa(cr, str(s), px, peso, -px * .03)
    if lo is None:
        return x + letra(cr, f"{s}{unidad}", x, base, px, col, peso, base=True)
    t = lo.get_pixel_extents()[0]
    letra(cr, s, x - t.x, base, px, col, peso, track=-px * .03, base=True)
    fin = x + t.width
    if unidad:
        pxu = pxu or round(px * .5)
        u = _capa(cr, unidad, pxu, 500).get_pixel_extents()[0]
        letra(cr, unidad, fin + px * .09 - u.x, base, pxu, colu, 500, base=True)
        fin += px * .09 + u.width
    return fin


def ancho_grande(cr, s, px, unidad="", pxu=None, peso=600):
    lo = _capa(cr, str(s), px, peso, -px * .03)
    if lo is None:
        return W.medir(cr, f"{s}{unidad}", px, peso)[0]
    w = lo.get_pixel_extents()[0].width
    return w + (px * .09 + _capa(cr, unidad, pxu or round(px * .5), 500).get_pixel_extents()[0].width if unidad else 0)


def logo(cr, sf, x, y, d):
    """Ícono de app a `d` px con un filo claro: los íconos oscuros no se pierden sobre la tarjeta."""
    if sf is None:
        return
    V.pintar_logo(cr, sf, x, y, d)
    AI.trazar_squircle(cr, x + .5, y + .5, d - 1)
    cr.set_source_rgba(1, 1, 1, .10)
    cr.set_line_width(1)
    cr.stroke()


def alto(cr, px, peso=400):
    return W.medir(cr, "Ag", px, peso)[1]


def dos_renglones(cr, x, cy, w, titulo, sub, px=T_TXT, pxs=T_CHICO, col=C.TEXTO_C, peso=500, aire=1):
    """Título y detalle, centrados juntos en cy."""
    th = alto(cr, px, peso)
    sh = alto(cr, pxs) if sub else 0
    y = cy - (th + (sh + aire if sub else 0)) / 2
    W.texto(cr, titulo, x, y, px, col, peso, w)
    if sub:
        W.texto(cr, sub, x, y + th + aire, pxs, C.C3, 400, w)


_CENTRO = {}


def glifo(cr, nombre, cx, cy, tam, col, nivel=None, alfa=1.0):
    """Dibujo con el centro de su tinta justo en (cx, cy): la luna o el rayo no quedan corridos adentro de un círculo."""
    c = _CENTRO.get(nombre)
    if c is None:
        n = 160
        sf = cairo.ImageSurface(cairo.FORMAT_ARGB32, n, n)
        iconos.glifo(cairo.Context(sf), nombre, 0, 0, n, (1, 1, 1, 1))
        sf.flush()
        d, st = bytes(sf.get_data()), sf.get_stride()
        filas = [y for y in range(n) if any(d[y * st + 3:y * st + 4 * n:4])]
        cols = [x for x in range(n) if any(d[4 * x + 3::st])]
        c = _CENTRO[nombre] = ((cols[0] + cols[-1] + 1) / 2 / n, (filas[0] + filas[-1] + 1) / 2 / n) if filas else (.5, .5)
    iconos.glifo(cr, nombre, cx - tam * c[0], cy - tam * c[1], tam, col, nivel, alfa)


# ------------------------------------------------------------------ controles
def boton_circulo(cr, cx, cy, dib, on=False, d=CIRC, deshab=False, nivel=None, col=None, clave=None):
    """Círculo con el dibujo adentro: claro con dibujo oscuro si está encendido, gris con dibujo claro si no."""
    k = anim.nivel(("bc", clave or (round(cx), round(cy))), bool(on), .18, .18)
    fondo = tuple(a + (b - a) * k for a, b in zip(CONTROL_2[:3], (col or CLARO)[:3]))
    W.circulo(cr, cx, cy, d / 2, (*fondo, .5 if deshab else 1))
    s = d * .54
    tinta = tuple(a + (b - a) * k for a, b in zip(C.TEXTO_C[:3], TINTA[:3]))
    glifo(cr, dib, cx, cy, s, (*tinta, .45 if deshab else 1), nivel)


def deslizador(cr, x, y, w, frac, dib, foco=False, hover=False, nivel=None, h=DESL_H):
    """Deslizador grueso con perilla, como el del Centro de control de la Mac: el dibujo va siempre sobre lo claro."""
    x, y, w, h = nitido(cr, x, y, w, h)
    r = h / 2
    xp = x + r + (w - h) * max(0.0, min(1.0, frac))
    camino(cr, x, y, w, h, r)
    cr.set_source_rgba(*RIEL)
    cr.fill()
    realce(cr, x, y, w, h, r, hover)
    cr.save()
    camino(cr, x, y, w, h, r)
    cr.clip()
    if xp - x > r + .5:
        camino(cr, x, y, xp - x + r, h, r)
        cr.set_source_rgba(*CLARO)
        cr.fill()
    g = cairo.RadialGradient(xp, y + r, r - 1, xp, y + r, r + 6)      # sombra de la perilla, solo adentro del carril
    g.add_color_stop_rgba(0, 0, 0, 0, .34)
    g.add_color_stop_rgba(.45, 0, 0, 0, .10)
    g.add_color_stop_rgba(1, 0, 0, 0, 0)
    cr.set_source(g)
    cr.paint()
    cr.restore()
    W.circulo(cr, xp, y + r, r, PERILLA)
    s = h * .56
    glifo(cr, dib, x + h / 2, y + h / 2, s, TINTA, nivel, .82)
    if foco:
        W.anillo_foco(cr, x - 3, y - 3, w + 6, h + 6, r + 3)


def valor_en(x, w, frac, h=DESL_H):
    """x del centro de la perilla para `frac` (0..1) en un carril que empieza en x."""
    return x + h / 2 + (w - h) * frac


def segmentado(cr, x, y, w, h, etiquetas, sel, glifos=None, foco=False, hover=None, px=T_CHICO, r=RADIO, m=4, fondo=TARJETA):
    """Opciones en una tira: la elegida va en una pastilla que se desliza de una a otra."""
    x, y, w, h = nitido(cr, x, y, w, h)
    lleno(cr, x, y, w, h, r, fondo)
    n = max(1, len(etiquetas))
    a = (w - 2 * m) / n
    if sel is not None and 0 <= sel < n:
        rap, len_ = W._seg_pos((round(x), round(y), round(w)), sel)
        a0, a1 = min(rap, len_), max(rap, len_)
        lleno(cr, x + m + a0 * a, y + m, a * (1 + a1 - a0), h - 2 * m, r - m, ELEGIDO)
    for i, e in enumerate(etiquetas):
        ox = x + m + i * a
        realce(cr, ox, y + m, a, h - 2 * m, r - m, hover == i and i != sel)
        act = i == sel
        peso, col = 500, C.TEXTO_C if act else C.C2
        tw, th = W.medir(cr, e, px, peso)
        gl = glifos[i] if glifos else None
        s, aire = px + 2, 6
        cw = tw + (s + aire if gl else 0)
        if cw > a - 8:
            gl, cw = None, tw
        xt = ox + (a - cw) / 2
        if gl:
            glifo(cr, gl, xt + s / 2, y + h / 2, s, col)
            xt += s + aire
        W.texto(cr, e, xt, y + (h - th) / 2, px, col, peso, a)
    if foco:
        W.anillo_foco(cr, x - 3, y - 3, w + 6, h + 6, r + 3)


def anillo(cr, cx, cy, r, grosor, frac, col=VERDE):
    """Medidor circular: el tramo lleno arranca arriba y gira como un reloj."""
    cr.save()
    cr.set_line_width(grosor)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.new_path()
    cr.arc(cx, cy, r, 0, 2 * math.pi)
    cr.set_source_rgba(*RIEL)
    cr.stroke()
    frac = max(0.0, min(1.0, frac))
    if frac > .004:
        cr.new_path()
        cr.arc(cx, cy, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * frac)
        cr.set_source_rgba(*col)
        cr.stroke()
    cr.restore()


def pildora(cr, x, y, h, etiqueta, dib=None, on=False, hover=False, foco=False, px=T_CHICO, der=False, fondo=CONTROL):
    """Botón píldora. `der`: x es el borde derecho. Devuelve su ancho (el mismo de `ancho_pildora`)."""
    w = ancho_pildora(cr, etiqueta, dib, px)
    x = x - w if der else x
    lleno(cr, x, y, w, h, h / 2, CLARO if on else fondo)
    realce(cr, x, y, w, h, h / 2, hover, .10)
    col = TINTA if on else C.TEXTO_C
    xt, s = x + (10 if dib else 12), px + 1
    if dib:
        glifo(cr, dib, xt + s / 2, y + h / 2, s, col)
        xt += s + 6
    W.texto(cr, etiqueta, xt, y + (h - alto(cr, px, 500)) / 2, px, col, 500, w)
    if foco:
        W.anillo_foco(cr, x - 3, y - 3, w + 6, h + 6, h / 2 + 3)
    return w


def ancho_pildora(cr, etiqueta, dib=None, px=T_CHICO):
    return W.medir(cr, etiqueta, px, 500)[0] + (10 + px + 1 + 6 + 12 if dib else 24)


def boton_redondo(cr, x, y, d, dib, hover=False, foco=False, fondo=CONTROL, col=C.C2):
    """Botón redondo chico (flechas del mes, cerrar)."""
    W.circulo(cr, x + d / 2, y + d / 2, d / 2, fondo)
    k = anim.nivel(("br", round(x), round(y)), bool(hover))
    if k > .002:
        W.circulo(cr, x + d / 2, y + d / 2, d / 2, (1, 1, 1, .10 * k))
    glifo(cr, dib, x + d / 2, y + d / 2, d * .5, col)
    if foco:
        W.anillo_foco(cr, x - 3, y - 3, d + 6, d + 6, d / 2 + 3)


def fila(cr, x, y, w, dib, titulo, sub=None, on=False, hover=False, foco=False, check=False, h=FILA_H, nivel=None, peligro=False):
    """Fila de lista adentro de una tarjeta: círculo, título, detalle y tilde en la elegida. `peligro`: en rojo, pide confirmar."""
    cy = y + h / 2
    if peligro:
        lleno(cr, x - 8, y + 1, w + 16, h - 2, 12, (*ROJO[:3], .16))
    realce(cr, x - 8, y + 1, w + 16, h - 2, 12, hover)
    if peligro:
        W.circulo(cr, x + CIRC / 2, cy, CIRC / 2, ROJO)
        glifo(cr, dib, x + CIRC / 2, cy, CIRC * .54, PERILLA)
    else:
        boton_circulo(cr, x + CIRC / 2, cy, dib, on, nivel=nivel)
    xt = x + CIRC + 12
    xr = x + w
    if check:
        glifo(cr, "check", xr - 9, cy, 18, C.TEXTO_C)
        xr -= 28
    dos_renglones(cr, xt, cy, xr - xt, titulo, sub)
    if foco:
        W.anillo_foco(cr, x - 8, y + 1, w + 16, h - 2, 12)


def fundido(cr, x, y, w, h, alfa=1.0, abajo=True):
    """Lo que sigue más abajo se funde con el negro del panel, en vez de quedar cortado."""
    g = cairo.LinearGradient(0, y, 0, y + h)
    for u in range(5):                                   # curva suave: un degradé recto deja una línea a la vista
        k = u / 4
        v = k * k * (3 - 2 * k)
        g.add_color_stop_rgba(k, 0, 0, 0, alfa * (v if abajo else 1 - v))
    cr.new_path()
    cr.rectangle(x, y, w, h)
    cr.set_source(g)
    cr.fill()


# ------------------------------------------------------------------ armado
def abrir(nombre, cr=None, ancho=None):
    """Panel nuevo, con los márgenes de las tarjetas."""
    L = Layout(nombre, ancho or M.MENUS[nombre][0], cr)
    L.xi, L.wi, L.y, L._abajo = PAD, L.w - 2 * PAD, ARRIBA, PAD
    return L


def tarjeta(L, h, fn, gap=GAP, dentro=DENTRO, con_alto=False):
    """Una tarjeta es un solo bloque: entra, se funde y se mueve de una pieza. `fn(cr, ui, x, y, w)` recibe la columna de
    adentro y el borde de arriba de la tarjeta (y su alto final si `con_alto`: puede estirarse para emparejar columnas)."""
    x0, w0, caja = L.xi, L.wi, [h]

    def dibujo(cr, _m, ui, y):
        lleno(cr, x0, y, w0, caja[0], RADIO, TARJETA)
        fn(cr, ui, x0 + dentro, y, w0 - 2 * dentro, *(caja if con_alto else ()))
    L.caja = caja
    return L.bloque(h, dibujo, gap)


def emparejar(cols):
    """Estira la última tarjeta de cada columna para que todas terminen a la misma altura."""
    fin = max(c.y - c._gap for c in cols)
    for c in cols:
        falta = fin - (c.y - c._gap)
        if falta > 0 and c.bloques and getattr(c, "caja", None):
            y, h, fn = c.bloques[-1]
            c.caja[0] = h + falta
            c.bloques[-1] = (y, h + falta, fn)
            c.y += falta


def tarjeta_deslizador(L, id_, titulo, pct, dib, der=None, nivel=None, gap=GAP, pie=None, alto_pie=0):
    """Tarjeta con título, valor y deslizador. `pie(cr, ui, x, y, w)`: lo que va debajo, en `alto_pie` px."""
    ht = alto(L.cr, T_SUB, 600)
    yd = 14 + ht + 11
    y = L.y
    L.zona(id_, "desl", (L.xi + DENTRO, y + yd, L.wi - 2 * DENTRO, DESL_H), valor=pct, perilla=DESL_H)

    def fn(cr, ui, x, y, w):
        v = (ui.get("valor") or {}).get(id_, pct)                # mientras se arrastra manda el puntero, sin esperar al sistema
        W.texto(cr, titulo, x, y + 14, T_SUB, C.TEXTO_C, 600, w)
        base = y + 14 + W.linea_base(cr, T_SUB, 600)
        letra(cr, der if der is not None else f"{round(v)} %", x + w, base, T_TXT, C.C3 if der is not None else C.C2, 400,
              w - W.medir(cr, titulo, T_SUB, 600)[0] - 16, 0, True, True, True)
        deslizador(cr, x, y + yd, w, v / 100.0, dib, ui.get("foco") == id_, ui.get("hover") == id_, nivel)
        if pie:
            pie(cr, ui, x, y + yd + DESL_H, w)
    tarjeta(L, yd + DESL_H + (alto_pie or 16), fn, gap)
    return y


def aviso(L, s):
    """Renglón chico de aviso al pie (por ejemplo, datos de ejemplo)."""
    x0, w0 = L.xi, L.wi
    L.bloque(alto(L.cr, T_CHICO), lambda cr, m, ui, y: W.texto(cr, s, x0 + 4, y, T_CHICO, C.C3, 400, w0 - 8))
