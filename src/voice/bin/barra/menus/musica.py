"""Música: un widget grande con la tapa, lo que suena y sus controles, sobre un fondo hecho con los colores de la tapa. En el
menú del botón de arriba es lo que esté sonando (YouTube, Netflix, Spotify); en la pestaña del panel de Lexa, siempre
Spotify, con «Escuchado hace poco» adentro de la misma tarjeta.
Fuente: MPRIS por playerctl. El estado en vivo llega de fuentes/musica.py (--follow); al abrir se hace UNA lectura
(`cargar`). Acciones: playerctl play-pause / next / previous / position / volume / shuffle / loop.
Solo se muestran los controles que el reproductor da: sin aleatorio o repetir (None), sin volumen (None), sin duración (no
se puede adelantar) o con `puede[id] == False` -> no están."""
import math
import time

import cairo

from .. import anim, caratula, colores as C, estado as E, iconos, medidas as M, tarjeta as tarjeta_, widgets as W
from ..fuentes import musica as F
from .base import Layout

Si = M.Sp                    # todo el widget sigue la perilla de tamaño del panel (M.F_PANEL): mismas proporciones, más grande
NOMBRE, ANCHO = "musica", M.MENUS["musica"][0]
CARD_H, CARD_R, AIRE = M.P_TARJETA, M.P_RADIO, M.P_AIRE      # 271, 25, 21: el reproductor
P_TAPA, R_TAPA = M.P_TAPA, Si(8.5)                           # 229, 14
COL = M.P_COL                                                # 25: de la tapa al texto
P_PP, P_BTN, H_ZONA = Si(37), Si(25.5), Si(20)               # 60, 41; alto de zona de los deslizadores: 32
T_TITULO, T_ARTISTA, T_CHICO = Si(18), Si(11.5), M.P_CHICO   # 29, 19, 15
VOL_W, VOL_IC = Si(60), Si(12.5)                             # 97, 20
VACIA_H = Si(80)                                             # 130
REC_H, REC_R, REC_N = Si(34.5), Si(5), 3                     # 56, 8: fichas como las de Spotify, con la tapa de borde a borde
REC_Y = CARD_H - AIRE + Si(11)                               # 268: «Escuchado hace poco», debajo de la tapa y en la misma tarjeta
VERDE = (.118, .843, .376)                                   # el play de Spotify
ESPERA_TAPA = 1.5            # segundos que la tarjeta anterior espera a que baje la tapa nueva
BLANCO = (1.0, 1.0, 1.0, 1.0)
PESO_TIT = 700
T2, T3 = C.con_alfa(BLANCO, .82), C.con_alfa(BLANCO, .66)    # sobre la tarjeta: segundo y tercer nivel (≥ 4,5:1)
RELOJ = [time.monotonic]     # las pruebas lo fijan para comparar cuadros
_VISTA = {"tema": None, "t": 0.0, "ult": 0.0, "n": 0, "actual": None, "previa": None}

iconos.ICON.update({
    "mus_aleatorio": [("path", "M3 6h2.5C9 6 11 14 14.5 14H17"), ("path", "M3 14h2.5c1.2 0 2.2-.9 3-2"),
                      ("path", "M11.5 8c.8-1.1 1.8-2 3-2H17"), ("path", "M15 4l2 2-2 2"), ("path", "M15 12l2 2-2 2")],
    "mus_repetir": [("path", "M4 10V9a3 3 0 0 1 3-3h9"), ("path", "M13.5 3.5L16 6l-2.5 2.5"),
                    ("path", "M16 10v1a3 3 0 0 1-3 3H4"), ("path", "M6.5 16.5L4 14l2.5-2.5")],
    "mus_repetir1": [("path", "M4 10V9a3 3 0 0 1 3-3h9"), ("path", "M13.5 3.5L16 6l-2.5 2.5"),
                     ("path", "M16 10v1a3 3 0 0 1-3 3H4"), ("path", "M6.5 16.5L4 14l2.5-2.5"), ("path", "M9.2 9.2L10.4 8.4V12")],
})


def fixture():
    d = E.cargar_fixture("musica")
    d.update(album="In a Time Lapse", shuffle=True, loop="None")
    d["recientes"] = [{"titulo": t, "artista": a, "url": "https://open.spotify.com/track/" + c * 22, "arte": "", "tapa": ""}
                      for c, t, a in (("a", "Experience", "Ludovico Einaudi"), ("b", "Time", "Hans Zimmer"),
                                      ("c", "Comptine d'un autre été", "Yann Tiersen"))]
    return d


