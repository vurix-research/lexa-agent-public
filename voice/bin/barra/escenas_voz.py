"""Escenas de la VOZ de Lexa del v4 dibujadas con Cairo puro y el motor de la barra (medidas, colores, widgets).
Escuchando, pensando y aviso reutilizan las funciones de voz_isla.py (mismo dibujo que la burbuja vieja); hablando,
respuesta con tabla, orden F12 con Deshacer, agenda y reuniones se arman con menus.base.Layout.
Todas devuelven un objeto con pw, ph, zonas(cx) y dibujar(cr, cx, pw, ph, prog, ui): el panel central de la barra.
`ui` trae "t" (segundos de animación), "ahora" (epoch, para cuentas regresivas y Deshacer) y "hover" (id de zona)."""
import math
import os
import time

import cairo

import voz_isla as VI

from . import anim, colores as C, figuras, iconos, juegos as JG, medidas as M, texto as TX, widgets as W
from .avisos import vista as V
from .menus import base

Si = M.Si
T12, T14, T16, T20, T28 = Si(12), Si(14), Si(16), Si(20), Si(28)      # 17, 20, 23, 28, 40
LAV, TXT = C.LAV, C.TEXTO_C
SEG_ORDEN_VIS = 8.0       # el Deshacer dura 8 s: la barrita fina de la orden se vacía en ese tiempo


# ------------------------------------------------------------------ texto con karaoke (Pango)
def _bytes_hasta_palabra(s, n):
    """Índice (en bytes UTF-8) donde terminan las primeras n palabras de s."""
    if n <= 0:
        return 0
    cuenta, en_pal = 0, False
    for i, ch in enumerate(s):
        if ch.isspace():
            if en_pal:
                en_pal = False
        elif not en_pal:
            en_pal = True
            cuenta += 1
            if cuenta > n:
                return len(s[:i].rstrip().encode("utf-8"))
    return len(s.encode("utf-8"))


def karaoke(cr, x, y, s, palabra, px, ancho, lineas=3, lh=None, peso=400):
    """Texto con las primeras `palabra` palabras en color pleno y el resto atenuado (como .leida del v4)."""
    lo = V._lay(cr, s, px, peso, ancho, lineas, lh)
    if lo is None or not TX.HAY_PANGO or palabra is None:
        V._poner_t(cr, s, x, y, px, TXT if palabra is None else C.C3, peso, ancho, lineas, lh)
        return
    P = TX.Pango

    def attr(a, c, i0, i1):
        a.start_index, a.end_index = i0, i1
        return a
    lista = P.AttrList()
    fin = len(s.encode("utf-8"))
    corte = _bytes_hasta_palabra(s, int(palabra))
    for i0, i1, col in ((0, fin, C.C3), (0, corte, TXT)):
        if i1 <= i0:
            continue
        lista.insert(attr(P.attr_foreground_new(int(col[0] * 65535), int(col[1] * 65535), int(col[2] * 65535)), col, i0, i1))
        lista.insert(attr(P.attr_foreground_alpha_new(int(col[3] * 65535)), col, i0, i1))
    lo.set_attributes(lista)
    cr.save()
    cr.new_path()
    cr.move_to(x, y)
    TX.PangoCairo.show_layout(cr, lo)
    cr.restore()
    cr.new_path()


PALABRAS_POR_SEG = 2.8      # ritmo de la voz de Lexa, para seguir el subtítulo cuando no llega la palabra exacta


def _paso(cr, px, peso):
    """Alto real de un renglón de subtítulo (Pango no aplica el interlineado pedido: se usa el que dibuja de verdad)."""
    lo = TX.layout(cr, "Ag\nAg", px, peso, False, False, 10 ** 4, elipsis=False) if TX.HAY_PANGO else None
    return lo.get_size()[1] / 2 / TX.Pango.SCALE if lo else px * 1.2


def subtitulos(cr, x, y, s, palabra, px, ancho, lineas, lh, peso=400):
    """Subtítulos que rodan: muestra `lineas` renglones y, a medida que Lexa habla, la frase de arriba sube y se va
    mientras entra la siguiente por abajo. Lo ya dicho en color pleno, lo que falta atenuado."""
    lo = TX.layout(cr, s, px, peso, False, False, ancho, elipsis=False) if TX.HAY_PANGO else None
    if lo is None:
        V._poner_t(cr, s, x, y, px, TXT, peso, ancho, lineas, lh)
        return
    P = TX.Pango
    n = lo.get_line_count()
    lh = _paso(cr, px, peso)
    palabra = None if palabra is None else max(0.0, float(palabra))
    # renglón (con fracción) que se está diciendo
    datos_b = s.encode("utf-8")
    pos = 0.0
    if palabra is not None and n > 0:
        for i in range(n):
            ln = lo.get_line_readonly(i)
            antes = len(datos_b[:ln.start_index].split())
            en = max(1, len(datos_b[ln.start_index:ln.start_index + ln.length].split()))
            if palabra < antes + en or i == n - 1:
                pos = i + max(0.0, min(1.0, (palabra - antes) / en))
                break
    desfase = max(0.0, min(n - lineas, pos - (lineas - 1))) if n > lineas else 0.0
    lista = P.AttrList()
    fin = len(datos_b)
    corte = fin if palabra is None else _bytes_hasta_palabra(s, int(palabra))
    for i0, i1, col in ((0, fin, C.C3), (0, corte, TXT)):
        if i1 <= i0:
            continue
        for a in (P.attr_foreground_new(int(col[0] * 65535), int(col[1] * 65535), int(col[2] * 65535)),
                  P.attr_foreground_alpha_new(int(col[3] * 65535))):
            a.start_index, a.end_index = i0, i1
            lista.insert(a)
    lo.set_attributes(lista)
    cr.save()
    cr.rectangle(x, y, ancho + 4, lineas * lh)
    cr.clip()
    cr.push_group()
    cr.move_to(x, y - desfase * lh)
    TX.PangoCairo.show_layout(cr, lo)
    cr.pop_group_to_source()
    if desfase > 0.01:                      # el renglón que se va se desvanece arriba
        m = cairo.LinearGradient(0, y, 0, y + lh)
        m.add_color_stop_rgba(0, 0, 0, 0, 0.0)
        m.add_color_stop_rgba(1, 0, 0, 0, 1.0)
        cr.mask(m)
        cr.rectangle(x, y + lh, ancho + 4, lineas * lh)
        cr.clip()
        cr.paint()
    else:
        cr.paint()
    cr.restore()
    cr.new_path()


PISO_NIVEL = 0.18         # la onda siempre se mueve un poco, aunque el micrófono esté en silencio (como en el v4)


def nivel_vivo(ui, datos, defecto=0.0):
    """Nivel del micrófono 0..1 para las barras: el de `ui` (la barra lo pasa en vivo en cada cuadro) o el de los datos."""
    v = ui.get("nivel_mic") if ui.get("nivel_mic") is not None else (datos or {}).get("nivel_mic")
    try:
        v = float(v) if v is not None else defecto
    except (TypeError, ValueError):
        v = defecto
    return max(PISO_NIVEL, min(1.0, v))


def _citas(s):
    """[(i0, i1)] en bytes UTF-8 de cada racha de superíndices (¹²³…) del texto: las citas, en lavanda."""
    sup = "¹²³⁴⁵⁶⁷⁸⁹⁰"
    out, pos, ini = [], 0, None
    for ch in s:
        n = len(ch.encode("utf-8"))
        if ch in sup:
            ini = pos if ini is None else ini
        elif ini is not None:
            out.append((ini, pos))
            ini = None
        pos += n
    if ini is not None:
        out.append((ini, pos))
    return out


def texto_citas(cr, x, y, s, px, ancho, lineas=6, lh=None, peso=400):
    """Texto normal con las citas ¹²³ en lavanda (el <sup> del v4)."""
    marcas = _citas(s)
    lo = V._lay(cr, s, px, peso, ancho, lineas, lh)
    if lo is None or not TX.HAY_PANGO or not marcas:
        V._poner_t(cr, s, x, y, px, TXT, peso, ancho, lineas, lh)
        return
    P = TX.Pango
    lista = P.AttrList()
    fin = len(s.encode("utf-8"))
    for i0, i1, col in [(0, fin, TXT)] + [(a, b, LAV) for a, b in marcas]:
        for a in (P.attr_foreground_new(int(col[0] * 65535), int(col[1] * 65535), int(col[2] * 65535)),
                  P.attr_foreground_alpha_new(int(col[3] * 65535))):
            a.start_index, a.end_index = i0, i1
            lista.insert(a)
    lo.set_attributes(lista)
    cr.save()
    cr.new_path()
    cr.move_to(x, y)
    TX.PangoCairo.show_layout(cr, lo)
    cr.restore()
    cr.new_path()


def _alto(cr, s, px, peso, ancho, lineas, lh=None):
    return V._medir_t(cr, s, px, peso, ancho, lineas, lh)[1]


# ------------------------------------------------------------------ escenas con dibujo de voz_isla (alto fijo)
class EscenaFija:
    """Panel dibujado por una función de voz_isla: fn(cr, datos, ancho, alto, t, progreso). Origen = esquina del panel."""

    def __init__(self, nombre, ph, fn, datos, zonas=(), pw=None):
        self.nombre, self.pw, self.ph = nombre, pw or M.PW, int(min(M.PH_MAX, ph))
        self.fn, self.datos, self.zonas_local = fn, datos, list(zonas)

    def zonas(self, cx=M.CX, scroll=0):
        ox = cx - self.pw / 2
        return [dict(z, rect=(ox + z["rect"][0], M.YB + z["rect"][1], z["rect"][2], z["rect"][3])) for z in self.zonas_local]

    def dibujar(self, cr, cx=M.CX, pw=None, ph=None, prog=10.0, ui=None):
        ui = ui or {}
        pw = self.pw if pw is None else pw
        ph = self.ph if ph is None else ph
        cr.save()
        cr.rectangle(cx - pw / 2, M.YB, pw, ph)
        cr.clip()
        cr.translate(cx - self.pw / 2, M.YB)
        datos = dict(self.datos, nivel_mic=nivel_vivo(ui, self.datos)) if self.nombre == "escuchando" else self.datos
        self.fn(cr, datos, self.pw, self.ph, ui.get("t", 0.0), max(0.0, prog))
        cr.restore()


def escuchando(datos, cr=None):
    return EscenaFija("escuchando", VI.ESCENAS["escuchando"][0], VI.dibujar_escuchando, datos, pw=M.PW_C)


def _pensando_pasos(datos):
    pasos = [str(p).strip() for p in (datos.get("pasos") or []) if str(p).strip()][:5]
    n = max(1, len(pasos))
    try:
        i = max(0, min(int(datos.get("paso") or 0), n - 1))
    except (TypeError, ValueError):
        i = 0
    return (pasos[i] if pasos else "Pensando…"), i + 1, n


def aviso(datos, cr=None):
    """Aviso de Lexa (esfera.aviso / escena aviso): título, texto y hasta 2 botones; los botones son zonas 'aviso:<i>'."""
    g = VI.aviso_geometria(datos, cr)
    zonas = [{"id": f"aviso:{i}", "tipo": "boton", "rect": tuple(r)} for i, r in enumerate(g["botones"])]
    return EscenaFija("aviso", g["alto"], VI.dibujar_aviso, datos, zonas)


# ------------------------------------------------------------------ cinta (Opción A, oído abierto)
class Cinta:
    """UNA misma tira fija de 56 px y 460 de ancho para reposo, escuchando, pensando y hablando: Nudo | espacio central |
    h:mm:ss y botón de apagado (dibujo de voz_isla.dibujar_cinta). Si hay datos["tabla"], la tarjeta va aparte, 10 px
    debajo, fuera del contorno del panel (no es parte de la cinta). Medidas de la maqueta en px reales (sin K, sin Escala)."""

    def __init__(self, datos):
        self.nombre, self.datos = "cinta", dict(datos or {})
        self.pw, self.ph = VI.CINTA_W, VI.CINTA_H
        self.t0 = time.time()
        self.tabla = VI.tabla_de(self.datos)
        self.alto_tarjeta = VI.alto_tarjeta(self.datos)
        bx, by, bs = VI.cinta_geometria(self.pw)["boton"]
        # sin oído prendido (una orden por F12) no hay botón de apagado: no hay nada que apagar
        self.zonas_local = ([{"id": "apagar", "tipo": "boton", "rect": (bx - 4, by - 4, bs + 8, bs + 8)}]
                            if self.datos.get("oido_on", True) else [])

    def zonas(self, cx=M.CX, scroll=0):
        ox = cx - self.pw / 2
        return [dict(z, rect=(ox + z["rect"][0], M.YB + z["rect"][1], z["rect"][2], z["rect"][3])) for z in self.zonas_local]

    def _datos_ui(self, ui):
        d = dict(self.datos)
        ahora = ui.get("ahora", time.time())
        d["estado_visual"] = d.get("estado_visual") or "oido"
        d["nivel_mic"] = nivel_vivo(ui, d) if d["estado_visual"] == "escuchando" else float(ui.get("nivel_mic") or 0.0)
        d["oido_seg"] = max(0.0, ahora - float(d["oido_desde"])) if d.get("oido_desde") else float(d.get("oido_seg") or 0.0)
        d["sub_seg"] = max(0.0, ahora - float(d.get("ts") or self.t0))
        return d

    def dibujar(self, cr, cx=M.CX, pw=None, ph=None, prog=10.0, ui=None):
        ui = ui or {}
        ph = self.ph if ph is None else ph
        d = self._datos_ui(ui)
        cr.save()
        cr.rectangle(cx - self.pw / 2, M.YB, self.pw, max(0, min(ph, self.ph)))
        cr.clip()
        cr.translate(cx - self.pw / 2, M.YB)
        VI.dibujar_cinta(cr, d, self.pw, self.ph, ui.get("t", 0.0), max(0.0, prog))
        cr.restore()
        if self.tabla and ph >= self.ph - 1 and prog > 0:         # tarjeta aparte: aparece cuando la cinta ya está abierta
            cr.save()
            cr.translate(cx - VI.TARJETA_W / 2, M.YB + self.ph + VI.CINTA_GAP)
            VI.dibujar_tarjeta(cr, self.datos, VI.TARJETA_W)
            cr.restore()


def cinta(datos, cr=None):
    return Cinta(datos)


# ------------------------------------------------------------------ escenas con Layout
def _cab_mono(L, titulo, der=None):
    """Cabecera mono lavanda (ESCUCHANDO, HABLANDO…) con un dato a la derecha."""
    h = Si(20)

    def fn(cr, m, ui, y):
        W.texto(cr, titulo, L.xi, y, T12, LAV, 500, 400, True)
        if der:
            W.texto_der(cr, der, L.xi + L.wi, y, T12, C.C3, 400, True)
    L.bloque(h, fn, Si(8))


