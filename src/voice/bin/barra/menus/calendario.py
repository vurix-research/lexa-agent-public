"""Panel Calendario (ancla = fecha), como un juego de widgets de Apple: a la izquierda la hoja del día elegido y su agenda (cada
evento, un bloque de su color con «Entrar» si tiene link); a la derecha el mes, con hoy en círculo rojo, el día elegido en círculo
claro y los puntos de los eventos debajo del número. Fuente: voz-agenda mes AAAA-MM --json (caché 5 min). Las flechas del
teclado eligen el día."""
import calendar
import datetime

from .. import anim, colores as C, estado as E, medidas as M, piezas as P, widgets as W
from ..fuentes import menus as D

NOMBRE, ANCHO = "calendario", M.MENUS["calendario"][0]
COL_MES = 372                               # tarjeta del mes
DN_H, CIRC, PASO_FILA, T_DIA = 28, 34, 47, 17      # iniciales, círculo del día, alto de una semana (círculo + puntos) y número
SEMANA = ["L", "M", "M", "J", "V", "S", "D"]
DIAS_N = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
FUERA = C.con_alfa(C.TEXTO_C[:3], .30)
COLORES_EV = (C.LAV, C._c("#A9DCC9"), C._c("#F2B8B5"), C._c("#B8C4D6"))   # los usa la pestaña Hoy: NO cambiar
COLORES_CAL = COLORES_EV        # los mismos que en Hoy: cada evento tiene un solo color en toda la barra


def fixture(anio=2026, mes=11):
    mes_f = E.cargar_fixture("agenda")["mes"]
    h = D.ahora_prueba()
    return {"anio": anio, "mes": mes, "sel": None, "mes_datos": mes_f if (anio, mes) == (2026, 11) else {"eventos": []},
            "_aviso": "", "hoy": [h.year, h.month, h.day]}


SIN_AGENDA = "Sin conexión con tu agenda: faltan los eventos"


def cargar(io=None, ahora=None):
    ahora = ahora or datetime.datetime.now()
    d = D.cargar_mes(ahora.year, ahora.month)
    aviso = ""
    if d is None:
        d, aviso = {"eventos": []}, SIN_AGENDA
        D.anotar_fixture("calendario", "voz-agenda")
    if hasattr(io, "precargar_meses"):         # los meses vecinos quedan listos: las flechas responden al instante
        io.precargar_meses(ahora.year, ahora.month)
    return {"anio": ahora.year, "mes": ahora.month, "sel": None, "mes_datos": d, "_aviso": aviso,
            "hoy": [ahora.year, ahora.month, ahora.day]}


def al_llegar(visto, datos):
    """Lo recién leído, sin deshacer lo que se está mirando: con el día elegido, o None si ya se pasó a otro mes."""
    if not visto or visto["hoy"] != datos["hoy"]:             # nada a la vista, o cambió el día con la compu suspendida
        return datos
    if (visto["anio"], visto["mes"]) != (datos["anio"], datos["mes"]):
        return None
    return dict(datos, sel=visto["sel"])


def eventos_dia(datos, dia):
    evs = D.normalizar_eventos(datos.get("mes_datos"))
    return [e for e in evs if e["ini"] and (e["ini"].year, e["ini"].month, e["ini"].day) == (datos["anio"], datos["mes"], dia)]


def dias_con_eventos(datos):
    return {e["ini"].day for e in D.normalizar_eventos(datos.get("mes_datos"))
            if e["ini"] and (e["ini"].year, e["ini"].month) == (datos["anio"], datos["mes"])}


def cuenta_dia(datos):
    out = {}
    for e in D.normalizar_eventos(datos.get("mes_datos")):
        if e["ini"] and (e["ini"].year, e["ini"].month) == (datos["anio"], datos["mes"]):
            out[e["ini"].day] = out.get(e["ini"].day, 0) + 1
    return out


def dia_elegido(datos, ahora):
    if datos.get("sel"):
        return datos["sel"]
    return ahora.day if (ahora.year, ahora.month) == (datos["anio"], datos["mes"]) else 1


def celdas(anio, mes):
    """Grilla completa lunes primero: [(año, mes, día, fuera_del_mes)], múltiplo de 7 (como el v4: off + días)."""
    out = []
    for semana in calendar.Calendar(0).monthdatescalendar(anio, mes):
        for d in semana:
            out.append((d.year, d.month, d.day, d.month != mes))
    return out