def fuente_de(pest):
    """De qué estado vive el menú: la pestaña Música es siempre Spotify; el panel del botón de arriba, lo que suene."""
    return "spotify" if pest else "musica"


def _historial(datos):
    """Los últimos temas escuchados, si hay (uno de más: con Spotify cerrado, el último pasa a ser el protagonista)."""
    lista = F.recientes(datos, REC_N + 1)
    return {"recientes": lista} if lista else {}


def _ultimo(it):
    """Spotify cerrado: el último tema escuchado, listo para volver a ponerlo."""
    return {"cerrado": True, "titulo": it.get("titulo", ""), "artista": it.get("artista", ""), "album": it.get("album", ""), "art": it.get("arte", ""),
            "tapa": it.get("tapa", ""), "fuente": "Spotify", "app": "Spotify", "sonando": False, "dur": 0}


def datos_de_estado(m, previo=None):
    """Datos del menú a partir de estado['musica'] (lo que emite la fuente). Conserva el aviso del menú abierto."""
    d = dict(m)
    previo = previo or {}
    d["_aviso"], d["_vol_prev"] = previo.get("_aviso", ""), previo.get("_vol_prev")
    if d.get("presente") and not previo.get("presente"):
        d["_aviso"] = ""                          # «Abriendo Spotify…»: ya abrió
    if d.get("vol") is None and d.get("player") == previo.get("player"):
        d["vol"] = previo.get("vol")              # sin volumen conocido: None y se esconde el deslizador
    d.update(_historial(d))
    return d


def cargar(io=None, pest=None):
    """Lectura única al abrir (bloquea: la ventana lo llama en un hilo). Baja la carátula si no está en caché."""
    solo = F.SPOTIFY if pest else F.PLAYER
    m = F.leer_una_vez(player=solo)
    hist = _historial(m or {})
    for it in hist.get("recientes", []):          # aquí estamos en un hilo: se pueden bajar las tapas que falten
        it["tapa"] = it["tapa"] or F.bajar_tapa(it["arte"])
    if not m:
        return dict(hist, presente=False, abierto=F.spotify_abierto(solo), _aviso="")
    m["tapa"] = F.tapa_en_cache(m["art"]) or (F.bajar_tapa(m["art"]) if m["art"] else "")
    m["_aviso"] = ""
    m.update(hist)
    return m


# ------------------------------------------------------------------ glifos
def _solido(cr, puntos, r):
    """Polígono relleno con las puntas redondeadas (radio r)."""
    cr.new_path()
    for p in puntos:
        cr.line_to(*p)
    cr.close_path()
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.set_line_width(2 * r)
    cr.fill_preserve()
    cr.stroke()


def icono_relleno(cr, nombre, cx, cy, s, col):
    """play | pausa | next | prev rellenos y de puntas redondas, centrados en (cx, cy), caja de `s` px."""
    cr.save()
    cr.translate(cx, cy)
    cr.push_group()                                   # en grupo: con transparencia, relleno y borde no se suman
    cr.set_source_rgb(*col[:3])
    r = s * .07
    if nombre == "play":
        _solido(cr, ((-s * .30, -s * .41), (s * .43, 0), (-s * .30, s * .41)), r)
    elif nombre == "pausa":
        for dx in (-.225, .225):
            W.rect_redondo(cr, dx * s - s * .135, -s * .45, s * .27, s * .9, s * .085, (*col[:3], 1))
    elif nombre in ("next", "prev"):
        if nombre == "prev":
            cr.scale(-1, 1)
        _solido(cr, ((-s * .40, -s * .34), (s * .16, 0), (-s * .40, s * .34)), r)
        W.rect_redondo(cr, s * .31, -s * .41, s * .15, s * .82, s * .07, (*col[:3], 1))
    cr.pop_group_to_source()
    cr.paint_with_alpha(col[3] if len(col) > 3 else 1)
    cr.restore()
    cr.new_path()


def logo_spotify(cr, cx, cy, r):
    """Círculo verde con tres arcos: el único lugar del menú con verde Spotify."""
    cr.save()
    W.circulo(cr, cx, cy, r, C.SPOTIFY)
    cr.set_source_rgba(*C.INV)
    cr.set_line_cap(1)
    for x0, y0, x1, y1, x2, y2, x3, y3, g in ((-.58, -.28, -.15, -.46, .32, -.38, .62, -.15, .19),
                                              (-.48, .05, -.13, -.08, .26, -.02, .50, .16, .16),
                                              (-.40, .36, -.10, .26, .18, .30, .40, .44, .13)):
        cr.new_path()
        cr.set_line_width(r * g)
        cr.move_to(cx + x0 * r, cy + y0 * r)
        cr.curve_to(cx + x1 * r, cy + y1 * r, cx + x2 * r, cy + y2 * r, cx + x3 * r, cy + y3 * r)
        cr.stroke()
    cr.restore()


