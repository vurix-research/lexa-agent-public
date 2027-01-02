"""Panel Hoy (ancla = hora), como los widgets de iPhone: el clima, la agenda que queda por delante, las tareas y los
recordatorios. Fuentes: voz-clima --json, voz-agenda hoy --json, voz-tarea lista --json (caché 5 min)."""
import datetime
import re

from .. import colores as C, estado as E, iconos, medidas as M, piezas as P, widgets as W
from ..fuentes import menus as D
from .calendario import COLORES_EV, evento, lista_eventos

NOMBRE, ANCHO = "hoy", M.MENUS["hoy"][0]
MAX_AGENDA, MAX_TAREAS, MAX_RECORD = 3, 5, 3
COL_IZQ = 352
DIAS_LARGO = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
LLUVIA = C._c("#8FD3FF")                                    # celeste del Tiempo de Apple (lluvia probable)


def fixture():
    ag = E.cargar_fixture("agenda")["hoy"]
    return {"clima": E.cargar_fixture("clima"), "agenda": ag, "tareas": E.cargar_fixture("tareas"), "_aviso": ""}


def cargar(io=None):
    """Datos reales; lo que falte se completa con el fixture y se anota en `_aviso` (y en barra.log)."""
    d = D.cargar_hoy()
    fx, faltan = fixture(), []
    for k in ("clima", "agenda", "tareas"):
        if not d.get(k):
            d[k], _ = ({"eventos": []} if k == "agenda" else [] if k == "tareas" else {}), faltan.append(k)   # vacío, nunca de ejemplo
    d["_aviso"] = ""
    if faltan:
        D.anotar_fixture("hoy", faltan)
    return d


def eventos(datos):
    return D.normalizar_eventos(datos.get("agenda"))


def cuando_corto(iso, ahora):
    """'18:00' (hoy con hora) · 'hoy' · 'mañana 9:00' · '6/11' · '' (sin fecha)."""
    d = D.a_naive(iso) if iso else None
    if d is None:
        return "hoy" if iso == "" else ""
    hora = f"{d.hour}:{d.minute:02d}" if (d.hour or d.minute) else ""
    dias = (d.date() - ahora.date()).days
    if dias == 0:
        return f"{d.hour:02d}:{d.minute:02d}" if hora else "hoy"
    if dias == 1:
        return f"mañana {hora}".strip()
    return f"{d.day}/{d.month}" + (f" {hora}" if hora else "")


def partir_tareas(datos):
    lst = [t for t in (datos.get("tareas") or {}).get("tareas", []) if isinstance(t, dict) and t.get("texto")]
    rec = [t for t in lst if t.get("tipo") == "recordatorio"]
    tar = [t for t in lst if t.get("tipo") != "recordatorio"]
    tar = [t for t in tar if not t.get("hecha")] + [t for t in tar if t.get("hecha")]
    return tar, [t for t in rec if not t.get("hecha")]


def clima_de_frase(frase):
    """Cuando el clima llega solo como frase («En London hay 78°F (sensación 84°F). sin lluvia ahora. hoy entre 75 y 81°F.
    mañana 48–76°F, lluvia ~56%.»), saca los números para mostrar la tarjeta de siempre. {} si no la entiende."""
    f = str(frase or "")
    t = re.search(r"hay (-?\d+)\s*°", f)
    if not t:
        return {}
    d = {"temp": int(t[1])}
    h = re.search(r"hoy entre (-?\d+) y (-?\d+)", f)
    if h:
        d["min"], d["max"] = int(h[1]), int(h[2])
    c = re.search(r"\)?\.\s*([^.\d]+?) ahora\.", f)
    if c:
        d["cond"] = c[1].strip().capitalize()
    m = re.search(r"mañana (-?\d+)\s*[–-]\s*(-?\d+)\s*°[CF]?(?:, lluvia ~?(\d+)\s*%)?", f)
    if m:
        d["aviso"] = f"Mañana {m[1]}° a {m[2]}°" + (f", {m[3]} % de lluvia." if m[3] else ".")
    return d


# ------------------------------------------------------------------ clima
def _noche(h):
    try:
        return not 7 <= int(str(h).split(":")[0]) < 19
    except ValueError:
        return False