def pensando(datos, cr=None):
    """v4 'Pensando': el paso actual (16/500), una barrita fina que corre y 'N de M' + modelo en mono. Los pasos los publican
    voz-charla / voz-modo-charla (pildora.json: pasos, paso, modelo)."""
    L = base.Layout("pensando", M.PW_C, cr)
    paso, n_paso, n = _pensando_pasos(datos)
    modelo = str(datos.get("modelo") or ("Haiku" if datos.get("modo") == "f12" else "Sonnet"))
    hp = Si(24)

    def fn_paso(cr, m, ui, y):
        W.texto(cr, paso, L.xi, y + (hp - W.medir(cr, "Ag", T16, 500)[1]) / 2, T16, TXT, 500, L.wi)
    L.bloque(hp, fn_paso)
    hb = max(2, Si(2))

    def fn_barra(cr, m, ui, y):
        cr.set_source_rgba(*C.FILETE)
        cr.rectangle(L.xi, y, L.wi, hb)
        cr.fill()
        t = ui.get("t", 0.0)
        ancho = L.wi * 0.28
        x0 = L.xi - ancho + (L.wi + ancho) * ((t % 1.4) / 1.4)       # barre: entra por la izquierda y sale por la derecha
        a, b = max(x0, L.xi), min(x0 + ancho, L.xi + L.wi)
        if b > a:
            cr.save()
            cr.rectangle(a, y, b - a, hb)
            cr.clip()
            g = cairo.LinearGradient(x0, 0, x0 + ancho, 0)
            g.add_color_stop_rgba(0, LAV[0], LAV[1], LAV[2], 0)
            g.add_color_stop_rgba(0.4, LAV[0], LAV[1], LAV[2], 1)
            g.add_color_stop_rgba(1, LAV[0], LAV[1], LAV[2], 1)
            cr.set_source(g)
            cr.rectangle(x0, y, ancho, hb)
            cr.fill()
            cr.restore()
    L.bloque(hb, fn_barra)
    hm = int(W.medir(cr or L.cr, "Ag", T12, 400, mono=True)[1])

    def fn_meta(cr, m, ui, y):
        W.texto(cr, f"{n_paso} de {n}", L.xi, y, T12, C.C3, 400, L.wi, True)
        W.texto_der(cr, modelo, L.xi + L.wi, y, T12, C.C3, 400, True)
    L.bloque(hm, fn_meta)
    return L.fin()


def hablando(datos, cr=None):
    sub = datos.get("subtitulo") or {}
    s = str(sub.get("texto") or datos.get("texto") or "").strip()
    pal = sub.get("palabra")
    L = base.Layout("hablando", M.PW_C, cr)
    _cab_mono(L, "HABLANDO")
    lh = Si(26)
    n = 4
    hh = min(n * lh, max(lh, _alto(L.cr, s or "Ag", T20, 500, L.wi, n, lh)))
    L.bloque(hh, lambda cr, m, ui, y: karaoke(cr, L.xi, y, s, pal, T20, L.wi, n, lh, 500) if s else
             W.texto(cr, "…", L.xi, y, T20, C.C3, 400, L.wi), Si(16))
    bh = Si(28)

    def ondas(cr, m, ui, y):
        VI._barras_voz(cr, L.xi, y, L.wi, bh, 0.45, ui.get("t", 0.0))
    L.bloque(bh, ondas)
    return L.fin()


def _tabla(L, t):
    """Tabla del v4: borde filete, radio 12, encabezado de 32, filas de 40, primera columna en negrita, resto mono."""
    cols = [str(c) for c in (t.get("cols") or [])]
    filas = [[str(c) for c in f] for f in (t.get("filas") or [])][:8]
    n = max(len(cols), max((len(f) for f in filas), default=0))
    if not n:
        return None
    cr, pad = L.cr, Si(12)
    nat = []
    for j in range(n):
        celdas = ([cols[j]] if j < len(cols) else []) + [f[j] for f in filas if j < len(f)]
        nat.append(max(W.medir(cr, c, Si(13), 400, 10 ** 4)[0] for c in celdas) + 2 * pad if celdas else 2 * pad)
    tot = sum(nat)
    anchos = [w * L.wi / tot for w in nat]      # sobra lugar: se reparte proporcional; falta: se achica (con elipsis)
    h_enc, h_fila = Si(32), Si(40)
    h = (h_enc if cols else 0) + h_fila * len(filas)

    def fn(cr, m, ui, y):
        x0 = L.xi
        W.rect_redondo(cr, x0, y, L.wi, h, Si(12), C.FILETE)
        W.rect_redondo(cr, x0 + 1, y + 1, L.wi - 2, h - 2, Si(12) - 1, C.INV)
        yy = y
        if cols:
            x = x0
            for j, c in enumerate(cols):
                W.texto(cr, c, x + pad, yy + (h_enc - W.medir(cr, c, T12, 500)[1]) / 2, T12, C.C3, 500, anchos[j] - 2 * pad)
                x += anchos[j]
            yy += h_enc
            cr.set_source_rgba(*C.FILETE)
            cr.rectangle(x0 + 1, yy - 1, L.wi - 2, 1)
            cr.fill()
        for i, f in enumerate(filas):
            x = x0
            for j in range(n):
                c = f[j] if j < len(f) else ""
                px, peso, mono, col = (T14, 600, False, TXT) if j == 0 else (Si(13), 400, True, C.C2)
                W.texto(cr, c, x + pad, yy + (h_fila - W.medir(cr, c, px, peso)[1]) / 2, px, col, peso, anchos[j] - 2 * pad, mono)
                x += anchos[j]
            yy += h_fila
            if i < len(filas) - 1:
                cr.set_source_rgba(*C.FILETE)
                cr.rectangle(x0 + 1, yy - 1, L.wi - 2, 1)
                cr.fill()
    return h, fn


def respuesta(datos, cr=None):
    L = base.Layout("respuesta", M.PW_C, cr)
    cr = L.cr
    preg = str(datos.get("pregunta") or "").strip()
    if preg:
        L.bloque(_alto(cr, preg, T14, 400, L.wi, 2), lambda cr, m, ui, y: W.texto(cr, preg, L.xi, y, T14, C.C3, 400, L.wi, False, 2), Si(8))
    pal = datos.get("palabra")
    resto = int(pal) if pal is not None else None
    lh = int(T16 * 1.5)
    for p in [str(p) for p in (datos.get("parrafos") or []) if str(p).strip()][:3]:
        nw = len(p.split())
        este = None if resto is None else max(0, min(nw, resto))
        if resto is not None:
            resto -= nw
        L.bloque(_alto(cr, p, T16, 400, L.wi, 4, lh), lambda cr, m, ui, y, p=p, este=este: karaoke(cr, L.xi, y, p, este, T16, L.wi, 4, lh), Si(8))
    t = _tabla(L, datos.get("tabla") or {})
    if t:
        L.y += Si(8)        # el v4 separa la tabla con e4 (16): ya hay 8 del gap anterior
        L.bloque(t[0], t[1])
    texto_copia = "\n".join([preg] + [str(p) for p in datos.get("parrafos") or []] +
                            ["\t".join(map(str, f)) for f in (datos.get("tabla") or {}).get("filas", [])]).strip()
    nota = "Solo órdenes: no la lee" if datos.get("modo") == "f12" else "La voz lee el texto, la tabla queda"
    h = W.BTN_H

    def acciones(cr, m, ui, y):
        bw = W.medir(cr, "Copiar", T14, 600)[0] + 2 * Si(16)
        W.btn(cr, L.xi, y, bw, h, "Copiar", False, ui.get("hover") == "copiar")
        W.texto_der(cr, nota, L.xi + L.wi, y + (h - W.medir(cr, nota, T12, 400)[1]) / 2, T12, C.C3, 400, True)
    y = L.bloque(h, acciones)
    bw = W.medir(cr, "Copiar", T14, 600)[0] + 2 * Si(16)
    L.zona("copiar", "btn", (L.xi, y, bw, h), foco=False, texto=texto_copia)
    return L.fin()


def orden(datos, cr=None):
    L = base.Layout("orden", M.PW_C, cr)
    cr = L.cr
    txt = str(datos.get("texto") or "Listo").strip()
    d = datos.get("deshacer") if isinstance(datos.get("deshacer"), dict) else None
    L.bloque(_alto(cr, txt, T20, 500, L.wi, 3, int(T20 * 1.2)), lambda cr, m, ui, y: W.texto(cr, txt, L.xi, y, T20, TXT, 500, L.wi, False, 3, int(T20 * 1.2)), Si(16))
    if d:
        def vence(cr, m, ui, y):
            h = Si(2)
            W.rect_redondo(cr, L.xi, y, L.wi, h, h / 2, C.FILETE)
            ahora = ui.get("ahora", time.time())
            frac = max(0.0, min(1.0, (float(d.get("vence", 0)) - ahora) / SEG_ORDEN_VIS))
            if frac > 0:
                W.rect_redondo(cr, L.xi, y, max(h, L.wi * frac), h, h / 2, C.C2)
        L.bloque(Si(2), vence, Si(16))
    nota = "F12 · hace %d s · se cierra sola" % int(datos.get("hace_s") or 0)
    h = W.BTN_H
    bw = W.medir(cr, "Deshacer", T14, 600)[0] + 2 * Si(16)

    def acciones(cr, m, ui, y):
        if d:
            W.btn(cr, L.xi, y, bw, h, "Deshacer", True, ui.get("hover") == "deshacer")
        W.texto_der(cr, nota, L.xi + L.wi, y + (h - W.medir(cr, nota, T12, 400)[1]) / 2, T12, C.C3, 400, True)
    y = L.bloque(h, acciones)
    if d:
        L.zona("deshacer", "btn", (L.xi, y, bw, h), foco=False)
    return L.fin()



# ---- agenda
def _lista(L, filas):
    """Lista del v4: hora mono | título | donde. filas: [{hora, titulo, donde, estado: pas|prox|fut|ahora}]."""
    cr = L.cr
    alto = {"ahora": Si(16)}
    hf = Si(40)
    total = sum(alto.get(f.get("estado"), hf) for f in filas)
    if not filas:
        return 0, None

    def fn(cr, m, ui, y):
        yy = y
        for i, f in enumerate(filas):
            est = f.get("estado", "fut")
            h = alto.get(est, hf)
            if est == "ahora":
                W.texto(cr, f.get("hora", ""), L.xi, yy + (h - W.medir(cr, "00", T12, 500)[1]) / 2, T12, LAV, 500, Si(56), True)
                cr.set_source_rgba(*LAV)
                cr.rectangle(L.xi + Si(56) + Si(12), yy + h / 2, L.wi - Si(56) - Si(12), 1)
                cr.fill()
                yy += h
                continue
            if i > 0 and filas[i - 1].get("estado") != "ahora":
                cr.set_source_rgba(*C.FILETE)
                cr.rectangle(L.xi, yy, L.wi, 1)
                cr.fill()
            pas, prox = est == "pas", est == "prox"
            tc, qc, dc = (C.C3, C.C3, C.C3) if pas else (C.C2, TXT, LAV if prox else C.C2)
            hora = str(f.get("hora", ""))
            donde = str(f.get("donde", ""))
            xd = L.xi + L.wi - float(f.get("donde_px") or 0)      # lugar para el botón Entrar
            dw = W.medir(cr, donde, T14, 400)[0] if donde else 0
            dw = min(dw, L.wi * .4)                                  # una dirección larga no se come el título
            ty = yy + (h - W.medir(cr, "Ag", T14, 500)[1]) / 2
            W.texto(cr, hora, L.xi, yy + (h - W.medir(cr, hora, T12, 500)[1]) / 2, T12, tc, 500, Si(56), True)
            xq = L.xi + Si(56) + Si(12)
            W.texto(cr, str(f.get("titulo", "")), xq, ty, T14, qc, 600 if prox else 500, xd - xq - dw - Si(12))
            if donde:
                W.texto(cr, donde, xd - dw, ty, T14, dc, 400, dw + 2)
            yy += h
    return total, fn


def _estados(eventos, ahora):
    """Completa el estado (pas|prox|fut) de cada evento a partir de la hora y marca dónde va la línea de ahora."""
    out, puesta, prox_hecho = [], False, any(e.get("estado") == "prox" for e in eventos)
    for e in eventos:
        e = dict(e)
        if "estado" not in e and ahora:
            e["estado"] = "pas" if str(e.get("hora", "")) < ahora else "fut"
        hora = str(e.get("hora", ""))
        empezo = bool(ahora) and (not hora[:1].isdigit() or hora <= ahora)       # en curso o de todo el día: queda arriba de la línea
        if ahora and not puesta and not empezo and e.get("estado") in ("prox", "fut"):
            out.append({"estado": "ahora", "hora": ahora})
            puesta = True
        if not prox_hecho and e.get("estado") == "fut":
            e["estado"], prox_hecho = "prox", True
        out.append(e)
    return out


# pestañas del pie de la agenda: (id, etiqueta, menú que abre). 'lexa' es el menú genérico de Lexa.
PESTANAS = (("hoy", "Hoy", "hoy"), ("correo", "Correo", "correo"), ("musica", "Música", "musica"), ("charla", "Charla", "charla"), ("juegos", "Juegos", "juego"), ("mas", "Más", "capacidades"))
LINK_MAPS = "https://www.google.com/maps"      # esta pestaña no abre un panel: es un atajo directo a Google Maps


def _pestanas(L, datos):
    """Pie del v4 (.tabs): filete arriba, pestañas de texto con la activa (Hoy) en píldora clara y el cartelito Esc a la derecha.
    Cada pestaña es una zona 'tab:<id>' con `menu`; sin destino (datos['destinos'] = lista de menús disponibles) queda
    atenuada y sin zona."""
    cr, w = L.cr, L.w
    destinos = datos.get("destinos")
    activa = str(datos["pestana"]) if "pestana" in datos else "hoy"      # "" = ninguna resaltada
    px, ph_, gap, pad = T14, Si(30), Si(4), Si(14)
    ew_ = W.medir(cr, "Esc", T12, 400, mono=True)[0] + 2 * Si(8) + W.PAD_X + Si(8)
    con_esc = activa != "charla"                   # en la charla se sale con Apagar: Esc no la corta
    nat = sum(W.medir(cr, et, px, 500)[0] for _, et, _ in PESTANAS)
    while pad > Si(5) and nat + len(PESTANAS) * (2 * pad + gap) + Si(8) + ew_ > w:       # panel angosto: pestañas más apretadas
        pad -= 1
    h = ph_ + 2 * Si(8)
    x = Si(8)
    xs = []
    for id_, et, menu in PESTANAS:
        tw = W.medir(cr, et, px, 500)[0]
        xs.append((id_, et, menu, x, tw + 2 * pad))
        x += tw + 2 * pad + gap
    ew = W.medir(cr, "Esc", T12, 400, mono=True)[0] + 2 * Si(8)
    xe = w - W.PAD_X - ew
    y0 = L.y
    if con_esc:
        L.zona("cerrar", "btn", (xe - Si(4), y0 + Si(8), ew + Si(8), ph_), foco=False)
    for id_, et, menu, x, bw in xs:
        if menu == "maps":
            L.zona("maps_tab", "btn", (x, y0 + Si(8), bw, ph_), foco=False, link=LINK_MAPS)
        elif menu is not None and (destinos is None or menu in destinos):
            L.zona("tab:" + id_, "btn", (x, y0 + Si(8), bw, ph_), foco=False, menu=menu)

    def fn(cr, m, ui, y):
        r = M.R2
        cr.new_path()
        cr.move_to(0, y)
        cr.line_to(w, y)
        cr.line_to(w, y + h - r)
        cr.arc(w - r, y + h - r, r, 0, math.pi / 2)
        cr.line_to(r, y + h)
        cr.arc(r, y + h - r, r, math.pi / 2, math.pi)
        cr.close_path()
        cr.set_source_rgba(0, 0, 0, .14)
        cr.fill()
        yy = y + Si(8)
        for id_, et, menu, x, bw in xs:
            ok = menu == "maps" or (menu is not None and (destinos is None or menu in destinos))
            act = id_ == activa
            hov = ok and ui.get("hover") == ("maps_tab" if menu == "maps" else "tab:" + id_)
            if act:
                W.claro(cr, x, yy, bw, ph_, W.R_SEL)
            W.hover_suave(cr, x, yy, bw, ph_, W.R_SEL, hov and not act)
            col = C.SOBRE_CLARO if act else (C.C2 if ok else C.con_alfa(C.C3, .4))
            W.texto(cr, et, x + pad, yy + (ph_ - W.medir(cr, et, px, 500)[1]) / 2, px, col, 500, bw - pad)
        if not con_esc:
            return
        eh = Si(22)
        W.hover_suave(cr, xe, yy + (ph_ - eh) / 2, ew, eh, Si(6), ui.get("hover") == "cerrar")
        W.texto(cr, "Esc", xe + Si(8), yy + (ph_ - W.medir(cr, "Esc", T12, 400, mono=True)[1]) / 2, T12, C.C3, 400, ew, True)
    L.bloque(h, fn, 0)
    L._pie = True