# ------------------------------------------------------------------ lo que se ve
def pct_progreso(datos, ahora=None):
    dur = float(datos.get("dur") or 0)
    return 0.0 if dur <= 0 else max(0.0, min(100.0, 100.0 * F.posicion(datos, ahora) / dur))


def vivo(datos):
    """¿El detalle vivo se mueve? Solo sonando y sin reducir movimiento (en pausa queda quieto)."""
    return bool(datos.get("presente") and datos.get("sonando")) and not anim.quieto()


def alturas_vivas(t):
    """Las 4 barras del ecualizador (0..1). Quietas y distintas sin animación."""
    if anim.quieto():
        return [.55, 1.0, .7, .4]
    return [.25 + .75 * abs(math.sin(t * (3.4 + i * 1.1) + i * 1.7)) for i in range(4)]


def puede(datos, id_):
    """¿El reproductor ofrece este control? (lo que MPRIS/playerctl expone; lo demás se esconde)."""
    if datos.get("cerrado"):
        return id_ == "pp"
    if (datos.get("puede") or {}).get(id_) is False:
        return False
    if id_ in ("shuffle", "loop", "vol"):
        return datos.get(id_) is not None
    if id_ == "seek":
        return float(datos.get("dur") or 0) > 0
    return True


def lugar(datos):
    """De dónde suena, sin repetir el título: con «Netflix» de título, el navegador."""
    fuente, app = datos.get("fuente") or "Música", datos.get("app") or ""
    return app if app and fuente == datos.get("titulo") else fuente


def segundo(datos):
    """El renglón de abajo del título: el artista o, si no hay, en qué app está abierto."""
    app = datos.get("app") or ""
    return datos.get("artista") or ("En " + app if app and app != lugar(datos) else "")


def tarjeta(datos, ancho, alto=CARD_H):
    """(anterior, actual, k): la tarjeta del tema y la que se va, fundidas en `k`. Mientras se calcula el fondo nuevo, o
    baja la tapa, sigue la anterior: nunca parpadea una ficha vacía entre dos temas."""
    v, t = _VISTA, RELOJ[0]()
    tema = (datos.get("titulo"), datos.get("artista"))
    if tema != v["tema"]:
        v["tema"], v["t"] = tema, t
    if t - v["ult"] > 2:                              # recién se abre: aparece la que es, sin fundirse desde otra
        v["previa"] = v["actual"] = None
    v["ult"] = t
    tapa, app = datos.get("tapa") or "", datos.get("fuente") or ""
    if not (datos.get("art") and not tapa and v["actual"] and t - v["t"] < ESPERA_TAPA):
        amb = caratula.ambiente(tapa, app, ancho, alto, CARD_R, (AIRE, AIRE, P_TAPA, R_TAPA))
        if amb is not None and (v["actual"] is None or amb is not v["actual"]["amb"]):
            v["previa"], v["actual"] = v["actual"], {"amb": amb, "tapa": tapa, "app": app}
            v["n"] += 1
    return v["previa"], v["actual"], anim.cambio(("mus", "tarjeta"), v["n"], .45) if v["previa"] else 1.0


def _acento(previa, actual, k):
    a1 = (actual or {"amb": {}})["amb"].get("acento") or C.LAV
    a0 = (previa or {"amb": {}})["amb"].get("acento") or C.LAV
    return tuple(a0[i] + (a1[i] - a0[i]) * k for i in range(3)) + (1.0,)


def _apretado(cr, ui, id_, cx, cy, crece=0.0):
    """Escala un botón desde su centro: crece apenas con el mouse encima y se hunde al apretarlo. Va entre save/restore."""
    e = 1 + crece * anim.nivel(("mus", id_), ui.get("hover") == id_) - .07 * anim.nivel(("mus", "aprieta", id_), ui.get("presionado") == id_, .07, .18)
    cr.translate(cx, cy)
    cr.scale(e, e)
    cr.translate(-cx, -cy)


def _deslizador(cr, x, yc, w, pct, k, acento):
    """Riel de 4 px (6 con el mouse encima) y perilla que aparece; al tocarlo toma el color de la tapa."""
    a = 4 + 2 * k
    col = tuple(1 + (acento[i] - 1) * k for i in range(3)) + (1.0,)
    W.rect_redondo(cr, x, yc - a / 2, w, a, a / 2, C.con_alfa(BLANCO, .22))
    if pct > 0:
        W.rect_redondo(cr, x, yc - a / 2, max(a, w * pct / 100), a, a / 2, col)
    if k > .02:
        W.circulo(cr, x + w * pct / 100, yc, Si(5) * k, BLANCO)