def titulo_dia(datos, sel, ahora):
    a, m = datos["anio"], datos["mes"]
    dt = datetime.date(a, m, sel)
    if (a, m, sel) == (ahora.year, ahora.month, ahora.day):
        return f"Hoy, {DIAS_N[dt.weekday()]} {sel}"
    t = f"{DIAS_N[dt.weekday()].capitalize()} {sel}"
    return t if (a, m) == (ahora.year, ahora.month) else f"{t} de {D.nombre_mes(m)}"


def _horario(e):
    if not e["hora"]:
        return "Todo el día"
    return e["hora"] + (f" – {e['fin'].hour:02d}:{e['fin'].minute:02d}" if e["fin"] and e["ini"] and e["fin"].date() == e["ini"].date() else "")


EV_Y, EV_X, EV_GAP, EV_BTN = 9, 14, 6, 28


def detalle(cr, e, cuando, w):
    """(cuándo, resto) más completo que entra en `w` px: primero se va la hora de fin y después el «en 36 min»; la hora a la que
    empieza y el lugar quedan siempre."""
    ops = [(c, " · ".join(x for x in (h, e["lugar"]) if x)) for c in dict.fromkeys((cuando or None, None))
           for h in dict.fromkeys((_horario(e), e["hora"] or "Todo el día"))]
    for c, s in ops:
        if (W.medir(cr, c, P.T_CHICO, 500)[0] + W.medir(cr, " · " + s, P.T_CHICO)[0] if c else W.medir(cr, s, P.T_CHICO)[0]) <= w:
            return c, s
    return ops[-1]


def evento(cr, e, w, id_, color, cuando=None, prim=False):
    """Un evento como en el widget de Calendario: bloque teñido con su barra de color, título, horario y lugar, y «Entrar» si
    tiene link. Devuelve (alto, dibujar(cr, ui, x, y), rect del botón o None)."""
    con_link = bool(e["link"] and id_)
    bw = P.ancho_pildora(cr, "Entrar") if con_link else 0
    wt = w - EV_X - 10 - (bw + 8 if con_link else 0)
    th = W.medir(cr, e["titulo"], P.T_TXT, 500, wt, 2)[1]
    cuando, sub = detalle(cr, e, cuando, wt)
    h = EV_Y + th + 1 + P.alto(cr, P.T_CHICO) + EV_Y
    claro = tuple(c + (1 - c) * .25 for c in color[:3])

    def dibujo(cr, ui, x, y):
        P.lleno(cr, x, y, w, h, 10, (*color[:3], .13))
        cr.save()
        P.camino(cr, *P.nitido(cr, x, y, w, h), 10)
        cr.clip()
        cr.rectangle(x, y - 1, 4, h + 2)
        cr.set_source_rgba(*color[:3], 1)
        cr.fill()
        cr.restore()
        W.texto(cr, e["titulo"], x + EV_X, y + EV_Y, P.T_TXT, C.TEXTO_C, 500, wt, False, 2)
        ys = y + EV_Y + th + 1
        a = P.letra(cr, cuando, x + EV_X, ys, P.T_CHICO, (*claro, 1), 500) if cuando else 0
        W.texto(cr, (" · " if cuando else "") + sub, x + EV_X + a, ys, P.T_CHICO, C.C2, 400, wt - a + 1)
        if con_link:
            P.pildora(cr, x + w - 10 - bw, y + (h - EV_BTN) / 2, EV_BTN, "Entrar", None, prim, ui.get("hover") == id_, ui.get("foco") == id_,
                      fondo=(1, 1, 1, .14))
    return h, dibujo, (w - 10 - bw, (h - EV_BTN) / 2, bw, EV_BTN) if con_link else None


def _terminados(cr, pasados, w):
    """Lo que ya pasó hoy, en un renglón."""
    s = f"{pasados[0]['titulo']} · terminó" if len(pasados) == 1 else f"{len(pasados)} terminados"

    def dibujo(cr, ui, x, y):
        P.glifo(cr, "check", x + 8, y + 9, 14, C.C3)
        W.texto(cr, s, x + 22, y, P.T_CHICO, C.C3, 400, w - 22)
    return P.alto(cr, P.T_CHICO) + 4, dibujo, None