def con_pestanas(menu, activa):
    """Un menú de la barra (Correo, Música) con el mismo pie de pestañas que el resto del panel de Lexa."""
    L = base.Layout(menu.nombre, menu.pw)
    L.y = menu.total
    _pestanas(L, {"pestana": activa})
    return base.Menu(menu.nombre, menu.pw, L.y, menu.bloques + L.bloques, menu.zonas_local + L.zonas, menu.c)


def se_mueve(escena, datos):
    """¿La escena cambia sola de un cuadro al otro? Las quietas no piden 60 cuadros por segundo mientras están abiertas."""
    if escena == "juego":
        return False                      # ningún juego tiene reloj: solo se mueve al tocar
    return escena not in ("agenda", "capacidades")


def _tareas_dia(L, tareas, mas):
    """Lo pendiente, debajo de la agenda: círculo, texto y para cuándo."""
    cr = L.cr
    L.bloque(Si(18), lambda cr, m, ui, y: W.sec_et(cr, L.xi, y, L.wi, "Pendientes", "y %d más" % mas if mas else None), Si(2))
    hf = Si(32)

    def fn(cr, m, ui, y):
        for i, t in enumerate(tareas):
            yy = y + i * hf
            r_ = Si(7)
            cr.new_path()
            cr.arc(L.xi + r_ + 1, yy + hf / 2, r_, 0, 2 * math.pi)
            cr.set_source_rgba(*C.C3)
            cr.set_line_width(Si(1.4))
            cr.stroke()
            cu = str(t.get("cuando") or "")
            dw = W.medir(cr, cu, T12, 400, mono=True)[0] if cu else 0
            xt = L.xi + 2 * r_ + Si(12)
            W.texto(cr, str(t.get("texto") or ""), xt, yy + (hf - W.medir(cr, "Ag", T14, 400)[1]) / 2, T14, TXT, 400, L.xi + L.wi - xt - dw - Si(12))
            if cu:
                W.texto_der(cr, cu, L.xi + L.wi, yy + (hf - W.medir(cr, cu, T12, 400, mono=True)[1]) / 2, T12, C.C3, 400, True)
    L.bloque(hf * len(tareas), fn)


def agenda(datos, cr=None):
    L = base.Layout("agenda", M.PW, cr)
    cr = L.cr
    L.cabecera(str(datos.get("titulo") or "Tu día"), str(datos.get("resumen") or "") or None, der=str(datos.get("clima") or "") or None)
    sem = list(datos.get("semana") or [])[:7]
    if sem:
        gap, hs = Si(4), Si(58)
        cw = (L.wi - 6 * gap) / 7

        def fn(cr, m, ui, y):
            for i, d in enumerate(sem):
                x = L.xi + i * (cw + gap)
                hoy = bool(d.get("sel", d.get("hoy")))        # resaltado: el día elegido (por defecto, hoy)
                if hoy:
                    W.claro(cr, x, y, cw, hs, W.R_SEL)
                elif d.get("iso") and ui.get("hover") == "dia:" + d["iso"]:
                    W.rect_redondo(cr, x, y, cw, hs, W.R_SEL, C.HOVER)
                c1, c2 = (C.SOBRE_CLARO, C.SOBRE_CLARO) if hoy else (C.C3, TXT)
                dl, n = str(d.get("d", "")), str(d.get("n", ""))
                W.texto(cr, dl, x + (cw - W.medir(cr, dl, T12, 400)[0]) / 2, y + Si(8), T12, c1, 400, cw)
                W.texto(cr, n, x + (cw - W.medir(cr, n, T16, 600)[0]) / 2, y + Si(8) + Si(17), T16, c2, 600, cw)
                k = min(3, int(d.get("pts") or 0))
                px0 = x + cw / 2 - (k * Si(4) + (k - 1) * Si(3)) / 2
                for j in range(k):
                    W.circulo(cr, px0 + j * Si(7) + Si(2), y + hs - Si(8) - Si(2), Si(2), C.SOBRE_CLARO if hoy else C.LAV)
        for i, d in enumerate(sem):
            if d.get("iso"):
                L.zona("dia:" + d["iso"], "btn", (L.xi + i * (cw + gap), L.y, cw, hs), foco=False)
        L.bloque(hs, fn, Si(8))
    evs = list(datos.get("eventos") or [])
    tareas = [t for t in (datos.get("tareas") or []) if isinstance(t, dict)]
    tope = 5 if tareas else 7
    if len(evs) > tope:                      # no entran todos: afuera los que ya pasaron, los próximos quedan
        pas = sum(1 for e in evs if e.get("estado") == "pas" or ("estado" not in e and datos.get("ahora") and str(e.get("hora", "")) < datos["ahora"]))
        ini = min(max(0, pas - 1), len(evs) - tope)
        evs = evs[ini:ini + tope]
    filas = _estados(evs, datos.get("ahora"))
    h, fn = _lista(L, filas)
    if fn:
        y0, yy = L.y, L.y
        boton = None
        for f in filas:
            hf = Si(16) if f.get("estado") == "ahora" else Si(40)
            if f.get("link") and f.get("estado") == "prox":
                bw = W.ancho_btn_chico(cr, "Entrar")
                boton = (L.xi + L.wi - bw, yy - y0 + (hf - Si(28)) / 2)
                f["donde_px"] = bw + Si(10)
                L.zona("entrar", "btn", (boton[0], y0 + boton[1], bw, Si(28)), foco=False, link=f["link"])
                break
            yy += hf

        def lista(cr, m, ui, y):
            fn(cr, m, ui, y)
            if boton:
                W.btn_chico(cr, boton[0], y + boton[1], Si(28), "Entrar", None, True, ui.get("hover") == "entrar")
        L.bloque(h, lista)
    else:
        L.bloque(Si(60), lambda cr, m, ui, y: W.vacio(cr, M.PW, y, str(datos.get("vacio") or "Nada en la agenda de hoy"), Si(60)))
    if tareas:
        _tareas_dia(L, tareas, int(datos.get("tareas_mas") or 0))
    _pestanas(L, datos)
    return L.fin()


# ---- reuniones
def falta_seg(prop, ahora):
    """Segundos que faltan para la reunión: inicio_ts (epoch) manda; si no, falta_seg fijo."""
    if isinstance(prop.get("inicio_ts"), (int, float)):
        return prop["inicio_ts"] - ahora
    return float(prop.get("falta_seg") or 0)


def cuenta(seg):
    """'35:59' o '1:05:09'; 'ya' si ya empezó."""
    if seg <= 0:
        return "ya"
    s = int(seg)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60:02d}:{s % 60:02d}"


def reuniones(datos, cr=None):
    L = base.Layout("reuniones", M.PW, cr)
    cr = L.cr
    L.cabecera("Reuniones que faltan", str(datos.get("resumen") or "") or None)
    p = datos.get("proxima") or {}
    if p:
        titulo = str(p.get("titulo") or "")
        q2 = " · ".join(str(x) for x in (
            (f"{p['desde']} a {p['hasta']}" if p.get("desde") and p.get("hasta") else p.get("desde")), p.get("donde"),
            (f"{p['personas']} personas" if p.get("personas") else None)) if x)
        xr = L.xi + Si(104) + Si(24)
        wr = L.xi + L.wi - xr
        link = p.get("link")
        bw = W.medir(cr, "Entrar", T14, 600)[0] + 2 * Si(16)
        ht = _alto(cr, titulo, T16, 600, wr, 2)
        hq = _alto(cr, q2, T14, 400, wr, 2) if q2 else 0
        h_der = ht + (Si(4) + hq if q2 else 0) + (Si(16) + W.BTN_H if link else 0)
        h = max(h_der, T28 + Si(8) + Si(20))

        def fn(cr, m, ui, y):
            seg = falta_seg(p, ui.get("ahora", time.time()))
            W.texto(cr, cuenta(seg), L.xi, y, T28, LAV, 500, Si(104) + Si(20), True)
            W.texto(cr, "para empezar" if seg > 0 else "en curso", L.xi, y + T28 * 1.3 + Si(8), T12, C.C3, 400, Si(104))
            W.texto(cr, titulo, xr, y, T16, TXT, 600, wr, False, 2)
            yy = y + ht
            if q2:
                W.texto(cr, q2, xr, yy + Si(4), T14, C.C2, 400, wr, False, 2)
                yy += Si(4) + hq
            if link:
                W.btn(cr, xr, yy + Si(16), bw, W.BTN_H, "Entrar", True, ui.get("hover") == "entrar")
        y = L.bloque(h, fn, Si(16))
        if link:
            L.zona("entrar", "btn", (xr, y + ht + (Si(4) + hq if q2 else 0) + Si(16), bw, W.BTN_H), foco=False, link=link)
    desp = [dict(e, estado="fut") for e in (datos.get("despues") or [])[:4]]
    if desp:
        def filete(cr, m, ui, y):
            cr.set_source_rgba(*C.FILETE)
            cr.rectangle(L.xi, y, L.wi, 1)
            cr.fill()
        L.bloque(1, filete, Si(8))
        L.bloque(Si(18), lambda cr, m, ui, y: W.texto(cr, "Después", L.xi, y, T12, C.C3, 400, L.wi), Si(0))
        h, fn = _lista(L, desp)
        L.bloque(h, fn)
    return L.fin()


# ------------------------------------------------------------------ tanda 9: charla, clima, recordatorios, notas, música, capacidades
def _con_tira(L, datos, activa):
    """Pie de pestañas del v4 (cfg.tira): `activa` es la pestaña resaltada ('' = ninguna)."""
    if not datos.get("sin_tira"):      # la app dibuja su propia tira de pestañas
        _pestanas(L, dict(datos, pestana=activa))


def _filete(L, gap=None):
    def fn(cr, m, ui, y):
        cr.set_source_rgba(*C.FILETE)
        cr.rectangle(L.xi, y, L.wi, 1)
        cr.fill()
    if gap is None:
        L.bloque(1, fn)
    else:
        L.bloque(1, fn, gap)


def _acciones(L, botones, nota=None):
    """Fila .acciones: botones (id, texto, prim) a la izquierda y .nota mono a la derecha. Cada botón es zona <id>."""
    cr, h = L.cr, W.BTN_H
    anchos = [W.medir(cr, t, T14, 600)[0] + 2 * Si(16) for _, t, _ in botones]

    def fn(cr, m, ui, y):
        x = L.xi
        for (id_, t, prim), bw in zip(botones, anchos):
            W.btn(cr, x, y, bw, h, t, prim, ui.get("hover") == id_)
            x += bw + Si(8)
        if nota:
            W.texto_der(cr, nota, L.xi + L.wi, y + (h - W.medir(cr, nota, T12, 400, mono=True)[1]) / 2, T12, C.C3, 400, True)
    y = L.bloque(h, fn)
    x = L.xi
    for (id_, t, prim), bw in zip(botones, anchos):
        L.zona(id_, "btn", (x, y, bw, h), foco=False)
        x += bw + Si(8)


def _foco(L, titulo, sub, mono_sub=False):
    """Bloque .foco: título 20/600 y una línea chica debajo."""
    cr = L.cr
    lh = int(T20 * 1.3)
    ht = _alto(cr, titulo, T20, 600, L.wi, 2, lh)
    hs = W.medir(cr, sub, T12 if mono_sub else T14, 400, L.wi, 2, mono=mono_sub)[1]

    def fn(cr, m, ui, y):
        W.texto(cr, titulo, L.xi, y, T20, TXT, 600, L.wi, False, 2, lh)
        if mono_sub:
            W.texto(cr, sub, L.xi, y + ht + Si(4), T12, C.C3, 400, L.wi, True)
        else:
            W.texto(cr, sub, L.xi, y + ht + Si(4), T14, C.C2, 400, L.wi)
    L.bloque(ht + Si(4) + hs, fn)


CHAT_TURNOS = 2                                     # solo los últimos 2 mensajes (pedido del usuario, 2026-12-17)


def _turnos_todos(datos):
    """[(quien, texto)] del modo charla: historial explícito o los turnos que acumula la barra, más lo que se está diciendo."""
    src = [x for x in (datos.get("historial") or datos.get("turnos") or []) if isinstance(x, dict) and str(x.get("texto", "")).strip()]
    out = [("vos" if str(x.get("quien")) == "vos" else "lexa", str(x["texto"]).strip()) for x in src]
    parcial = str(datos.get("parcial") or "").strip()
    if parcial and not (out and out[-1] == ("vos", parcial)):
        out.append(("vos", parcial))
    # La respuesta llega de a pedazos y cada pedazo quedaba como un mensaje aparte ("Todo bien." y abajo "Todo bien. ¿Y vos?").
    return [x for i, x in enumerate(out) if not (i + 1 < len(out) and out[i + 1][0] == x[0] and out[i + 1][1].startswith(x[1]))]


def turnos_de(datos):
    return _turnos_todos(datos)[-CHAT_TURNOS:]


def respuesta_de(datos):
    """La última respuesta de Lexa, entera ('' si todavía no dijo nada)."""
    return next((t for q, t in reversed(_turnos_todos(datos)) if q == "lexa"), "")


def _medir_burbuja(cr, t, px, ancho, lh, lineas=6, peso=400):
    """(ancho real, alto) del texto con renglones de `lh` px, medido con el mismo ancho con el que se dibuja."""
    lo = V._lay(cr, t, px, peso, ancho, lineas, lh)
    if lo is None:
        w, h = W.medir(cr, t, px, peso, ancho, lineas, lh)
        return w, h
    w, h = lo.get_pixel_size()
    return w, max(h, lh or 0)


def _tres_puntos(cr, x, cy, t):
    r, gap = Si(3.5), Si(4)
    for i in range(3):
        a = 0.55 + 0.45 * max(0.0, math.sin((t * 6.28) - i * 0.9)) ** 2
        W.circulo(cr, x + r + i * (2 * r + gap), cy - Si(3) * max(0.0, math.sin(t * 6.28 - i * 0.9)), r, C.con_alfa(LAV, a))


CHARLA_W, CHARLA_LIN = Si(312), 2                    # 440 px y hasta 2 renglones: se usa mucho rato y no tiene que tapar la pantalla


CHARLA_ABIERTA_W = Si(440)                           # con el mouse encima: 621 px, para leer la respuesta entera


def _boton_apagar(L, x, y, d):
    """La × que apaga la charla: su zona y su dibujo (y relativo al bloque)."""
    L.zona("apagar_charla", "btn", (x - Si(4), L.y + y - Si(4), d + Si(8), d + Si(8)), foco=False)    # igual que F12 o "chau Lexa"

    def fn(cr, ui, yb):
        hov = ui.get("hover") == "apagar_charla"
        W.rect_redondo(cr, x, yb + y, d, d, d / 2, C.RELLENO)
        W.hover_suave(cr, x, yb + y, d, d, d / 2, hov)
        i = Si(13)
        iconos.dibujar(cr, "x", x + (d - i) / 2, yb + y + (d - i) / 2, i, TXT if hov else C.C2)
    return fn