def _widget(L, datos, fichas=()):
    """La tarjeta: tapa a la izquierda (en Spotify, clic la abre); a la derecha de dónde suena y el volumen, el tema, el
    avance y los controles. `fichas` = [(id, tema)]: los recientes, adentro de la misma tarjeta (pestaña Música)."""
    cr, xi, wi, y0 = L.cr, L.xi, L.wi, L.y
    titulo, sub, album = datos.get("titulo") or "", segundo(datos), datos.get("album") or ""
    donde, sonando = lugar(datos), bool(datos.get("sonando"))
    spotify = datos.get("fuente") == "Spotify"
    xt = xi + AIRE + P_TAPA + COL
    wt = xi + wi - AIRE - xt
    alto_t = _alto_tarjeta(cr, fichas)
    cyc = CARD_H - AIRE - P_PP / 2                    # centro de los controles, desde el borde de arriba
    if spotify:
        L.zona("tapa", "btn", (xi + AIRE, y0 + AIRE, P_TAPA, P_TAPA))
    # los glifos de las puntas quedan a plomo con el texto y con el tiempo total (su caja tiene aire adentro: 3 y 4 px)
    cxs = {"shuffle": xt + Si(7) - 3, "prev": xt + wt / 2 - Si(50), "pp": xt + wt / 2, "next": xt + wt / 2 + Si(50), "loop": xt + wt - Si(7) + 4}
    botones = [(id_, cx, P_PP if id_ == "pp" else P_BTN) for id_, cx in cxs.items() if puede(datos, id_)]
    for id_, cx, d in botones:
        L.zona(id_, "btn", (cx - d / 2, y0 + cyc - d / 2, d, d))
    # volumen: a la vista queda solo el parlante; su barra aparece al acercarse (el tema es el protagonista)
    vol, yv = datos.get("vol"), AIRE + Si(6.5)
    xp = xt + wt - VOL_IC + 2
    xv = xp - Si(8) - VOL_W
    if puede(datos, "vol"):
        L.zona("vol", "desl", (xv, y0 + yv - H_ZONA / 2, VOL_W, H_ZONA), valor=vol)
        L.zona("vol_ic", "btn", (xp - (H_ZONA - VOL_IC) / 2, y0 + yv - H_ZONA / 2, H_ZONA, H_ZONA))
    # avance: justo arriba de los controles, con los tiempos a los costados
    hay_avance = puede(datos, "seek")
    pos, dur, pct = F.posicion(datos), float(datos.get("dur") or 0), pct_progreso(datos)
    ys = cyc - P_PP / 2 - Si(4) - H_ZONA
    wn = W.medir(cr, F.fmt_tiempo(dur), T_CHICO, 500)[0] + Si(7)
    if hay_avance:
        L.zona("seek", "desl", (xt + wn, y0 + ys, wt - 2 * wn, H_ZONA), valor=pct)
    # textos: se apoyan en el avance, así el artista queda siempre en el mismo lugar (sin avance, al medio de la tapa)
    ht = W.medir(cr, titulo or " ", T_TITULO, PESO_TIT, wt, 2)[1]
    un_renglon = ht < 1.5 * W.medir(cr, "Ag", T_TITULO, PESO_TIT)[1]
    hs, hc = W.medir(cr, "Ag", T_ARTISTA)[1], W.medir(cr, "Ag", T_CHICO)[1]
    con_album = bool(album) and un_renglon and album != titulo
    alto = ht + (hs + 2 if sub else 0) + (hc + 3 if con_album else 0)
    arriba, abajo = yv + hc / 2, cyc - P_PP / 2
    yb = ys - 1 - alto if hay_avance else arriba + (abajo - arriba - alto) / 2

    sitios = _sitios(L, y0, len(fichas))
    for (id_, _), r in zip(fichas, sitios):
        L.zona(id_, "btn", (r[0], y0 + alto_t - AIRE - REC_H, r[1], REC_H))
    estado = datos.get("_aviso") or ("Lo último que escuchaste" if datos.get("cerrado") else "" if sonando else "En pausa")

    def fn(cr, m, ui, y):
        previa, actual, k = tarjeta(datos, wi, alto_t)
        acento, t, mueve = _acento(previa, actual, k), RELOJ[0](), vivo(datos)
        previa = previa if k < 1 else None
        tarjeta_.fondo(cr, xi, y, wi, alto_t, [(v["amb"], a) for v, a in ((previa, 1.0), (actual, k)) if v])
        if fichas:
            _pintar_fichas(cr, ui, y, fichas, sitios)
        # la tapa: se achica apenas en pausa y se funde con la del tema siguiente
        escala = 1.0 - .04 * anim.nivel(("mus", "pausa"), not sonando, .25, .25)
        for v, a in ((previa, 1.0), (actual or {"tapa": datos.get("tapa") or "", "app": datos.get("fuente") or ""}, k)):
            if v is None:
                continue
            if a < 1:
                cr.push_group()
            caratula.pintar(cr, xi + AIRE, y + AIRE, P_TAPA, R_TAPA, v["tapa"], v["app"], escala)
            if a < 1:
                cr.pop_group_to_source()
                cr.paint_with_alpha(a)
        kt = anim.nivel(("mus", "tapa"), ui.get("hover") == "tapa")
        if spotify and kt > .02:
            g = cairo.LinearGradient(0, y + AIRE + P_TAPA * .5, 0, y + AIRE + P_TAPA)
            g.add_color_stop_rgba(0, 0, 0, 0, 0)
            g.add_color_stop_rgba(1, 0, 0, 0, .75 * kt)
            cr.new_path()
            caratula._camino(cr, xi + AIRE, y + AIRE, P_TAPA, P_TAPA, R_TAPA)
            cr.set_source(g)
            cr.fill()
            W.texto(cr, "Abrir Spotify", xi + AIRE + Si(9), y + AIRE + P_TAPA - Si(8) - hc, T_CHICO, C.con_alfa(BLANCO, kt), 600, P_TAPA - Si(18))
        if ui.get("foco") == "tapa":
            W.anillo_foco(cr, xi + AIRE, y + AIRE, P_TAPA, P_TAPA, R_TAPA)
        # de dónde suena
        yc, x, r = y + yv, xt, Si(6.5)
        if donde == "Spotify":
            logo_spotify(cr, x + r, yc, r)
            x += 2 * r + Si(5)
        elif (actual or {}).get("tapa") or donde != datos.get("fuente"):      # si la ficha ya es su logo, no se repite
            ic = caratula.icono(donde, 2 * r * caratula.ESC)
            if ic is not None:
                caratula.estampar(cr, ic, x, yc - r, 2 * r)
                x += 2 * r + Si(4)
        libre = (xv - Si(8) if puede(datos, "vol") else xt + wt) - x - Si(45)       # lo que piden las barras o «En pausa»
        wl = min(libre, W.medir(cr, donde, T_CHICO, 600)[0])
        W.texto(cr, donde, x, yc - hc / 2, T_CHICO, T2, 600, wl + 2)
        x += wl + Si(6)
        if not estado:
            hb = Si(8)
            for i, v in enumerate(alturas_vivas(t if mueve else 0) if mueve else [.55, 1.0, .7, .4]):
                hh = max(3, hb * v)
                W.rect_redondo(cr, x + i * 5, yc + hb / 2 - hh, 3, hh, 1.5, acento)
        else:
            W.texto(cr, estado, x, yc - hc / 2, T_CHICO, acento if datos.get("_aviso") else T3, 400, (xp - Si(8) if puede(datos, "vol") else xt + wt) - x)
        if puede(datos, "vol"):
            kv = anim.nivel(("mus", "vol"), bool({"vol", "vol_ic"} & {ui.get("hover"), ui.get("foco")}), .16, .3)
            if kv > .02:
                cr.push_group()
                _deslizador(cr, xv, yc, VOL_W, int(vol), kv, BLANCO)
                cr.pop_group_to_source()
                cr.paint_with_alpha(kv)
            iconos.dibujar_volumen(cr, xp, yc - VOL_IC / 2, VOL_IC, C.con_alfa(BLANCO, .66 + .34 * kv), int(vol))
            if ui.get("foco") in ("vol", "vol_ic"):
                W.anillo_foco(cr, xv - Si(5), yc - H_ZONA / 2, xt + wt + Si(3.5) - xv + Si(5), H_ZONA, H_ZONA / 2)
        # el tema: al cambiar, entra
        kn = anim.cambio(("mus", "tema"), (titulo, sub), .3)
        if kn < 1:
            cr.push_group()
        yy = y + yb + Si(3) * (1 - kn)
        W.texto(cr, titulo, xt, yy, T_TITULO, BLANCO, PESO_TIT, wt, False, 2)
        yy += ht + 2
        if sub:
            W.texto(cr, sub, xt, yy, T_ARTISTA, T2, 500, wt)
            yy += hs + 3
        if con_album:
            W.texto(cr, album, xt, yy, T_CHICO, T3, 400, wt)
        if kn < 1:
            cr.pop_group_to_source()
            cr.paint_with_alpha(kn)
        # avance
        if hay_avance:
            ya = y + ys + H_ZONA / 2
            W.num(cr, F.fmt_tiempo(pos), xt, ya - hc / 2, T_CHICO, T2, 500)
            W.num(cr, F.fmt_tiempo(dur), xt + wt, ya - hc / 2, T_CHICO, T3, 500, True)
            _deslizador(cr, xt + wn, ya, wt - 2 * wn, pct, anim.nivel(("mus", "seek"), "seek" in (ui.get("hover"), ui.get("foco"))), acento)
            if ui.get("foco") == "seek":
                W.anillo_foco(cr, xt + wn - Si(4), y + ys, wt - 2 * wn + Si(8), H_ZONA, H_ZONA / 2)
        # controles
        cy = y + cyc
        for id_, cx, d in botones:
            cr.save()
            _apretado(cr, ui, id_, cx, cy, .05 if id_ == "pp" else 0)
            if id_ == "pp":
                W.circulo(cr, cx, cy, d / 2, BLANCO)
                kp = anim.nivel(("mus", "pp-ic"), sonando, .16, .16)              # play y pausa se cruzan, no saltan
                for nom, a in (("pausa", kp), ("play", 1 - kp)):
                    if a > .02:
                        icono_relleno(cr, nom, cx, cy, Si(14.5) * (.7 + .3 * a), C.con_alfa(C.INV, a))
            else:
                W.circulo(cr, cx, cy, d / 2, C.con_alfa(BLANCO, .12 * anim.nivel(("mus", id_), ui.get("hover") == id_)))
                if id_ in ("prev", "next"):
                    icono_relleno(cr, id_, cx, cy, Si(14), BLANCO)
                else:
                    on = bool(datos.get("shuffle")) if id_ == "shuffle" else datos.get("loop") not in (None, "None")
                    nom = "mus_aleatorio" if id_ == "shuffle" else ("mus_repetir1" if datos.get("loop") == "Track" else "mus_repetir")
                    s = Si(14)
                    iconos.dibujar(cr, nom, cx - s / 2, cy - s / 2, s, BLANCO if on else T3, 1.7)
                    if on:
                        W.circulo(cr, cx, cy + s / 2 + Si(3), 2, acento)
            if ui.get("foco") == id_:
                W.anillo_foco(cr, cx - d / 2, cy - d / 2, d, d, d / 2)
            cr.restore()
    L.bloque(alto_t, fn, Si(7))


