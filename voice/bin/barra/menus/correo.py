"""Menú Correo (ancho 621, centrado): resumen de los mails sin leer de las últimas 24 h. Fuente: voz-mails-dia --json
(fuente externa de solo lectura que aporta la extensión local; NUNCA envía). Al abrir se ve lo último conocido y, si tiene
más de TTL_ABRIR segundos, se actualiza solo por detrás (cargar_al_abrir). Si la fuente solo trae prosa, se muestra el texto en vez de filas.
Sin extensión local (D.hay_correo() falso) no hay fuente: el menú dice «Sin correo conectado» y no consulta nada."""
from .. import colores as C, estado as E, medidas as M, widgets as W
from ..fuentes import menus as D
from .base import Layout

NOMBRE, ANCHO = "correo", M.MENUS["correo"][0]
MAX_FILAS = 3           # los últimos 3 (uso real, 2026-12-24)
TTL_ABRIR = 120        # cada consulta tarda y gasta: abrir y cerrar seguido no la repite


def fixture():
    return dict(E.cargar_fixture("mails"), _aviso="")


def cargar(io=None):
    if not D.hay_correo():
        return {"mails": [], "total": 0, "texto": "Sin correo conectado", "_aviso": ""}
    d = D.cargar_correo()
    if d is None:
        D.anotar_fixture("correo", "voz-mails-dia")
        return {"mails": [], "total": 0, "vacio": True, "texto": "No pude leer el correo", "_aviso": ""}   # nunca datos de ejemplo
    d = dict(d)
    d.setdefault("mails", [])
    d["_aviso"] = ""
    return d


def vencido():
    """¿Abrir ahora el correo dispara una consulta?"""
    c = D.Cache("correo", TTL_ABRIR)
    return D.hay_correo() and c.leer() is None and not D.correo_fallo(c)


def cargar_al_abrir(io=None):
    """Lo de cargar(), pero con datos de hace TTL_ABRIR como mucho. Si la consulta falla, quedan los mails que ya había."""
    if not D.hay_correo():
        return cargar(io)
    c = D.Cache("correo", TTL_ABRIR)
    antes = c.leer(ignorar_ttl=True)
    d = D.cargar_correo(c)
    if d is None or not (d.get("mails") or d.get("vacio")):
        if antes and antes.get("mails"):
            return dict(antes, _aviso="No pude actualizar: esto es lo último que leí.")
        if d is None:
            return cargar(io)
    d = dict(d, _aviso="No pude actualizar: esto es lo último que leí." if c.leer() is None else "")
    d.setdefault("mails", [])
    return d


T_NOMBRE, T_CUERPO, T_HORA = M.Si(14), M.Si(13), M.Si(12)


def _etq(m):
    e = m.get("etiqueta")
    return str(e).strip()[:18] if e else ""


def _de_y_etiqueta(cr, m, x, y, ancho):
    """Remitente en 600 y, si el mail trae etiqueta real (Facultad…), su chip al lado."""
    de = str(m.get("de", ""))
    W.texto(cr, de, x, y, T_NOMBRE, C.TEXTO_C, 600, ancho)
    e = _etq(m)
    if e:
        xe = x + min(ancho, W.medir(cr, de, T_NOMBRE, 600)[0]) + M.Si(8)
        if xe + W.ancho_etiqueta(cr, e) <= x + ancho + M.Si(60):
            W.etiqueta(cr, xe, y + M.Si(1), e)


def _tarjeta(L, m, hay_imp, solo_imp):
    """Mail destacado (v4 .mail-d): tarjeta con remitente y hora, resumen y botones."""
    cr, xi, wi = L.cr, L.xi, L.wi
    pad = M.Si(14)
    AV = M.Si(26)
    xt = xi + pad + AV + M.Si(10)                        # columna de texto, a la derecha del avatar
    wt = wi - 2 * pad - AV - M.Si(10)
    resumen = (m.get("resumen") or m.get("asunto") or "").strip()
    lh = int(T_CUERPO * 1.4)
    hr = int(W.medir(cr, resumen, T_CUERPO, 400, wt, 3, lh)[1]) if resumen else 0
    bh = M.Si(32)
    h = pad + int(T_NOMBRE * 1.3) + M.Si(6) + hr + M.Si(10) + bh + pad
    et2 = "Ver todos" if solo_imp else "Ver los importantes"
    px = M.Si(13)
    w1 = M.Si(12) * 2 + W.medir(cr, "Abrir en Gmail", px, 500)[0]
    w2 = M.Si(12) * 2 + W.medir(cr, et2, px, 500)[0]
    yb = L.y + h - pad - bh
    L.zona("gmail", "btn", (xi + pad, yb, w1, bh))
    if hay_imp:
        L.zona("importantes", "btn", (xi + pad + w1 + M.Si(8), yb, w2, bh))

    def fn(cr, mm, ui, y):
        W.tarjeta(cr, xi, y, wi, h)
        W.avatar(cr, xi + pad, y + pad, AV, m.get("de", ""))
        _de_y_etiqueta(cr, m, xt, y + pad, wt - M.Si(70))
        if m.get("hora"):
            W.texto_der(cr, str(m["hora"]), xi + wi - pad, y + pad + M.Si(2), T_HORA, C.C3, 400, True)
        if resumen:
            W.texto(cr, resumen, xt, y + pad + int(T_NOMBRE * 1.3) + M.Si(6), T_CUERPO, C.C2, 400, wt, False, 3, lh)
        yy = y + h - pad - bh
        W.btn_chico(cr, xi + pad, yy, bh, "Abrir en Gmail", prim=True, hover=ui.get("hover") == "gmail", px=px)
        if hay_imp:
            W.btn_chico(cr, xi + pad + w1 + M.Si(8), yy, bh, et2, hover=ui.get("hover") == "importantes", px=px)
    return L.bloque(h, fn)


