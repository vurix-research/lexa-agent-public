"""Carátula de la música con Cairo: lee la imagen de la caché (PNG con cairo; JPEG con GdkPixbuf si está) y la dibuja con
esquinas redondeadas, guardada al doble para que se vea nítida en pantallas a 1,5×. Sin imagen (un video, o todavía
bajando) va una ficha neutra con el ícono real de la app o el sitio, o una nota. También arma el fondo de la tarjeta de
Música con los colores de la tapa. Sin GTK: GdkPixbuf se importa suelto y es opcional."""
import math
import os

import cairo

_CACHE = {}          # (ruta, mtime, lado) -> ImageSurface | None
_TOPE = 32
ESC = 2              # las superficies se guardan al doble de lo que se ve


def _desde_pixbuf(ruta, lado):
    try:
        import gi
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf
        _, w, h = GdkPixbuf.Pixbuf.get_file_info(ruta)
        e = lado / min(w, h) if min(w, h) > 0 else 0         # el lado corto a `lado`: una miniatura 16:9 no se deforma
        pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(ruta, round(w * e) or lado, round(h * e) or lado, False)
    except Exception:
        return None
    try:                       # rápido: GdkPixbuf -> PNG en memoria -> cairo (en C; el bucle de abajo es el respaldo)
        import io
        ok, png = pb.save_to_bufferv("png", [], [])
        if ok:
            return cairo.ImageSurface.create_from_png(io.BytesIO(png))
    except Exception:
        pass
    w, h, rs, nc, alfa = pb.get_width(), pb.get_height(), pb.get_rowstride(), pb.get_n_channels(), pb.get_has_alpha()
    px = pb.get_pixels()
    sf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    st, buf = sf.get_stride(), bytearray(sf.get_stride() * h)
    for y in range(h):
        o, d = y * rs, y * st
        for x in range(w):
            r, g, b = px[o], px[o + 1], px[o + 2]
            a = px[o + 3] if alfa else 255
            if a != 255:
                r, g, b = r * a // 255, g * a // 255, b * a // 255
            buf[d:d + 4] = bytes((b, g, r, a))
            o += nc
            d += 4
    sf.flush()
    sf.get_data()[:] = bytes(buf)
    sf.mark_dirty()
    return sf


def cargar(ruta, lado):
    """ImageSurface cuadrada de `lado` px con la imagen (recorte centrado), o None si no se puede leer."""
    if not ruta or not os.path.isfile(ruta):
        return None
    try:
        clave = (ruta, os.path.getmtime(ruta), int(lado))
    except OSError:
        return None
    if clave in _CACHE:
        return _CACHE[clave]
    lado = int(lado)
    fuente = None
    try:
        with open(ruta, "rb") as f:
            cab = f.read(8)
        if cab.startswith(b"\x89PNG"):
            fuente = cairo.ImageSurface.create_from_png(ruta)
    except (OSError, cairo.Error):
        fuente = None
    if fuente is None:
        fuente = _desde_pixbuf(ruta, lado)
    if fuente is not None:
        sf = cairo.ImageSurface(cairo.FORMAT_ARGB32, lado, lado)
        cr = cairo.Context(sf)
        w, h = fuente.get_width(), fuente.get_height()
        e = lado / min(w, h)
        cr.scale(e, e)
        cr.set_source_surface(fuente, -(w - lado / e) / 2, -(h - lado / e) / 2)
        cr.get_source().set_filter(cairo.FILTER_BEST)
        cr.paint()
        fuente = sf
    if len(_CACHE) >= _TOPE:
        _CACHE.pop(next(iter(_CACHE)))
    _CACHE[clave] = fuente
    return fuente


_ICONO = {}          # app o sitio -> ruta de su ícono en el sistema, o ""


def icono(app, lado):
    """Ícono real de la app o el sitio («Netflix», «LibreWolf»…) en una superficie de `lado` px, o None."""
    if app not in _ICONO:
        try:
            from . import apps_indice
            _ICONO[app] = (apps_indice.resolver(app, "") if app else "") or ""
        except Exception:
            _ICONO[app] = ""
    return cargar(_ICONO[app], lado)


def estampar(cr, img, x, y, lado, alfa=1.0):
    """Pinta una superficie cuadrada a `lado` px, tenga la resolución que tenga."""
    e = lado / img.get_width()
    cr.save()
    cr.translate(x, y)
    cr.scale(e, e)
    cr.set_source_surface(img, 0, 0)
    cr.get_source().set_filter(cairo.FILTER_BILINEAR)
    cr.paint_with_alpha(alfa)
    cr.restore()


