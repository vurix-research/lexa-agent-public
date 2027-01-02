"""Centro de control (ancla = RAM): arriba el rendimiento en tres anillos (memoria, procesador y temperatura, leídos de /proc y
/sys), después Wi-Fi, Bluetooth, No molestar y Modo clase, y al final Pantalla (brightnessctl, con Luz nocturna por hyprsunset)
y Sonido (wpctl). Una fuente que falta deja su mosaico sin zona ('No disponible') u oculta su control: nunca un aviso suelto."""
from .. import colores as C, estado as E, medidas as M, piezas as P, widgets as W
from ..fuentes import menus as D
from .audio import SINK, aparato

NOMBRE, ANCHO = "control", M.MENUS["control"][0]
BRILLO_MIN = 5          # nunca dejar la pantalla en negro desde el deslizador
LUZ_CMD = ["hyprsunset", "-t", "4500"]


def fixture():
    return dict(E.cargar_fixture("control"), _aviso="")


def cargar(io=None, dnd=False):
    d = D.cargar_control(dnd)
    faltan = [k for k in ("brillo", "bt", "clase", "luz", "wifi") if d[k] is None]
    d["_aviso"] = ""                 # lo que falta se oculta o queda 'No disponible' en su tile (no hay texto suelto)
    if faltan:
        D.anotar_fixture("control", faltan)
    return d


def _gib(v):
    return f"{v:.1f}".replace(".", ",") if v is not None else "–"


def _nivel(v, atencion, alto):
    return P.ROJO if v >= alto else P.AMBAR if v >= atencion else P.VERDE


def _palabra(v, escala):
    return next(t for tope, t in escala if v < tope)


def medidores(s):
    """[(nombre, detalle, número, unidad, fracción, color)] de memoria, procesador y temperatura (solo lo que hay)."""
    s = s or {}
    out = []
    if s.get("ram_usada") is not None and s.get("ram_total"):
        f = s["ram_usada"] / s["ram_total"]
        out.append(("Memoria", f"{_gib(s['ram_usada'])} de {round(s['ram_total'])} GB", round(100 * f), "%", f, _nivel(100 * f, 75, 90)))
    if s.get("cpu") is not None:
        c = s["cpu"]
        out.append(("Procesador", _palabra(c, ((35, "Tranquilo"), (75, "Trabajando"), (999, "A tope"))), c, "%", c / 100.0, _nivel(c, 75, 90)))
    if s.get("temp") is not None:
        t = s["temp"]
        out.append(("Temperatura", _palabra(t, ((55, "Fresca"), (75, "Normal"), (88, "Alta"), (999, "Muy alta"))), t, "°", t / 100.0, _nivel(t, 75, 88)))
    return out


ANILLO_R, ANILLO_G, MOSAICO_H = 34, 7, 62


def _rendimiento(L, ms):
    """Tarjeta de arriba: un anillo por medida, verde si está bien, ámbar si exige y rojo si está al límite."""
    ht, hc = P.alto(L.cr, P.T_CHICO, 500), P.alto(L.cr, P.T_CHICO)
    d = 2 * ANILLO_R + ANILLO_G

    def fn(cr, ui, x, y, w):
        a = w / len(ms)
        for i, (nombre, detalle, num, uni, frac, col) in enumerate(ms):
            cx, cy = x + a * (i + .5), y + 16 + d / 2
            P.anillo(cr, cx, cy, ANILLO_R, ANILLO_G, frac, col)
            an = P.ancho_grande(cr, num, 24, uni, 14)
            sup = 14 if uni == "%" else 24
            P.grande(cr, num, cx - an / 2 + (2 if uni == "°" else 0), cy + 8.5, 24, unidad=uni, pxu=sup)
            for t, yt, c, p_ in ((nombre, y + 16 + d + 10, C.TEXTO_C, 500), (detalle, y + 17 + d + 10 + ht, C.C3, 400)):
                tw = min(a, W.medir(cr, t, P.T_CHICO, p_)[0])
                W.texto(cr, t, cx - tw / 2, yt, P.T_CHICO, c, p_, tw + 2)
    P.tarjeta(L, 16 + d + 10 + ht + 1 + hc + 14, fn)