def _ahora(w):
    """Línea roja de «ahora» entre lo que pasó y lo que viene."""
    def dibujo(cr, ui, x, y):
        W.circulo(cr, x + 4, y + 3, 3.5, C.ROJO_APPLE)
        P.lleno(cr, x + 4, y + 2.4, w - 4, 1.4, .7, C.ROJO_APPLE)
    return 6, dibujo, None


def lista_eventos(L, titulo, der_t, piezas, id_der=None, vacio=None):
    """Tarjeta con título y eventos apilados. `piezas`: [(id, (alto, dibujo, rect del botón))]. `vacio`: (frase, ayuda)."""
    cr, m = L.cr, 10                                                  # los bloques van más cerca del borde que el título
    ht = P.alto(cr, P.T_TXT, 600)
    y0 = 13 + ht + 10
    xb, wb = L.xi + m, L.wi - 2 * m
    pos, y = [], y0
    for id_, (h, dibujo, boton) in piezas:
        if boton:
            L.zona(id_, "entrar", (xb + boton[0], L.y + y + boton[1], boton[2], boton[3]))
        pos.append((y, dibujo))
        y += h + EV_GAP
    if id_der:
        dw = W.medir(cr, der_t, P.T_CHICO, 500)[0]
        L.zona(id_der, "link", (L.xi + L.wi - P.DENTRO - dw - 8, L.y + 6, dw + 16, 13 + ht))
    h = y - EV_GAP + m if piezas else y0 + 92

    def fn(cr, ui, x, y, w, alto):
        W.texto(cr, titulo, x, y + 13, P.T_TXT, C.TEXTO_C, 600, w)
        base = y + 13 + W.linea_base(cr, P.T_TXT, 600)
        if der_t:
            act = id_der and (ui.get("hover") == id_der or ui.get("foco") == id_der)
            P.letra(cr, der_t, x + w, base, P.T_CHICO, C.TEXTO_C if act else C.C2 if id_der else C.C3, 500 if id_der else 400, der=True, base=True)
        for yp, dibujo in pos:
            dibujo(cr, ui, xb, y + yp)
        if not piezas and vacio:
            cy = y + y0 + (alto - y0) / 2 - 8
            P.glifo(cr, "calendario", x + w / 2, cy - 22, 26, C.C3)
            for t, yt, col, px, peso in ((vacio[0], cy, C.TEXTO_C, P.T_TXT, 500), (vacio[1], cy + 22, C.C3, P.T_CHICO, 400)):
                tw = min(w, W.medir(cr, t, px, peso)[0])
                W.texto(cr, t, x + (w - tw) / 2, yt, px, col, peso, tw + 2)
    P.tarjeta(L, h, fn, con_alto=True)


def _hoja(L, dt, es_hoy, n):
    """El día elegido, grande, como la hoja de un calendario: en rojo el día de la semana si es hoy."""
    h = 118

    def fn(cr, ui, x, y, w):
        P.letra(cr, DIAS_N[dt.weekday()].upper(), x, y + 15, P.T_CHICO, C.ROJO_APPLE if es_hoy else C.C2, 600, track=.5)
        P.grande(cr, dt.day, x, y + h - 18, 66, peso=500)
        yb = y + h - 18
        P.letra(cr, D.nombre_mes(dt.month).capitalize(), x + w, yb - 21, P.T_TXT, C.TEXTO_C, 500, der=True, base=True)
        P.letra(cr, dt.year, x + w, yb, P.T_CHICO, C.C3, 400, der=True, base=True)
        P.letra(cr, "Hoy" if es_hoy else "Libre" if not n else f"{n} evento{'' if n == 1 else 's'}", x + w, y + 15, P.T_CHICO, C.C3, 400, der=True)
    P.tarjeta(L, h, fn)


