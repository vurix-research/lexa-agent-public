"""Menú Avisos (historial), como el Centro de notificaciones de la Mac: una tarjeta por app con su logo (hasta 2 avisos distintos
cada una; los repetidos se cuentan una vez), borrar el grupo con su x, "Borrar todo" y No molestar en el encabezado. Cairo puro: la
ventana solo llama a construir() / dibujar() y a zona_en(). El alto lo mide el layout (tope 875 con scroll dentro)."""
import datetime
import math
import time

from .. import apps_indice as AI, colores as C, estado as E, iconos, medidas as M, piezas as P, widgets as W
from ..avisos import historial as H, vista as V

ANCHO = M.MENUS["avisos"][0]
CAB_H, CAB_BTN = 40, 30                       # encabezado (título, No molestar y Borrar todo) y sus botones
CARD_X, CARD_Y, ICONO, ICONO_GAP = 14, 13, 40, 12      # márgenes de la tarjeta y logo de la app
CERRAR = 26                                   # botón redondo que borra el grupo (aparece al pasar el puntero)
SEP = 10                                      # aire a cada lado de la línea entre dos avisos de la misma app
PIE_H = 38                                    # alto tocable del pie "+N más" / "Ver menos"
DESLIZ = 24                                   # px que se corre al borrar
VACIO_H = 170


def hora_fila(e, ahora):
    hace = ahora - e["ts"]
    if 0 <= hace < 3600:                      # lo reciente se lee mejor como «hace cuánto»
        return "ahora" if hace < 60 else f"hace {int(hace // 60)} min"
    t = datetime.datetime.fromtimestamp(e["ts"])
    dias = (datetime.date.fromtimestamp(ahora) - t.date()).days      # por fecha y no por día del año: el 31 también es «ayer» el 1
    if dias in (0, 1):
        return ("ayer " if dias else "") + f"{t:%H:%M}"
    return f"{t.day} {E.MESES[t.month - 1]}"


class Menu:
    def __init__(self, pw, ph, ctx):
        self.pw, self.ph, self.c = pw, ph, ctx

    @property
    def scroll_max(self):
        return max(0, self.c["total"] - self.c["vis"])

    def zonas(self, cx=M.CX, scroll=0):
        """Zonas en pantalla, de la más a la menos prioritaria: borrar_todo, dnd, borrar (por fila), fila."""
        ox, oy = cx - self.pw / 2, M.YB
        z = []
        for tipo, clave in (("borrar_todo", "borrar_todo"), ("dnd", "dnd_zona")):
            r = self.c.get(clave)
            if r:
                z.append({"tipo": tipo, "id": None, "rect": (ox + r[0], oy + r[1], r[2], r[3])})
        top, bot = self.c["y_lista"], self.c["y_lista"] + self.c["vis"]
        s = min(max(0, scroll), self.scroll_max)
        for f in self.c["filas"]:
            y = f["y"] - s
            if y + f["h"] <= top or y >= bot:
                continue
            cy0, cy1 = max(y, top), min(y + f["h"], bot)
            bx, by = self.pw - P.PAD - 9 - CERRAR, y + 8                 # la x del grupo vive en la esquina de la tarjeta
            by0, by1 = max(by, top), min(by + CERRAR, bot)
            if by1 > by0:
                z.append({"tipo": "borrar_grupo", "id": f["e"]["id"], "ids": f["ids"], "rect": (ox + bx, oy + by0, CERRAR, by1 - by0)})
            if f["mas"] or f["abierta"]:                                 # "+N más" / "Ver menos" (cuando ya están todos): todo el pie de la tarjeta
                py0, py1 = max(y + f["h"] - PIE_H, top), cy1
                if py1 > py0:
                    z.append({"tipo": "mas", "id": f["e"]["id"], "app": f["app"], "ver": len(f["entradas"]) + PASO_MAS if f["mas"] else 0,
                              "rect": (ox + P.PAD, oy + py0, self.pw - 2 * P.PAD, py1 - py0)})
            z.append({"tipo": "fila", "id": f["e"]["id"], "ids": f["ids"], "rect": (ox + P.PAD, oy + cy0, self.pw - 2 * P.PAD, cy1 - cy0)})
        return z

    def dibujar(self, cr, cx=M.CX, pw=None, ph=None, prog=10.0, ui=None):
        ui = ui or {}
        pw = self.pw if pw is None else pw
        ph = self.ph if ph is None else ph
        c = self.c
        cr.save()
        cr.rectangle(cx - pw / 2, M.YB, pw, ph)
        cr.clip()
        cr.translate(cx - self.pw / 2, M.YB)
        V._con_entrada(cr, prog, 0, lambda: _cabecera(cr, self, ui))
        # lista con scroll dentro de su ventana
        cr.save()
        cr.rectangle(0, c["y_lista"], self.pw, c["vis"])
        cr.clip()
        s = min(max(0, ui.get("scroll", 0)), self.scroll_max)
        if not c["filas"]:
            V._con_entrada(cr, prog, 1, lambda: _vacio(cr, self))
        for i, f in enumerate(c["filas"]):
            y = f["y"] - s
            if y + f["h"] < c["y_lista"] or y > c["y_lista"] + c["vis"]:
                continue
            borr = max([ui.get("borrando", {}).get(i, 0.0) for i in f["ids"]] or [0.0])
            V._con_entrada(cr, prog, 1 + min(i, 7), lambda f=f, y=y, borr=borr: _fila(cr, self, f, y, borr, ui))
        if self.scroll_max:                                       # lo que sigue se funde con el negro: nada queda cortado
            if s > 0:
                P.fundido(cr, 0, c["y_lista"], self.pw, min(26, s), abajo=False)
            falta = self.scroll_max - s
            if falta > 0:
                hf = min(64, 24 + falta)
                P.fundido(cr, 0, c["y_lista"] + c["vis"] - hf, self.pw, hf)
        cr.restore()
        cr.restore()