def _mosaicos(L, izq, der):
    """Wi-Fi y Bluetooth en una tarjeta; No molestar y Modo clase, cada uno en la suya."""
    x0, w0, y0 = L.xi, L.wi, L.y
    h = 2 * MOSAICO_H + P.GAP
    wi = round(w0 * .54)
    xd, wd = x0 + wi + P.GAP, w0 - wi - P.GAP
    lugar = [(t, x0, k * (MOSAICO_H + P.GAP / 2), wi, MOSAICO_H + P.GAP / 2) for k, t in enumerate(izq)]
    lugar += [(t, xd, k * (MOSAICO_H + P.GAP), wd, MOSAICO_H) for k, t in enumerate(der)]
    for t, x, dy, w, ht in lugar:
        if not t["deshab"]:
            L.zona(t["id"], "tile", (x, y0 + dy, w, ht))

    def dibujo(cr, _m, ui, y):
        P.lleno(cr, x0, y, wi, h, P.RADIO, P.TARJETA)
        for t, x, dy, w, ht in lugar:
            suelto = x == xd
            if suelto:
                P.lleno(cr, x, y + dy, w, ht, P.RADIO, P.TARJETA)
            m = 0 if suelto else 5
            r = P.RADIO - m
            P.realce(cr, x + m, y + dy + m, w - 2 * m, ht - 2 * m, r, ui.get("hover") == t["id"])
            d = P.CIRC
            P.boton_circulo(cr, x + 13 + d / 2, y + dy + ht / 2, t["icono"], t["on"], d, t["deshab"], clave=t["id"])
            xt = x + 13 + d + 10
            P.dos_renglones(cr, xt, y + dy + ht / 2, x + w - xt - 8, t["titulo"], t["sub"], col=C.C3 if t["deshab"] else C.TEXTO_C)
            if ui.get("foco") == t["id"]:
                W.anillo_foco(cr, x + m, y + dy + m, w - 2 * m, ht - 2 * m, r)
    L.bloque(h, dibujo, P.GAP)


def _pantalla(L, brillo, luz):
    """Brillo con el botón de Luz nocturna en el mismo renglón del título."""
    et, gl, hp = "Luz nocturna", "luna", 28
    if luz is not None:
        an = P.ancho_pildora(L.cr, et, gl)
        L.zona("luz", "tile", (L.xi + L.wi - P.DENTRO + 4 - an, L.y + 11, an, hp))
    P.tarjeta_deslizador(L, "brillo", "Pantalla", brillo, "sol", "" if luz is not None else None)
    if luz is not None:
        y, h, fn = L.bloques.pop()
        xr = L.xi + L.wi - P.DENTRO + 4

        def con_luz(cr, m, ui, y):
            fn(cr, m, ui, y)
            P.pildora(cr, xr, y + 11, hp, et, gl, bool(luz), ui.get("hover") == "luz", ui.get("foco") == "luz", der=True)
        L.bloques.append((y, h, con_luz))


def construir(datos, ahora=None, cr=None):
    L = P.abrir(NOMBRE, cr)
    vol = datos.get("vol") or {"pct": 0, "mute": False}
    ms = medidores(datos.get("sistema"))
    if ms:
        _rendimiento(L, ms)

    def t(id_, icono, titulo, clave, sub_on, sub_off):
        v = datos.get(clave)
        return {"id": id_, "icono": icono, "titulo": titulo, "on": bool(v), "deshab": v is None,
                "sub": "No disponible" if v is None else (sub_on if v else sub_off)}
    _mosaicos(L, (t("wifi", "wifi", "Wi-Fi", "wifi", datos.get("red") or "Activado", "Apagado"),
                  t("bt", "bt", "Bluetooth", "bt", datos.get("bt_disp") or "Activado", "Apagado")),
              (t("dnd", "luna", "No molestar", "dnd", "Activado", "Apagado"), t("clase", "clase", "Modo clase", "clase", "Sin voz", "Apagado")))
    if datos.get("brillo") is not None:
        _pantalla(L, datos["brillo"], datos.get("luz"))
    v = 0 if vol["mute"] else vol["pct"]
    P.tarjeta_deslizador(L, "vol", "Sonido", v, "parlante", "Silencio" if vol["mute"] else
                         aparato({"nombre": datos["salida"]})[1] if datos.get("salida") else None, v)
    return L.fin()


def reducir(datos, accion, io):
    d = dict(datos)
    i = accion["id"]
    if i == "wifi" and d.get("wifi") is not None:
        d["wifi"] = not d["wifi"]
        io.run(["nmcli", "radio", "wifi", "on" if d["wifi"] else "off"])
    elif i == "bt" and d.get("bt") is not None:
        d["bt"] = not d["bt"]
        io.run(["bluetoothctl", "power", "on" if d["bt"] else "off"])
    elif i == "dnd":
        d["dnd"] = not d.get("dnd")
        io.dnd(d["dnd"])
    elif i == "clase" and d.get("clase") is not None:
        d["clase"] = not d["clase"]
        p = io.script("voz-modo-clase")
        if p:
            io.run([p, "on" if d["clase"] else "off"], timeout=10)
    elif i == "luz" and d.get("luz") is not None:
        d["luz"] = not d["luz"]
        if d["luz"]:
            io.lanzar(LUZ_CMD)
        else:
            io.run(["pkill", "-x", "hyprsunset"])
    elif i == "mute":
        v = dict(d.get("vol") or {"pct": 0})
        v["mute"] = not v.get("mute")
        d["vol"] = v
        io.run(["wpctl", "set-mute", SINK, "toggle"])
    elif i == "brillo" and "valor" in accion and d.get("brillo") is not None:
        d["brillo"] = max(BRILLO_MIN, min(100, int(accion["valor"])))
        io.run(["brightnessctl", "set", f"{d['brillo']}%"])
    elif i == "vol" and "valor" in accion:
        v = max(0, min(100, int(accion["valor"])))
        d["vol"] = {"pct": v, "mute": False}
        io.run(["wpctl", "set-volume", "-l", "1.0", SINK, f"{v}%"])
    return d
