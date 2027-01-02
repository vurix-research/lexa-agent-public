"""Dibujo del panel Juegos (Memoria, Trivia y Cálculo) con Cairo y el motor de la barra. La lógica pura vive en juegos.py.
Se separó de escenas_voz.py para que el panel de juegos crezca sin tocar el resto de las escenas; escenas_voz
lo reexporta (`escenas_voz.juego`, `escenas_voz.juego_reiniciar`), así que nada de afuera cambia."""
import math

from . import anim, caratula, colores as C, figuras, iconos, juegos as JG, medidas as M, widgets as W
from .menus import base

Si = M.Si
T12, T14, T16, T20, T28 = Si(12), Si(14), Si(16), Si(20), Si(28)      # 17, 20, 23, 28, 40
LAV, TXT = C.LAV, C.TEXTO_C

JUEGO_H = Si(312)          # todos los juegos miden lo mismo: al cambiar de juego el panel no salta
JUEGO_SUB = {"memoria": "Encontrá los pares en pocas jugadas",
             "trivia": "Cinco preguntas por ronda", "calculo": "Sin reloj: mantené la racha"}
CHIP_H = Si(26)
# nombres cortos para que las nueve categorías entren en una fila
_CORTOS = {"M": "Mate", "G": "Geografía", "C": "Ciencia", "H": "Historia", "A": "Arte", "T": "Tecno", "N": "Negocios", "D": "Deporte"}

iconos.ICON.update({      # caja 20×20, trazo como los demás
    "jgTodas": [("rect", 3, 3, 6, 6, 1.5), ("rect", 11, 3, 6, 6, 1.5), ("rect", 3, 11, 6, 6, 1.5), ("rect", 11, 11, 6, 6, 1.5)],
    "jgTec": [("rect", 5, 5, 10, 10, 2), ("path", "M8 2.5V5M12 2.5V5M8 15v2.5M12 15v2.5M2.5 8H5M2.5 12H5M15 8h2.5M15 12h2.5")],
    "jgNegocio": [("path", "M3 17h14M5.5 17v-5M10 17V8.5M14.5 17v-7M4 8l5-4.5 3 2.5 4.5-3.5")],
    "jgCopa": [("path", "M6 3h8v5a4 4 0 0 1-8 0zM6 5H3.5c0 2.5 1 4 2.8 4.2M14 5h2.5c0 2.5-1 4-2.8 4.2M10 12v4M7 17h6")],
    "jgLlama": [("path", "M10 2.5c.5 3.5 5 5 5 9.3a5 5 0 0 1-10 0c0-2.2 1.2-3.6 2.4-4.4.1 1.4.7 2.300 1.700 2.6C8.6 7.4 8.800 4.600 10 2.500z")],
})


def _carta(cr, x, y, cel, figura, k, hecha, hover, pop=1.0, entra=1.0, mal=0.0):
    """Carta de Memoria. mal: 0..1, las dos que no coinciden se ponen en negro antes de taparse. k = 0 boca abajo, 1 boca arriba; en el medio se angosta (gira). pop: 0..1 desde que se hizo el par."""
    sx = max(.02, abs(math.cos(math.pi * k)))
    frente = k > .5
    z = (1 + .09 * math.sin(math.pi * pop)) * (.86 + .14 * entra)
    cxm, cym = x + cel / 2, y + cel / 2
    cr.save()
    cr.translate(cxm, cym)
    cr.scale(sx * z, z)
    cr.translate(-cxm, -cym)
    r_ = Si(12)
    if frente:
        W.rect_redondo(cr, x, y, cel, cel, r_, C.con_alfa(figuras.COLOR.get(figura, TXT), (.10 if hecha else .20) * (1 - mal)))
        W.filete_in(cr, x, y, cel, cel, r_, .07 * (1 - mal))
        if mal > .01:
            W.rect_redondo(cr, x, y, cel, cel, r_, (0, 0, 0, mal))
            W.filete_in(cr, x, y, cel, cel, r_, .22 * mal)
        t = cel * .76                   # el PNG ya trae su aire: la figura ocupa dos tercios de la carta
        figuras.dibujar(cr, figura, x + (cel - t) / 2, y + (cel - t) / 2, t, .8 if hecha and pop >= 1 else 1.0 - .6 * mal)
    else:
        W.rect_redondo(cr, x, y, cel, cel, r_, C.con_alfa(TXT, .09 * entra))
        h = anim.nivel(("carta-h", round(x), round(y)), hover)
        W.rect_redondo(cr, x, y, cel, cel, r_, C.con_alfa(TXT, .08 * h))
        W.filete_in(cr, x, y, cel, cel, r_, .07 * entra)
        t = cel * .46
        figuras.dibujar(cr, figuras.NUDO, cxm - t / 2, cym - t / 2, t, (.5 + .4 * h) * entra)
    cr.restore()