def _vacia(L, datos):
    """El botón de arriba sin nada sonando: una tarjeta baja y neutra, con qué hacer y «Abrir Spotify»."""
    cr, xi, wi, y0 = L.cr, L.xi, L.wi, L.y
    ayuda = "Dale play y aparece acá" if datos.get("abierto") else "Lo que pongas aparece acá"
    lado = VACIA_H - 2 * AIRE
    xt = xi + AIRE + lado + Si(12)
    hb = Si(25.5)
    bw = W.medir(cr, "Abrir Spotify", M.P_TXT, 600)[0] + 2 * Si(12)
    xb, yb = xi + wi - AIRE - bw, (VACIA_H - hb) / 2
    L.zona("abrir", "btn", (xb, y0 + yb, bw, hb))
    h1, h2 = W.medir(cr, "Ag", M.P_TIT, 600)[1], W.medir(cr, "Ag", M.P_PIE)[1]

    def fn(cr, m, ui, y):
        amb = caratula.ambiente("", "", wi, VACIA_H, CARD_R, (AIRE, AIRE, lado, R_TAPA))
        tarjeta_.fondo(cr, xi, y, wi, VACIA_H, [(amb, 1.0)] if amb else [])
        caratula.pintar(cr, xi + AIRE, y + AIRE, lado, R_TAPA, "")
        yt = y + (VACIA_H - h1 - h2 - 2) / 2
        W.texto(cr, "Nada sonando", xt, yt, M.P_TIT, BLANCO, 600, xb - xt - Si(8))
        W.texto(cr, ayuda, xt, yt + h1 + 2, M.P_PIE, T3, 400, xb - xt - Si(8))
        cr.save()
        _apretado(cr, ui, "abrir", xb + bw / 2, y + yb + hb / 2, .03)
        W.rect_redondo(cr, xb, y + yb, bw, hb, hb / 2, BLANCO)
        W.texto(cr, "Abrir Spotify", xb + Si(12), y + yb + (hb - W.medir(cr, "Ag", M.P_TXT, 600)[1]) / 2, M.P_TXT, C.INV, 600, bw)
        if ui.get("foco") == "abrir":
            W.anillo_foco(cr, xb, y + yb, bw, hb, hb / 2)
        cr.restore()
    L.bloque(VACIA_H, fn, Si(10))