def _camino(cr, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


def pintar(cr, x, y, lado, radio, tapa, app="", escala=1.0, glifo="nota"):
    """La tapa en un cuadrado de `lado`, esquinas `radio`. Sin imagen: ficha neutra con el ícono de `app` o el `glifo`.
    escala < 1 la achica hacia su centro (al pausar)."""
    cr.save()
    if escala != 1.0:
        cr.translate(x + lado / 2, y + lado / 2)
        cr.scale(escala, escala)
        cr.translate(-(x + lado / 2), -(y + lado / 2))
    cr.new_path()
    _camino(cr, x, y, lado, lado, radio)
    cr.save()
    cr.clip()
    img = cargar(tapa, lado * ESC)
    if img is not None:
        estampar(cr, img, x, y, lado)
    else:
        g = cairo.LinearGradient(0, y, 0, y + lado)
        g.add_color_stop_rgb(0, .165, .157, .204)
        g.add_color_stop_rgb(1, .098, .094, .125)
        cr.set_source(g)
        cr.paint()
        d = lado * (.62 if lado < 80 else .5)
        ic = icono(app, int(d * ESC)) if app else None
        if ic is not None:
            estampar(cr, ic, x + (lado - d) / 2, y + (lado - d) / 2, d)
        else:
            from . import iconos
            d = lado * .42
            iconos.dibujar(cr, glifo, x + (lado - d) / 2, y + (lado - d) / 2, d, (1, 1, 1, .5), 1.5)
    cr.restore()
    cr.new_path()
    _camino(cr, x + .5, y + .5, lado - 1, lado - 1, radio)
    cr.set_source_rgba(1, 1, 1, .08)
    cr.set_line_width(1)
    cr.stroke()
    cr.restore()


# ------------------------------------------------------------------ fondo de la tarjeta de Música
# Una vez por tema, en un hilo y con caché: el fondo ya terminado (los colores de la tapa hechos luz, oscurecidos, con
# esquinas redondas, la sombra de la tapa y un grano finísimo que evita las bandas) y el acento (color de la tapa con
# contraste legible; gris o muy oscura -> None y se usa el violeta de la barra). Cada cuadro solo copia la superficie.
import colorsys
import random
import threading

SINCRONO = [False]   # pruebas y --prueba: se calcula en el acto (píxeles deterministas)
AL_LISTO = []        # funciones sin argumentos que se llaman (desde el hilo) cuando un ambiente queda listo
_AMB = {}            # clave -> {"fondo": ImageSurface, "acento": rgba | None, "lum": luminancia máxima del fondo}
_PEND = set()
_AMB_TOPE = 6
_LOCK = threading.Lock()
LUM_MAX = .06        # luminancia máxima de los colores de la tapa: el texto blanco al 66 % se lee encima (≥ 4,5:1)
CANAL_MAX = .46      # y ningún canal más brillante que esto: un azul puro con poca luminancia igual encandila
BASE = (.078, .074, .102)      # negro violáceo: la tarjeta se distingue del panel aunque la tapa sea negra
CONTRASTE_MIN = 4.5  # WCAG AA para texto chico


def _lineal(v):
    return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4


def _srgb(v):
    return v * 12.92 if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055


def luminancia(c):
    """Luminancia relativa WCAG de un color 0..1."""
    return .2126 * _lineal(c[0]) + .7152 * _lineal(c[1]) + .0722 * _lineal(c[2])


def contraste(a, b):
    la, lb = luminancia(a), luminancia(b)
    return (max(la, lb) + .05) / (min(la, lb) + .05)


def _px(sf):
    sf.flush()
    d, st, n = bytes(sf.get_data()), sf.get_stride(), sf.get_width()
    return [tuple(c / 255.0 for c in d[y * st + x * 4:y * st + x * 4 + 3][::-1]) for y in range(sf.get_height()) for x in range(n)]


def tono_dominante(px):
    """(r, g, b) del tono que más pesa (saturado y con luz), o None si la tapa es gris o muy oscura."""
    bins, peso_total = {}, 0.0
    for r, g, b in px:
        h, s, v = colorsys.rgb_to_hsv(r, g, b)
        w = s * v if s > .18 and v > .18 else 0.0
        peso_total += w
        if w:
            k = int(h * 18) % 18
            e = bins.setdefault(k, [0.0, 0.0, 0.0, 0.0])
            e[0] += w
            e[1] += r * w
            e[2] += g * w
            e[3] += b * w
    if not bins or peso_total / max(1, len(px)) < .06:      # casi sin color: gris, blanco y negro o muy oscura
        return None
    w, r, g, b = max(bins.values())
    return (r / w, g / w, b / w)


def acento_legible(rgb, fondo=(0.0, 0.0, 0.0)):
    """El tono de la tapa llevado a un pastel que se lee sobre `fondo` (contraste ≥ CONTRASTE_MIN) y sobre el que se lee
    el ícono oscuro del botón de reproducir. None si no hay tono (-> violeta de la barra)."""
    if rgb is None:
        return None
    h, l, s = colorsys.rgb_to_hls(*rgb[:3])
    s = min(.72, max(.38, s))
    l = max(l, .62)
    c = colorsys.hls_to_rgb(h, l, s)
    while (contraste(c, fondo) < CONTRASTE_MIN or contraste(c, (.04, .04, .047)) < CONTRASTE_MIN) and l < .96:
        l += .02
        c = colorsys.hls_to_rgb(h, l, s)
    return (c[0], c[1], c[2], 1.0)


def _desenfocar(fuente, w, h, pasos):
    """Promedio de la superficie corrida en una grilla (desenfoque de caja barato, una sola vez)."""
    sf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    cr = cairo.Context(sf)
    n = 0
    for dx in pasos:
        for dy in pasos:
            n += 1
            cr.set_source_surface(fuente, dx, dy)
            cr.get_source().set_extend(cairo.EXTEND_PAD)
            cr.paint_with_alpha(1.0 / n)
    return sf


def _luz(c):
    """Un color de la tapa hecho luz de fondo: más vivo y nunca más claro que LUM_MAX (los grises, bastante menos)."""
    h, s, v = colorsys.rgb_to_hsv(*c)
    c = tuple(x + b * (1 - x) for x, b in zip(colorsys.hsv_to_rgb(h, min(1.0, s * 1.3), v), BASE))
    lum = luminancia(c)
    tope = LUM_MAX * (.4 + .6 * min(1.0, s / .35))
    if lum > tope:
        c = tuple(_srgb(_lineal(x) * tope / lum) for x in c)
    k = min(1.0, CANAL_MAX / max(c))
    gris, nivel = .75 * (1 - min(1.0, s / .25)), max(c) / max(BASE)      # blanco, negro y gris: al violeta apagado de la barra
    c = tuple(x * k * (1 - gris) + b * nivel * gris for x, b in zip(c, BASE))
    return tuple(max(x, b * .8) for x, b in zip(c, BASE))


def _sup(w, h):
    sf = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(w), int(h))
    return sf, cairo.Context(sf)