def _mes(L, datos, ahora, sel):
    """Tarjeta con el mes: hoy en círculo rojo, el día elegido en círculo claro y los puntos de los eventos DEBAJO del número."""
    a, m = datos["anio"], datos["mes"]
    cr, cuentas, cs = L.cr, cuenta_dia(datos), celdas(a, m)
    hoy_t, n_sem = (ahora.year, ahora.month, ahora.day), len(cs) // 7
    x0, w0, y0 = L.xi, L.wi, L.y
    mg = 10
    colw = (w0 - 2 * mg) / 7
    centro = [x0 + mg + colw * (i + .5) for i in range(7)]
    b, yb = 30, 12
    wh = P.ancho_pildora(cr, "Hoy")
    xs = x0 + w0 - 14 - b
    xh, xp = xs - 6 - wh, xs - 12 - wh - b
    L.zona("prev", "nav", (xp, y0 + yb, b, b), valor=-1)
    L.zona("hoy", "btn", (xh, y0 + yb, wh, b))
    L.zona("sig", "nav", (xs, y0 + yb, b, b), valor=1)
    y_dn = yb + b + 12
    y_g = y_dn + DN_H
    for k, (yy, mm, dd, fuera) in enumerate(cs):
        i, f = k % 7, k // 7
        r = (centro[i] - colw / 2, y0 + y_g + f * PASO_FILA, colw, PASO_FILA)
        if fuera:
            L.zona(f"otro:{yy}-{mm:02d}-{dd:02d}", "dia", r, foco=False)
        else:
            L.zona(f"dia{dd}", "dia", r, valor=dd)

    def fn(cr, ui, _x, y, _w):
        base = y + yb + b / 2 + 6.5
        an = P.letra(cr, D.nombre_mes(m).capitalize(), x0 + P.DENTRO, base, P.T_SUB, C.TEXTO_C, 600, base=True)
        P.letra(cr, a, x0 + P.DENTRO + an + 6, base, P.T_SUB, C.C3, 400, base=True)
        P.boton_redondo(cr, xp, y + yb, b, "izq", ui.get("hover") == "prev", ui.get("foco") == "prev")
        P.pildora(cr, xh, y + yb, b, "Hoy", None, False, ui.get("hover") == "hoy", ui.get("foco") == "hoy")
        P.boton_redondo(cr, xs, y + yb, b, "der", ui.get("hover") == "sig", ui.get("foco") == "sig")
        for i, d in enumerate(SEMANA):
            tw = W.medir(cr, d, P.T_CHICO, 500)[0]
            W.texto(cr, d, centro[i] - tw / 2, y + y_dn, P.T_CHICO, C.C3, 500)
        for k, (yy, mm, dd, fuera) in enumerate(cs):
            i, f = k % 7, k // 7
            cx, cy = centro[i], y + y_g + f * PASO_FILA + CIRC / 2
            zid = f"otro:{yy}-{mm:02d}-{dd:02d}" if fuera else f"dia{dd}"
            es_hoy, es_sel = (yy, mm, dd) == hoy_t, not fuera and dd == sel
            k_h = anim.nivel(("dia", k), ui.get("hover") == zid)
            if es_hoy:
                W.circulo(cr, cx, cy, CIRC / 2, C.ROJO_APPLE)
            elif es_sel:
                W.circulo(cr, cx, cy, CIRC / 2, P.CLARO)
            elif k_h > .002:
                W.circulo(cr, cx, cy, CIRC / 2, (1, 1, 1, .10 * k_h))
            if ui.get("foco") == zid or (es_hoy and es_sel and sel is not None and datos.get("sel")):
                cr.new_path()
                cr.arc(cx, cy, CIRC / 2 + 2.5, 0, 6.2832)
                cr.set_source_rgba(*C.FOCO)
                cr.set_line_width(1.5)
                cr.stroke()
            col = C.BLANCO if es_hoy else P.TINTA if es_sel else FUERA if fuera else C.C2 if i > 4 else C.TEXTO_C
            _numero(cr, dd, cx, cy, col, 600 if es_hoy or es_sel else 500)
            n = 0 if fuera else min(3, cuentas.get(dd, 0))
            for q in range(n):
                W.circulo(cr, cx + (q - (n - 1) / 2) * 7, cy + CIRC / 2 + 5.5, 2.25, COLORES_CAL[q])
    P.tarjeta(L, y_g + n_sem * PASO_FILA + 8, fn)


def _numero(cr, n, cx, cy, col, peso):
    """Número del día centrado por su tinta: el 1 y el 11 no quedan corridos en el círculo."""
    lo = P._capa(cr, str(n), T_DIA, peso)
    if lo is None:
        tw, th = W.medir(cr, str(n), T_DIA, peso)
        return W.texto(cr, str(n), cx - tw / 2, cy - th / 2, T_DIA, col, peso)
    t = lo.get_pixel_extents()[0]
    W.texto(cr, str(n), cx - t.x - t.width / 2, cy - t.y - t.height / 2, T_DIA, col, peso)


