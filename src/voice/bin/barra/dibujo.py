"""Dibujo de la barra con Cairo puro (sin GTK): disposición (medidas), pintura y render a PNG.
La ventana GTK (app.py) y el modo `--prueba --png` usan exactamente esta misma función."""
import math
import os
import re
import time

import cairo

from . import anim, colores as C, forma, iconos, medidas as M, texto
from .avisos.logica import ticker_dnd

ICONOS_BTN = {"buscar": "buscar"}


# ------------------------------------------------------------------ disposición (pura)
def icono_volumen(vol):
    if vol.get("mute") or vol.get("pct", 0) <= 0:
        return "volNo"
    return "volBajo" if vol["pct"] < 34 else "vol"


def textos_barra(est):
    """Textos que aparecen en la barra, en un solo lugar (para medir y dibujar).
    Todo en mayúsculas y con la letra de "Lexa Agent"."""
    b = est["bateria"]
    return {
        "hora": est["hora"], "fecha": est["fecha"].upper(), "ram": est["ram"]["texto"].replace("GiB", "GB"),
        "bat": f"{int(b['pct'])}%" if b.get("presente") else "",
        "auri": f"{int(est['auriculares']['pct'])}%" if est.get("auriculares", {}).get("presente") else "",
        "vol": f"{int(est['volumen']['pct'])}%",
    }


def partir_valor(s):
    """("7.4", "GB") / ("57", "%"): el número va pleno y la unidad chica y tenue. Sin unidad conocida: (s, "")."""
    m = re.match(r"^(.*?)\s*(GB|%)$", s)
    return (m.group(1), m.group(2)) if m else (s, "")


def _sep_unidad(u):
    return M.Si(3) if u == "GB" else (1 if u else 0)


def _layout(cr, s, px, peso, track=0.0):
    """Layout de la barra (cifras tabulares); `track` = interletrado en fracción del tamaño. None sin Pango."""
    lo = texto.layout(cr, s, px, peso, False, True, marca=True)
    if lo is not None and track:
        at = texto.Pango.AttrList()
        at.insert(texto.Pango.attr_font_features_new("tnum"))
        at.insert(texto.Pango.attr_letter_spacing_new(int(px * track * texto.Pango.SCALE)))
        lo.set_attributes(at)
    return lo


def _ancho(cr, s, px, peso, track=0.0):
    lo = _layout(cr, s, px, peso, track)
    return lo.get_pixel_size()[0] if lo is not None else texto.medir(cr, s, px, peso, False, True, True)


def ancho_valor(cr, s):
    n, u = partir_valor(s)
    return _ancho(cr, n, M.T_BARRA, 500) + (_sep_unidad(u) + _ancho(cr, u, M.T_UNIDAD, 500) if u else 0)


class _Medidor:
    """medir(texto) de disposicion() con las variantes tipográficas de la barra. disposicion() también acepta una
    función simple (pruebas): en ese caso todas las variantes miden con ella."""

    def __init__(self, cr):
        self.cr = cr

    def __call__(self, s):
        return _ancho(self.cr, s, M.T_BARRA, 500)

    def hora(self, s):
        return _ancho(self.cr, s, M.T_BARRA, 600)

    def fecha(self, s):
        return _ancho(self.cr, s, M.T_FECHA, 500, M.TRACK_FECHA)

    def valor(self, s):
        return ancho_valor(self.cr, s)


def _hay_app_vpn():
    import shutil
    return bool(shutil.which("protonvpn-app")) or os.environ.get("LEXA_BARRA_VPN_SIEMPRE") == "1"