def tarjeta_clima(L, cl, ahora):
    """Como el widget de Clima de iPhone, pero sobre la tarjeta lisa de siempre (sin cielo de fondo: más limpio):
    la temperatura grande y las próximas horas con su dibujo."""
    cr = L.cr
    cd = cl.get("datos") or clima_de_frase(cl.get("frase"))
    cond = cd.get("cond") or ""
    dib = iconos.tiempo_de(cond, _noche(ahora.hour)) if cd else "nube"
    horas = (cd.get("horas") or [])[:6]
    w0 = L.wi
    hc, ht = P.alto(cr, P.T_CHICO), P.alto(cr, P.T_TXT, 600)
    det = cd.get("aviso") or ("" if cd else cl.get("frase") or "Clima no disponible")
    hd = W.medir(cr, det, P.T_CHICO, 400, w0 - 2 * P.DENTRO, 2)[1] if det else 0
    y_t = 14 + ht + 2
    y_d = y_t + (52 if cd.get("temp") is not None else 6)
    y_h = y_d + (hd + 12 if det else 6)
    h = y_h + (hc + 6 + 24 + 5 + ht + 14 if horas else 6)
    lluvia = any(int(hr.get("lluvia") or 0) >= 30 for hr in horas)
    h += hc + 1 if horas and lluvia else 0

    def fn(cr, ui, x, y, w):
        blanco, tenue = C.TEXTO_C, C.C3
        W.texto(cr, cl.get("ciudad") or "Clima", x, y + 14, P.T_TXT, blanco, 600, w - 60)
        if cd.get("temp") is not None:
            P.grande(cr, cd["temp"], x, y + y_t + 42, 52, blanco, "°", 400, 44, blanco)
        iconos.tiempo(cr, dib, x + w - 34, y + 12, 36)
        yr = y + y_t + 42
        if cond:
            P.letra(cr, cond, x + w, yr - 20, P.T_CHICO, blanco, 500, w - 100, der=True, base=True)
        if cd.get("max") is not None and cd.get("min") is not None:
            P.letra(cr, f"Máx {cd['max']}°  Mín {cd['min']}°", x + w, yr, P.T_CHICO, tenue, 400, der=True, base=True)
        if det:
            W.texto(cr, det, x, y + y_d + 4, P.T_CHICO, tenue, 400, w, False, 2)
        if horas:
            P.linea(cr, x, y + y_h - 1, w, .16)
            cw = w / len(horas)
            for i, hr in enumerate(horas):
                cx, yy = x + cw * (i + .5), y + y_h + 8
                ll, noche = int(hr.get("lluvia") or 0), _noche(hr.get("h"))
                d = "lluvia" if ll >= 50 else dib if dib not in ("sol", "luna", "nubeSol", "nubeLuna") else \
                    ({"sol": "luna", "nubeSol": "nubeLuna"} if noche else {"luna": "sol", "nubeLuna": "nubeSol"}).get(dib, dib)
                filas = [(str(hr.get("h", "")), yy, P.T_CHICO, tenue, 400), (f"{hr.get('temp')}°", yy + hc + 5 + 24 + 4, P.T_TXT, blanco, 600)]
                if ll >= 30:
                    filas.append((f"{ll} %", yy + hc + 5 + 24 + 4 + ht, P.T_CHICO, LLUVIA, 500))
                for t, yt, px, col, peso in filas:
                    tw = W.medir(cr, t, px, peso)[0]
                    W.texto(cr, t, cx - tw / 2 + (2 if t.endswith("°") else 0), yt, px, col, peso)
                iconos.tiempo(cr, d, cx - 12, yy + hc + 4, 24)
    P.tarjeta(L, h, fn)


# ------------------------------------------------------------------ tareas y recordatorios
FILA_T = 42


def _lista(L, titulo, cuenta, filas, dibujo, frase):
    """Tarjeta con título, cuántas quedan y sus filas; vacía, una frase."""
    cr = L.cr
    ht = P.alto(cr, P.T_TXT, 600)
    y0 = 13 + ht + 6
    altos = [max(FILA_T, W.medir(cr, t["texto"], P.T_TXT, 400, L.wi - 2 * P.DENTRO - 34, 2)[1] + (P.alto(cr, P.T_CHICO) + 1 if t["_det"] else 0) + 14) for t in filas]

    def fn(cr, ui, x, y, w):
        W.texto(cr, titulo, x, y + 13, P.T_TXT, C.TEXTO_C, 600, w)
        base = y + 13 + W.linea_base(cr, P.T_TXT, 600)
        if cuenta:
            P.letra(cr, cuenta, x + w, base, P.T_SUB, C.TEXTO_C, 600, der=True, base=True, tnum=True)
        yy = y + y0
        if not filas:
            W.texto(cr, frase, x, yy + 4, P.T_CHICO, C.C3, 400, w, False, 2)
        for k, (t, hf) in enumerate(zip(filas, altos)):
            if k:
                P.linea(cr, x + 34, yy, w - 34)
            dibujo(cr, t, x, yy, w, hf)
            yy += hf
    vac = W.medir(cr, frase, P.T_CHICO, 400, L.wi - 2 * P.DENTRO, 2)[1] + 20
    P.tarjeta(L, y0 + (sum(altos) + 6 if filas else vac), fn)