def _cabecera(cr, m, ui):
    c = m.c
    base = c["y_hdr"] + W.linea_base(cr, P.T_TIT, 600)
    a = P.letra(cr, "Avisos", P.PAD + 6, base, P.T_TIT, C.TEXTO_C, 600, track=-.3, base=True)
    if c["dnd"]:
        xl = P.PAD + 6 + a + 10
        P.letra(cr, c["sub_dnd"], xl, base, P.T_CHICO, C.C3, 400, max(20, c["dnd_zona"][0] - xl - 10), base=True)
    x, y, w, h = c["dnd_zona"]
    P.pildora(cr, x, y, h, "No molestar", "luna", c["dnd"], ui.get("hover") == "dnd", fondo=P.TARJETA)
    if c.get("borrar_todo"):
        x, y, w, h = c["borrar_todo"]
        P.pildora(cr, x, y, h, "Borrar todo", None, False, ui.get("hover") == "borrar_todo", fondo=P.TARJETA)


def _vacio(cr, m):
    cx, y = m.pw / 2, m.c["y_lista"] + 26
    W.circulo(cr, cx, y + 28, 28, P.TARJETA)
    iconos.glifo(cr, "campana", cx - 13, y + 15, 26, C.C2)
    for s, yt, px, col, peso in (("Sin avisos", y + 68, P.T_TXT, C.TEXTO_C, 500), ("Lo nuevo aparece acá", y + 90, P.T_CHICO, C.C3, 400)):
        W.texto(cr, s, cx - W.medir(cr, s, px, peso)[0] / 2, yt, px, col, peso)


