"""Panel Sonido (ancla = volumen): el volumen, por dónde sale (con nombres que se entienden) y el micrófono.
Fuente: wpctl (get-volume / status). Acciones: wpctl set-volume / set-mute / set-default."""
from .. import colores as C, estado as E, medidas as M, piezas as P, widgets as W
from ..fuentes import menus as D

NOMBRE, ANCHO = "audio", M.MENUS["audio"][0]
SINK, SOURCE = "@DEFAULT_AUDIO_SINK@", "@DEFAULT_AUDIO_SOURCE@"


def fixture():
    return dict(E.cargar_fixture("audio"), _aviso="")


def cargar(io=None):
    d = D.cargar_audio()
    if d is None:
        D.anotar_fixture("audio", "wpctl")
        return dict(fixture(), _aviso="Datos de ejemplo: falta wpctl")
    d["_aviso"] = ""
    return d


def _defecto(lista):
    return next((x for x in lista if x["defecto"]), lista[0] if lista else None)


def icono_vol(pct, mute):
    return "volNo" if mute or pct <= 0 else ("volBajo" if pct < 34 else "vol")


def aparato(x):
    """(dibujo, nombre, detalle) para mostrar un dispositivo: «Parlantes» en vez de «Audio Coprocessor Speaker»."""
    nom = x.get("nombre") or ""
    n = nom.lower()
    bat = f" · {x['bateria']} %" if x.get("bateria") is not None else ""
    if x.get("bt"):
        suelto = any(k in n for k in ("speaker", "parlante", "altavoz", "flip", "charge", "boom", "soundlink"))
        return "parlante" if suelto else "auricular", nom, "Bluetooth" + bat
    if "hdmi" in n or "displayport" in n:
        return "pantalla", "Monitor", "HDMI"
    if any(k in n for k in ("mic", "micr")):
        return "mic", "Micrófono", "De la compu"
    if any(k in n for k in ("headphone", "headset", "auricular", "earpod", "airpod", "buds")):
        generico = any(k in n for k in ("coprocessor", "built-in", "controller", "auricular", "analog", "headphones", "headset"))
        return "auricular", "Auriculares" if generico else nom, ("Bluetooth" if "bluetooth" in n else "Con cable") + bat
    if any(k in n for k in ("speaker", "altavo", "parlante", "analog", "built-in", "internal")):
        return "laptop", "Parlantes", "De la compu"
    return "parlante", nom, None


def _filas(lista):
    """Los aparatos listos para dibujar; si dos quedan con el mismo nombre, el detalle los distingue con el nombre técnico."""
    f = [(x, *aparato(x)) for x in lista]
    nombres = [a[2] for a in f]
    return [(x, g, t, x["nombre"] if nombres.count(t) > 1 else d) for x, g, t, d in f]


def _lista(L, titulo, filas, pre):
    """Tarjeta con los aparatos para elegir: el que suena va encendido y con la tilde."""
    hc = P.alto(L.cr, P.T_CHICO)
    y0, x0, w0 = 13 + hc + 4, L.xi + P.DENTRO, L.wi - 2 * P.DENTRO
    for i, (x, *_r) in enumerate(filas):
        L.zona(f"{pre}:{x['id']}", "fila", (x0 - 8, L.y + y0 + i * P.FILA_H, w0 + 16, P.FILA_H))

    def fn(cr, ui, x, y, w):
        W.texto(cr, titulo, x, y + 13, P.T_CHICO, C.C3, 400, w)
        for i, (d, g, t, sub) in enumerate(filas):
            id_ = f"{pre}:{d['id']}"
            P.fila(cr, x, y + y0 + i * P.FILA_H, w, g, t, sub, d["defecto"], ui.get("hover") == id_, ui.get("foco") == id_, d["defecto"])
    P.tarjeta(L, y0 + len(filas) * P.FILA_H + 7, fn)


def construir(datos, ahora=None, cr=None):
    """El volumen, por dónde sale y el micrófono: una tarjeta para cada cosa."""
    L = P.abrir(NOMBRE, cr)
    sal, ent = datos.get("salidas") or [], datos.get("entradas") or []
    s, e = _defecto(sal), _defecto(ent)
    if s:
        v = 0 if s["mute"] else s["pct"]
        P.tarjeta_deslizador(L, "vol", "Volumen", v, "parlante", "Silencio" if s["mute"] else None, v)
        _lista(L, "Salida", _filas(sal), "sal")
    else:
        L.vacio("Sin dispositivo de salida")
    if e:
        P.tarjeta_deslizador(L, "mic", "Micrófono", 0 if e["mute"] else e["pct"], "mic", "Silencio" if e["mute"] else None)
        if len(ent) > 1:
            _lista(L, "Entrada", _filas(ent), "ent")
    if datos.get("_aviso"):
        P.aviso(L, datos["_aviso"])
    return L.fin()


def _poner(lista, pred, **kw):
    return [dict(x, **kw) if pred(x) else x for x in lista]


def reducir(datos, accion, io):
    d = dict(datos)
    i, sal, ent = accion["id"], d.get("salidas", []), d.get("entradas", [])
    s, e = _defecto(sal), _defecto(ent)
    if i == "vol" and s and "valor" in accion:
        v = max(0, min(100, int(accion["valor"])))
        d["salidas"] = _poner(sal, lambda x: x is s, pct=v, mute=False)
        io.run(["wpctl", "set-volume", "-l", "1.0", SINK, f"{v}%"])
    elif i == "mute" and s:
        d["salidas"] = _poner(sal, lambda x: x is s, mute=not s["mute"])
        io.run(["wpctl", "set-mute", SINK, "toggle"])
    elif i == "mic" and e and "valor" in accion:
        v = max(0, min(100, int(accion["valor"])))
        d["entradas"] = _poner(ent, lambda x: x is e, pct=v, mute=False)
        io.run(["wpctl", "set-volume", "-l", "1.0", SOURCE, f"{v}%"])
    elif i.startswith("sal:"):
        n = int(i[4:])
        d["salidas"] = _poner(sal, lambda x: True, defecto=False)
        d["salidas"] = _poner(d["salidas"], lambda x: x["id"] == n, defecto=True)
        io.run(["wpctl", "set-default", str(n)])
    elif i.startswith("ent:"):
        n = int(i[4:])
        d["entradas"] = _poner(ent, lambda x: True, defecto=False)
        d["entradas"] = _poner(d["entradas"], lambda x: x["id"] == n, defecto=True)
        io.run(["wpctl", "set-default", str(n)])
    return d