def disposicion(est, medir):
    """Lista de piezas con su rectángulo (x, y, w, h) en px lógicos. medir(texto) -> ancho en px.
    Tipos: btn (menú), ws (celda de workspace), cap (fondo de la cápsula). Izquierda -> derecha."""
    t = textos_barra(est)
    cy = M.Y0 + M.BARRA_H / 2
    items = []

    def btn(id_, menu, x, w, h=M.BB_H, **kw):
        d = dict(id=id_, tipo="btn", menu=menu, x=x, y=cy - h / 2, w=w, h=h)
        d.update(kw)
        items.append(d)
        return x + w

    m_hora, m_fecha, m_valor = (getattr(medir, k, medir) for k in ("hora", "fecha", "valor"))
    pc = M.GAP_PIEZA // 2          # relleno de cada pieza: dos vecinas quedan a GAP_PIEZA entre contenidos
    x = M.X0 + M.PAD
    x = btn("buscar", "buscar", x, M.BB_MIN, icono="buscar")
    x = btn("hora", "hoy", x, 2 * pc + m_hora(t["hora"]), texto=t["hora"])
    x = btn("fecha", "calendario", x, 2 * pc + m_fecha(t["fecha"]), texto=t["fecha"]) + pc
    ws = est["ws"]
    # 1..6 siempre; del 7 en adelante, todos hasta el último activo u ocupado, sin saltear
    # (al saltear los vacíos, pasar del 7 al 8 dejaba la pastilla en el mismo lugar: "no avanza")
    for i in range(1, max([M.WS_FIJOS, ws["activo"]] + list(ws["ocupados"])) + 1):
        w = M.WS_CELDA_ACT if i == ws["activo"] else M.WS_CELDA
        items.append(dict(id=f"ws{i}", tipo="ws", n=i, x=x, y=cy - M.BB_H / 2, w=w, h=M.BB_H,
                          activo=(i == ws["activo"]), ocupado=(i in ws["ocupados"])))
        x += w
    # --- derecha, de afuera hacia adentro
    xd = M.X1 - M.PAD
    xd -= M.BB_MIN
    items.append(dict(id="apagar", tipo="btn", menu="apagar", x=xd, y=cy - M.BB_H / 2, w=M.BB_MIN, h=M.BB_H, icono="apagar"))
    xd -= M.BB_MIN
    sin_leer = est.get("avisos", 0)
    items.append(dict(id="campana", tipo="btn", menu="avisos", x=xd, y=cy - M.BB_H / 2, w=M.BB_MIN, h=M.BB_H,
                      icono="luna" if est.get("dnd") else "campana", badge=sin_leer > 0 and not est.get("dnd"),
                      n=sin_leer))
    # cápsula: se arma de izquierda a derecha y luego se corre para que termine en xd
    bh = M.CAP_BOTON
    ic = M.ICONO_BARRA

    def con_valor(icono_w, s):
        return 2 * pc + icono_w + M.GAP_GLIFO + m_valor(s)

    partes = []
    partes.append(("ram", "control", dict(icono="ram", texto=t["ram"]), con_valor(ic, t["ram"])))   # la RAM, siempre a la vista
    if est["bateria"].get("presente"):
        partes.append(("bat", "bateria", dict(bateria=True, texto=t["bat"]), con_valor(iconos.ancho_bateria(ic), t["bat"])))
    if t["auri"]:          # batería de los auriculares (fuentes/auriculares.py): solo si hay dato; abre el menú de audio
        partes.append(("auri", "audio", dict(icono="auri", texto=t["auri"]), con_valor(ic, t["auri"])))
    partes.append(("wifi", "red", dict(icono="wifi" if est["wifi"]["conectado"] else "wifiNo"), M.CAP_BOTON))
    if _hay_app_vpn():     # el botón abre protonvpn-app: sin ella no se muestra
        partes.append(("vpn", "vpn", dict(icono="vpn", apagado=not est["vpn"]), M.CAP_BOTON))
    partes.append(("vol", "audio", dict(icono=icono_volumen(est["volumen"]), texto=t["vol"]), con_valor(ic, t["vol"])))
    ancho_cap = 2 * M.CAP_PAD + sum(p[3] for p in partes)
    xc = xd - ancho_cap
    items.append(dict(id="cap", tipo="cap", x=xc, y=cy - (bh + 2 * M.CAP_PAD) / 2, w=ancho_cap, h=bh + 2 * M.CAP_PAD))
    xx = xc + M.CAP_PAD
    for id_, menu, kw, w in partes:
        items.append(dict(id=id_, tipo="btn", menu=menu, x=xx, y=cy - bh / 2, w=w, h=bh, **kw))
        xx += w
    # la fila de Lexa (Nudo, ticker, chip, Charla) termina antes de la cápsula: nunca se pisan
    _FIN_FILA[0] = fin_fila_para(xc)
    ch = rect_chip(est)
    if ch:
        items.append(dict(id="musica", tipo="btn", menu="musica", chip=True, x=ch[0], y=ch[1], w=ch[2], h=ch[3]))
    return items


AIRE_FILA = M.Si(12)          # 17: aire mínimo entre el botón Charla y la cápsula de estado
_FIN_FILA = [M.FILA_X + M.FILA_W]


def fin_fila_para(x_capsula):
    """Borde derecho de la fila de Lexa: el del diseño (1322) o, si la cápsula crece (RAM de 2 cifras, 100 %...),
    x de la cápsula menos 17 px."""
    return float(min(M.FILA_X + M.FILA_W, x_capsula - AIRE_FILA))


def fin_fila():
    """Último borde derecho calculado por disposicion() (lo usan el chip, el dibujo y el clic de Charla)."""
    return _FIN_FILA[0]


def rect_chip(est, cr=None):
    """(x, y, w, h) del chip de música dentro de la fila de Lexa, o None si no hay música. Va al final de la fila,
    después del ticker (el botón Oído está justo después del nombre)."""
    if not (est.get("musica") or {}).get("presente"):
        return None
    import voz_isla
    cr = cr or _scratch()
    f = datos_fila(est)
    _ULT[0] = f
    x = voz_isla.geom_grupo(cr, f, M.FILA_X, fin_fila() - M.FILA_X, M.CHIP_W)["chip_x"]
    return (x, M.Y0 + M.BARRA_H / 2 - M.CHIP_H / 2, M.CHIP_W, M.CHIP_H)


def alturas_eq(sonando, t):
    """Alto (0..1) de las 3 barras del ecualizador: laten con el reloj si suena; quietas a .25 si no."""
    if not sonando:
        return [.25, .25, .25]
    return [.3 + .7 * abs(math.sin(t * (4.2 + e * 1.7) + e)) for e in range(3)]