def _fila(cr, m, f, y, borr, ui):
    """Tarjeta de una app: su logo a la izquierda y, en columna, el nombre, hasta 2 avisos con su hora y '+N más'."""
    e = f["e"]
    cr.save()
    if borr:                                                      # se va corriéndose y apagándose (solo entonces hace falta el grupo)
        cr.translate(DESLIZ * borr, 0)
        cr.push_group()
    hov = ui.get("hover_fila") == e["id"]
    x, w, h = P.PAD, m.pw - 2 * P.PAD, f["h"]
    P.lleno(cr, x, y, w, h, P.RADIO, P.TARJETA)
    P.realce(cr, x, y, w, h, P.RADIO, hov, .045)
    P.logo(cr, AI.icono_de_app(e["app"], e["icono"]), x + CARD_X, y + CARD_Y + 1, ICONO)
    xt, xr = x + CARD_X + ICONO + ICONO_GAP, x + w - CARD_X
    a = P.letra(cr, f["app"], xt, y + CARD_Y, P.T_CHICO, C.C3, 500, f["tw"] - 40)
    if f["no_leido"]:
        W.circulo(cr, xt + a + 10, y + CARD_Y + f["ah"] / 2 + .5, 4, C.LAV)
    if hov:
        P.boton_redondo(cr, x + w - 9 - CERRAR, y + 8, CERRAR, "x", ui.get("hover") == "borrar_grupo", fondo=P.CONTROL_2, col=C.TEXTO_C)
    yy = y + CARD_Y + f["ah"] + 2
    for k, en in enumerate(f["entradas"]):
        if k:
            P.linea(cr, xt, yy + SEP - .5, xr - xt)
            yy += 2 * SEP
        P.letra(cr, en["hora"], xr, yy + 1, P.T_CHICO, C.C3, 400, None, 0, True, der=True)
        if en["titulo"]:
            W.texto(cr, en["titulo"], xt, yy, P.T_TXT, C.TEXTO_C, 600, en["wt"])
            yy += en["th"]
        if en["cuerpo"]:
            W.texto(cr, en["cuerpo"], xt, yy + 1, P.T_CHICO, C.C2, 400, f["tw"] if en["titulo"] else en["wt"], False, en["lineas"], f["lh"])
            yy += 1 + en["bh"]
    if f["mas"] or f["abierta"]:
        s = f"{f['mas']} más" if f["mas"] else "Ver menos"
        act = ui.get("hover_mas") == e["id"]
        th = f["ah"]
        yp = y + h - PIE_H + (PIE_H - th) / 2 - 1
        a = P.letra(cr, s, xt, yp, P.T_CHICO, C.TEXTO_C if act else C.C2, 500)
        iconos.glifo(cr, "abajo" if f["mas"] else "arriba", xt + a + 6, yp + (th - 12) / 2 + .5, 12, C.TEXTO_C if act else C.C2)
    if borr:
        cr.pop_group_to_source()
        cr.paint_with_alpha(max(0.0, 1.0 - borr))
    cr.restore()


MAX_POR_APP = 2
PASO_MAS = 10                   # cada toque en "+N más" suma hasta 10 (con 130 guardados, todos juntos son una lista eterna)


def _distintos(lst):
    """Los avisos de una app sin repetir título y texto (queda el más nuevo de cada uno)."""
    vistos, out = set(), []
    for e in lst:
        k = (e["titulo"], e["cuerpo"])
        if k not in vistos:
            vistos.add(k)
            out.append(e)
    return out


