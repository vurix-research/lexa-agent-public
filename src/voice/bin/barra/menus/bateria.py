"""Panel Batería (ancla = batería), corto a propósito (antes era muy largo): porcentaje, qué falta, las
últimas 24 horas, el modo de energía (Ahorro / Equilibrado / Rendimiento) y lo que más gasta con su ícono.
Fuente: UPower DisplayDevice (`upower -i`), powerprofilesctl y el historial propio que Lexa anota en cada cambio (~/.local/state/lexa/bateria.jsonl). Acción: powerprofilesctl set <perfil>."""
import math
import time

from .. import apps_indice as AI, colores as C, estado as E, iconos, medidas as M, piezas as P, widgets as W
from ..fuentes import menus as D

NOMBRE, ANCHO = "bateria", M.MENUS["bateria"][0]
BARRAS_H = 42
ETIQ = {"power-saver": "Ahorro", "balanced": "Equilibrado", "performance": "Rendimiento"}
ESTADOS = {"charging": "Cargando", "discharging": "Descargando", "fully-charged": "Carga completa", "pending-charge": "Pendiente de carga",
           "pending-discharge": "En espera", "empty": "Vacía", "unknown": "Sin datos"}


def _ts(ahora):
    """datetime local -> epoch (el reloj de prueba es un datetime fijo); sin él, el reloj real."""
    return time.mktime(ahora.timetuple()) if ahora is not None else time.time()


def fixture(ahora=None):
    d = E.cargar_fixture("bateria")
    ahora_ts = _ts(ahora)
    d["historial"] = [{"ts": ahora_ts - 3600 * p["hace_h"], "pct": p["pct"], "cargando": p["cargando"]} for p in d["historial"]]
    d["_aviso"] = ""
    return d


def cargar(io=None):
    d = D.cargar_bateria()
    if d is None:
        D.anotar_fixture("bateria", "upower")
        return dict(fixture(), _aviso="Datos de ejemplo: UPower no responde")
    d["_aviso"] = ""
    return d


def texto_estado(d):
    est = ESTADOS.get(d.get("estado", "unknown"), "Sin datos")
    rest = d.get("restante")
    if rest and d.get("estado") == "discharging":
        return f"{est} · {rest} restantes"
    if rest and d.get("estado") == "charging":
        return f"{est} · {rest} para llenarse"
    return est


def puntos_grafico(hist, ahora_ts, w, h):
    """Historial -> polilínea (x, y) en un rectángulo w×h: eje x = últimas 24 h, eje y = 0..100 %."""
    pts = sorted((p for p in hist if ahora_ts - 86400 <= p["ts"] <= ahora_ts + 60), key=lambda p: p["ts"])
    return [(w * (1 - (ahora_ts - p["ts"]) / 86400.0), h * (1 - p["pct"] / 100.0)) for p in pts]


def barras_24h(hist, ahora_ts):
    """Historial -> 24 barras horarias (de hace 24 h a ahora): [(pct o None, cargando)]. Cada hora toma la última
    lectura de esa hora; si no hubo, arrastra la anterior (el nivel no cambió). Antes del primer dato: None."""
    pts = sorted((p for p in hist if p["ts"] <= ahora_ts + 60), key=lambda p: p["ts"])
    out, k, ult = [], 0, None
    for i in range(24):
        fin = ahora_ts - 86400 + (i + 1) * 3600
        carg = False
        while k < len(pts) and pts[k]["ts"] <= fin:
            if pts[k]["ts"] > fin - 3600 and pts[k]["cargando"]:
                carg = True
            ult = pts[k]
            k += 1
        out.append((ult["pct"] if ult else None, carg or bool(ult and ult["cargando"] and ult["ts"] > fin - 3600)))
    return out


def _vatios(w):
    return f"{w:.0f} W" if w >= 10 else f"{w:.1f} W".replace(".", ",").replace(",0 ", " ")


def _carga(d):
    """(texto principal, detalle) debajo del porcentaje: qué hace la batería y cuánto falta."""
    est, rest, w = d.get("estado", "unknown"), d.get("restante"), d.get("vatios") or 0
    consumo = _vatios(w) if w >= .5 else ""
    if est == "charging":
        return "Cargando" + (f" · lista en {rest}" if rest else ""), consumo
    if est == "discharging":
        return f"Quedan {rest}" if rest else "En uso", consumo
    return ESTADOS.get(est, "Sin datos"), ""


BAT_W, BAT_H = 66, 32


def _dibujo_bateria(cr, x, y, pct, col, rayo):
    """Batería grande de la tarjeta: cuerpo relleno, borne y rayo calado al cargar."""
    x, y, w, h = P.nitido(cr, x, y, BAT_W, BAT_H)
    cr.push_group()
    P.camino(cr, x + 1, y + 1, w - 2, h - 2, 9)                 # contorno, aire y carga, como la batería de iPhone
    cr.set_source_rgba(1, 1, 1, .36)
    cr.set_line_width(2)
    cr.stroke()
    cr.save()
    P.camino(cr, x + 4, y + 4, w - 8, h - 8, 5.5)
    cr.clip()
    cr.rectangle(x + 4, y + 4, max(4, (w - 8) * min(100, max(0, pct)) / 100), h - 8)
    cr.set_source_rgba(*col)
    cr.fill()
    cr.restore()
    cr.rectangle(x + w + 1.5, y, 6, h)                          # borne: media elipse con el lado plano hacia el cuerpo
    cr.save()
    cr.clip()
    cr.translate(x + w + 1.5, y + h / 2)
    cr.scale(4.5, 6.5)
    cr.arc(0, 0, 1, 0, 2 * math.pi)
    cr.restore()
    cr.set_source_rgba(1, 1, 1, .36)
    cr.fill()
    if rayo:
        s = 24
        iconos.calado(cr, iconos.RAYO, x + (w - s) / 2, y + (h - s) / 2, s, 2, C.BLANCO)
    cr.pop_group_to_source()
    cr.paint()


