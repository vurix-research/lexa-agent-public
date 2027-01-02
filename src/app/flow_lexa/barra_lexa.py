"""Barra de Lexa: franja arriba del contenido en todas las páginas.

Lógica sin GTK (testeable, con funciones inyectables) arriba; el widget abajo
importa GTK recién al armarse. Ventana solo la monta (`crear_barra`).

Oído = voz-escucha (el oído de la burbuja que obedece "Lexa, <orden>").
"""
import os
import subprocess
import tempfile
import threading
import time
import unicodedata
from pathlib import Path

from flow_lexa import lexa
from flow_lexa import textos as tx

MAX_CHARLA = 10          # idas y vueltas que se acumulan en el panel
T_ORDEN = 25             # s esperando a `voz --texto`
T_CHARLA = 40            # s esperando a voz-charla
CIERRE_ORDEN_S = 20      # el panel de una orden se cierra solo
ESPERA_RESPUESTA_S = 20  # el clima o una búsqueda contestan unos segundos después
ESPERA_CAMBIO_S = 10     # voz-ir-a anota qué cambió hasta ~7 s después de la orden
REFRESCO_S = 1.2         # estado() lee archivos y pids: no más seguido


# ───────────── lógica sin GTK ─────────────

def _run_dir():
    return os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache/voz/run")


def oido_vivo(run=None):
    """¿Hay un voz-escucha vivo? ($XDG_RUNTIME_DIR/voz/escucha.pid)."""
    try:
        with open(os.path.join(run or _run_dir(), "voz", "escucha.pid"), encoding="utf-8") as f:
            os.kill(int(f.read().strip()), 0)
        return True
    except (OSError, ValueError):
        return False


def args_oido(prender, burbuja_viva, oido_prendido):
    """Argumentos de voz-isla para llevar el oído a `prender`; None si ya está así.

    Burbuja cerrada + prender → [] (abre la burbuja con el oído prendido).
    Burbuja viva y oído apagado → ['--alternar']; oído prendido y apagar → ['--alternar'].
    """
    if prender:
        if oido_prendido:
            return None
        return ["--alternar"] if burbuja_viva else []
    return ["--alternar"] if oido_prendido else None


def _lanzar(cmd_args):
    subprocess.Popen(cmd_args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)


def poner_oido(prender, burbuja_viva, oido_prendido, buscar=None, lanzar=None):
    """Prende/apaga el oído. Devuelve (ok, aviso, args). No lanza nada si no hay ejecutable."""
    args = args_oido(prender, burbuja_viva, oido_prendido)
    if args is None:
        return True, "", None
    buscar = buscar or lexa._buscar_cmd
    cmd = buscar("voz-isla", "FLOW_LEXA_VOZ_ISLA")
    if cmd is None:
        return False, tx.BARRA_SIN_ISLA, args
    try:
        (lanzar or _lanzar)([str(cmd)] + args)
    except OSError:
        return False, tx.BARRA_NO_LANZO, args
    return True, "", args