def _raya(cr, x, y, w):
    """Filete horizontal de 1 px apoyado en un píxel entero: el tablero va achicado y, sin esto, unas rayas salen más tenues
    que otras."""
    x0, y0 = cr.user_to_device(x, y)
    x1, _ = cr.user_to_device(x + w, y)
    cr.save()
    cr.identity_matrix()
    cr.set_source_rgba(*C.FILETE)
    cr.rectangle(round(x0), round(y0), round(x1) - round(x0), 1)
    cr.fill()
    cr.restore()


def _lado_juego(L, cr, x, w, y0, dice, filas, boton, pares):
    """Columna derecha: nivel, mensaje, datos de la partida y el botón abajo. Devuelve su dibujo y deja sus zonas."""
    lh, hf, hn, m = int(T16 * 1.4), Si(30), Si(32), Si(3)
    bw = min(w, W.medir(cr, boton, T14, 600)[0] + 2 * Si(16))
    on = (w - 2 * m) / len(JG.NIVELES)
    for i, n in enumerate(JG.NIVELES):
        L.zona("n:%d" % n, "btn", (x + m + i * on, y0, on, hn), foco=False)
    L.zona("otra", "btn", (x, y0 + JUEGO_H - W.BTN_H, bw, W.BTN_H), foco=False)

    def fn(cr, ui, y, prim=False):
        hov = next((i for i, n in enumerate(JG.NIVELES) if ui.get("hover") == "n:%d" % n), None)
        W.segmentado(cr, x, y, w, hn, [str(n) for n in JG.NIVELES], JG.NIVELES.index(pares) if pares in JG.NIVELES else 0, hover=hov)
        W.texto(cr, dice, x, y + hn + Si(12), T16, TXT, 500, w, False, 2, lh)
        yy = y + JUEGO_H - W.BTN_H - Si(16) - hf * len(filas)
        for et, val, col in filas:
            _raya(cr, x, yy, w)
            W.texto(cr, et, x, yy + (hf - W.medir(cr, et, T14, 400)[1]) / 2, T14, C.C2, 400, w)
            W.texto_der(cr, val, x + w, yy + (hf - W.medir(cr, val, T14, 600)[1]) / 2, T14, col, 600)
            yy += hf
        W.btn(cr, x, y + JUEGO_H - W.BTN_H, bw, W.BTN_H, boton, prim, ui.get("hover") == "otra")
    return fn


def _fila_record(datos):
    r = datos.get("record")
    return ("Récord nuevo" if datos.get("nuevo_record") else "Récord", str(r) if r else "Todavía no hay", LAV if datos.get("nuevo_record") else TXT)


def juego(datos, cr=None):
    """La pestaña Juegos. El tablero se arma en sus medidas de siempre (M.PW) y entra achicado en el panel compacto; la
    cabecera y el pie van a tamaño natural, iguales a los de las demás pestañas."""
    modo = str(datos.get("modo_juego") or "")
    if modo not in JUEGO_SUB:
        datos = JG.nuevo(JG.MODOS[0][0])
        modo = datos["modo_juego"]
    T = base.Layout("juego", M.PW, cr)
    T.y = 0
    _selector(T, datos, modo)
    {"memoria": _juego_memoria, "trivia": _juego_trivia, "calculo": _juego_calculo}[modo](T, datos)
    L = base.Layout("juego", M.PW_P, cr, compacto=True)
    _cabecera_p(L, "Juegos", JUEGO_SUB[modo], M.Sp(9))
    L.sumar(T, M.Sp(10))
    _con_tira(L, datos, "juegos")
    return L.fin()