def dibujar_chip(cr, est, t):
    """Chip de música: carátula 28 (radio 7) + 3 barras lav 3x17. Vive dentro de la fila de Lexa (sin cápsula)."""
    ch = rect_chip(est, cr)
    if not ch:
        return
    from . import caratula
    m = est["musica"]
    x, y, w, h = ch
    cy = y + h / 2
    caratula.pintar(cr, x + M.CHIP_PAD_IZQ, cy - M.CHIP_TAPA / 2, M.CHIP_TAPA, M.CHIP_R, m.get("tapa") or "", m.get("fuente") or "")
    ex = x + M.CHIP_PAD_IZQ + M.CHIP_TAPA + M.CHIP_GAP
    if not m.get("sonando"):                     # en pausa: el glifo de pausa, quieto (tres puntitos se leían "…")
        ancho_eq = 3 * M.CHIP_EQ_W + 2 * M.CHIP_EQ_GAP
        bx = ex + (ancho_eq - 11) / 2
        for dx in (0, 7):
            _pastilla(cr, bx + dx, cy - 7, 4, 14, 1.5)
        cr.set_source_rgba(*C.con_alfa(C.TEXTO_C, .55))
        cr.fill()
        return
    for i, f in enumerate(alturas_eq(True, t)):
        bh = M.CHIP_EQ_H * f
        _pastilla(cr, ex + i * (M.CHIP_EQ_W + M.CHIP_EQ_GAP), cy - bh / 2, M.CHIP_EQ_W, bh, M.CHIP_EQ_W / 2)
        cr.set_source_rgba(*C.TEXTO_C)
        cr.fill()


def pieza_en(items, x, y):
    """La pieza clicable (btn) bajo (x, y), o None. Los ws devuelven su celda (clic = ir al workspace)."""
    for it in reversed(items):
        if it["tipo"] in ("btn", "ws") and it["x"] <= x < it["x"] + it["w"] and it["y"] <= y < it["y"] + it["h"]:
            return it
    return None


def centro_x(it):
    return it["x"] + it["w"] / 2


# ------------------------------------------------------------------ pintura
def _pastilla(cr, x, y, w, h, r=None):
    r = h / 2 if r is None else min(r, h / 2, w / 2)
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


RUEDAN = {"hora", "fecha", "ram", "bat"}      # el volumen ya cuenta suave (app.animar_volumen): no rueda


def _base(cr, cy):
    """Línea base común: la del texto de 23 px centrado en cy (hora, números, unidades y fecha se apoyan ahí)."""
    lo = _layout(cr, "0", M.T_BARRA, 600)
    if lo is None:
        return cy + M.T_BARRA * .35
    return cy - lo.get_pixel_size()[1] / 2 + lo.get_baseline() / texto.Pango.SCALE


def _poner(cr, s, x, base, px, col, peso, track=0.0):
    """Texto apoyado en la línea base `base`."""
    lo = _layout(cr, s, px, peso, track)
    if lo is None:
        texto.dibujar_centrado(cr, s, x, base - px * .35, px, col, peso, False, True, True)
        return
    cr.save()
    cr.new_path()
    cr.set_source_rgba(*col)
    cr.move_to(x, base - lo.get_baseline() / texto.Pango.SCALE)
    texto.PangoCairo.show_layout(cr, lo)
    cr.restore()
    cr.new_path()


def _estilo(id_):
    """(px, peso, interletrado) del texto principal de cada pieza."""
    if id_ == "hora":
        return M.T_BARRA, 600, 0.0
    if id_ == "fecha":
        return M.T_FECHA, 500, M.TRACK_FECHA
    return M.T_BARRA, 500, 0.0


def _texto_rueda(cr, it, x, cy, col):
    """Texto de una pieza de la barra: número pleno + unidad tenue. En hora, fecha, RAM y batería los caracteres que
    cambian ruedan (como iOS): el viejo sube y se apaga, el nuevo entra desde abajo; si el número bajó, al revés."""
    s, unidad = partir_valor(it["texto"])
    px, peso, track = _estilo(it["id"])
    base = _base(cr, cy)
    r = anim.rodar(("b", it["id"]), it["texto"]) if it["id"] in RUEDAN else None
    if unidad:
        a = col[3] if len(col) > 3 else 1.0
        _poner(cr, unidad, x + _ancho(cr, s, px, peso, track) + _sep_unidad(unidad), base, M.T_UNIDAD,
               col[:3] + (a * C.ALFA_UNIDAD,), 500)
    viejo = partir_valor(r[0])[0] if r else s
    if viejo == s:
        _poner(cr, s, x, base, px, col, peso, track)
        return
    u = r[1]
    n = 0
    while n < min(len(s), len(viejo)) and s[n] == viejo[n]:
        n += 1
    fijo = s[:n]
    wf = _ancho(cr, fijo, px, peso, track) if fijo else 0
    if fijo:
        _poner(cr, fijo, x, base, px, col, peso, track)
    try:
        sube = float("".join(ch for ch in s if ch.isdigit()) or 0) >= float("".join(ch for ch in viejo if ch.isdigit()) or 0)
    except ValueError:
        sube = True
    e = 1 - (1 - min(1.0, u)) ** 3
    d = px * .8 * (1 if sube else -1)
    cr.save()
    cr.rectangle(x + wf - 2, it["y"], it["w"], it["h"])
    cr.clip()
    a = col[3] if len(col) > 3 else 1.0
    if viejo[n:]:
        _poner(cr, viejo[n:], x + wf, base - d * e, px, col[:3] + (a * (1 - e),), peso, track)
    if s[n:]:
        _poner(cr, s[n:], x + wf, base + d * (1 - e), px, col[:3] + (a * e,), peso, track)
    cr.restore()