def construir(items, dnd=False, silenciados=0, ahora=None, cr=None, abiertas=None):
    """Mide el menú. items: entradas del historial (cualquier orden); abiertas: {nombre de la app: cuántos mostrar}. Devuelve Menu con su ancho y alto."""
    cr = cr or V._scratch()
    ahora = time.time() if ahora is None else ahora
    hh, yb = P.alto(cr, P.T_TIT, 600), P.ARRIBA + (CAB_H - CAB_BTN) / 2
    c = {"dnd": bool(dnd), "y_hdr": P.ARRIBA + (CAB_H - hh) / 2, "grupos": [], "filas": [], "borrar_todo": None}
    xr = ANCHO - P.PAD - 2
    if items:
        bw = P.ancho_pildora(cr, "Borrar todo")
        c["borrar_todo"] = (xr - bw, yb, bw, CAB_BTN)
        xr -= bw + 8
    dw = P.ancho_pildora(cr, "No molestar", "luna")
    c["dnd_zona"] = c["dnd_rect"] = (xr - dw, yb, dw, CAB_BTN)
    c["y_dnd"] = yb
    c["sub_dnd"] = f"{silenciados} aviso{'' if silenciados == 1 else 's'} guardado{'' if silenciados == 1 else 's'}" if dnd else ""
    c["y_lista"] = P.ARRIBA + CAB_H + 8
    yy = 0.0
    nombres = {a: AI.nombre_de_app(a) for a in {e["app"] for e in items}}
    grupos = {}                               # por el nombre que se lee: dos programas de Paddock son una sola tarjeta
    for e in sorted(items, key=lambda e: (e["ts"], e["id"]), reverse=True):
        grupos.setdefault(nombres[e["app"]], []).append(e)
    tw = ANCHO - 2 * P.PAD - 2 * CARD_X - ICONO - ICONO_GAP
    lh, ah = round(P.T_CHICO * 1.33), P.alto(cr, P.T_CHICO, 500)
    for app, lst in grupos.items():           # el grupo con el aviso más nuevo va primero (dict conserva ese orden)
        entradas = []
        dist = _distintos(lst)
        tope = max(MAX_POR_APP, (abiertas or {}).get(app, 0))
        abierta = tope > MAX_POR_APP and len(dist) > MAX_POR_APP
        for k, e in enumerate(dist[:tope]):
            titulo = AI.limpiar_markdown(e["titulo"]) or AI.limpiar_markdown(e["app"]) or "Aviso"
            cuerpo = AI.limpiar_markdown(e["cuerpo"])
            dup = k > 0 and bool(cuerpo) and titulo == entradas[-1].get("titulo_real")   # mismo título que el de arriba: solo el texto
            hora = hora_fila(e, ahora)
            wt = tw - W.medir(cr, hora, P.T_CHICO)[0] - 14
            th = 0 if dup else W.medir(cr, titulo, P.T_TXT, 600, wt)[1]
            lineas = 4 if abierta else 2 if (k == 0 or dup) else 1
            bh = W.medir(cr, cuerpo, P.T_CHICO, 400, wt if dup else tw, lineas, lh)[1] if cuerpo else 0
            entradas.append({"titulo": "" if dup else titulo, "titulo_real": titulo, "cuerpo": cuerpo, "th": th, "bh": bh, "lineas": lineas,
                             "hora": hora, "wt": wt})
        mas = len(dist) - len(entradas)        # los repetidos no cuentan: "+N más" promete solo lo que se ve al abrir
        h = CARD_Y + ah + 2 + sum(en["th"] + (1 + en["bh"] if en["cuerpo"] else 0) for en in entradas) + 2 * SEP * (len(entradas) - 1)
        h = max(h + (PIE_H if mas or abierta else CARD_Y + 1), 2 * CARD_Y + ICONO + 2)
        e0 = dict(lst[0], titulo=entradas[0]["titulo"])
        h = int(math.ceil(h))
        c["filas"].append({"e": e0, "ids": [e["id"] for e in lst], "y": c["y_lista"] + yy, "h": h, "ah": ah, "tw": tw, "lh": lh, "app": app,
                           "entradas": entradas, "mas": mas, "abierta": abierta,
                           "hora": entradas[0]["hora"], "no_leido": any(not e["leido"] for e in lst)})
        yy += h + P.GAP
    total = yy - P.GAP if yy else VACIO_H
    vis = min(total, M.PH_MAX - c["y_lista"] - (0 if total > M.PH_MAX - c["y_lista"] - P.PAD else P.PAD))    # con scroll la lista llega al borde
    c["total"], c["vis"] = total, vis
    if total > vis:
        c["total"] = total + P.PAD                # al final del recorrido queda el mismo margen que a los costados
    ph = int(math.ceil(c["y_lista"] + vis + (0 if total > vis else P.PAD)))
    return Menu(ANCHO, min(M.PH_MAX, ph), c)
