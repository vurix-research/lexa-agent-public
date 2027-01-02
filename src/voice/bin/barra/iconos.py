"""Iconos de caja 20x20 (los del objeto ICON del diseño). Mini-parser de paths SVG
(M L H V A C Z, mayúsculas y minúsculas, más S Q T por si acaso) que traza en Cairo. Sin GTK."""
import math
import re

import cairo

# elementos: ("path", d) | ("circle", cx, cy, r, relleno) | ("rect", x, y, w, h, rx) | ("ellipse", cx, cy, rx, ry, rot)
ICON = {
    "control": [("rect", 2.5, 4, 15, 5, 2.5), ("circle", 13, 6.5, 1.3), ("rect", 2.5, 11, 15, 5, 2.5), ("circle", 7, 13.5, 1.3)],
    "buscar": [("circle", 8.5, 8.5, 5.5), ("path", "M13 13l4 4")],
    "ram": [("rect", 2, 5, 16, 9, 2), ("path", "M5.5 14v3M9 14v3M11 14v3M14.5 14v3M6 8.5h2M12 8.5h2")],
    "wifi": [("path", "M2.5 8a11 11 0 0 1 15 0M5 11a7.4 7.4 0 0 1 10 0M7.6 14a3.5 3.5 0 0 1 4.8 0"),
             ("circle", 10, 16.5, .8, True)],
    "wifiNo": [("path", "M2.5 8a11 11 0 0 1 15 0M5 11a7.4 7.4 0 0 1 10 0M7.6 14a3.5 3.5 0 0 1 4.8 0", .35),
               ("path", "M3.5 3.5l13 13")],
    "vpn": [("path", "M10 2l6 2.5v5c0 4-2.6 6.6-6 8.5-3.4-1.9-6-4.5-6-8.5v-5z"), ("path", "M7.4 10l1.8 1.8 3.4-3.6")],
    "escudo": [("path", "M10 2l6 2.5v5c0 4-2.6 6.6-6 8.5-3.4-1.9-6-4.5-6-8.5v-5z")],
    "vol": [("path", "M3 8h3l4-3.5v11L6 12H3z"), ("path", "M13 7.5a3.5 3.5 0 0 1 0 5M15.5 5a7 7 0 0 1 0 10")],
    "volBajo": [("path", "M3 8h3l4-3.5v11L6 12H3z"), ("path", "M13 7.5a3.5 3.5 0 0 1 0 5")],
    "volNo": [("path", "M3 8h3l4-3.5v11L6 12H3z"), ("path", "M13.5 8l4 4M17.5 8l-4 4")],
    "campana": [("path", "M5 14V9a5 5 0 0 1 10 0v5l1.5 1.5h-13zM8.5 17.5a1.6 1.6 0 0 0 3 0")],
    "luna": [("path", "M16 12.6A6.6 6.6 0 0 1 7.4 4a6.6 6.6 0 1 0 8.6 8.6z")],
    "apagar": [("path", "M10 2.5v7M6 5.2a6.5 6.5 0 1 0 8 0")],
    "chev": [("path", "M8 5l5 5-5 5")],
    "chevL": [("path", "M12 5l-5 5 5 5")],
    "mundo": [("circle", 10, 10, 7), ("path", "M3 10h14M10 3c2.6 2 3.6 4.4 3.6 7s-1 5-3.6 7c-2.6-2-3.6-4.4-3.6-7s1-5 3.6-7")],
    "atomo": [("circle", 10, 10, 1.4), ("path", "M10 6.6c4.4 0 7.5 1.5 7.5 3.4s-3.1 3.4-7.5 3.4S2.5 11.9 2.5 10 5.6 6.6 10 6.6M6.6 10c0-4.4 1.5-7.5 3.4-7.5s3.4 3.1 3.4 7.5-1.5 7.5-3.4 7.5S6.6 14.4 6.6 10")],
    "reloj": [("circle", 10, 10, 7), ("path", "M10 6v4.2l2.8 1.8")],
    "check": [("path", "M5 10.5l3.2 3.2L15 7")],
    "x": [("path", "M6 6l8 8M14 6l-8 8")],
    "mas": [("path", "M10 4.5v11M4.5 10h11")],
    "lock": [("rect", 5, 9, 10, 8, 2), ("path", "M7 9V7a3 3 0 0 1 6 0v2")],
    "sol": [("circle", 10, 10, 3.2), ("path", "M10 2.5v1.8M10 15.7v1.8M2.5 10h1.8M15.7 10h1.8M4.7 4.7l1.3 1.3M14 14l1.3 1.3M4.7 15.3L6 14M14 6l1.3-1.3")],
    "bt": [("path", "M6 6.5l8 7-4 3.5V3l4 3.5-8 7")],
    "mic": [("rect", 7.5, 2.5, 5, 9, 2.5), ("path", "M4.5 9.5a5.5 5.5 0 0 0 11 0M10 15v2.5")],
    "cal": [("rect", 3, 4, 14, 13, 2.5), ("path", "M3 8h14M7 2.5v3M13 2.5v3")],
    "mail": [("rect", 2.5, 4.5, 15, 11, 2.2), ("path", "M3 5.5l7 5.5 7-5.5")],
    "salir": [("path", "M8 3.5H5a1.5 1.5 0 0 0-1.5 1.5v10A1.5 1.5 0 0 0 5 16.5h3M12 6.5L15.5 10 12 13.5M15.5 10H7.5")],
    "reiniciar": [("path", "M15.5 10A5.5 5.5 0 1 1 13.8 6"), ("path", "M14.5 2.5v3.8h-3.8")],
    "rayo": [("path", "M11 2.5L4.5 11H10l-1 6.5L15.5 9H10z")],
    "circulo": [("circle", 10, 10, 6.5)],
    "libro": [("path", "M3.5 4.5H8a2 2 0 0 1 2 2V16a2 2 0 0 0-2-2H3.5zM16.5 4.5H12a2 2 0 0 0-2 2V16a2 2 0 0 1 2-2h4.5z")],
    "nube": [("path", "M6 15.5h8a3 3 0 0 0 .5-5.95A4.5 4.5 0 0 0 6 9a3.3 3.3 0 0 0 0 6.5z")],
    "video": [("rect", 2.5, 5.5, 10.5, 9, 2), ("path", "M13 9l4.5-2.5v7L13 11")],
    "pantalla": [("rect", 2.5, 3.5, 15, 10, 2), ("path", "M7 17h6M10 13.5V17")],
    "clase": [("path", "M2 8l8-4 8 4-8 4z"), ("path", "M5.5 9.8V13c0 1.4 2 2.5 4.5 2.5s4.5-1.1 4.5-2.5V9.8M18 8v4.5")],
    "hoja": [("path", "M4.5 15.5C4 9 8 4.5 16 4.5c0 7.5-4 11.5-11 11"), ("path", "M4.5 15.5l6-6")],
    "medio": [("path", "M3.5 14a6.5 6.5 0 1 1 13 0"), ("path", "M10 14l3-4")],
    "term": [("rect", 2.5, 3.5, 15, 13, 2), ("path", "M6 8l2.5 2L6 12M10.5 12.5H14")],
    "nubeSol": [("path", "M6 16h7.5a3.2 3.2 0 0 0 .4-6.4 4.4 4.4 0 0 0-8.4 1A2.7 2.7 0 0 0 6 16z"), ("path", "M13.6 3.2v1.3M17.4 5.6l-.9.9M18.6 9.6h-1.3")],
    "laptop": [("rect", 4, 4.5, 12, 8, 1.5), ("path", "M2 15.5h16")],
    "auri": [("path", "M4 12V10a6 6 0 0 1 12 0v2"), ("rect", 3, 11.5, 3, 5, 1.2), ("rect", 14, 11.5, 3, 5, 1.2)],
    "chispa": [("path", "M10 3l1.6 4.4L16 9l-4.4 1.6L10 15l-1.6-4.4L4 9l4.4-1.6z")],
    "spotify": [("circle", 10, 10, 7.5), ("path", "M6.2 8.2c2.6-.8 5.4-.6 7.8.7M6.7 10.9c2-.6 4.2-.4 6 .6M7.3 13.3c1.5-.4 3-.2 4.3.4")],
}
TRAZO = 1.7   # unidades de la caja de 20

