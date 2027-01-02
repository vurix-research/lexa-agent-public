"""Menú Correo (la pestaña de Lexa, compacta): en un renglón el título, cuántos hay, de qué
cuenta y el filtro Todos · Importantes · No leídos; los 3 mails más recientes del filtro (por fecha y hora reales de
llegada, del más nuevo al más viejo; si es de otro día dice «ayer» o el día) con el logo de quien escribe, en dos
renglones cada uno; y abajo, en otro renglón, Redactar, Gmail y Actualizar. Todo abre en Chrome con la cuenta guardada
(io.abrir_gmail) y cierra el panel, que quedaría tapando la ventana.
Fuente: voz-mails-dia --json (solo lectura, NUNCA envía). Al abrir se ve lo último conocido y, si tiene más de TTL_ABRIR
segundos, se actualiza solo por detrás. Si la fuente solo trae prosa, se muestra el texto en vez de filas.
Sin extensión local (D.hay_correo() falso) no hay fuente: el menú dice «Sin correo conectado» y no consulta nada."""
import datetime as _dt
import math
import re
import time

from .. import anim, colores as C, estado as E, gmail, iconos, medidas as M, remitente, tarjeta, widgets as W
from ..fuentes import menus as D
from .base import Layout

NOMBRE, ANCHO = "correo", M.MENUS["correo"][0]
MAX_FILAS = 3          # los últimos tres: el panel queda bajo
TTL_ABRIR = 120        # cada consulta tarda y gasta: abrir y cerrar seguido no la repite
FILTROS = (("todos", "Todos"), ("importantes", "Importantes"), ("no_leidos", "No leídos"))
AVISO_VIEJO = "No pude actualizar: esto es lo último que leí."

iconos.ICON.update({
    "redactar": [("path", "M12.8 3.8l3.4 3.4L7.8 15.6 3.8 16.2 4.4 12.2z"), ("path", "M11 5.6l3.4 3.4")],
    "flechaNE": [("path", "M6.2 13.8l7.6-7.6M7.4 6.2h6.4v6.4")],
})

_DEMO = (("avisos@ejemplo.com", True), ("grupo@ejemplo.com", True), ("deploy@ejemplo.com", False), ("alertas@ejemplo.com", False))


def fixture():
    d = E.cargar_fixture("mails")
    mails = [dict(m, email=e, no_leido=n, id="18f0000000000%03x" % i) for i, (m, (e, n)) in enumerate(zip(d["mails"], _DEMO))]
    return dict(d, mails=mails, _aviso="", _hace="hace 3 min", _cuenta="vos@ejemplo.com")


def _con_origen(d):
    """De cuándo es la lectura y con qué cuenta abre Gmail (la del archivo local; sin archivo, no se muestra)."""
    return dict(d, _ts=D.ts_correo(D.Cache("correo")), _cuenta=gmail.config()["cuenta"] or "")


def cargar(io=None):
    if not D.hay_correo():
        return {"mails": [], "total": 0, "texto": "Sin correo conectado", "_aviso": ""}
    d = D.cargar_correo()
    if d is None:
        D.anotar_fixture("correo", "voz-mails-dia")
        return {"mails": [], "total": 0, "vacio": True, "error": True, "texto": "No pude leer el correo", "_aviso": ""}   # nunca datos de ejemplo
    d = _con_origen(d)
    d.setdefault("mails", [])
    d["_aviso"] = ""
    return d


def ultimo():
    """Lo último leído (None si no hay): es lo que la barra precarga sola. Se actualiza solo si leer es gratis (directo de
    Google); si la consulta gasta plan, pasa únicamente al abrir el correo o con Actualizar."""
    c = D.Cache("correo")
    if D.hay_correo() and c.leer() is None and D.correo_gratis():
        D.cargar_correo(c)
    d = c.leer(ignorar_ttl=True) if D.hay_correo() else None
    return dict(_con_origen(d), mails=d.get("mails") or [], _aviso="") if isinstance(d, dict) else None