def _estirar(cr, sf, w, h):
    cr.save()
    cr.scale(w / sf.get_width(), h / sf.get_height())
    cr.set_source_surface(sf, 0, 0)
    cr.get_source().set_filter(cairo.FILTER_BILINEAR)
    cr.get_source().set_extend(cairo.EXTEND_PAD)
    cr.paint()
    cr.restore()


_GRANO = []


def _grano():
    if not _GRANO:
        sf = cairo.ImageSurface(cairo.FORMAT_A8, 128, 128)
        sf.flush()
        sf.get_data()[:] = random.Random(7).randbytes(sf.get_stride() * 128)
        sf.mark_dirty()
        pt = cairo.SurfacePattern(sf)
        pt.set_extend(cairo.EXTEND_REPEAT)
        _GRANO.append(pt)
    return _GRANO[0]


def _calcular(tapa, app, ancho, alto, radio=0, hueco=None):
    """El fondo de la tarjeta (ancho × alto, esquinas `radio`). hueco = (x, y, lado, radio) de la tapa: deja lista su
    sombra y la imagen grande, así nada se decodifica al dibujar."""
    img = cargar(tapa, 16) if tapa else None
    if tapa and hueco:
        cargar(tapa, hueco[2] * ESC)
    N = 12
    mapa, cm = _sup(N, N)
    if img is not None:
        px = _px(img)
        tono = tono_dominante(px)
        cm.scale(N / 16, N / 16)
        cm.set_source_surface(img, 0, 0)
        cm.get_source().set_filter(cairo.FILTER_GOOD)
        cm.paint()
        luces = [_luz(c) for c in _px(mapa)]
    else:                                               # sin tapa: el tono del ícono de la app, apenas, desde la izquierda
        ic = icono(app, 24) if app else None
        tono = tono_dominante(_px(ic)) if ic is not None else None
        c = _luz(tono) if tono else (.17, .16, .22)
        luces = [tuple(b + (v - b) * max(0.0, .85 - .8 * math.hypot(x / N - .1, y / N - .2)) for v, b in zip(c, BASE))
                 for y in range(N) for x in range(N)]
    cm.identity_matrix()
    for i, c in enumerate(luces):
        cm.set_source_rgb(*c)
        cm.rectangle(i % N, i // N, 1, 1)
        cm.fill()
    medio, c2 = _sup(96, 96)
    _estirar(c2, mapa, 96, 96)
    medio = _desenfocar(_desenfocar(medio, 96, 96, (-9, -3, 3, 9)), 96, 96, (-6, -2, 2, 6))    # luz, no formas
    w, h = int(ancho * ESC), int(alto * ESC)
    fondo, cr = _sup(w, h)
    _estirar(cr, medio, w, h)
    g = cairo.LinearGradient(0, 0, 0, h)                # abajo, más oscuro: asienta los controles
    for p, a in ((0, 0.0), (.35, .05), (1, .42)):
        g.add_color_stop_rgba(p, 0, 0, 0, a)
    cr.set_source(g)
    cr.paint()
    if hueco:                                           # sombra de la tapa: suave, cae hacia abajo
        x, y, lado, r = (v * ESC for v in hueco)
        n = 18
        for i in range(n):
            d = 24 * ESC * (1 - i / n) ** 1.6
            cr.new_path()
            _camino(cr, x - d, y - d + 7 * ESC, lado + 2 * d, lado + 2 * d, r + d)
            cr.set_source_rgba(0, 0, 0, .032)
            cr.fill()
    cr.set_source_rgba(1, 1, 1, .022)
    cr.mask(_grano())
    lum = max(luminancia(c) for c in luces)
    peor = max(luces, key=luminancia)
    sal, cr = _sup(w, h)
    _camino(cr, 0, 0, w, h, radio * ESC)
    cr.set_source_surface(fondo, 0, 0)
    cr.fill()
    g = cairo.LinearGradient(0, 0, 0, h)                # canto de luz: más claro arriba
    g.add_color_stop_rgba(0, 1, 1, 1, .13)
    g.add_color_stop_rgba(1, 1, 1, 1, .035)
    cr.new_path()
    _camino(cr, ESC / 2, ESC / 2, w - ESC, h - ESC, radio * ESC - ESC / 2)
    cr.set_line_width(ESC)
    cr.set_source(g)
    cr.stroke()
    return {"fondo": sal, "acento": acento_legible(tono, peor), "lum": lum}


def _clave_amb(tapa, app, ancho, alto):
    try:
        mt = os.path.getmtime(tapa) if tapa else 0
    except OSError:
        mt = 0
    return (tapa if mt else "", mt, "" if mt else app or "", int(ancho), int(alto))


def ambiente(tapa, app, ancho, alto, radio=0, hueco=None):
    """Fondo y acento listos para esta tapa (o, sin tapa, para el ícono de `app`), o None mientras se calculan en segundo
    plano (una sola vez por tema)."""
    k = _clave_amb(tapa, app, ancho, alto)
    r = _AMB.get(k)
    if r is not None:
        return r
    if SINCRONO[0]:
        return _guardar(k, _calcular(k[0], app, ancho, alto, radio, hueco))
    with _LOCK:
        if k in _PEND:
            return None
        _PEND.add(k)

    def hilo():
        try:
            _guardar(k, _calcular(k[0], app, ancho, alto, radio, hueco))
        except Exception:
            _guardar(k, _calcular("", "", ancho, alto, radio, hueco))
        finally:
            with _LOCK:
                _PEND.discard(k)
        for fn in list(AL_LISTO):
            try:
                fn()
            except Exception:
                pass
    threading.Thread(target=hilo, name="lexa-ambiente", daemon=True).start()
    return None


def _guardar(k, r):
    with _LOCK:
        if len(_AMB) >= _AMB_TOPE:
            _AMB.pop(next(iter(_AMB)))
        _AMB[k] = r
    return r