def _barras(cr, x, y, w, h, barras, bajo):
    """Últimas 24 horas: una barra por hora sobre su carril; verde mientras cargaba, la de ahora más clara."""
    n, aire = len(barras), 4
    a = (w - aire * (n - 1)) / n
    for i, (v, c) in enumerate(barras):
        bx = x + i * (a + aire)
        P.lleno(cr, bx, y, a, h, 3, (1, 1, 1, .06))
        if v is None:
            continue
        hb = max(4, h * v / 100.0)
        ult = i == n - 1
        col = C.con_alfa(P.VERDE[:3], 1 if ult else .72) if c else (P.ROJO if bajo and ult else (1, 1, 1, .92 if ult else .40))
        P.lleno(cr, bx, y + h - hb, a, hb, 3, col)


def construir(datos, ahora=None, cr=None):
    """Tres piezas cortas: la carga (porcentaje, qué falta y las últimas 24 horas), el modo de energía y lo que más gasta."""
    L = P.abrir(NOMBRE, cr)
    cr = L.cr
    pct = int(datos.get("pct", 0))
    carg = datos.get("estado") in ("charging", "fully-charged")
    bajo = pct <= 20 and not carg
    col = P.VERDE if carg else P.ROJO if bajo else C.TEXTO_C
    barras = barras_24h(datos.get("historial") or [], _ts(ahora))
    hay = any(v is not None for v, _ in barras)
    que, falta = _carga(datos)
    hg, ht, hc = 44, P.alto(cr, P.T_TXT, 500), P.alto(cr, P.T_CHICO)
    y_est = 14 + hg + 6
    y_bar = y_est + ht + 14
    h1 = (y_bar + BARRAS_H + 5 + hc if hay else y_est + ht) + 14

    def carga(cr, ui, x, y, w):
        P.grande(cr, pct, x, y + 14 + 38, 46, unidad="%")
        _dibujo_bateria(cr, x + w - BAT_W - 6, y + 14 + (hg - BAT_H) / 2, pct, col, datos.get("estado") == "charging")
        a = P.letra(cr, que, x, y + y_est, P.T_TXT, C.TEXTO_C, 500)
        if falta:
            P.letra(cr, falta, x + w, y + y_est, P.T_TXT, C.C3, 400, max(40, w - a - 12), der=True)
        if hay:
            _barras(cr, x, y + y_bar, w, BARRAS_H, barras, bajo)
            yt = y + y_bar + BARRAS_H + 5
            P.letra(cr, "Hace 24 h", x, yt, P.T_CHICO, C.C3)
            P.letra(cr, "Ahora", x + w, yt, P.T_CHICO, C.C3, der=True)
    P.tarjeta(L, h1, carga)

    perfiles = datos.get("perfiles") or []
    if perfiles:
        h, x0, w0 = 46, L.xi, L.wi
        sel = perfiles.index(datos["perfil"]) if datos.get("perfil") in perfiles else 0
        L.zona("perfil", "seg", (x0, L.y, w0, h), n=len(perfiles), sel=sel)
        L.bloque(h, lambda cr, m, ui, y: P.segmentado(cr, x0, y, w0, h, [ETIQ[p] for p in perfiles], sel,
                                                      foco=ui.get("foco") == "perfil", px=P.T_TXT), P.GAP)
    apps = (datos.get("apps") or [])[:3]
    if apps:
        d, sep = 32, 9

        def gasto(cr, ui, x, y, w):
            W.texto(cr, "Lo que más gasta", x, y + 13, P.T_CHICO, C.C3, 400, w)
            yi, a = y + 13 + hc + 11, w / 3
            for i, ap in enumerate(apps):
                P.logo(cr, AI.icono_de_app(ap["nombre"], ""), x + i * a, yi, d)
                P.dos_renglones(cr, x + i * a + d + sep, yi + d / 2, a - d - sep - 4, ap["nombre"], f"{ap['pct']} %", P.T_CHICO)
        P.tarjeta(L, 13 + hc + 11 + d + 15, gasto)
    if datos.get("_aviso"):
        P.aviso(L, datos["_aviso"])
    return L.fin()


def reducir(datos, accion, io):
    d = dict(datos)
    if accion["id"] == "perfil" and "valor" in accion:
        ps = d.get("perfiles") or []
        if 0 <= accion["valor"] < len(ps):
            if io.run(["powerprofilesctl", "set", ps[accion["valor"]]]):
                d["perfil"] = ps[accion["valor"]]
    return d