def vencido():
    """¿Abrir ahora el correo dispara una consulta?"""
    c = D.Cache("correo", TTL_ABRIR)
    return D.hay_correo() and c.leer() is None and not D.correo_fallo(c)


def cargar_al_abrir(io=None, ttl=TTL_ABRIR):
    """Lo de cargar(), pero con datos de hace `ttl` como mucho. Si la consulta falla, quedan los mails que ya había."""
    if not D.hay_correo():
        return cargar(io)
    c = D.Cache("correo", ttl)
    antes = c.leer(ignorar_ttl=True)
    d = D.cargar_correo(c)
    if d is None or not (d.get("mails") or d.get("vacio")):
        if antes and antes.get("mails"):
            return _con_origen(dict(antes, _aviso=AVISO_VIEJO))
        if d is None:
            return cargar(io)
    d = _con_origen(dict(d, _aviso=AVISO_VIEJO if D.correo_fallo(D.Cache("correo", TTL_ABRIR)) else ""))
    d.setdefault("mails", [])
    return d


def actualizar(io=None):
    """El botón Actualizar: consulta aunque la caché esté fresca."""
    return cargar_al_abrir(io, ttl=0)


def _filtro(datos):
    f = datos.get("filtro")
    return f if f in ("importantes", "no_leidos") else "todos"


def _filtrados(datos):
    mails = datos.get("mails") or []
    f = _filtro(datos)
    if f == "importantes":
        return [m for m in mails if m.get("importante")]
    return [m for m in mails if m.get("no_leido")] if f == "no_leidos" else list(mails)


_HORA = re.compile(r"(\d{1,2})[:.](\d{2})")
_DIAS = ("lun", "mar", "mié", "jue", "vie", "sáb", "dom")


def _referencia(datos, ahora=None):
    """Cuándo se leyó la bandeja (las horas sueltas «HH:MM» son de ese día o del anterior); si no se sabe, ahora."""
    ts = datos.get("_ts")
    if ts:
        try:
            return _dt.datetime.fromtimestamp(float(ts))
        except (TypeError, ValueError, OverflowError, OSError):
            pass
    return ahora if isinstance(ahora, _dt.datetime) else _dt.datetime.now()


def llegada(m, ref):
    """Fecha y hora reales de llegada de un mail (datetime) o None si no se puede saber.
    1) `fecha` ISO de la fuente («2026-12-26T14:57»); 2) `hora` «HH:MM» del día de la lectura, o del anterior si es
    más tarde que la lectura (un mail no llega después de leer la bandeja) o si dice «ayer»."""
    f = str(m.get("fecha") or "").strip()
    if f:
        try:
            d = _dt.datetime.fromisoformat(f.replace("Z", "+00:00"))
            return d.astimezone().replace(tzinfo=None) if d.tzinfo else d
        except ValueError:
            pass
    h = str(m.get("hora") or "").strip().lower()
    hm = _HORA.search(h)
    dia = ref.date() - _dt.timedelta(days=1) if "ayer" in h else ref.date()
    if not hm:
        return _dt.datetime.combine(dia, _dt.time(0, 0)) if "ayer" in h else None
    hh, mm = int(hm.group(1)), int(hm.group(2))
    if hh > 23 or mm > 59:
        return None
    d = _dt.datetime.combine(dia, _dt.time(hh, mm))
    if "ayer" not in h and d > ref + _dt.timedelta(minutes=5):
        d -= _dt.timedelta(days=1)
    return d


def ordenar(mails, ref):
    """Del más nuevo al más viejo por llegada real; los que no tienen fecha van al final, en el orden de la fuente."""
    con = [(llegada(m, ref), i, m) for i, m in enumerate(mails)]
    con.sort(key=lambda t: (t[0] is None, -(t[0].timestamp() if t[0] else 0), t[1]))
    return [m for _, _, m in con]