def _charla_abierta(t, cr=None):
    """La respuesta completa, toda en color pleno y con aire para leer. Si es larguísima el panel se ensancha."""
    d, px, pad, xi = Si(22), Si(15), Si(14), Si(18)
    for w in (CHARLA_ABIERTA_W, M.PW):
        L = base.Layout("charla", w, cr)
        xb = L.w - Si(12) - d
        ancho = xb - Si(12) - xi

        def lay(cr):
            lo = TX.layout(cr, t, px, 400, False, False, ancho) if TX.HAY_PANGO else None
            if lo is not None:
                lo.set_line_spacing(1.3)
            return lo
        lo = lay(L.cr)
        n = lo.get_line_count() if lo is not None else 6
        alto = lo.get_pixel_size()[1] if lo is not None else _alto(L.cr, t, px, 400, ancho, 6)
        if alto <= M.PH_MAX * .6:
            break
    tope = M.PH_MAX - 2 * pad - Si(8)
    if alto > tope:                                  # no entra ni así: termina en puntos suspensivos
        n = int(n * tope / alto)
        alto = tope
    chica = CHARLA_LIN * _paso(L.cr, Si(14), 500) + 2 * Si(10)            # nunca más baja que la tira: si no, el mouse queda afuera al abrirse
    h = max(d, alto, math.ceil(chica - 2 * pad))
    L.y = pad
    apagar = _boton_apagar(L, xb, 0, d)

    def fn(cr, m, ui, y):
        lo = lay(cr)
        if lo is None:
            W.texto(cr, t, xi, y, px, TXT, 400, ancho, False, 6)
        else:
            lo.set_height(-n)
            lo.set_ellipsize(TX.Pango.EllipsizeMode.END)
            cr.save()
            cr.set_source_rgba(*TXT)
            cr.move_to(xi, y + max(0, (h - alto) / 2))
            TX.PangoCairo.show_layout(cr, lo)
            cr.restore()
            cr.new_path()
        apagar(cr, ui, y)
    L.bloque(h, fn, 0)
    L.y += pad
    L._pie = True
    return L.fin()


def charla(datos, cr=None):
    """Modo charla (2026-12-24): una tira chica, sin pestañas. Un solo mensaje, el último, en 1 o 2 renglones que van
    subiendo mientras se habla, y una × para apagar. Pensando = tres puntitos. El estado lo dice la barra, arriba.
    Con el mouse encima (`abierta`) se ve la última respuesta de Lexa completa."""
    if datos.get("abierta") and respuesta_de(datos):
        return _charla_abierta(respuesta_de(datos), cr)
    L = base.Layout("charla", CHARLA_W, cr)
    cr = L.cr
    turnos = turnos_de(datos)
    quien, t = turnos[-1] if turnos else ("", "")
    pensando = bool(datos.get("pensando"))
    d, px, pad = Si(22), Si(14), Si(10)
    xi = Si(16)
    xb = L.w - Si(10) - d
    ancho = xb - Si(10) - xi
    lh = _paso(cr, px, 500)
    lo = TX.layout(cr, t, px, 500, False, False, ancho) if TX.HAY_PANGO and t and not pensando else None
    n = max(1, min(CHARLA_LIN, lo.get_line_count())) if lo is not None else 1
    h = max(d, n * lh)
    L.y = pad
    apagar = _boton_apagar(L, xb, (h - d) / 2, d)

    def fn(cr, m, ui, y):
        yt = y + (h - n * lh) / 2
        if pensando:
            _tres_puntos(cr, xi, y + h / 2, ui.get("t", 0.0))
        elif not t:
            W.texto(cr, "Te escucho", xi, yt, px, C.C3, 400, ancho)
        elif quien == "vos":
            subtitulos(cr, xi, yt, t, len(t.split()), px, ancho, n, lh, 500)      # a la vista, siempre lo último que dijiste
        else:
            p_ = datos.get("palabra")
            if p_ is None and datos.get("ts"):
                p_ = max(0.0, (ui.get("ahora", time.time()) - float(datos["ts"]) - 0.3) * PALABRAS_POR_SEG)
            subtitulos(cr, xi, yt, t, p_, px, ancho, n, lh, 500)
        apagar(cr, ui, y)
    L.bloque(h, fn, 0)
    L.y += pad
    L._pie = True
    return L.fin()


def tira(datos, cr=None):
    """Modo oído: la tira fina que sale de la barra. Escuchando = ondas de tu voz y lo que decís; respondiendo = los
    subtítulos de Lexa (2 renglones que suben). Sin orbe, sin botones, sin pestañas: se guarda sola."""
    L = base.Layout("tira", Si(440), cr)
    cr = L.cr
    dijo = str(datos.get("dijo") or "").strip()
    parcial = str(datos.get("parcial") or "").strip() or str(datos.get("vos") or "").strip()
    LIN = 2
    if dijo:
        hd = LIN * _paso(cr, T16, 500)

        def fn(cr, m, ui, y):
            p_ = datos.get("palabra")
            if p_ is None and datos.get("ts"):
                p_ = max(0.0, (ui.get("ahora", time.time()) - float(datos["ts"]) - 0.3) * PALABRAS_POR_SEG)
            subtitulos(cr, L.xi, y, dijo, p_, T16, L.wi, LIN, hd / LIN, 500)
        L.bloque(hd, fn, Si(4))
    else:
        def ondas(cr, m, ui, y):
            VI._barras_voz(cr, L.xi, y, L.wi, Si(30), nivel_vivo(ui, datos, 0.0), ui.get("t", 0.0), 44)
        L.bloque(Si(30), ondas, Si(8))
        if parcial:
            vh = _alto(cr, "Vos " + parcial, T14, 400, L.wi, 1)
            vw = W.medir(cr, "Vos ", T14, 500)[0]

            def vos(cr, m, ui, y):
                W.texto(cr, "Vos", L.xi, y, T14, C.C2, 500, L.wi)
                W.texto(cr, "\u201c" + parcial + "\u201d", L.xi + vw, y, T14, C.C3, 400, L.wi - vw, False, 1)
            L.bloque(vh, vos, Si(4))
    return L.fin()


def clima(datos, cr=None):
    L = base.Layout("clima", Si(520), cr)
    cr = L.cr
    L.cabecera("Clima", str(datos.get("zona") or "") or None)
    grados = str(datos.get("grados") or "")
    d1, d2 = str(datos.get("desc") or ""), str(datos.get("detalle") or "")
    lh = int(T14 * 1.4)
    gw = W.medir(cr, grados, T28, 500)[0] + Si(16)
    hg = max(T28, 2 * lh)

    def cab(cr, m, ui, y):
        W.texto(cr, grados, L.xi, y + hg - T28 * 1.3, T28, TXT, 500, gw)
        W.texto(cr, d1, L.xi + gw, y + hg - 2 * lh, T14, C.C2, 400, L.wi - gw)
        W.texto(cr, d2, L.xi + gw, y + hg - lh, T14, C.C2, 400, L.wi - gw)
    L.bloque(hg, cab)
    horas = list(datos.get("horas") or [])[:8]
    mx = max([int(x.get("p", 0)) for x in horas] + [1])
    gap, hb = Si(4), Si(40)
    h12, h14 = int(T12 * 1.15), int(T14 * 1.15)
    hh = h12 + gap + hb + gap + h14 + gap + h12
    cw = (L.wi - gap * 7) / 8

    def cols(cr, m, ui, y):
        for i, x in enumerate(horas):
            p = int(x.get("p", 0))
            pico = p == mx
            col = LAV if pico else C.C3
            cx0 = L.xi + i * (cw + gap)
            bh = round(p / mx * hb)
            ctr = cx0 + cw / 2
            yy = y + hh - h12
            hora = str(x.get("h", ""))
            W.texto(cr, hora, ctr - W.medir(cr, hora, T12, 400, mono=True)[0] / 2, yy, T12, col, 400, cw, True)
            yy -= gap + h14
            t = "%s\u00b0" % x.get("t", "")
            W.texto(cr, t, ctr - W.medir(cr, t, T14, 500)[0] / 2, yy, T14, TXT, 500, cw)
            yy -= gap + bh
            bw = min(cw, Si(24))
            if bh > 0:
                cr.new_path()
                rr = Si(3)
                bx = ctr - bw / 2
                cr.move_to(bx, yy + bh)
                cr.line_to(bx, yy + rr)
                cr.arc(bx + rr, yy + rr, rr, math.pi, 1.5 * math.pi)
                cr.line_to(bx + bw - rr, yy)
                cr.arc(bx + bw - rr, yy + rr, rr, 1.5 * math.pi, 2 * math.pi)
                cr.line_to(bx + bw, yy + bh)
                cr.close_path()
                cr.set_source_rgba(*(LAV if pico else C.FILETE2))
                cr.fill()
            yy -= gap + h12
            pt = "%d%%" % p
            W.texto(cr, pt, ctr - W.medir(cr, pt, T12, 400, mono=True)[0] / 2, yy, T12, col, 400, cw + gap, True)
    L.bloque(hh, cols)
    cons = str(datos.get("consejo") or "")
    if cons:
        lh16 = int(T16 * 1.4)
        L.bloque(_alto(cr, cons, T16, 400, L.wi, 3, lh16), lambda cr, m, ui, y: W.texto(cr, cons, L.xi, y, T16, TXT, 400, L.wi, False, 3, lh16))
    meta = [str(x) for x in (datos.get("meta") or [])][:2]
    if meta:
        def pie(cr, m, ui, y):
            W.texto(cr, meta[0], L.xi, y, T12, C.C3, 400, L.wi, True)
            if len(meta) > 1:
                W.texto_der(cr, meta[1], L.xi + L.wi, y, T12, C.C3, 400, True)
        L.bloque(int(T12 * 1.4), pie)
    _con_tira(L, datos, "")
    return L.fin()


def recordatorios(datos, cr=None):
    L = base.Layout("recordatorios", Si(520), cr)
    n = datos.get("nuevo") or {}
    _foco(L, str(n.get("cuando") or ""), str(n.get("texto") or ""))
    _acciones(L, [("cambiar_hora", "Cambiar hora", False), ("deshacer", "Deshacer", False)], str(datos.get("origen") or "") or None)
    _filete(L)
    pend = list(datos.get("pendientes") or [])
    L.cabecera("Pendientes", str(datos.get("total", len(pend))))
    h, fn = _lista(L, [dict(e, estado=e.get("estado", "fut")) for e in pend[:6]])
    if fn:
        L.bloque(h, fn)
    _con_tira(L, datos, "")
    return L.fin()


def notas(datos, cr=None):
    L = base.Layout("notas", Si(540), cr)
    n = datos.get("nuevo") or {}
    _foco(L, str(n.get("texto") or ""), str(n.get("ruta") or ""), True)
    _acciones(L, [("olvidar", "Olvidar esto", False), ("obsidian", "Ver en Obsidian", False)])
    _filete(L)
    datos_ = list(datos.get("datos") or [])
    L.cabecera("Lo que sé de vos", str(datos.get("resumen") or "%d datos" % len(datos_)))
    h, fn = _lista(L, [dict(e, estado="fut", hora=e.get("fecha", ""), titulo=e.get("texto", ""), donde="") for e in datos_[:6]])
    if fn:
        L.bloque(h, fn)
    _con_tira(L, datos, "")
    return L.fin()


def _icono_mando(cr, nombre, cx, cy, col):
    """Íconos del v4 (viewBox 14x14) con cairo."""
    s = Si(14) / 14.0
    cr.save()
    cr.translate(cx - Si(14) / 2, cy - Si(14) / 2)
    cr.scale(s, s)
    cr.set_source_rgba(*col)
    if nombre == "ant":
        cr.rectangle(3, 2, 1.6, 10)
        cr.move_to(12, 2); cr.line_to(12, 12); cr.line_to(5.2, 7); cr.close_path()
    elif nombre == "sig":
        cr.rectangle(9.4, 2, 1.6, 10)
        cr.move_to(2, 2); cr.line_to(2, 12); cr.line_to(8.8, 7); cr.close_path()
    else:
        cr.rectangle(3.5, 2, 2.4, 10)
        cr.rectangle(8.1, 2, 2.4, 10)
    cr.fill()
    cr.restore()


def musica(datos, cr=None):
    L = base.Layout("musica", Si(520), cr)
    cr = L.cr
    tapa, gap = Si(72), Si(16)
    xt = L.xi + tapa + gap
    titulo, art = str(datos.get("titulo") or ""), str(datos.get("artista") or "")
    ht, ha = int(T16 * 1.3), _alto(cr, art, T14, 400, L.xi + L.wi - xt, 2)
    hq = max(tapa, ht + Si(4) + ha)

    def tema(cr, m, ui, y):
        if datos.get("tapa_img"):
            from . import caratula as _car
            _car.pintar(cr, L.xi, y, tapa, Si(10), datos["tapa_img"], titulo, True, 1.0)
        else:
            W.rect_redondo(cr, L.xi, y, tapa, tapa, Si(8), C.FILETE)
            W.rect_redondo(cr, L.xi + 1, y + 1, tapa - 2, tapa - 2, Si(8) - 1, C.RELLENO)
        ini = "" if datos.get("tapa_img") else str(datos.get("tapa") or "")
        W.texto(cr, ini, L.xi + (tapa - W.medir(cr, ini, T14, 400, mono=True)[0]) / 2, y + (tapa - W.medir(cr, ini, T14, 400, mono=True)[1]) / 2, T14, C.C3, 400, tapa, True)
        y0 = y + (hq - ht - Si(4) - ha) / 2
        W.texto(cr, titulo, xt, y0, T16, TXT, 600, L.xi + L.wi - xt)
        W.texto(cr, art, xt, y0 + ht + Si(4), T14, C.C2, 400, L.xi + L.wi - xt, False, 2)
        if datos.get("fuente"):
            ys = y0 + ht + Si(4) + ha + Si(6)
            W.circulo(cr, xt + 5, ys + Si(8), 5, C.SPOTIFY if datos["fuente"] == "Spotify" else C.LAV)
            W.texto(cr, datos["fuente"], xt + 16, ys, T12, C.C3, 400, L.xi + L.wi - xt - 16)
    L.bloque(hq, tema)
    pos, dur = str(datos.get("pos") or ""), str(datos.get("dur") or "")
    frac = max(0.0, min(1.0, float(datos.get("frac") or 0)))
    g3 = Si(12)

    def prog(cr, m, ui, y):
        hh = W.medir(cr, "0", T12, 400, mono=True)[1]
        W.texto(cr, pos, L.xi, y, T12, C.C3, 400, 10 ** 4, True)
        W.texto_der(cr, dur, L.xi + L.wi, y, T12, C.C3, 400, True)
        x0 = L.xi + W.medir(cr, pos, T12, 400, mono=True)[0] + g3
        x1 = L.xi + L.wi - W.medir(cr, dur, T12, 400, mono=True)[0] - g3
        yy = y + hh / 2 - Si(3) / 2
        W.rect_redondo(cr, x0, yy, x1 - x0, Si(3), Si(2), C.FILETE)
        if frac > 0:
            W.rect_redondo(cr, x0, yy, max(Si(3), (x1 - x0) * frac), Si(3), Si(2), TXT)
    L.bloque(int(T12 * 1.15), prog)
    despues = str(datos.get("despues") or "")
    mh = Si(48)

    def mandos(cr, m, ui, y):
        x = L.xi
        for id_, d, ic, prim in (("anterior", Si(40), "ant", False), ("pausar", Si(48), "pau", True), ("siguiente", Si(40), "sig", False)):
            cy = y + mh / 2
            if prim:
                W.circulo(cr, x + d / 2, cy, d / 2, TXT)
            else:
                W.circulo(cr, x + d / 2, cy, d / 2, C.FILETE2)
                W.circulo(cr, x + d / 2, cy, d / 2 - 1, C.con_alfa(C.INV[:3], .55))
            W.hover_suave(cr, x, cy - d / 2, d, d, d / 2, ui.get("hover") == id_ and not prim)
            _icono_mando(cr, ic, x + d / 2, cy, C.INV if prim else TXT)
            x += d + Si(8)
        lh = int(T12 * 1.4)
        for i, ln in enumerate(despues.split("\n")):
            W.texto_der(cr, ln, L.xi + L.wi, y + mh / 2 - lh + i * lh, T12, C.C3, 400, True)
    y = L.bloque(mh, mandos)
    x = L.xi
    for id_, d in (("anterior", Si(40)), ("pausar", Si(48)), ("siguiente", Si(40))):
        L.zona(id_, "btn", (x, y + (mh - d) / 2, d, d), foco=False)
        x += d + Si(8)
    pie = str(datos.get("ayuda") or "")
    if pie:
        L.bloque(int(T12 * 1.4), lambda cr, m, ui, y: W.texto(cr, pie, L.xi, y, T12, C.C3, 400, L.wi, True))
    _con_tira(L, datos, "musica")
    return L.fin()