def construir(datos, ahora=None, cr=None):
    ahora = ahora or D.ahora_prueba()
    a, m = datos["anio"], datos["mes"]
    L = P.abrir(NOMBRE, cr)
    L.extra["foco_elige"] = "dia"          # flechas: el día enfocado pasa a ser el elegido (cambia la agenda)
    izq, der = cols = L.columnas([L.wi - COL_MES - P.GAP, COL_MES], P.GAP)
    sel = dia_elegido(datos, ahora)
    evs = eventos_dia(datos, sel)
    es_hoy = (a, m, sel) == (ahora.year, ahora.month, ahora.day)
    _hoja(izq, datetime.date(a, m, sel), es_hoy, len(evs))
    pasados = [e for e in evs if es_hoy and e["hora"] and (e["fin"] or e["ini"]) < ahora]
    futuros = [e for e in evs if e not in pasados]
    w, piezas = izq.wi - 20, []
    if pasados:
        piezas.append((None, _terminados(izq.cr, pasados, w)))
        if futuros:
            piezas.append((None, _ahora(w)))
    prox = next((e for e in futuros if e["link"]), None) if es_hoy else None
    for j, e in enumerate(evs):
        if e in pasados:
            continue
        id_ = f"ev{sel}-{j}" if e["link"] else None
        cuando = D.en_cuanto(e["ini"], ahora) if es_hoy and e is futuros[0] and e["hora"] else None
        piezas.append((id_, evento(izq.cr, e, w, id_, COLORES_CAL[j % len(COLORES_CAL)], cuando, e is prox)))
    reu = sum(1 for e in evs if e["link"])
    resumen = f"{reu} reunión" if reu == 1 else f"{reu} reuniones" if reu else ""
    lista_eventos(izq, titulo_dia(datos, sel, ahora), resumen, piezas, vacio=("Leyendo la agenda…", "Los eventos aparecen solos") if datos.get("leyendo") else ("Nada agendado", "Decí «Lexa, agendá…»"))
    _mes(der, datos, ahora, sel)
    P.emparejar(cols)
    L.unir(cols, P.GAP)
    if datos.get("_aviso"):
        P.aviso(L, datos["_aviso"])
    return L.fin()


def _ir(d, anio, mes, sel, io):
    """Cambia de mes en el acto con lo que ya se sabe; si falta leerlo, sus eventos aparecen al llegar (`mes_leido`)."""
    r = io.cargar_mes(anio, mes)
    d.update(anio=anio, mes=mes, sel=sel, mes_datos=r or {"eventos": []}, leyendo=r is None, _aviso="")


def mes_leido(datos, anio, mes, r):
    """Los datos con los eventos recién leídos de (anio, mes); None si no es el mes que se está mirando o no hay nada nuevo."""
    if (datos.get("anio"), datos.get("mes")) != (anio, mes) or (r is None and not datos.get("leyendo")):
        return None
    return dict(datos, mes_datos=r or datos["mes_datos"], leyendo=False, _aviso="" if r else SIN_AGENDA)


def reducir(datos, accion, io):
    d = dict(datos)
    t, i = accion.get("tipo"), accion.get("id", "")
    if t == "nav":
        z = accion.get("valor", 1)
        if "valor" not in accion:
            z = -1 if i == "prev" else 1
        _ir(d, *D.mes_mas(d["anio"], d["mes"], z), None, io)
    elif i == "hoy":
        h = d.get("hoy") or [datetime.date.today().year, datetime.date.today().month, datetime.date.today().day]
        if (d["anio"], d["mes"]) != (h[0], h[1]):
            _ir(d, h[0], h[1], None, io)
        d["sel"] = h[2]
    elif t == "dia" and i.startswith("otro:"):
        yy, mm, dd = (int(x) for x in i[5:].split("-"))
        _ir(d, yy, mm, dd, io)
    elif t == "dia":
        d["sel"] = int(i[3:])
    elif t == "entrar":
        sel, j = (int(x) for x in i[2:].split("-"))      # el id lleva día y posición: "ev5-2"
        evs = eventos_dia(d, sel)
        if 0 <= j < len(evs) and evs[j]["link"]:
            io.abrir(evs[j]["link"])
    return d