def _fila_mail(L, id_, m, ultimo=False):
    """Fila de mail (v4 .mail): remitente en 600 y hora mono a la derecha; asunto debajo en c2; filete entre filas.
    Tocarla abre ese mail en Gmail."""
    cr, xi, wi = L.cr, L.xi, L.wi
    h = int(T_NOMBRE * 1.3) + M.Si(4) + int(T_CUERPO * 1.3) + M.Si(14)
    AV = M.Si(26)
    xt = xi + M.Si(4) + AV + M.Si(10)
    L.zona(id_, "mail", (xi, L.y, wi, h), foco=False)

    def fn(cr, mm, ui, y):
        W.hover_suave(cr, xi, y, wi, h - 1, W.R_SEL, ui.get("hover") == id_)
        W.avatar(cr, xi + M.Si(4), y + M.Si(5), AV, m.get("de", ""))
        _de_y_etiqueta(cr, m, xt, y + M.Si(4), wi - AV - M.Si(100))
        if m.get("hora"):
            W.texto_der(cr, str(m["hora"]), xi + wi - M.Si(4), y + M.Si(6), T_HORA, C.C3, 400, True)
        W.texto(cr, m.get("asunto", ""), xt, y + M.Si(4) + int(T_NOMBRE * 1.3) + M.Si(4), T_CUERPO, C.C2, 400, wi - AV - M.Si(24))
        if not ultimo:                               # macOS: filete fino desde el texto, nunca bajo la última fila
            cr.rectangle(xt, y + h - 1, xi + wi - xt, 1)
            cr.set_source_rgba(*C.FILETE)
            cr.fill()
    return L.bloque(h, fn, gap=0)


G_NOMBRE, G_ASUNTO, G_RESUMEN, G_AV = M.Si(16), M.Si(15), M.Si(14), M.Si(36)      # desde las pestañas: letra grande


def _mail_grande(L, id_, m, ultimo=False):
    """Mail en el panel de Lexa: remitente, asunto y resumen con letra grande. Toda la fila abre ese mail en Gmail."""
    cr, xi, wi = L.cr, L.xi, L.wi
    xt = xi + M.Si(8) + G_AV + M.Si(14)
    wt = xi + wi - M.Si(8) - xt
    asunto = str(m.get("asunto") or "").strip()
    resumen = str(m.get("resumen") or "").strip()
    if not asunto:
        asunto, resumen = resumen, ""
    if resumen == asunto:
        resumen = ""
    pad, lh = M.Si(11), int(G_RESUMEN * 1.4)
    h1, h2 = int(G_NOMBRE * 1.35), int(G_ASUNTO * 1.4)
    h3 = M.Si(2) + int(W.medir(cr, resumen, G_RESUMEN, 400, wt, 2, lh)[1]) if resumen else 0
    h = pad + h1 + h2 + h3 + pad
    L.zona(id_, "mail", (xi, L.y, wi, h), foco=False)

    def fn(cr, mm, ui, y):
        W.hover_suave(cr, xi, y, wi, h, W.R_SEL + M.Si(4), ui.get("hover") == id_)
        W.avatar(cr, xi + M.Si(8), y + pad + M.Si(2), G_AV, m.get("de", ""))
        hora = str(m.get("hora") or "")
        wh = W.medir(cr, hora, G_RESUMEN, 400, mono=True)[0] + M.Si(14) if hora else 0
        de, e = str(m.get("de", "")), _etq(m)
        we = W.ancho_etiqueta(cr, e) + M.Si(10) if e else 0
        W.texto(cr, de, xt, y + pad, G_NOMBRE, C.TEXTO_C, 600, wt - wh - we)
        if e:
            W.etiqueta(cr, xt + min(wt - wh - we, W.medir(cr, de, G_NOMBRE, 600)[0]) + M.Si(10), y + pad + M.Si(2), e)
        if hora:
            W.texto_der(cr, hora, xi + wi - M.Si(8), y + pad + M.Si(1), G_RESUMEN, C.C3, 400, True)
        W.texto(cr, asunto, xt, y + pad + h1, G_ASUNTO, C.TEXTO_C if resumen else C.C2, 400, wt)
        if resumen:
            W.texto(cr, resumen, xt, y + pad + h1 + h2 + M.Si(2), G_RESUMEN, C.C3, 400, wt, False, 2, lh)
        if not ultimo:
            cr.rectangle(xt, y + h - 1, wt, 1)
            cr.set_source_rgba(*C.FILETE)
            cr.fill()
    return L.bloque(h, fn, gap=0)