def color_ram(ram):
    """Color del glifo y el número de RAM según cuánto queda: normal, ámbar (>= 80 %) o rosa (>= 92 %)."""
    pct = ram.get("pct") or 0
    return C.PELIGRO if pct >= 92 else C.AMBAR if pct >= 80 else C.TEXTO_BARRA


def senal_wifi(wifi):
    """0 sin conexión, 1..3 según la señal."""
    if not wifi.get("conectado"):
        return 0
    s = wifi.get("senal", 0)
    return 3 if s >= 66 else 2 if s >= 33 else 1


def _glifo_pieza(it, est):
    """(glifo, nivel, color) de una pieza con ícono. El "icono" de la pieza es su nombre lógico (no cambia)."""
    nombre = it["icono"]
    col = C.TEXTO_BARRA
    if nombre == "buscar":
        return "lupa", None, col
    if nombre == "ram":
        return "chip", None, color_ram(est.get("ram") or {})
    if nombre in ("wifi", "wifiNo"):
        return "wifi", senal_wifi(est["wifi"]), col
    if nombre == "vpn":
        return "escudo", 0 if it.get("apagado") else 1, col
    if nombre in ("vol", "volBajo", "volNo"):
        return "parlante", 0 if nombre == "volNo" else est["volumen"].get("pct", 0), col
    if nombre == "auri":
        return "auricular", None, col
    if nombre == "luna":
        return "luna", None, C.LAV
    return nombre, None, col            # campana, apagar


def texto_insignia(n):
    return "9+" if n > 9 else str(max(1, int(n)))


def _campana_con_insignia(cr, it, ix, iy, ic):
    """Campana recortada por un aro (2 px, se ve el negro de la barra) y la insignia roja con el número."""
    bx = round(ix + ic * .80)
    by = round(iy + ic * .24)
    r = M.INSIGNIA / 2
    cr.save()
    cr.new_path()
    cr.rectangle(it["x"], it["y"], it["w"], it["h"])
    cr.clip()
    cr.push_group()
    iconos.glifo(cr, "campana", ix, iy, ic, C.TEXTO_BARRA)
    cr.set_operator(cairo.OPERATOR_CLEAR)
    cr.new_path()
    cr.arc(bx, by, r + M.INSIGNIA_ARO, 0, 2 * math.pi)
    cr.fill()
    cr.pop_group_to_source()
    cr.paint()
    cr.restore()
    cr.new_path()
    cr.arc(bx, by, r, 0, 2 * math.pi)
    cr.set_source_rgba(*C.ROJO_APPLE)
    cr.fill()
    s = texto_insignia(it.get("n", 1))
    w = _ancho(cr, s, M.T_INSIGNIA, 600)
    texto.dibujar_centrado(cr, s, bx - w / 2, by, M.T_INSIGNIA, C.BLANCO, 600, False, True, True)


def _pintar_pieza(cr, it, est, ui):
    cy = it["y"] + it["h"] / 2
    if it["tipo"] == "cap":
        return                                    # sin cápsula gris detrás de RAM/batería/wifi/volumen (el espacio se conserva)
        _pastilla(cr, it["x"], it["y"], it["w"], it["h"])
        cr.set_source_rgba(*C.CAPSULA)
        cr.fill_preserve()
        cr.clip_preserve()
        cr.set_source_rgba(*C.CAPSULA_BORDE)
        cr.set_line_width(2)
        cr.stroke()
        cr.reset_clip()
        return
    if it["tipo"] == "ws":
        if it["activo"]:
            col, w = C.WS_ACTIVO, M.WS_ACT_W
        else:
            col, w = (C.WS_LLENO, M.WS_PUNTO) if it["ocupado"] else (C.WS_VACIO, M.WS_VACIO)
        x, h = it["x"] + (it["w"] - w) / 2, min(w, M.WS_PUNTO)
        _pastilla(cr, x, cy - h / 2, w, h)
        cr.set_source_rgba(*col)
        cr.fill()
        return
    esc = ui.get("escala")
    if esc and esc[0] == it["id"] and esc[1] != 1.0:        # feedback al pulsar: el botón se achica a 0,97 y vuelve
        cr.translate(it["x"] + it["w"] / 2, cy)
        cr.scale(esc[1], esc[1])
        cr.translate(-(it["x"] + it["w"] / 2), -cy)
    # btn: fondo por estado (menú abierto > presionado > hover); el hover aparece y se va con fundido (anim.nivel)
    abierto = bool(est.get("menu") == it.get("menu") and it.get("menu"))
    apretado = ui.get("presionado") == it["id"]
    k = anim.nivel(("b", it["id"]), ui.get("hover") == it["id"] and not abierto and not apretado)
    if abierto:
        fondo = C.SEL
    elif apretado:
        fondo = C.PRESS
    elif k > 0.002:
        fondo = C.HOVER[:3] + (C.HOVER[3] * k,)
    else:
        fondo = None
    if fondo:
        _pastilla(cr, it["x"], it["y"], it["w"], it["h"], M.R_HOVER)
        cr.set_source_rgba(*fondo)
        cr.fill()
    if it.get("chip"):
        return                              # la tapa y el eq se dibujan en la capa viva (dibujar_chip)
    col = C.TEXTO_BARRA
    ic, x = M.ICONO_BARRA, it["x"]
    solo_icono = "texto" not in it
    if it["id"] == "fecha":
        col = C.FECHA_BARRA
    if it.get("bateria"):
        b = est["bateria"]
        pad = (it["w"] - iconos.ancho_bateria(ic) - M.GAP_GLIFO - ancho_valor(cr, it["texto"])) / 2
        carga = bool(b.get("cargando"))
        rell = C.OK if carga else (C.PELIGRO if b["pct"] <= 20 else None)
        iconos.dibujar_bateria(cr, round(x + pad), cy - ic / 2, ic, b["pct"], col, rell, rayo=carga)
        _texto_rueda(cr, it, x + pad + iconos.ancho_bateria(ic) + M.GAP_GLIFO, cy, col)
        return
    if it.get("icono"):
        nombre, nivel, col = _glifo_pieza(it, est)
        if solo_icono:
            ix = x + (it["w"] - ic) / 2
        else:
            ix = x + (it["w"] - ic - M.GAP_GLIFO - ancho_valor(cr, it["texto"])) / 2
        ix, iy = round(ix), round(cy - ic / 2)
        if it.get("badge"):
            _campana_con_insignia(cr, it, ix, iy, ic)
        else:
            iconos.glifo(cr, nombre, ix, iy, ic, col, nivel)
        if not solo_icono:
            _texto_rueda(cr, it, ix + ic + M.GAP_GLIFO, cy, col)
    elif not solo_icono:
        _texto_rueda(cr, it, x + (it["w"] - (_ancho(cr, it["texto"], *_estilo(it["id"])))) / 2, cy, col)