def _texto_fila(cr, t, x, y, w, h, col):
    th = W.medir(cr, t["texto"], P.T_TXT, 400, w - 34, 2)[1]
    hs = P.alto(cr, P.T_CHICO) + 1 if t["_det"] else 0
    yt = y + (h - th - hs) / 2
    W.texto(cr, t["texto"], x + 34, yt, P.T_TXT, col, 400, w - 34, False, 2)
    if t["_det"]:
        W.texto(cr, t["_det"], x + 34, yt + th + 1, P.T_CHICO, C.C3, 400, w - 34)
    return yt + min(th, P.alto(cr, P.T_TXT)) / 2                      # centro del primer renglón: ahí va el círculo


def fila_tarea(cr, t, x, y, w, h):
    """Tarea como en Recordatorios: círculo vacío, o lleno con la tilde si está hecha."""
    hecha = bool(t.get("hecha"))
    cy = _texto_fila(cr, t, x, y, w, h, C.C3 if hecha else C.TEXTO_C)
    if hecha:
        W.circulo(cr, x + 11, cy, 11, P.CONTROL_2)
        P.glifo(cr, "check", x + 11, cy, 14, C.TEXTO_C)
        return
    cr.new_path()
    cr.arc(x + 11, cy, 10.2, 0, 6.2832)
    cr.set_source_rgba(1, 1, 1, .42)
    cr.set_line_width(1.6)
    cr.stroke()


def fila_recordatorio(cr, r, x, y, w, h):
    cy = _texto_fila(cr, r, x, y, w, h, C.TEXTO_C)
    W.circulo(cr, x + 11, cy, 11, C.con_alfa(P.AMBAR[:3], .20))
    P.glifo(cr, "campana", x + 11, cy, 14, P.AMBAR)


# ------------------------------------------------------------------ menú
def construir(datos, ahora=None, cr=None):
    ahora = ahora or D.ahora_prueba()
    L = P.abrir(NOMBRE, cr)
    izq, der = cols = L.columnas([COL_IZQ, L.wi - COL_IZQ - P.GAP], P.GAP)

    # ---- izquierda: clima + agenda
    cl = datos.get("clima") or {}
    tarjeta_clima(izq, cl if cl.get("datos") or cl.get("frase") else {"frase": "Clima no disponible"}, ahora)
    evs = eventos(datos)
    futuros = [e for e in evs if e["ini"] and (e["fin"] or e["ini"]) >= ahora and e["hora"]][:MAX_AGENDA]
    prox = next((e for e in futuros if e["link"]), None)
    piezas = []
    for k, e in enumerate(futuros):
        i = evs.index(e)
        id_ = f"ev{i}" if e["link"] else None
        cuando = (D.en_cuanto(e["ini"], ahora) or "ahora") if k == 0 else None
        piezas.append((id_, evento(izq.cr, e, izq.wi - 20, id_, COLORES_EV[i % len(COLORES_EV)], cuando, e is prox)))
    lista_eventos(izq, f"{DIAS_LARGO[ahora.weekday()].capitalize()} {ahora.day} de {D.nombre_mes(ahora.month)}", "Ver calendario", piezas, "ver-cal",
                  ("Nada más por hoy", "Decí «Lexa, agendá…»"))

    # ---- derecha: tareas + recordatorios
    tar, rec = partir_tareas(datos)
    pend = sum(1 for t in tar if not t.get("hecha"))

    def det(t):
        q = cuando_corto(t.get("cuando", ""), ahora)
        return "" if q == "hoy" else q[:1].upper() + q[1:]
    _lista(der, "Tareas", pend or None, [dict(t, _det="" if t.get("hecha") else det(t)) for t in tar[:MAX_TAREAS]], fila_tarea, "Sin tareas. Decí «Lexa, anotá…»")
    _lista(der, "Recordatorios", len(rec) or None, [dict(r, _det=det(r)) for r in rec[:MAX_RECORD]], fila_recordatorio,
           "Nada pendiente. Decí «Lexa, recordame…»")
    P.emparejar(cols)
    L.unir(cols, P.GAP)
    if datos.get("_aviso"):
        P.aviso(L, datos["_aviso"])
    return L.fin()


def reducir(datos, accion, io):
    if accion.get("id") == "ver-cal":
        return dict(datos, ir_menu="calendario")
    if accion.get("tipo") == "entrar":
        i = int(accion["id"][2:]) if accion["id"].startswith("ev") else -1
        evs = eventos(datos)
        if 0 <= i < len(evs) and evs[i]["link"]:
            io.abrir(evs[i]["link"])
    return datos
