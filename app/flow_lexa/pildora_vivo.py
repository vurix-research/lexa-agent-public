"""Panel de la píldora (se abre al tocarla): lo último que se dijo, Preguntar y Marcar.

Se arma dentro de pildora.mostrar(). La lógica (qué texto, qué se manda, qué se guarda) vive en
vivo.py y marcas.py y tiene tests; acá solo van los widgets GTK. Nada de esto sale de la compu salvo
el texto que pide Preguntar (ver vivo.preguntar).
"""
import threading

from flow_lexa import marcas, vivo
from flow_lexa import textos as tx

TICK_TEXTO = 10         # el texto en vivo se refresca cada 10 ticks (1 s)
AVISO_MARCA_MS = 2000


class PanelVivo:
    def __init__(self, Gtk, GLib, carpeta, px, cursor_fn=None, ajustes_on=True, privacidad_vista=False):
        self.Gtk, self.GLib = Gtk, GLib
        self.carpeta = carpeta
        self.ajustes_on = bool(ajustes_on)
        self.privacidad_vista = bool(privacidad_vista)
        self._n = 0
        self._ocupado = False
        self.root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(10))
        self.root.add_css_class("panel-grab")
        self.root.set_size_request(px(280), -1)

        def etiqueta(texto, clase):
            lab = Gtk.Label(label=texto)
            lab.set_wrap(True)
            lab.set_xalign(0)
            lab.set_max_width_chars(36)
            lab.add_css_class(clase)
            self.root.append(lab)
            return lab

        self.lab_vivo = etiqueta(tx.VIVO_ESPERANDO if self.ajustes_on else tx.VIVO_APAGADO, "texto-grab")
        self.lab_resp = etiqueta("", "resp-grab")
        self.lab_resp.set_selectable(True)
        self.lab_resp.set_visible(False)

        self.entrada = Gtk.Entry()
        self.entrada.add_css_class("preg-grab")
        self.entrada.set_placeholder_text(tx.VIVO_PREG_PH)
        self.entrada.set_icon_from_icon_name(Gtk.EntryIconPosition.SECONDARY, "go-next-symbolic")
        self.entrada.set_icon_tooltip_text(Gtk.EntryIconPosition.SECONDARY, tx.VIVO_PREGUNTAR)
        self.entrada.connect("activate", lambda *_a: self.preguntar(self.entrada.get_text(), None))
        self.entrada.connect("icon-press", lambda *_a: self.preguntar(self.entrada.get_text(), None))
        self.entrada.set_visible(self.ajustes_on)
        self.root.append(self.entrada)

        def boton(texto, fn):
            b = Gtk.Button(label=texto)
            b.add_css_class("accion-grab")
            b.connect("clicked", lambda *_a: fn())
            if cursor_fn:
                cursor_fn(b)
            fila.append(b)
            return b

        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(6))
        self._botones_preg = []
        if self.ajustes_on:   # sin texto en vivo no hay nada que preguntar
            self._botones_preg = [
                boton(tx.VIVO_QUE_DIJO, lambda: self.preguntar("", vivo.PRESET_RECAP)),
                boton(tx.VIVO_QUE_CONTESTO, lambda: self.preguntar("", vivo.PRESET_CONTESTO))]
        self.btn_marcar = boton(tx.PILDORA_MARCAR, self.marcar)
        self.root.append(fila)

        self.lab_priv = etiqueta(tx.VIVO_PRIVACIDAD, "nota-grab")
        self.lab_priv.set_visible(self.ajustes_on and not self.privacidad_vista)

    # -- texto (llamado desde el tick de la píldora, solo con el panel abierto) --

    def tick(self):
        self._n += 1
        if self._n % TICK_TEXTO == 0:
            self.actualizar_texto()

    def actualizar_texto(self):
        if not self.ajustes_on or self.carpeta is None:
            return
        trozos = vivo.ultimas(vivo.leer(self.carpeta), 3)
        if not trozos:
            self.lab_vivo.set_text(tx.VIVO_ESPERANDO)
            return
        self.lab_vivo.set_text("\n".join(f"{s['quien']}: {s['texto']}" for s in trozos))

    # -- Marcar --

    def marcar(self):
        ok, marca = marcas.marcar_en_curso()
        texto = tx.PILDORA_MARCADA.format(marca=marca) if ok else tx.PILDORA_SIN_SESION
        self.btn_marcar.set_label(texto)
        self.GLib.timeout_add(AVISO_MARCA_MS, self._restaurar_marcar)

    def _restaurar_marcar(self):
        self.btn_marcar.set_label(tx.PILDORA_MARCAR)
        return False

    # -- Preguntar --

    def preguntar(self, texto, preset):
        if self._ocupado or self.carpeta is None:
            return
        if not self.ajustes_on:
            self._mostrar_resp(tx.VIVO_APAGADO)
            return
        self._ocupado = True
        for b in self._botones_preg:
            b.set_sensitive(False)
        self.lab_resp.set_text(tx.VIVO_PENSANDO)
        self.lab_resp.set_visible(True)
        if not self.privacidad_vista:
            self.privacidad_vista = True
            self.lab_priv.set_visible(True)
            try:
                vivo.marcar_privacidad_vista()
            except Exception:
                pass
        carpeta = self.carpeta
        segs = vivo.leer(carpeta)
        from flow_lexa.marcas import segundos_desde_inicio
        ahora = segundos_desde_inicio(carpeta)
        ahora = 0.0 if ahora is None else ahora

        def trabajo():
            try:
                r = vivo.preguntar(texto, segs, ahora, preset=preset)
            except Exception:
                r = {"ok": False, "respuesta": "", "aviso": tx.PREG_ERR_RED}
            self.GLib.idle_add(self._terminar, r)

        threading.Thread(target=trabajo, daemon=True).start()

    def _terminar(self, r):
        self._ocupado = False
        for b in self._botones_preg:
            b.set_sensitive(True)
        self._mostrar_resp(r["respuesta"] if r.get("ok") else r.get("aviso") or tx.PREG_ERR_RED)
        return False

    def _mostrar_resp(self, texto):
        self.lab_resp.set_text(texto)
        self.lab_resp.set_visible(True)