def _vacia_pestana(L, datos):
    """La pestaña sin nada que mostrar (Spotify sin tema y sin historial): la misma tarjeta, del alto de siempre."""
    cr, xi, wi, y0 = L.cr, L.xi, L.wi, L.y
    t1, t2 = ("Nada sonando", "Dale play y aparece acá") if datos.get("abierto") else ("Spotify está cerrado", "Lo que pongas aparece acá")
    xt, hb, bw = xi + AIRE + P_TAPA + COL, M.Sp(23), tarjeta_.ancho_pildora(cr, "Abrir Spotify", px=M.P_TXT)
    h1, h2 = W.medir(cr, "Ag", M.P_TIT, 600)[1], W.medir(cr, "Ag", M.P_PIE)[1]
    yt = (CARD_H - h1 - h2 - Si(10) - hb) / 2
    L.zona("abrir", "btn", (xt, y0 + yt + h1 + h2 + Si(10), bw, hb))

    def fn(cr, m, ui, y):
        amb = caratula.ambiente("", "", wi, CARD_H, CARD_R, (AIRE, AIRE, P_TAPA, R_TAPA))
        tarjeta_.fondo(cr, xi, y, wi, CARD_H, [(amb, 1.0)] if amb else [])
        caratula.pintar(cr, xi + AIRE, y + AIRE, P_TAPA, R_TAPA, "")
        W.texto(cr, t1, xt, y + yt, M.P_TIT, BLANCO, 600, xi + wi - AIRE - xt)
        W.texto(cr, t2, xt, y + yt + h1, M.P_PIE, T2, 400, xi + wi - AIRE - xt)
        tarjeta_.pildora(cr, xt, y + yt + h1 + h2 + Si(10), hb, "Abrir Spotify", hover=anim.nivel("abrir", ui.get("hover") == "abrir"), foco=ui.get("foco") == "abrir", px=M.P_TXT)
    L.bloque(CARD_H, fn, Si(7))