_ULT = [None]       # último datos_fila: lo usa vozlexa.rect_boton para ubicar el botón en el grupo centrado


def datos_fila(est):
    """Estado para voz_isla.dibujar_fila: Nudo + Lexa Agent + ticker + botón charla (motor existente)."""
    tk = est.get("ticker") or []
    dnd = ticker_dnd(est)
    if dnd:
        tk = [dnd]                  # con No molestar el ticker solo dice cuántos avisos se guardaron
    datos = {}
    if tk:
        datos["proximo_evento"] = tk[0]
        if len(tk) > 1:
            datos["ventana_activa"] = tk[1]
    estado, charla = est.get("estado_lexa", "apagada"), est.get("charla", "off")
    if est.get("oido"):                 # el oído prendido se refleja en el Nudo (respira) y en el punto; el botón Charla es solo del modo charla
        if estado == "apagada":
            estado = "oido"
    return {"estado": estado, "charla": charla, "datos": datos,
            "nivel_mic": est.get("nivel_mic", 0.0),
            "capsula_lexa": (est.get("panel") or {}).get("h", 0) > 1, "oido": bool(est.get("oido")),
            "hay_texto": bool(tk) or bool(est.get("linea_isla") or est.get("ticker_fijo")),
            "chip_w": M.CHIP_W if (est.get("musica") or {}).get("presente") else 0}


# lo que cambia a cada rato y NO afecta a la capa estática (vidrio, botones): no invalida su caché
VOLATIL = ("ticker", "panel", "voz", "estado_lexa", "charla", "ticker_fijo", "linea_isla", "nivel_mic", "musica", "oido")


class _TickerFijo:
    """Con la voz activa el centro de la barra dice una sola cosa (el `tk` de la escena), sin rotar.
    voz_isla.dibujar_fila arma su texto con _textos_rotativos: se reemplaza solo mientras se dibuja la fila."""

    def __init__(self, texto):
        self.texto = texto

    def __enter__(self):
        import voz_isla
        self.mod, self.orig = voz_isla, voz_isla._textos_rotativos
        if self.texto:
            voz_isla._textos_rotativos = lambda estado: [self.texto]

    def __exit__(self, *a):
        self.mod._textos_rotativos = self.orig


class _ReservaChip:
    """El chip de música ocupa el final del ticker: se acota el ancho de cada texto del ticker para que termine (con
    elipsis) antes de `limite` (x absoluta). Reemplaza solo mientras se dibuja la fila el _ticker_item de voz_isla."""

    def __init__(self, limite):
        self.limite = limite

    def __enter__(self):
        import voz_isla
        self.mod, self.orig = voz_isla, voz_isla._ticker_item
        if self.limite is not None:
            orig, lim = self.orig, self.limite
            voz_isla._ticker_item = lambda cr, s, x, base, ancho, alfa: orig(cr, s, x, base, min(ancho, lim - x), alfa)

    def __exit__(self, *a):
        self.mod._ticker_item = self.orig


WS_DUR = 0.38          # s: la pastilla del escritorio activo viaja al nuevo


def _ease_out(u):
    return 1 - (1 - u) ** 3


def _ease_io(u):
    return 4 * u ** 3 if u < .5 else 1 - (-2 * u + 2) ** 3 / 2


def sin_animacion():
    return os.environ.get("LEXA_SIN_ANIMACION") == "1"


def _diametro_par(d):
    """El diámetro del punto chico en píxeles enteros y con la misma paridad que el grande: comparten el centro y los dos quedan
    nítidos."""
    e = forma.ESCALA[0]
    n = round(d * e)
    return (n + (round(M.WS_PUNTO * e) - n) % 2) / e