def _selector(L, datos, modo):
    """Fila de arriba: el selector de juego y, a la derecha, el progreso común (días seguidos, nivel y XP)."""
    cr, h, m = L.cr, Si(32), Si(3)
    ids, etiquetas = [i for i, _ in JG.MODOS], [n for _, n in JG.MODOS]
    ow = max(W.medir(cr, e, Si(13), 500)[0] for e in etiquetas) + 2 * Si(16)
    w = ow * len(ids) + 2 * m
    pr = datos.get("progreso") or JG.progreso()

    def fn(cr, mm, ui, y):
        hov = next((i for i, k in enumerate(ids) if ui.get("hover") == "g:" + k), None)
        W.segmentado(cr, L.xi, y, w, h, etiquetas, ids.index(modo), hover=hov)
        nv, xr = "Nv %d" % pr["nivel"], L.xi + L.wi
        bw = max(W.medir(cr, nv, T14, 600, mono=True)[0], Si(40))
        th = W.medir(cr, nv, T14, 600)[1]
        W.texto_der(cr, nv, xr, y + (h - th) / 2 - Si(3), T14, TXT, 600, True)
        W.rect_redondo(cr, xr - bw, y + h - Si(5), bw, Si(3), Si(1.5), C.con_alfa(TXT, .12))
        f = max(0.0, min(1.0, float(pr.get("frac") or 0)))
        if f > 0:
            W.rect_redondo(cr, xr - bw, y + h - Si(5), max(Si(3), bw * f), Si(3), Si(1.5), LAV)
        n = pr["dias"]
        t = "%d día%s" % (n, "" if n == 1 else "s")
        tw = W.medir(cr, t, T14, 500, mono=True)[0]
        x = xr - bw - Si(18) - tw
        W.texto(cr, t, x, y + (h - th) / 2, T14, TXT if n else C.C3, 500, tw + Si(6), True)
        iconos.dibujar(cr, "jgLlama", x - Si(23), y + (h - Si(18)) / 2, Si(18), C.AMBAR if n else C.con_alfa(TXT, .35))
    y = L.bloque(h, fn)
    for i, k in enumerate(ids):
        L.zona("g:" + k, "btn", (L.xi + m + i * ow, y, ow, h), foco=False)


def _ajustar(cr, s, ancho, tamaños, peso):
    """El primer tamaño (px, líneas) en el que `s` entra entero; si ninguno, el último."""
    for px, lineas in tamaños:
        if lineas == 1:
            if W.medir(cr, s, px, peso)[0] <= ancho:
                return px, 1
        else:      # alto de Pango sin recortar contra el de `lineas` renglones
            lh = int(px * 1.25)
            if W.medir(cr, s, px, peso)[0] <= ancho * lineas * .9:
                return px, lineas
    return tamaños[-1]


def _partir(cr, s, px):
    """Dos renglones parejos, sin cortar adentro de un paréntesis si se puede."""
    cortes = [i for i, c in enumerate(s) if c == " "]
    libres = [i for i in cortes if s[:i].count("(") == s[:i].count(")")]
    ancho = lambda i: max(W.medir(cr, s[:i], px, 600)[0], W.medir(cr, s[i + 1:], px, 600)[0])
    if not cortes:
        return [s]
    i = min(libres or cortes, key=ancho)
    return [s[:i], s[i + 1:]]


def _chips(L, cr, y0, chips):
    """Fila de chips (zona, icono o None, etiqueta, elegido). Se aprietan hasta entrar. Devuelve su dibujo."""
    gap = Si(4)
    for px, pad, con_ic in ((T12, Si(10), True), (T12, Si(7), True), (T12, Si(5), True), (Si(11), Si(4), True), (Si(11), Si(5), False)):
        anchos = []
        for _, ic, t, sel in chips:
            icono = ic if con_ic or sel else None
            anchos.append(W.medir(cr, t, px, 500)[0] + 2 * pad + (Si(19) if icono else 0))
        total = sum(anchos) + gap * (len(chips) - 1)
        if total <= L.wi:
            break
    xs, x = [], L.xi
    for (id_, *_), bw in zip(chips, anchos):
        xs.append(x)
        L.zona(id_, "btn", (x, y0, bw, CHIP_H), foco=False)
        x += bw + gap

    def fn(cr, y, ui):
        for (id_, ic, t, sel), x, bw in zip(chips, xs, anchos):
            icono = ic if con_ic or sel else None
            W.rect_redondo(cr, x, y, bw, CHIP_H, CHIP_H / 2, C.con_alfa(LAV, .24) if sel else C.con_alfa(TXT, .06))
            W.hover_suave(cr, x, y, bw, CHIP_H, CHIP_H / 2, ui.get("hover") == id_ and not sel)
            col, xt = TXT if sel else C.C2, x + pad
            if icono:
                iconos.dibujar(cr, icono, xt, y + (CHIP_H - Si(14)) / 2, Si(14), LAV if sel else col)
                xt += Si(19)
            W.texto(cr, t, xt, y + (CHIP_H - W.medir(cr, t, px, 500)[1]) / 2, px, col, 500, bw)
    return fn