def _norm(s):
    s = unicodedata.normalize("NFD", (s or "").lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return " ".join(s.split())


def _clave(o):
    return (o.get("fecha"), o.get("frase"), o.get("resultado_crudo"))


def buscar_respuesta(frase, previas, leer=None):
    """Orden más nueva (no presente en `previas`) cuya frase coincide; si ninguna coincide,
    la primera nueva. `previas` = set de _clave tomado antes de lanzar. None si no hay."""
    leer = leer or lexa.leer_ordenes
    try:
        filas = leer(n=10)
    except Exception:
        return None
    nuevas = [o for o in filas if _clave(o) not in previas]
    if not nuevas:
        return None
    f = _norm(frase)
    for o in nuevas:
        if _norm(o.get("frase")) == f:
            return o
    return nuevas[0]


def texto_de_orden(o):
    """Lo que Lexa entendió: «Entendí: Abrí YouTube · IA». Si no fue una orden, solo el resultado."""
    que = lexa.resultado_legible(o.get("frase"), o.get("resultado_crudo") or o.get("resultado"),
                                 o.get("tipo"), o.get("dato"))
    return tx.BARRA_ENTENDI.format(que=que) if o.get("tipo") in lexa._OK else que


def leer_respuesta(ruta):
    """Lo que Lexa contestó a la orden escrita (un renglón por frase, sin repetidos); "" si todavía nada."""
    try:
        return "\n".join(dict.fromkeys(l.strip() for l in Path(ruta).read_text(encoding="utf-8").splitlines() if l.strip()))
    except OSError:
        return ""


def ejecutar_orden(frase, voz=None, leer=None, popen=None, espera_log=1.5, paso=0.25, respuesta=None):
    """Orden escrita: `voz --texto <frase>` (mismo camino que F12). Bloquea: va en un hilo.
    `respuesta`: archivo donde la orden deja lo que contesta ("It's 7:53 PM."), en vez del cartel y la voz.

    Devuelve (ok, texto)."""
    cmd = voz if voz is not None else lexa.voz_cmd()
    if cmd is None:
        return False, tx.BARRA_SIN_VOZ
    leer = leer or lexa.leer_ordenes
    try:
        previas = {_clave(o) for o in leer(n=10)}
    except Exception:
        previas = set()
    try:
        extra = {"env": {**os.environ, "VOZ_RESPUESTA": str(respuesta)}} if respuesta else {}
        proc = (popen or subprocess.Popen)([str(cmd), "--texto", frase], stdin=subprocess.DEVNULL, **extra,
                                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                           start_new_session=True)
    except OSError:
        return False, tx.BARRA_SIN_VOZ
    rc = None
    try:
        rc = proc.wait(timeout=T_ORDEN)
    except subprocess.TimeoutExpired:
        pass
    except Exception:
        pass
    t0 = time.monotonic()
    while True:
        o = buscar_respuesta(frase, previas, leer)
        if o is not None:
            return True, texto_de_orden(o)
        if time.monotonic() - t0 >= espera_log:
            break
        time.sleep(paso)
    if rc == 0:
        return True, tx.BARRA_HECHO
    return False, tx.BARRA_NO_ENTENDI


def _sin_charla(hay_ia=None):
    """Por qué no hubo charla: sin una IA conectada lo dice, con dónde se conecta."""
    try:
        if hay_ia is None:
            from flow_lexa import claves
            hay_ia = claves.tiene_ia
        if not hay_ia():
            return tx.BARRA_SIN_IA
    except Exception:
        pass
    return tx.BARRA_NO_CHARLA


def charla_escrita(texto, buscar=None, run=None, timeout=T_CHARLA, hay_ia=None):
    """Charla escrita: corre voz-charla con el texto, sin hablar en voz alta.

    Devuelve (estado, respuesta) con estado 'ok' | 'tope' | 'error'."""
    cmd = (buscar or lexa._buscar_cmd)("voz-charla", "FLOW_LEXA_VOZ_CHARLA")
    if cmd is None:
        return "error", _sin_charla(hay_ia)
    env = dict(os.environ)
    env["VOZ_MODO_CLASE"] = "/dev/null"
    try:
        r = (run or subprocess.run)([str(cmd), texto], stdin=subprocess.DEVNULL,
                                    capture_output=True, text=True, timeout=timeout, env=env)
    except (OSError, subprocess.SubprocessError):
        return "error", _sin_charla(hay_ia)
    salida = (r.stdout or "").strip()
    if r.returncode == 3:
        return "tope", salida or tx.BARRA_TOPE
    if r.returncode != 0 or not salida:
        return "error", _sin_charla(hay_ia)
    return "ok", salida


def apilar_charla(items, pregunta, respuesta, maximo=MAX_CHARLA):
    """Suma una ida y vuelta y recorta a las últimas `maximo`."""
    items = list(items) + [(pregunta, respuesta)]
    return items[-maximo:]


# ───────────── widget ─────────────

class BarraLexa:
    """Controles de Lexa para el recuadro de la página Lexa: `.cuerpo` (campo + micrófono + Charlar y debajo
    el panel de respuesta). `.controles` quedó vacío y escondido: el interruptor del Oído está en Ajustes."""

    def __init__(self, ventana):
        import gi
        gi.require_version("Gtk", "4.0")
        from gi.repository import GLib, Gtk
        from flow_lexa.css import px
        self._Gtk, self._GLib = Gtk, GLib
        self.v = ventana
        self._pensando = False
        self._ultimo = 0.0
        self._items = []
        self._modo = None          # "orden" | "charla"
        self._gen = 0              # invalida cierres automáticos viejos
        self._encima = False
        self._cambio = None        # t0 de lo que se puede deshacer desde el panel

        # Va dentro del recuadro de la página Lexa (montar()): el logo y el estado ya están ahí.
        self.controles = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(12))
        self.controles.set_halign(Gtk.Align.END)
        self.controles.set_valign(Gtk.Align.CENTER)
        self.controles.set_hexpand(True)
        self.campo = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(10))
        self.campo.add_css_class("campo-lexa")
        self.campo.set_hexpand(True)
        self.cuerpo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)   # sin spacing: cerrado, el panel corría el campo 4 px
        self.cuerpo.set_hexpand(True)
        self.cuerpo.append(self.campo)
        self.widget = self.cuerpo
        w = self.controles

        # Una sola forma de hablarle: el campo, con el micrófono (F12) al lado, y «Charlar». El interruptor
        # «Te escucha» vive en Ajustes > Lexa: acá eran cuatro controles juntos.
        self.controles.set_visible(False)
        self._entry = Gtk.Entry()
        self._entry.set_hexpand(True)
        self._entry.set_valign(Gtk.Align.CENTER)
        self._entry.add_css_class("barra-campo")
        self._entry.set_placeholder_text(tx.BARRA_CAMPO_PH)
        self._entry.set_tooltip_text(tx.BARRA_CAMPO_TIP)
        self._entry.connect("activate", self._al_enter)
        self.campo.append(self._entry)

        b_h = Gtk.Button()
        b_h.set_child(Gtk.Image.new_from_icon_name("audio-input-microphone-symbolic"))
        for c in ("boton-principal", "boton-acceso"):
            b_h.add_css_class(c)
        b_h.set_valign(Gtk.Align.CENTER)
        b_h.set_tooltip_text(tx.BARRA_HABLAR_TIP)
        try:
            b_h.update_property([Gtk.AccessibleProperty.LABEL], [tx.HABLAR])
        except Exception:
            pass
        self._marcar(b_h, ventana._al_hablar_lexa)
        b_h.connect("clicked", lambda *_: ventana._al_hablar_lexa())
        self._b_hablar = b_h
        self.campo.append(b_h)

        self._b_charla = Gtk.Button(label=tx.CHARLAR)
        self._b_charla.add_css_class("boton-vidrio")   # un solo botón destacado: Hablar
        self._b_charla.set_valign(Gtk.Align.CENTER)
        self._b_charla.set_tooltip_text(tx.BARRA_CHARLAR_TIP)
        self._marcar(self._b_charla, self._al_charlar)
        self._b_charla.connect("clicked", lambda *_: self._al_charlar())
        self.campo.append(self._b_charla)

        self._armar_panel(px)
        self.cuerpo.append(self.panel)

    def montar(self):
        """(controles, cuerpo) libres para colgar en la página Lexa recién armada."""
        for w in (self.controles, self.cuerpo):
            padre = w.get_parent()
            if padre is not None:
                padre.remove(w)
        return self.controles, self.cuerpo

    # -- ayudas --
    @staticmethod
    def _marcar(btn, al_clic):
        btn._flow_accion = True
        btn._flow_al_clic = al_clic
        try:
            btn.set_cursor_from_name("pointer")
        except Exception:
            pass

    def _armar_panel(self, px):
        Gtk = self._Gtk
        rev = Gtk.Revealer()
        rev.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        rev.set_transition_duration(200)
        rev.set_halign(Gtk.Align.FILL)
        rev.set_reveal_child(False)
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(8))
        caja.add_css_class("panel-lexa")
        caja.set_margin_top(px(8))
        barra = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(6))
        barra.set_halign(Gtk.Align.END)
        b_cop = Gtk.Button(label=tx.BTN_COPIAR)
        b_cop.add_css_class("boton-vidrio")
        b_cop.set_tooltip_text(tx.BARRA_COPIAR_TIP)
        self._marcar(b_cop, self._copiar)
        b_cop.connect("clicked", lambda *_: self._copiar())
        b_x = Gtk.Button(label="×")
        b_x.add_css_class("boton-vidrio")
        b_x.set_tooltip_text(tx.BTN_CERRAR)
        self._marcar(b_x, self.cerrar_panel)
        b_x.connect("clicked", lambda *_: self.cerrar_panel())
        self._b_deshacer = Gtk.Button(label=tx.BTN_DESHACER)
        self._b_deshacer.add_css_class("boton-vidrio")
        self._b_deshacer.set_tooltip_text(tx.BARRA_DESHACER_TIP)
        self._b_deshacer.set_visible(False)
        self._marcar(self._b_deshacer, self._deshacer)
        self._b_deshacer.connect("clicked", lambda *_: self._deshacer())
        barra.append(self._b_deshacer)
        barra.append(b_cop)
        barra.append(b_x)
        self._hilo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(10))
        self._scroll = Gtk.ScrolledWindow()
        self._scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self._scroll.set_propagate_natural_height(True)
        self._scroll.set_child(self._hilo)
        caja.append(self._scroll)
        caja.append(barra)
        mov = Gtk.EventControllerMotion()
        mov.connect("enter", lambda *_: setattr(self, "_encima", True))
        mov.connect("leave", lambda *_: setattr(self, "_encima", False))
        caja.add_controller(mov)
        rev.set_child(caja)
        self.panel = rev

    # -- oído --
    # -- enviar --
    def enfocar_campo(self):
        self._entry.grab_focus()

    def escribir(self, frase):
        """Deja una frase de ejemplo lista en el campo; se manda recién con Enter."""
        self._entry.set_text(frase)
        self._entry.grab_focus()
        self._entry.set_position(-1)

    def mandar(self, frase):
        """Un ejemplo tocado: se escribe y se manda, sin esperar el Enter."""
        if self._pensando:
            return
        self._entry.set_text(frase)
        self._al_enter()

    def _bloquear(self, si):
        self._pensando = si
        self._entry.set_sensitive(not si)
        self._b_charla.set_sensitive(not si)
        self._b_charla.set_label(tx.BARRA_PENSANDO if si else self._rotulo_charla())

    def _rotulo_charla(self):
        return tx.TERMINAR if lexa.modo_charla_corriendo() else tx.CHARLAR

    def _al_enter(self, *_a):
        frase = self._entry.get_text().strip()
        if not frase or self._pensando:
            return
        self._entry.set_text("")
        self._modo = "orden"
        self._items = [(frase, tx.BARRA_PENSANDO)]
        self._bloquear(True)
        self._pintar()
        inicio = time.time()

        def trabajo():
            fd, respuesta = tempfile.mkstemp(prefix="lexa-respuesta-")      # 0600: solo la lee esta persona
            os.close(fd)
            try:
                ok, texto = ejecutar_orden(frase, respuesta=respuesta)
            except Exception:
                ok, texto = False, tx.BARRA_NO_ENTENDI
            self._GLib.idle_add(self._fin_orden, frase, texto, inicio if ok else None, respuesta)
        threading.Thread(target=trabajo, daemon=True).start()

    def _fin_orden(self, frase, texto, inicio=None, respuesta=None):
        self._items = [(frase, respuesta and leer_respuesta(respuesta) or texto)]
        self._bloquear(False)
        self._pintar()
        self._gen += 1
        if respuesta:
            self._esperar_respuesta(self._gen, frase, respuesta, time.monotonic() + ESPERA_RESPUESTA_S)
        self._programar_cierre(self._gen)
        if inicio is not None:
            self._esperar_cambio(self._gen, inicio, time.monotonic() + ESPERA_CAMBIO_S)
        return False

    def _esperar_respuesta(self, gen, frase, respuesta, hasta):
        """El clima o una búsqueda contestan después de que la orden terminó: reemplaza a «Entendí: …» cuando llega."""
        def mirar():
            if gen == self._gen and self._modo == "orden" and self._items and self._items[-1][0] == frase:
                texto = leer_respuesta(respuesta)
                if texto and texto != self._items[-1][1]:
                    self._items = [(frase, texto)]
                    self._pintar()
                    self._programar_cierre(gen)
                if time.monotonic() < hasta:
                    return True
            try:
                os.unlink(respuesta)
            except OSError:
                pass
            return False
        self._GLib.timeout_add(400, mirar)

    def _esperar_cambio(self, gen, inicio, hasta):
        """Muestra «Deshacer» cuando queda anotado qué cambió esta orden. Si no cambió nada, no aparece."""
        def mirar():
            if gen != self._gen or not self.panel_abierto():
                return False
            t0 = lexa.cambio_deshacible()
            if t0 is not None and t0 >= inicio:
                self._cambio = t0
                self._b_deshacer.set_visible(True)
                return False
            return time.monotonic() < hasta
        if mirar():
            self._GLib.timeout_add(400, mirar)

    def _deshacer(self):
        t0, self._cambio = self._cambio, None
        self._b_deshacer.set_visible(False)
        if t0 is None:
            return

        def trabajo():
            ok = lexa.deshacer_orden(t0)

            def fin():
                if self._modo == "orden" and self._items:
                    self._items[-1] = (self._items[-1][0], tx.BARRA_DESHECHO if ok else tx.NO_DESHACER)
                    self._pintar()
                return False
            self._GLib.idle_add(fin)
        threading.Thread(target=trabajo, daemon=True).start()

    def _al_charlar(self):
        if self._pensando:
            return
        texto = self._entry.get_text().strip()
        if not texto:
            if lexa.modo_charla_corriendo():
                lexa.parar_modo_charla()
            else:
                self.v._al_modo_charla()
            self._GLib.timeout_add(600, lambda: (self.refrescar(True), False)[1])
            return
        self._entry.set_text("")
        if self._modo != "charla":
            self._items = []
        self._modo = "charla"
        self._gen += 1  # una charla no se cierra sola
        self._items = apilar_charla(self._items, texto, tx.BARRA_PENSANDO)
        self._bloquear(True)
        self._pintar()

        def trabajo():
            try:
                estado, resp = charla_escrita(texto)
            except Exception:
                estado, resp = "error", tx.BARRA_NO_CHARLA
            self._GLib.idle_add(self._fin_charla, resp)
        threading.Thread(target=trabajo, daemon=True).start()

    def _fin_charla(self, resp):
        if self._items:
            self._items[-1] = (self._items[-1][0], resp)
        self._bloquear(False)
        self._pintar()
        return False

    # -- panel --
    def _pintar(self):
        Gtk = self._Gtk
        self._cambio = None
        self._b_deshacer.set_visible(False)     # vuelve a aparecer solo si esta orden cambió algo
        hijo = self._hilo.get_first_child()
        while hijo is not None:
            sig = hijo.get_next_sibling()
            self._hilo.remove(hijo)
            hijo = sig
        for preg, resp in self._items:
            q = Gtk.Label(label=preg)
            q.add_css_class("meta")
            q.set_xalign(0)
            q.set_wrap(True)
            q.set_selectable(True)
            r = Gtk.Label(label=resp)
            r.add_css_class("cuerpo")
            r.set_xalign(0)
            r.set_wrap(True)
            r.set_selectable(True)
            self._hilo.append(q)
            self._hilo.append(r)
        alto = self.v.get_height() if hasattr(self.v, "get_height") else 0
        tope = int(alto * 0.4) if alto > 0 else 320
        # La página le da a cada cosa solo su alto mínimo: sin esto el panel quedaba bajo y cortaba la pregunta.
        quiere = self._hilo.measure(Gtk.Orientation.VERTICAL, self._scroll.get_width() or -1)[1]
        self._scroll.set_min_content_height(-1)
        self._scroll.set_max_content_height(tope)
        self._scroll.set_min_content_height(min(quiere, tope))
        self.panel.set_transition_duration(200 if self.v._debe_animar() else 0)
        self.panel.set_reveal_child(True)
        adj = self._scroll.get_vadjustment()
        self._GLib.idle_add(lambda: (adj.set_value(adj.get_upper()), False)[1])

    def panel_abierto(self):
        return bool(self.panel.get_reveal_child())

    def cerrar_panel(self):
        self._gen += 1
        self.panel.set_transition_duration(200 if self.v._debe_animar() else 0)
        self.panel.set_reveal_child(False)

    def _programar_cierre(self, gen, seg=CIERRE_ORDEN_S):
        def cierre():
            if gen != self._gen or not self.panel_abierto():
                return False
            if self._encima:  # el mouse está encima: no se le va el texto de abajo del puntero
                self._programar_cierre(gen, 5)
                return False
            self.cerrar_panel()
            return False
        self._GLib.timeout_add_seconds(seg, cierre)

    def _copiar(self):
        texto = "\n\n".join(f"{p}\n{r}" for p, r in self._items)
        try:
            self.widget.get_clipboard().set(texto)
            self.v.aviso(tx.COPIADO, check=True)
        except Exception:
            self.v.aviso(tx.NO_PUDE_COPIAR)

    # -- refresco --
    def refrescar(self, forzar=False):
        """Barato: estado() lee archivos y pids, así que a lo sumo cada REFRESCO_S."""
        if not self.v.get_visible():
            return
        ahora = time.monotonic()
        if not forzar and ahora - self._ultimo < REFRESCO_S:
            return
        self._ultimo = ahora
        est = lexa.estado()
        if not self._pensando:
            rot = tx.TERMINAR if est.get("charla") else tx.CHARLAR
            if self._b_charla.get_label() != rot:
                self._b_charla.set_label(rot)


def _burbuja_viva():
    from flow_lexa.ventana import _burbuja_abierta
    return _burbuja_abierta()


def crear_barra(ventana):
    return BarraLexa(ventana)
