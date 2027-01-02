"""Escenas de la VOZ de Lexa dibujadas con Cairo puro y el motor de la barra (medidas, colores, widgets).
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
Sp = M.Sp                  # adentro del panel compacto (Hoy, Más, cabecera y pie)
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
    """Texto con las primeras `palabra` palabras en color pleno y el resto atenuado (como .leida)."""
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
    """Texto normal con las citas ¹²³ en lavanda (el <sup>)."""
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
    """Tabla: borde filete, radio 12, encabezado de 32, filas de 40, primera columna en negrita, resto mono."""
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
    """Lista: hora mono | título | donde. filas: [{hora, titulo, donde, estado: pas|prox|fut|ahora}]."""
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
            fin = str(e.get("fin") or "")
            if fin[:1].isdigit() and str(e.get("hora", "")) <= ahora < fin:     # en curso según su fin: no va en gris
                e["estado"], e["curso"], prox_hecho = "prox", True, True
            else:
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
ICONO_PESTANA = {"hoy": "cal", "correo": "mail", "musica": "nota", "charla": "globo", "juegos": "mando", "mas": "puntos4"}
# íconos de línea propios (caja 20×20), registrados acá para no tocar iconos.py
iconos.ICON.update({
    "nota": [("path", "M8 15V4.5l8-1.8V13"), ("circle", 5.6, 15, 2.4), ("circle", 13.6, 13, 2.4)],
    "globo": [("path", "M10 3.5c-4.1 0-7 2.6-7 5.9 0 1.8.9 3.4 2.3 4.5L4.5 17l3.6-1.8c.6.1 1.2.2 1.9.2 4.1 0 7-2.7 7-6s-2.9-5.9-7-5.9z")],
    "mando": [("path", "M6.5 6h7a4.5 4.5 0 0 1 4.4 5.4l-.4 2a2 2 0 0 1-3.4 1L12.7 13H7.3l-1.4 1.4a2 2 0 0 1-3.4-1l-.4-2A4.5 4.5 0 0 1 6.5 6zM6.5 8.2v3M5 9.7h3"),
              ("circle", 13.6, 9.6, .9, True)],
    "puntos4": [("circle", 6.5, 6.5, 2.2), ("circle", 13.5, 6.5, 2.2), ("circle", 6.5, 13.5, 2.2), ("circle", 13.5, 13.5, 2.2)],
    "lluvia": [("path", "M6 12.5h8a3 3 0 0 0 .5-5.95A4.5 4.5 0 0 0 6 6a3.3 3.3 0 0 0 0 6.5z"), ("path", "M7 15l-.8 2M11 15l-.8 2M15 15l-.8 2")],
})
_PIE = {}                 # selección que se desliza: {"sel", "desde" (x, w), "ahora" (x, w)}


def _deslizar_pie(activa, x, w):
    """(x, w) del fondo de la pestaña activa ahora: viaja desde donde estaba la anterior."""
    espacio, anim.ESPACIO[0] = anim.ESPACIO[0], "pie"         # el pie es uno solo para todas las pantallas
    u = anim.cambio("sel", activa)
    anim.ESPACIO[0] = espacio
    st = _PIE
    if st.get("sel") != activa:
        st["desde"], st["sel"] = st.get("ahora", (x, w)), activa
    x0, w0 = st.get("desde", (x, w))
    st["ahora"] = (x0 + (x - x0) * u, w0 + (w - w0) * u)
    return st["ahora"]


def _correo_pendiente(datos):
    """¿Hay algo no leído o importante? Sale de los datos (Hoy) o de la caché del correo; nunca consulta."""
    mails = datos.get("mails")
    if "mails" not in datos:
        from . import vozlexa
        mails = vozlexa.mails_hoy()
    return any(isinstance(m, dict) and (m.get("no_leido") or m.get("importante")) for m in (mails or []))


PIE_PIL, PIE_AIRE = Sp(21), Sp(5)       # 34, 8: alto de cada pestaña y aire arriba (abajo, el mismo que a los costados)


def _pestanas(L, datos):
    """Pie: filete arriba, ícono + etiqueta por pestaña, la activa con fondo claro que se desliza, y "Esc" a la derecha, a
    plomo con el borde del contenido.
    Mide lo mismo en todas las pantallas. Cada pestaña es una zona 'tab:<id>' con `menu`; sin destino
    (datos['destinos'] = lista de menús disponibles) queda atenuada y sin zona."""
    cr, w = L.cr, L.w
    destinos = datos.get("destinos")
    activa = str(datos["pestana"]) if "pestana" in datos else "hoy"      # "" = ninguna resaltada
    px, ph_, gap, ic, sep, tope = M.P_PIE, PIE_PIL, Sp(1.5), Sp(11), Sp(4), Sp(8.5)
    lado = M.P_X - tope                            # con el relleno entero, el ícono de Hoy queda a plomo con el contenido
    te, eh = Sp(8.5), Sp(14)                       # la tecla Esc: 14 px en una cajita de 23
    ew = W.medir(cr, "Esc", te, 500)[0] + 2 * Sp(5)
    con_esc = activa != "charla"                   # en la charla se sale con Apagar: Esc no la corta
    n = len(PESTANAS)
    anchos = [W.medir(cr, et, px, 500)[0] for _, et, _ in PESTANAS]
    libre = w - lado - (M.P_X + ew + Sp(8) if con_esc else lado)
    con_icono = sum(anchos) + n * (ic + sep + 2 * Sp(3)) + (n - 1) * gap <= libre       # panel angosto: solo el texto
    if not con_icono:
        ic = sep = 0
    pad = max(Sp(3), min(tope, (libre - sum(anchos) - n * (ic + sep) - (n - 1) * gap) // (2 * n)))
    xs, x = [], lado
    for (id_, et, menu), tw in zip(PESTANAS, anchos):
        bw = tw + ic + sep + 2 * pad
        xs.append((id_, et, menu, x, bw))
        x += bw + gap
    xe = w - M.P_X - ew
    y0 = L.y + PIE_AIRE
    ok = lambda menu: menu is not None and (destinos is None or menu in destinos)
    if con_esc:
        L.zona("cerrar", "btn", (xe, y0, ew, ph_), foco=False)
    for id_, et, menu, x, bw in xs:
        if ok(menu):
            L.zona("tab:" + id_, "btn", (x, y0, bw, ph_), foco=False, menu=menu)
    punto = _correo_pendiente(datos)

    def fn(cr, m, ui, y):
        cr.set_source_rgba(*C.FILETE)
        cr.rectangle(L.xi, y, w - 2 * L.xi, 1)
        cr.fill()
        yy = y + PIE_AIRE
        for id_, et, menu, x, bw in xs:
            if id_ == activa:
                sx, sw = _deslizar_pie(activa, x, bw)
                W.claro(cr, sx, yy, sw, ph_, W.R_SEL)
        for id_, et, menu, x, bw in xs:
            act = id_ == activa
            k = anim.nivel(("pie", id_), ok(menu) and not act and ui.get("hover") == "tab:" + id_)
            if k > .002:
                W.rect_redondo(cr, x, yy, bw, ph_, W.R_SEL, C.con_alfa(C.HOVER, C.HOVER[3] * k))
            col = TXT if act else C.con_alfa(TXT, (.62 + .26 * k) if ok(menu) else .25)
            if con_icono:
                iconos.dibujar(cr, ICONO_PESTANA[id_], x + pad, yy + (ph_ - ic) / 2, ic, col, 1.7)
            W.texto(cr, et, x + pad + ic + sep, yy + (ph_ - W.medir(cr, et, px, 500)[1]) / 2, px, col, 500, bw - pad)
            if id_ == "correo" and punto and con_icono:
                W.circulo(cr, x + pad + ic, yy + (ph_ - ic) / 2 + 1, Sp(2.2) + 1.5, (0, 0, 0, 1))
                W.circulo(cr, x + pad + ic, yy + (ph_ - ic) / 2 + 1, Sp(2.2), LAV)
        if not con_esc:
            return
        ye, kh = yy + (ph_ - eh) / 2, ui.get("hover") == "cerrar"
        W.rect_redondo(cr, xe, ye, ew, eh, Sp(4), C.RELLENO)        # una tecla: se lee como atajo, no como otra pestaña
        W.hover_suave(cr, xe, ye, ew, eh, Sp(4), kh)
        W.texto(cr, "Esc", xe + Sp(5), ye + (eh - W.medir(cr, "Esc", te, 500)[1]) / 2, te, C.C2 if kh else C.C3, 500, ew)
    L.bloque(PIE_AIRE + ph_ + lado, fn, 0)
    L._pie = True


def con_pestanas(menu, activa):
    """Un menú de la barra (Correo, Música) con el mismo pie de pestañas que el resto del panel de Lexa."""
    L = base.Layout(menu.nombre, menu.pw, compacto=True)
    L.y = menu.total
    _pestanas(L, {"pestana": activa})
    return base.Menu(menu.nombre, menu.pw, L.y, menu.bloques + L.bloques, menu.zonas_local + L.zonas, menu.c)


def se_mueve(escena, datos):
    """¿La escena cambia sola de un cuadro al otro? Las quietas no piden 60 cuadros por segundo mientras están abiertas."""
    if escena == "juego":
        return False                      # ningún juego tiene reloj: solo se mueve al tocar
    return escena not in ("agenda", "capacidades")


# ---- Hoy: solo el horario, en el panel
# compacto. Cabecera en un renglón, la semana, y el día: el evento actual o el próximo manda con su fila alta y todos los
# demás van en una fila simple. El panel mide lo que mide su contenido; con muchos eventos se ven HOY_FILAS y el resto se
# recorre con la rueda (datos['desde']).
HOY_FILAS = 6             # eventos visibles a la vez; con más, la rueda los recorre adentro del horario
_AHORA_H, _FILA_EV, _FILA_DEST = Sp(8), Sp(25), Sp(39)      # 13, 41, 63
_num = W.num              # horas y temperaturas con cifras tabulares
SANGRIA = Sp(6)           # lo que el fondo de una fila sobresale a cada lado: el texto queda a plomo con la cabecera


def _cabecera_p(L, titulo, detalle="", gap=Sp(8)):
    """Cabecera de una pestaña en un solo renglón: el título y, a la derecha sobre la misma línea, un detalle tenue."""
    cr = L.cr
    h = W.medir(cr, titulo, M.P_TIT, 600)[1]
    dy = W.linea_base(cr, M.P_TIT, 600) - W.linea_base(cr, M.P_CHICO)

    def fn(cr, m, ui, y):
        wd = W.texto_der(cr, detalle, L.xi + L.wi, y + dy, M.P_CHICO, C.C2) + Sp(10) if detalle else 0
        W.texto(cr, titulo, L.xi, y, M.P_TIT, TXT, 600, L.wi - wd)
    L.bloque(h, fn, gap)


def _semana(L, sem):
    gap, hs = Sp(3), Sp(35)
    cw = (L.wi + 2 * SANGRIA - 6 * gap) / 7
    x0 = L.xi - SANGRIA
    i_hoy = next((i for i, d in enumerate(sem) if d.get("hoy")), -1)

    def fn(cr, m, ui, y):
        for i, d in enumerate(sem):
            x = x0 + i * (cw + gap)
            sel = bool(d.get("sel", d.get("hoy")))        # resaltado: el día elegido (por defecto, hoy)
            if sel:
                W.claro(cr, x, y, cw, hs, W.R_SEL)
            elif d.get("iso"):
                W.hover_suave(cr, x, y, cw, hs, W.R_SEL, ui.get("hover") == "dia:" + d["iso"])
            dl, n = str(d.get("d", "")), str(d.get("n", ""))
            col = LAV if d.get("hoy") else TXT if sel or i > i_hoy else C.con_alfa(TXT, .6)      # lo que ya pasó, tenue
            W.texto(cr, dl, x + (cw - W.medir(cr, dl, M.P_CHICO, 400)[0]) / 2, y + Sp(3.5), M.P_CHICO, C.C2 if sel else C.C3, 400, cw)
            W.texto(cr, n, x + (cw - W.medir(cr, n, Sp(12.5), 600)[0]) / 2, y + Sp(14), Sp(12.5), col, 600, cw)
            if int(d.get("pts") or 0) > 0:
                W.circulo(cr, x + cw / 2, y + hs - Sp(3.5), Sp(1.4), C.PUNTO)
    for i, d in enumerate(sem):
        if d.get("iso"):
            L.zona("dia:" + d["iso"], "btn", (x0 + i * (cw + gap), L.y, cw, hs), foco=False)
    L.bloque(hs, fn, Sp(6))


def _duracion(mins):
    try:
        m = int(mins)
    except (TypeError, ValueError):
        return ""
    if m <= 0:
        return ""
    return f"{m} min" if m < 60 else f"{m // 60} h {m % 60} min" if m % 60 else f"{m // 60} h"


def _minutos(s):
    """"10:54" -> 654; None si no es una hora."""
    h, _, m = str(s or "").strip().partition(":")
    return int(h) * 60 + int(m) if h.isdigit() and m.isdigit() else None


def _detalle_evento(e):
    """(estado a la derecha, en curso, lugar) de un evento. 'donde' trae a veces el estado ('ahora', 'en 25 min')."""
    donde = str(e.get("donde") or "")
    curso = bool(e.get("curso")) or donde == "ahora"
    falta = str(e.get("en") or (donde if donde.startswith("en ") and e.get("estado") == "prox" else ""))
    lugar = str(e["lugar"]) if "lugar" in e else ("" if curso or falta == donde else donde)
    if lugar.strip().lower() == str(e.get("titulo") or "").strip().lower():      # «Gimnasio · Gimnasio»: con una vez alcanza
        lugar = ""
    return ("Ahora" if curso else falta), curso, lugar


def _color_cal(e):
    c = str(e.get("color") or "")
    if len(c) == 7 and c[0] == "#":
        try:
            return C._c(c)
        except ValueError:
            pass
    return C.AZUL


def _es_pasado(e, ahora):
    if "estado" in e or not ahora:
        return e.get("estado") == "pas"
    fin = str(e.get("fin") or "")
    return str(e.get("hora", "")) < ahora and not (fin[:1].isdigit() and ahora < fin)


def ventana_hoy(evs, ahora, desde=None):
    """(primero visible, tope) del horario. Sin `desde` (rueda) arranca en el último que pasó: lo que viene queda a la vista."""
    tope = max(0, len(evs) - HOY_FILAS)
    if desde is None:
        pas = sum(1 for e in evs if _es_pasado(e, ahora))
        desde = max(0, pas - 1)
    try:
        desde = int(desde)
    except (TypeError, ValueError):
        desde = 0
    return min(max(0, desde), tope), tope


def _destacado(filas):
    """Índice de la fila que manda: la que está en curso o, si no hay, la próxima. None si ya pasó todo."""
    for i, f in enumerate(filas):
        if f.get("estado") != "ahora" and _detalle_evento(f)[1]:
            return i
    return next((i for i, f in enumerate(filas) if f.get("estado") == "prox"), None)


def _al_costado(cr, opciones, libre, w_titulo):
    """El detalle más completo que entra a la derecha del título. Si el título no deja lugar, solo uno bien corto."""
    for s in opciones:
        if s and w_titulo + Sp(10) + W.medir(cr, s, M.P_CHICO)[0] <= libre:
            return s
    corto = next((s for s in reversed(opciones) if s), "")
    return corto if corto and W.medir(cr, corto, M.P_CHICO)[0] <= libre * .2 else ""


def _vacio_hoy(L, datos):
    if str(datos.get("vacio") or "").startswith("Cargando"):
        L.estado("cal", "Cargando tu agenda…", "Un momento", gap=0)
        return
    hoy_ = not datos.get("semana") or any(d.get("sel", d.get("hoy")) and d.get("hoy") for d in datos.get("semana") or [])
    L.estado("cal", "Nada en la agenda" if hoy_ else "Nada agendado ese día", "Día libre", gap=0)


def _horario(L, datos):
    """El día elegido: línea de ahora, pasados más suaves pero legibles, el actual o el próximo en su fila alta y violeta, y
    «Entrar» si tiene link. Con más de HOY_FILAS eventos se ve una ventana de alto fijo y una barrita de posición."""
    cr, x, w = L.cr, L.xi, L.wi
    ahora = datos.get("ahora")
    todos = [e for e in (datos.get("eventos") or []) if isinstance(e, dict)]
    ini, tope = ventana_hoy(todos, ahora, datos.get("desde"))
    evs = todos[ini:ini + HOY_FILAS]
    L.extra.update(hoy_desde=ini, hoy_max=tope)
    if not evs:
        _vacio_hoy(L, datos)
        return
    filas = _estados(evs, ahora)
    if any(f.get("estado") != "ahora" and _detalle_evento(f)[1] for f in filas):      # hay algo en curso: su fila ya dice «Ahora»
        filas = [f for f in filas if f.get("estado") != "ahora"]
    dest = _destacado(filas) if ahora else None
    alto_de = lambda i: _AHORA_H if filas[i].get("estado") == "ahora" else _FILA_DEST if i == dest else _FILA_EV
    alto = sum(alto_de(i) for i in range(len(filas)))
    if tope and ahora:                              # al rodar, el panel no cambia de alto aunque la fila alta salga de la vista
        alto = max(alto, (HOY_FILAS - 1) * _FILA_EV + _FILA_DEST + _AHORA_H)
    xd = x + w - (Sp(8) if tope else 0)             # con barrita de posición, las filas le dejan su carril
    xb, xt = x + Sp(38), x + Sp(48)                 # columnas: hora, color del calendario, título
    hb_ = Sp(20)
    i_link = next((i for i, f in enumerate(filas) if ahora and f.get("link") and f.get("estado") == "prox"), None)
    boton = None                                    # «Entrar»: en el actual o, si ese no tiene link, en el que sigue
    if i_link is not None:
        bw = W.ancho_btn_chico(cr, "Entrar", px=M.P_CHICO)
        boton = (xd - bw, sum(alto_de(i) for i in range(i_link)) + (alto_de(i_link) - hb_) / 2, bw)
        L.zona("entrar", "btn", (boton[0], L.y + boton[1], bw, hb_), foco=False, link=filas[i_link]["link"])
    borde = lambda i: boton[0] - Sp(9) if i == i_link else xd       # hasta dónde llega el texto de cada fila
    ht, hc = W.medir(cr, "Ag", M.P_TXT, 500)[1], W.medir(cr, "Ag", M.P_CHICO)[1]

    def simple(cr, f, yy, xd):
        """Una fila: hora, color, título y, si entra, dónde y cuánto dura (o cuánto falta, si es el que sigue). Lo que ya pasó
        va más suave, pero siempre legible: el texto más tenue queda arriba de 4,5:1 sobre el negro."""
        a_hora, a_tit, a_det, a_col = (.62, .72, .58, .6) if f.get("estado") == "pas" else (.86, 1, .72, 1)
        y1 = yy + (_FILA_EV - ht) / 2
        hora, (falta, _, lugar) = str(f.get("hora") or ""), _detalle_evento(f)
        dur, sigue = _duracion(f.get("dur")), bool(falta) and f.get("estado") == "prox"
        if hora:
            _num(cr, hora, x, y1, M.P_TXT, C.con_alfa(TXT, a_hora), 500)
        else:
            W.texto(cr, "Día", x, y1, M.P_TXT, C.con_alfa(TXT, a_det), 500, Sp(32))
        W.rect_redondo(cr, xb, yy + Sp(6), 3, _FILA_EV - Sp(12), 1.5, C.con_alfa(_color_cal(f), a_col))
        titulo, libre = str(f.get("titulo") or ""), xd - xt
        opciones = [falta] if sigue else [" · ".join(p for p in (lugar, dur) if p), lugar, dur]
        der = _al_costado(cr, opciones, libre, W.medir(cr, titulo, M.P_TXT, 500)[0])
        wd = W.texto_der(cr, der, xd, yy + (_FILA_EV - hc) / 2, M.P_CHICO, LAV if sigue else C.con_alfa(TXT, a_det), 500 if sigue else 400) + Sp(10) if der else 0
        W.texto(cr, titulo, xt, y1, M.P_TXT, C.con_alfa(TXT, a_tit), 500, libre - wd)

    def alta(cr, f, yy, der):
        """El evento que manda: en curso o el próximo."""
        W.rect_redondo(cr, x - SANGRIA, yy + 1, xd - x + 2 * SANGRIA, _FILA_DEST - 2, W.R_SEL, C.con_alfa(LAV, .11))
        hora, fin = str(f.get("hora") or ""), str(f.get("fin") or "")
        estado, curso, lugar = _detalle_evento(f)
        queda = (_minutos(fin) or 0) - (_minutos(ahora) or 0) if curso and fin else 0
        sub = " · ".join(p for p in (lugar, "quedan " + _duracion(queda) if queda > 0 else _duracion(f.get("dur"))) if p)
        y1 = yy + (_FILA_DEST - ht - (hc + 1 if sub or fin else 0)) / 2
        _num(cr, hora or "Día", x, y1, M.P_TXT, LAV, 600)
        if fin:
            _num(cr, fin, x, y1 + ht + 1, M.P_CHICO, C.C2, 400)
        W.rect_redondo(cr, xb, yy + Sp(8), 3, _FILA_DEST - Sp(16), 1.5, _color_cal(f))
        if estado:
            ew = W.medir(cr, estado, M.P_CHICO, 600)[0]
            yc = yy + (_FILA_DEST - hc) / 2
            if curso:                               # «Ahora» es un estado: va en su píldora
                W.rect_redondo(cr, der - ew - Sp(12), yc - 2, ew + Sp(12), hc + 4, hc, C.LAV_SUAVE)
                der -= Sp(6)
            W.texto(cr, estado, der - ew, yc, M.P_CHICO, LAV, 600, ew + 4)
            der -= ew + Sp(6 if curso else 0) + Sp(10)
        W.texto(cr, str(f.get("titulo") or ""), xt, y1, M.P_TXT, TXT, 600, max(Sp(40), der - xt))
        if sub:
            W.texto(cr, sub, xt, y1 + ht + 1, M.P_CHICO, C.C2, 400, max(Sp(40), der - xt))

    def fn(cr, m, ui, y):
        yy = y
        for i, f in enumerate(filas):
            if f.get("estado") == "ahora":
                cy = yy + _AHORA_H / 2
                W.circulo(cr, xb + 1.5, cy, Sp(2.4), LAV)
                cr.set_source_rgba(*C.con_alfa(LAV, .5))
                cr.rectangle(xb + Sp(2.4), math.floor(cy), xd - xb - Sp(2.4), 1)
                cr.fill()
            elif i == dest:
                alta(cr, f, yy, borde(i))
            else:
                simple(cr, f, yy, borde(i))
            yy += alto_de(i)
        if boton:
            W.btn_chico(cr, boton[0], y + boton[1], hb_, "Entrar", None, True, ui.get("hover") == "entrar", px=M.P_CHICO)
        if tope:                                    # barrita de posición: cuánto del día se ve y dónde
            hb = max(Sp(18), alto * HOY_FILAS / len(todos))
            W.rect_redondo(cr, x + w - 3, y, 3, alto, 1.5, C.con_alfa(TXT, .08))
            W.rect_redondo(cr, x + w - 3, y + (alto - hb) * (ini / tope), 3, hb, 1.5, C.con_alfa(TXT, .35))
    L.bloque(alto, fn, 0)


def agenda(datos, cr=None):
    L = base.Layout("agenda", M.PW_P, cr, compacto=True)
    titulo = str(datos.get("titulo") or "Tu día")
    if datos.get("mes"):                            # «Sábado 26 de diciembre»
        titulo = f"{titulo} de {datos['mes']}"
    n = len([e for e in (datos.get("eventos") or []) if isinstance(e, dict)])
    _cabecera_p(L, titulo, "Sin eventos" if not n else "1 evento" if n == 1 else f"{n} eventos")
    sem = list(datos.get("semana") or [])[:7]
    if sem:
        _semana(L, sem)
    _horario(L, datos)
    L.y += Sp(6)
    _pestanas(L, datos)
    return L.fin()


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


# ------------------------------------------------------------------ charla, clima, recordatorios, notas, música, capacidades
def _con_tira(L, datos, activa):
    """Pie de pestañas (cfg.tira): `activa` es la pestaña resaltada ('' = ninguna)."""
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


CHAT_TURNOS = 2                                     # solo los últimos 2 mensajes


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


# ---- Charla: una tira chica que se usa mucho rato y no tapa la pantalla (440 px, hasta 2 renglones). A la izquierda la
# voz hecha onda, al lado el último mensaje y la × para apagar. Con el mouse encima se abre a 621 px y se lee entera.
CHARLA_W, CHARLA_LIN, CHARLA_ABIERTA_W = Si(312), 2, M.PW_P
CHARLA_PX, CHARLA_PAD, CHARLA_X = Si(13.5), Si(10), Si(42)       # letra 19, aire 14, y el texto empieza a 59 px
ONDA_X, ONDA_H, ONDA_W, ONDA_PASO = Si(13), Si(14), 3, 6         # 18; barras de hasta 20 px, 3 de ancho cada 6
_X_D = Si(20)                                                    # la ×: 28 px


def _onda(cr, x, cy, t, nivel, habla, piensa):
    """La voz en cinco barras: respira en silencio, sigue al micrófono cuando hablás, late cuando habla Lexa y una ola la
    recorre mientras piensa. `habla` y `piensa` van de 0 a 1, así pasa de una a otra sin saltos."""
    sube = max(0.0, nivel - PISO_NIVEL) / (1 - PISO_NIVEL)
    fuerza = max(habla, piensa, min(1.0, sube * 1.6))
    r = Si(24)                                                      # corta: no llega a la esquina redonda del panel
    cxo = x + 2 * ONDA_PASO + ONDA_W / 2
    g = cairo.RadialGradient(cxo, cy, 0, cxo, cy, r)                # apenas una luz detrás: el panel sigue siendo negro
    g.add_color_stop_rgba(0, *LAV[:3], .05 + .08 * fuerza)
    g.add_color_stop_rgba(1, *LAV[:3], 0)
    cr.save()
    cr.set_source(g)
    cr.rectangle(cxo - r, cy - r, 2 * r, 2 * r)
    cr.fill()
    cr.restore()
    for i, f in enumerate((.55, .85, 1.0, .85, .55)):
        oye = .14 + f * (.17 + .12 * math.sin(t * 1.9 - i * .55) + .75 * sube * (.65 + .35 * math.sin(t * 9 + i * 1.9)))
        lexa = .22 + f * .74 * abs(math.sin(t * (4.1 + .9 * i) + i * 1.3 + .6))
        ola = .18 + .66 * math.exp(-((i - ((t * 5) % 7 - 1)) / .95) ** 2)
        h = (oye * (1 - habla) + lexa * habla) * (1 - piensa) + ola * piensa
        hh = max(ONDA_W, ONDA_H * min(1.0, h))
        W.rect_redondo(cr, x + i * ONDA_PASO, cy - hh / 2, ONDA_W, hh, ONDA_W / 2, C.con_alfa(LAV, .6 + .4 * fuerza))


def _texto_con_luz(cr, s, x, y, px, ancho, t):
    """Texto tenue con una luz que lo recorre (mientras piensa). Quieto sin animación."""
    if anim.quieto():
        W.texto(cr, s, x, y, px, C.con_alfa(TXT, .72), 500, ancho)
        return
    w = W.medir(cr, s, px, 500)[0]
    cr.push_group()
    W.texto(cr, s, x, y, px, TXT, 500, ancho)
    cr.pop_group_to_source()
    c = x - w * .5 + (t % 1.7) / 1.7 * w * 2
    g = cairo.LinearGradient(c - w * .45, 0, c + w * .45, 0)
    for p, a in ((0, .42), (.5, 1), (1, .42)):
        g.add_color_stop_rgba(p, 0, 0, 0, a)
    cr.mask(g)


def _boton_apagar(L, x, y):
    """La × que apaga la charla: su zona y su dibujo (y relativo al bloque)."""
    d = _X_D
    L.zona("apagar_charla", "btn", (x - Si(5), L.y + y - Si(5), d + Si(10), d + Si(10)), foco=False)    # igual que F12 o "chau Lexa"

    def fn(cr, ui, yb):
        k = anim.nivel(("charla", "x"), ui.get("hover") == "apagar_charla")
        W.circulo(cr, x + d / 2, yb + y + d / 2, d / 2, C.con_alfa(TXT, .07 + .09 * k))
        i = Si(11)
        iconos.dibujar(cr, "x", x + (d - i) / 2, yb + y + (d - i) / 2, i, C.con_alfa(TXT, .62 + .38 * k), 1.9)
    return fn


def _voz_de(ui, datos, pensando, hablando_):
    """(t, nivel, habla, piensa) para la onda, con los cambios de estado fundidos."""
    return (ui.get("t", 0.0), nivel_vivo(ui, datos), anim.nivel(("charla", "habla"), hablando_, .2, .35),
            anim.nivel(("charla", "piensa"), pensando, .2, .25))


def _palabra(datos, ui):
    """Cuántas palabras lleva dichas Lexa (None: no se sabe, va todo a la vista)."""
    p_ = datos.get("palabra")
    if p_ is None and datos.get("ts"):
        p_ = max(0.0, (ui.get("ahora", time.time()) - float(datos["ts"]) - 0.3) * PALABRAS_POR_SEG)
    return p_


def _charla_abierta(t, datos, cr=None):
    """La respuesta completa, toda en color pleno y con aire para leer. Si es larguísima el panel se ensancha."""
    px, pad = CHARLA_PX, Si(13)
    for w in (CHARLA_ABIERTA_W, M.PW):
        L = base.Layout("charla", w, cr)
        xb = L.w - Si(10) - _X_D
        ancho = xb - Si(12) - CHARLA_X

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
    chica = CHARLA_LIN * _paso(L.cr, px, 500) + 2 * CHARLA_PAD            # nunca más baja que la tira: si no, el mouse queda afuera al abrirse
    h = max(_X_D, alto, math.ceil(chica - 2 * pad))
    L.y = pad
    apagar = _boton_apagar(L, xb, 0)
    total = len(t.split())

    def fn(cr, m, ui, y):
        p_ = _palabra(datos, ui)
        yt = y + max(0, (h - alto) / 2)
        _onda(cr, ONDA_X, yt + _paso(cr, px, 400) / 2, *_voz_de(ui, datos, bool(datos.get("pensando")), p_ is not None and p_ < total))
        lo = lay(cr)
        if lo is None:
            W.texto(cr, t, CHARLA_X, y, px, TXT, 400, ancho, False, 6)
        else:
            lo.set_height(-n)
            lo.set_ellipsize(TX.Pango.EllipsizeMode.END)
            cr.save()
            cr.set_source_rgba(*TXT)
            cr.move_to(CHARLA_X, yt)
            TX.PangoCairo.show_layout(cr, lo)
            cr.restore()
            cr.new_path()
        apagar(cr, ui, y)
    L.bloque(h, fn, 0)
    L.y += pad
    L._pie = True
    return L.fin()


def charla(datos, cr=None):
    """Modo charla: la onda, un solo mensaje (el último, en 1 o 2 renglones que van subiendo mientras se habla) y una × para
    apagar. Sin pestañas; el estado también lo dice la barra, arriba. Con el mouse encima (`abierta`) se ve la última
    respuesta de Lexa completa."""
    if datos.get("abierta") and respuesta_de(datos):
        return _charla_abierta(respuesta_de(datos), datos, cr)
    L = base.Layout("charla", CHARLA_W, cr)
    cr = L.cr
    turnos = turnos_de(datos)
    quien, t = turnos[-1] if turnos else ("", "")
    pensando = bool(datos.get("pensando"))
    px = CHARLA_PX
    xb = L.w - Si(10) - _X_D
    ancho = xb - Si(8) - CHARLA_X
    lh = _paso(cr, px, 500)
    lo = TX.layout(cr, t, px, 500, False, False, ancho) if TX.HAY_PANGO and t and not pensando else None
    n = max(1, min(CHARLA_LIN, lo.get_line_count())) if lo is not None else 1
    h = max(Si(22), n * lh)
    L.y = CHARLA_PAD
    apagar = _boton_apagar(L, xb, (h - _X_D) / 2)
    total = len(t.split())

    def fn(cr, m, ui, y):
        p_ = None if quien == "vos" else _palabra(datos, ui)
        habla = bool(t) and not pensando and quien != "vos" and p_ is not None and p_ < total
        _onda(cr, ONDA_X, y + h / 2, *_voz_de(ui, datos, pensando, habla))
        k = anim.cambio(("charla", "turno"), ("piensa" if pensando else quien, len(turnos)), .24)      # cada turno entra, no salta
        yt = y + (h - n * lh) / 2 + Si(3) * (1 - k)
        if k < 1:
            cr.push_group()
        if pensando:
            _texto_con_luz(cr, "Pensando", CHARLA_X, yt, px, ancho, ui.get("t", 0.0))
        elif not t:
            W.texto(cr, "Te escucho", CHARLA_X, yt, px, C.con_alfa(TXT, .66), 500, ancho)
        else:                                        # lo tuyo, siempre lo último que dijiste; lo de Lexa, palabra por palabra
            subtitulos(cr, CHARLA_X, yt, t, total if quien == "vos" else p_, px, ancho, n, lh, 500)
        if k < 1:
            cr.pop_group_to_source()
            cr.paint_with_alpha(k)
        apagar(cr, ui, y)
    L.bloque(h, fn, 0)
    L.y += CHARLA_PAD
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
    """Íconos (viewBox 14x14) con cairo."""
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
        from . import caratula as _car
        _car.pintar(cr, L.xi, y, tapa, Si(8), datos.get("tapa_img") or "", datos.get("fuente") or "")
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


def _no_molestar(L, x, y, w, h):
    """El interruptor de la pestaña Más: rótulo y llave, todo se toca. Deja su zona y devuelve su dibujo."""
    sw, sh = Sp(24), Sp(14)                         # 39×23
    L.zona("nomolestar", "btn", (x - SANGRIA, y, w + 2 * SANGRIA, h), foco=False)

    def fn(cr, ui, yy):
        on = no_molestar_puesto()
        W.hover_suave(cr, x - SANGRIA, yy, w + 2 * SANGRIA, h, W.R_SEL, ui.get("hover") == "nomolestar")
        W.texto(cr, "No molestar", x, yy + (h - W.medir(cr, "Ag", M.P_CHICO, 500)[1]) / 2, M.P_CHICO, TXT if on else C.C2, 500, w - sw)
        k = anim.nivel("nomolestar", on, .2, .2)
        sx, sy = x + w - sw, yy + (h - sh) / 2
        W.rect_redondo(cr, sx, sy, sw, sh, sh / 2, C.con_alfa(TXT, .18))
        W.rect_redondo(cr, sx, sy, sw, sh, sh / 2, C.con_alfa(LAV, .9 * k))
        W.circulo(cr, sx + sh / 2 + (sw - sh) * k, sy + sh / 2, sh / 2 - 2, C._c("#FFFFFF") if k < .5 else C.INV)
    return fn


def capacidades(datos, cr=None):
    """Pestaña Más: lo que Lexa sabe hacer, en tres columnas y del mismo alto que Hoy y Correo. Se toca solo lo que abre algo;
    «No molestar» va arriba a la derecha."""
    L = base.Layout("capacidades", M.PW_P, cr, compacto=True)
    cr, y0 = L.cr, L.y
    grupos = [(str(g.get("nombre", "")), list(g.get("items") or [])) for g in list(datos.get("grupos") or [])[:4]]
    while len(grupos) > 3:                                          # el último grupo es corto: comparte columna con el anterior
        (a, ia), (_, ib) = grupos[-2:]
        grupos[-2:] = [(a, ia + ib)]
    gx, n = Sp(12), max(1, len(grupos))
    cw = (L.wi - gx * (n - 1)) / n
    ht, hc = W.medir(cr, "Ag", M.P_TXT, 600)[1], W.medir(cr, "Ag", M.P_CHICO)[1]
    wn = W.medir(cr, "No molestar", M.P_CHICO, 500)[0] + Sp(7) + Sp(24)
    noche, h1 = _no_molestar(L, L.xi + L.wi - wn, y0 - Sp(2), wn, Sp(20)), W.medir(cr, "Ag", M.P_TIT, 600)[1]
    titulo, resumen = str(datos.get("titulo") or "Qué puedo hacer"), str(datos.get("resumen") or "")

    def cabeza(cr, m, ui, y):
        W.texto(cr, titulo, L.xi, y, M.P_TIT, TXT, 600, L.wi)
        wt = W.medir(cr, titulo, M.P_TIT, 600)[0] + Sp(8)
        dy = W.linea_base(cr, M.P_TIT, 600) - W.linea_base(cr, M.P_CHICO)
        W.texto(cr, resumen, L.xi + wt, y + dy, M.P_CHICO, C.C2, 400, L.wi - wt - wn - Sp(10))
        noche(cr, ui, y - Sp(2))
    L.bloque(h1, cabeza, Sp(8))
    yl, filas = L.y, max([1] + [len(its) for _, its in grupos])
    h3 = hc + Sp(3)
    hb = (M.P_TARJETA - (yl - y0) - h3) / max(4, filas)             # las filas llenan justo el alto de la tarjeta
    y1 = (hb - ht - hc) / 2
    for c, (_, its) in enumerate(grupos):
        for k, it in enumerate(its):
            if it.get("abre"):
                L.zona("ir:" + str(it.get("id")), "btn", (L.xi + c * (cw + gx) - SANGRIA, yl + h3 + k * hb, cw + 2 * SANGRIA - Sp(2), hb), foco=False, menu=it["abre"])

    def fn(cr, m, ui, y):
        for c, (nombre, its) in enumerate(grupos):
            x = L.xi + c * (cw + gx)
            W.texto(cr, nombre, x, y, M.P_CHICO, LAV, 600, cw)
            for k, it in enumerate(its):
                yy, tit = y + h3 + k * hb, str(it.get("titulo", ""))
                if it.get("abre"):
                    kh = anim.nivel(("ir", it.get("id")), ui.get("hover") == "ir:" + str(it.get("id")))
                    W.rect_redondo(cr, x - SANGRIA, yy, cw + 2 * SANGRIA - Sp(2), hb, W.R_SEL, C.con_alfa(C.HOVER, C.HOVER[3] * kh))
                    s = Sp(8)                                       # la flecha, pegada al nombre: esto se toca
                    iconos.dibujar(cr, "chev", x + W.medir(cr, tit, M.P_TXT, 600)[0] + Sp(3) + 2 * kh, yy + y1 + (ht - s) / 2 + .5, s, C.con_alfa(TXT, .5 + .45 * kh), 2)
                W.texto(cr, tit, x, yy + y1, M.P_TXT, TXT, 600, cw - Sp(12))
                W.texto(cr, str(it.get("ejemplo", "")), x, yy + y1 + ht, M.P_CHICO, C.C2, 400, cw)
    L.bloque(y0 + M.P_TARJETA - yl, fn, Sp(7))
    _con_tira(L, datos, "mas")
    return L.fin()


# ------------------------------------------------------------------ resumen, ruta, buscar, clase, juego, correo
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


# ---- mapa de la ruta (SVG con cairo)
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
    """Mapa 536x216 (calles, parque, agua, ruta lavanda, Casa y Biblioteca) dentro de (x0, y0, w, w*216/536)."""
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


# Los juegos (Memoria, Trivia, Cálculo) se dibujan en escenas_juego.py; acá solo se reexportan.
from .escenas_juego import JUEGO_H, JUEGO_SUB, juego, juego_reiniciar  # noqa: E402,F401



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
        _car.pintar(cr, L.xi, y + (hf - MINI_LADO) / 2, MINI_LADO, MINI_R, mini, glifo="pantalla")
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
def ejemplo_hoy(base_):
    """Hoy con todo puesto (mes, clima, fin y lugar, correo y música de mentira) para los renders de prueba."""
    extra = {"08:30": ("09:15", "casa", 45), "10:00": ("11:15", "Aula 214", 75), "11:30": ("12:30", "Biblioteca", 60),
             "13:30": ("15:00", "Aula 108", 90), "16:00": ("17:00", "En línea", 60), "19:30": ("20:30", "Gimnasio", 60)}
    evs = []
    for e in base_.get("eventos") or []:
        fin, lugar, dur = extra.get(e.get("hora"), ("", "", 0))
        d = dict(e, fin=fin, lugar=lugar, dur=dur)
        if d.get("estado") == "prox":
            d.update(en="en 36 min", link="https://meet.google.com/ejemplo")
        evs.append(d)
    mails = [{"de": "Universidad Ejemplo", "asunto": "Tu entrega de Cálculo vence el lunes", "hora": "9:41", "email": "avisos@ejemplo.com",
              "id": "18f0a1b2c3d4e5f6", "no_leido": True, "importante": True},
             {"de": "Banco Ejemplo", "asunto": "Resumen mensual disponible", "hora": "8:05", "email": "info@ejemplo.com",
              "id": "18f0a1b2c3d4e5f7", "no_leido": True},
             {"de": "Ana Pérez", "asunto": "Fotos del sábado", "hora": "ayer", "email": "ana@ejemplo.com", "id": "18f0a1b2c3d4e5f8"},
             {"de": "Biblioteca", "asunto": "Tu reserva de la sala 3 quedó confirmada", "hora": "ayer", "email": "sala@ejemplo.com", "id": "18f0a1b2c3d4e5f9"}]
    musica = {"presente": True, "sonando": True, "titulo": "Nuvole bianche", "artista": "Ludovico Einaudi", "tapa": "",
              "dur": 357.0, "pos": 84.0, "t0": None}
    return dict(base_, eventos=evs, mes="marzo", mails=mails, musica=musica,
                clima={"temp": 66, "cond": "Mayormente despejado", "max": 74, "min": 51, "lluvia": 10})


def escena_voz(nombre, charla="on", ahora=None):
    """(decisión, escena | None) de una escena con los datos de ejemplo de fixtures/voz.json, como si la hubieran forzado."""
    from . import vozlexa
    m = vozlexa.muestras()
    ahora = m["ahora_ts"] if ahora is None else ahora
    if nombre.startswith("mirar:"):          # variantes de ejemplo: mirar:pensando | mirar:texto | mirar:compra
        d = dict(m.get("mirar_" + nombre[6:], {}))
        d["mini"] = os.path.join(os.path.dirname(os.path.abspath(__file__)), d.get("mini", ""))
        dec = vozlexa.decidir({"estado": "oido", "modo": "charla"}, "on", None, ("mirar", d), ahora)
    elif nombre == "agenda":
        dec = vozlexa.decidir({"estado": "oido", "modo": "charla"}, charla, None, (nombre, ejemplo_hoy(m.get(nombre, {}))), ahora)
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