def etiqueta_hora(m, ref, ahora=None):
    """«14:57» si llegó hoy, «ayer 11:11» si ayer, «lun 22» si antes; la hora de la fuente si no se entiende."""
    d = llegada(m, ref)
    if d is None:
        return str(m.get("hora") or "")
    hoy = (ahora if isinstance(ahora, _dt.datetime) else _dt.datetime.now()).date()
    hora = "" if (d.hour, d.minute) == (0, 0) and not _HORA.search(str(m.get("fecha") or m.get("hora") or "")) else d.strftime("%H:%M")
    if d.date() == hoy:
        return hora
    if d.date() == hoy - _dt.timedelta(days=1):
        return ("ayer " + hora).strip()
    return f"{_DIAS[d.weekday()]} {d.day}"


def _ordenados(datos, ahora=None):
    return ordenar(_filtrados(datos), _referencia(datos, ahora))


def _ultimos(datos, ahora=None):
    """Las filas que se ven: los MAX_FILAS más recientes del filtro puesto, del más nuevo al más viejo."""
    return _ordenados(datos, ahora)[:MAX_FILAS]


def link_mail(m):
    """El link de un mail: por id del hilo y, si no hay, buscando el asunto."""
    return gmail.url(hilo=m.get("id"), asunto=m.get("asunto"))