def no_molestar_puesto():
    return os.path.exists(os.environ.get("VOZ_MODO_CLASE") or os.path.expanduser("~/.cache/voz/modo-clase"))


def _no_molestar(L):
    """Renglón con interruptor en la pestaña Más: toda la fila se toca."""
    cr, x, w = L.cr, L.xi, L.wi
    h, sw, sh = Si(48), Si(34), Si(20)
    L.zona("nomolestar", "btn", (x, L.y, w, h), foco=False)

    def fn(cr, m, ui, y):
        on = no_molestar_puesto()
        W.rect_redondo(cr, x, y, w, h, Si(12), C.con_alfa(TXT, .05))
        W.hover_suave(cr, x, y, w, h, Si(12), ui.get("hover") == "nomolestar")
        W.texto(cr, "No molestar", x + Si(14), y + Si(7), T14, TXT, 600, w * .6)
        W.texto(cr, "Lexa no habla en voz alta" if on else "Apagado: Lexa habla en voz alta", x + Si(14), y + Si(7) + int(T14 * 1.4), T12, C.C2, 400, w * .7)
        k = anim.nivel("nomolestar", on, .2, .2)
        sx, sy = x + w - Si(14) - sw, y + (h - sh) / 2
        W.rect_redondo(cr, sx, sy, sw, sh, sh / 2, C.con_alfa(TXT, .16))
        W.rect_redondo(cr, sx, sy, sw, sh, sh / 2, C.con_alfa(LAV, .85 * k))
        W.circulo(cr, sx + sh / 2 + (sw - sh) * k, sy + sh / 2, sh / 2 - Si(2.5), (1, 1, 1, .8 + .2 * k))
    L.bloque(h, fn)


def capacidades(datos, cr=None):
    L = base.Layout("capacidades", min(Si(584), M.PW), cr)  # el panel de Lexa topa en PW (560)
    cr = L.cr
    L.cabecera(str(datos.get("titulo") or "Qué puedo hacer"), str(datos.get("resumen") or "") or None)
    grupos = list(datos.get("grupos") or [])[:4]
    gx, gy = Si(24), Si(16)
    cw = (L.wi - gx) / 2
    l12, l14 = int(T12 * 1.4), int(T14 * 1.4)
    h3 = int(T12 * 1.2) + Si(4)
    hb = Si(8) * 2 + l14 + Si(2) + l12
    for i in range(0, len(grupos), 2):
        fila = grupos[i:i + 2]
        alto = h3 + max(len(g.get("items") or []) for g in fila) * hb
        y = L.y
        for c, g in enumerate(fila):
            for k, it in enumerate(g.get("items") or []):
                if it.get("abre"):
                    L.zona("ir:" + str(it.get("id")), "btn", (L.xi + c * (cw + gx) - Si(8), y + h3 + k * hb, cw + Si(16), hb), foco=False, menu=it["abre"])

        def fn(cr, m, ui, y, fila=fila):
            for c, g in enumerate(fila):
                x = L.xi + c * (cw + gx)
                W.texto(cr, str(g.get("nombre", "")), x, y, T12, C.C3, 500, cw)
                for k, it in enumerate(g.get("items") or []):
                    yy = y + h3 + k * hb
                    hov = ui.get("hover") == "ir:" + str(it.get("id"))
                    cr.set_source_rgba(*C.FILETE)
                    cr.rectangle(x, yy, cw, 1)
                    cr.fill()
                    if it.get("abre"):
                        W.hover_suave(cr, x - Si(8), yy + 1, cw + Si(16), hb - 1, W.R_SEL, hov)
                    W.texto(cr, str(it.get("titulo", "")), x, yy + Si(8), T14, TXT, 600, cw - Si(20))
                    if it.get("abre"):
                        iconos.dibujar(cr, "chev", x + cw - Si(12), yy + (hb - Si(12)) / 2, Si(12), TXT if hov else C.C3)
                    W.texto(cr, str(it.get("ejemplo", "")), x, yy + Si(8) + l14 + Si(2), T12, C.C2, 400, cw)
        L.bloque(alto, fn, gy)
    _no_molestar(L)
    _con_tira(L, datos, "mas")
    return L.fin()


# ------------------------------------------------------------------ tanda 10: resumen, ruta, buscar, clase, juego, correo
def _seg(L, id_pre, etiquetas, sel, ids):
    """Control .segi (pastilla con filete, activa rellena clara). Una zona '<id_pre><id>' por opción."""
    cr, h, m = L.cr, Si(32), Si(3)
    pad = Si(16)
    anchos = [W.medir(cr, e, Si(13), 500)[0] + 2 * pad for e in etiquetas]
    ow = max(anchos)
    w = ow * len(etiquetas) + 2 * m

    def fn(cr, mm, ui, y):
        hov = next((i for i, k in enumerate(ids) if ui.get("hover") == id_pre + k), None)
        W.segmentado(cr, L.xi, y, w, h, etiquetas, sel, hover=hov)
    y = L.bloque(h, fn)
    for i, k in enumerate(ids):
        L.zona(id_pre + k, "btn", (L.xi + m + i * ow, y, ow, h), foco=False)


def _meta(L, izq, der=None):
    def fn(cr, m, ui, y):
        W.texto(cr, izq, L.xi, y, T12, C.C3, 400, L.wi - (Si(120) if der else 0), True)
        if der:
            W.texto_der(cr, der, L.xi + L.wi, y, T12, C.C3, 400, True)
    L.bloque(int(T12 * 1.4), fn)


def resumen(datos, cr=None):
    L = base.Layout("resumen", min(Si(560), M.PW), cr)
    cr = L.cr
    L.cabecera("Resumen")
    modos = [("dia", "Del día"), ("pant", "De la pantalla")]
    modo = datos.get("modo") if datos.get("modo") in ("dia", "pant") else "dia"
    _seg(L, "r:", [e for _, e in modos], 0 if modo == "dia" else 1, [k for k, _ in modos])
    filas = [(str(k), str(v)) for k, v in (datos.get(modo) or [])][:6]
    cw, gx = Si(96), Si(16)
    lh = int(T14 * 1.5)
    alts = [_alto(cr, v, T14, 400, L.wi - cw - gx, 4, lh) for _, v in filas]
    g = Si(12)

    def fn(cr, m, ui, y):
        yy = y
        for (k, v), h in zip(filas, alts):
            W.texto(cr, k, L.xi, yy, T14, C.C3, 400, cw, False, 1, lh)
            W.texto(cr, v, L.xi + cw + gx, yy, T14, TXT, 400, L.wi - cw - gx, False, 4, lh)
            yy += h + g
    if filas:
        L.bloque(sum(alts) + g * (len(filas) - 1), fn)
    _con_tira(L, datos, "")
    return L.fin()


# ---- mapa de la ruta (SVG del v4 con cairo)
def _trazo(cr, d, k, ox, oy):
    """Path SVG con M H V L C Z absolutos, escalado k y desplazado (ox, oy)."""
    import re
    t = re.findall(r"[MHVLCZ]|-?\d+(?:\.\d+)?", d)
    i, cmd, x, y = 0, None, 0.0, 0.0
    P = lambda a, b: (ox + a * k, oy + b * k)
    while i < len(t):
        if t[i] in "MHVLCZ":
            cmd = t[i]
            i += 1
            if cmd == "Z":
                cr.close_path()
                continue
        if cmd == "M":
            x, y = float(t[i]), float(t[i + 1]); i += 2
            cr.move_to(*P(x, y)); cmd = "L"
        elif cmd == "L":
            x, y = float(t[i]), float(t[i + 1]); i += 2
            cr.line_to(*P(x, y))
        elif cmd == "H":
            x = float(t[i]); i += 1
            cr.line_to(*P(x, y))
        elif cmd == "V":
            y = float(t[i]); i += 1
            cr.line_to(*P(x, y))
        elif cmd == "C":
            v = [float(q) for q in t[i:i + 6]]; i += 6
            cr.curve_to(*P(v[0], v[1]), *P(v[2], v[3]), *P(v[4], v[5]))
            x, y = v[4], v[5]
        else:
            break


def _mapa(cr, x0, y0, w, r, bus):
    """Mapa 536x216 del v4 (calles, parque, agua, ruta lavanda, Casa y Biblioteca) dentro de (x0, y0, w, w*216/536)."""
    k = w / 536.0
    h = 216 * k
    cr.save()
    W.rect_redondo(cr, x0, y0, w, h, Si(12), C.FILETE)
    cr.new_path()
    cr.save()
    rr = Si(12) - 1
    cr.arc(x0 + 1 + rr, y0 + 1 + rr, rr, math.pi, 1.5 * math.pi)
    cr.arc(x0 + w - 1 - rr, y0 + 1 + rr, rr, 1.5 * math.pi, 2 * math.pi)
    cr.arc(x0 + w - 1 - rr, y0 + h - 1 - rr, rr, 0, .5 * math.pi)
    cr.arc(x0 + 1 + rr, y0 + h - 1 - rr, rr, .5 * math.pi, math.pi)
    cr.close_path()
    cr.clip()
    cr.set_source_rgba(0, 0, 0, .24)
    cr.paint()
    cr.set_source_rgba(150 / 255, 172 / 255, 205 / 255, .12)
    _trazo(cr, "M384 168C424 148 500 160 536 146V216H356C358 196 366 180 384 168Z", k, x0, y0)
    cr.fill()
    cr.set_source_rgba(120 / 255, 189 / 255, 153 / 255, .10)
    _trazo(cr, "M196 72L300 62L312 142L204 152Z", k, x0, y0)
    cr.fill()
    cr.set_line_width(max(1, k))
    cr.set_source_rgba(1, 1, 1, .06)
    for gx in (24, 120, 216, 264, 408, 480):
        _trazo(cr, "M%d 0V216" % gx, k, x0, y0)
    for gy in (96, 128, 200):
        _trazo(cr, "M0 %dH536" % gy, k, x0, y0)
    cr.stroke()
    cr.set_line_width(5 * k)
    cr.set_line_cap(1)
    cr.set_source_rgba(1, 1, 1, .15)
    for d in ("M336 0V216", "M0 176H336", "M0 40H536"):
        _trazo(cr, d, k, x0, y0)
        cr.stroke()
    cr.set_line_join(1)
    for ancho, col, pun in ((9, (205 / 255, 190 / 255, 250 / 255, .22), False), (3.5, tuple(LAV), True)):
        cr.set_line_width(ancho * k)
        cr.set_source_rgba(*col)
        _trazo(cr, r["d"], k, x0, y0)
        if pun and r.get("dash"):
            a, b = [float(q) for q in r["dash"].split()]
            cr.set_dash([a * k, b * k])
        cr.stroke()
        cr.set_dash([])
    if bus:
        for px, py in ((200, 176), (336, 60)):
            cr.arc(x0 + px * k, y0 + py * k, 4.5 * k, 0, 2 * math.pi)
            cr.set_source_rgba(*C.INV)
            cr.fill_preserve()
            cr.set_source_rgba(*LAV)
            cr.set_line_width(2 * k)
            cr.stroke()
    W.circulo(cr, x0 + 72 * k, y0 + 176 * k, 7 * k, C.con_alfa(TXT, .2))
    W.circulo(cr, x0 + 72 * k, y0 + 176 * k, 4 * k, TXT)
    W.circulo(cr, x0 + 452 * k, y0 + 40 * k, 7 * k, LAV)
    W.circulo(cr, x0 + 452 * k, y0 + 40 * k, 2.5 * k, C.INV)
    px = T12

    def et(s, x, y, col, peso=400, centro=True, mono=False):
        tw, th = W.medir(cr, s, px, peso, 10 ** 4, 1, None, mono)
        W.texto(cr, s, x0 + x * k - (tw / 2 if centro else 0), y0 + y * k - th * .8, px, col, peso, 10 ** 4, mono)
    et("Casa", 72, 200, C.con_alfa(TXT, .55))
    et("Biblioteca", 452, 24, TXT, 600)
    et("Parque", 276, 140, (160 / 255, 210 / 255, 180 / 255, .6))
    et("Av. 107", 344, 150, C.con_alfa(TXT, .4), 400, False)
    et("Calle 8", 16, 168, C.con_alfa(TXT, .4), 400, False)
    et("University", 16, 32, C.con_alfa(TXT, .4), 400, False)
    cr.set_source_rgba(*C.con_alfa(TXT, .45))
    cr.set_line_width(1.5 * k)
    cr.move_to(x0 + 496 * k, y0 + 204 * k)
    cr.line_to(x0 + 528 * k, y0 + 204 * k)
    cr.stroke()
    et("500 m", 512, 196, C.con_alfa(TXT, .45), 400, True, True)
    cr.restore()
    cr.restore()
    return h