_TOK = re.compile(r"[MmLlHhVvAaCcSsQqTtZz]|-?(?:\d+\.?\d*|\.\d+)(?:e-?\d+)?")
_NARG = {"M": 2, "L": 2, "H": 1, "V": 1, "A": 7, "C": 6, "S": 4, "Q": 4, "T": 2, "Z": 0}


def parsear_path(d):
    """'M13 13l4 4' -> [('M', [13, 13]), ('l', [4, 4])]. Un comando con más argumentos se repite (M -> L)."""
    toks = _TOK.findall(d)
    out, i = [], 0
    while i < len(toks):
        c = toks[i]
        i += 1
        n = _NARG[c.upper()]
        if n == 0:
            out.append((c, []))
            continue
        primero = True
        while i < len(toks) and not toks[i].isalpha():
            args = []
            # los flags del arco pueden ir pegados ("0 0 1"), aquí vienen separados por espacios
            for _ in range(n):
                args.append(float(toks[i]))
                i += 1
            cc = c if primero else ("L" if c == "M" else "l" if c == "m" else c)
            out.append((cc, args))
            primero = False
    return out


def _arco(cr, x0, y0, rx, ry, fi, fa, fs, x, y):
    """Arco SVG (parametrización de extremos) -> arcos Cairo (conversión del apéndice B.2.4 de SVG)."""
    if (x0, y0) == (x, y):
        return
    rx, ry = abs(rx), abs(ry)
    if rx == 0 or ry == 0:
        cr.line_to(x, y)
        return
    ph = math.radians(fi)
    c, s = math.cos(ph), math.sin(ph)
    dx, dy = (x0 - x) / 2, (y0 - y) / 2
    x1p, y1p = c * dx + s * dy, -s * dx + c * dy
    lam = x1p ** 2 / rx ** 2 + y1p ** 2 / ry ** 2
    if lam > 1:
        k = math.sqrt(lam)
        rx, ry = rx * k, ry * k
    num = rx ** 2 * ry ** 2 - rx ** 2 * y1p ** 2 - ry ** 2 * x1p ** 2
    den = rx ** 2 * y1p ** 2 + ry ** 2 * x1p ** 2
    co = math.sqrt(max(0.0, num / den)) if den else 0.0
    if fa == fs:
        co = -co
    cxp, cyp = co * rx * y1p / ry, -co * ry * x1p / rx
    cx = c * cxp - s * cyp + (x0 + x) / 2
    cy = s * cxp + c * cyp + (y0 + y) / 2

    def ang(ux, uy, vx, vy):
        a = math.atan2(ux * vy - uy * vx, ux * vx + uy * vy)
        return a
    t1 = ang(1, 0, (x1p - cxp) / rx, (y1p - cyp) / ry)
    dt = ang((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry)
    if not fs and dt > 0:
        dt -= 2 * math.pi
    elif fs and dt < 0:
        dt += 2 * math.pi
    cr.save()
    cr.translate(cx, cy)
    cr.rotate(ph)
    cr.scale(rx, ry)
    (cr.arc if dt > 0 else cr.arc_negative)(0, 0, 1, t1, t1 + dt)
    cr.restore()


def trazar_path(cr, d):
    """Agrega el path SVG d al camino actual de cr (coordenadas de la caja de 20)."""
    x = y = sx = sy = 0.0     # punto actual e inicio del subcamino
    px = py = None            # último punto de control (para S y T)
    for cmd, a in parsear_path(d):
        rel = cmd.islower()
        C = cmd.upper()
        if C == "Z":
            cr.close_path()
            x, y = sx, sy
            px = py = None
            continue
        if C == "H":
            nx, ny = (x + a[0] if rel else a[0]), y
        elif C == "V":
            nx, ny = x, (y + a[0] if rel else a[0])
        else:
            nx, ny = (x + a[-2] if rel else a[-2]), (y + a[-1] if rel else a[-1])
        ox, oy = (x, y) if rel else (0.0, 0.0)
        if C == "M":
            cr.move_to(nx, ny)
            sx, sy = nx, ny
            px = py = None
        elif C in "LHV":
            cr.line_to(nx, ny)
            px = py = None
        elif C == "C":
            cr.curve_to(a[0] + ox, a[1] + oy, a[2] + ox, a[3] + oy, nx, ny)
            px, py = a[2] + ox, a[3] + oy
        elif C == "S":
            c1x, c1y = (2 * x - px, 2 * y - py) if px is not None else (x, y)
            cr.curve_to(c1x, c1y, a[0] + ox, a[1] + oy, nx, ny)
            px, py = a[0] + ox, a[1] + oy
        elif C in "QT":
            if C == "Q":
                qx, qy = a[0] + ox, a[1] + oy
            else:
                qx, qy = (2 * x - px, 2 * y - py) if px is not None else (x, y)
            cr.curve_to(x + 2 / 3 * (qx - x), y + 2 / 3 * (qy - y), nx + 2 / 3 * (qx - nx), ny + 2 / 3 * (qy - ny), nx, ny)
            px, py = qx, qy
        elif C == "A":
            _arco(cr, x, y, a[0], a[1], a[2], int(a[3]), int(a[4]), nx, ny)
            px = py = None
        x, y = nx, ny


def _rect(cr, x, y, w, h, rx):
    rx = min(rx, w / 2, h / 2)
    if rx <= 0:
        cr.rectangle(x, y, w, h)
        return
    cr.new_sub_path()
    cr.arc(x + w - rx, y + rx, rx, -math.pi / 2, 0)
    cr.arc(x + w - rx, y + h - rx, rx, 0, math.pi / 2)
    cr.arc(x + rx, y + h - rx, rx, math.pi / 2, math.pi)
    cr.arc(x + rx, y + rx, rx, math.pi, 1.5 * math.pi)
    cr.close_path()


def dibujar_volumen(cr, x, y, tam, color, pct, trazo=TRAZO):
    """Parlante con las dos ondas que se van llenando con el volumen: la onda vacía queda tenue (.22)
    y se enciende de a poco, en vez de saltar entre tres iconos."""
    f1 = min(1.0, max(0.0, pct / 33.0))
    f2 = min(1.0, max(0.0, (pct - 33.0) / 34.0))
    ICON["_vol"] = [("path", "M3 8h3l4-3.5v11L6 12H3z"),
                    ("path", "M13 7.5a3.5 3.5 0 0 1 0 5", .22 + .78 * f1),
                    ("path", "M15.5 5a7 7 0 0 1 0 10", .22 + .78 * f2)]
    return dibujar(cr, "_vol", x, y, tam, color, trazo)


def dibujar(cr, nombre, x, y, tam, color, trazo=TRAZO):
    """Dibuja el icono `nombre` con la esquina sup. izq. en (x, y) y lado `tam` px. Trazo 1.7 unidades,
    puntas y uniones redondas, sin relleno (salvo los puntos marcados)."""
    elementos = ICON.get(nombre)
    if not elementos:
        return False
    cr.save()
    cr.translate(x, y)
    cr.scale(tam / 20.0, tam / 20.0)
    cr.set_line_width(trazo)
    cr.set_line_cap(0 + 1)      # LINE_CAP_ROUND
    cr.set_line_join(1)         # LINE_JOIN_ROUND
    for el in elementos:
        alfa = 1.0
        cr.new_path()
        if el[0] == "path":
            trazar_path(cr, el[1])
            alfa = el[2] if len(el) > 2 else 1.0
        elif el[0] == "circle":
            cr.new_sub_path()
            cr.arc(el[1], el[2], el[3], 0, 2 * math.pi)
        elif el[0] == "rect":
            _rect(cr, *el[1:6])
        r, g, b = color[0], color[1], color[2]
        a0 = color[3] if len(color) > 3 else 1.0
        cr.set_source_rgba(r, g, b, a0 * alfa)
        if el[0] == "circle" and len(el) > 4 and el[4]:
            cr.fill()
        else:
            cr.stroke()
    cr.restore()
    return True


# ------------------------------------------------------------------ batería (estilo Apple)
# medidas en px para alto = 23 (el de la barra): cuerpo 26×13, separación 1.5, borne 2×5
_BAT_W, _BAT_H, _BAT_SEP, _BAT_BORNE_W, _BAT_BORNE_H = 26.0, 13.0, 1.5, 2.0, 5.0
_RAYO = ((1.6, -7.8), (-4.6, 1.1), (-.7, 1.1), (-1.6, 7.8), (4.6, -1.1), (.7, -1.1))     # respecto del centro del cuerpo


def dibujar_bateria(cr, x, y, alto, pct, color, relleno=None, rayo=False):
    """Cuerpo redondeado con contorno tenue, relleno proporcional, borne aparte y rayo al cargar. (x, y) es la esquina
    de una caja de `alto` px de lado vertical; la batería queda centrada en ella. Devuelve el ancho en px."""
    s = alto / 23.0
    rgb, a0 = color[:3], (color[3] if len(color) > 3 else 1.0)
    cr.save()
    cr.translate(x, y + alto / 2)
    cr.scale(s, s)
    cr.new_path()
    cr.rectangle(-2, -12, ancho_bateria(23) + 4, 24)
    cr.clip()
    cr.push_group()                                   # en grupo: el borde del rayo recorta de verdad (también con hover)
    cr.set_source_rgba(*rgb, .45 * a0)
    cr.set_line_width(1.3)
    _rect(cr, .65, -_BAT_H / 2 + .65, _BAT_W - 1.3, _BAT_H - 1.3, 3.5)
    cr.stroke()
    _rect(cr, _BAT_W + _BAT_SEP, -_BAT_BORNE_H / 2, _BAT_BORNE_W, _BAT_BORNE_H, 1)
    cr.fill()
    p = max(0.0, min(100.0, pct))
    if p > 0:
        cr.set_source_rgba(*(relleno or color))
        _rect(cr, 2, -_BAT_H / 2 + 2, max(2.0, (_BAT_W - 4) * p / 100.0), _BAT_H - 4, 2.2)
        cr.fill()
    if rayo:
        cr.new_path()
        for i, (dx, dy) in enumerate(_RAYO):
            (cr.line_to if i else cr.move_to)(_BAT_W / 2 + dx, dy)
        cr.close_path()
        cr.set_line_join(1)
        cr.set_line_width(3.0)                        # la mitad queda bajo el relleno: borde visible de 1.5
        cr.set_operator(cairo.OPERATOR_CLEAR)
        cr.stroke_preserve()
        cr.set_operator(cairo.OPERATOR_OVER)
        cr.set_source_rgba(*rgb, a0)
        cr.fill()
    cr.pop_group_to_source()
    cr.paint()
    cr.restore()
    return ancho_bateria(alto)


def ancho_bateria(alto):
    return (_BAT_W + _BAT_SEP + _BAT_BORNE_W) * alto / 23.0


# ------------------------------------------------------------------ glifos sólidos de la barra (caja 20×20)
_CAMPANA = ("M10 2.5C6.9 2.5 5 4.9 5 8V11L3.4 13.6C3.1 14.1 3.5 14.8 4.1 14.8H15.9C16.5 14.8 16.9 14.1 16.6 13.6"
            "L15 11V8C15 4.9 13.1 2.5 10 2.5Z")
_BADAJO = "M8 16A2 2 0 0 0 12 16Z"
_LUNA = "M15.5 12.5A6.5 6.5 0 1 1 8 4A5.2 5.2 0 0 0 15.5 12.5Z"
_ESCUDO = "M10 2L16.5 4.5V9.5C16.5 13.6 13.7 16.6 10 18C6.3 16.6 3.5 13.6 3.5 9.5V4.5Z"


def _trazo(cr, d, ancho):
    cr.new_path()
    trazar_path(cr, d)
    cr.set_line_width(ancho)
    cr.stroke()


def _lleno(cr, d):
    cr.new_path()
    trazar_path(cr, d)
    cr.fill()


def _punto(cr, x, y, r):
    cr.new_path()
    cr.arc(x, y, r, 0, 2 * math.pi)
    cr.fill()


def _g_lupa(cr, rgb, nivel):
    cr.new_path()
    cr.arc(8.6, 8.6, 5.2, 0, 2 * math.pi)
    cr.set_line_width(2.0)
    cr.stroke()
    _trazo(cr, "M12.6 12.6L16.6 16.6", 2.2)


def _g_campana(cr, rgb, nivel):
    _lleno(cr, _CAMPANA)
    _lleno(cr, _BADAJO)


def _g_luna(cr, rgb, nivel):
    _lleno(cr, _LUNA)


def _g_wifi(cr, rgb, nivel):
    """nivel 3..1: arcos encendidos (el punto cuenta como base); 0: sin conexión (todo tenue y tachado)."""
    n = 3 if nivel is None else int(nivel)
    cy = 15.2                                             # corrido hacia arriba para que el dibujo quede centrado
    cr.set_line_width(2.3)
    for i, r in enumerate((3.4, 6.8, 10.2), 1):
        cr.set_source_rgba(*rgb, 1.0 if i <= n else .28)
        cr.new_path()
        cr.arc(10, cy, r, -.75 * math.pi, -.25 * math.pi)
        cr.stroke()
    cr.set_source_rgba(*rgb, 1.0 if n else .28)
    _punto(cr, 10, cy, 1.6)
    if not n:
        cr.set_source_rgb(*rgb)
        cr.set_operator(cairo.OPERATOR_CLEAR)             # aire alrededor de la diagonal
        _trazo(cr, "M4 4L16 16", 4.4)
        cr.set_operator(cairo.OPERATOR_OVER)
        _trazo(cr, "M4 4L16 16", 2 / 1.15)                # 2 px a tamaño de la barra


def _g_escudo(cr, rgb, nivel):
    if nivel == 0:                                        # VPN apagada: solo el contorno, tenue
        cr.set_source_rgba(*rgb, .45)
        _trazo(cr, _ESCUDO, 1.5)
        return
    _lleno(cr, _ESCUDO)
    cr.set_operator(cairo.OPERATOR_CLEAR)
    _trazo(cr, "M7 10L9.2 12.2L13.2 7.8", 1.8)
    cr.set_operator(cairo.OPERATOR_OVER)


def _g_parlante(cr, rgb, nivel):
    """nivel = volumen en %; 0 (o mute) = X en lugar de las ondas."""
    _lleno(cr, "M3 7.5H6L10 4V16L6 12.5H3Z")
    cr.set_line_width(1.0)                                # suaviza las puntas del cuerpo
    cr.new_path()
    trazar_path(cr, "M3 7.5H6L10 4V16L6 12.5H3Z")
    cr.stroke()
    pct = 100 if nivel is None else nivel
    if pct <= 0:
        _trazo(cr, "M12.8 7.8L17.2 12.2M17.2 7.8L12.8 12.2", 1.7)
        return
    cr.set_line_width(1.7)
    for r in (3.2, 6.0)[:1 if pct < 34 else 2]:
        cr.new_path()
        cr.arc(10, 10, r, -math.radians(40), math.radians(40))
        cr.stroke()


def _g_chip(cr, rgb, nivel):
    cr.new_path()
    _rect(cr, 4, 4, 12, 12, 2.5)
    cr.fill()
    cr.set_operator(cairo.OPERATOR_CLEAR)
    cr.new_path()
    _rect(cr, 7.5, 7.5, 5, 5, 1)
    cr.fill()
    cr.set_operator(cairo.OPERATOR_OVER)
    for v in (7, 10, 13):
        _trazo(cr, f"M{v} 4V2M{v} 16V18M4 {v}H2M16 {v}H18", 1.3)


def _g_auricular(cr, rgb, nivel):
    _trazo(cr, "M4 12V10A6 6 0 0 1 16 10V12", 1.8)
    for cx in (2.8, 13.8):
        cr.new_path()
        _rect(cr, cx, 10.8, 3.4, 5.6, 1.4)
        cr.fill()


def _g_apagar(cr, rgb, nivel):
    cr.set_line_width(2.0)
    cr.new_path()
    cr.arc(10, 10.6, 6.2, -math.pi / 3, 4 * math.pi / 3)     # 300°, hueco arriba
    cr.stroke()
    _trazo(cr, "M10 3.2V9.6", 2.0)


GLIFOS = {"lupa": _g_lupa, "campana": _g_campana, "luna": _g_luna, "wifi": _g_wifi, "escudo": _g_escudo,
          "parlante": _g_parlante, "chip": _g_chip, "auricular": _g_auricular, "apagar": _g_apagar}


def glifo(cr, nombre, x, y, tam, color, nivel=None, alfa=1.0):
    """Glifo sólido `nombre` con la esquina sup. izq. en (x, y) y lado `tam` px. `nivel`: wifi 0..3, parlante = %,
    escudo 0 = apagado. Se compone en un grupo: el alfa es parejo aunque haya partes encimadas."""
    fn = GLIFOS.get(nombre) or SIMBOLOS.get(nombre)
    if fn is None:
        return False
    rgb, a0 = color[:3], (color[3] if len(color) > 3 else 1.0)
    cr.save()
    cr.translate(x, y)
    cr.scale(tam / 20.0, tam / 20.0)
    cr.new_path()
    cr.rectangle(-1, -1, 22, 22)                          # acota el grupo al glifo (barato)
    cr.clip()
    cr.push_group()
    cr.set_source_rgb(*rgb)
    cr.set_line_cap(1)
    cr.set_line_join(1)
    fn(cr, rgb, nivel)
    cr.pop_group_to_source()
    cr.paint_with_alpha(a0 * alfa)
    cr.restore()
    return True

# ------------------------------------------------------------------ símbolos de los paneles: sólidos, misma caja 20×20
def _limpio(cr, d, ancho):
    """Trazo que cala el dibujo (deja ver el fondo)."""
    cr.set_operator(cairo.OPERATOR_CLEAR)
    _trazo(cr, d, ancho)
    cr.set_operator(cairo.OPERATOR_OVER)


def _caja(cr, x, y, w, h, r):
    cr.new_path()
    _rect(cr, x, y, w, h, r)


def _s_sol(cr, rgb, nivel):
    _punto(cr, 10, 10, 3.7)
    cr.set_line_width(1.9)
    for i in range(8):
        a = i * math.pi / 4
        cr.new_path()
        cr.move_to(10 + 6.3 * math.cos(a), 10 + 6.3 * math.sin(a))
        cr.line_to(10 + 7.9 * math.cos(a), 10 + 7.9 * math.sin(a))
        cr.stroke()


def _s_mic(cr, rgb, nivel):
    _caja(cr, 7.1, 1.9, 5.8, 9.8, 2.9)
    cr.fill()
    _trazo(cr, "M4.5 9V9.3A5.5 5.5 0 0 0 15.5 9.3V9M10 14.9V17.6M7.2 17.8H12.8", 1.7)


def _s_bt(cr, rgb, nivel):
    _trazo(cr, "M5.8 6.2L14 13.7L10 17.3V2.7L14 6.3L5.8 13.8", 1.75)


def _s_hoja(cr, rgb, nivel):
    _lleno(cr, "M16.9 3.1C16.9 3.1 9 2.4 5.5 6.1C2.7 9.1 3.6 12.8 5.2 14.4C6.9 16.1 11 16.9 13.9 14.2C17.6 10.8 16.9 3.1 16.9 3.1Z")
    _limpio(cr, "M12.6 7.2C9.2 9 6.8 11.4 4.6 15.4", 1.4)
    _trazo(cr, "M4.9 14.9L3.5 17", 1.6)


RAYO = ("M11.7 1.8L4.5 11.1C4.2 11.5 4.5 12 5 12H9.1L7.9 17.7C7.8 18.4 8.5 18.7 8.9 18.2L15.9 8.9C16.2 8.5 15.9 8 15.4 8H11.2"
        "L12.7 2.3C12.9 1.6 12.1 1.3 11.7 1.8Z")


def _s_rayo(cr, rgb, nivel):
    _lleno(cr, RAYO)


def calado(cr, d, x, y, tam, borde, color):
    """Dibujo sólido `d` con un borde recortado de `borde` px alrededor. Va adentro de un grupo (push_group)."""
    k = tam / 20.0
    cr.save()
    cr.translate(x, y)
    cr.scale(k, k)
    cr.new_path()
    trazar_path(cr, d)
    cr.set_line_join(1)
    cr.set_line_width(2 * borde / k)
    cr.set_operator(cairo.OPERATOR_CLEAR)
    cr.stroke_preserve()
    cr.set_operator(cairo.OPERATOR_OVER)
    cr.set_source_rgba(*color)
    cr.fill()
    cr.restore()


def _s_medidor(cr, rgb, nivel):
    cr.set_line_width(2.0)
    cr.new_path()
    cr.arc(10, 11.2, 7.1, math.radians(150), math.radians(390))
    cr.stroke()
    _trazo(cr, "M10 11.2L13.2 7.2", 1.9)
    _punto(cr, 10, 11.2, 1.9)


def _s_laptop(cr, rgb, nivel):
    _caja(cr, 3.9, 4.3, 12.2, 8.6, 1.9)
    cr.set_line_width(1.7)
    cr.stroke()
    _caja(cr, 1.5, 14.2, 17, 2, 1)
    cr.fill()


def _s_pantalla(cr, rgb, nivel):
    _caja(cr, 2.3, 3.2, 15.4, 10.6, 2.2)
    cr.set_line_width(1.7)
    cr.stroke()
    _trazo(cr, "M10 14V16.6M6.7 16.9H13.3", 1.7)


def _s_clase(cr, rgb, nivel):
    _lleno(cr, "M10 3.4L19 7.9L10 12.4L1 7.9Z")
    _trazo(cr, "M10 3.4L19 7.9L10 12.4L1 7.9Z", .8)
    _lleno(cr, "M4.7 11.3V14.1C4.7 15.6 7 16.8 10 16.8S15.3 15.6 15.3 14.1V11.3L10 13.9Z")
    _trazo(cr, "M18.1 8.4V13", 1.3)


def _s_candado(cr, rgb, nivel):
    _caja(cr, 4, 8.6, 12, 9, 2.3)
    cr.fill()
    _trazo(cr, "M6.7 9V6.1A3.3 3.3 0 0 1 13.3 6.1V9", 1.8)


def _s_salir(cr, rgb, nivel):
    _trazo(cr, "M8.6 3.2H5.6A1.9 1.9 0 0 0 3.7 5.1V14.9A1.9 1.9 0 0 0 5.6 16.8H8.6", 1.8)
    _trazo(cr, "M12.7 6.3L16.4 10L12.7 13.7M16 10H8.2", 1.8)


def _s_reiniciar(cr, rgb, nivel):
    cr.set_line_width(1.9)
    cr.new_path()
    cr.arc(10, 10.4, 6.3, math.radians(-28), math.radians(284))
    cr.stroke()
    _lleno(cr, "M9.6 .9L14.2 4.1L10.4 8Z")
    _trazo(cr, "M9.6 .9L14.2 4.1L10.4 8Z", .6)


def _s_engranaje(cr, rgb, nivel):
    cr.new_path()
    n = 8
    for i in range(n):
        a = 2 * math.pi * i / n
        for j, (r, d) in enumerate(((6.1, -.24), (8.2, -.15), (8.2, .15), (6.1, .24))):
            x, y = 10 + r * math.cos(a + d), 10 + r * math.sin(a + d)
            (cr.move_to if not i and not j else cr.line_to)(x, y)
    cr.close_path()
    cr.fill_preserve()
    cr.set_line_width(.9)
    cr.stroke()
    cr.set_operator(cairo.OPERATOR_CLEAR)
    _punto(cr, 10, 10, 2.8)
    cr.set_operator(cairo.OPERATOR_OVER)


def _s_personas(cr, rgb, nivel):
    _punto(cr, 13.9, 7.2, 2.4)
    _lleno(cr, "M10.4 16H18.6C18.9 13.2 16.9 10.9 13.9 10.9C12.4 10.9 11.4 11.3 10.4 12.2Z")
    cr.set_operator(cairo.OPERATOR_CLEAR)
    _punto(cr, 7.4, 6.6, 4.1)
    _lleno(cr, "M-.2 17.4C-.2 12.4 2.9 9.8 7.4 9.8S15 12.4 15 17.4Z")
    cr.set_operator(cairo.OPERATOR_OVER)
    _punto(cr, 7.4, 6.6, 3)
    _lleno(cr, "M1.6 16C1.6 12.8 4.1 10.8 7.4 10.8S13.2 12.8 13.2 16Z")


def _s_ventana(cr, rgb, nivel):
    _caja(cr, 2.4, 3.7, 15.2, 12.6, 2.6)
    cr.set_line_width(1.7)
    cr.stroke()
    cr.save()
    _caja(cr, 2.4, 3.7, 15.2, 12.6, 2.6)
    cr.clip()
    cr.rectangle(2, 3, 16, 4.6)
    cr.fill()
    cr.restore()


def _s_sobre(cr, rgb, nivel):
    _caja(cr, 1.9, 4, 16.2, 12, 2.4)
    cr.fill()
    _limpio(cr, "M3.6 6.6L10 11.3L16.4 6.6", 1.5)


def _s_calendario(cr, rgb, nivel):
    _trazo(cr, "M6.7 2.3V5M13.3 2.3V5", 1.8)
    _caja(cr, 2.7, 3.6, 14.6, 13.8, 2.8)
    cr.fill()
    cr.set_operator(cairo.OPERATOR_CLEAR)
    cr.new_path()
    cr.rectangle(4.2, 7.6, 11.6, 1.2)
    cr.fill()
    for x, y in ((6.7, 11.4), (10, 11.4), (13.3, 11.4), (6.7, 14.4), (10, 14.4)):
        _punto(cr, x, y, 1)
    cr.set_operator(cairo.OPERATOR_OVER)


def _s_terminal(cr, rgb, nivel):
    _caja(cr, 1.9, 3.2, 16.2, 13.6, 2.8)
    cr.fill()
    _limpio(cr, "M5.5 7.3L8.3 10L5.5 12.7M10.2 12.9H14.2", 1.6)


def _s_descarga(cr, rgb, nivel):
    _punto(cr, 10, 10, 8)
    _limpio(cr, "M10 5.6V13.6M6.7 10.5L10 13.8L13.3 10.5", 1.8)


def _s_nota(cr, rgb, nivel):
    _trazo(cr, "M7.7 14.8V5.1L15.7 3.3V13", 1.7)
    _lleno(cr, "M7.7 4.4L15.7 2.6V6L7.7 7.8Z")
    _punto(cr, 6, 14.8, 2.4)
    _punto(cr, 14, 13, 2.4)


def _s_documento(cr, rgb, nivel):
    _lleno(cr, "M6.4 2.2H11.2L15.8 6.8V15.7A2.1 2.1 0 0 1 13.7 17.8H6.4A2.1 2.1 0 0 1 4.3 15.7V4.3A2.1 2.1 0 0 1 6.4 2.2Z")
    _limpio(cr, "M11 2.4V6.9H15.6", 1.2)


def _s_alerta(cr, rgb, nivel):
    _lleno(cr, "M10 3.2L17.7 16.2H2.3Z")
    _trazo(cr, "M10 3.2L17.7 16.2H2.3Z", 2.2)
    _limpio(cr, "M10 7.6V11.4", 1.8)
    cr.set_operator(cairo.OPERATOR_CLEAR)
    _punto(cr, 10, 14.2, 1.1)
    cr.set_operator(cairo.OPERATOR_OVER)


def _s_disco(cr, rgb, nivel):
    _caja(cr, 2.2, 5.4, 15.6, 9.2, 2.4)
    cr.fill()
    _limpio(cr, "M5.4 11.6H10.6", 1.5)
    cr.set_operator(cairo.OPERATOR_CLEAR)
    _punto(cr, 14.2, 11.6, 1.1)
    cr.set_operator(cairo.OPERATOR_OVER)


def _s_mundo(cr, rgb, nivel):
    cr.set_line_width(1.6)
    for w in (1.0, .44):
        cr.save()
        cr.new_path()
        cr.translate(10, 10)
        cr.scale(w, 1)
        cr.arc(0, 0, 7.4, 0, 2 * math.pi)
        cr.restore()
        cr.stroke()
    _trazo(cr, "M2.8 10H17.2", 1.6)


def _s_igual(cr, rgb, nivel):
    _trazo(cr, "M4.6 7.3H15.4M4.6 12.7H15.4", 2.2)


def _s_video(cr, rgb, nivel):
    _caja(cr, 1.7, 4.8, 11.4, 10.4, 2.6)
    cr.fill()
    _lleno(cr, "M14.2 8.9L17.4 6.6C17.9 6.3 18.4 6.6 18.4 7.1V12.9C18.4 13.4 17.9 13.7 17.4 13.4L14.2 11.1Z")


def _s_x(cr, rgb, nivel):
    _trazo(cr, "M5.4 5.4L14.6 14.6M14.6 5.4L5.4 14.6", 2.2)


def _s_check(cr, rgb, nivel):
    _trazo(cr, "M4.2 10.6L8.3 14.7L16 5.7", 2.2)


def _s_der(cr, rgb, nivel):
    _trazo(cr, "M7.4 4.4L13 10L7.4 15.6", 2.1)


def _s_izq(cr, rgb, nivel):
    _trazo(cr, "M12.6 4.4L7 10L12.6 15.6", 2.1)


def _s_abajo(cr, rgb, nivel):
    _trazo(cr, "M4.4 7.4L10 13L15.6 7.4", 2.1)


def _s_arriba(cr, rgb, nivel):
    _trazo(cr, "M4.4 12.6L10 7L15.6 12.6", 2.1)


def _s_gota(cr, rgb, nivel):
    _lleno(cr, "M10 1.8C10 1.8 3.6 8.4 3.6 12.1A6.4 6.4 0 0 0 16.4 12.1C16.4 8.4 10 1.8 10 1.8Z")
    _limpio(cr, "M7 12.4A3.2 3.2 0 0 0 10 15.4", 1.5)


SIMBOLOS = {"gota": _s_gota, "sol": _s_sol, "mic": _s_mic, "bt": _s_bt, "hoja": _s_hoja, "rayo": _s_rayo, "medidor": _s_medidor,
            "laptop": _s_laptop, "pantalla": _s_pantalla, "clase": _s_clase, "candado": _s_candado, "salir": _s_salir,
            "reiniciar": _s_reiniciar, "engranaje": _s_engranaje, "personas": _s_personas, "ventana": _s_ventana,
            "sobre": _s_sobre, "calendario": _s_calendario, "terminal": _s_terminal, "descarga": _s_descarga,
            "nota": _s_nota, "documento": _s_documento, "alerta": _s_alerta, "disco": _s_disco, "mundo": _s_mundo,
            "igual": _s_igual, "video": _s_video, "x": _s_x, "check": _s_check, "der": _s_der, "izq": _s_izq,
            "abajo": _s_abajo, "arriba": _s_arriba}


# ------------------------------------------------------------------ el tiempo, a color como en el widget de Apple (tonos suaves)
SOL, NUBE, GOTA, NOCHE = (1.0, .82, .42), (.95, .95, .96), (.52, .78, .97), (.80, .78, .93)
_NUBE = "M5.6 15.4H14.2A3.6 3.6 0 0 0 14.6 8.2A5 5 0 0 0 5 8.9A3.3 3.3 0 0 0 5.6 15.4Z"


def _nube(cr, dy=0.0, esc=1.0, col=NUBE, aire=0.0):
    """La nube; con `aire` primero cala un borde alrededor (la separa del sol o la luna de atrás)."""
    cr.save()
    cr.translate(10, 10 + dy)
    cr.scale(esc, esc)
    cr.translate(-10, -10)
    if aire:
        cr.set_operator(cairo.OPERATOR_CLEAR)
        cr.new_path()
        trazar_path(cr, _NUBE)
        cr.set_line_width(2 * aire)
        cr.stroke_preserve()
        cr.fill()
        cr.set_operator(cairo.OPERATOR_OVER)
    cr.set_source_rgb(*col)
    _lleno(cr, _NUBE)
    cr.restore()


def _c_sol(cr, x=10.0, y=10.0, k=1.0):
    cr.set_source_rgb(*SOL)
    _punto(cr, x, y, 4.1 * k)
    cr.set_line_width(1.7 * k)
    for i in range(8):
        a = i * math.pi / 4
        cr.new_path()
        cr.move_to(x + 6.4 * k * math.cos(a), y + 6.4 * k * math.sin(a))
        cr.line_to(x + 8.2 * k * math.cos(a), y + 8.2 * k * math.sin(a))
        cr.stroke()


def _c_luna(cr, dx=0.0, dy=0.0, k=1.0):
    cr.save()
    cr.translate(10 + dx, 10 + dy)
    cr.scale(k, k)
    cr.translate(-10.6, -10.6)
    cr.set_source_rgb(*NOCHE)
    _lleno(cr, _LUNA)
    cr.restore()


def _c_gotas(cr, n=3):
    cr.set_source_rgb(*GOTA)
    for i in range(n):
        x = 6.6 + i * 3.6
        _trazo(cr, f"M{x} 14.8L{x - 1.1} 17.6", 1.6)


def tiempo_de(cond, noche=False):
    """Nombre del dibujo del clima para una condición en español ("Parcialmente nublado", "Lluvia débil"…)."""
    c = (cond or "").lower()
    for claves, nombre in ((("torment", "eléctric"), "tormenta"), (("nieve", "neva", "granizo", "helad"), "nieve"),
                           (("sin lluvia",), "nubeLuna" if noche else "nubeSol"),
                           (("lluvia", "llov", "chaparr", "chubasc"), "lluvia"), (("niebla", "bruma", "neblina"), "niebla"),
                           (("parcial", "mayormente", "algo de", "poco nublado"), "nubeLuna" if noche else "nubeSol"),
                           (("nublado", "cubierto", "nubes"), "nube"), (("despejado", "sol", "claro"), "luna" if noche else "sol")):
        if any(k in c for k in claves):
            return nombre
    return "nubeLuna" if noche else "nubeSol"


def tiempo(cr, nombre, x, y, tam):
    """Dibujo a color del clima (sol, luna, nube, nubeSol, nubeLuna, lluvia, tormenta, nieve, niebla) en una caja de `tam`."""
    cr.save()
    cr.translate(x, y)
    cr.scale(tam / 20.0, tam / 20.0)
    cr.new_path()
    cr.rectangle(-1, -1, 22, 22)
    cr.clip()
    cr.push_group()
    cr.set_line_cap(1)
    cr.set_line_join(1)
    if nombre == "sol":
        _c_sol(cr)
    elif nombre == "luna":
        _c_luna(cr)
    elif nombre == "nubeSol":
        _c_sol(cr, 13.4, 6.7, .68)
        _nube(cr, 1.6, .86, aire=1.3)
    elif nombre == "nubeLuna":
        _c_luna(cr, 3.6, -3.4, .72)
        _nube(cr, 1.6, .86, aire=1.3)
    elif nombre in ("lluvia", "tormenta", "nieve"):
        _nube(cr, -2.8, .88)
        if nombre == "lluvia":
            _c_gotas(cr)
        elif nombre == "nieve":
            cr.set_source_rgb(1, 1, 1)
            for x_, y_ in ((6.4, 15.4), (10, 17.2), (13.6, 15.4)):
                _punto(cr, x_, y_, 1.05)
        else:
            cr.set_source_rgb(*SOL)
            _lleno(cr, "M10.9 12.4L7.4 16.4H9.8L8.8 19.4L12.8 15.2H10.3L11.6 12.4Z")
    elif nombre == "niebla":
        _nube(cr, -3.2, .84)
        cr.set_source_rgba(*NUBE, .6)
        _trazo(cr, "M4.4 14.6H15.6M6.2 17.4H13.8", 1.5)
    else:
        _nube(cr)
    cr.pop_group_to_source()
    cr.paint()
    cr.restore()