class Escritorios:
    """Puntos de escritorios + pastilla del activo, animados (el borde de adelante sale
    primero y el de atrás lo alcanza). Los puntos se corren suave a su lugar nuevo y los que aparecen/se van funden."""

    def __init__(self):
        self.obj, self.desde, self.t0 = None, None, 0.0
        self.bordes = self.sale = None                    # la pastilla: centro de cada punta ahora, y al empezar el viaje

    @staticmethod
    def _foto(items):
        cy = None
        d = {}
        for it in items:
            cy = it["y"] + it["h"] / 2
            d[it["n"]] = (it["x"] + it["w"] / 2, bool(it["activo"]), bool(it["ocupado"]))
        return d, cy

    def animando(self):
        return self.obj is not None and time.monotonic() - self.t0 < WS_DUR

    def _actual(self, u):
        """Foto interpolada (para arrancar una animación nueva desde donde va la vieja)."""
        if self.desde is None or u >= 1:
            return self.obj
        out = {}
        for n, (c, a, o) in self.obj.items():
            c0 = self.desde.get(n, (c,))[0]
            out[n] = (c0 + (c - c0) * _ease_io(u), a, o)
        return out

    def dibujar(self, cr, items):
        if not items:
            return
        foto, cy = self._foto(items)
        ahora = time.monotonic()
        if self.obj is None or sin_animacion():
            self.obj, self.desde, self.t0 = foto, None, ahora - WS_DUR
        elif foto != self.obj:
            u0 = min(1.0, (ahora - self.t0) / WS_DUR)
            self.desde, self.obj, self.t0 = self._actual(u0) or foto, foto, ahora
            self.sale = self.bordes                       # si cambia a mitad de camino, la pastilla sigue desde donde está
            M.ANIM_HASTA[0] = max(M.ANIM_HASTA[0], ahora + WS_DUR + .05)
        u = min(1.0, (ahora - self.t0) / WS_DUR)
        desde = self.desde if (self.desde and u < 1) else self.obj
        e = _ease_io(u)
        r = M.WS_PUNTO / 2
        fijo = u >= 1                                     # quietos, los bordes caen en píxeles enteros: puntos nítidos
        cy = forma.a_pixel(cy - r) + r
        chico = _diametro_par(M.WS_VACIO)
        # puntos (todos menos el activo); los que aparecen o se van funden
        for n in sorted(set(self.obj) | set(desde)):
            if n in self.obj:
                c1, a1, o1 = self.obj[n]
                c0 = desde.get(n, (c1,))[0]
                alfa = 1.0 if n in desde else e
            else:
                c0, _a, o1 = desde[n]
                c1, a1, alfa = c0, False, 1 - e
            if a1 and alfa >= 1:
                continue                                  # el activo lo pinta la pastilla
            k = anim.nivel(("ws", n), bool(o1), .25, .25)          # un escritorio que se ocupa crece y se aclara
            rp = (chico + (M.WS_PUNTO - chico) * k) / 2
            c = c0 + (c1 - c0) * e
            c = forma.a_pixel(c - rp) + rp if fijo else c
            cr.new_path()
            cr.arc(c, cy, rp, 0, 2 * math.pi)
            cr.set_source_rgba(1, 1, 1, (C.WS_VACIO[3] + (C.WS_LLENO[3] - C.WS_VACIO[3]) * k) * alfa)
            cr.fill()
        # pastilla del activo: dos bordes con curvas distintas -> se estira en el viaje y llega redonda
        act1 = next((c for c, a, _o in self.obj.values() if a), None)
        if act1 is None:
            self.bordes = None
            return
        i0, d0 = self.sale if self.sale and not fijo else (act1, act1)
        hw = M.WS_ACT_W / 2
        rapido = _ease_out(min(1.0, u * 1.4))
        ui, ud = (e, rapido) if act1 >= (i0 + d0) / 2 else (rapido, e)
        izq, der = i0 + (act1 - i0) * ui, d0 + (act1 - d0) * ud
        if fijo:
            izq = der = forma.a_pixel(act1 - hw) + hw
        self.bordes = izq, der
        _pastilla(cr, izq - hw, cy - r, (der - izq) + 2 * hw, M.WS_PUNTO)
        cr.set_source_rgba(*C.WS_ACTIVO)
        cr.fill()


_N_BARRA = [0]


def lienzo(w, h, esc=1.0):
    """Superficie de w x h px lógicos guardada a la resolución real de la pantalla (`esc`): se dibuja con las mismas
    coordenadas de siempre y llega a la pantalla píxel a píxel. A 1x en una pantalla de 1,5 se estiraba y se veía borrosa."""
    sf = cairo.ImageSurface(cairo.FORMAT_ARGB32, math.ceil(w * esc), math.ceil(h * esc))
    if esc != 1.0:
        sf.set_device_scale(esc, esc)
    return sf