def _alto_tarjeta(cr, fichas):
    """El reproductor solo, o con «Escuchado hace poco» debajo."""
    return REC_Y + W.medir(cr, "Ag", M.P_TXT, 600)[1] + Si(6) + REC_H + AIRE if fichas else CARD_H


def _sitios(L, y0, n):
    """(x, ancho) de cada ficha: llenan el renglón, a plomo con la tapa y con el borde derecho del texto."""
    gap = Si(6)
    cw = (L.wi - 2 * AIRE - gap * (n - 1)) / max(1, n)
    return [(L.xi + AIRE + i * (cw + gap), cw) for i in range(n)]


def _pintar_fichas(cr, ui, y, fichas, sitios):
    """«Escuchado hace poco», como el inicio de Spotify: la tapa de borde a borde y, al pasar, el play verde. Clic: suena."""
    yl = y + REC_Y
    hl, h1, h2 = W.medir(cr, "Ag", M.P_TXT, 600)[1], W.medir(cr, "Ag", M.P_PIE, 600)[1], W.medir(cr, "Ag", T_CHICO)[1]
    W.texto(cr, "Escuchado hace poco", sitios[0][0], yl, M.P_TXT, BLANCO, 600, Si(300))
    yf = yl + hl + Si(6)
    for (id_, it), (x, cw) in zip(fichas, sitios):
        k = anim.nivel(("mus", id_), ui.get("hover") == id_)
        cr.save()
        _apretado(cr, ui, id_, x + cw / 2, yf + REC_H / 2)
        W.rect_redondo(cr, x, yf, cw, REC_H, REC_R, C.con_alfa(BLANCO, .10 + .09 * k))
        cr.save()                                             # la tapa llena la punta izquierda y toma sus esquinas
        cr.new_path()
        caratula._camino(cr, x, yf, cw, REC_H, REC_R)
        cr.clip()
        caratula.pintar(cr, x, yf, REC_H, 0, it.get("tapa") or "")
        if k > .02:
            cr.rectangle(x, yf, REC_H, REC_H)
            cr.set_source_rgba(0, 0, 0, .42 * k)
            cr.fill()
            r = Si(9) * (.8 + .2 * k)
            W.circulo(cr, x + REC_H / 2, yf + REC_H / 2, r, (*VERDE, k))
            icono_relleno(cr, "play", x + REC_H / 2, yf + REC_H / 2, Si(8.5), (0, 0, 0, k))
        cr.restore()
        xt, yt = x + REC_H + Si(6.5), yf + (REC_H - h1 - h2) / 2
        W.texto(cr, it.get("titulo", ""), xt, yt, M.P_PIE, BLANCO, 600, x + cw - Si(5) - xt)
        W.texto(cr, it.get("artista", ""), xt, yt + h1, T_CHICO, T2, 400, x + cw - Si(5) - xt)
        if ui.get("foco") == id_:
            W.anillo_foco(cr, x, yf, cw, REC_H, REC_R)
        cr.restore()