def _juego_memoria(L, datos):
    cr, gap = L.cr, Si(8)
    cartas, vistas, hechas = (list(datos.get(k) or []) for k in ("cartas", "vistas", "hechas"))
    figs = list(datos.get("figs") or JG.FIGURAS)
    pares = JG.memoria_pares(datos)
    cols = max(4, math.ceil(len(cartas) / 4))         # siempre 4 filas: 4, 5 o 6 columnas
    cel = min((JUEGO_H - 3 * gap) / 4, (L.wi - Si(28) - Si(156) - (cols - 1) * gap) / cols)
    ancho, arr = cols * cel + (cols - 1) * gap, (JUEGO_H - 4 * cel - 3 * gap) / 2
    mano = "".join(cartas) + figs[0]                  # identifica el reparto: al empezar otra partida ninguna carta se da vuelta a la vista
    y0, xr = L.y, L.xi + ancho + Si(28)
    pos = [(L.xi + (i % cols) * (cel + gap), arr + (i // cols) * (cel + gap)) for i in range(len(cartas))]
    for i, (x, dy) in enumerate(pos):
        if i not in hechas and i not in vistas:
            L.zona("m:%d" % i, "btn", (x, y0 + dy, cel, cel), foco=False)
    fin, errada = JG.terminado(datos), len(vistas) == 2
    lado = _lado_juego(L, cr, xr, L.xi + L.wi - xr, y0, str(datos.get("dice") or ""),
                       [("Pares", "%d de %d" % (len(hechas) // 2, len(cartas) // 2), TXT),
                        ("Jugadas", str(datos.get("jugadas", 0)), TXT), _fila_record(datos)],
                       "Otra partida" if fin else "Empezar de nuevo", pares)

    def fn(cr, m, ui, y):
        for i, (x, dy) in enumerate(pos):
            k = anim.nivel(("carta", mano, i), i in vistas or i in hechas, .26, .24)
            pop = anim.cambio(("par", i), (mano, i in hechas), .42) if i in hechas else 1.0
            if i not in hechas:
                anim.cambio(("par", i), (mano, False), 0.01)
            entra = anim.cambio(("reparto", i), mano, .16 + .025 * i)
            _carta(cr, x, y + dy, cel, figs[JG.SIMBOLOS.index(cartas[i])], k, i in hechas, ui.get("hover") == "m:%d" % i, pop, entra,
                   anim.nivel(("carta-mal", mano, i), errada and i in vistas, .3, .01) if i not in hechas else 0.0)
        lado(cr, ui, y, fin)
    L.bloque(JUEGO_H, fn)


def _anillo(cr, cx, cy, r, f, ancho, col):
    """Anillo de avance: pista tenue y arco redondeado hasta f (0..1), desde arriba."""
    cr.save()
    cr.set_line_width(ancho)
    cr.set_line_cap(1)
    cr.new_path()
    cr.arc(cx, cy, r, 0, 2 * math.pi)
    cr.set_source_rgba(*C.con_alfa(TXT, .10))
    cr.stroke()
    if f > .003:
        cr.arc(cx, cy, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * min(1.0, f))
        cr.set_source_rgba(*col)
        cr.stroke()
    cr.restore()


def _cierre_ronda(cr, L, y, alto, k, f, centro, titulo, lineas):
    """Fin de ronda: anillo que se llena con el puntaje adentro y, al lado, el título y los datos (texto, color)."""
    r = Si(64)
    cxa, cya = L.xi + r + Si(22), y + alto / 2
    _anillo(cr, cxa, cya, r, f * k, Si(9), LAV)
    tw, th = W.medir(cr, centro, Si(34), 600)
    W.texto(cr, centro, cxa - tw / 2, cya - th / 2, Si(34), TXT, 600, 2 * r)
    xt, lh = cxa + r + Si(40), Si(24)
    yt = cya - (Si(38) + lh * len(lineas)) / 2
    W.texto(cr, titulo, xt, yt, Si(24), TXT, 600, L.xi + L.wi - xt)
    for i, (s, col) in enumerate(lineas):
        W.texto(cr, s, xt, yt + Si(40) + i * lh, T16, col, 400, L.xi + L.wi - xt)


def _entra(cr, k, dx, fn):
    """Dibuja fn corriéndose dx px hacia su lugar mientras aparece (k 0..1)."""
    if k >= 1:
        return fn()
    cr.save()
    cr.translate(dx * (1 - k), 0)
    cr.push_group()
    fn()
    cr.pop_group_to_source()
    cr.paint_with_alpha(k)
    cr.restore()


def _boton_ronda(L, cr, y0, id_, t):
    """Botón principal abajo a la derecha, con su zona. Devuelve su dibujo."""
    bw = W.medir(cr, t, T14, 600)[0] + 2 * Si(16)
    x, dy = L.xi + L.wi - bw, JUEGO_H - W.BTN_H
    L.zona(id_, "btn", (x, y0 + dy, bw, W.BTN_H), foco=False)
    return lambda cr, y, ui: W.btn(cr, x, y + dy, bw, W.BTN_H, t, True, ui.get("hover") == id_)


def _texto_pie(cr, L, y, s, col=None, icono=None, peso=400, ancho=None):
    yb, d = y + JUEGO_H - W.BTN_H, Si(18)
    x = L.xi
    if icono:
        iconos.dibujar(cr, icono, x, yb + (W.BTN_H - d) / 2, d, col or C.C2)
        x += d + Si(8)
    W.texto(cr, s, x, yb + (W.BTN_H - W.medir(cr, "Ag", T14, peso)[1]) / 2, T14, col or C.C2, peso, ancho or L.wi * .66)


def _num_tecla(cr, i, xd, cy):
    """El número de la tecla que elige esa opción, tenue, con el borde derecho en xd."""
    s = str(i + 1)
    W.texto_der(cr, s, xd, cy - W.medir(cr, s, T12, 500, mono=True)[1] / 2, T12, C.con_alfa(TXT, .52), 500, True)


def _opcion(cr, x, y, w, h, bien, mal, contestada, hover, clave):
    """Fondo de una opción de Trivia o Cálculo: verde suave la correcta, rosa la que erraste, tenues las demás."""
    v = anim.nivel(("op", clave), contestada, .22, .01)
    if bien or mal:
        col = C.OK if bien else C.PELIGRO
        W.rect_redondo(cr, x, y, w, h, Si(12), C.con_alfa(col, .07 + .13 * v))
        cr.save()                       # la franja de color sigue la esquina redonda de la tarjeta
        cr.new_path()
        caratula._camino(cr, x, y, w, h, Si(12))
        cr.clip()
        cr.set_source_rgba(*C.con_alfa(col, v))
        cr.rectangle(x, y, Si(4), h)
        cr.fill()
        cr.restore()
    else:
        W.rect_redondo(cr, x, y, w, h, Si(12), C.con_alfa(TXT, .07 - .035 * v))
    W.hover_suave(cr, x, y, w, h, Si(12), hover and not contestada)
    return v


def _opciones(cr, L, ui, y, pos_op, ow, oh, ops, ids, resp, ok, fuera=(), clave="t"):
    """La grilla 2×2 de respuestas."""
    d = Si(18)
    for i, (x, dy) in enumerate(pos_op):
        bien, mal = resp is not None and i == ok, resp is not None and i == resp and i != ok
        ido = i in fuera
        v = _opcion(cr, x, y + dy, ow, oh, bien, mal, resp is not None or ido, ui.get("hover") == ids[i], (clave, i))
        ct = TXT if bien or mal or resp is None else C.con_alfa(TXT, 1 - .55 * v)
        if ido:
            ct = C.con_alfa(TXT, .22)
        px, _n = _ajustar(cr, ops[i], ow - Si(52), ((T16, 1), (T14, 1), (T12, 1)), 500)
        W.texto(cr, ops[i], x + Si(16), y + dy + (oh - W.medir(cr, ops[i], px, 500)[1]) / 2, px, ct, 500, ow - Si(48))
        if resp is None and not ido:
            _num_tecla(cr, i, x + ow - Si(14), y + dy + oh / 2)
        if bien or mal:      # además del color, un signo: se entiende sin distinguir los tonos
            iconos.dibujar(cr, "check" if bien else "x", x + ow - Si(12) - d, y + dy + (oh - d) / 2, d, C.con_alfa(C.OK if bien else C.PELIGRO, v))


def _grilla(L, y0, yo, ancho, oh, n, ids, libre):
    """Posiciones (x, dy) de la grilla 2×2 y sus zonas (solo las de `libre`)."""
    gap = Si(7)
    ow = (ancho - gap) / 2
    pos = [(L.xi + (i % 2) * (ow + gap), yo + (i // 2) * (oh + gap)) for i in range(n)]
    for i, (x, dy) in enumerate(pos):
        if i in libre:
            L.zona(ids[i], "btn", (x, y0 + dy, ow, oh), foco=False)
    return pos, ow


def _juego_trivia(L, datos):
    cr, y0 = L.cr, L.y
    fin, resp = bool(datos.get("fin")), datos.get("resp")
    n, pos, pts = len(datos.get("ids") or [1]), int(datos.get("pos") or 0), int(datos.get("puntos") or 0)
    hist, rec, racha = list(datos.get("hist") or []), datos.get("record"), int(datos.get("racha") or 0)
    cat_sel, fuera = datos.get("cat") or "", list(datos.get("fuera") or [])
    q, ops, ok = ("", [], -1) if fin else JG.trivia_vista(datos)
    cat, ic = ("", "") if fin else JG.trivia_categoria(datos)
    rep = not fin and JG.trivia_es_repaso(datos)
    dato = "" if fin or resp is None else JG.trivia_dato(datos)
    chips = _chips(L, cr, y0, [("j:cat:todas", "jgTodas", "Todas", not cat_sel)] +
                   [("j:cat:" + k, v[1], _CORTOS.get(k, v[0]), cat_sel == k) for k, v in JG.CATEGORIAS.items()])
    oh, yo = Si(42), Si(134)
    ids = ["t:%d" % i for i in range(len(ops))]
    pos_op, ow = _grilla(L, y0, yo, L.wi, oh, len(ops), ids, [i for i in range(len(ops)) if resp is None and i not in fuera])
    boton = comodin = None
    bx, byy = L.xi + L.wi, JUEGO_H - W.BTN_H
    if fin:
        boton = _boton_ronda(L, cr, y0, "sig", "Otra ronda")
    elif resp is not None:
        if not datos.get("sigue_en"):                     # sin dato, un acierto pasa solo
            boton = _boton_ronda(L, cr, y0, "sig", "Ver resultado" if pos + 1 >= n else "Siguiente")
    elif datos.get("comodin"):
        cw = W.medir(cr, "50:50", T14, 600)[0] + Si(52)
        comodin = (bx - cw, cw)
        L.zona("j:50", "btn", (bx - cw, y0 + byy, cw, W.BTN_H), foco=False)

    def pregunta(cr, ui, y):
        d = Si(16)
        iconos.dibujar(cr, ic, L.xi, y + Si(50), d, LAV)
        t = cat + (" · Repaso" if rep else "")
        W.texto(cr, t, L.xi + d + Si(8), y + Si(50) + (d - W.medir(cr, t, T14, 500)[1]) / 2, T14, LAV, 500, L.wi)
        px, nl = _ajustar(cr, q, L.wi, ((Si(21), 1), (Si(21), 2), (Si(18), 2)), 600)
        W.texto(cr, q, L.xi, y + Si(72), px, TXT, 600, L.wi, False, 2, int(px * 1.3))
        _opciones(cr, L, ui, y, pos_op, ow, oh, ops, ids, resp, ok, fuera)
        if dato:
            yd = y + yo + 2 * oh + Si(7) + Si(10)
            iconos.dibujar(cr, "chispa", L.xi, yd + Si(1), Si(16), LAV)
            W.texto(cr, dato, L.xi + Si(24), yd, T14, C.C2, 400, L.wi - Si(24), False, 2, int(T14 * 1.35))

    def fn(cr, m, ui, y):
        chips(cr, y, ui)
        k = anim.cambio("trivia", "fin" if fin else (datos["ids"][0], pos), .55 if fin else .3)
        w, hueco = Si(24), Si(4)        # avance de la ronda: un tramo por pregunta, a la derecha del renglón de la categoría
        x0 = L.xi + L.wi - (n * w + (n - 1) * hueco)      # (pegado a los chips parecía el subrayado de una pestaña)
        for i in range(n):
            c = (C.OK if hist[i] else C.PELIGRO) if i < len(hist) else C.con_alfa(TXT, .34 if i == pos else .12)
            W.rect_redondo(cr, x0 + i * (w + hueco), y + Si(56), w, Si(4), Si(2), c)
        if fin:
            tit = "Ronda perfecta" if pts == n else "Muy bien" if pts >= n - 1 else "Buena ronda" if pts * 2 >= n else "La próxima sale mejor"
            floja = JG.categoria_floja(datos)
            lineas = [("%d de %d correctas" % (pts, n), C.C2), ("+%d XP" % int(datos.get("xp") or 0), LAV),
                      ("Para repasar: %s" % JG.CATEGORIAS[floja][0] if floja else "Sin errores para repasar", C.C2)]
            if datos.get("nuevo_record") or rec:
                lineas.append(("Récord nuevo" if datos.get("nuevo_record") else "Récord: %d" % rec, C.C3))
            _cierre_ronda(cr, L, y + Si(46), byy - Si(54), k, pts / n, "%d/%d" % (pts, n), tit, lineas)
        else:
            _entra(cr, k, Si(18), lambda: pregunta(cr, ui, y))
            if resp is None:
                _texto_pie(cr, L, y, "Pregunta %d de %d" % (pos + 1, n) + (" · Racha de %d" % racha if racha > 1 else ""), C.C3)
                if comodin:
                    x, cw = comodin
                    W.btn(cr, x, y + byy, cw, W.BTN_H, "", False, ui.get("hover") == "j:50")
                    W.texto(cr, "50:50", x + Si(14), y + byy + (W.BTN_H - W.medir(cr, "50:50", T14, 600)[1]) / 2, T14, TXT, 600, cw)
                    _num_tecla(cr, 4, x + cw - Si(12), y + byy + W.BTN_H / 2)
                else:
                    W.texto_der(cr, "50:50 usado", bx, y + byy + (W.BTN_H - W.medir(cr, "Ag", T12, 400)[1]) / 2, T12, C.con_alfa(TXT, .5), 400)
            else:
                bien = resp == ok
                _texto_pie(cr, L, y, str(datos.get("dice") or "") + ("" if bien else " Vuelve en %d días." % JG.DIAS_REPASO[0]),
                           C.OK if bien else C.PELIGRO, "check" if bien else "x", 500)
        if boton:
            boton(cr, y, ui)
    L.bloque(JUEGO_H, fn)


def _estadisticas(cr, x, y, w, datos, racha, rec):
    """Columna derecha de Cálculo: precisión del modo, rachas, nivel y las últimas 12 respuestas."""
    hist = list((datos.get("est") or {}).get("hist") or [])
    W.sec_et(cr, x, y, w, "PRECISIÓN")
    s = "%d %%" % round(100 * sum(hist) / len(hist)) if hist else "—"
    W.texto(cr, s, x, y + Si(16), Si(28), TXT, 600, w, True)
    if hist:                           # misma línea base que el número grande (la base cae al 80 % del alto de la letra)
        hb, hs = W.medir(cr, "0", Si(28), 600, mono=True)[1], W.medir(cr, "0", T12, 400)[1]
        W.texto_der(cr, "de %d" % len(hist), x + w, y + Si(16) + (hb - hs) * .8, T12, C.C3, 400)
    nivel = int((datos.get("est") or {}).get("nivel") or 1)
    for i, (et, val, col) in enumerate((("Racha", str(racha), TXT),
                                        ("Récord nuevo" if datos.get("nuevo_record") else "Mejor racha", str(rec) if rec else "—",
                                         LAV if datos.get("nuevo_record") else TXT), ("Nivel", None, TXT))):
        yy = y + Si(60) + i * Si(24)
        _raya(cr, x, yy, w)
        W.texto(cr, et, x, yy + Si(4), T14, C.C2, 400, w)
        if val is not None:
            W.texto_der(cr, val, x + w, yy + Si(4), T14, col, 600, True)
        else:
            for j in range(JG.NIVEL_MAX):
                W.circulo(cr, x + w - Si(4) - (JG.NIVEL_MAX - 1 - j) * Si(12), yy + Si(12), Si(3.5), LAV if j < nivel else C.con_alfa(TXT, .14))
    W.sec_et(cr, x, y + Si(138), w, "ÚLTIMAS 12")
    ult = hist[-12:]
    bw = (w - 11 * Si(3)) / 12
    base_y = y + Si(186)
    for i in range(12):
        xb = x + i * (bw + Si(3))
        if i < len(ult):
            h = Si(28) if ult[i] else Si(15)          # la altura también lo dice, no solo el color
            W.rect_redondo(cr, xb, base_y - h, bw, h, Si(2), C.OK if ult[i] else C.PELIGRO)
        else:
            W.rect_redondo(cr, xb, base_y - Si(3), bw, Si(3), Si(1.5), C.con_alfa(TXT, .12))


def _juego_calculo(L, datos):
    """Chips de modo; a la izquierda la pregunta y sus opciones, a la derecha las estadísticas; al errar, cómo se resuelve."""
    cr, y0 = L.cr, L.y
    resp, bien = datos.get("resp"), datos.get("bien")
    expr, ops, ok = str(datos.get("texto") or ""), [str(o) for o in datos.get("opciones") or []], datos.get("ok", -1)
    racha, rec = (int(datos.get(c) or 0) for c in ("racha", "record"))
    chips = _chips(L, cr, y0, [("j:modo:" + k, None, t, datos.get("modo") == k) for k, t in JG.MODOS_CALCULO])
    pw, sep = Si(150), Si(29)
    lw = L.wi - pw - sep
    oh, yo = Si(42), Si(134)
    ids = ["k:%d" % i for i in range(len(ops))]
    pos_op, ow = _grilla(L, y0, yo, lw, oh, len(ops), ids, range(len(ops)) if resp is None else ())
    boton = _boton_ronda(L, cr, y0, "sig", "Siguiente") if resp is not None else None

    def cuenta_(cr, y):
        px, nl = _ajustar(cr, expr, lw, ((Si(44), 1), (Si(36), 1), (Si(30), 1), (Si(26), 2), (Si(22), 2), (Si(19), 2)), 600)
        partes = [expr] if nl == 1 else _partir(cr, expr, px)
        lh = int(px * 1.3)
        alto = W.medir(cr, "Ag", px, 600)[1] + lh * (len(partes) - 1)
        for i, t in enumerate(partes):
            tw = min(lw, W.medir(cr, t, px, 600)[0])
            W.texto(cr, t, L.xi + (lw - tw) / 2, y + Si(60) + (Si(68) - alto) / 2 + i * lh, px, TXT, 600, tw + Si(6))

    def fn(cr, m, ui, y):
        chips(cr, y, ui)
        k = anim.cambio("calculo", (datos.get("modo"), datos.get("total") if resp is None else "mal", expr), .2)
        W.texto(cr, "%s · Nivel %d" % (datos.get("tema") or "", int(datos.get("nivel") or 1)), L.xi, y + Si(40), T14, LAV, 500, lw)
        _entra(cr, k, Si(20) if resp is None else 0, lambda: cuenta_(cr, y))
        _opciones(cr, L, ui, y, pos_op, ow, oh, ops, ids, resp, ok, clave="k")
        cr.set_source_rgba(*C.FILETE)
        cr.rectangle(L.xi + lw + sep / 2, y + Si(42), 1, Si(184))
        cr.fill()
        _estadisticas(cr, L.xi + lw + sep, y + Si(40), pw, datos, racha, rec)
        if resp is not None and datos.get("explica"):
            ye = y + yo + 2 * oh + Si(7) + Si(9)
            W.sec_et(cr, L.xi, ye, L.wi, "CÓMO SE RESUELVE")
            W.texto(cr, datos["explica"], L.xi, ye + Si(17), T14, TXT, 400, L.wi, False, 2, int(T14 * 1.3))
        if bien is None:
            _texto_pie(cr, L, y, str(datos.get("dice") or ""), C.C3)
        elif bien:
            _texto_pie(cr, L, y, str(datos.get("previa") or datos.get("dice") or ""), C.OK, "check", 500, L.wi - Si(30))
        else:
            _texto_pie(cr, L, y, str(datos.get("dice") or "") + " La racha vuelve a empezar.", C.PELIGRO, "x", 500)
        if boton:
            boton(cr, y, ui)
    L.bloque(JUEGO_H, fn)


def juego_reiniciar(datos, rng=None):
    """Botón 'Otra partida / Otra ronda' de cada juego (Memoria sigue en el mismo nivel)."""
    return JG.nuevo((datos or {}).get("modo_juego") or JG.MODOS[0][0], rng, JG.memoria_pares(datos))

# Al final a propósito: escenas_voz importa este módulo a mitad de camino (import circular). Lo que se trae de allá ya
# está definido para entonces: la cabecera y el pie de las pestañas, el control segmentado y el formato de cuenta regresiva.
from .escenas_voz import _cabecera_p, _con_tira, _seg, cuenta  # noqa: E402