def _hace(datos):
    if datos.get("_hace"):
        return datos["_hace"]
    ts = datos.get("_ts")
    if not ts:
        return ""
    m = int(max(0, time.time() - ts) // 60)
    return "recién" if m < 1 else f"hace {m} min" if m < 60 else f"hace {m // 60} h" if m < 1440 else f"hace {m // 1440} d"


# ------------------------------------------------------------------ dibujo (compacto)
AV, FILA_H, SANGRIA = M.Sp(22), M.Sp(33), M.Sp(5)       # 36, 54; el fondo del hover sobresale 8 px a cada lado del texto
BTN = M.Sp(19.5)                                        # 32: los botones de arriba y el filtro
PAD_X, PAD_Y = M.Sp(11), M.Sp(9)                        # 18, 15: aire de adentro de la tarjeta
T_LINEA2 = M.P_PIE                                      # 16: asunto y resumen


def _cabecera(L, datos):
    """El logo, «Gmail» y de qué cuenta es; a la derecha, Abrir Gmail y Redactar, el que manda."""
    cr, x0, w0 = L.cr, L.xi, L.wi
    botones, x = [], x0 + w0
    for id_, texto, ic in (("redactar", "Redactar", "redactar"), ("gmail", "Abrir Gmail", None)):
        bw = tarjeta.ancho_pildora(cr, texto, ic)
        x -= bw
        botones.append((id_, texto, ic, x))
        L.zona(id_, "btn", (x, L.y, bw, BTN))
        x -= M.Sp(5)
    hl = M.Sp(12.5)                                  # 20 de alto: la M mide 27
    xt = x0 + hl * 4 / 3 + M.Sp(6)
    tw, ht = W.medir(cr, "Gmail", M.P_TIT, 600)
    cuenta = str(datos.get("_cuenta") or "")
    dy = W.linea_base(cr, M.P_TIT, 600) - W.linea_base(cr, M.P_CHICO)

    def fn(cr, m, ui, y):
        tarjeta.logo_gmail(cr, x0, y + (BTN - hl) / 2, hl)
        yt = y + (BTN - ht) / 2
        W.texto(cr, "Gmail", xt, yt, M.P_TIT, tarjeta.BLANCO, 600, tw + 4)
        if cuenta:
            W.texto(cr, cuenta, xt + tw + M.Sp(7), yt + dy, M.P_CHICO, tarjeta.T3, 400, max(10, x - M.Sp(4) - xt - tw - M.Sp(7)))
        for id_, texto, ic, xb in botones:
            tarjeta.pildora(cr, xb, y, BTN, texto, ic, id_ == "redactar", anim.nivel(("correo", id_), ui.get("hover") == id_), ui.get("foco") == id_)
    L.bloque(BTN, fn, gap=M.Sp(6))


def _filtros(L, datos, total):
    """Todos, Importantes o No leídos, con cuántos hay de cada uno; a la derecha, de cuándo es lo que se ve y Actualizar."""
    cr, x0, w0 = L.cr, L.xi, L.wi
    mails = datos.get("mails") or []
    cuantos = {"todos": max(total, len(mails)), "importantes": sum(1 for m in mails if m.get("importante")), "no_leidos": sum(1 for m in mails if m.get("no_leido"))}
    if cuantos["no_leidos"] == len(mails):           # la lista trae solo una parte: si son todos nuevos, valen los del total
        cuantos["no_leidos"] = cuantos["todos"]
    etiquetas = ["%s  %d" % (t, cuantos[k]) if cuantos[k] else t for k, t in FILTROS]
    sel = [k for k, _ in FILTROS].index(_filtro(datos))
    ws = len(FILTROS) * (max(W.medir(cr, t, M.P_CHICO, 500)[0] for t in etiquetas) + 2 * M.Sp(7)) + 2 * M.Si(3)
    L.zona("filtro", "seg", (x0, L.y, ws, BTN), n=len(FILTROS), sel=sel)
    leyendo, hace = bool(datos.get("_actualizando")), _hace(datos)
    xb = x0 + w0 - BTN + M.Sp(4)                     # la flecha queda a plomo con las horas de abajo
    L.zona("actualizar", "btn", (xb, L.y, BTN, BTN))
    nota = "Leyendo…" if leyendo else " · ".join(t for t in ("No pude actualizar" if datos.get("_aviso") else "", hace) if t)

    def fn(cr, m, ui, y):
        W.segmentado(cr, x0, y, ws, BTN, etiquetas, sel, ui.get("foco") == "filtro", px=M.P_CHICO)
        if nota:
            wn = min(W.medir(cr, nota, M.P_CHICO)[0], xb - M.Sp(10) - x0 - ws)
            W.texto(cr, nota, xb - M.Sp(2) - wn, y + (BTN - W.medir(cr, nota, M.P_CHICO)[1]) / 2, M.P_CHICO, tarjeta.T3, 400, wn + 1)
        W.hover_suave(cr, xb, y, BTN, BTN, BTN / 2, ui.get("hover") == "actualizar")
        s = M.Sp(11)
        cr.save()
        cr.translate(xb + BTN / 2, y + BTN / 2)
        if leyendo and not anim.quieto():
            ahora = time.monotonic()
            cr.rotate((ahora % .9) / .9 * 2 * math.pi)
            M.ANIM_HASTA[0] = max(M.ANIM_HASTA[0], ahora + .1)      # sigue pidiendo cuadros mientras lee
        iconos.dibujar(cr, "reiniciar", -s / 2, -s / 2, s, C.LAV if leyendo else tarjeta.T2, 1.8)
        cr.restore()
        if ui.get("foco") == "actualizar":
            W.anillo_foco(cr, xb, y, BTN, BTN, BTN / 2)
    L.bloque(BTN, fn, gap=M.Sp(4))


def _fila(L, i, m, hora, clave):
    """Un mail en dos renglones: quién y cuándo; asunto y, atrás, el resumen. Toda la fila lo abre en Gmail."""
    cr, x0, w0 = L.cr, L.xi, L.wi
    id_ = f"correo{i}"
    nuevo = bool(m.get("no_leido"))
    xt, xr = x0 + AV + M.Sp(8), x0 + w0
    h1, h2 = W.medir(cr, "Ag", M.P_TXT, 600)[1], W.medir(cr, "Ag", T_LINEA2)[1]
    L.zona(id_, "mail", (x0 - SANGRIA, L.y, w0 + 2 * SANGRIA, FILA_H))

    def fn(cr, mm, ui, y):
        kh = anim.nivel(("correo", id_), ui.get("hover") == id_)
        W.rect_redondo(cr, x0 - SANGRIA, y, w0 + 2 * SANGRIA, FILA_H, W.R_SEL, C.con_alfa(C.HOVER, C.HOVER[3] * kh))
        k = anim.cambio("correo-lista-%d" % i, clave)
        if k < 1:
            cr.push_group()
        ya, y1 = y + (FILA_H - AV) / 2, y + (FILA_H - h1 - h2 - 1) / 2
        remitente.pintar(cr, x0, ya, AV, m)
        if nuevo:                                    # sin leer: punto en la esquina del logo y el nombre en negrita
            W.circulo(cr, x0 + AV - 2, ya + 2, M.Sp(3) + 2, (0, 0, 0, 1))
            W.circulo(cr, x0 + AV - 2, ya + 2, M.Sp(3), C.LAV)
        dy = W.linea_base(cr, M.P_TXT, 600) - W.linea_base(cr, M.P_CHICO)
        wh = W.texto_der(cr, hora, xr, y1 + dy, M.P_CHICO, C.con_alfa(C.TEXTO_C, .7 * (1 - kh))) + M.Sp(8) if hora else M.Sp(18)
        W.texto(cr, str(m.get("de") or ""), xt, y1, M.P_TXT, C.TEXTO_C if nuevo else C.con_alfa(C.TEXTO_C, .9), 600 if nuevo else 500, xr - xt - wh)
        y2, fin = y1 + h1 + 1, xr
        if m.get("importante"):
            et, px = "Pide respuesta", M.Sp(9)
            tw, th = W.medir(cr, et, px, 500)
            fin -= tw + 2 * M.Sp(5)
            W.rect_redondo(cr, fin, y2 + (h2 - th) / 2 - 1, xr - fin, th + 2, (th + 2) / 2, C.con_alfa(C.LAV, .16))
            W.texto(cr, et, fin + M.Sp(5), y2 + (h2 - th) / 2, px, C.LAV, 500, tw + 4)
            fin -= M.Sp(11)
        asunto, res = str(m.get("asunto") or ""), " ".join(str(m.get("resumen") or "").split())
        W.texto(cr, asunto, xt, y2, T_LINEA2, C.con_alfa(C.TEXTO_C, .88), 400, fin - xt)
        xs = xt + (W.medir(cr, asunto, T_LINEA2)[0] + M.Sp(6) if asunto else 0)
        if res and fin - xs > M.Sp(40):
            W.texto(cr, res, xs, y2, T_LINEA2, C.C3, 400, fin - xs)
        if k < 1:
            cr.pop_group_to_source()
            cr.paint_with_alpha(k)
        if kh > .01:                                 # al pasar el mouse, la hora le deja su lugar a la flecha de «abrir»
            s = M.Sp(12)
            iconos.dibujar(cr, "flechaNE", xr - s + 2 * (kh - 1), y1 + (h1 - s) / 2 - 2 * (kh - 1), s, C.con_alfa(C.TEXTO_C, .8 * kh), 1.8)
        if ui.get("foco") == id_:
            W.anillo_foco(cr, x0 - SANGRIA + 1, y + 1, w0 + 2 * SANGRIA - 2, FILA_H - 2, W.R_SEL)
    L.bloque(FILA_H, fn, gap=0)


def _esqueleto(L, n=MAX_FILAS):
    """Mientras lee por primera vez: las filas en gris, del mismo alto que las de verdad (al llegar no salta nada)."""
    x0, w0, col = L.xi, L.wi, C.con_alfa(C.TEXTO_C, .08)
    xt = x0 + AV + M.Sp(8)
    h1, h2 = W.medir(L.cr, "Ag", M.P_TXT, 600)[1], W.medir(L.cr, "Ag", T_LINEA2)[1]
    y1 = (FILA_H - h1 - h2 - 1) / 2

    def fn(cr, m, ui, y):
        for i in range(n):
            yy = y + i * FILA_H
            W.rect_redondo(cr, x0, yy + (FILA_H - AV) / 2, AV, AV, AV * .28, col)
            for frac, yc, h in ((.26, y1 + h1 / 2, 12), (.72 - .1 * i, y1 + h1 + 1 + h2 / 2, 10)):
                W.rect_redondo(cr, xt, yy + yc - h / 2, (x0 + w0 - xt) * frac, h, h / 2, col)
    L.bloque(FILA_H * n, fn, 0)


def _es_error(datos):
    return not datos.get("mails") and (datos.get("error") or str(datos.get("texto") or "").lower().startswith("no pude"))


def construir(datos, ahora=None, cr=None, ancho=None):
    """Un widget de Gmail sobre negro, siempre del mismo alto. `ancho`: el del panel de Lexa cuando se abre desde sus
    pestañas (el pie va pegado abajo)."""
    L = Layout(NOMBRE, ancho or ANCHO, cr, compacto=True)
    if ancho:
        L._abajo = M.Sp(7)
    x0, y0, w0 = L.xi, L.y, L.wi
    L.bloques.append((y0, M.P_TARJETA, lambda cr, m, ui, y: tarjeta.negra(cr, x0, y, w0, M.P_TARJETA)))
    L.xi, L.wi, L.y = x0 + PAD_X, w0 - 2 * PAD_X, y0 + PAD_Y
    mails = datos.get("mails") or []
    total = datos.get("total") if isinstance(datos.get("total"), int) else len(mails)
    cargando = bool(datos.get("_actualizando")) and not mails and not datos.get("vacio") and not datos.get("texto")
    _cabecera(L, datos)
    if mails:
        _filtros(L, datos, total)
    y1, n1 = L.y, len(L.bloques)
    if mails:
        f = _filtro(datos)
        todos = _ordenados(datos, ahora)
        filas = todos[:MAX_FILAS]
        ref = _referencia(datos, ahora)
        if not filas:
            L.estado("check", "Nada importante" if f == "importantes" else "Todo leído", "Mirá «Todos» para ver el resto", gap=0)
        for i, m in enumerate(filas):
            _fila(L, i, m, etiqueta_hora(m, ref, ahora), f)
    elif cargando:
        L.y += BTN + M.Sp(4)                         # el lugar del filtro: al llegar los mails no salta nada
        _esqueleto(L)
    elif _es_error(datos):
        L.estado("mail", "No pude leer el correo", "Puede ser la red o el cupo del plan", "reintentar", "Reintentar")
    elif datos.get("texto") == "Sin correo conectado":
        L.estado("mail", "Sin correo conectado", "Falta la fuente de correo en esta compu")
    elif datos.get("texto") and not datos.get("vacio"):
        L.texto_libre(datos["texto"], M.P_TXT, C.C2, 8)
    else:
        L.estado("mail", "Bandeja al día", "No hay mails nuevos" if datos.get("vacio") else "No hay mails para mostrar")
    if len(L.bloques) == n1 + 1 and not cargando and not (mails and filas):       # un solo mensaje: al medio del lugar que queda
        y, h, fn = L.bloques[-1]
        d = max(0, (y0 + M.P_TARJETA - PAD_Y - y1 - h) / 2)
        L.bloques[-1] = (y + d, h, fn)
        for z in L.zonas:
            if z["rect"][1] >= y1:
                z["rect"] = (z["rect"][0], z["rect"][1] + d, *z["rect"][2:])
    L.xi, L.wi, L.y, L._gap = x0, w0, y0 + M.P_TARJETA, 0
    return L.fin()


def reducir(datos, accion, io):
    i = accion["id"]
    if i in ("gmail", "redactar"):
        io.abrir_gmail(redactar=i == "redactar")
        datos = dict(datos, cerrar=True)
    elif i.startswith("correo"):
        filas = _ultimos(datos)         # las mismas filas y en el mismo orden que se dibujaron
        n = int(i[6:])
        if n < len(filas):
            io.abrir_gmail(hilo=filas[n].get("id"), asunto=filas[n].get("asunto"))
            datos = dict(datos, cerrar=True)
    elif i == "filtro":
        v = accion.get("valor")
        if isinstance(v, int) and 0 <= v < len(FILTROS):
            datos = dict(datos, filtro=FILTROS[v][0])
    elif i in ("actualizar", "reintentar"):        # la app lo hace por su hilo (con la flecha girando); esto es el respaldo
        datos = dict(actualizar(io), filtro=_filtro(datos))
    return datos