def construir(datos, ahora=None, cr=None, ancho=None):
    """`ancho`: el del panel de Lexa cuando se abre desde sus pestañas. Ahí es siempre Spotify, con los recientes adentro de
    la tarjeta y, si está cerrado, el último tema listo para ponerlo (el pie va pegado abajo)."""
    L = Layout(NOMBRE, ancho or ANCHO, cr, compacto=True)
    rec = list(enumerate(datos.get("recientes") or [])) if ancho else []
    if ancho:
        L._abajo = Si(7)
        if rec and not datos.get("presente"):
            datos, rec = dict(datos, **_ultimo(rec[0][1])), rec[1:]
    if datos.get("presente") or datos.get("cerrado"):
        _widget(L, datos, [("rec:%d" % i, it) for i, it in rec[:REC_N]])
    elif ancho:
        _vacia_pestana(L, datos)
    else:
        _vacia(L, datos)
    return L.fin()


# ------------------------------------------------------------------ acciones
def _poner(d, it, io):
    """Pone un tema en Spotify. Si está cerrado, lo abre con ese tema: tocar un tema siempre termina en música."""
    pid = F.id_pista(it.get("url"))
    if not pid:
        return
    d["_aviso"] = ""
    if not io.run(["playerctl", "-p", F.SPOTIFY, "open", "spotify:track:" + pid]):
        ok = io.lanzar([io.script("voz-spotify") or "voz-spotify", "https://open.spotify.com/track/" + pid])
        d["_aviso"] = "Abriendo Spotify…" if ok else "No pude abrir Spotify"


def reducir(datos, accion, io):
    d = dict(datos)
    i = accion["id"]
    ahora = time.monotonic()
    if i == "pp" and not d.get("presente"):                    # Spotify cerrado: vuelve a poner lo último
        if d.get("recientes"):
            _poner(d, d["recientes"][0], io)
    elif i == "pp":
        d["pos"], d["t0"] = F.posicion(d, ahora), ahora
        d["sonando"] = not d.get("sonando")
        d["estado"] = "Playing" if d["sonando"] else "Paused"
        io.run(["playerctl"] + (["-p", d["player"]] if d.get("player") else []) + ["play-pause"])
    elif i == "next" and d.get("presente"):
        io.run(F.comando("next", player=d.get("player")))
    elif i == "prev" and d.get("presente"):
        io.run(F.comando("prev", player=d.get("player")))
    elif i == "seek" and "valor" in accion and d.get("dur"):
        v = max(0, min(100, int(accion["valor"])))
        d["pos"], d["t0"] = d["dur"] * v / 100.0, ahora
        io.run(F.comando("seek", round(d["pos"], 1), player=d.get("player")))
    elif i == "vol" and "valor" in accion:
        v = max(0, min(100, int(accion["valor"])))
        d["vol"] = v
        io.run(F.comando("vol", v, player=d.get("player")))
    elif i == "shuffle" and d.get("presente") and d.get("shuffle") is not None:
        d["shuffle"] = not d["shuffle"]
        io.run(["playerctl"] + (["-p", d["player"]] if d.get("player") else []) + ["shuffle", "Toggle"])
    elif i == "loop" and d.get("presente") and d.get("loop") in F.LOOPS:
        d["loop"] = F.LOOPS[(F.LOOPS.index(d["loop"]) + 1) % len(F.LOOPS)]
        io.run(["playerctl"] + (["-p", d["player"]] if d.get("player") else []) + ["loop", d["loop"]])
    elif i.startswith("rec:"):
        lista, n = d.get("recientes") or [], i[4:]
        if n.isdigit() and int(n) < len(lista):
            _poner(d, lista[int(n)], io)
    elif i == "vol_ic" and d.get("vol") is not None:          # clic en el parlante: silencio y vuelta
        v = int(d["vol"])
        d["vol"], d["_vol_prev"] = (0, v) if v > 0 else (int(d.get("_vol_prev") or 50), 0)
        io.run(F.comando("vol", d["vol"], player=d.get("player")))
    elif i in ("abrir", "tapa"):                               # la tapa también abre Spotify
        io.lanzar([io.script("voz-spotify") or "voz-spotify", "--mostrar"])
    return d