def _repartir(datos):
    """(destacado, las filas de abajo) según el filtro de importantes."""
    mails = datos.get("mails") or []
    imp = [m for m in mails if m.get("importante")]
    if datos.get("solo_imp") and imp:
        mails = imp
    if not mails:
        return None, []
    d = (imp or mails)[0]
    return d, [m for m in mails if m is not d][:MAX_FILAS - 1]


def _ultimos(datos):
    """Los MAX_FILAS mails más nuevos, en el orden de la fuente (o los importantes, si está puesto ese filtro)."""
    mails = datos.get("mails") or []
    return ((datos.get("solo_imp") and [m for m in mails if m.get("importante")]) or mails)[:MAX_FILAS]


def link_mail(m):
    """Búsqueda de Gmail por asunto (la fuente no trae el id del mail); sin asunto, la bandeja."""
    from urllib.parse import quote
    a = " ".join(str(m.get("asunto") or "").replace('"', " ").split())
    base = "https://mail.google.com/mail/u/0/"
    return base + "#search/" + quote('subject:("%s")' % a, safe="") if a else base + "#inbox"


def construir(datos, ahora=None, cr=None, ancho=None):
    """`ancho`: el del panel de Lexa cuando se abre desde sus pestañas."""
    L = Layout(NOMBRE, ancho or ANCHO, cr)
    mails = datos.get("mails") or []
    solo_imp = bool(datos.get("solo_imp"))
    imp = [m for m in mails if m.get("importante")]
    total = datos.get("total") if isinstance(datos.get("total"), int) else len(mails)
    if solo_imp and imp:
        mails = imp
    if mails:
        L.cabecera("Correo de hoy", "Actualizando…" if datos.get("_actualizando") else f"{total} nuevos" + (f", {len(imp)} importan" if imp else ""))
        destacado, resto = _repartir(datos)
        if ancho:                     # en las pestañas: los últimos, todos iguales y grandes, el más nuevo primero
            todos = _ultimos(datos)
            for i, m in enumerate(todos):
                _mail_grande(L, f"correo{i}", m, i == len(todos) - 1)
            L.y += M.Si(12)
            resto = []
        else:
            _tarjeta(L, destacado, bool(imp), solo_imp)
        if resto:
            L.tarjeta_abrir(M.Si(6))
            for i, m in enumerate(resto):
                _fila_mail(L, f"mail{i}", m, i == len(resto) - 1)
            L.tarjeta_cerrar()
        vistos = min(len(mails), MAX_FILAS)
        if total > vistos and not solo_imp:
            L.texto_libre(f"y {total - vistos} más en la bandeja", W.T_SEC, C.C3, 1)
    elif datos.get("vacio"):
        L.vacio("Sin mails nuevos")
    elif datos.get("texto"):
        L.texto_libre(datos["texto"], W.T_TIT, C.C2, 8)
    else:
        L.vacio("Sin datos de correo")
    filtro = [{"id": "importantes", "texto": "Ver todos" if solo_imp else "Ver los importantes"}] if ancho and imp else []
    L.botones(filtro + [{"id": "gmail", "texto": "Abrir Gmail", "prim": True}])
    if datos.get("_aviso"):
        L.texto_libre(datos["_aviso"], W.T_MONO, C.C3, 2)
    return L.fin()


def reducir(datos, accion, io):
    if accion["id"] == "gmail":
        io.abrir("https://mail.google.com/mail/u/0/#inbox")
    elif accion["id"].startswith("correo"):
        todos = _ultimos(datos)
        i = int(accion["id"][6:])
        if i < len(todos):
            io.abrir(link_mail(todos[i]))
    elif accion["id"].startswith("mail"):
        resto = _repartir(datos)[1]
        i = int(accion["id"][4:])
        if i < len(resto):
            io.abrir(link_mail(resto[i]))
    elif accion["id"] == "importantes":
        datos = dict(datos, solo_imp=not datos.get("solo_imp"))
    return datos