class Barra:
    """Pinta la barra. Cachea (ImageSurface) todo lo estático (sombra, vidrio, botones) y repinta cada
    cuadro solo la fila de Lexa (Nudo girando, ticker). Funciona sobre cualquier cairo.Context."""

    def __init__(self, prueba=False):
        self.prueba = prueba
        self.escala = forma.ESCALA[0]           # px físicos por px lógico de las capas guardadas
        self._capa = None
        self._clave = None
        self._pz, self._pz_ck = None, None      # capa de piezas (botones, cápsula, workspaces), aparte de la forma del panel
        self._alto, self._alto_sucio = M.SUPERFICIE_H, 0
        self._sombra = None     # (pw, ph, cx) de la última sombra calculada
        self._sombra_sf = None  # sombra ya compuesta a tamaño completo para self._sombra_k (evita reescalar la máscara en cada cuadro)
        self._sombra_k = None
        self._sombra_z = []     # rectángulos de esa superficie que tienen sombra
        self._items_clave, self._items = None, None    # disposición de la barra: no depende de la forma del panel
        self._fin_clave, self._fin = None, M.FILA_X + M.FILA_W
        self._ws = Escritorios()
        _N_BARRA[0] += 1
        self._n = _N_BARRA[0]

    def items(self, est, cr=None):
        cr = cr or _scratch()
        return disposicion(est, _Medidor(cr))

    def poner_escala(self, esc):
        """Escala real de la pantalla: si cambió (otro monitor, otro zoom), las capas se rehacen a esa resolución."""
        esc = min(4.0, max(1.0, float(esc or 1.0)))
        if esc != self.escala or forma.ESCALA[0] != esc:
            forma.ESCALA[0] = self.escala = esc
            self._capa = self._clave = self._pz = self._items_clave = self._sombra_sf = self._sombra_k = None
            self._alto_sucio = 0

    def _sombra_compuesta(self, sp):
        """Sombra completa (sin recorte) para la forma de reposo `sp`, cacheada: el `mask` bilineal sobre toda la superficie
        costaba ~19 ms por cuadro y se repetía en cada cuadro de la animación del panel."""
        if self._sombra_k != sp:
            if self._sombra_sf is None:
                self._sombra_sf, self._sombra_z = lienzo(M.SUPERFICIE_W, M.SUPERFICIE_H, self.escala), []
            cr, zonas = cairo.Context(self._sombra_sf), forma.zonas_sombra(*sp)
            for r in self._sombra_z + zonas:          # solo donde había sombra y donde va a haber: el resto ya es transparente
                cr.rectangle(*r)
            cr.clip()
            forma.pintar_sombra(cr, *sp)
            self._sombra_z, self._sombra_k = zonas, sp
        return self._sombra_sf

    def _capa_pieza(self, est, est_sin, ui, cr_medida):
        """Capa con solo las piezas de la barra (botones, cápsula, workspaces): no depende de la forma del panel, así que
        no se repinta mientras el panel se anima (antes se rehacía entera, 1920 x 1014, en cada cuadro)."""
        # hay_texto mueve el chip de música (su fondo de hover / menú abierto vive en esta capa) aunque ticker sea volátil
        ck = repr((bool((est.get("musica") or {}).get("presente")), datos_fila(est)["hay_texto"], sorted(est_sin.items(), key=lambda kv: kv[0]), sorted(ui.items())))
        if ck != self._items_clave or self._pz is None:
            self._items, self._items_clave = self.items(est, cr_medida), ck
            self._pz = lienzo(M.SUPERFICIE_W, M.ALTO_PIEZAS, self.escala)
            cr = cairo.Context(self._pz)
            for it in self._items:
                if it["id"] == ui.get("_aparte") or it["id"] in ui.get("_vivos", ()):   # pulsado / hover o número en movimiento:
                    continue                                                                # se pintan en la capa viva
                if it["tipo"] == "ws":                 # los escritorios van en la capa viva (se deslizan)
                    continue
                cr.save()
                _pintar_pieza(cr, it, est, ui)
                cr.restore()
            self._pz_ck = ck
        return self._pz

    def _capa_estatica(self, est, ui, pw, ph, cx, animando):
        if animando and self._sombra:
            sp = self._sombra
        else:
            sp = (round(pw), round(ph), round(cx))
            self._sombra = sp
        est_sin = {k: v for k, v in est.items() if k not in VOLATIL}
        clave = repr((bool((est.get("musica") or {}).get("presente")), datos_fila(est)["hay_texto"], sorted(est_sin.items(), key=lambda kv: kv[0]), sorted(ui.items()), round(pw, 1), round(ph, 1), round(cx, 1), sp,
                      bool(animando) and self.escala != 1.0))       # al frenar se rehace una vez, con los bordes ajustados al píxel
        if clave != self._clave:
            if self._capa is None:
                self._capa = lienzo(M.SUPERFICIE_W, M.SUPERFICIE_H, self.escala)
            sf = self._capa
            cr = cairo.Context(sf)
            if not animando:
                pw, ph, cx = forma.nitida(pw, ph, cx)
            # solo se rehacen las filas que pueden tener sombra o vidrio (barra + panel + sombra); lo de abajo queda transparente
            hr = min(M.SUPERFICIE_H, -(-int(M.YB + max(ph, sp[1]) + M.SOMBRA_H + 4) // 32) * 32)
            hlimpio = max(hr, self._alto_sucio)
            self._alto_sucio = hr
            self._alto = hr
            opaco = C.vidrio(self.prueba)[3] >= 1
            y0 = hr if opaco else 0                   # lo que tapa la sombra no hace falta limpiarlo antes
            if hlimpio > y0:
                cr.save()
                cr.set_operator(cairo.OPERATOR_CLEAR)
                cr.rectangle(0, y0, M.SUPERFICIE_W, hlimpio - y0)
                cr.fill()
                cr.restore()
            cr.save()
            if opaco:                                 # vidrio negro pleno: tapa la sombra, no hay nada que recortar (copia directa)
                cr.rectangle(0, 0, M.SUPERFICIE_W, hr)
            else:
                # la sombra solo va FUERA de la forma: así no oscurece el vidrio ni el desenfoque de Hyprland
                forma.camino(cr, pw, ph, cx)          # (camino empieza un trazado nuevo: el rectángulo va después)
                cr.rectangle(0, 0, M.SUPERFICIE_W, hr)
                cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
            cr.clip()
            cr.set_source_surface(self._sombra_compuesta(sp), 0, 0)
            # SOURCE (la zona ya está limpia): con OVER, cairo redondea distinto sobre una capa nueva que sobre una
            # limpiada y la capa reutilizada difería en 1 de alfa (se notó al marcar más la sombra)
            cr.set_operator(cairo.OPERATOR_SOURCE)
            cr.paint()
            cr.restore()
            forma.pintar_vidrio(cr, pw, ph, cx, self.prueba)
            # las piezas van en su propia capa (cambia solo con est/ui, no con la forma del panel)
            cr.set_source_surface(self._capa_pieza(est, est_sin, ui, cr), 0, 0)
            cr.rectangle(0, 0, M.SUPERFICIE_W, M.ALTO_PIEZAS)
            cr.fill()
            self._clave = clave
        return self._capa

    def dibujar(self, cr, est, t=0.0, ui=None, pw=M.PW0, ph=0.0, cx=M.CX, animando=False, contenido=None):
        """Un cuadro completo sobre cr (superficie 1920 x 1014, fondo transparente). `contenido(cr, cx, pw, ph)`
        pinta lo que va dentro del panel (avisos, menús) encima del vidrio."""
        import voz_isla
        ui = ui or {}
        esc = ui.get("escala")
        pulsado = esc is not None and esc[1] != 1.0
        if "escala" in ui:
            # la escala cambia en cada cuadro del pulso: fuera de la clave de las capas (si no, se rehacían enteras en cada
            # cuadro, justo mientras se abre el menú); el botón pulsado se saca de la capa y se pinta aparte, abajo
            ui = {k: v for k, v in ui.items() if k != "escala"}
            if pulsado:
                ui["_aparte"] = esc[0]
        anim.ESPACIO[0] = ("barra", self._n)           # cada Barra lleva sus propias transiciones (las pruebas crean varias)
        vivos = tuple(sorted(k[1] for k in anim.activos(anim.ESPACIO[0]) if isinstance(k, tuple) and k[0] == "b"))
        if vivos:
            ui = dict(ui, _vivos=vivos)
        capa = self._capa_estatica(est, ui, pw, ph, cx, animando)
        if self._fin_clave != self._clave:              # capa cacheada: el fin de la fila es el de esa disposición
            self._fin_clave, self._fin = self._clave, fin_fila()
        _FIN_FILA[0] = self._fin
        cr.save()
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_surface(capa, 0, 0)
        cr.rectangle(0, 0, M.SUPERFICIE_W, self._alto)      # el resto de la capa está vacío
        cr.fill()
        cr.restore()
        for it in (self._items or ()):
            if it["id"] in vivos and not (pulsado and it["id"] == esc[0]):
                cr.save()
                _pintar_pieza(cr, it, est, ui)
                cr.restore()
        if pulsado:
            it = next((i for i in (self._items or ()) if i["id"] == esc[0]), None)
            if it is not None:
                cr.save()
                _pintar_pieza(cr, it, est, dict(ui, escala=esc))
                cr.restore()
        self._ws.dibujar(cr, [i for i in (self._items or ()) if i["tipo"] == "ws"])
        _ULT[0] = datos_fila(est)
        ch = rect_chip(est, cr)
        with _TickerFijo(est.get("linea_isla") or est.get("ticker_fijo")), _ReservaChip(ch[0] - voz_isla.S(12) if ch else None):
            voz_isla.dibujar_fila(cr, datos_fila(est), t, ox=M.FILA_X, oy=M.Y0, ancho=fin_fila() - M.FILA_X, alto=M.BARRA_H)
        if ch:
            dibujar_chip(cr, est, t)
        if contenido is not None and ph >= 1:
            contenido(cr, cx, pw, ph)


_SCRATCH = []


def _scratch():
    if not _SCRATCH:
        _SCRATCH.append(cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 8, 8)))
    return _SCRATCH[0]


def render_png(ruta, est, t=1.0, ui=None, pw=M.PW0, ph=0.0, cx=M.CX, prueba=True, alto=None, contenido=None):
    """Renderiza la barra a PNG con cairo puro. Devuelve la superficie. Sin GTK, sin pantalla. Con forma.ESCALA en 1,5
    (`--escala 1.5`) sale con los mismos píxeles que se ven en la pantalla."""
    sf = lienzo(M.SUPERFICIE_W, alto or M.SUPERFICIE_H, forma.ESCALA[0])
    cr = cairo.Context(sf)
    Barra(prueba).dibujar(cr, est, t, ui, pw, ph, cx, contenido=contenido)
    sf.write_to_png(ruta)
    return sf