def _hora_de(base_min, minutos):
    t = int(base_min) + int(minutos)
    return "%d:%02d" % (t // 60 % 24, t % 60)


def ruta(datos, cr=None):
    L = base.Layout("ruta", min(Si(584), M.PW), cr)
    cr = L.cr
    L.cabecera(str(datos.get("titulo") or "A la biblioteca del campus"), str(datos.get("desde") or "") or None)
    modos = datos.get("modos") or {}
    ids = [k for k in ("auto", "bici", "bus", "pie") if k in modos]
    if not ids:
        L.bloque(Si(60), lambda cr, m, ui, y: W.vacio(cr, L.w, y, "No encontré una ruta", Si(60)))
        _con_tira(L, datos, "llegar")
        return L.fin()
    modo = datos.get("modo") if datos.get("modo") in ids else ids[0]
    r = modos[modo]
    _seg(L, "modo:", ["%s %s′" % (modos[k].get("n", k), modos[k].get("min", "")) for k in ids], ids.index(modo), ids)
    hm = 216 * L.wi / 536.0
    L.bloque(int(hm), lambda cr, m, ui, y: _mapa(cr, L.xi, y, L.wi, r, modo == "bus"))
    hora = _hora_de(datos.get("base_min", 654), r.get("min", 0))
    bt = "Abrir en Google Maps"
    bw = W.medir(cr, bt, T14, 600)[0] + 2 * Si(16)
    s = "%s min · %s · %s" % (r.get("min", ""), r.get("km", ""), r.get("por", ""))
    hh = max(T28, W.BTN_H)
    hs = int(T14 * 1.4)

    def llega(cr, m, ui, y):
        tw = W.medir(cr, hora + " ", T28, 600)[0]
        W.texto(cr, hora + " ", L.xi, y + hh - T28 * 1.3, T28, TXT, 600, L.wi - bw)
        W.texto(cr, "llegás", L.xi + tw, y + hh - T28 * 1.3 + (T28 - T14) * .9, T14, C.C3, 400, L.wi - bw - tw)
        W.btn(cr, L.xi + L.wi - bw, y + hh - W.BTN_H, bw, W.BTN_H, bt, True, ui.get("hover") == "maps")
        W.texto(cr, s, L.xi, y + hh + Si(4), T14, C.C2, 400, L.wi)
    y = L.bloque(hh + Si(4) + hs, llega)
    modo_g = {"auto": "driving", "bici": "bicycling", "bus": "transit", "pie": "walking"}[modo]
    L.zona("maps", "btn", (L.xi + L.wi - bw, y + hh - W.BTN_H, bw, W.BTN_H), foco=False,
           link="https://www.google.com/maps/dir/?api=1&destination=biblioteca&travelmode=" + modo_g)
    pasos, mets = list(r.get("paso") or [])[:4], list(r.get("m") or [])
    ph_ = Si(20)

    def lista(cr, m, ui, y):
        yy = y
        for i, p in enumerate(pasos):
            cr.set_source_rgba(*C.FILETE)
            cr.rectangle(L.xi, yy, L.wi, 1)
            cr.fill()
            ty = yy + Si(10)
            W.texto(cr, str(i + 1), L.xi, ty + (ph_ - W.medir(cr, "0", T12, 400, mono=True)[1]) / 2, T12, C.C3, 400, Si(24), True)
            mt = str(mets[i]) if i < len(mets) else ""
            mw = W.medir(cr, mt, T12, 400, mono=True)[0] if mt else 0
            W.texto(cr, p, L.xi + Si(24) + Si(12), ty + (ph_ - W.medir(cr, "Ag", T14, 400)[1]) / 2, T14, TXT, 400, L.wi - Si(36) - mw - Si(12))
            if mt:
                W.texto_der(cr, mt, L.xi + L.wi, ty + (ph_ - W.medir(cr, mt, T12, 400, mono=True)[1]) / 2, T12, C.C2, 400, True)
            yy += ph_ + 2 * Si(10)
    if pasos:
        L.bloque((ph_ + 2 * Si(10)) * len(pasos), lista)
    _con_tira(L, datos, "llegar")
    return L.fin()


JUEGO_H = Si(260)          # todos los juegos miden lo mismo: al cambiar de juego el panel no salta
JUEGO_SUB = {"memoria": "Encontrá los pares en pocas jugadas",
             "trivia": "Cinco preguntas por ronda", "calculo": "Sin reloj: mantené la racha"}


def _carta(cr, x, y, cel, figura, k, hecha, hover, pop=1.0, entra=1.0, mal=0.0):
    """Carta de Memoria. mal: 0..1, las dos que no coinciden se ponen en negro antes de taparse. k = 0 boca abajo, 1 boca arriba; en el medio se angosta (gira). pop: 0..1 desde que se hizo el par."""
    sx = max(.02, abs(math.cos(math.pi * k)))
    frente = k > .5
    z = (1 + .09 * math.sin(math.pi * pop)) * (.86 + .14 * entra)
    cxm, cym = x + cel / 2, y + cel / 2
    cr.save()
    cr.translate(cxm, cym)
    cr.scale(sx * z, z)
    cr.translate(-cxm, -cym)
    r_ = Si(12)
    if frente:
        W.rect_redondo(cr, x, y, cel, cel, r_, C.con_alfa(figuras.COLOR.get(figura, TXT), (.10 if hecha else .20) * (1 - mal)))
        if mal > .01:
            W.rect_redondo(cr, x, y, cel, cel, r_, (0, 0, 0, mal))
            W.filete_in(cr, x, y, cel, cel, r_, .22 * mal)
        t = cel * .66
        figuras.dibujar(cr, figura, x + (cel - t) / 2, y + (cel - t) / 2, t, .55 if hecha and pop >= 1 else 1.0 - .6 * mal)
    else:
        W.rect_redondo(cr, x, y, cel, cel, r_, C.con_alfa(TXT, .09 * entra))
        h = anim.nivel(("carta-h", round(x), round(y)), hover)
        W.rect_redondo(cr, x, y, cel, cel, r_, C.con_alfa(TXT, .08 * h))
        W.circulo(cr, cxm, cym, Si(2.5), C.con_alfa(TXT, (.16 + .3 * h) * entra))
    cr.restore()


def _lado_juego(L, cr, x, w, y0, dice, filas, boton, pares):
    """Columna derecha: nivel, mensaje, datos de la partida y el botón abajo. Devuelve su dibujo y deja sus zonas."""
    lh, hf, hn, m = int(T16 * 1.4), Si(30), Si(32), Si(3)
    bw = min(w, W.medir(cr, boton, T14, 600)[0] + 2 * Si(16))
    on = (w - 2 * m) / len(JG.NIVELES)
    for i, n in enumerate(JG.NIVELES):
        L.zona("n:%d" % n, "btn", (x + m + i * on, y0, on, hn), foco=False)
    L.zona("otra", "btn", (x, y0 + JUEGO_H - W.BTN_H, bw, W.BTN_H), foco=False)

    def fn(cr, ui, y, prim=False):
        hov = next((i for i, n in enumerate(JG.NIVELES) if ui.get("hover") == "n:%d" % n), None)
        W.segmentado(cr, x, y, w, hn, [str(n) for n in JG.NIVELES], JG.NIVELES.index(pares) if pares in JG.NIVELES else 0, hover=hov)
        W.texto(cr, dice, x, y + hn + Si(12), T16, TXT, 500, w, False, 2, lh)
        yy = y + JUEGO_H - W.BTN_H - Si(16) - hf * len(filas)
        for et, val, col in filas:
            cr.set_source_rgba(*C.FILETE)
            cr.rectangle(x, yy, w, 1)
            cr.fill()
            W.texto(cr, et, x, yy + (hf - W.medir(cr, et, T14, 400)[1]) / 2, T14, C.C2, 400, w)
            W.texto_der(cr, val, x + w, yy + (hf - W.medir(cr, val, T14, 600)[1]) / 2, T14, col, 600)
            yy += hf
        W.btn(cr, x, y + JUEGO_H - W.BTN_H, bw, W.BTN_H, boton, prim, ui.get("hover") == "otra")
    return fn


def _fila_record(datos):
    r = datos.get("record")
    return ("Récord nuevo" if datos.get("nuevo_record") else "Récord", str(r) if r else "Todavía no hay", LAV if datos.get("nuevo_record") else TXT)


def juego(datos, cr=None):
    modo = str(datos.get("modo_juego") or "")
    if modo not in JUEGO_SUB:
        datos = JG.nuevo(JG.MODOS[0][0])
        modo = datos["modo_juego"]
    L = base.Layout("juego", M.PW, cr)
    cr = L.cr
    L.cabecera("Juegos", JUEGO_SUB[modo])
    ids = [i for i, _ in JG.MODOS]
    _seg(L, "g:", [n for _, n in JG.MODOS], ids.index(modo), ids)
    {"memoria": _juego_memoria, "trivia": _juego_trivia, "calculo": _juego_calculo}[modo](L, datos)
    _con_tira(L, datos, "juegos")
    return L.fin()


def _juego_memoria(L, datos):
    cr, gap = L.cr, Si(8)
    cartas, vistas, hechas = (list(datos.get(k) or []) for k in ("cartas", "vistas", "hechas"))
    figs = list(datos.get("figs") or JG.FIGURAS)
    pares = JG.memoria_pares(datos)
    cols = max(4, math.ceil(len(cartas) / 4))         # siempre 4 filas: 4, 5 o 6 columnas
    cel = min((JUEGO_H - 3 * gap) / 4, (L.wi - Si(28) - Si(156) - (cols - 1) * gap) / cols)
    ancho, arr = cols * cel + (cols - 1) * gap, (JUEGO_H - 4 * cel - 3 * gap) / 2
    mano = "".join(cartas) + figs[0]                  # identifica el reparto: al empezar otra partida ninguna carta se da vuelta a la vista
    y0, xr = L.y, L.xi + ancho + Si(28)
    pos = [(L.xi + (i % cols) * (cel + gap), arr + (i // cols) * (cel + gap)) for i in range(len(cartas))]
    for i, (x, dy) in enumerate(pos):
        if i not in hechas and i not in vistas:
            L.zona("m:%d" % i, "btn", (x, y0 + dy, cel, cel), foco=False)
    fin, errada = JG.terminado(datos), len(vistas) == 2
    lado = _lado_juego(L, cr, xr, L.xi + L.wi - xr, y0, str(datos.get("dice") or ""),
                       [("Pares", "%d de %d" % (len(hechas) // 2, len(cartas) // 2), TXT),
                        ("Jugadas", str(datos.get("jugadas", 0)), TXT), _fila_record(datos)],
                       "Otra partida" if fin else "Empezar de nuevo", pares)

    def fn(cr, m, ui, y):
        for i, (x, dy) in enumerate(pos):
            k = anim.nivel(("carta", mano, i), i in vistas or i in hechas, .26, .24)
            pop = anim.cambio(("par", i), (mano, i in hechas), .42) if i in hechas else 1.0
            if i not in hechas:
                anim.cambio(("par", i), (mano, False), 0.01)
            entra = anim.cambio(("reparto", i), mano, .16 + .025 * i)
            _carta(cr, x, y + dy, cel, figs[JG.SIMBOLOS.index(cartas[i])], k, i in hechas, ui.get("hover") == "m:%d" % i, pop, entra,
                   anim.nivel(("carta-mal", mano, i), errada and i in vistas, .3, .01) if i not in hechas else 0.0)
        lado(cr, ui, y, fin)
    L.bloque(JUEGO_H, fn)


def _anillo(cr, cx, cy, r, f, ancho, col):
    """Anillo de avance: pista tenue y arco redondeado hasta f (0..1), desde arriba."""
    cr.save()
    cr.set_line_width(ancho)
    cr.set_line_cap(1)
    cr.new_path()
    cr.arc(cx, cy, r, 0, 2 * math.pi)
    cr.set_source_rgba(*C.con_alfa(TXT, .10))
    cr.stroke()
    if f > .003:
        cr.arc(cx, cy, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * min(1.0, f))
        cr.set_source_rgba(*col)
        cr.stroke()
    cr.restore()


def _cierre_ronda(cr, L, y, k, f, centro, titulo, lineas):
    """Fin de ronda: anillo que se llena con el puntaje adentro y, al lado, el título y los datos."""
    r = Si(58)
    cxa, cya = L.xi + r + Si(8), y + (JUEGO_H - W.BTN_H - Si(12)) / 2
    _anillo(cr, cxa, cya, r, f * k, Si(8), LAV)
    tw, th = W.medir(cr, centro, Si(34), 600)
    W.texto(cr, centro, cxa - tw / 2, cya - th / 2, Si(34), TXT, 600, 2 * r)
    xt, lh = cxa + r + Si(32), int(T16 * 1.55)
    yt = cya - (Si(34) + lh * len(lineas)) / 2
    W.texto(cr, titulo, xt, yt, Si(24), TXT, 600, L.xi + L.wi - xt)
    for i, s in enumerate(lineas):
        W.texto(cr, s, xt, yt + Si(38) + i * lh, T16, C.C2, 400, L.xi + L.wi - xt)


def _entra(cr, k, dx, fn):
    """Dibuja fn corriéndose dx px hacia su lugar mientras aparece (k 0..1)."""
    if k >= 1:
        return fn()
    cr.save()
    cr.translate(dx * (1 - k), 0)
    cr.push_group()
    fn()
    cr.pop_group_to_source()
    cr.paint_with_alpha(k)
    cr.restore()


def _boton_ronda(L, cr, y0, id_, t):
    """Botón principal abajo a la derecha, con su zona. Devuelve su dibujo."""
    bw = W.medir(cr, t, T14, 600)[0] + 2 * Si(16)
    x, dy = L.xi + L.wi - bw, JUEGO_H - W.BTN_H
    L.zona(id_, "btn", (x, y0 + dy, bw, W.BTN_H), foco=False)
    return lambda cr, y, ui: W.btn(cr, x, y + dy, bw, W.BTN_H, t, True, ui.get("hover") == id_)


def _texto_pie(cr, L, y, s, col=None, icono=None, peso=400):
    yb, d = y + JUEGO_H - W.BTN_H, Si(18)
    x = L.xi
    if icono:
        iconos.dibujar(cr, icono, x, yb + (W.BTN_H - d) / 2, d, col or C.C2)
        x += d + Si(8)
    W.texto(cr, s, x, yb + (W.BTN_H - W.medir(cr, "Ag", T14, peso)[1]) / 2, T14, col or C.C2, peso, L.wi * .66)


def _num_tecla(cr, i, xd, cy):
    """El número de la tecla que elige esa opción, tenue, con el borde derecho en xd."""
    s = str(i + 1)
    W.texto_der(cr, s, xd, cy - W.medir(cr, s, T12, 500, mono=True)[1] / 2, T12, C.con_alfa(TXT, .34), 500, True)


def _opcion(cr, x, y, w, h, bien, mal, contestada, hover, clave):
    """Fondo de una opción de Trivia o Cálculo: lavanda la correcta, negro con filete la que erraste, tenues las demás."""
    v = anim.nivel(("op", clave), contestada, .22, .01)
    if mal and not bien:
        W.rect_redondo(cr, x, y, w, h, Si(12), C.con_alfa(TXT, .07 * (1 - v)))
        W.rect_redondo(cr, x, y, w, h, Si(12), (0, 0, 0, v))
        W.filete_in(cr, x, y, w, h, Si(12), .22 * v)
    else:
        W.rect_redondo(cr, x, y, w, h, Si(12), C.con_alfa(LAV, .07 + .21 * v) if bien else C.con_alfa(TXT, .07 - .035 * v))
    W.hover_suave(cr, x, y, w, h, Si(12), hover and not contestada)
    return v


def _racha(cr, L, y, n):
    """La racha en grande, con cinco puntos que se van llenando."""
    s = str(n)
    W.texto(cr, s, L.xi, y, Si(26), TXT, 600, L.wi, True)
    xp = L.xi + W.medir(cr, s, Si(26), 600, mono=True)[0] + Si(8)
    W.texto(cr, "de racha", xp, y + W.medir(cr, "0", Si(26), 600)[1] - W.medir(cr, "Ag", T14, 400)[1] - Si(4), T14, C.C3, 400, 200)
    for i in range(5):
        v = anim.nivel(("racha", i), i < min(5, n), .2, .2)
        W.circulo(cr, L.xi + Si(3) + i * Si(12), y + Si(42), Si(3), C.con_alfa(TXT, .14))
        if v > .01:
            W.circulo(cr, L.xi + Si(3) + i * Si(12), y + Si(42), Si(3) * v, LAV)


def _juego_trivia(L, datos):
    cr, y0 = L.cr, L.y
    fin, resp = bool(datos.get("fin")), datos.get("resp")
    n, pos, pts = len(datos.get("ids") or [1]), int(datos.get("pos") or 0), int(datos.get("puntos") or 0)
    hist, rec, racha = list(datos.get("hist") or []), datos.get("record"), int(datos.get("racha") or 0)
    q, ops, ok = ("", [], -1) if fin else JG.trivia_vista(datos)
    cat, ic = ("", "") if fin else JG.trivia_categoria(datos)
    rep = not fin and JG.trivia_es_repaso(datos)
    gap, oh = Si(8), Si(48)
    ow = (L.wi - gap) / 2
    yo = JUEGO_H - W.BTN_H - Si(14) - 2 * oh - gap
    pos_op = [(L.xi + (i % 2) * (ow + gap), yo + (i // 2) * (oh + gap)) for i in range(len(ops))]
    if not fin and resp is None:
        for i, (x, dy) in enumerate(pos_op):
            L.zona("t:%d" % i, "btn", (x, y0 + dy, ow, oh), foco=False)
    boton = None
    if fin:
        boton = _boton_ronda(L, cr, y0, "sig", "Otra ronda")
    elif resp is not None and not datos.get("sigue_en"):         # si acertaste, la siguiente llega sola
        boton = _boton_ronda(L, cr, y0, "sig", "Ver resultado" if pos + 1 >= n else "Siguiente")

    def pregunta(cr, ui, y):
        d = Si(18)
        iconos.dibujar(cr, ic, L.xi, y + Si(18), d, LAV)
        W.texto(cr, cat + (" · Repaso" if rep else ""), L.xi + d + Si(8), y + Si(18) + (d - W.medir(cr, cat, T14, 500)[1]) / 2, T14, LAV, 500, L.wi)
        W.texto(cr, q, L.xi, y + Si(46), Si(22), TXT, 600, L.wi, False, 2, int(Si(22) * 1.3))
        for i, (x, dy) in enumerate(pos_op):
            bien, mal = resp is not None and i == ok, resp is not None and i == resp and i != ok
            v = _opcion(cr, x, y + dy, ow, oh, bien, mal, resp is not None, ui.get("hover") == "t:%d" % i, i)
            ct = TXT if bien else C.con_alfa(TXT, 1 - .6 * v)
            W.texto(cr, ops[i], x + Si(16), y + dy + (oh - W.medir(cr, ops[i], T16, 500)[1]) / 2, T16, ct, 500, ow - Si(52))
            if resp is None:
                _num_tecla(cr, i, x + ow - Si(16), y + dy + oh / 2)
            if bien or mal:      # además del color, un signo: se entiende sin distinguir los tonos
                iconos.dibujar(cr, "check" if bien else "x", x + ow - Si(14) - d, y + dy + (oh - d) / 2, d, C.con_alfa(LAV if bien else TXT, v * (1 if bien else .6)))

    def fn(cr, m, ui, y):
        k = anim.cambio("trivia", "fin" if fin else (datos["ids"][0], pos), .55 if fin else .3)
        w = (L.wi - (n - 1) * Si(4)) / n
        for i in range(n):              # avance de la ronda: un tramo por pregunta, lavanda si acertaste
            c = (LAV if hist[i] else C.con_alfa(TXT, .55)) if i < len(hist) else C.con_alfa(TXT, .34 if i == pos else .12)
            W.rect_redondo(cr, L.xi + i * (w + Si(4)), y, w, Si(4), Si(2), c)
        if fin:
            tit = "Ronda perfecta" if pts == n else "Muy bien" if pts >= n - 1 else "Buena ronda" if pts * 2 >= n else "La próxima sale mejor"
            _cierre_ronda(cr, L, y + Si(8), k, pts / n, "%d/%d" % (pts, n), tit,
                          ["%d de %d correctas" % (pts, n), "Récord nuevo" if datos.get("nuevo_record") else "Récord: %d" % rec if rec else ""])
        else:
            _entra(cr, k, Si(18), lambda: pregunta(cr, ui, y))
            if resp is None:
                _texto_pie(cr, L, y, "Pregunta %d de %d" % (pos + 1, n) + (" · Racha de %d" % racha if racha > 1 else ""), C.C3)
            else:
                bien = resp == ok
                _texto_pie(cr, L, y, str(datos.get("dice") or "") + ("" if bien else " Vuelve en %d días." % JG.DIAS_REPASO[0]),
                           LAV if bien else C.C2, "check" if bien else "x", 500)
        if boton:
            boton(cr, y, ui)
    L.bloque(JUEGO_H, fn)


def _juego_calculo(L, datos):
    """Cuentas sin reloj: arriba la racha y la mejor racha; al errar, tu opción queda en negro y se marca la correcta."""
    cr, y0 = L.cr, L.y
    resp = datos.get("resp")
    expr = "%s %s %s" % (datos.get("a", 0), {"-": "−"}.get(datos.get("op"), datos.get("op", "+")), datos.get("b", 0))
    ops = list(datos.get("opciones") or [])
    gap, bh = Si(8), Si(60)
    cw = (L.wi - 3 * gap) / 4
    yo = JUEGO_H - W.BTN_H - Si(14) - bh
    boton = _boton_ronda(L, cr, y0, "sig", "Siguiente") if resp is not None else None
    if resp is None:
        for i in range(len(ops)):
            L.zona("k:%d" % i, "btn", (L.xi + i * (cw + gap), y0 + yo, cw, bh), foco=False)
    racha, rec = (int(datos.get(c) or 0) for c in ("racha", "record"))
    bien = datos.get("bien")

    def fn(cr, m, ui, y):
        k = anim.cambio("calculo", (datos.get("puntos"), datos.get("total") if resp is None else "mal", expr), .2)
        _racha(cr, L, y, racha)
        if rec:
            t = "Récord nuevo" if datos.get("nuevo_record") else "Mejor racha: %d" % rec
            W.texto_der(cr, t, L.xi + L.wi, y + (Si(26) * 1.2 - W.medir(cr, "Ag", T14, 500)[1]) / 2, T14, LAV if datos.get("nuevo_record") else C.C3, 500)

        def cuenta():
            s = expr if resp is None else "%s = %s" % (expr, datos.get("res"))
            tw, th = W.medir(cr, s, Si(58), 600)
            W.texto(cr, s, L.xi + (L.wi - tw) / 2, y + Si(26) + (yo - Si(26) - th) / 2, Si(58), TXT, 600, L.wi)
        _entra(cr, k, Si(20) if resp is None else 0, cuenta)
        for i, o in enumerate(ops):
            x = L.xi + i * (cw + gap)
            ok, mal = resp is not None and o == datos.get("res"), resp == i
            _opcion(cr, x, y + yo, cw, bh, ok, mal, resp is not None, ui.get("hover") == "k:%d" % i, ("cal", i))
            if resp is None:
                _num_tecla(cr, i, x + cw - Si(10), y + yo + Si(13))
            tw, th = W.medir(cr, str(o), Si(24), 600)
            col = TXT if ok else C.con_alfa(TXT, k if resp is None else .45)
            W.texto(cr, str(o), x + (cw - tw) / 2, y + yo + (bh - th) / 2, Si(24), col, 600, cw)
        if bien is None:
            _texto_pie(cr, L, y, str(datos.get("dice") or ""), C.C3)
        elif bien:
            _texto_pie(cr, L, y, str(datos.get("previa") or datos.get("dice") or ""), LAV, "check", 500)
        else:
            _texto_pie(cr, L, y, str(datos.get("dice") or "") + " La racha vuelve a empezar.", C.C2, "x", 500)
        if boton:
            boton(cr, y, ui)
    L.bloque(JUEGO_H, fn)


def juego_reiniciar(datos, rng=None):
    """Botón 'Otra partida / Otra ronda' de cada juego (Memoria sigue en el mismo nivel)."""
    return JG.nuevo((datos or {}).get("modo_juego") or JG.MODOS[0][0], rng, JG.memoria_pares(datos))


def correo(datos, cr=None):
    L = base.Layout("correo", min(Si(584), M.PW), cr)
    cr = L.cr
    L.cabecera("Correo de hoy", str(datos.get("resumen") or "") or None)
    f = datos.get("foco") or {}
    pad, r = Si(16), Si(12)
    lh = int(T14 * 1.4)
    if f:
        de, hr, tx = str(f.get("de", "")), str(f.get("hora", "")), str(f.get("texto", ""))
        b1, b2 = "Responder por voz", "Ver los importantes"
        w1, w2 = (W.medir(cr, b, T14, 600)[0] + 2 * Si(16) for b in (b1, b2))
        iw = L.wi - 2 * pad
        ht = _alto(cr, tx, T14, 400, iw, 4, lh)
        hf = pad + lh + Si(4) + ht + Si(8) + W.BTN_H + pad

        def foco(cr, m, ui, y):
            W.rect_redondo(cr, L.xi, y, L.wi, hf, r, C.RELLENO)
            W.texto(cr, de, L.xi + pad, y + pad, T14, TXT, 600, iw - Si(60))
            W.texto_der(cr, hr, L.xi + L.wi - pad, y + pad + (lh - W.medir(cr, hr, T12, 400, mono=True)[1]) / 2, T12, C.C3, 400, True)
            W.texto(cr, tx, L.xi + pad, y + pad + lh + Si(4), T14, TXT, 400, iw, False, 4, lh)
            yb = y + hf - pad - W.BTN_H
            W.btn(cr, L.xi + pad, yb, w1, W.BTN_H, b1, True, ui.get("hover") == "responder")
            W.btn(cr, L.xi + pad + w1 + Si(8), yb, w2, W.BTN_H, b2, False, ui.get("hover") == "importantes")
        y = L.bloque(hf, foco)
        yb = y + hf - pad - W.BTN_H
        L.zona("responder", "btn", (L.xi + pad, yb, w1, W.BTN_H), foco=False)
        L.zona("importantes", "btn", (L.xi + pad + w1 + Si(8), yb, w2, W.BTN_H), foco=False, menu="correo")
    otros = [x for x in (datos.get("otros") or []) if isinstance(x, dict)][:2 if f else 3]      # tres mails en total
    if otros:
        g = Si(12)
        hm = g + lh + Si(4) + lh + g

        def fn(cr, m, ui, y):
            for i, x in enumerate(otros):
                yy = y + i * hm
                cr.set_source_rgba(*C.FILETE)
                cr.rectangle(L.xi, yy, L.wi, 1)
                cr.fill()
                hr = str(x.get("hora", ""))
                W.texto(cr, str(x.get("de", "")), L.xi, yy + g, T14, TXT, 600, L.wi - Si(60))
                W.texto_der(cr, hr, L.xi + L.wi, yy + g + (lh - W.medir(cr, hr, T12, 400, mono=True)[1]) / 2, T12, C.C3, 400, True)
                W.texto(cr, str(x.get("texto", "")), L.xi, yy + g + lh + Si(4), T14, C.C2, 400, L.wi)
        L.bloque(hm * len(otros) - (0), fn)
    _meta(L, str(datos.get("resto") or ""), str(datos.get("nota") or "solo lectura"))
    _con_tira(L, datos, "correo")
    return L.fin()


def buscar(datos, cr=None):
    L = base.Layout("buscar", min(Si(584), M.PW), cr)
    cr = L.cr
    preg = str(datos.get("pregunta") or "").strip()
    if preg:
        L.bloque(_alto(cr, preg, T14, 400, L.wi, 2), lambda cr, m, ui, y: W.texto(cr, preg, L.xi, y, T14, C.C3, 400, L.wi, False, 2))
    resp = str(datos.get("respuesta") or datos.get("texto") or "").strip()
    lh = int(T16 * 1.5)
    if resp:
        L.bloque(_alto(cr, resp, T16, 400, L.wi, 6, lh), lambda cr, m, ui, y: texto_citas(cr, L.xi, y, resp, T16, L.wi, 6, lh))
    fuentes = [x for x in (datos.get("fuentes") or []) if isinstance(x, dict)][:5]
    if fuentes:
        hf = Si(20) + 2 * Si(10)

        def fn(cr, m, ui, y):
            for i, x in enumerate(fuentes):
                yy = y + i * hf
                cr.set_source_rgba(*C.FILETE)
                cr.rectangle(L.xi, yy, L.wi, 1)
                cr.fill()
                ty = yy + Si(10)
                dom = str(x.get("dominio", ""))
                dw = W.medir(cr, dom, T12, 400, mono=True)[0]
                W.texto(cr, str(i + 1), L.xi, ty + (Si(20) - W.medir(cr, "0", T12, 400, mono=True)[1]) / 2, T12, LAV, 400, Si(24), True)
                W.texto(cr, str(x.get("titulo", "")), L.xi + Si(36), ty + (Si(20) - W.medir(cr, "Ag", T14, 400)[1]) / 2, T14, TXT, 400, L.wi - Si(36) - dw - Si(12))
                W.texto_der(cr, dom, L.xi + L.wi, ty + (Si(20) - W.medir(cr, dom, T12, 400, mono=True)[1]) / 2, T12, C.C3, 400, True)
        L.bloque(hf * len(fuentes), fn)
    _acciones(L, [("fuentes", "Abrir las fuentes", True), ("guardar", "Guardar en Notas", False)])
    for z in L.zonas:
        if z["id"] == "fuentes":
            z["link"] = next((str(x.get("url")) for x in fuentes if str(x.get("url") or "").startswith("https://")), None)
    _con_tira(L, datos, "")
    return L.fin()


def clase(datos, cr=None):
    L = base.Layout("clase", min(Si(584), M.PW), cr)
    cr = L.cr
    titulo, reloj = str(datos.get("titulo") or "Modo clase"), str(datos.get("reloj") or "")
    th = W.medir(cr, titulo, W.T_HDR, 600)[1]
    h = max(th, W.BTN_CHICO)

    def cab(cr, m, ui, y):
        W.texto(cr, titulo, L.xi + Si(4), y + (h - th) / 2, W.T_HDR, TXT, 600, L.wi - Si(100))
        rw = W.medir(cr, reloj, T12, 500, mono=True)[0]
        xr = L.xi + L.wi - Si(4)
        W.texto_der(cr, reloj, xr, y + (h - W.medir(cr, reloj, T12, 500, mono=True)[1]) / 2, T12, C.C2, 500, True)
        pulso = .65 + .35 * math.cos(ui.get("t", 0.0) * 2 * math.pi / 1.6)
        W.circulo(cr, xr - rw - Si(8) - Si(4), y + h / 2, Si(4), C.con_alfa(LAV, pulso))
    L.bloque(h, cab)
    vivo = str(datos.get("vivo") or "").split()
    lh28 = Si(28)
    while len(vivo) > 1 and V._medir_t(cr, " ".join(vivo), T20, 500, L.wi, 4, lh28)[1] > 3 * lh28:
        vivo = vivo[1:]
    txt = " ".join(vivo)
    hd = Si(84)

    def dic(cr, m, ui, y):
        if not txt:
            return
        hh = V._medir_t(cr, txt, T20, 500, L.wi, 3, lh28)[1]
        cr.save()
        cr.rectangle(L.xi, y, L.wi, hd)
        cr.clip()
        W.texto(cr, txt, L.xi, y + hd - hh, T20, TXT, 500, L.wi, False, 3, lh28)
        cr.restore()
    L.bloque(hd, dic)
    L.bloque(int(T12 * 1.4), lambda cr, m, ui, y: W.texto(cr, "Resumen en vivo", L.xi, y, T12, C.C3, 400, L.wi))
    puntos = [x for x in (datos.get("puntos") or []) if isinstance(x, dict)][-4:]
    lh14 = int(T14 * 1.4)
    wt = L.wi - Si(48) - Si(12)
    alts = [_alto(cr, str(p.get("texto", "")), T14, 400, wt, 3, lh14) for p in puntos]
    g = Si(8)

    def pts(cr, m, ui, y):
        yy = y
        for p, ah in zip(puntos, alts):
            W.texto(cr, str(p.get("hora", "")), L.xi, yy + (Si(20) - W.medir(cr, "0", T12, 400, mono=True)[1]) / 2, T12, C.C3, 400, Si(48), True)
            W.texto(cr, str(p.get("texto", "")), L.xi + Si(48) + Si(12), yy, T14, TXT, 400, wt, False, 3, lh14)
            yy += ah + g
    if puntos:
        L.bloque(sum(alts) + g * (len(puntos) - 1), pts)
    _acciones(L, [("marcar", "Marcar este momento", False), ("terminar", "Terminar y guardar", True)], "no habla en clase")
    _con_tira(L, datos, "")
    return L.fin()


# ------------------------------------------------------------------ mirar (voz-ojos): pregunta, miniatura, texto que llega de a poco, compras
MINI_LADO, MINI_R = Si(36), Si(8)          # miniatura chica con esquinas redondeadas
LINEAS_MIRAR, LINEAS_MIRAR_COMPRA = 12, 3


def _barrido(cr, L, y, ui):
    """La barrita fina que corre de 'Pensando' (mismo dibujo que la escena pensando)."""
    hb = max(2, Si(2))
    cr.set_source_rgba(*C.FILETE)
    cr.rectangle(L.xi, y, L.wi, hb)
    cr.fill()
    t = ui.get("t", 0.0)
    ancho = L.wi * 0.28
    x0 = L.xi - ancho + (L.wi + ancho) * ((t % 1.4) / 1.4)
    a, b = max(x0, L.xi), min(x0 + ancho, L.xi + L.wi)
    if b > a:
        cr.save()
        cr.rectangle(a, y, b - a, hb)
        cr.clip()
        g = cairo.LinearGradient(x0, 0, x0 + ancho, 0)
        g.add_color_stop_rgba(0, LAV[0], LAV[1], LAV[2], 0)
        g.add_color_stop_rgba(0.4, LAV[0], LAV[1], LAV[2], 1)
        g.add_color_stop_rgba(1, LAV[0], LAV[1], LAV[2], 1)
        cr.set_source(g)
        cr.rectangle(x0, y, ancho, hb)
        cr.fill()
        cr.restore()


def _fila_opcion(L, cr, o, i, ancho_col):
    """Una opción de compra: (alto, dibujo, ancho del botón Buscar). Etiqueta CHICA (ajustada al texto) solo en la recomendada;
    nombre y precio comparten línea con el nombre acortado (elipsis) para que nunca se encimen; el motivo va debajo."""
    pad = Si(10)
    hb = Si(28)
    bw = W.ancho_btn_chico(cr, "Buscar")
    colw = ancho_col - bw - 3 * pad
    pw_ = W.medir(cr, o["precio"], Si(13), 500, mono=True)[0] if o["precio"] else 0
    nw = colw - (pw_ + Si(10) if pw_ else 0)
    hn = W.medir(cr, "Ag", T14, 600)[1]
    lh = int(Si(12) * 1.6)
    hm = _alto(cr, o["motivo"], Si(12), 400, colw, 2, lh) if o["motivo"] else 0
    ph_ = Si(16)                                   # alto de la etiqueta
    chip = ("Recomendada", W.medir(cr, "Recomendada", Si(10), 600)[0] + 2 * Si(8)) if o["recomendada"] else None
    h = pad + (ph_ + Si(4) if chip else 0) + hn + (Si(3) + hm if hm else 0) + pad
    h = max(h, hb + 2 * pad)

    def fn(cr, m, ui, y, x=None):
        x = L.xi if x is None else x
        if o["recomendada"]:
            W.rect_redondo(cr, x, y, ancho_col, h, Si(12), C.con_alfa(LAV[:3], .55))
            W.rect_redondo(cr, x + 1, y + 1, ancho_col - 2, h - 2, Si(12) - 1, C.INV)
            W.rect_redondo(cr, x + 1, y + 1, ancho_col - 2, h - 2, Si(12) - 1, C.LAV_SUAVE)
        else:
            W.rect_redondo(cr, x, y, ancho_col, h, Si(12), C.FILETE)
            W.rect_redondo(cr, x + 1, y + 1, ancho_col - 2, h - 2, Si(12) - 1, C.INV)
        yy = y + pad
        xt = x + pad
        if chip:
            W.rect_redondo(cr, xt, yy, chip[1], ph_, ph_ / 2, C.LAV)
            W.texto(cr, chip[0], xt + Si(8), yy + (ph_ - W.medir(cr, chip[0], Si(10), 600)[1]) / 2, Si(10), C.INV, 600, chip[1])
            yy += ph_ + Si(4)
        W.texto(cr, o["nombre"], xt, yy, T14, TXT, 600, nw)
        if pw_:
            W.texto_der(cr, o["precio"], xt + colw, yy + (hn - W.medir(cr, o["precio"], Si(13), 500, mono=True)[1]) / 2, Si(13), C.C2, 500, True)
        if hm:
            W.texto(cr, o["motivo"], xt, yy + hn + Si(3), Si(12), C.C2, 400, colw, False, 2, lh)
        W.btn_chico(cr, x + ancho_col - pad - bw, y + (h - hb) / 2, hb, "Buscar", None, bool(o["recomendada"]), ui.get("hover") == f"ojos_buscar:{i}")
    return h, fn, bw, hb


def mirar(datos, cr=None):
    """Panel de voz-ojos mirar, en la barra: pregunta + miniatura, 'Pensando' o el texto que va llegando, hasta 3 opciones
    de compra (recomendada destacada, Buscar en Google por nombre), Copiar y cerrar (Esc / ×). Todo el texto es dato."""
    from . import caratula as _car, ojos as OJ
    L = base.Layout("mirar", M.PW_C, cr)
    cr = L.cr
    fase = datos.get("fase") or "pensando"
    preg = str(datos.get("pregunta") or "").strip() or "¿Qué hay en la pantalla?"
    txt = str(datos.get("texto") or "").strip()
    err = str(datos.get("error") or "").strip()
    ops = [o for o in (datos.get("opciones") or []) if isinstance(o, dict)][:3] if fase == "fin" else []
    hx = Si(22)                                         # lado de la × de cerrar
    hh = max(hx, VI.CINTA_NUDO + 10)                    # alto: entra el Nudo con su aro

    def cab(cr, m, ui, y):
        titulo = "MIRANDO LA PANTALLA" if fase in ("pensando", "texto") else ("NO PUDE MIRAR" if fase == "error" else "LO QUE VEO")
        nx, ny, t = L.xi + VI.CINTA_NUDO / 2 + 4, y + hh / 2, ui.get("t", 0.0)
        VI.dibujar_nudo(cr, nx, ny, t, estado="oido", tam=VI.CINTA_NUDO)   # el logo de Lexa, con su aro violeta
        if fase in ("pensando", "texto"):
            VI._aro_carga(cr, nx, ny, t)
        W.texto(cr, titulo, L.xi + VI.CINTA_NUDO + Si(14), y + (hh - W.medir(cr, titulo, T12, 500, mono=True)[1]) / 2, T12, LAV, 500, L.wi - hx - Si(60) - VI.CINTA_NUDO - Si(14), True)
        xc = L.xi + L.wi - hx
        W.hover_suave(cr, xc, y + hh / 2 - hx / 2, hx, hx, hx / 2, ui.get("hover") == "ojos_cerrar")
        d = hx * .22
        cr.set_source_rgba(*C.C2)
        cr.set_line_width(max(1.5, Si(1.2)))
        cx_, cy_ = xc + hx / 2, y + hh / 2
        for a, b in ((-1, -1), (-1, 1)):
            cr.move_to(cx_ + a * d, cy_ + b * d)
            cr.line_to(cx_ - a * d, cy_ - b * d)
        cr.stroke()
        W.texto_der(cr, "Esc", xc - Si(6), y + (hh - W.medir(cr, "Esc", T12, 400, mono=True)[1]) / 2, T12, C.C3, 400, True)
    y0 = L.bloque(hh, cab, Si(10))
    L.zona("ojos_cerrar", "btn", (L.xi + L.wi - hx, y0, hx, hx), foco=False)
    # pregunta + miniatura
    wq = L.wi - MINI_LADO - Si(10)
    hq = _alto(cr, preg, T14, 400, wq, 2)
    hf = max(MINI_LADO, hq)
    mini = datos.get("mini") or ""

    def fila_preg(cr, m, ui, y):
        _car.pintar(cr, L.xi, y + (hf - MINI_LADO) / 2, MINI_LADO, MINI_R, mini, preg, False, 1.0)
        W.texto(cr, preg, L.xi + MINI_LADO + Si(10), y + (hf - hq) / 2, T14, C.C2, 400, wq, False, 2)
    L.bloque(hf, fila_preg, Si(10))
    L.bloque(1, lambda cr, m, ui, y: (cr.set_source_rgba(*C.FILETE), cr.rectangle(L.xi, y, L.wi, 1), cr.fill()), Si(10))
    lh = int(T16 * 1.5)
    if err:
        L.bloque(_alto(cr, err, T16, 400, L.wi, 4, lh), lambda cr, m, ui, y: W.texto(cr, err, L.xi, y, T16, C.PELIGRO, 400, L.wi, False, 4, lh), Si(8))
    elif not txt:
        hp = Si(24)
        L.bloque(hp, lambda cr, m, ui, y: W.texto(cr, "Pensando", L.xi, y + (hp - W.medir(cr, "Ag", T16, 500)[1]) / 2, T16, TXT, 500, L.wi), Si(8))
    else:
        n = LINEAS_MIRAR_COMPRA if ops else LINEAS_MIRAR
        L.bloque(_alto(cr, txt, T16, 400, L.wi, n, lh), lambda cr, m, ui, y: W.texto(cr, txt, L.xi, y, T16, TXT, 400, L.wi, False, n, lh), Si(10))
    if fase in ("pensando", "texto"):
        hb = max(2, Si(2))
        L.bloque(hb, lambda cr, m, ui, y: _barrido(cr, L, y, ui), Si(6))
    for i, o in enumerate(ops):
        h, fn, bw, hb = _fila_opcion(L, cr, o, i, L.wi)
        y = L.bloque(h, lambda cr, m, ui, y, fn=fn: fn(cr, m, ui, y), Si(8))
        L.zona(f"ojos_buscar:{i}", "btn", (L.xi + L.wi - Si(10) - bw, y + (h - hb) / 2, bw, hb), foco=False, nombre=o["nombre"])
    if fase in ("fin", "error") and (txt or err):
        h = W.BTN_H
        bw = W.medir(cr, "Copiar", T14, 600)[0] + 2 * Si(16)

        def pie(cr, m, ui, y):
            W.btn(cr, L.xi, y, bw, h, "Copiar", False, ui.get("hover") == "copiar")
            nota = "Buscar solo busca el nombre en Google" if ops else "La voz dice un resumen"
            W.texto_der(cr, nota, L.xi + L.wi, y + (h - W.medir(cr, nota, T12, 400, mono=True)[1]) / 2, T12, C.C3, 400, True)
        y = L.bloque(h, pie)
        L.zona("copiar", "btn", (L.xi, y, bw, h), foco=False, texto=OJ.texto_copia(datos))
    return L.fin()


class EscenaMirar:
    """Envuelve la escena 'mirar' en Escala (F_CONV) y pinta antes el fondo del panel casi OPACO, para que el texto de las
    ventanas de atrás no se transparente. Mismas zonas, pw y ph que Escala."""
    FONDO = (0.043, 0.043, 0.051, 0.985)

    def __init__(self, esc):
        self.e = Escala(esc, M.F_CONV)
        self.pw, self.ph = self.e.pw, self.e.ph

    def __getattr__(self, k):
        return getattr(self.__dict__["e"], k)

    def zonas(self, cx=M.CX, scroll=0):
        return self.e.zonas(cx, scroll)

    def dibujar(self, cr, cx=M.CX, pw=None, ph=None, prog=10.0, ui=None):
        from . import forma
        pw_, ph_ = (self.pw if pw is None else pw), (self.ph if ph is None else ph)
        if ph_ >= 1:
            cr.save()
            forma.camino(cr, pw_, ph_, cx)
            cr.clip()
            cr.rectangle(0, M.YB, M.SUPERFICIE_W, M.SUPERFICIE_H)
            cr.set_source_rgba(*self.FONDO)
            cr.fill()
            cr.restore()
        self.e.dibujar(cr, cx, pw, ph, prog, ui)


# ------------------------------------------------------------------ registro
CONSTRUCTORES = {"escuchando": escuchando, "pensando": pensando, "hablando": hablando, "respuesta": respuesta,
                 "orden": orden, "agenda": agenda, "reuniones": reuniones, "aviso": aviso,
                 "charla": charla, "clima": clima, "recordatorios": recordatorios, "notas": notas, "musica": musica,
                 "capacidades": capacidades, "resumen": resumen, "ruta": ruta, "buscar": buscar, "clase": clase,
                 "juego": juego, "correo": correo, "tira": tira, "cinta": cinta, "mirar": mirar}


class Escala:
    """Escena de voz dibujada a M.F_VOZ del tamaño original, centrada en cx (centro de pantalla) y pegada a la barra (YB).
    Un solo factor para ancho, alto, tipografías y paddings: la escena se arma y se dibuja en sus medidas de siempre y
    Cairo la achica (vectorial, sin repintar de más). Las zonas de clic se llevan al mismo sistema."""

    def __init__(self, esc, f=None):
        self.esc, self.f = esc, (M.F_VOZ if f is None else f)
        self.pw, self.ph = int(round(esc.pw * self.f)), int(round(esc.ph * self.f))

    def __getattr__(self, k):
        return getattr(self.__dict__["esc"], k)

    def zonas(self, cx=M.CX, scroll=0):
        f = self.f
        out = []
        for z in self.esc.zonas(cx, scroll):
            x, y, w, h = z["rect"]
            out.append(dict(z, rect=(cx + (x - cx) * f, M.YB + (y - M.YB) * f, w * f, h * f)))
        return out

    def dibujar(self, cr, cx=M.CX, pw=None, ph=None, prog=10.0, ui=None):
        f = self.f
        cr.save()
        cr.translate(cx, M.YB)
        cr.scale(f, f)
        cr.translate(-cx, -M.YB)
        self.esc.dibujar(cr, cx, (self.pw if pw is None else pw) / f, (self.ph if ph is None else ph) / f, prog, ui)
        cr.restore()


CONVERSACION = ("escuchando", "pensando", "hablando", "respuesta", "orden", "charla")


def construir(nombre, datos, cr=None):
    esc = CONSTRUCTORES[nombre](datos or {}, cr)
    if nombre == "mirar":
        return EscenaMirar(esc)
    if nombre in CONVERSACION:
        return Escala(esc, M.F_CHARLA if nombre == "charla" else M.F_CONV)
    return esc if nombre in ("aviso", "cinta") else Escala(esc)     # el aviso con botones tiene su propio ancho (M.AV_W)


# ------------------------------------------------------------------ PNG (cairo puro, sin GTK ni pantalla)
def escena_voz(nombre, charla="on", ahora=None):
    """(decisión, escena | None) de una escena con los datos de ejemplo de fixtures/voz.json, como si la hubieran forzado."""
    from . import vozlexa
    m = vozlexa.muestras()
    ahora = m["ahora_ts"] if ahora is None else ahora
    if nombre.startswith("mirar:"):          # variantes de ejemplo: mirar:pensando | mirar:texto | mirar:compra
        d = dict(m.get("mirar_" + nombre[6:], {}))
        d["mini"] = os.path.join(os.path.dirname(os.path.abspath(__file__)), d.get("mini", ""))
        dec = vozlexa.decidir({"estado": "oido", "modo": "charla"}, "on", None, ("mirar", d), ahora)
    elif nombre == "reposo":          # oído abierto sin nadie hablando: la cinta en reposo
        dec = vozlexa.decidir({"estado": "oido", "modo": "charla"}, charla, None, None, ahora, fija=False)
        dec["datos"]["oido_desde"] = ahora - 754
    elif nombre == "ninguna":
        dec = vozlexa.decidir({"estado": "oido", "modo": "charla"}, charla, None, None, ahora)
    else:
        dec = vozlexa.decidir({"estado": "oido", "modo": "charla"}, charla, None, (nombre, m.get(nombre, {})), ahora)
        if dec["escena"] in ("cinta", "charla"):
            dec["datos"].setdefault("oido_desde", ahora - 754)       # 0:12:34 de oído, para la foto
    return dec, (construir(dec["escena"], dec["datos"]) if dec["escena"] else None)


def escena_png(nombre, ruta, prueba=True, t=1.0, charla="on"):
    """Renderiza la barra con la escena de la voz (panel abierto, sin animación). Devuelve (pw, ph, decisión)."""
    from . import dibujo, estado as E, panel as P, vozlexa
    dec, esc = escena_voz(nombre, charla)
    est = (E.Estado(E.cargar_fixture("estado")) if prueba else E.Estado()).copia()
    est.update(vozlexa.para_barra(dec))
    pn = P.Panel(reduce=True)
    if esc:
        pn.abrir("lexa", tam=(esc.pw, esc.ph))
    pw, ph, cx = pn.forma()
    ui = {"t": t, "ahora": vozlexa.muestras()["ahora_ts"]}
    dibujo.render_png(ruta, est, t, None, pw, ph, cx, prueba=prueba,
                      contenido=(lambda cr, cx_, pw_, ph_: esc.dibujar(cr, cx_, pw_, ph_, 10.0, ui)) if esc else None)
    return pw, ph, dec
