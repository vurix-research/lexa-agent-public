"""Ventana principal: sidebar + secciones (Inicio, Lexa, Agenda, Grabaciones, …)."""
import copy
import datetime
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Graphene, Gsk, Gtk, Pango

from flow_lexa import (
    borrar_datos,
    agenda,
    actualizar,
    ajustes,
    arranque,
    atajos,
    buscar,
    cal_parse,
    cerebro,
    claves,
    clipboard,
    diario,
    diccionario,
    dictado,
    estadisticas,
    arreglar,
    instalar,
    estado_sistema,
    exportar,
    gasto,
    gcal,
    grabador,
    hablantes,
    historial,
    hoy,
    memoria,
    oido,
    palabras,
    lexa,
    llamadas,
    modo_audio,
    motion,
    nav,
    papelera,
    periodos,
    paths,
    preguntas,
    recordatorios,
    resumen,
    store,
    tareas,
)
from flow_lexa import acomodo, barra_lexa, errores, grab_estados, perf, presupuesto, tecla_lexa, teclas
from flow_lexa import reproductor
from flow_lexa import textos as tx

LIMITE_TRANS_ABIERTA = 8   # con más intervenciones, la transcripción arranca plegada
from flow_lexa.css import CONTENIDO_MAX, MARGEN_LATERAL, SEPARACION_PAGINA, px
from flow_lexa import dibujo as _dib
from flow_lexa.dibujo import (
    anillo_progreso, barra_apilada, barra_pedido, linea_tendencia, onda_escucha, check_exito, mapa_calor, minigrafico, tira_horas, esfera, esfera_viva, grafico_7dias, grafico_barras,
)
from flow_lexa.interruptor import Interruptor, conectar_fila
from flow_lexa import teclado
from flow_lexa.motion import (
    BARRA_MS,
    CHECK_MS,
    CONTEO_MS,
    INDICADOR_MS,
    PAGINA_MS,
    TOAST_HOLD_MS,
    TOAST_IN_MS,
    TOAST_OUT_MS,
    transicion_stack,
)
from flow_lexa.util import (
    cuando_relativo,
    error_humano,
    fecha_larga,
    formatear_bytes,
    marca_tiempo,
    formatear_duracion,
    formatear_fecha,
    formatear_hora,
    formatear_usd,
    grupo_dia,
    markdown_a_pango,
    miles,
    saludo,
    tiempo_ahorrado,
    truncar,
)

BUSCA_MS = 180
VENTANA_MIN_W, VENTANA_MIN_H = 640, 480
_RE_HORA = re.compile(r"^\d{1,2}[:.]\d{2}$")
_RE_FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}")


PAGINAS_NAV = tx.NAV
PAGINAS_PIE = tx.NAV_PIE
PAGINAS = (tuple((c, t) for c, t, _i in PAGINAS_NAV + PAGINAS_PIE)
           + (("notas", tx.TITULO_PAGINA["notas"]),))       # sin fila en el menú: se llega por Ctrl+K
BUSCAR_DESDE = 6                # desde cuántas grabaciones aparece el buscador
GRAB_ANCHO_LADOS = 1240         # resumen a la izquierda y lo que se dijo a la derecha
GRAB_ANGOSTO = 770              # con menos ancho que esto se ve un lado por vez
GRAB_ANCHO = 860                # ancho cómodo para leer: lista y reunión van en una columna al medio
GRAB_PAGINAS = ("grabaciones", "notas")      # la misma pantalla: llamadas, y notas de voz


perf.instalar()  # no-op sin FLOW_LEXA_PERF=1



_STATS_CACHE = {"clave": None, "st": None, "ultimos": None}


def _firma_archivo(ruta):
    try:
        e = os.stat(ruta)
        return (str(ruta), e.st_mtime_ns, e.st_size)
    except OSError:
        return (str(ruta), None, None)


def _stats_inicio_cacheado():
    """estadisticas.calcular() + últimos dictados, cacheados por (ruta, mtime,
    tamaño) de los archivos de origen y el día, para no releerlos enteros en
    cada recarga de la página de inicio (hilo de GTK)."""
    try:
        clave = (
            _firma_archivo(paths.estadisticas_path()),
            _firma_archivo(paths.historial_path()),
            paths.hoy().isoformat(),
        )
    except Exception:
        return estadisticas.calcular(), historial.leer(n=3)
    if _STATS_CACHE["clave"] == clave:
        return copy.deepcopy(_STATS_CACHE["st"]), copy.deepcopy(_STATS_CACHE["ultimos"])
    st = estadisticas.calcular()
    ultimos = historial.leer(n=3)
    _STATS_CACHE.update(clave=clave, st=copy.deepcopy(st), ultimos=copy.deepcopy(ultimos))
    return st, ultimos


class TextoWrap(Gtk.Widget):
    """Texto que se ajusta al ancho asignado (Gtk.Label no envuelve: pide
    el ancho sin cortar y pinta una sola línea). HEIGHT_FOR_WIDTH, min 0.
    lineas=N recorta con '…'. Sin hexpand: empuja el ancho y no baja de renglón."""

    __gtype_name__ = "FlowLexaTextoWrap"

    def __init__(self, texto="", max_lineas=None, **kwargs):
        super().__init__(**kwargs)
        self._texto = texto or ""
        self._max_lineas = int(max_lineas) if max_lineas else None
        self._hits = []
        self._hit_activo = None
        self.set_halign(Gtk.Align.FILL)
        # min 0: no empuja la ventana. hexpand: toma el ancho de la tarjeta.
        self.set_hexpand(True)
        try:
            self.set_overflow(Gtk.Overflow.HIDDEN)
        except AttributeError:
            pass

    def do_get_request_mode(self):
        return Gtk.SizeRequestMode.HEIGHT_FOR_WIDTH

    def set_texto(self, texto):
        self._texto = texto or ""
        self.queue_resize()

    def set_hits(self, hits, activo=None):
        self._hits = list(hits or [])
        self._hit_activo = activo
        self.queue_draw()

    def ancho_natural(self):
        """Lo que mide en una sola línea (el ancho mínimo que informa a GTK es 0 a propósito)."""
        return self._layout(0).get_pixel_size()[0]

    def y_de(self, indice):
        """(y, alto) en píxeles del renglón donde cae esa letra, dentro del widget."""
        w = int(self.get_width() or 0)
        if w <= 0:
            return 0, 0
        i = max(0, min(int(indice), len(self._texto)))
        pos = self._layout(w).index_to_pos(len(self._texto[:i].encode("utf-8")))
        return pos.y / Pango.SCALE, pos.height / Pango.SCALE

    def _layout(self, width):
        layout = self.create_pango_layout(self._texto)
        layout.set_wrap(Pango.WrapMode.WORD_CHAR)
        if width and width > 0:
            layout.set_width(int(width) * Pango.SCALE)
        else:
            layout.set_width(-1)
        if self._max_lineas:
            layout.set_ellipsize(Pango.EllipsizeMode.END)
            layout.set_height(-self._max_lineas)
        if self._hits:
            attrs = Pango.AttrList()
            def _b(i):
                i = max(0, min(int(i), len(self._texto)))
                return len(self._texto[:i].encode("utf-8"))
            for n, par in enumerate(self._hits):
                a, z = par[0], par[1]
                if n == self._hit_activo:
                    r, g, b = 255, 193, 74
                else:
                    r, g, b = 255, 224, 138
                attr = Pango.attr_background_new(r * 257, g * 257, b * 257)
                attr.start_index = _b(a)
                attr.end_index = _b(z)
                attrs.insert(attr)
                fg = Pango.attr_foreground_new(0x1d1d, 0x1d1d, 0x1f1f)
                fg.start_index = attr.start_index
                fg.end_index = attr.end_index
                attrs.insert(fg)
            layout.set_attributes(attrs)
        return layout

    def do_measure(self, orientation, for_size):
        if orientation == Gtk.Orientation.HORIZONTAL:
            return 0, 0, -1, -1
        # Con ancho 0 hay que contestar lo que ocupa bien angosto: si dijera «una línea», GTK 4.14 supone que en todos
        # los anchos hasta el medido también es una, y corta el resto.
        width = max(1, for_size) if for_size >= 0 else 0
        _ink, log = self._layout(width).get_pixel_extents()
        h = max(1, int(log.height))
        return h, h, -1, -1

    def do_snapshot(self, snapshot):
        w = max(0, int(self.get_width()))
        h = max(0, int(self.get_height()))
        if w <= 0 or h <= 0:
            return
        layout = self._layout(w)
        try:
            color = self.get_color()
        except AttributeError:
            color = Gdk.RGBA()
            color.parse("#1d1d1f")
        snapshot.push_clip(Graphene.Rect().init(0, 0, w, h))
        snapshot.append_layout(layout, color)
        snapshot.pop()


class Desplazable(Gtk.ScrolledWindow):
    """Página que se desplaza: lo que sube se desvanece antes del borde de la ventana, en vez de quedar cortado
    contra él. Es una máscara y no un color encima, así funciona igual sobre un fondo transparente."""
    __gtype_name__ = "LexaDesplazable"
    FRANJA = px(34)

    def do_snapshot(self, snapshot):
        pintar = Gtk.ScrolledWindow.do_snapshot
        w, h, f = self.get_width(), self.get_height(), self.FRANJA
        subido = min(1.0, max(0.0, self.get_vadjustment().get_value() / f))
        if subido <= 0 or h <= f or not hasattr(snapshot, "push_mask"):
            pintar(self, snapshot)
            return

        def zona(y, alto):
            return Graphene.Rect().init(0, y, w, alto)

        def tapa(offset, alfa):
            c = Gsk.ColorStop()
            c.offset, c.color = offset, Gdk.RGBA(0, 0, 0, alfa)
            return c
        arriba = zona(0, f)
        snapshot.push_mask(Gsk.MaskMode.ALPHA)
        snapshot.append_linear_gradient(arriba, Graphene.Point().init(0, 0), Graphene.Point().init(0, f),
                                        [tapa(0.0, 1.0 - subido), tapa(1.0, 1.0)])
        snapshot.pop()
        snapshot.push_clip(arriba)
        pintar(self, snapshot)
        snapshot.pop()
        snapshot.pop()
        snapshot.push_clip(zona(f, h - f))
        pintar(self, snapshot)
        snapshot.pop()


def _lab(texto, clase, wrap=False, chars=None, lineas=None):
    if wrap:
        lab = TextoWrap(texto or "", max_lineas=lineas)
        lab.add_css_class(clase)
        return lab
    lab = Gtk.Label(label=texto or "")
    lab.add_css_class(clase)
    lab.set_xalign(0)
    return lab


def _lab_corta(texto, clase, chars=24):
    """Etiqueta de una línea que corta con … en vez de ensanchar la fila."""
    lab = Gtk.Label(label=texto or "")
    lab.add_css_class(clase)
    lab.set_xalign(0)
    lab.set_ellipsize(Pango.EllipsizeMode.END)
    lab.set_max_width_chars(chars)
    return lab


HIST_FILAS = 50  # filas de Dictado antes de "Ver más"
GUARDADO_MS = 1400        # cuánto se ve «Guardado»
GUARDADO_ESPERA_MS = 220  # margen para que salga primero el aviso propio del cambio, si lo hay


def _flujo(hijos, max_cols, sep=18, homogeneo=True):
    """Columnas que bajan de renglón cuando no entran (ventana angosta)."""
    fb = Gtk.FlowBox()
    fb.set_selection_mode(Gtk.SelectionMode.NONE)
    fb.set_homogeneous(homogeneo)
    fb.set_min_children_per_line(1)
    fb.set_max_children_per_line(max_cols)
    fb.set_column_spacing(sep)
    fb.set_row_spacing(sep)
    fb.set_hexpand(True)
    fb.set_focusable(False)
    for h in hijos:
        h.set_valign(Gtk.Align.FILL)
        fb.append(h)
    return fb


MIN_PORCENTAJE = 10     # órdenes; con menos se muestra «3 de 3»


def _de_a_dos(tarjetas, sep):
    """Cuatro tarjetas en una fila; si no entran, dos y dos (nunca tres y una sola abajo)."""
    pares = []
    for i in range(0, len(tarjetas), 2):
        par = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=sep)
        par.set_homogeneous(True)
        par.set_hexpand(True)
        for t in tarjetas[i:i + 2]:
            par.append(t)
        pares.append(par)
    return _flujo(pares, 2, sep)


def _boton(texto, clases, al_clic, accion=True):
    """Crea un botón con handler. accion=False solo para stubs deliberados (deshabilitados)."""
    b = Gtk.Button(label=texto)
    for c in clases.split():
        b.add_css_class(c)
    b.set_halign(Gtk.Align.START)
    b.set_valign(Gtk.Align.CENTER)
    try:
        b.set_cursor_from_name("pointer")
    except Exception:
        pass
    b._flow_accion = bool(accion)
    b._flow_al_clic = al_clic
    b.connect("clicked", lambda *_: al_clic())
    return b


# Bloques parejos de Inicio y Lexa: mismo alto mínimo y mismas filas en todos.
FILAS_BLOQUE = 3
FILAS_INICIO = 4      # con 5, Inicio no entraba entero en una ventana de 1100 px de alto
ALTO_BLOQUE = 157
ALTO_INICIO = 246
SEPARACION_BLOQUES = 14
PRECARGA_ESPERA_MS = 1400       # desde que se ve la ventana hasta armar la primera página de fondo
PRECARGA_PAUSA_MS = 120         # entre una página y la siguiente
PRECARGA_VALE_S = 120           # después de esto, una página precargada se rearma al abrirla


def _centrar_vacio(bloque):
    """En un bloque de alto fijo, el «todavía no hay nada» va al medio y no arriba con un hueco debajo."""
    h = bloque.get_first_child()
    while h is not None:
        if h.has_css_class("vacio"):
            h.set_vexpand(True)
            h.set_valign(Gtk.Align.CENTER)
            h.set_halign(Gtk.Align.CENTER)
        h = h.get_next_sibling()


def _mismo_alto(raiz):
    """Une los «bloque-parejo» de una página para que todos pidan el alto del más grande."""
    grupo = Gtk.SizeGroup(mode=Gtk.SizeGroupMode.VERTICAL)

    def rec(w):
        while w is not None:
            if w.has_css_class("bloque-parejo"):
                grupo.add_widget(w)
                _centrar_vacio(w)
            else:
                rec(w.get_first_child())
            w = w.get_next_sibling()
    rec(raiz.get_first_child())
    return grupo


def _marcar_accion(btn, al_clic=None):
    """Marca un Gtk.Button creado a mano como cableado (para el test de botones)."""
    btn._flow_accion = True
    if al_clic is not None:
        btn._flow_al_clic = al_clic
    return btn


def _tarjeta(clase="tarjeta"):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    box.add_css_class(clase)
    box.set_hexpand(True)
    box.set_halign(Gtk.Align.FILL)
    box.set_size_request(0, -1)
    try:
        box.set_overflow(Gtk.Overflow.HIDDEN)
    except AttributeError:
        pass
    return box


def _sep():
    s = Gtk.Box()
    s.add_css_class("sep")
    return s


def _entry(placeholder, texto=""):
    e = Gtk.Entry()
    e.add_css_class("campo")
    e.set_placeholder_text(placeholder)
    if texto:
        e.set_text(texto)
    e.set_hexpand(True)
    e.set_size_request(-1, px(34))
    e.set_valign(Gtk.Align.CENTER)
    return e


def _caja_texto(view, alto=80):
    caja = Gtk.Box()
    caja.add_css_class("caja-campo")
    caja.set_hexpand(True)
    caja.set_vexpand(False)
    caja.set_valign(Gtk.Align.START)
    caja.set_size_request(-1, px(alto))
    try:
        caja.set_overflow(Gtk.Overflow.HIDDEN)
    except AttributeError:
        pass
    view.set_hexpand(True)
    view.set_vexpand(True)
    view.add_css_class("campo")
    scroll = Gtk.ScrolledWindow()
    scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    scroll.set_hexpand(True)
    scroll.set_vexpand(False)
    scroll.set_size_request(-1, px(alto) - px(16))
    scroll.set_child(view)
    caja.append(scroll)
    return caja


_ICONO_RESPALDO = {"lexa-grabaciones-symbolic": "audio-x-generic-symbolic"}


def _icono_nav(icono):
    """Ícono propio de Lexa: si la instalación no lo trae, el de siempre en vez de un hueco roto."""
    if icono in _ICONO_RESPALDO:
        try:
            if not Gtk.IconTheme.get_for_display(Gdk.Display.get_default()).has_icon(icono):
                return _ICONO_RESPALDO[icono]
        except Exception:
            pass
    return icono


def _fila_nav(clave, titulo, icono):
    row = Gtk.ListBoxRow()
    row.clave = clave
    try:
        row.set_cursor_from_name("pointer")
    except Exception:
        pass
    box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    box.add_css_class("fila-nav")
    img = Gtk.Image.new_from_icon_name(_icono_nav(icono))
    img.set_pixel_size(px(20))
    box.append(img)
    box.append(_lab(titulo, "nav"))
    row.set_child(box)
    return row


def _burbuja_abierta():
    """¿Está abierta la burbuja de Lexa en el escritorio?"""
    run = os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache/voz/run")
    try:
        with open(os.path.join(run, "voz", "esfera.pid"), encoding="utf-8") as f:
            os.kill(int(f.read().strip()), 0)
        return True
    except (OSError, ValueError):
        return False


def _monitor_tamano():
    """(ancho, alto) del primer monitor, o None si no se puede saber."""
    try:
        mons = Gdk.Display.get_default().get_monitors()
        g = mons.get_item(0).get_geometry() if mons.get_n_items() else None
        return (g.width, g.height) if g else None
    except Exception:
        return None


def entrar_en_pantalla(w, h, monitor, margen_w=160, margen_h=180):
    """Achica el tamaño pedido para que la ventana entera (con su sombra y el panel del escritorio) entre en el
    monitor. Sin esto, en X11 (Cinnamon, 1600x900) una de 800 de alto queda con el título y el aviso de
    actualización fuera de la pantalla, arriba."""
    if not monitor:
        return w, h
    mw, mh = monitor
    return max(VENTANA_MIN_W, min(w, mw - margen_w)), max(VENTANA_MIN_H, min(h, mh - margen_h))


def reabrir_isla_tras_actualizar(run_dir=None, lanzar=None):
    """La burbuja abierta sigue con el código viejo hasta reiniciar la compu: si está viva, se cierra y se abre de
    nuevo (ya con la versión nueva). Devuelve True si la reabrió."""
    import signal
    import subprocess
    d = os.path.join(run_dir or os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache/voz/run"), "voz")
    try:
        with open(os.path.join(d, "isla.pid"), encoding="utf-8") as f:
            pid = int(f.read().split()[0])
        os.kill(pid, 0)
    except (OSError, ValueError, IndexError):
        return False
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError:
        return False
    for _ in range(30):            # hasta 3 s a que suelte la pantalla
        try:
            os.kill(pid, 0)
        except OSError:
            break
        time.sleep(0.1)
    isla = os.path.expanduser("~/.local/bin/voz-isla")
    try:
        (lanzar or (lambda cmd: subprocess.Popen(cmd, start_new_session=True, stdin=subprocess.DEVNULL,
                                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)))([isla])
    except OSError:
        return False
    return True


# Escritorios de mosaico: la ventana se cierra y se mueve con atajos, los botones sobran.
_MOSAICO = ("hyprland", "sway", "i3", "niri", "river", "bspwm", "qtile", "dwm", "awesome", "xmonad")


def con_botones_de_ventana(env=None):
    """Cerrar, agrandar y minimizar con el mouse: en todos los escritorios menos los de mosaico.
    FLOW_LEXA_BOTONES_VENTANA=1 o 0 lo fuerza."""
    env = os.environ if env is None else env
    forzado = (env.get("FLOW_LEXA_BOTONES_VENTANA") or "").strip()
    if forzado in ("0", "1"):
        return forzado == "1"
    if env.get("HYPRLAND_INSTANCE_SIGNATURE") or env.get("SWAYSOCK") or env.get("NIRI_SOCKET"):
        return False
    crudo = (env.get("XDG_CURRENT_DESKTOP") or env.get("XDG_SESSION_DESKTOP") or "").lower()
    return not any(p in _MOSAICO for p in crudo.replace(";", ":").split(":"))


def disposicion_botones(sistema):
    """Los tres botones siempre, del lado que use el sistema (a la izquierda o a la derecha)."""
    izquierda = "close" in (sistema or "").partition(":")[0]
    return "close,minimize,maximize:" if izquierda else ":minimize,maximize,close"


def fondo_solido(env=None):
    """True donde el escritorio no desenfoca lo de atrás (todos menos Hyprland)."""
    return not (os.environ if env is None else env).get("HYPRLAND_INSTANCE_SIGNATURE")


class Ventana(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=tx.VENTANA)
        ancho_env = (os.environ.get("FLOW_LEXA_ANCHO") or "").strip()
        alto_env = (os.environ.get("FLOW_LEXA_ALTO") or "").strip()
        if ancho_env.isdigit():
            self.set_default_size(int(ancho_env), int(alto_env) if alto_env.isdigit() else 900)
        else:
            self.set_default_size(*self._tamano_guardado())
        self.add_css_class("flow-lexa")
        if fondo_solido():
            self.add_css_class("fondo-solido")
        try:
            self.set_overflow(Gtk.Overflow.HIDDEN)
        except AttributeError:
            pass
        self._tema_chips = []
        self._tema_sig = None
        self._aplicar_tema(ajustes.tema(), aviso=False, inicial=True)
        self._vigilar_fondo()
        self._pagina = "inicio"
        self._tareas_modo_sel = False
        self._tareas_elegidas = set()
        self._tareas_marcas = {}
        self._pestana = {}  # seccion → clave de pestaña
        self._stacks_pestana = {}  # seccion → Gtk.Stack interno
        self._hist_q = ""
        self._llamada_q = ""
        self._grab_dueno = None        # cuál de GRAB_PAGINAS está armada (comparten lista y detalle)
        self._llamada_sel = None
        # Escuchar la grabación: el reproductor vive en la ventana y sobrevive a que se rearme la página.
        self._esc = None
        self._esc_lid = None
        self._esc_info = None
        self._esc_tid = 0
        self._esc_w = {}
        self._esc_dock = None
        self._esc_act = None
        self._esc_seguir = False
        self._esc_pend = None
        self._esc_pend_tid = 0
        self._busca_bar = None
        self._trans_busca = None
        self._trans_partes = []
        self._det_sw = self._trans_sw = self._trans_doc = None
        self._grab_angosto = False
        self._visibles_override = None
        self._modo_lista = "grabaciones"
        self._mis_notas_tid = 0
        self._preg_abierta = None         # conversación con el cuadro de preguntar a la vista
        self._resumiendo = set()          # conversaciones que se están resumiendo ahora
        self._mis_notas_lid = None
        self._titulo_tid = 0
        self._mis_notas_buf = None
        self._arranque_paso = 0
        self._arranque_forzar = False
        self._grabando = False
        self._lab_grabar = None
        self._plantilla = ajustes.plantilla_default()
        self._hist_tid = 0
        self._llamada_tid = 0
        self._lid_proceso = None
        self._tick_firma = None
        self._tick_msg = ""
        self._cols_llamada = None
        self._undo_ids = []
        self._deshacer_tid = 0
        self._inicio_animado = False
        self._kpi_labs = []
        self._graf_semana = None
        self._anims = []
        self._ind_anim = None
        self._ind_listo = False
        self._ids_llamadas_vistos = set()
        self._ids_hist_vistos = set()
        self._pila_logica = motion.PilaAvisos()
        self._aviso_widgets = {}
        self._punto_grabar = None
        self._buscar_abierto = False
        self._buscar_tid = 0
        self._buscar_q = ""
        self._lab_estado_lexa = None
        self._punto_estado = None
        self._labs_estado_lexa = []
        self._lexa_filtro = "todas"
        self._graf_gasto = None
        self._graf_ordenes = None
        self._lexa_animado = False
        self._tareas_filtro = (os.environ.get("FLOW_LEXA_TAREAS_VISTA") or "hoy").strip().lower() or "hoy"
        if self._tareas_filtro in ("prox", "próximas"):
            self._tareas_filtro = "proximas"
        self._tareas_sel = None
        self._tareas_proyecto_id = None
        self._tareas_q = ""
        self._tareas_uids = []
        self._tareas_alta = None
        self._tareas_busca = None
        self._tareas_notas = None
        self._cal_vista = "semana"
        self._gasto_detalle_abierto = False
        self._lab_grab_tiempo = None
        self._barra_nivel = None
        self._acciones_libres = None
        self._franja_grabando = None
        self._btn_nota = None
        self._t0_grab = None
        self._atajo_captura = None
        self._cal_preview = None
        self._cal_orden = None
        self._agenda_tid = 0
        self._rec_tid = 0
        self._hist_sel = set()
        self._nota_abierto = False
        self._resumir_abierto = False
        self._diario_abierto = False
        self._estrecho = False
        self._lado_abierto = False

        tv = Adw.ToolbarView()
        try:
            tv.set_overflow(Gtk.Overflow.HIDDEN)
        except AttributeError:
            pass
        try:
            tv.set_extend_content_to_top_edge(True)
        except AttributeError:
            pass
        try:
            tv.set_extend_content_to_bottom_edge(True)
        except AttributeError:
            pass

        split = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        split.add_css_class("cuerpo-ventana")
        try:
            split.set_overflow(Gtk.Overflow.HIDDEN)
        except AttributeError:
            pass
        self._lado = self._armar_lado()
        split.append(self._lado)

        self._stack = Gtk.Stack()
        self._stack.set_hexpand(True)
        self._stack.set_vexpand(True)
        self._stack.set_hhomogeneous(False)
        self._stack.set_vhomogeneous(False)
        self._stack.set_transition_type(Gtk.StackTransitionType.NONE)
        self._stack.set_transition_duration(PAGINA_MS)
        try:
            self._stack.set_overflow(Gtk.Overflow.HIDDEN)
        except AttributeError:
            pass
        overlay = Gtk.Overlay()
        overlay.set_hexpand(True)
        overlay.set_vexpand(True)
        try:
            overlay.set_overflow(Gtk.Overflow.HIDDEN)
        except AttributeError:
            pass
        overlay.set_child(self._stack)
        overlay.add_overlay(self._armar_pila_avisos())
        # Controles de Lexa (Oído, Hablar, campo, Charlar): viven en la página Lexa.
        self._barra = barra_lexa.crear_barra(self)
        self._barra_inicio = barra_lexa.crear_barra(self)   # la misma barra, colgada en Inicio
        self._b_charla = self._barra._b_charla
        self._cuerpo_ov = overlay
        split.append(overlay)

        # Ventana angosta: la barra lateral se esconde y este botón la muestra/oculta.
        self._barra_estrecha = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._barra_estrecha.set_margin_start(px(10))
        self._barra_estrecha.set_margin_end(px(10))
        self._barra_estrecha.set_margin_top(px(6))
        self._barra_estrecha.set_margin_bottom(px(2))
        self._barra_estrecha.set_visible(False)
        self._btn_menu_lado = Gtk.Button.new_from_icon_name("open-menu-symbolic")
        self._btn_menu_lado.add_css_class("boton-ghost")
        self._btn_menu_lado.set_tooltip_text(tx.NAV_MENU)
        self._btn_menu_lado.update_property([Gtk.AccessibleProperty.LABEL], [tx.NAV_MENU])
        self._btn_menu_lado.connect("clicked", lambda *_a: self._alternar_lado())
        self._barra_estrecha.append(self._btn_menu_lado)
        cuerpo_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        cuerpo_col.set_hexpand(True)
        cuerpo_col.set_vexpand(True)
        cuerpo_col.append(self._barra_estrecha)
        cuerpo_col.append(split)
        split.set_vexpand(True)

        root_ov = Gtk.Overlay()
        root_ov.set_hexpand(True)
        root_ov.set_vexpand(True)
        try:
            root_ov.set_overflow(Gtk.Overflow.HIDDEN)
        except AttributeError:
            pass
        root_ov.set_child(cuerpo_col)
        root_ov.add_overlay(self._armar_buscar())
        root_ov.add_overlay(self._armar_nota())
        root_ov.add_overlay(self._armar_gasto())
        root_ov.add_overlay(self._armar_resumir())
        root_ov.add_overlay(self._armar_diario())
        root_ov.add_overlay(self._armar_arranque())
        self._root_ov = root_ov

        self._toasts = Adw.ToastOverlay()
        try:
            self._toasts.set_overflow(Gtk.Overflow.HIDDEN)
        except AttributeError:
            pass
        caja_banner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        caja_banner.set_hexpand(True)
        caja_banner.set_vexpand(True)
        if con_botones_de_ventana():
            caja_banner.append(self._armar_barra_ventana())
        caja_banner.append(self._armar_banner_actualizar())
        caja_banner.append(root_ov)
        self._toasts.set_child(caja_banner)
        tv.set_content(self._toasts)
        self.set_content(tv)

        self._armar_breakpoint_estrecho()
        self.connect("close-request", self._al_cerrar_ventana)
        self.connect("map", self._al_map_win)
        self.connect("unmap", self._al_unmap_win)
        teclas = Gtk.EventControllerKey()
        teclas.connect("key-pressed", self._al_tecla)
        self.add_controller(teclas)
        # Antes que los widgets: flechas entre barra y contenido.
        teclas_nav = Gtk.EventControllerKey()
        teclas_nav.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        teclas_nav.connect("key-pressed", self._al_tecla_nav)
        self.add_controller(teclas_nav)

        try:
            reproductor.limpiar_temporales()
        except Exception:
            pass
        try:
            grabador.recuperar_incompletas()
        except Exception:
            pass
        self._recargar()
        self._arranque_en_hilo()
        inicial = (os.environ.get("FLOW_LEXA_PAGINA") or "inicio").strip() or "inicio"
        self.mostrar(inicial)
        GLib.timeout_add(400, self._tick_grabacion)
        GLib.timeout_add_seconds(3600, self._tick_purga)
        GLib.timeout_add(200, self._al_abrir_agenda)
        GLib.timeout_add_seconds(1800, self._tick_agenda)
        GLib.timeout_add_seconds(20, self._tick_recordatorios)
        self._aplicar_reducir()
        if not paths.es_test():
            GLib.timeout_add(4000, lambda: self._buscar_actualizacion_auto() and False)
            GLib.timeout_add_seconds(24 * 3600, self._buscar_actualizacion_auto)
        if os.environ.get("FLOW_LEXA_MOSTRAR_DESHACER") == "1":
            self._mostrar_deshacer()
        if os.environ.get("FLOW_LEXA_MOSTRAR_AVISOS") == "1":
            self.aviso(tx.COPIADO, check=True)
            self._mostrar_deshacer()
        if os.environ.get("FLOW_LEXA_MOSTRAR_BUSCAR") == "1":
            q0 = os.environ.get("FLOW_LEXA_BUSCAR_Q") or "reunión"
            GLib.idle_add(lambda: self._abrir_buscar(q0) or False)
        if os.environ.get("FLOW_LEXA_MOSTRAR_NOTA") == "1":
            qn = os.environ.get("FLOW_LEXA_NOTA_TEXTO") or "idea para Plan Lexa"
            GLib.idle_add(lambda: self._abrir_nota(qn) or False)
        if os.environ.get("FLOW_LEXA_MOSTRAR_RESUMIR") == "1":
            GLib.idle_add(lambda: self._abrir_resumir(origen="hoy") or False)
        if os.environ.get("FLOW_LEXA_MOSTRAR_DIARIO") == "1":
            GLib.idle_add(lambda: self._abrir_diario() or False)
        if os.environ.get("FLOW_LEXA_ABRIR_MENU") == "1":
            GLib.timeout_add(700, self._abrir_menu_captura)
        forzar_arr = os.environ.get("FLOW_LEXA_ARRANQUE") == "1"
        if forzar_arr or (not paths.es_test() and arranque.debe_mostrar()):
            GLib.timeout_add(500, self._abrir_arranque)
        cap = (os.environ.get("FLOW_LEXA_CAPTURAR_DIR") or "").strip()
        cap_nom = (os.environ.get("FLOW_LEXA_CAPTURAR_NOMBRE") or "").strip()
        if cap and cap_nom:
            GLib.timeout_add(1100, lambda d=cap, n=cap_nom: self._capturar_uno(d, n) or False)
        elif cap:
            GLib.timeout_add(1200, lambda d=cap: self._capturar_ventana(d) or False)

    def _armar_barra_ventana(self):
        """Franja de arriba: arrastra la ventana y lleva cerrar, agrandar y minimizar."""
        orden = disposicion_botones(Gtk.Settings.get_default().get_property("gtk-decoration-layout"))
        caja = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        caja.add_css_class("barra-ventana")
        for lado in (Gtk.PackType.START, Gtk.PackType.END):
            c = Gtk.WindowControls(side=lado, decoration_layout=orden)
            if lado == Gtk.PackType.END:
                c.set_hexpand(True)
                c.set_halign(Gtk.Align.END)
            caja.append(c)
        self._controles_ventana = caja
        self._nombrar_botones_ventana()
        # GTK vuelve a crear los botones al agrandar o restaurar: hay que ponerles el nombre otra vez.
        self.connect("notify::maximized", lambda *_a: GLib.idle_add(self._nombrar_botones_ventana))
        self.connect("map", lambda *_a: GLib.idle_add(self._nombrar_botones_ventana))
        asa = Gtk.WindowHandle()
        asa.set_child(caja)
        return asa

    def _nombrar_botones_ventana(self):
        """Al pasar el mouse, cada botón dice qué hace."""
        nombres = {"close": tx.VENT_CERRAR, "minimize": tx.VENT_MINIMIZAR,
                   "maximize": tx.VENT_RESTAURAR if self.is_maximized() else tx.VENT_AGRANDAR}
        grupo = self._controles_ventana.get_first_child()
        while grupo is not None:
            b = grupo.get_first_child()
            while b is not None:
                for clase, nombre in nombres.items():
                    if b.has_css_class(clase):
                        b.set_tooltip_text(nombre)
                b = b.get_next_sibling()
            grupo = grupo.get_next_sibling()
        return False

    # ------------------------------------------------------------------ actualizaciones con un botón
    def _armar_banner_actualizar(self):
        b = Adw.Banner.new(tx.ACT_BANNER)
        b.set_button_label(tx.ACT_BOTON)
        b.set_revealed(False)
        b.add_css_class("banner-actualizar")
        b.connect("button-clicked", lambda *_a: self._abrir_actualizar())
        self._banner_act = b
        self._act_version = None
        self._act_ocupada = False
        self._act_manual_en_curso = False
        return b

    def _buscar_actualizacion_auto(self):
        """Al abrir (una vez, ver el lambda de 4 s) y cada 24 h. Devuelve True: el reloj de 24 h sigue."""
        if ajustes.avisar_actualizacion():
            self._buscar_actualizacion()
        return True

    def _buscar_actualizacion(self, manual=False):
        """Mira en un hilo aparte (nunca bloquea la ventana). manual=True: dice qué encontró."""
        def trabajo():
            nueva, estado = None, "sin_comprobar"
            try:
                if manual:
                    estado, _inst, nueva = actualizar.estado_para_doctor(True, 5)
                else:
                    nueva = actualizar.buscar_si_toca()
                    estado = "nueva" if nueva else "al_dia"
                if nueva and not manual:
                    actualizar.avisar_una_vez(nueva, tx.ACT_AVISO_TIT, tx.ACT_AVISO_CUERPO)
            except Exception:
                nueva, estado = None, "sin_comprobar"
            GLib.idle_add(self._tras_buscar_actualizacion, nueva, estado, manual)
        threading.Thread(target=trabajo, daemon=True).start()

    def _tras_buscar_actualizacion(self, nueva, estado, manual):
        self._act_version = nueva
        self._banner_act.set_revealed(bool(nueva))
        if manual:
            if nueva:
                self.aviso(tx.ACT_BANNER, check=True)
            elif estado == "desarrollo":
                self.aviso(tx.ACT_DESARROLLO)
            elif estado == "al_dia":
                self.aviso(tx.ACT_AL_DIA, check=True)
            else:
                self.aviso(tx.ACT_NO_COMPROBO)
        btn = getattr(self, "_btn_buscar_act", None)
        if btn is not None and (manual or not self._act_manual_en_curso):
            self._act_manual_en_curso = False
            btn.set_sensitive(True)
            btn.set_label(tx.ACT_BUSCAR)
        return False

    def _al_buscar_actualizacion(self, *_a):
        btn = getattr(self, "_btn_buscar_act", None)
        if btn is not None:
            btn.set_sensitive(False)
            btn.set_label(tx.ACT_BUSCANDO)
        self._act_manual_en_curso = True
        self._buscar_actualizacion(manual=True)

    def _al_avisar_actualizacion(self, sw, *_a):
        try:
            ajustes.guardar("avisar_actualizacion", "1" if sw.get_active() else "0")
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self._rearmar_luego("privacidad")
        if not sw.get_active():
            self._banner_act.set_revealed(False)

    def _abrir_actualizar(self):
        """Diálogo con barra de progreso: Bajando… Instalando… Listo."""
        if self._act_ocupada:
            return
        self._act_ocupada = True
        dlg = Adw.AlertDialog(heading=tx.ACT_TIT, body=tx.ACT_BAJANDO)
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        barra = Gtk.ProgressBar()
        barra.set_fraction(0.0)
        caja.append(barra)
        dlg.set_extra_child(caja)
        dlg.add_response("cerrar", tx.ACT_CERRAR)
        dlg.set_response_enabled("cerrar", False)
        dlg.set_close_response("cerrar")
        self._act_dlg = dlg
        textos = {"bajando": tx.ACT_BAJANDO, "instalando": tx.ACT_INSTALANDO, "listo": tx.ACT_LISTO}

        def pintar(frac, clave):
            barra.set_fraction(max(0.0, min(1.0, float(frac))))
            dlg.set_body(textos.get(clave, tx.ACT_INSTALANDO))
            return False

        def terminado(ok, msg):
            self._act_ocupada = False
            barra.set_fraction(1.0 if ok else barra.get_fraction())
            dlg.set_response_enabled("cerrar", True)
            if ok:
                self._act_version = None
                self._banner_act.set_revealed(False)
                dlg.set_heading(tx.ACT_OK_TIT)
                dlg.set_body(tx.ACT_OK_DET)
                dlg.add_response("reiniciar", tx.ACT_REINICIAR)
                dlg.set_response_appearance("reiniciar", Adw.ResponseAppearance.SUGGESTED)
                dlg.set_default_response("reiniciar")
            else:
                dlg.set_heading(tx.ACT_FALLO_TIT)
                dlg.set_body(msg or tx.ACT_NO_COMPROBO)
                dlg.add_response("reintentar", tx.ACT_REINTENTAR)
                dlg.set_response_appearance("reintentar", Adw.ResponseAppearance.SUGGESTED)
                dlg.set_default_response("reintentar")
            return False

        def al_responder(_d, resp):
            if resp == "reiniciar":
                self._reiniciar_lexa()
            elif resp == "reintentar":
                GLib.idle_add(self._abrir_actualizar)

        dlg.connect("response", al_responder)

        def trabajo():
            try:
                ok, msg = actualizar.actualizar(lambda f, c: GLib.idle_add(pintar, f, c))
            except Exception:
                ok, msg = False, actualizar.ERR_INSTALAR
            GLib.idle_add(terminado, ok, msg)
        threading.Thread(target=trabajo, daemon=True).start()
        dlg.present(self)

    def _reiniciar_lexa(self):
        """Arranca Lexa de nuevo con lo mismo con que arrancó (la versión nueva ya está en disco)."""
        reabrir_isla_tras_actualizar()
        try:
            os.execv(sys.executable, [sys.executable] + list(sys.argv))
        except OSError:
            self.aviso(tx.ACT_OK_DET)

    def _tamano_guardado(self):
        we = (os.environ.get("FLOW_LEXA_ANCHO") or "").strip()
        he = (os.environ.get("FLOW_LEXA_ALTO") or "").strip()
        if we.isdigit() and he.isdigit():
            return max(int(we), VENTANA_MIN_W), max(int(he), VENTANA_MIN_H)
        try:
            w = int(ajustes.leer("ventana_w") or 0)
            h = int(ajustes.leer("ventana_h") or 0)
        except (TypeError, ValueError):
            w = h = 0
        if not (w >= VENTANA_MIN_W and h >= VENTANA_MIN_H):
            w, h = 1200, 800
        return entrar_en_pantalla(w, h, _monitor_tamano())

    def _al_cerrar_ventana(self, *_a):
        self._esc_pausar()
        try:
            w, h = int(self.get_width()), int(self.get_height())
            if w >= VENTANA_MIN_W and h >= VENTANA_MIN_H:
                ajustes.guardar("ventana_w", str(w))
                ajustes.guardar("ventana_h", str(h))
        except Exception:
            pass
        return False

    # --- Navegación por teclado: barra lateral <-> contenido ---

    def _filas_nav(self):
        filas = []
        for lista in (self._lista, self._lista_pie):
            i = 0
            while (row := lista.get_row_at_index(i)) is not None:
                filas.append(row)
                i += 1
        return filas

    ANCHO_ESTRECHO = 1000  # a media pantalla la barra lateral no deja lugar a la página
    ANCHO_ANGOSTO = 700    # a un tercio de pantalla: menos margen a los costados y controles más juntos
    PAR_COMODO = 420       # menos que esto para dos bloques lado a lado: van uno debajo del otro

    def _armar_breakpoint_estrecho(self):
        """Por debajo de ANCHO_ESTRECHO px la barra lateral se esconde; de ANCHO_ANGOSTO, además, todo va más junto
        (libadwaita 1.4+)."""
        try:
            cortes = [Adw.Breakpoint.new(Adw.BreakpointCondition.parse(f"max-width: {ancho}px"))
                      for ancho in (self.ANCHO_ESTRECHO, self.ANCHO_ANGOSTO)]
            for bp in cortes:           # si se cumplen los dos vale el último: el más angosto va al final
                self.add_breakpoint(bp)

            def al_corte(*_a):
                bp = self.get_current_breakpoint()
                self._aplicar_estrecho(bp is not None)
                self._aplicar_angosto(bp == cortes[1])
            self.connect("notify::current-breakpoint", al_corte)
        except Exception:
            # Sin Adw.Breakpoint: se mira el ancho cada tanto.
            GLib.timeout_add(300, self._vigilar_ancho)

    def _vigilar_ancho(self):
        w = int(self.get_width() or 0)
        if w > 0:
            est = w < self.ANCHO_ESTRECHO
            if est != self._estrecho:
                self._aplicar_estrecho(est)
            self._aplicar_angosto(w < self.ANCHO_ANGOSTO)
        return True

    def _aplicar_angosto(self, angosto):
        (self.add_css_class if angosto else self.remove_css_class)("angosta")
        self._ajustes_a_iconos(angosto)

    def _ajustes_a_iconos(self, angosto):
        """Ventana angosta: la lista de secciones de Ajustes queda en sus íconos y la página usa el resto."""
        for lab in getattr(self, "_ajustes_rotulos", ()):
            lab.set_visible(not angosto)

    def _aplicar_estrecho(self, estrecho):
        self._estrecho = bool(estrecho)
        if not self._estrecho:
            self._lado_abierto = False
        self._barra_estrecha.set_visible(self._estrecho)
        self._sincronizar_lado()

    def _sincronizar_lado(self):
        """Ancho normal: barra a la izquierda. Angosto: o la barra o la página, según el botón."""
        if not self._estrecho:
            self._lado.set_visible(True)
            self._lado.set_hexpand(False)
            self._cuerpo_ov.set_visible(True)
            return
        self._lado.set_visible(self._lado_abierto)
        self._lado.set_hexpand(True)
        self._cuerpo_ov.set_visible(not self._lado_abierto)

    def _alternar_lado(self, abrir=None):
        if not self._estrecho:
            return
        self._lado_abierto = (not self._lado_abierto) if abrir is None else bool(abrir)
        self._sincronizar_lado()
        if self._lado_abierto:
            # Tarde: al mostrarse la barra, GTK reparte el foco solo y no hay que pisarlo.
            GLib.idle_add(lambda: self._foco_a_barra() and False)

    def _foco_a_barra(self):
        if self._estrecho and not self._lado_abierto:
            self._lado_abierto = True
            self._sincronizar_lado()
        row = self._lista.get_selected_row() or self._lista_pie.get_selected_row()
        if row is not None:
            row.grab_focus()
        return True

    def _foco_a_contenido(self, ultimo=False):
        if self._estrecho and self._lado_abierto:
            self._lado_abierto = False
            self._sincronizar_lado()
        pagina = self._stack.get_visible_child()
        lista = teclado.paradas(pagina) if pagina is not None else []
        if lista:
            teclado.enfocar(lista[-1 if ultimo else 0])
        return True

    def _mover_en_barra(self, foco, paso):
        filas = self._filas_nav()
        i = filas.index(foco) if foco in filas else 0
        destino = filas[(i + paso) % len(filas)]
        self._nav_teclado = True
        try:
            destino.get_parent().select_row(destino)
        finally:
            self._nav_teclado = False
        destino.grab_focus()
        return True

    def _desplazar_pagina(self, dy):
        """True si la página se movió."""
        foco = self.get_focus()
        sw = foco.get_ancestor(Gtk.ScrolledWindow) if foco is not None else None
        if sw is None:
            return False
        adj = sw.get_vadjustment()
        antes = adj.get_value()
        adj.set_value(antes + dy)
        return adj.get_value() != antes

    @staticmethod
    def _lista_de(w):
        """La lista con selección (menú de Ajustes, Grabaciones) a la que pertenece la fila w."""
        if isinstance(w, Gtk.ListBoxRow) and w.get_selectable():
            caja = w.get_parent()
            if isinstance(caja, Gtk.ListBox) \
                    and caja.get_selection_mode() == Gtk.SelectionMode.SINGLE:
                return caja
        return None

    def _entrar_a(self, destino):
        """Entrando a una lista desde afuera se vuelve a la fila elegida, sin cambiarla."""
        caja = self._lista_de(destino)
        elegida = caja.get_selected_row() if caja is not None else None
        foco = self.get_focus()
        if elegida is not None and self._lista_de(foco) is not caja:
            elegida.grab_focus()
        else:
            teclado.enfocar(destino)
        return True

    def _al_tecla_nav(self, _c, keyval, _code, state):
        if self._tecla_escuchar(keyval, state):
            return True
        if state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK
                    | Gdk.ModifierType.SUPER_MASK):
            return False
        foco = self.get_focus()
        if foco is None:
            return False
        if foco.is_ancestor(self._nav_overlay):
            if keyval in (Gdk.KEY_Down, Gdk.KEY_KP_Down):
                return self._mover_en_barra(foco, 1)
            if keyval in (Gdk.KEY_Up, Gdk.KEY_KP_Up):
                return self._mover_en_barra(foco, -1)
            if keyval in (Gdk.KEY_Right, Gdk.KEY_KP_Right, Gdk.KEY_Return,
                          Gdk.KEY_KP_Enter, Gdk.KEY_Tab):
                return self._foco_a_contenido()
            if keyval == Gdk.KEY_ISO_Left_Tab:
                return self._foco_a_contenido(ultimo=True)
            return False
        if not foco.is_ancestor(self._stack):
            return False  # búsqueda, nota, resumen: son paneles propios
        if isinstance(foco, (Gtk.TextView, Gtk.Scale, Gtk.SpinButton)):
            return False
        return self._mover_en_contenido(foco, keyval)

    def _mover_en_contenido(self, foco, keyval):
        texto = isinstance(foco, Gtk.Text)
        if keyval == Gdk.KEY_Escape:
            if texto and foco.get_text() and foco.get_ancestor(Gtk.SearchEntry) is not None:
                return False  # primero borra la búsqueda
            return self._foco_a_barra()
        tab = keyval in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab)
        baja = keyval in (Gdk.KEY_Down, Gdk.KEY_KP_Down)
        sube = keyval in (Gdk.KEY_Up, Gdk.KEY_KP_Up)
        izq = keyval in (Gdk.KEY_Left, Gdk.KEY_KP_Left)
        der = keyval in (Gdk.KEY_Right, Gdk.KEY_KP_Right)
        if not (tab or baja or sube or izq or der):
            return False
        if texto:
            # Las flechas mueven el cursor; en la punta del texto, salen del campo.
            pos = foco.get_position()
            if (izq and pos > 0) or (der and pos < foco.get_text_length()):
                return False
        if (baja or sube) and self._pagina == "agenda" \
                and self._pestana.get("agenda") == "tareas":
            return False  # sus flechas eligen tarea
        pagina = self._stack.get_visible_child()
        lista = teclado.paradas(pagina)
        if foco not in lista:
            return self._foco_a_barra() if izq else False
        i = lista.index(foco)
        caja = self._lista_de(foco)
        if caja is not None and not tab:
            if der:
                # Al panel: la primera parada que no sea de esta lista.
                for w in lista:
                    if w.get_parent() is not caja:
                        teclado.enfocar(w)
                        break
                return True
            if baja or sube:
                vecina = caja.get_row_at_index(foco.get_index() + (1 if baja else -1))
                if vecina is not None:
                    teclado.enfocar(vecina)
                    return True
                if baja:
                    return True  # el final de la lista no salta a otro panel
        if tab:
            j = i - 1 if keyval == Gdk.KEY_ISO_Left_Tab else i + 1
            if 0 <= j < len(lista):
                teclado.enfocar(lista[j])
                return True
            return self._foco_a_barra()
        direccion = "abajo" if baja else "arriba" if sube else "izq" if izq else "der"
        rects = [teclado.rectangulo(w, pagina) for w in lista]
        otros = [k for k, r in enumerate(rects) if r is not None and k != i]
        if (baja or sube) and rects[i] is not None:
            # Una lista al costado no es lo que está arriba o abajo de este control.
            x0, ancho = rects[i][0], rects[i][2]
            otros = [k for k in otros
                     if self._lista_de(lista[k]) is None or self._lista_de(lista[k]) is caja
                     or (rects[k][0] < x0 + ancho and x0 < rects[k][0] + rects[k][2])]
        n = None
        if rects[i] is not None:
            n = teclado.elegir(rects[i], [rects[k] for k in otros], direccion)
        if n is not None:
            actual, destino = rects[i], rects[otros[n]]
            lejos = abs(destino[1] - actual[1]) > pagina.get_height() * 0.8
            if (baja or sube) and lejos:
                self._desplazar_pagina(90 if baja else -90)
                return True
            return self._entrar_a(lista[otros[n]])
        if izq:
            return self._foco_a_barra()
        if baja or sube:
            if self._desplazar_pagina(90 if baja else -90) or baja:
                return True
            # Arriba de todo del panel: vuelve a su lista, si la página tiene una.
            for w in lista:
                if self._lista_de(w) is not None:
                    return self._entrar_a(w)
        return True

    def _al_tecla(self, _c, keyval, _code, state):
        ctrl = bool(state & Gdk.ModifierType.CONTROL_MASK)
        if ctrl and keyval in (Gdk.KEY_l, Gdk.KEY_L):
            if self._pagina != "lexa":
                self._ir("lexa")
            GLib.idle_add(lambda: self._barra.enfocar_campo() or False)
            return True
        if keyval == Gdk.KEY_Escape and not self._buscar_abierto:
            for barra in (self._barra, self._barra_inicio):
                if barra.panel_abierto():
                    barra.cerrar_panel()
                    return True
        if ctrl and keyval in (Gdk.KEY_f, Gdk.KEY_F):
            if self._pagina in GRAB_PAGINAS:
                if self._grab_abierta() and self._abrir_busca_trans():
                    return True
                if not self._grab_abierta() and self._busca_lista.get_visible():
                    self._busca_lista.grab_focus()
                    return True
            # Ctrl+F en Dictado = buscar dictados (no la paleta Ctrl+K)
            if self._pagina == "dictado":
                hist = getattr(self, "_hist_busca", None)
                if hist is not None:
                    self.mostrar("dictado", pestana="historial")
                    hist.grab_focus()
                    return True
        if keyval in (Gdk.KEY_F3,) or (ctrl and keyval in (Gdk.KEY_g, Gdk.KEY_G)):
            if self._pagina in GRAB_PAGINAS and getattr(self, "_trans_hits", None):
                atrás = bool(state & Gdk.ModifierType.SHIFT_MASK)
                self._trans_siguiente(-1 if atrás else 1)
                return True
        if ctrl and keyval in (Gdk.KEY_k, Gdk.KEY_K):
            if self._buscar_abierto:
                self._cerrar_buscar()
            else:
                self._abrir_buscar()
            return True
        if ctrl and keyval in (Gdk.KEY_n, Gdk.KEY_N):
            if self._nota_abierto:
                self._cerrar_nota()
            else:
                self._abrir_nota()
            return True
        if ctrl and keyval in (Gdk.KEY_z, Gdk.KEY_Z):
            if self._buscar_abierto:
                return False
            foco = self.get_focus()
            if isinstance(foco, (Gtk.Entry, Gtk.TextView, Gtk.SearchEntry)):
                return False
            self._deshacer()
            return True
        if keyval == Gdk.KEY_Escape:
            if self._buscar_abierto:
                self._cerrar_buscar()
                return True
            if self._nota_abierto:
                self._cerrar_nota()
                return True
            if self._resumir_abierto:
                self._cerrar_resumir()
                return True
            if self._diario_abierto:
                self._cerrar_diario()
                return True
            return False
        tecla = None
        if keyval in (Gdk.KEY_n, Gdk.KEY_N):
            tecla = "n"
        elif keyval in (Gdk.KEY_x, Gdk.KEY_X):
            tecla = "x"
        elif keyval == Gdk.KEY_slash:
            tecla = "/"
        elif keyval == Gdk.KEY_Up:
            tecla = "Up"
        elif keyval == Gdk.KEY_Down:
            tecla = "Down"
        elif keyval in (Gdk.KEY_e, Gdk.KEY_E):
            tecla = "e"
        elif keyval in (Gdk.KEY_Delete, Gdk.KEY_KP_Delete):
            tecla = "Delete"
        elif keyval == Gdk.KEY_question:
            tecla = "?"
        if tecla is None:
            return False
        foco = self.get_focus()
        tipo = type(foco).__name__ if foco is not None else ""
        pag_atajo = self._pagina
        if self._pagina == "agenda" and self._pestana.get("agenda") == "tareas":
            pag_atajo = "agenda"
        elif self._pagina == "agenda":
            pag_atajo = "calendario"  # no aplica atajos de tareas
        r = atajos.interpretar(
            tecla,
            foco_texto=atajos.foco_es_texto(tipo),
            pagina=pag_atajo,
            hay_seleccion=bool(self._tareas_sel),
            ctrl=ctrl,
        )
        if not r:
            return False
        return self._al_atajo_tareas(r["accion"])

    def _quiere_animar(self):
        # En tests el slide del stack deja X intermedias y rompe medidas de margen.
        if paths.es_test():
            return False
        if ajustes.reducir_movimiento():
            return False
        return motion.gtk_animaciones_activas()

    def _debe_animar(self):
        """Entradas, gráficos y números que cuentan. En «suaves» no corren; el paso entre páginas sí (_debe_pasar)."""
        return self._debe_pasar() and ajustes.animaciones() == "todas"

    def _debe_pasar(self):
        if not self._quiere_animar():
            return False
        try:
            if not self.get_mapped():
                return False
        except Exception:
            pass
        try:
            if not self.is_visible():
                return False
        except Exception:
            pass
        return True

    def _aplicar_reducir(self):
        if ajustes.reducir_movimiento() or not motion.gtk_animaciones_activas():
            self.add_css_class("reducir-movimiento")
            self._stack.set_transition_type(Gtk.StackTransitionType.NONE)
            self._stack.set_transition_duration(0)
        else:
            # «Suaves»: sin animaciones en botones y tarjetas; el paso entre páginas sigue.
            (self.add_css_class if ajustes.animaciones() == "suaves" else self.remove_css_class)("reducir-movimiento")
            self._stack.set_transition_duration(PAGINA_MS)

    def _al_map_win(self, *_a):
        self._aplicar_reducir()
        for a in list(self._anims):
            try:
                if a.get_state() == Adw.AnimationState.PAUSED:
                    a.resume()
            except Exception:
                pass
        if not self._inicio_animado:
            GLib.idle_add(self._lanzar_anims_inicio)
        GLib.idle_add(lambda: self._mover_indicador(animar=False) or False)
        # Después de las animaciones de entrada (~1 s), para no cortarlas.
        GLib.timeout_add(PRECARGA_ESPERA_MS, self._precargar_paginas, priority=GLib.PRIORITY_LOW)
        return False

    def _al_unmap_win(self, *_a):
        self._esc_pausar()
        for a in list(self._anims):
            try:
                a.pause()
            except Exception:
                pass
        return False

    def _animar(self, widget, inicio, fin, ms, aplicar, easing=None):
        aplicar(fin if not self._debe_animar() else inicio)
        if not self._debe_animar():
            aplicar(fin)
            return None
        prev = getattr(widget, "_adw_anim", None)
        if prev is not None:
            try:
                prev.pause()
            except Exception:
                pass
        def cb(value):
            aplicar(value)
        try:
            target = Adw.CallbackAnimationTarget.new(cb)
            anim = Adw.TimedAnimation.new(
                widget, float(inicio), float(fin), int(ms), target)
            anim.set_easing(easing or Adw.Easing.EASE_OUT_CUBIC)
            anim.set_follow_enable_animations_setting(True)
        except Exception:
            aplicar(fin)
            return None
        widget._adw_anim = anim
        self._anims.append(anim)

        def _limpio(*_):
            if anim in self._anims:
                self._anims.remove(anim)
        try:
            anim.connect("done", _limpio)
        except Exception:
            pass
        anim.play()
        return anim

    def aviso(self, msg, check=False, deshacer=False, acciones=None):
        self._empujar_aviso(msg, check=check, deshacer=deshacer, acciones=acciones)

    def _avisar_guardado(self):
        """«Guardado», breve, cuando un ajuste se guardó solo. No se suma a otro aviso del mismo
        cambio (un error, «Tema: Oscuro»…) ni se apila si todavía se ve el anterior."""
        t0 = int(GLib.get_monotonic_time() / 1000)

        def _mostrar():
            if getattr(self, "_aviso_ult_ms", 0) >= t0 - 60:
                return False
            if getattr(self, "_guardado_aid", None) in getattr(self, "_aviso_widgets", {}):
                return False
            try:
                self._guardado_aid = self._empujar_aviso(tx.GUARDADO, check=True, dura=GUARDADO_MS)
            except Exception:
                pass
            return False

        GLib.timeout_add(GUARDADO_ESPERA_MS, _mostrar)

    def _armar_pila_avisos(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(8))
        box.add_css_class("pila-avisos")
        box.set_halign(Gtk.Align.CENTER)
        box.set_valign(Gtk.Align.END)
        box.set_margin_bottom(px(18))
        box.set_margin_start(px(16))
        box.set_margin_end(px(16))
        try:
            box.set_can_target(True)
        except AttributeError:
            pass
        self._pila_box = box
        self._aviso_deshacer = box
        return box

    @staticmethod
    def _clamp_dialogo(card, maximo):
        """Diálogo overlay: ancho máximo `maximo`, sin mínimo fijo; en ventana chica deja margen a los lados."""
        card.set_halign(Gtk.Align.FILL)
        clamp = Adw.Clamp()
        try:
            clamp.set_unit(Adw.LengthUnit.PX)
        except (AttributeError, TypeError):
            pass
        clamp.set_maximum_size(int(maximo))
        clamp.set_tightening_threshold(int(maximo))
        clamp.set_halign(Gtk.Align.FILL)
        clamp.set_valign(card.get_valign())
        clamp.set_margin_start(px(16))
        clamp.set_margin_end(px(16))
        clamp.set_child(card)
        return clamp

    def _armar_buscar(self):
        rev = Gtk.Revealer()
        try:
            tipo = Gtk.RevealerTransitionType.CROSSFADE
        except AttributeError:
            tipo = Gtk.RevealerTransitionType.NONE
        rev.set_transition_type(tipo)
        rev.set_transition_duration(TOAST_IN_MS)
        rev.set_reveal_child(False)
        rev.set_hexpand(True)
        rev.set_vexpand(True)
        rev.set_halign(Gtk.Align.FILL)
        rev.set_valign(Gtk.Align.FILL)
        try:
            rev.set_can_target(False)
        except AttributeError:
            pass

        fondo = Gtk.Box()
        fondo.add_css_class("buscar-fondo")
        fondo.set_hexpand(True)
        fondo.set_vexpand(True)
        click = Gtk.GestureClick()
        click.set_button(0)
        click.connect("pressed", lambda *_: self._cerrar_buscar())
        fondo.add_controller(click)

        ov = Gtk.Overlay()
        ov.set_hexpand(True)
        ov.set_vexpand(True)
        ov.set_child(fondo)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.add_css_class("buscar-vidrio")
        card.set_halign(Gtk.Align.CENTER)
        card.set_valign(Gtk.Align.START)
        card.set_margin_top(px(72))
        card.set_halign(Gtk.Align.FILL)
        stop = Gtk.GestureClick()
        stop.set_button(0)
        stop.connect("pressed", lambda *_: True)
        card.add_controller(stop)

        busca = Gtk.SearchEntry()
        busca.set_placeholder_text(tx.BUSCAR_PALETA)
        busca.set_hexpand(True)
        busca.connect("search-changed", self._al_buscar_global)
        busca.connect("activate", lambda *_: self._activar_primero_buscar())
        teclas = Gtk.EventControllerKey()
        teclas.connect("key-pressed", self._al_tecla_buscar)
        busca.add_controller(teclas)
        card.append(busca)
        self._buscar_entry = busca

        lista = Gtk.ListBox()
        lista.add_css_class("lista-buscar")
        lista.set_selection_mode(Gtk.SelectionMode.SINGLE)
        lista.connect("row-activated", self._al_activar_buscar)
        teclas_l = Gtk.EventControllerKey()
        teclas_l.connect("key-pressed", self._al_tecla_lista_buscar)
        lista.add_controller(teclas_l)
        # Sin scroll la lista (hasta 50 filas) alargaba la card más que la ventana.
        sw_lista = Gtk.ScrolledWindow()
        sw_lista.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw_lista.set_propagate_natural_height(True)
        sw_lista.set_max_content_height(px(380))
        sw_lista.set_child(lista)
        card.append(sw_lista)
        self._buscar_lista_sw = sw_lista
        self._buscar_lista = lista

        vacio = _lab(tx.BUSCAR_VACIO, "vacio")
        vacio.set_wrap(True)
        card.append(vacio)
        self._buscar_vacio = vacio

        ov.add_overlay(self._clamp_dialogo(card, px(480)))
        rev.set_child(ov)
        self._buscar_rev = rev
        return rev

    def _revealer_overlay(self):
        rev = Gtk.Revealer()
        try:
            tipo = Gtk.RevealerTransitionType.CROSSFADE
        except AttributeError:
            tipo = Gtk.RevealerTransitionType.NONE
        rev.set_transition_type(tipo)
        rev.set_transition_duration(TOAST_IN_MS)
        rev.set_reveal_child(False)
        rev.set_hexpand(True)
        rev.set_vexpand(True)
        rev.set_halign(Gtk.Align.FILL)
        rev.set_valign(Gtk.Align.FILL)
        try:
            rev.set_can_target(False)
        except AttributeError:
            pass
        return rev

    def _armar_nota(self):
        rev = self._revealer_overlay()
        fondo = Gtk.Box()
        fondo.add_css_class("buscar-fondo")
        fondo.set_hexpand(True)
        fondo.set_vexpand(True)
        click = Gtk.GestureClick()
        click.set_button(0)
        click.connect("pressed", lambda *_: self._cerrar_nota())
        fondo.add_controller(click)
        ov = Gtk.Overlay()
        ov.set_hexpand(True)
        ov.set_vexpand(True)
        ov.set_child(fondo)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card.add_css_class("buscar-vidrio")
        card.add_css_class("overlay-dialogo")
        card.set_halign(Gtk.Align.CENTER)
        card.set_valign(Gtk.Align.START)
        card.set_margin_top(px(56))
        card.set_halign(Gtk.Align.FILL)
        stop = Gtk.GestureClick()
        stop.set_button(0)
        stop.connect("pressed", lambda *_: True)
        card.add_controller(stop)
        card.append(_lab(tx.CAPTURA_RAPIDA, "titulo-seccion"))
        card.append(_lab(tx.NOTA_PISTA, "meta", wrap=True))
        view = Gtk.TextView()
        view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        view.set_accepts_tab(False)
        card.append(_caja_texto(view, alto=120))
        self._nota_view = view
        self._nota_prop_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self._nota_prop_box.set_visible(False)
        card.append(self._nota_prop_box)
        self._nota_aviso = Gtk.Label(label="")
        self._nota_aviso.add_css_class("alerta")
        self._nota_aviso.set_xalign(0)
        self._nota_aviso.set_wrap(True)
        self._nota_aviso.set_visible(False)
        card.append(self._nota_aviso)
        acc = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        acc.append(_boton(tx.BTN_GUARDAR, "boton-principal", self._al_guardar_nota))
        acc.append(_boton(tx.CAL_ORDENAR_IA, "boton-vidrio", self._al_ordenar_nota))
        acc.append(_boton(tx.BTN_CERRAR, "boton-vidrio", self._cerrar_nota))
        card.append(acc)
        ov.add_overlay(self._clamp_dialogo(card, px(520)))
        rev.set_child(ov)
        self._nota_rev = rev
        self._nota_propuesta = None
        return rev

    def _abrir_nota(self, texto=""):
        if not paths.cerebro_activo():
            self.aviso(tx.OBSIDIAN_SIN_CARPETA)
            return
        self._nota_abierto = True
        self._nota_propuesta = None
        rev = getattr(self, "_nota_rev", None)
        if rev is None:
            return
        animar = self._debe_animar()
        try:
            rev.set_transition_type(
                Gtk.RevealerTransitionType.CROSSFADE if animar
                else Gtk.RevealerTransitionType.NONE
            )
        except Exception:
            pass
        try:
            rev.set_can_target(True)
        except AttributeError:
            pass
        rev.set_reveal_child(True)
        buf = self._nota_view.get_buffer()
        if texto:
            buf.set_text(texto)
        prop = getattr(self, "_nota_prop_box", None)
        if prop is not None:
            self._vaciar(prop)
            prop.set_visible(False)
        av = getattr(self, "_nota_aviso", None)
        if av is not None:
            av.set_visible(False)
        if os.environ.get("FLOW_LEXA_NOTA_PROPUESTA") == "1":
            self._al_ordenar_nota()
        GLib.idle_add(lambda: self._nota_view.grab_focus() or False)
        return False

    def _cerrar_nota(self):
        self._nota_abierto = False
        rev = getattr(self, "_nota_rev", None)
        if rev is None:
            return
        rev.set_reveal_child(False)
        try:
            rev.set_can_target(False)
        except AttributeError:
            pass

    def _texto_nota(self):
        buf = self._nota_view.get_buffer()
        start, end = buf.get_start_iter(), buf.get_end_iter()
        return buf.get_text(start, end, True) or ""

    def _al_guardar_nota(self):
        texto = self._texto_nota()
        r = cerebro.guardar_nota(
            texto, origen="atajo", propuesta=self._nota_propuesta,
        )
        if not r.get("ok"):
            av = getattr(self, "_nota_aviso", None)
            if av is not None:
                av.set_text(r.get("aviso") or tx.NO_PUDE_GUARDAR)
                av.set_visible(True)
            self.aviso(r.get("aviso") or tx.NO_PUDE_GUARDAR)
            return
        self._cerrar_nota()
        self._nota_undo_path = r.get("path")
        self.aviso(r.get("aviso") or tx.NOTA_OK, check=True, deshacer=True)
        if getattr(self, "_pagina", "") == "inicio":
            self._recargar()

    def _al_ordenar_nota(self):
        texto = self._texto_nota()
        self.aviso(tx.ORDENANDO)

        def work():
            try:
                r = cerebro.ordenar_ia(texto)
            except Exception as e:
                r = {"ok": False, "aviso": str(e), "propuesta": None}
            GLib.idle_add(self._fin_ordenar_nota, r)

        threading.Thread(target=work, daemon=True).start()

    def _fin_ordenar_nota(self, r):
        if not r.get("ok"):
            if r.get("motivo") == "key":
                # Sin clave de IA: qué falta y el botón que lo arregla (no un «No pude ordenar» mudo).
                self.aviso(tx.NOTA_SIN_KEY, acciones=[
                    (tx.PREG_ABRIR_CLAVES, lambda: self._abrir_conectar("ia"))])
                return False
            av = getattr(self, "_nota_aviso", None)
            if av is not None:
                av.set_text(r.get("aviso") or tx.NO_PUDE_ORDENAR)
                av.set_visible(True)
            self.aviso(r.get("aviso") or tx.NO_PUDE_ORDENAR)
            return False
        prop = r.get("propuesta") or {}
        self._nota_propuesta = prop
        box = getattr(self, "_nota_prop_box", None)
        if box is None:
            return False
        self._vaciar(box)
        box.append(_lab(tx.PROPUESTA_NOTA, "etiqueta"))
        box.append(_lab(tx.ROT_TITULO + str(prop.get("titulo") or tx.GRABACIONES_SUB), "cuerpo", wrap=True))
        tags = prop.get("etiquetas") or []
        if tags:
            box.append(_lab(tx.ROT_ETIQUETAS + ", ".join(tags), "meta", wrap=True))
        box.append(_lab(tx.ROT_CARPETA + str(prop.get("carpeta") or "Inbox"), "cuerpo"))
        box.set_visible(True)
        self.aviso(tx.PROPUESTA_LISTA, check=True)
        return False

    def _armar_resumir(self):
        rev = self._revealer_overlay()
        fondo = Gtk.Box()
        fondo.add_css_class("buscar-fondo")
        fondo.set_hexpand(True)
        fondo.set_vexpand(True)
        click = Gtk.GestureClick()
        click.set_button(0)
        click.connect("pressed", lambda *_: self._cerrar_resumir())
        fondo.add_controller(click)
        ov = Gtk.Overlay()
        ov.set_hexpand(True)
        ov.set_vexpand(True)
        ov.set_child(fondo)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card.add_css_class("buscar-vidrio")
        card.add_css_class("overlay-dialogo")
        card.set_halign(Gtk.Align.CENTER)
        card.set_valign(Gtk.Align.START)
        card.set_margin_top(px(48))
        card.set_halign(Gtk.Align.FILL)
        stop = Gtk.GestureClick()
        stop.set_button(0)
        stop.connect("pressed", lambda *_: True)
        card.add_controller(stop)
        self._resumir_tit = _lab(tx.RESUMIR_TIT, "titulo-seccion")
        card.append(self._resumir_tit)
        self._resumir_pista = _lab(
            tx.RESUMIR_PISTA,
            "meta", wrap=True,
        )
        card.append(self._resumir_pista)
        tipos = [t[1] for t in resumen.TIPOS_TEXTO]
        combo = Gtk.DropDown.new_from_strings(tipos)
        combo.add_css_class("combo-vidrio")
        combo.set_halign(Gtk.Align.START)
        card.append(combo)
        self._resumir_combo = combo
        view = Gtk.TextView()
        view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        view.set_accepts_tab(False)
        self._resumir_caja = _caja_texto(view, alto=140)
        card.append(self._resumir_caja)
        self._resumir_view = view
        self._resumir_costo = Gtk.Label(label="")
        self._resumir_costo.add_css_class("meta")
        self._resumir_costo.set_xalign(0)
        self._resumir_costo.set_wrap(True)
        card.append(self._resumir_costo)
        self._resumir_out = Gtk.Label(label="")
        self._resumir_out.add_css_class("cuerpo")
        self._resumir_out.set_xalign(0)
        self._resumir_out.set_wrap(True)
        self._resumir_out.set_selectable(True)
        card.append(self._resumir_out)
        self._resumir_btn = _boton(tx.RESUMIR_TIT, "boton-principal", lambda: self._al_resumir(False))
        self._resumir_btn_conf = _boton(tx.CONFIRMAR_COSTO_BTN, "boton-vidrio", lambda: self._al_resumir(True))
        self._resumir_btn_copiar = _boton(tx.BTN_COPIAR, "boton-vidrio", self._al_copiar_resumir)
        # Abre el borrador en el programa de mail, sin destinatario: mandarlo queda en manos de la persona.
        self._resumir_btn_mail = _boton(tx.SEGUIMIENTO_ABRIR_MAIL, "boton-vidrio", self._al_abrir_mail)
        self._resumir_btn_mail.set_visible(False)
        botones = [self._resumir_btn, self._resumir_btn_conf, self._resumir_btn_copiar,
                   self._resumir_btn_mail, _boton(tx.BTN_CERRAR, "boton-vidrio", self._cerrar_resumir)]
        # Con el mail son cinco botones y no entran en un renglón: pasan al de abajo.
        if hasattr(Adw, "WrapBox"):
            acc = Adw.WrapBox()
            acc.set_child_spacing(8)
            acc.set_line_spacing(8)
            for b in botones:
                acc.append(b)
        else:                                   # libadwaita anterior a 1.7: dos renglones fijos
            acc = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            for grupo in (botones[:3], botones[3:]):
                renglon = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                for b in grupo:
                    renglon.append(b)
                acc.append(renglon)
        combo.connect("notify::selected", lambda *_: self._sync_resumir_mail())
        card.append(acc)
        ov.add_overlay(self._clamp_dialogo(card, px(560)))
        rev.set_child(ov)
        self._resumir_rev = rev
        self._resumir_texto = ""
        self._resumir_asunto = ""
        self._resumir_seguimiento = False
        self._resumir_confirmar = False
        return rev

    def _tipo_resumir(self):
        claves = [t[0] for t in resumen.TIPOS_TEXTO]
        i = int(self._resumir_combo.get_selected() or 0)
        return claves[i] if 0 <= i < len(claves) else "ejecutivo"

    def _sync_resumir_mail(self):
        """«Abrir en el mail» solo cuando lo que hay es un mail y ya está escrito."""
        b = getattr(self, "_resumir_btn_mail", None)
        if b is not None:
            b.set_visible(self._tipo_resumir() == "mail" and bool(getattr(self, "_resumir_texto", "")))

    def _modo_seguimiento(self, si):
        """El panel Resumir sirve también de «Mensaje de seguimiento»: mismo borrador, ya escrito."""
        self._resumir_seguimiento = bool(si)
        self._resumir_tit.set_label(tx.SEGUIMIENTO_TIT if si else tx.RESUMIR_TIT)
        self._resumir_pista.set_texto(tx.SEGUIMIENTO_PISTA if si else tx.RESUMIR_PISTA)
        self._resumir_combo.set_visible(not si)
        self._resumir_caja.set_visible(not si)
        self._resumir_btn_conf.set_visible(not si)
        self._resumir_btn.set_label(tx.SEGUIMIENTO_CON_IA if si else tx.RESUMIR_TIT)
        for b, principal in ((self._resumir_btn, not si), (self._resumir_btn_copiar, si)):
            b.remove_css_class("boton-vidrio" if principal else "boton-principal")
            b.add_css_class("boton-principal" if principal else "boton-vidrio")

    def _abrir_seguimiento(self, lid):
        """Un clic desde la grabación: el mensaje ya armado con lo acordado y las tareas. No se envía solo.
        Sin resumen todavía, abre el borrador de mail de siempre (ese sí pide la IA, con su costo a la vista)."""
        msg = llamadas.mensaje_seguimiento(lid)
        self._abrir_resumir(origen="llamada", lid=lid, tipo="mail")
        if not msg:
            return
        self._modo_seguimiento(True)
        self._resumir_asunto = msg["asunto"]
        self._resumir_texto = msg["cuerpo"]
        self._resumir_out.set_text(msg["cuerpo"])
        self._resumir_costo.set_text("")
        self._sync_resumir_mail()

    def _al_abrir_mail(self):
        t = getattr(self, "_resumir_texto", "") or ""
        if not t:
            return
        uri = llamadas.enlace_mail(getattr(self, "_resumir_asunto", "") or "", t)
        self._ultimo_mailto = uri
        if paths.es_test() and os.environ.get("FLOW_LEXA_ABRIR_MAIL") != "1":
            return
        try:
            ok = Gio.AppInfo.launch_default_for_uri(uri, None)
        except GLib.Error:
            ok = False
        self.aviso(tx.SEGUIMIENTO_MAIL_ABIERTO if ok else tx.SEGUIMIENTO_SIN_MAIL, check=bool(ok))

    def _abrir_resumir(self, origen="sel", lid=None, tipo="ejecutivo", pegado=""):
        self._resumir_abierto = True
        rev = getattr(self, "_resumir_rev", None)
        if rev is None:
            return
        try:
            rev.set_can_target(True)
        except AttributeError:
            pass
        rev.set_reveal_child(True)
        claves = [t[0] for t in resumen.TIPOS_TEXTO]
        tipo = resumen.clave_tipo_texto(tipo)
        try:
            self._resumir_combo.set_selected(max(0, claves.index(tipo)))
        except Exception:
            self._resumir_combo.set_selected(0)
        texto = pegado or self._texto_para_resumir(origen, lid=lid)
        buf = self._resumir_view.get_buffer()
        buf.set_text(texto or "")
        self._resumir_out.set_text("")
        self._resumir_texto = ""
        self._resumir_asunto = ""
        if lid is not None:
            c = llamadas.obtener(lid)
            if c and (c.get("titulo") or "").strip():
                self._resumir_asunto = tx.SEGUIMIENTO_ASUNTO.format(titulo=c["titulo"].strip())
        self._modo_seguimiento(False)
        self._sync_resumir_mail()
        costo = resumen.estimado_usd(texto or "")
        if costo > resumen.USD_AVISO_TEXTO - 1e-12:
            self._resumir_costo.set_text(
                tx.COSTO_RESUMIR.format(usd=formatear_usd(costo, 2))
            )
        else:
            self._resumir_costo.set_text(
                tx.COSTO_ESTIMADO.format(usd=formatear_usd(costo, 4))
            )
        if os.environ.get("FLOW_LEXA_MOSTRAR_RESUMIR") == "1" and texto:
            GLib.idle_add(lambda: self._al_resumir(True) or False)
        return False

    def _cerrar_resumir(self):
        self._resumir_abierto = False
        rev = getattr(self, "_resumir_rev", None)
        if rev is None:
            return
        rev.set_reveal_child(False)
        try:
            rev.set_can_target(False)
        except AttributeError:
            pass

    def _texto_para_resumir(self, origen, lid=None):
        origen = origen or "sel"
        if origen == "llamada" and lid is not None:
            c = llamadas.obtener(lid)
            if not c:
                return ""
            from flow_lexa import transcribir as tr
            return tr.como_texto(c.get("transcripcion"))
        entradas = historial.leer()
        if origen == "hoy":
            dia = paths.hoy().isoformat()
            ped = [e for e in entradas if str(e.get("fecha") or "")[:10] == dia]
            return "\n\n".join(e.get("texto") or "" for e in ped)
        if origen == "sel":
            ids = self._hist_sel
            ped = [e for e in entradas if e.get("_i") in ids]
            return "\n\n".join(e.get("texto") or "" for e in ped)
        return ""

    def _al_resumir(self, confirmar):
        buf = self._resumir_view.get_buffer()
        start, end = buf.get_start_iter(), buf.get_end_iter()
        texto = buf.get_text(start, end, True) or ""
        tipo = self._tipo_resumir()
        self.aviso(tx.RESUMIENDO)

        def work():
            try:
                r = resumen.resumir_texto(
                    texto, tipo=tipo, confirmar_usd=True if confirmar else None,
                    umbral=resumen.USD_AVISO_TEXTO,
                )
            except Exception as e:
                r = {"ok": False, "aviso": str(e), "texto": ""}
            GLib.idle_add(self._fin_resumir, r)

        threading.Thread(target=work, daemon=True).start()

    def _fin_resumir(self, r):
        if r.get("pide_confirmar"):
            self._resumir_costo.set_text(r.get("aviso") or "")
            self._resumir_btn_conf.set_visible(True)
            self.aviso(tx.CONFIRMA_COSTO)
            return False
        if not r.get("ok"):
            self._resumir_out.set_text(r.get("aviso") or tx.NO_PUDE_RESUMIR)
            self.aviso(r.get("aviso") or tx.NO_PUDE_RESUMIR)
            return False
        self._resumir_texto = r.get("texto") or ""
        self._resumir_out.set_text(self._resumir_texto)
        self._sync_resumir_mail()
        self.aviso(tx.RESUMEN_LISTO, check=True)
        return False

    def _al_copiar_resumir(self):
        t = getattr(self, "_resumir_texto", "") or ""
        if not t:
            buf = self._resumir_view.get_buffer()
            start, end = buf.get_start_iter(), buf.get_end_iter()
            t = buf.get_text(start, end, True) or ""
        self._copiar(t)

    def _armar_diario(self):
        rev = self._revealer_overlay()
        fondo = Gtk.Box()
        fondo.add_css_class("buscar-fondo")
        fondo.set_hexpand(True)
        fondo.set_vexpand(True)
        click = Gtk.GestureClick()
        click.set_button(0)
        click.connect("pressed", lambda *_: self._cerrar_diario())
        fondo.add_controller(click)
        ov = Gtk.Overlay()
        ov.set_hexpand(True)
        ov.set_vexpand(True)
        ov.set_child(fondo)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card.add_css_class("buscar-vidrio")
        card.add_css_class("overlay-dialogo")
        card.set_halign(Gtk.Align.CENTER)
        card.set_valign(Gtk.Align.START)
        card.set_margin_top(px(48))
        card.set_halign(Gtk.Align.FILL)
        stop = Gtk.GestureClick()
        stop.set_button(0)
        stop.connect("pressed", lambda *_: True)
        card.add_controller(stop)
        card.append(_lab(tx.DIARIO_TIT, "titulo-seccion"))
        card.append(_lab(tx.DIARIO_DET, "meta", wrap=True))
        self._diario_lab = Gtk.Label(label="")
        self._diario_lab.add_css_class("cuerpo")
        self._diario_lab.set_xalign(0)
        self._diario_lab.set_wrap(True)
        self._diario_lab.set_selectable(True)
        card.append(self._diario_lab)
        acc = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        acc.append(_boton(tx.DIARIO_ESCRIBIR, "boton-principal", self._al_escribir_diario))
        acc.append(_boton(tx.BTN_CERRAR, "boton-vidrio", self._cerrar_diario))
        card.append(acc)
        ov.add_overlay(self._clamp_dialogo(card, px(560)))
        rev.set_child(ov)
        self._diario_rev = rev
        return rev

    def _abrir_diario(self):
        self._diario_abierto = True
        rev = getattr(self, "_diario_rev", None)
        if rev is None:
            return
        try:
            rev.set_can_target(True)
        except AttributeError:
            pass
        rev.set_reveal_child(True)
        self._al_escribir_diario()
        return False

    def _cerrar_diario(self):
        self._diario_abierto = False
        rev = getattr(self, "_diario_rev", None)
        if rev is None:
            return
        rev.set_reveal_child(False)
        try:
            rev.set_can_target(False)
        except AttributeError:
            pass

    def _al_escribir_diario(self):
        self.aviso(tx.ESCRIBIENDO_DIARIO)

        def work():
            try:
                dest = diario.escribir()
                try:
                    txt = dest.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    txt = str(dest)
                err = None
            except Exception as e:
                dest, txt, err = None, "", str(e)
            GLib.idle_add(self._fin_diario, dest, txt, err)

        threading.Thread(target=work, daemon=True).start()

    def _fin_diario(self, dest, txt, err):
        if err:
            self.aviso(error_humano(err) if not isinstance(err, str) else err)
            return False
        lab = getattr(self, "_diario_lab", None)
        if lab is not None:
            mostrado = (txt or "").replace(diario.MARCA_INICIO, "").replace(diario.MARCA_FIN, "")
            lineas = [ln for ln in mostrado.splitlines()]
            lab.set_text("\n".join(lineas[:36]).strip())
        nombre = dest.name if dest is not None else "diario"
        self.aviso(tx.DIARIO_OK.format(nombre=nombre), check=True)
        return False

    def _abrir_buscar(self, q=""):
        self._buscar_abierto = True
        rev = getattr(self, "_buscar_rev", None)
        if rev is None:
            return
        animar = self._debe_animar()
        try:
            rev.set_transition_type(
                Gtk.RevealerTransitionType.CROSSFADE if animar
                else Gtk.RevealerTransitionType.NONE
            )
            rev.set_transition_duration(TOAST_IN_MS if animar else 0)
        except Exception:
            pass
        try:
            rev.set_can_target(True)
        except AttributeError:
            pass
        rev.set_reveal_child(True)
        q = q if q is not None else ""
        if q:
            self._buscar_entry.set_text(q)
        self._buscar_entry.grab_focus()
        self._llenar_buscar()

    def _cerrar_buscar(self):
        if not self._buscar_abierto:
            return
        self._buscar_abierto = False
        rev = getattr(self, "_buscar_rev", None)
        if rev is None:
            return
        animar = self._debe_animar()
        try:
            rev.set_transition_duration(TOAST_OUT_MS if animar else 0)
        except Exception:
            pass
        rev.set_reveal_child(False)
        try:
            rev.set_can_target(False)
        except AttributeError:
            pass

    def _al_tecla_buscar(self, _c, keyval, _code, _state):
        if keyval == Gdk.KEY_Escape:
            self._cerrar_buscar()
            return True
        if keyval in (Gdk.KEY_Down, Gdk.KEY_ISO_Left_Tab):
            row = self._buscar_lista.get_row_at_index(0)
            if row is not None:
                self._buscar_lista.select_row(row)
                row.grab_focus()
            return True
        if keyval == Gdk.KEY_Up:
            return True
        return False

    def _al_tecla_lista_buscar(self, _c, keyval, _code, _state):
        if keyval == Gdk.KEY_Escape:
            self._cerrar_buscar()
            return True
        if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self._activar_primero_buscar()
            return True
        if keyval == Gdk.KEY_Up:
            row = self._buscar_lista.get_selected_row()
            if row is not None:
                i = row.get_index()
                if i <= 0:
                    self._buscar_entry.grab_focus()
                    return True
                prev = self._buscar_lista.get_row_at_index(i - 1)
                if prev is not None:
                    self._buscar_lista.select_row(prev)
                    prev.grab_focus()
            return True
        if keyval == Gdk.KEY_Down:
            row = self._buscar_lista.get_selected_row()
            i = 0 if row is None else row.get_index() + 1
            nxt = self._buscar_lista.get_row_at_index(i)
            if nxt is not None:
                self._buscar_lista.select_row(nxt)
                nxt.grab_focus()
            return True
        return False

    def _al_buscar_global(self, entry):
        self._buscar_q = entry.get_text() or ""
        if self._buscar_tid:
            GLib.source_remove(self._buscar_tid)
        self._buscar_tid = GLib.timeout_add(BUSCA_MS, self._flush_buscar)

    def _flush_buscar(self):
        self._buscar_tid = 0
        self._llenar_buscar()
        return False

    def _llenar_buscar(self):
        lista = getattr(self, "_buscar_lista", None)
        if lista is None:
            return
        hijo = lista.get_first_child()
        while hijo is not None:
            nxt = hijo.get_next_sibling()
            lista.remove(hijo)
            hijo = nxt
        q = (getattr(self, "_buscar_entry", None) and self._buscar_entry.get_text()) or self._buscar_q
        hits = buscar.buscar(q)
        vacio = getattr(self, "_buscar_vacio", None)
        if not hits:
            if vacio is not None:
                vacio.set_text(tx.BUSCAR_VACIO if not str(q).strip() else tx.BUSCAR_NADA)
                vacio.set_visible(True)
            return
        if vacio is not None:
            vacio.set_visible(False)
        for h in hits:
            row = Gtk.ListBoxRow()
            row.hit = h
            try:
                row.set_cursor_from_name("pointer")
            except Exception:
                pass
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            box.add_css_class("fila-buscar")
            tipo = {
                "llamada": tx.NOTAS_TIPO_LLAMADA, "dictado": tx.DICTADO,
                "snippet": tx.PESTANA_ATAJOS, "nota": tx.CEREBRO,
                "tarea": tx.TAREAS_EDITAR_TEXTO, "ir": tx.TIPO_IR, "accion": tx.TIPO_ACCION,
            }.get(h.get("tipo"), h.get("tipo") or "")
            box.append(_lab(tipo, "meta"))
            box.append(_lab(h.get("titulo") or "", "cuerpo", wrap=True, lineas=1))
            if h.get("sub"):
                box.append(_lab(h.get("sub") or "", "meta", wrap=True, lineas=1))
            row.set_child(box)
            lista.append(row)

    def _activar_primero_buscar(self):
        row = self._buscar_lista.get_selected_row() or self._buscar_lista.get_row_at_index(0)
        if row is None:
            return
        self._ir_hit(getattr(row, "hit", None))

    def _al_activar_buscar(self, _lista, row):
        if row is None:
            return
        self._ir_hit(getattr(row, "hit", None))

    def _ir_hit(self, hit):
        if not hit:
            return
        self._cerrar_buscar()
        tipo = hit.get("tipo")
        if tipo == "accion":
            self._ejecutar_accion_paleta(hit.get("accion"))
            return
        if tipo == "nota" or hit.get("pagina") == "cerebro":
            p = hit.get("path") or hit.get("id")
            if p and cerebro.abrir(p):
                self.aviso(tx.ABRI_NOTA, check=True)
            else:
                self.aviso(tx.NO_PUDE_ABRIR_NOTA)
            return
        pagina = hit.get("pagina") or "inicio"
        pestana = hit.get("pestana")
        if (pagina in ("grabaciones", "llamadas", "notas")
                and hit.get("id") is not None and tipo == "llamada"):
            self._llamada_sel = hit["id"]
        if tipo == "dictado" and hit.get("titulo"):
            self._hist_q = (hit.get("titulo") or "")[:40]
            pestana = pestana or "historial"
        if tipo == "tarea" and hit.get("id"):
            self._tareas_sel = hit["id"]
            pestana = pestana or "tareas"
        self.mostrar(pagina, pestana=pestana)
        if (nav.seccion_de(pagina) in GRAB_PAGINAS
                and getattr(self, "_lista_llamadas", None) is not None):
            if hit.get("id") is not None and tipo == "llamada":
                self._llamada_sel = hit["id"]
                self._grab_en_detalle = True
            self._llenar_lista_llamadas()
            self._llenar_detalle_llamada()
            self._grab_ver()
        if (pagina in ("historial", "dictado") or pestana == "historial") and getattr(self, "_hist_card", None) is not None:
            self._llenar_hist()

    def _ejecutar_accion_paleta(self, accion):
        if accion == "nueva_tarea":
            self.mostrar("agenda", pestana="tareas")
            alta = getattr(self, "_tareas_alta", None)
            if alta is not None:
                alta.grab_focus()
            return
        if accion == "grabar":
            self.mostrar("grabaciones")
            self._al_grabar()
            return
        if accion == "detener":
            self.mostrar("grabaciones")
            if getattr(self, "_grabando", False):
                self._al_grabar()
            return
        if accion == "captura":
            self._abrir_nota()
            return
        if accion:
            self.mostrar(accion)

    def _widget_aviso(self, texto, check, deshacer, aid, acciones=None):
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        box.add_css_class("aviso-deshacer")
        if check:
            chk = check_exito(Gtk, px(22))
            chk.set_progreso(1.0 if not self._debe_animar() else 0.0)
            box.append(chk)
            if self._debe_animar():
                self._animar(chk, 0, 1, CHECK_MS, chk.set_progreso)
        lab_txt = Gtk.Label(label=texto, xalign=0, wrap=True)
        lab_txt.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
        lab_txt.set_max_width_chars(46)
        lab_txt.set_hexpand(True)
        lab_txt.add_css_class("aviso-deshacer-txt")
        box.append(lab_txt)
        if deshacer:
            box.append(_boton(tx.BTN_DESHACER, "boton-vidrio", self._deshacer))
        for nom, fn in (acciones or ()):
            box.append(_boton(nom, "boton-vidrio", fn))
        return box

    def _empujar_aviso(self, texto, check=False, deshacer=False, dura=None, acciones=None):
        if deshacer:
            dura = papelera.UNDO_MS
        elif dura is None:
            dura = TOAST_HOLD_MS
        ahora = int(GLib.get_monotonic_time() / 1000)
        self._aviso_ult_ms = ahora
        aid = self._pila_logica.empujar(
            texto, ahora_ms=ahora, dura_ms=dura,
            con_deshacer=deshacer, check=check,
        )
        animar = self._debe_animar()
        rev = Gtk.Revealer()
        try:
            tipo = (Gtk.RevealerTransitionType.FADE_SLIDE_UP
                    if animar else Gtk.RevealerTransitionType.NONE)
        except AttributeError:
            tipo = (Gtk.RevealerTransitionType.SLIDE_UP
                    if animar else Gtk.RevealerTransitionType.NONE)
        rev.set_transition_type(tipo)
        rev.set_transition_duration(TOAST_IN_MS if animar else 0)
        rev.set_child(self._widget_aviso(texto, check, deshacer, aid, acciones=acciones))
        rev.set_reveal_child(False)
        self._pila_box.append(rev)
        self._aviso_widgets[aid] = rev
        GLib.idle_add(lambda r=rev: r.set_reveal_child(True) or False)
        GLib.timeout_add(int(dura), lambda i=aid: self._cerrar_aviso(i) or False)
        while len(self._aviso_widgets) > motion.MAX_AVISOS:
            viejo = next(iter(self._aviso_widgets))
            self._cerrar_aviso(viejo)
        return aid

    def _cerrar_aviso(self, aid):
        rev = self._aviso_widgets.pop(aid, None)
        ahora = int(GLib.get_monotonic_time() / 1000)
        self._pila_logica.quitar(aid, ahora)
        if rev is None:
            return False
        animar = self._debe_animar()
        if animar:
            try:
                rev.set_transition_duration(TOAST_OUT_MS)
            except Exception:
                pass
            rev.set_reveal_child(False)
            GLib.timeout_add(TOAST_OUT_MS + 20, lambda r=rev: self._sacar_aviso(r) or False)
        else:
            self._sacar_aviso(rev)
        return False

    def _sacar_aviso(self, rev):
        try:
            parent = rev.get_parent()
            if parent is not None:
                parent.remove(rev)
        except Exception:
            pass
        return False

    def _mostrar_deshacer(self):
        self._empujar_aviso(tx.BORRADO_PUNTO, deshacer=True)
        if self._deshacer_tid:
            GLib.source_remove(self._deshacer_tid)
        self._deshacer_tid = GLib.timeout_add(papelera.UNDO_MS, self._ocultar_deshacer)

    def _ocultar_deshacer(self):
        self._deshacer_tid = 0
        for x in list(self._pila_logica.items):
            if x.get("con_deshacer"):
                self._cerrar_aviso(x["id"])
        return False

    def _tras_borrar(self, pid):
        if not pid:
            self.aviso(tx.NO_PUDE_BORRAR)
            return
        self._undo_ids.append(int(pid))
        self._mostrar_deshacer()
        self._recargar()

    def _deshacer(self):
        p = getattr(self, "_nota_undo_path", None)
        if p:
            self._nota_undo_path = None
            try:
                pid_n = papelera.tirar_nota(p)
            except Exception as err:
                self.aviso(error_humano(err))
                return
            self._ocultar_deshacer()
            if pid_n:
                self._undo_ids.append(int(pid_n))
                self._mostrar_deshacer()
                self.aviso(tx.NOTA_PAPELERA, check=True)
                if self._pagina == "inicio":
                    self._recargar()
            else:
                self.aviso(tx.NO_DESHACER_NOTA)
            return
        pid = None
        if self._undo_ids:
            pid = self._undo_ids.pop()
        else:
            ult = papelera.ultimo()
            if ult:
                pid = ult["id"]
        if not pid:
            return
        try:
            # Un borrado en lote se deshace entero.
            ok = all([papelera.restaurar(x) for x in pid]) if isinstance(pid, list) else papelera.restaurar(pid)
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self._ocultar_deshacer()
        if ok:
            self.aviso(tx.RESTAURADO, check=True)
            self._recargar()
        else:
            self.aviso(tx.NO_DESHACER)

    def _arranque_en_hilo(self):
        """Gasto, exportación y purga de papelera: disco, fuera del hilo de GTK."""
        def trabajo():
            for fn in (gasto.snapshot_diario,):
                try:
                    fn()
                except Exception:
                    pass
            try:
                from flow_lexa.export_dictado import exportar_si_puede
                exportar_si_puede()
            except Exception:
                pass
            try:
                n = papelera.purgar()
            except Exception:
                n = 0
            if n:
                GLib.idle_add(lambda: self._recargar() or False)
        threading.Thread(target=trabajo, daemon=True).start()

    def _tick_purga(self):
        try:
            n = papelera.purgar()
        except Exception:
            n = 0
        if n:
            self._recargar()
        return True

    def _al_abrir_agenda(self):
        def trabajo():
            try:
                agenda.refrescar_url(forzar=True)
            except Exception:
                pass
            try:
                if gcal.logueado():
                    gcal.sincronizar(forzar=True)
            except Exception:
                pass
            GLib.idle_add(self._tras_agenda)
        threading.Thread(target=trabajo, daemon=True).start()
        try:
            perd = recordatorios.perdidos()
        except Exception:
            perd = []
        n = len(perd)
        frase = recordatorios.frase_perdidos(n)
        if frase:
            self.aviso(frase)
        return False

    def _tras_agenda(self):
        if self._pagina in ("inicio", "agenda"):
            self._recargar()
        return False

    def _tick_agenda(self):
        def trabajo():
            try:
                agenda.refrescar_url(forzar=True)
            except Exception:
                pass
            try:
                if gcal.logueado():
                    gcal.sincronizar(forzar=False)
            except Exception:
                pass
            GLib.idle_add(self._tras_agenda)
        threading.Thread(target=trabajo, daemon=True).start()
        return True

    def _tick_recordatorios(self):
        def trabajo():
            try:
                recordatorios.tick()
            except Exception:
                pass
        threading.Thread(target=trabajo, daemon=True).start()
        return True

    def _armar_lado(self):
        lado = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        lado.add_css_class("lado")
        lado.set_size_request(px(248), -1)
        lado.set_hexpand(False)
        try:
            lado.set_overflow(Gtk.Overflow.HIDDEN)
        except AttributeError:
            pass

        cabeza = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        cabeza.set_margin_start(px(10))
        cabeza.set_margin_end(px(8))
        cabeza.set_margin_top(px(4))
        cabeza.set_margin_bottom(px(18))
        cabeza.append(esfera(Gtk, px(28)))
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        col.set_valign(Gtk.Align.CENTER)
        col.append(_lab(tx.APP, "marca"))
        cabeza.append(col)
        lado.append(cabeza)

        overlay = Gtk.Overlay()
        overlay.set_hexpand(True)
        overlay.set_vexpand(True)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        col.set_hexpand(True)
        col.set_vexpand(True)

        self._lista = Gtk.ListBox()
        self._lista.add_css_class("barra-lado")
        self._lista.set_selection_mode(Gtk.SelectionMode.SINGLE)
        for clave, titulo, icono in PAGINAS_NAV:
            self._lista.append(_fila_nav(clave, titulo, icono))
        self._lista.connect("row-selected", self._al_lado)
        self._lista.connect("row-activated", lambda _l, fila: self._al_tocar_menu(fila))
        col.append(self._lista)

        hueco = Gtk.Box()
        hueco.set_vexpand(True)
        col.append(hueco)

        col.append(self._bloque_uso_gasto_nav())

        self._lista_pie = Gtk.ListBox()
        self._lista_pie.add_css_class("barra-lado")
        self._lista_pie.set_selection_mode(Gtk.SelectionMode.SINGLE)
        for clave, titulo, icono in PAGINAS_PIE:
            self._lista_pie.append(_fila_nav(clave, titulo, icono))
        self._lista_pie.connect("row-selected", self._al_lado)
        self._lista_pie.connect("row-activated", lambda *_a: self._alternar_lado(False))
        col.append(self._lista_pie)

        fondo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        fondo.set_hexpand(True)
        fondo.set_vexpand(True)
        self._indicador = Gtk.Box()
        self._indicador.add_css_class("indicador-nav")
        self._indicador.set_halign(Gtk.Align.FILL)
        self._indicador.set_valign(Gtk.Align.START)
        self._indicador.set_hexpand(True)
        try:
            self._indicador.set_can_target(False)
        except AttributeError:
            pass
        fondo.append(self._indicador)
        overlay.set_child(fondo)
        try:
            col.set_can_target(True)
        except AttributeError:
            pass
        overlay.add_overlay(col)
        self._nav_overlay = overlay
        lado.append(overlay)
        return lado

    def _bloque_uso_gasto_nav(self):
        """Fila compacta con el gasto del mes; al hacer clic abre el detalle completo."""
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        fila.add_css_class("uso-gasto-fila")
        fila.set_hexpand(True)
        tit = _lab(tx.USO_GASTO_NAV, "meta")
        tit.set_hexpand(True)
        tit.set_halign(Gtk.Align.START)
        val = _lab("—", "uso-gasto-val")
        fila.append(tit)
        fila.append(val)
        fila.set_tooltip_text(tx.VER_DETALLE_GASTO)
        try:
            fila.set_cursor_from_name("pointer")
        except Exception:
            pass
        click = Gtk.GestureClick()
        click.set_button(1)
        click.connect("pressed", lambda *_: self._abrir_detalle_gasto())
        fila.add_controller(click)

        def refrescar():
            # Corta el timer si la fila ya se mostró y salió de pantalla, o si
            # nunca llegó a mostrarse tras un par de ciclos (fila descartada).
            if fila.get_root() is None:
                fila._sin_root = getattr(fila, "_sin_root", 0) + 1
                if getattr(fila, "_visto", False) or fila._sin_root > 2:
                    return False
            else:
                fila._sin_root = 0
            fila._visto = fila.get_root() is not None or getattr(fila, "_visto", False)
            try:
                usd = gasto.unificado()["mes_p"]["total"]
            except Exception:
                usd = 0.0
            val.set_text(f"{formatear_usd(usd, 2)} USD")
            return True

        refrescar()
        GLib.timeout_add_seconds(60, refrescar)
        return fila

    def _abrir_detalle_gasto(self):
        """Abre el detalle de uso/gasto como overlay de vidrio."""
        rev = getattr(self, "_gasto_rev", None)
        if rev is None:
            try:
                self.aviso(tx.USO_GASTO_TIT)
            except Exception:
                pass
            return
        box = getattr(self, "_gasto_box", None)
        if box is not None:
            self._vaciar(box)
            try:
                box.append(self._ajustes_uso())
            except Exception as err:
                box.append(_lab(error_humano(err), "alerta", wrap=True))
        animar = self._debe_animar()
        try:
            rev.set_transition_type(
                Gtk.RevealerTransitionType.CROSSFADE if animar
                else Gtk.RevealerTransitionType.NONE
            )
        except Exception:
            pass
        try:
            rev.set_can_target(True)
        except AttributeError:
            pass
        rev.set_reveal_child(True)

    def _cerrar_gasto(self):
        rev = getattr(self, "_gasto_rev", None)
        if rev is None:
            return
        rev.set_reveal_child(False)
        try:
            rev.set_can_target(False)
        except AttributeError:
            pass

    def _armar_gasto(self):
        rev = self._revealer_overlay()
        fondo = Gtk.Box()
        fondo.add_css_class("buscar-fondo")
        fondo.set_hexpand(True)
        fondo.set_vexpand(True)
        click = Gtk.GestureClick()
        click.set_button(0)
        click.connect("pressed", lambda *_: self._cerrar_gasto())
        fondo.add_controller(click)
        ov = Gtk.Overlay()
        ov.set_hexpand(True)
        ov.set_vexpand(True)
        ov.set_child(fondo)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card.add_css_class("buscar-vidrio")
        card.add_css_class("overlay-dialogo")
        card.set_halign(Gtk.Align.CENTER)
        card.set_valign(Gtk.Align.FILL)
        card.set_margin_top(px(48))
        card.set_margin_bottom(px(48))
        card.set_halign(Gtk.Align.FILL)
        stop = Gtk.GestureClick()
        stop.set_button(0)
        stop.connect("pressed", lambda *_: True)
        card.add_controller(stop)
        cab = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        tit = _lab(tx.USO_GASTO_TIT, "titulo-seccion")
        tit.set_hexpand(True)
        cab.append(tit)
        cab.append(_boton(tx.BTN_CERRAR, "boton-ghost", self._cerrar_gasto))
        card.append(cab)
        card.append(_lab(tx.USO_GASTO_SUB, "meta", wrap=True))
        cuerpo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        cuerpo.set_hexpand(True)
        self._gasto_box = cuerpo
        # El detalle es más alto que la pantalla: scroll interno con la rueda.
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)
        scroll.set_child(cuerpo)
        card.append(scroll)
        ov.add_overlay(self._clamp_dialogo(card, px(520)))
        rev.set_child(ov)
        self._gasto_rev = rev
        return rev

    def _al_lado(self, lista, row):
        if row is None:
            return
        otra = self._lista_pie if lista is self._lista else self._lista
        if otra.get_selected_row() is not None:
            otra.unselect_all()
        if row.clave == self._pagina and self._stack.get_visible_child_name() == row.clave:
            # mostrar() ya navegó: no repetir _ir (doble trabajo al cambiar de página)
            return
        self._ir(row.clave)

    def _ir(self, clave, pestana=None):
        if self._lado_abierto:
            foco = self.get_focus()
            if foco is None or not foco.is_ancestor(self._lado):
                self._alternar_lado(False)
        seccion, pest = nav.resolver(clave)
        if pestana:
            pest = pestana
        if pest:
            self._pestana[seccion] = pest
        elif seccion in nav.PESTANAS and seccion not in self._pestana:
            self._pestana[seccion] = nav.PESTANAS[seccion][0][0]
        prev = self._pagina
        self._pagina = seccion
        if prev in GRAB_PAGINAS and seccion != prev:
            self._grab_ver(detalle=False)       # al volver a entrar se empieza por la lista
        if seccion not in GRAB_PAGINAS or seccion != prev:
            self._esc_pausar()      # sin los controles a la vista no sigue sonando
        if seccion != prev:
            self._tareas_modo_sel = False
            self._tareas_elegidas = set()
        if self._stack.get_child_by_name(seccion) is None:
            return
        if seccion in GRAB_PAGINAS and self._grab_dueno != seccion:
            self._paginas_pend = set(getattr(self, "_paginas_pend", None) or ()) | {seccion}
        self._asegurar_pagina(seccion)
        rapido = getattr(self, "_nav_teclado", False)
        kind, dur = transicion_stack(prev, seccion,
                                     reducir=rapido or not self._debe_pasar())
        if kind.startswith("slide") and ajustes.animaciones() == "suaves":
            kind = "crossfade"
        if kind == "slide-left":
            self._stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT)
        elif kind == "slide-right":
            self._stack.set_transition_type(Gtk.StackTransitionType.SLIDE_RIGHT)
        elif kind == "crossfade":
            self._stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        else:
            self._stack.set_transition_type(Gtk.StackTransitionType.NONE)
        self._stack.set_transition_duration(int(dur))
        self._stack.set_visible_child_name(seccion)
        self._aplicar_pestana(seccion)
        if prev != seccion and not rapido:
            pag = self._stack.get_child_by_name(seccion)
            self._repetir_entrada(getattr(pag, "_raiz", None))
            if seccion == "inicio" and self._inicio_animado:
                GLib.idle_add(lambda: self._lanzar_anims_inicio(True) and False)
        tit_clave = pest or seccion
        try:
            self.set_title(tx.titulo_ventana(tit_clave if tit_clave in tx.TITULO_PAGINA else seccion))
        except Exception:
            pass
        GLib.idle_add(lambda a=not rapido: self._mover_indicador(animar=a) or False)

    def _aplicar_pestana(self, seccion):
        st = self._stacks_pestana.get(seccion)
        if st is None:
            return
        pest = self._pestana.get(seccion)
        if not pest:
            return
        if seccion == "ajustes":
            self._ajustes_ir("grabaciones" if pest == "notas" else pest)
            return
        if st.get_child_by_name(pest) is not None:
            cambio = st.get_visible_child_name() != pest
            st.set_visible_child_name(pest)
            if cambio and self.get_mapped():
                hijo = st.get_visible_child()
                self._repetir_entrada(getattr(hijo, "_raiz", hijo)
                                      if isinstance(getattr(hijo, "_raiz", hijo), Gtk.Box) else None)
        chips = getattr(self, f"_chips_{seccion}", None)
        if chips:
            for clave, btn in chips:
                if clave == pest:
                    btn.add_css_class("activo")
                else:
                    btn.remove_css_class("activo")
        if seccion == "agenda" and getattr(self, "_acc_cal", None) is not None:
            self._acc_cal.set_visible(pest == "calendario")

    def _mover_indicador(self, animar=True):
        ind = getattr(self, "_indicador", None)
        overlay = getattr(self, "_nav_overlay", None)
        if ind is None or overlay is None:
            return False
        row = self._lista.get_selected_row() or self._lista_pie.get_selected_row()
        if row is None:
            return False
        try:
            ok, rect = row.compute_bounds(overlay)
        except Exception:
            return False
        if not ok or rect is None:
            return False
        y = float(rect.get_y())
        h = float(rect.get_height())
        if h <= 1:
            return False
        ind.set_size_request(-1, int(round(h)))
        y0 = float(ind.get_margin_top() or 0)
        if (not animar) or (not self._ind_listo) or (not self._debe_animar()):
            ind.set_margin_top(int(round(y)))
            self._ind_listo = True
            return False
        self._ind_listo = True
        self._animar(ind, y0, y, INDICADOR_MS,
                     lambda v: ind.set_margin_top(int(round(v))),
                     easing=Adw.Easing.EASE_OUT_CUBIC)
        return False

    def mostrar(self, clave, pestana=None):
        """Cambia de sección (y pestaña). Acepta claves viejas (tareas, historial, llamadas…)."""
        seccion, pest = nav.resolver(clave)
        if pestana:
            pest = pestana
        if seccion == "ajustes" and pest == "notas":
            pest = "grabaciones"
        self._ir(clave if not pestana else seccion, pestana=pest)
        for lista in (self._lista, self._lista_pie):
            i = 0
            while True:
                row = lista.get_row_at_index(i)
                if row is None:
                    break
                if getattr(row, "clave", None) == seccion:
                    lista.select_row(row)
                    row.grab_focus()
                    GLib.idle_add(lambda: self._mover_indicador() or False)
                    return
                i += 1

    def _a_prueba_de_fallas(self, donde, armar, reintentar):
        """Lo que arma `armar` o, si falla, un aviso con «Reintentar»: un error en una página no vacía la ventana."""
        try:
            return armar()
        except Exception:
            if paths.es_test() and not getattr(self, "_probar_fallas", False):
                raise               # en los tests un error de página tiene que verse
            errores.anotar(donde)
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(12))
        caja.add_css_class("pagina")
        caja.set_valign(Gtk.Align.CENTER)
        caja.append(self._vacio_amigable(tx.PAGINA_FALLO, tx.PAGINA_FALLO_DET))
        b = _boton(tx.PAGINA_REINTENTAR, "boton-vidrio", reintentar)
        b.set_halign(Gtk.Align.CENTER)
        caja.append(b)
        return caja

    @staticmethod
    def _soltar_listas(w):
        """Sin nada elegido antes de descartar una página: al liberar una lista con una fila elegida GTK avisa
        «row-selected» a una función que Python ya soltó y se cae la app entera (SIGSEGV)."""
        if isinstance(w, Gtk.ListBox):
            w.set_selection_mode(Gtk.SelectionMode.NONE)
        hijo = w.get_first_child()
        while hijo is not None:
            Ventana._soltar_listas(hijo)
            hijo = hijo.get_next_sibling()

    def _construir_pagina(self, clave):
        return self._a_prueba_de_fallas(f"página {clave}", lambda: self._armar_pagina(clave), self._recargar)

    def _armar_pagina(self, clave):
        return {
            "inicio": self._pag_inicio, "lexa": self._pag_lexa,
            "agenda": self._pag_agenda, "grabaciones": self._pag_grabaciones,
            "notas": lambda: self._pag_grabaciones("notas"),
            "dictado": self._pag_dictado, "ajustes": self._pag_ajustes,
        }[clave]()

    def _asegurar_pagina(self, clave):
        """Construye una página pendiente (perezosa) justo antes de mostrarla."""
        pend = getattr(self, "_paginas_pend", None)
        armada = getattr(self, "_precargadas", {}).pop(clave, None)
        if armada is not None and pend is not None and time.monotonic() - armada > PRECARGA_VALE_S:
            pend.add(clave)         # se armó hace rato: de nuevo, con los datos de ahora
        if not pend or clave not in pend:
            return
        pend.discard(clave)
        vieja = self._stack.get_child_by_name(clave)
        if vieja is not None:
            self._soltar_listas(vieja)
            self._stack.remove(vieja)
        with perf.medir(f"primera visita: {clave}", "NAV"):
            nueva = self._construir_pagina(clave)
        self._stack.add_named(nueva, clave)

    def _precargar_paginas(self):
        """Arma las páginas de a una, con la ventana quieta, para que la primera visita sea inmediata.

        Conversaciones y Notas comparten sus piezas: con una de ellas a la vista no se toca la otra."""
        if not self.get_mapped() or self._pagina in GRAB_PAGINAS:
            return False
        pend = getattr(self, "_paginas_pend", None) or ()
        clave = next((c for c in ("lexa", "agenda", "grabaciones", "dictado", "ajustes") if c in pend), None)
        if clave is None:
            return False
        self._asegurar_pagina(clave)
        self._precargadas[clave] = time.monotonic()
        GLib.timeout_add(PRECARGA_PAUSA_MS, self._precargar_paginas, priority=GLib.PRIORITY_LOW)
        return False

    def _recargar(self):
        self._precargadas = {}
        foco = self.get_focus()
        en_contenido = foco is not None and foco.is_ancestor(self._stack)
        self._stack.set_transition_type(Gtk.StackTransitionType.NONE)
        self._stack.set_transition_duration(0)
        visible = self._pagina
        pest = dict(self._pestana)
        self._stacks_pestana = {}
        # Reconstruir manda el scroll arriba: se guarda para restaurarlo después.
        scroll_val = 0.0
        try:
            sw_vis = self._scroll_de(self._stack.get_child_by_name(visible))
            if sw_vis is not None:
                scroll_val = sw_vis.get_vadjustment().get_value()
        except Exception:
            scroll_val = 0.0
        for clave, _t in PAGINAS:
            vieja = self._stack.get_child_by_name(clave)
            if vieja is not None:
                self._soltar_listas(vieja)
                self._stack.remove(vieja)
        # Solo se construye la página a la vista; el resto, al navegar a ella (_asegurar_pagina).
        self._paginas_pend = set()
        for clave, _t in PAGINAS:
            if clave == visible:
                self._stack.add_named(self._construir_pagina(clave), clave)
            else:
                self._stack.add_named(Gtk.Box(), clave)
                self._paginas_pend.add(clave)
        self._pestana.update(pest)
        # Sin la pestaña, tildar una tarea en Agenda › Tareas te devolvía a Calendario.
        self.mostrar(visible, pestana=pest.get(visible))
        if en_contenido:
            self._foco_a_contenido()
        if scroll_val > 0:
            def _restaurar(v=scroll_val, pag=visible):
                try:
                    sw = self._scroll_de(self._stack.get_child_by_name(pag))
                    if sw is not None:
                        adj = sw.get_vadjustment()
                        adj.set_value(min(v, max(0.0, adj.get_upper() - adj.get_page_size())))
                except Exception:
                    pass
                return False
            GLib.idle_add(_restaurar)
            GLib.timeout_add(120, _restaurar)

    @staticmethod
    def _scroll_de(w):
        """El ScrolledWindow de una página (ella misma o el primero que contiene)."""
        if w is None:
            return None
        if isinstance(w, Gtk.ScrolledWindow):
            return w
        hijo = w.get_first_child()
        while hijo is not None:
            r = Ventana._scroll_de(hijo)
            if r is not None:
                return r
            hijo = hijo.get_next_sibling()
        return None

    def _scroll(self, hijo):
        sw = Desplazable()
        sw.add_css_class("pagina")
        # AUTOMATIC también a lo ancho: si la ventana queda más angosta que la página (Sway en mosaico, pantallas
        # chicas) se desplaza en vez de cortarse a la derecha (y con ella el botón «Actualizar» del aviso).
        sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        try:
            sw.set_propagate_natural_width(False)
        except AttributeError:
            pass
        hijo.set_hexpand(True)
        hijo.set_halign(Gtk.Align.FILL)
        hijo.set_size_request(0, -1)
        clamp = Adw.Clamp()
        clamp.add_css_class("contenido-lexa")
        # PX: sin esto Adw 1.4+ usa SP y CONTENIDO_MAX no limita en pantallas anchas.
        try:
            clamp.set_unit(Adw.LengthUnit.PX)
        except (AttributeError, TypeError):
            pass
        clamp.set_maximum_size(CONTENIDO_MAX)
        clamp.set_tightening_threshold(CONTENIDO_MAX)
        clamp.set_hexpand(True)
        clamp.set_halign(Gtk.Align.FILL)
        clamp.set_size_request(0, -1)
        clamp.set_child(hijo)
        sw.set_child(clamp)
        sw.set_vexpand(True)
        sw.set_hexpand(True)
        sw._raiz = hijo
        return sw

    def _repetir_entrada(self, caja):
        """Reinicia la entrada escalonada de los hijos de `caja` (sube y aparece).

        Alterna entra-bloque / entra-bloque-b (mismo movimiento, otro nombre de
        animación): GTK reinicia al cambiar de nombre y no hay parpadeo.
        """
        if caja is None or not self._debe_animar():
            return
        hijo, i = caja.get_first_child(), 0
        while hijo is not None:
            if hijo.get_visible():
                b = bool(getattr(hijo, "_entra_b", False))
                hijo.remove_css_class("entra-bloque-b" if b else "entra-bloque")
                hijo._entra_b = not b
                hijo.add_css_class("entra-bloque-b" if not b else "entra-bloque")
                for k in range(1, 7):
                    hijo.remove_css_class(f"entra-d{k}")
                hijo.add_css_class(f"entra-d{min(i, 6)}")
                i += 1
            hijo = hijo.get_next_sibling()

    def _cabecera_pagina(self, clave, sub=None):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box.set_hexpand(True)
        box.set_size_request(0, -1)
        box.append(_lab(tx.TITULO_PAGINA.get(clave) or clave, "titulo-pagina"))
        if (sub or "").strip():
            box.append(_lab(sub.strip(), "sub-pagina", wrap=True))
        return box

    def _switcher_vidrio(self, seccion, pestanas):
        """Chips de vidrio para pestañas internas (Agenda / Dictado)."""
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        fila.add_css_class("switcher-vidrio")
        chips = []
        activa = self._pestana.get(seccion) or (pestanas[0][0] if pestanas else None)
        self._pestana[seccion] = activa

        def ir(clave):
            self._pestana[seccion] = clave
            self._aplicar_pestana(seccion)
            try:
                self.set_title(tx.titulo_ventana(clave))
            except Exception:
                pass

        for clave, titulo in pestanas:
            b = Gtk.Button(label=titulo)
            b.add_css_class("chip")
            if clave == activa:
                b.add_css_class("activo")
            try:
                b.set_cursor_from_name("pointer")
            except Exception:
                pass
            b.connect("clicked", lambda *_a, c=clave: ir(c))
            _marcar_accion(b, lambda c=clave: ir(c))
            fila.append(b)
            chips.append((clave, b))
        setattr(self, f"_chips_{seccion}", chips)
        return fila

    def _pagina_con_pestanas(self, seccion, sub, builders, franja=None):
        """builders: [(clave, titulo_ui, callable→widget), …]."""
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_BLOQUES)
        root.add_css_class("pagina")
        root.add_css_class("pagina-justa")
        root.append(self._cabecera_pagina(seccion, sub))
        for parte in franja or ():
            root.append(parte)
        pestanas = [(c, t) for c, t, _b in builders]
        stack = Gtk.Stack()
        stack.set_hexpand(True)
        stack.set_vexpand(True)
        # Solo la página visible manda el ancho: una página ancha no recorta las demás.
        stack.set_hhomogeneous(False)
        stack.set_vhomogeneous(False)
        stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        stack.set_transition_duration(140 if self._debe_pasar() else 0)
        self._acc_cal = None
        for clave, _t, builder in builders:
            w = self._a_prueba_de_fallas(f"{seccion}/{clave}", builder, self._recargar)
            stack.add_named(w, clave)
        sw = self._switcher_vidrio(seccion, pestanas)
        acc_w = self._acc_cal if seccion == "agenda" else None
        if acc_w is not None:
            # Pestañas a la izquierda y acciones a la derecha; si no entran, una debajo de la otra.
            sw.set_hexpand(True)
            acc_w.set_halign(Gtk.Align.END)
            acc_w.set_hexpand(True)
            root.append(self._par(sw, acc_w, homogeneo=False, sep=10))
            for w in (sw, acc_w):             # _par los estira al alto del otro
                w.set_valign(Gtk.Align.CENTER)
        else:
            root.append(sw)
        self._stacks_pestana[seccion] = stack
        root.append(stack)
        self._aplicar_pestana(seccion)
        return root

    def _pag_agenda(self):
        if "agenda" not in self._pestana:
            self._pestana["agenda"] = "calendario"
        pag = self._pagina_con_pestanas(
            "agenda",
            tx.AGENDA_SUB,
            (
                ("calendario", tx.AJUSTES_CAT_CAL, lambda: self._pag_calendario(embebido=True)),
                ("tareas", tx.HOY_TAREAS, lambda: self._pag_tareas(embebido=True)),
            ),
            franja=self._franja_agenda(),
        )
        if not getattr(self, "_agenda_animada", False) and self._debe_animar():
            self._agenda_animada = True
            self._entrada_bloques(pag)
        return self._scroll(pag)

    def _franja_agenda(self):
        """Hoy de un vistazo: el día en una frase, lo próximo y cuatro números."""
        try:
            evs = sorted(agenda.eventos_hoy(), key=lambda e: e["start"])
        except Exception:
            evs = []
        try:
            pend = tareas.pendientes_hoy(n=200)
            hechas = tareas.hechas_hoy()
        except Exception:
            pend, hechas = [], 0
        ahora = datetime.datetime.now().astimezone()
        venc = len(tareas.vencidas_de(pend))
        total = len(pend) + hechas
        hoy_d = ahora.date()
        sem = [0] * 7
        try:
            d0 = datetime.datetime.combine(hoy_d, datetime.time(), tzinfo=ahora.tzinfo)
            for e in agenda.eventos(desde=d0, hasta=d0 + datetime.timedelta(days=7), ahora=ahora):
                k = (e["start"].date() - hoy_d).days
                if 0 <= k < 7:
                    sem[k] += 1
        except Exception:
            sem = [0] * 7

        # Los de todo el día no terminan a una hora: cuentan como que faltan.
        pasaron = sum(1 for e in evs if not e.get("todo_el_dia") and e.get("end") and e["end"] <= ahora)
        quedan = len(evs) - pasaron
        prox = next((e for e in evs if not e.get("todo_el_dia") and e["start"] > ahora), None)
        detalle = (tx.FRASE_LO_PROXIMO.format(
            titulo=truncar(hoy.sin_emoji(prox.get("titulo")) or tx.EVENTO, 60),
            hora=formatear_hora(prox["start"].isoformat())) if prox is not None
            else tx.HOY_NADA_MAS if evs else tx.HOY_NADA_AGENDADO)
        heroe = self._heroe(tx.frase_dia(len(evs), len(pend)), detalle, ejemplos=tx.EJEMPLOS_AGENDA)
        numeros = self._tarjetas_numero((
            (tx.KPI_EVENTOS_HOY, len(evs), str, tx.quedan_n(quedan) if evs else tx.HOY_NADA_AGENDADO,
             self._barrita(pasaron, len(evs)), ""),
            (tx.KPI_TAREAS_HOY, len(pend), str, tx.vencidas_n(venc) if venc else tx.AL_DIA,
             self._mini(self._tareas_por_dia(hoy_d)), "delta-baja" if venc else ""),
            (tx.KPI_HECHAS_HOY, hechas, str, tx.DE_TOTAL_DIA.format(total=total) if total else tx.SIN_TAREAS_AUN,
             self._barrita(hechas, total), ""),
            (tx.PROXIMOS_7, sum(sem), str, tx.EVENTOS_POR_DIA, self._mini(sem), ""),
        ))
        return heroe, _de_a_dos(numeros, SEPARACION_BLOQUES)

    @staticmethod
    def _tareas_por_dia(desde):
        """Cuántas tareas vencen cada uno de los próximos 7 días."""
        por = [0] * 7
        try:
            for t in tareas.listar(filtro="pendientes"):
                try:
                    k = (datetime.date.fromisoformat(str(t.get("vencimiento") or "")[:10]) - desde).days
                except ValueError:
                    continue
                if 0 <= k < 7:
                    por[k] += 1
        except Exception:
            return []
        return por

    def _periodo(self):
        p = ajustes.leer("periodo_numeros")
        return p if p in periodos.PERIODOS else "semana"

    def _bloque_numeros(self, armar, firma=None):
        """Cuatro números con su selector Hoy · Semana · Mes. Se rehacen solos cuando entran datos o cambia la hora."""
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(8))
        cab = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        tit = _lab(tx.TUS_NUMEROS, "titulo-seccion")
        tit.set_hexpand(True)
        tit.set_valign(Gtk.Align.CENTER)
        cab.append(tit)
        cuerpo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        caja.append(cab)
        caja.append(cuerpo)
        st = {"p": None, "firma": None, "seg": None}

        def ver():
            ahora = periodos.ahora()
            return ((ahora.date(), ahora.hour, firma() if firma else None))

        def pintar():
            p = self._periodo()
            st["firma"] = ver()
            while cuerpo.get_first_child() is not None:
                cuerpo.remove(cuerpo.get_first_child())
            cuerpo.append(_de_a_dos(self._tarjetas_numero(armar(p)), SEPARACION_BLOQUES))
            st["p"] = p

        def elegir(p):
            ajustes.guardar("periodo_numeros", p)
            pintar()

        def selector():
            if st["seg"] is not None:
                cab.remove(st["seg"])
            st["seg"] = self._segmento(tuple((p, tx.PERIODO[p]) for p in periodos.PERIODOS), self._periodo(), elegir)
            st["seg"].set_valign(Gtk.Align.CENTER)
            cab.append(st["seg"])

        def al_mostrarse(*_a):
            if self._periodo() != st["p"]:      # se eligió otro en otra página
                selector()
                pintar()
            elif ver() != st["firma"]:
                pintar()

        def cada_tanto():
            if caja.get_root() is None:
                return False
            if caja.get_mapped() and ver() != st["firma"]:
                pintar()
            return True

        selector()
        pintar()
        caja._pintar = pintar
        caja.connect("map", al_mostrarse)
        GLib.timeout_add_seconds(20, cada_tanto)
        return caja

    @staticmethod
    def _contra_antes(p, n, antes, si_no):
        """(«+20 % vs semana pasada», su color). Sin nada con qué comparar, va la aclaración de siempre."""
        if not antes or n == antes:
            return si_no, ""
        d = int(round(100.0 * (n - antes) / antes))
        cifra = miles(abs(n - antes)) if abs(d) > 300 or not d else f"{abs(d)} %"
        return (tx.VS_PERIODO[p].format(signo="+" if n > antes else "−", cifra=cifra),
                "delta-sube" if n > antes else "delta-baja")

    def _firma_numeros(self):
        return (_firma_archivo(paths.estadisticas_path()), _firma_archivo(paths.voz_log()))

    def _tarjeta_ahorro(self, d):
        """Tiempo ahorrado: la duración real de cada audio; lo que no se midió va al ritmo real de la persona (≈)."""
        m = d["minutos_ahorrados"]
        if m is None:
            sub = tx.AHORRO_SIN_MEDIR if d["dictados"] else tx.SIN_DICTADOS
            return (tx.KPI_TIEMPO_CORTO, None, str, sub, None, "")
        aprox = d["medidos"] < d["dictados"] and d["ritmo"]
        sub = (tx.AHORRO_RITMO.format(n=int(round(d["ritmo"]))) if aprox
               else tx.AHORRO_DET.format(n=estadisticas.ESCRIBIR_PPM))
        return (tx.KPI_TIEMPO_CORTO, int(m),
                lambda v: ("≈ " if aprox else "") + (" ".join(tiempo_ahorrado(v)) if m >= 1 else "< 1 min"),
                sub, self._mini(d["serie_ahorro"]), "")

    def _franja_dictado(self):
        """Con qué tecla se dicta y cuatro números de lo dictado."""
        def armar(p):
            d = estadisticas.del_periodo(p)
            sub, color = self._contra_antes(p, d["palabras"], d["palabras_antes"], tx.PERIODO_LARGO[p])
            app, n_app = d["app"] or ("", 0)
            return (
                (tx.KPI_PALABRAS_DICT, d["palabras"], miles, sub, self._mini(d["serie"]), color),
                (tx.KPI_DICTADOS, d["dictados"], miles,
                 tx.PALABRAS_CADA_UNO.format(n=miles(round(d["palabras"] / d["dictados"]))) if d["dictados"] else tx.SIN_DICTADOS,
                 self._mini(d["serie_dictados"]), ""),
                self._tarjeta_ahorro(d),
                (tx.KPI_APP, (app[:1].upper() + app[1:]) or None, str,
                 tx.PALABRAS_N.format(n=miles(n_app)) if app else tx.SIN_DICTADOS,
                 self._barrita(n_app, d["palabras"]), ""),
            )
        heroe = self._heroe(tx.DICTAR_TECLA.format(tecla=arranque.teclas_dictado()[0]), tx.TECLAS_DICTAR_SUB)
        return heroe, self._bloque_numeros(armar, self._firma_numeros)

    def _pag_dictado(self):
        if "dictado" not in self._pestana:
            self._pestana["dictado"] = "historial"
        pag = self._pagina_con_pestanas(
            "dictado",
            tx.DICTADO_SUB,
            (
                ("historial", tx.TITULO_PAGINA["historial"],
                 lambda: self._pag_historial(embebido=True)),
                ("diccionario", tx.TITULO_PAGINA["diccionario"],
                 lambda: self._pag_diccionario(embebido=True)),
                ("snippets", tx.TITULO_PAGINA["snippets"],
                 lambda: self._pag_snippets(embebido=True)),
                ("estilos", tx.TITULO_PAGINA["estilos"],
                 lambda: self._pag_estilos(embebido=True)),
            ),
            franja=self._franja_dictado(),
        )
        return self._scroll(pag)
    def _scroll_al_fondo(self, w):
        try:
            if isinstance(w, Gtk.ScrolledWindow):
                adj = w.get_vadjustment()
                if adj is not None:
                    lo = max(0.0, float(adj.get_upper() or 0) - float(adj.get_page_size() or 0))
                    adj.set_value(lo)
        except Exception:
            pass
        hijo = None
        try:
            hijo = w.get_first_child()
        except Exception:
            hijo = None
        while hijo is not None:
            self._scroll_al_fondo(hijo)
            try:
                hijo = hijo.get_next_sibling()
            except Exception:
                break

    def _scroll_al_tope(self, w):
        try:
            if isinstance(w, Gtk.ScrolledWindow):
                adj = w.get_vadjustment()
                if adj is not None:
                    adj.set_value(0)
        except Exception:
            pass
        hijo = None
        try:
            hijo = w.get_first_child()
        except Exception:
            hijo = None
        while hijo is not None:
            self._scroll_al_tope(hijo)
            try:
                hijo = hijo.get_next_sibling()
            except Exception:
                break

    def _capturar_uno(self, dest, nombre):
        we = (os.environ.get("FLOW_LEXA_ANCHO") or "").strip()
        he = (os.environ.get("FLOW_LEXA_ALTO") or "").strip()
        if we.isdigit() and not getattr(self, "_cap_sized", False):
            self._cap_sized = True
            w = int(we)
            h = int(he) if he.isdigit() else 980
            try:
                self.set_default_size(w, h)
                self.set_size_request(w, h)
                self.allocate(w, h, -1, None)
            except Exception:
                pass
            GLib.timeout_add(280, lambda: self._capturar_uno(dest, nombre) or False)
            return False
        if not getattr(self, "_cap_tope", False):
            self._cap_tope = True
            try:
                self.set_focus(None)
            except Exception:
                pass
            if os.environ.get("FLOW_LEXA_TAREAS_DETALLE") == "1":
                self._scroll_al_fondo(self)
            else:
                self._scroll_al_tope(self)
            GLib.timeout_add(160, lambda: self._capturar_uno(dest, nombre) or False)
            return False
        dest = Path(dest)
        dest.mkdir(parents=True, exist_ok=True)
        path = dest / nombre
        try:
            self.set_focus(None)
            if os.environ.get("FLOW_LEXA_TAREAS_DETALLE") == "1":
                self._scroll_al_fondo(self)
            else:
                self._scroll_al_tope(self)
        except Exception:
            pass
        self._shot_ventana(path, usar_grim=False)
        if not path.is_file() or path.stat().st_size < 800:
            self._shot_ventana(path, usar_grim=True)
        try:
            self.close()
        except Exception:
            pass
        app = self.get_application()
        if app is not None:
            GLib.idle_add(app.quit)
        return False

    def _bin_flow(self):
        return Path(__file__).resolve().parent.parent / "bin" / "flow-lexa"

    def _texto_btn_grabar(self, grabando=None):
        if grabando is None:
            grabando = bool(self._grabando)
        if grabando:
            return tx.GRAB_TERMINAR
        return tx.BTN_GRABAR

    def _boton_grabar(self):
        b = Gtk.Button()
        b.add_css_class("boton-principal")
        b.set_halign(Gtk.Align.END)
        b.set_valign(Gtk.Align.CENTER)
        b.set_hexpand(False)
        b.set_tooltip_text(tx.TIP_GRABAR)
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        fila.set_halign(Gtk.Align.CENTER)
        fila.set_valign(Gtk.Align.CENTER)
        fila.set_hexpand(False)
        punto = Gtk.Box()
        punto.add_css_class("punto-rojo")
        if self._grabando:
            punto.add_css_class("pulso")
        punto.set_halign(Gtk.Align.CENTER)
        punto.set_valign(Gtk.Align.CENTER)
        fila.append(punto)
        self._punto_grabar = punto
        lab = Gtk.Label(label=self._texto_btn_grabar())
        lab.set_valign(Gtk.Align.CENTER)
        lab.set_xalign(0.5)
        fila.append(lab)
        b.set_child(fila)
        b.connect("clicked", lambda *_: self._al_grabar())
        _marcar_accion(b, self._al_grabar)
        try:
            b.set_cursor_from_name("pointer")
        except Exception:
            pass
        self._lab_grabar = lab
        return b

    def _shot_ventana(self, path, usar_grim=False):
        import json
        import subprocess
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        w, h = int(self.get_width() or 0), int(self.get_height() or 0)
        if w < 40 or h < 40:
            w, h = 1200, 800
        we = (os.environ.get("FLOW_LEXA_ANCHO") or "").strip()
        he = (os.environ.get("FLOW_LEXA_ALTO") or "").strip()
        if we.isdigit():
            w = int(we)
        if he.isdigit():
            h = int(he)
        if not usar_grim:
            try:
                paintable = Gtk.WidgetPaintable.new(self)
                snapshot = Gtk.Snapshot()
                paintable.snapshot(snapshot, float(w), float(h))
                node = snapshot.to_node()
                native = self.get_native()
                renderer = native.get_renderer() if native is not None else None
                if node is not None and renderer is not None:
                    rect = Graphene.Rect().init(0, 0, float(w), float(h))
                    tex = renderer.render_texture(node, rect)
                    tex.save_to_png(str(path))
                    if path.is_file() and path.stat().st_size > 1000:
                        return True
            except Exception:
                pass
        if os.environ.get("FLOW_LEXA_TEST") == "1":
            return path.is_file() and path.stat().st_size > 800
        geo = None
        env = os.environ.copy()
        real_run = os.environ.get("FLOW_LEXA_GRIM_RUNTIME")
        if real_run:
            env["XDG_RUNTIME_DIR"] = real_run
        try:
            r = subprocess.run(
                ["hyprctl", "clients", "-j"],
                capture_output=True, text=True, timeout=4, check=False, env=env,
            )
            for c in json.loads(r.stdout or "[]"):
                cls = str(c.get("class") or "")
                if cls in ("ar.lexa.flow", "flow-lexa"):
                    at, size = c.get("at") or [0, 0], c.get("size") or [0, 0]
                    geo = f"{int(at[0])},{int(at[1])} {int(size[0])}x{int(size[1])}"
                    break
        except Exception:
            geo = None
        cmd = ["grim"]
        if geo:
            cmd += ["-g", geo]
        cmd.append(str(path))
        try:
            subprocess.run(cmd, timeout=8, check=False, env=env)
        except Exception:
            pass
        return path.is_file()

    def _capturar_ventana(self, dest):
        dest = Path(dest)
        dest.mkdir(parents=True, exist_ok=True)
        self._shot_ventana(dest / "llamadas-cerebro.png", usar_grim=False)
        self._abrir_menu_captura()
        GLib.timeout_add(700, self._capturar_ventana_menu, dest)
        return False

    def _capturar_ventana_menu(self, dest):
        self._shot_ventana(Path(dest) / "llamadas-menu.png", usar_grim=True)
        try:
            self.close()
        except Exception:
            pass
        app = self.get_application()
        if app is not None:
            GLib.idle_add(app.quit)
        return False

    def _abrir_menu_captura(self):
        combo = getattr(self, "_combo_captura", None)
        if combo is None:
            return False
        pop = None
        try:
            pop = combo.get_popover()
        except Exception:
            pop = None
        if pop is None:
            w = combo.get_first_child()
            while w is not None:
                if isinstance(w, Gtk.Popover):
                    pop = w
                    break
                w = w.get_next_sibling()
        if pop is not None:
            try:
                pop.popup()
            except Exception:
                pass
        return False

    def _aviso_export(self, r):
        if not r or not r.get("ok"):
            self.aviso((r or {}).get("aviso") or tx.NO_PUDE_GUARDAR)
            return
        dest = r["path"]
        self.aviso(
            tx.GUARDADO,
            check=True,
            acciones=(
                (tx.BTN_ABRIR, lambda p=dest: exportar.abrir(p)),
                (tx.MOSTRAR_CARPETA, lambda p=dest: exportar.mostrar_carpeta(p)),
            ),
        )

    def _al_grabar(self):
        if grabador.esta_grabando():
            grabador.pedir_detener()
            self.aviso(tx.DETENIENDO)
            return
        try:
            libre = grabador.espacio_libre()
        except Exception:
            libre = grabador.AVISO_LIBRE
        if libre < grabador.STOP_LIBRE:
            self.aviso(tx.SIN_DISCO)
            return
        if libre < grabador.AVISO_LIBRE:
            self.aviso(tx.POCO_DISCO)
        reintentar = (tx.GRAB_REINTENTAR, self._al_grabar)
        ok_mic, aviso_mic = modo_audio.puede_tomar(modo_audio.MODO_LLAMADA)
        if not ok_mic:
            self.aviso(aviso_mic or tx.GRAB_MIC_OCUPADO, acciones=[reintentar])
            return
        if estado_sistema.chequear_microfono()["estado"] == estado_sistema.MAL:
            self.aviso(tx.GRAB_MIC_NO, acciones=[
                (tx.GRAB_REVISAR_MIC, lambda: self.mostrar("ajustes", pestana="sistema")), reintentar])
            return
        self._esc_pausar()          # que la grabación nueva no se lleve el audio de la vieja
        binario = self._bin_flow()
        env = os.environ.copy()
        try:
            import subprocess
            subprocess.Popen(
                [sys.executable, str(binario), "grabar"],
                cwd=str(binario.parent.parent),
                start_new_session=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=env,
            )
        except OSError as err:
            self.aviso(error_humano(err) if str(err) else tx.NO_PUDE_GRABAR)
            return
        self._grabando = True
        if self._lab_grabar is not None:
            self._lab_grabar.set_text(self._texto_btn_grabar(True))
        if self._punto_grabar is not None:
            self._punto_grabar.add_css_class("pulso")
        self.aviso(tx.GRABANDO_AVISO)

    def _procesando_ahora(self):
        try:
            return tuple(llamadas.en_proceso_ligero())
        except Exception:
            return ()

    def _refrescar_estado_lexa(self):
        lab = getattr(self, "_lab_estado_lexa", None)
        punto = getattr(self, "_punto_estado", None)
        if lab is None:
            return
        # Corre cada 400 ms: solo vale la pena con la página Lexa a la vista.
        if not self.get_visible() or self._stack.get_visible_child_name() != "lexa":
            return
        est = lexa.estado()
        try:
            lab.set_text(est["texto"])
        except Exception:
            pass
        extras = getattr(self, "_labs_estado_lexa", []) or []
        if len(extras) >= 1:
            try:
                extras[0].set_text((est.get("mic_txt") or "").capitalize())
            except Exception:
                pass
        arr = getattr(self, "_btn_arreglar_lexa", None)
        if arr is not None:
            arr.set_visible(est["clave"] == "inactivo" or not est.get("microfono"))
        orbe = getattr(self, "_orbe_lexa", None)
        if orbe is not None:
            orbe.set_estado(est["clave"])
        onda = getattr(self, "_onda_lexa", None)
        if onda is not None:
            onda.set_visible(est["clave"] == "escuchando")
        if punto is None:
            return
        for c in ("activo", "escuchando", "inactivo"):
            punto.remove_css_class(c)
        punto.add_css_class(est["clave"])

    def _actualizar_ui_grabacion(self, ahora):
        if self._lab_grabar is not None:
            self._lab_grabar.set_text(self._texto_btn_grabar(ahora))
        if self._punto_grabar is not None:
            if ahora:
                self._punto_grabar.add_css_class("pulso")
            else:
                self._punto_grabar.remove_css_class("pulso")
        libres = getattr(self, "_acciones_libres", None)
        franja = getattr(self, "_franja_grabando", None)
        if libres is not None:
            libres.set_visible(not ahora)
        if franja is not None:
            franja.set_visible(bool(ahora))
        if not ahora:
            self._t0_grab = None
            return
        if self._t0_grab is None:
            self._t0_grab = time.monotonic()
        lab_t = getattr(self, "_lab_grab_tiempo", None)
        if lab_t is not None:
            # El reloj sale de la sesión (el mismo que usa Marcar); si no se puede leer, desde que se vio grabar.
            try:
                from flow_lexa import marcas
                seg = marcas.segundos_desde_inicio(grabador.leer_sesion())
            except Exception:
                seg = None
            if seg is None:
                seg = time.monotonic() - self._t0_grab
            seg = max(0, int(seg))
            lab_t.set_text(tx.GRABANDO_MARCA.format(marca=reproductor.reloj(seg)))
        barra = getattr(self, "_barra_nivel", None)
        if barra is not None:
            nivel = min(1.0, max(0.0, float(grabador.nivel_mic_vivo() or 0.0)))
            barra.set_size_request(int(px(8) + nivel * px(112)), -1)

    def _refresco_vivo(self):
        """Dictado y Grabaciones muestran lo nuevo al instante, solo si están a la vista."""
        if not self.get_visible():
            return
        if self._pagina == "dictado" and getattr(self, "_hist_card", None) is not None:
            try:
                st = historial.historial_path().stat()
                firma = (st.st_mtime_ns, st.st_size)
            except OSError:
                firma = None
            if firma != getattr(self, "_firma_hist", None):
                self._firma_hist = firma
                self._llenar_hist()
        elif self._pagina in GRAB_PAGINAS and getattr(self, "_lista_llamadas", None) is not None:
            firma = llamadas.firma_lista()
            previa = getattr(self, "_firma_llamadas", None)
            self._firma_llamadas = firma
            if previa is not None and firma != previa:
                self._llenar_lista_llamadas()

    def _tick_grabacion(self):
        # Ventana oculta: nada que pintar; comprobamos cada ~2 s (5 ticks) por si arranca/termina algo.
        if not self.get_visible():
            self._tick_oculto = (getattr(self, "_tick_oculto", 0) + 1) % 5
            if self._tick_oculto:
                return True
        else:
            self._tick_oculto = 0
        self._refrescar_estado_lexa()
        try:
            self._barra.refrescar()
            self._barra_inicio.refrescar()
        except Exception:
            pass
        self._refresco_vivo()
        ahora = grabador.esta_grabando()
        if ahora and self._esc is not None and self._esc.sonando():
            self._esc_pausar()
            self.aviso(tx.ESCUCHAR_CORTADO_GRAB)
        proc = self._procesando_ahora()
        firma = (ahora, proc)
        if self._tick_firma is None:
            self._tick_firma = firma
            self._grabando = ahora
            self._actualizar_ui_grabacion(ahora)
            if proc:
                self._lid_proceso = proc[0][0]
                self._llamada_sel = self._lid_proceso
            return True
        if firma == self._tick_firma:
            if ahora:
                self._actualizar_ui_grabacion(True)
            from flow_lexa.transcribir import texto_progreso
            prog = texto_progreso()
            if prog and prog != self._tick_msg and proc:
                self.aviso(prog)
                self._tick_msg = prog
            return True
        prev_ahora = self._grabando
        prev_proc = () if self._tick_firma is None else self._tick_firma[1]
        self._grabando = ahora
        self._tick_firma = firma
        self._actualizar_ui_grabacion(ahora)
        if proc:
            self._lid_proceso = proc[0][0]
            self._seleccionar_grabacion(self._lid_proceso)
            est = proc[0][1]
            from flow_lexa.transcribir import texto_progreso
            prog = texto_progreso()
            if est == "transcribiendo":
                msg = prog or tx.TRANSCRIBIENDO
            elif est == "resumiendo":
                msg = tx.LEXA_RESUMIENDO
            else:
                msg = ""
            if msg and msg != self._tick_msg:
                self.aviso(msg)
                self._tick_msg = msg
        elif prev_proc:
            lid = self._lid_proceso
            if lid:
                self._seleccionar_grabacion(lid)
            self.aviso(tx.GRABACION_LISTA, check=True)
            self._tick_msg = ""
        elif prev_ahora and not ahora:
            self.aviso(tx.LLAMADA_GUARDADA, check=True)
            self._tick_msg = ""
        visible = self._pagina
        self._recargar()
        self.mostrar(visible)
        return True

    def _seleccionar_grabacion(self, lid):
        """Marca la grabación en la lista, si es de la página que está armada (llamadas o notas)."""
        if not lid:
            return
        try:
            c = llamadas.obtener(lid) or {}
        except Exception:
            c = {}
        if ((c.get("tipo") or "") == "nota") != (self._grab_dueno == "notas"):
            return
        self._llamada_sel = lid
        self._grab_ver(detalle=True)

    def _kpi(self, titulo, valor, unidad="", formato="miles", serie=None):
        card = _tarjeta("tarjeta-kpi")
        card.append(_lab(titulo, "etiqueta"))
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        fila.set_margin_top(8)
        try:
            if formato == "usd":
                n = float(valor or 0)
            else:
                n = int(valor or 0)
        except (TypeError, ValueError):
            n = 0
        mostrar_final = self._inicio_animado or not self._quiere_animar()
        if formato == "tiempo":
            txt, uni = tiempo_ahorrado(int(n) if mostrar_final else 0)
            unidad = uni
            lab = _lab(txt, "numero")
        elif formato == "pct":
            lab = _lab(f"{int(n)} %" if mostrar_final else "0 %", "numero")
        elif formato == "usd":
            txt = formatear_usd(n if mostrar_final else 0, 2 if abs(float(n)) < 0.01 else 4)
            lab = _lab(txt, "numero")
            if not unidad:
                unidad = "USD"
        else:
            lab = _lab(miles(int(n)) if mostrar_final else miles(0), "numero")
        lab._destino = n
        lab._formato = formato
        self._kpi_labs.append(lab)
        fila.append(lab)
        if unidad:
            u = _lab(unidad, "unidad")
            lab.set_valign(Gtk.Align.BASELINE_FILL)
            u.set_valign(Gtk.Align.BASELINE_FILL)
            fila.append(u)
        card.append(fila)
        if serie and len(serie) >= 2:
            ayer, hoy_v = float(serie[-2] or 0), float(serie[-1] or 0)
            if ayer > 0:
                d = int(round(100.0 * (hoy_v - ayer) / ayer))
                if abs(d) > 300:
                    dif = int(round(hoy_v - ayer))
                    cifra = " ".join(tiempo_ahorrado(abs(dif))) if formato == "tiempo" else miles(abs(dif))
                    txt_d = tx.VS_AYER.format(signo="+" if dif >= 0 else "−", cifra=cifra)
                else:
                    txt_d = tx.VS_AYER.format(signo="+" if d >= 0 else "−", cifra=f"{abs(d)} %")
                dl = _lab(txt_d, "meta")
                dl.add_css_class("delta-sube" if d >= 0 else "delta-baja")
                card.append(dl)
            mini = minigrafico(Gtk, serie, alto=px(30), reducir_fn=lambda: not self._debe_animar())
            mini.set_margin_top(6)
            card.append(mini)
        return card

    def _lanzar_anims_inicio(self, repetir=False):
        if self._inicio_animado and not repetir:
            return False
        self._inicio_animado = True
        if not self._debe_animar():
            return False
        for lab in list(self._kpi_labs):
            dest = getattr(lab, "_destino", 0) or 0
            fmt = getattr(lab, "_formato", "miles")

            def apply(v, lab=lab, fmt=fmt):
                if fmt == "usd":
                    lab.set_text(formatear_usd(float(v), 2 if abs(float(v)) < 0.01 else 4))
                    return
                n = int(round(v))
                if fmt == "tiempo":
                    txt, _u = tiempo_ahorrado(n)
                    lab.set_text(txt)
                elif fmt == "pct":
                    lab.set_text(f"{n} %")
                else:
                    lab.set_text(miles(n))

            self._animar(lab, 0, float(dest), CONTEO_MS, apply)
        for graf in (self._graf_semana, self._graf_gasto, self._graf_ordenes):
            if graf is None:
                continue
            n = len(getattr(graf, "_datos", []) or [])
            graf._progresos = [0.0] * max(n, 1)

            def apply_g(t, g=graf, n=n):
                g._progresos = motion.progreso_barras(n, t)
                g.queue_draw()

            self._animar(graf, 0, 1, BARRA_MS, apply_g)
        return False

    def _pag_inicio(self):
        """El mismo orden que Lexa: qué pasa ahora, cuatro números y cuatro bloques del mismo alto."""
        st, ultimos = _stats_inicio_cacheado()
        briefing = hoy.armar()
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_BLOQUES)
        root.add_css_class("pagina")
        root.add_css_class("pagina-justa")

        cabeza_saludo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        cabeza_saludo.set_hexpand(True)
        txt_saludo = (briefing.get("saludo") or "").strip() or saludo()
        cabeza_saludo.append(_lab(txt_saludo, "titulo-grande", wrap=True))
        fecha_txt = briefing.get("fecha") or fecha_larga(paths.hoy())
        frase = f"{fecha_txt}. {self._frase_del_dia(briefing)}"
        ahorro = self._frase_ahorro()
        if ahorro:
            frase += " " + ahorro
        cabeza_saludo.append(_lab(frase, "fecha-saludo", wrap=True, lineas=4))
        cabeza = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(10))
        cabeza.append(cabeza_saludo)
        cabeza.append(self._salud_inicio())
        b_buscar = _boton(tx.INICIO_BUSCAR, "boton-vidrio boton-chico", self._abrir_buscar)
        b_buscar.set_tooltip_text(tx.INICIO_BUSCAR_TIP)
        b_buscar.set_valign(Gtk.Align.START)
        cabeza.append(b_buscar)
        root.append(cabeza)
        root.append(self._heroe_inicio(briefing))
        pasos = self._primeros_pasos(ultimos)
        if pasos is not None:
            root.append(pasos)

        self._kpi_labs = []
        root.append(self._numeros_inicio(briefing))
        for par in (
            (self._bloque_agenda_inicio(briefing), self._bloque_tareas_inicio(briefing)),
            (self._bloque_semana_inicio(st), self._bloque_dictados_inicio(ultimos)),
        ):
            fila = self._par(*par, sep=SEPARACION_BLOQUES)
            fila.set_vexpand(True)
            root.append(fila)
        self._parejos_inicio = _mismo_alto(root)

        if (not self._inicio_animado) and self._debe_animar():
            self._entrada_bloques(root)
        if (not self._inicio_animado) and self.get_mapped() and self._quiere_animar():
            GLib.idle_add(self._lanzar_anims_inicio)
        return self._scroll(root)

    def _heroe_inicio(self, d):
        """Lo que pasa ahora o lo próximo, con el tiempo que falta (se actualiza solo)."""
        eventos = list(d.get("eventos") or [])
        barra = self._barra_inicio
        heroe = self._heroe()
        b_grabar = _boton(tx.INICIO_GRABAR, "boton-vidrio", self._al_grabar)
        b_grabar.set_tooltip_text(tx.INICIO_GRABAR_TIP)
        b_grabar.set_visible(False)
        heroe._fila.append(acomodo.marcar(b_grabar, acomodo.BAJA))
        controles, cuerpo = barra.montar()
        # Sin título («Trabajo · En curso…»). El lugar lo toma el
        # campo para escribirle a Lexa, y el bloque queda en un solo renglón.
        heroe._fila.remove(heroe._tit.get_parent())
        cuerpo.set_hexpand(True)
        cuerpo.set_valign(Gtk.Align.CENTER)
        heroe._fila.insert_child_after(acomodo.marcar(cuerpo, comodo=px(240)), heroe._fila.get_first_child())
        controles.set_hexpand(False)      # el ancho que sobra es para el campo, no para un hueco en el medio
        heroe._fila.append(controles)
        # La respuesta se abre debajo del renglón entero: adentro de `cuerpo` corría para abajo el nudo y «Hablar».
        # Sin padre si GTK ya liberó el Inicio anterior: sin este chequeo fallaba y la ventana quedaba en blanco.
        padre = barra.panel.get_parent()
        if padre is not None:
            padre.remove(barra.panel)
        heroe.append(barra.panel)
        heroe.set_spacing(0)              # el aire del panel lo trae él: cerrado no ocupa nada
        # Sin «Lo más urgente» ni «Probá decirle»: la tarea ya está en Tareas y los ejemplos viven en la
        # página Lexa. Así Inicio entra entero en la ventana.

        def pintar():
            v = hoy.evento_vivo(eventos)
            # Grabar aparece cuando una reunión está por empezar o recién empezó, no durante todo un bloque largo.
            cerca = v is not None and (
                (v["estado"] != "en_curso" and v["restante_s"] <= 600)
                or (v["estado"] == "en_curso" and v.get("pasado_s", 10 ** 6) <= 600))
            b_grabar.set_visible(bool(cerca) and not grabador.esta_grabando())
            if v is None:
                heroe._tit.set_texto(tx.HOY_NADA_MAS if eventos else tx.HOY_NADA_AGENDADO)
                n = len(d.get("tareas") or [])
                heroe._det.set_texto(tx.pendientes_hoy(n) if n else tx.TAREAS_AL_DIA)
                return
            en_curso = v["estado"] == "en_curso"
            heroe._tit.set_texto(hoy.sin_emoji(v["titulo"]))
            cuanto = (tx.EVENTO_QUEDAN if en_curso else tx.EVENTO_FALTAN).format(t=hoy.texto_restante(v["restante_s"]))
            heroe._det.set_texto(f"{tx.EVENTO_EN_CURSO} · {cuanto}" if en_curso else cuanto)

        def actualizar():
            if heroe.get_root() is None:
                return False
            pintar()
            return True

        pintar()
        if eventos:
            GLib.timeout_add_seconds(15, actualizar)
        elif not agenda.conectado():
            conectar = _boton(tx.HOY_CONECTAR_CAL, "boton-vidrio", lambda: self.mostrar("calendario"))
            heroe._fila.append(acomodo.marcar(conectar, acomodo.BAJA))
        return heroe

    def _frase_ahorro(self):
        """«Esta semana te ahorraste 2 horas escribiendo», si hay algo medido."""
        try:
            m = estadisticas.del_periodo("semana").get("minutos_ahorrados")
        except Exception:
            return ""
        if not m or m < 1:
            return ""
        return tx.INICIO_AHORRO_SEMANA.format(t=" ".join(tiempo_ahorrado(int(m))))

    def _salud_inicio(self):
        """Una línea: todo anda, o qué falla y un botón que lleva a arreglarlo. Se mira en un hilo aparte."""
        caja = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(8))
        caja.add_css_class("salud-inicio")
        caja.set_valign(Gtk.Align.START)
        punto = Gtk.Box()
        punto.add_css_class("punto-estado")
        punto.set_valign(Gtk.Align.CENTER)
        lab = _lab("", "meta")
        lab.set_valign(Gtk.Align.CENTER)
        boton = _boton(tx.INICIO_ARREGLAR, "boton-vidrio boton-chico", lambda: caja._ir())
        boton.set_visible(False)
        caja._ir = lambda: None
        for w in (punto, lab, boton):
            caja.append(w)
        caja.set_visible(False)

        def poner(clave, texto, rotulo=None, ir=None):
            if caja.get_root() is None and caja.get_parent() is None:
                return False
            for c in ("activo", "inactivo", "aviso"):
                punto.remove_css_class(c)
            punto.add_css_class(clave)
            lab.set_text(texto)
            boton.set_visible(ir is not None)
            if ir is not None:
                boton.set_label(rotulo)
                caja._ir = ir
            caja.set_visible(True)
            return False

        def trabajo():
            try:
                est = lexa.estado()
            except Exception:
                est = {}
            try:
                faltan = self._faltan_conexiones()
            except Exception:
                faltan = []
            a_sistema = lambda: self.mostrar("ajustes", pestana="sistema")
            if est.get("clave") == "inactivo":
                args = ("inactivo", est.get("texto") or tx.LEXA_NO_INSTALADA, tx.INICIO_ARREGLAR,
                        self._arreglar_lexa)
            elif est and not est.get("microfono"):
                args = ("inactivo", tx.INICIO_SIN_MIC, tx.INICIO_ARREGLAR, a_sistema)
            elif faltan:
                args = ("aviso", tx.INICIO_FALTA_CONECTAR, tx.INICIO_CONECTAR,
                        lambda: self.mostrar("ajustes", pestana="claves"))
            else:
                args = ("activo", tx.INICIO_TODO_ANDA)
            GLib.idle_add(poner, *args)

        if paths.es_test():
            trabajo_sync = trabajo
            GLib.idle_add(lambda: trabajo_sync() and False)
        else:
            threading.Thread(target=trabajo, daemon=True).start()
        return caja

    def _urgente_inicio(self, d):
        """La tarea que más apura, con lo que se puede hacer ya: marcarla hecha o pasarla a mañana."""
        pend = list(d.get("tareas") or [])
        if not pend:
            return None
        t = pend[0]
        uid = str(t.get("uid") or "")
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(10))
        fila.add_css_class("urgente-inicio")
        rot = _lab(tx.INICIO_URGENTE, "meta")
        rot.set_valign(Gtk.Align.CENTER)
        fila.append(rot)
        tit = _lab(hoy.sin_emoji(t.get("texto")), "cuerpo", wrap=True, lineas=1)
        tit.set_hexpand(True)
        tit.set_valign(Gtk.Align.CENTER)
        fila.append(tit)
        if t.get("vencimiento"):
            v = _lab(t["vencimiento"], "meta")
            v.set_valign(Gtk.Align.CENTER)
            fila.append(v)
        b_h = _boton(tx.INICIO_HECHA, "boton-vidrio boton-chico", lambda: self._toggle_tarea(uid, True))
        fila.append(b_h)
        if uid.startswith("t:"):
            b_m = _boton(tx.INICIO_MANANA, "boton-ghost boton-mini", lambda: self._tarea_a_manana(uid))
            b_m.set_tooltip_text(tx.INICIO_MANANA_TIP)
            fila.append(b_m)
        return fila

    def _tarea_a_manana(self, uid):
        manana = paths.hoy() + datetime.timedelta(days=1)
        try:
            ok = bool(tareas.posponer(uid, hasta=manana))
        except Exception:
            ok = False
        self.aviso(tx.INICIO_PASADA_MANANA if ok else tx.NO_PUDE, check=ok)
        if ok and self._pagina in ("inicio", "agenda"):
            self._recargar()

    def _tarea_rapida(self, entrada):
        texto = entrada.get_text().strip()
        if not texto:
            return
        try:
            tareas.crear(texto, vencimiento=paths.hoy().isoformat())
        except Exception as err:
            self.aviso(error_humano(err))
            return
        entrada.set_text("")
        self.aviso(tx.INICIO_TAREA_CREADA, check=True)
        self._recargar()

    def _evento_rapido(self):
        """Agendar se le pide a Lexa: deja «Agendá » escrito en la barra de Inicio."""
        self._barra_inicio.escribir(tx.INICIO_AGENDA_PREFIJO)

    def _primeros_pasos(self, ultimos):
        """Para quien recién llega: tres pasos que se van tildando. Desaparece al completarlos u ocultarlo."""
        try:
            if str(ajustes.leer("pasos_ocultos") or "") == "1":
                return None
            conectado = not self._faltan_conexiones()
            dicto = bool(ultimos)
            ordeno = bool(lexa.leer_ordenes(n=1))
        except Exception:
            return None
        if conectado and dicto and ordeno:
            return None
        card = self._bloque_lexa(
            tx.PASOS_TIT, _boton(tx.PASOS_OCULTAR, "boton-ghost", self._ocultar_pasos), alto=0)
        card.add_css_class("primeros-pasos")
        pasos = (
            (conectado, tx.PASO_CONECTAR, tx.INICIO_CONECTAR, self._empezar_gratis),
            (dicto, tx.PASO_DICTAR.format(tecla=arranque.teclas_dictado()[0]), None, None),
            (ordeno, tx.PASO_ORDEN, tx.PASO_ORDEN_BTN, self._barra_inicio.enfocar_campo),
        )
        filas = []
        for hecho, texto, rotulo, fn in pasos:
            fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(12))
            fila.add_css_class("fila-bloque")
            marca = Gtk.Box()
            marca.add_css_class("check")
            marca.set_valign(Gtk.Align.CENTER)
            marca.set_hexpand(False)   # el hexpand del tilde la estiraba a lo ancho (GTK 4.14)
            if hecho:
                marca.add_css_class("hecho")
                ok = Gtk.Image.new_from_icon_name("object-select-symbolic")
                ok.set_pixel_size(px(11))
                ok.add_css_class("check-ok")
                ok.set_halign(Gtk.Align.CENTER)
                ok.set_hexpand(True)
                marca.append(ok)
            fila.append(marca)
            lab = _lab(texto, "cuerpo", wrap=True, lineas=1)
            lab.set_hexpand(True)
            lab.set_valign(Gtk.Align.CENTER)
            if hecho:
                lab.set_opacity(0.78)
            fila.append(lab)
            if fn is not None and not hecho:
                fila.append(_boton(rotulo, "boton-vidrio boton-chico", fn))
            filas.append(fila)
        self._poner_filas(card, filas)
        return card

    def _ocultar_pasos(self):
        try:
            ajustes.guardar("pasos_ocultos", "1")
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self._recargar()

    def _numeros_inicio(self, briefing):
        hechas = int(briefing.get("tareas_hechas") or 0)
        total = hechas + len(briefing.get("tareas") or [])

        def armar(p):
            d, o = estadisticas.del_periodo(p), lexa.del_periodo(p)
            sub_d, col_d = self._contra_antes(p, d["palabras"], d["palabras_antes"], tx.PERIODO_LARGO[p])
            sub_o, col_o = self._contra_antes(p, o["hechas"], o["hechas_antes"], tx.PERIODO_LARGO[p])
            return (
                (tx.KPI_PALABRAS_DICT, d["palabras"], miles, sub_d, self._mini(d["serie"]), col_d),
                (tx.KPI_ORDENES, o["hechas"], miles, sub_o, self._mini(o["serie"]), col_o),
                self._tarjeta_ahorro(d),
                (tx.KPI_HECHAS_HOY, hechas, str, tx.DE_TOTAL_DIA.format(total=total) if total else tx.SIN_TAREAS_AUN,
                 self._barrita(hechas, total), ""),
            )
        return self._bloque_numeros(armar, self._firma_numeros)

    def _bloque_semana_inicio(self, st):
        card = self._bloque_lexa(tx.ULTIMOS_7, alto=ALTO_INICIO)
        card.append(_lab(tx.PALABRAS_N.format(n=miles(st["palabras_semana"])), "meta"))
        graf = grafico_barras(Gtk, st["por_dia"], alto=px(64))
        graf.set_vexpand(True)
        graf.set_valign(Gtk.Align.FILL)
        if (not self._inicio_animado) and self._quiere_animar():
            graf._progresos = [0.0] * len(st["por_dia"] or [])
        self._graf_semana = graf
        card.append(graf)
        return card

    def _bloque_dictados_inicio(self, ultimos):
        b = _boton(tx.VER_TODOS, "boton-ghost", lambda: self.mostrar("historial")) if ultimos else None
        card = self._bloque_lexa(tx.ULTIMOS_DICTADOS, b, alto=ALTO_INICIO)
        if not ultimos:
            card.append(_lab(tx.VACIO_DICTADOS.format(dictar=arranque.teclas_dictado()[0]), "vacio", wrap=True))
            return card
        filas = []
        for e in ultimos:
            fila = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            fila.add_css_class("fila-bloque")
            fila.set_valign(Gtk.Align.CENTER)
            meta = acomodo.fila(sep=8)
            b_cop = _boton(tx.BTN_COPIAR, "boton-ghost boton-mini al-pasar", lambda t=e.get("texto") or "": self._copiar(t))
            b_cop.set_tooltip_text(tx.INICIO_COPIAR_TIP)
            app_l = _lab_corta(e.get("app") or "—", "meta", 26)
            app_l.set_hexpand(True)
            meta.append(app_l)
            hora_l = _lab(formatear_hora(e.get("fecha")), "meta")
            hora_l.add_css_class("cede-al-pasar")
            meta.append(acomodo.marcar(hora_l, cede=True))
            meta.append(acomodo.marcar(b_cop, acomodo.ENCIMA))
            fila.add_css_class("con-al-pasar")
            fila.append(meta)
            fila.append(_lab(e.get("texto") or "", "cuerpo-dictado", wrap=True, lineas=1))
            filas.append(fila)
        self._poner_filas(card, filas)
        return card

    @staticmethod
    def _frase_del_dia(d):
        """El día en una frase: cuántos eventos y tareas."""
        return tx.frase_dia(len(d.get("eventos") or []), len(d.get("tareas") or []))

    def _entrada_bloques(self, root):
        """Entrada escalonada: cada bloque sube 14 px, 250 ms, 40 ms entre bloques."""
        hijo, i = root.get_first_child(), 0
        while hijo is not None:
            hijo.add_css_class("entra-bloque")
            hijo.add_css_class(f"entra-d{min(i, 6)}")
            hijo, i = hijo.get_next_sibling(), i + 1

    def _contar_al_mapear(self, lab, destino, escribir=str):
        """Cuenta 0 → destino una vez, 800 ms, al mostrarse la etiqueta."""
        if not self._debe_animar():
            return
        lab.set_text(escribir(0))
        hecho = {"v": False}

        def al_mapear(*_a):
            if hecho["v"]:
                return
            hecho["v"] = True
            self._animar(lab, 0, float(destino), 800,
                         lambda v: lab.set_text(escribir(int(round(v)))))

        lab.connect("map", al_mapear)

    def _par(self, a, b, umbral=1180, homogeneo=True, sep=18):
        """Dos bloques lado a lado; apilados si la ventana es angosta: con menos de PAR_COMODO, dos columnas iguales
        entran pero cada una queda de un dedo."""
        comodo = px(self.PAR_COMODO) if homogeneo else 0
        caja = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=sep)
        caja.set_hexpand(True)
        for h in (a, b):
            h.set_valign(Gtk.Align.FILL)
            caja.append(h)

        st = {"need": 0}

        def ajustar():
            # El ancho de la ventana se infla con el contenido: se decide con el
            # ancho que recibe la caja frente al mínimo que necesita en horizontal.
            ancho = int(caja.get_width() or 0)
            if ancho <= 0 or ancho == st.get("ancho"):
                return True
            st["ancho"] = ancho
            horiz = caja.get_orientation() == Gtk.Orientation.HORIZONTAL
            if horiz:
                st["need"] = max(comodo, caja.measure(Gtk.Orientation.HORIZONTAL, -1)[0])
                pasar = ancho <= st["need"] + 1
            else:
                pasar = st["need"] > 0 and ancho >= st["need"] + 24
            if pasar:
                caja.set_orientation(
                    Gtk.Orientation.VERTICAL if horiz else Gtk.Orientation.HORIZONTAL)
                caja.set_homogeneous((not horiz) and homogeneo)
            return True

        caja.set_homogeneous(homogeneo)
        if 0 < self.get_width() - px(40) <= comodo:     # la ventana ya es angosta: nace apilado, sin saltar al abrir
            st["need"] = comodo
            caja.set_orientation(Gtk.Orientation.VERTICAL)
            caja.set_homogeneous(False)
        # Un temporizador y no un tick: el tick obliga a GTK a despertar 60 veces por segundo.
        # Solo mientras se ve. Nunca "destroy": corre dentro del recolector de Python y lo rompe.
        reloj = {"tid": 0}

        def prender(*_a):
            if not reloj["tid"]:
                reloj["tid"] = GLib.timeout_add(250, ajustar)

        def apagar(*_a):
            if reloj["tid"]:
                GLib.source_remove(reloj["tid"])
                reloj["tid"] = 0

        caja.connect("map", prender)
        caja.connect("unmap", apagar)
        return caja

    def _tarjeta_resumen_gasto(self):
        """Tarjeta clickable: hoy, mes, búsquedas y órdenes del mes."""
        card = _tarjeta()
        card.add_css_class("clickable")
        card.add_css_class("tarjeta-inicio-gasto")
        card.set_hexpand(True)
        try:
            card.set_cursor_from_name("pointer")
        except Exception:
            pass
        cab = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        tit = _lab(tx.USO_GASTO_TIT, "titulo-seccion")
        tit.set_hexpand(True)
        cab.append(tit)
        cab.append(_lab(tx.VER_DETALLE, "meta"))
        card.append(cab)
        try:
            u = gasto.unificado()
            g = {"usd": u["hoy"]["total"], "usd_mes": u["mes_p"]["total"]}
        except Exception:
            g = {"usd": 0, "usd_mes": 0}
        try:
            busq = lexa.leer_busquedas()
        except Exception:
            busq = {"n": 0, "tope": 300}
        try:
            k = lexa.kpis()
            ordenes_mes = k.get("mes") or 0
        except Exception:
            ordenes_mes = 0
        def _usd(n):
            n = float(n or 0)
            return formatear_usd(n, 2 if abs(n) < 0.01 else 4)
        grilla = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=18)
        grilla.set_homogeneous(True)
        grilla.set_hexpand(True)
        n_b, tope_b = int(busq.get("n") or 0), int(busq.get("tope") or 300) or 300
        for tit_s, val in (
            (tx.FILTRO_HOY, f"{_usd(g.get('usd'))} USD"),
            (tx.MES, f"{_usd(g.get('usd_mes'))} USD"),
        ):
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            col.append(_lab(tit_s, "etiqueta"))
            col.append(_lab(val, "cuerpo"))
            grilla.append(col)
        colb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        colb.append(_lab(tx.BUSQUEDAS, "etiqueta"))
        colb.append(_lab(tx.N_DE_TOPE.format(n=n_b, tope=tope_b), "cuerpo"))
        fr = min(1.0, n_b / float(tope_b))
        colb.append(barra_pedido(
            Gtk, fr, retraso_ms=200, reducir_fn=lambda: not self._debe_animar(),
            color=(229 / 255, 53 / 255, 43 / 255) if fr >= 0.8 else (29 / 255, 29 / 255, 31 / 255),
        ))
        grilla.append(colb)
        colo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        colo.append(_lab(tx.ORDENES, "etiqueta"))
        colo.append(_lab(str(ordenes_mes), "cuerpo"))
        grilla.append(colo)
        card.append(grilla)
        click = Gtk.GestureClick()
        click.set_button(1)
        click.connect("pressed", lambda *_: self._abrir_detalle_gasto())
        card.add_controller(click)
        return card

    def _bloque_agenda_inicio(self, d):
        eventos = list(d.get("eventos") or [])
        b = _boton(tx.VER_TODA, "boton-ghost", lambda: self.mostrar("calendario")) if eventos else None
        card = self._bloque_lexa(tx.HOY_AGENDA, b, alto=ALTO_INICIO)

        def pie():
            """Con lugar libre, el bloque ofrece agregar en vez de quedar vacío."""
            hueco = Gtk.Box()
            hueco.set_vexpand(True)
            card.append(hueco)
            b_ag = _boton(tx.INICIO_AGREGAR_EVENTO, "boton-ghost boton-mini", self._evento_rapido)
            b_ag.set_tooltip_text(tx.INICIO_AGREGAR_EVENTO_TIP)
            b_ag.set_margin_bottom(px(5))   # queda a la misma distancia del borde que «Ver agenda» arriba
            card.append(b_ag)

        if not eventos:
            card.append(_lab(tx.HOY_VACIO_AGENDA, "vacio", wrap=True))
            pie()
            return card
        # Con más de los que entran quedan los que faltan, no los que ya pasaron.
        ahora = datetime.datetime.now().astimezone()
        faltan = [e for e in eventos if not (hasattr(e.get("end"), "tzinfo") and e["end"].astimezone() <= ahora)]
        ver = eventos if len(eventos) <= FILAS_INICIO else (faltan or eventos)
        filas = []
        horas = Gtk.SizeGroup(mode=Gtk.SizeGroupMode.HORIZONTAL)    # la columna mide lo que la hora más larga
        for e in ver[:FILAS_INICIO]:
            fila = acomodo.fila(sep=px(12))
            fila.add_css_class("fila-bloque")
            fila.add_css_class("fila-agenda-inicio")
            hora = _lab(e.get("hora") or "", "meta")
            horas.add_widget(hora)
            fila.append(hora)
            tit = _lab(hoy.sin_emoji(e.get("titulo")), "cuerpo", wrap=True, lineas=1)
            tit.set_hexpand(True)
            tit.set_valign(Gtk.Align.CENTER)
            tit.set_tooltip_text(" · ".join(x for x in (hoy.sin_emoji(e.get("titulo")), e.get("lugar"), e.get("cuando")) if x))
            fila.append(acomodo.marcar(tit, comodo=tit.ancho_natural))
            if e.get("cuando"):
                fila.append(acomodo.marcar(_lab(e["cuando"], "meta"), acomodo.OPCIONAL))
            filas.append(fila)
        self._poner_filas(card, filas, FILAS_INICIO)
        if len(filas) < FILAS_INICIO:
            pie()
        return card



    def _bloque_tareas_inicio(self, d):
        pend = list(d.get("tareas") or [])
        n_h = int(d.get("tareas_hechas") or 0)
        b = _boton(tx.VER_TODAS, "boton-ghost", lambda: self.mostrar("tareas")) if pend or n_h else None
        card = self._bloque_lexa(tx.HOY_TAREAS, b, alto=ALTO_INICIO)

        def pie():
            hueco = Gtk.Box()
            hueco.set_vexpand(True)
            card.append(hueco)
            entrada = Gtk.Entry()
            entrada.add_css_class("tarea-rapida")
            entrada.set_placeholder_text(tx.INICIO_NUEVA_TAREA)
            entrada.connect("activate", self._tarea_rapida)
            card.append(entrada)

        if not pend:
            card.append(_lab(tx.TAREAS_AL_DIA if n_h else tx.HOY_VACIO_TAREAS, "vacio", wrap=True))
            pie()
            return card
        filas = []
        for t in pend[:FILAS_INICIO]:
            fila = acomodo.fila(sep=px(12))
            fila.add_css_class("fila-bloque")
            fila.append(self._check_tarea(False, t.get("uid")))
            tit = _lab(hoy.sin_emoji(t.get("texto")), "cuerpo", wrap=True, lineas=2)
            tit.set_hexpand(True)
            tit.set_valign(Gtk.Align.CENTER)
            tit.set_tooltip_text(hoy.sin_emoji(t.get("texto")))
            fila.append(acomodo.marcar(tit, comodo=tit.ancho_natural))
            finales = [_lab(t["vencimiento"], "meta")] if t.get("vencimiento") else []
            if t.get("responsable"):
                finales.append(self._badge_responsable(t["responsable"], corto=True))
            for h in finales:
                h.add_css_class("cede-al-pasar")
                fila.append(acomodo.marcar(h, cede=True))
            if str(t.get("uid") or "").startswith("t:"):
                b_m = _boton(tx.INICIO_MANANA, "boton-ghost boton-mini al-pasar",
                             lambda u=t.get("uid"): self._tarea_a_manana(u))
                b_m.set_tooltip_text(tx.INICIO_MANANA_TIP)
                fila.add_css_class("con-al-pasar")
                fila.append(acomodo.marcar(b_m, acomodo.ENCIMA))
            filas.append(fila)
        self._poner_filas(card, filas, FILAS_INICIO)
        if len(filas) < FILAS_INICIO:
            pie()
        return card

    def _titulo_bloque_hoy(self, icono, titulo):
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        fila.set_valign(Gtk.Align.CENTER)
        img = Gtk.Image.new_from_icon_name(icono)
        img.set_pixel_size(px(16))
        img.add_css_class("ico-bloque")
        fila.append(img)
        fila.append(_lab(titulo, "titulo-seccion"))
        return fila

    def _tarjeta_hoy(self, d=None):
        d = d if d is not None else hoy.armar()
        card = _tarjeta()
        card.add_css_class("tarjeta-hoy")
        card.add_css_class("tarjeta-inicio-heroe")
        card.set_hexpand(True)
        titcol = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        titcol.set_hexpand(True)
        titcol.set_size_request(0, -1)
        titcol.append(_lab(d.get("saludo") or saludo(), "titulo-seccion", wrap=True))
        titcol.append(_lab_corta(d.get("fecha") or fecha_larga(paths.hoy()), "fecha-saludo", 40))
        acc = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        acc.add_css_class("fila-hoy-acc")
        acc.set_valign(Gtk.Align.CENTER)
        acc.set_halign(Gtk.Align.END)
        b1 = _boton(tx.HOY_RESUMEN, "boton-vidrio", self._abrir_diario)
        b2 = _boton(tx.HOY_LEER, "boton-vidrio", self._al_leer_hoy)
        acc.append(b1)
        acc.append(b2)
        # Los botones bajan debajo del título si no entran.
        cab = _flujo([titcol, acc], 2, sep=10, homogeneo=False)
        cab.set_valign(Gtk.Align.CENTER)
        acc.set_valign(Gtk.Align.CENTER)
        card.append(cab)

        bloque_a = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        bloque_a.add_css_class("bloque-hoy")
        bloque_a.append(self._titulo_bloque_hoy("x-office-calendar-symbolic", tx.HOY_AGENDA))
        if not d.get("eventos"):
            bloque_a.append(_lab(tx.HOY_VACIO_AGENDA, "vacio", wrap=True))
            if not agenda.conectado():
                btn = _boton(tx.HOY_CONECTAR_CAL, "boton-vidrio", lambda: self.mostrar("calendario"))
                bloque_a.append(btn)
        else:
            for e in d["eventos"]:
                fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                fila.set_margin_top(2)
                fila.set_valign(Gtk.Align.START)
                hora = _lab(e.get("hora") or "", "meta")
                hora.set_size_request(px(72), -1)
                fila.append(hora)
                col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                col.set_hexpand(True)
                col.set_size_request(0, -1)
                col.append(_lab(hoy.sin_emoji(e.get("titulo")), "cuerpo", wrap=True))
                meta = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                if e.get("lugar"):
                    meta.append(_lab(e["lugar"], "meta", wrap=True, lineas=1))
                if e.get("cuando"):
                    meta.append(_lab(e["cuando"], "en-min"))
                col.append(meta)
                fila.append(col)
                bloque_a.append(fila)
        card.append(bloque_a)

        bloque_t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        bloque_t.add_css_class("bloque-hoy")
        bloque_t.append(self._titulo_bloque_hoy("view-list-symbolic", tx.HOY_TAREAS))
        if not d.get("tareas"):
            bloque_t.append(_lab(tx.HOY_VACIO_TAREAS, "vacio", wrap=True))
        else:
            for t in d["tareas"]:
                fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                fila.set_margin_top(2)
                fila.set_valign(Gtk.Align.START)
                fila.append(self._check_tarea(False, t.get("uid")))
                col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                col.set_hexpand(True)
                col.set_size_request(0, -1)
                col.append(_lab(hoy.sin_emoji(t.get("texto")), "cuerpo", wrap=True))
                meta = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                if t.get("vencimiento"):
                    meta.append(_lab(t["vencimiento"], "meta"))
                if t.get("responsable"):
                    meta.append(self._badge_responsable(t["responsable"]))
                col.append(meta)
                fila.append(col)
                bloque_t.append(fila)
        card.append(bloque_t)

        bloque_i = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        bloque_i.add_css_class("bloque-hoy")
        bloque_i.append(self._titulo_bloque_hoy("mail-unread-symbolic", tx.HOY_INBOX))
        if not d.get("inbox"):
            bloque_i.append(_lab(tx.HOY_VACIO_INBOX, "vacio", wrap=True))
        else:
            for n in d["inbox"]:
                bloque_i.append(_lab(n.get("titulo") or "", "cuerpo", wrap=True, lineas=1))
        card.append(bloque_i)

        ayer = d.get("gasto_ayer") or {}
        usd_n = float(ayer.get("usd") or 0)
        usd = formatear_usd(usd_n, 2 if abs(usd_n) < 0.01 else 4)
        fila_g = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        fila_g.add_css_class("fila-gasto-hoy")
        lab_g = _lab(tx.HOY_GASTO_AYER.format(usd=usd), "meta", wrap=True)
        lab_g.set_hexpand(True)
        fila_g.append(lab_g)
        try:
            fila_g.set_cursor_from_name("pointer")
        except Exception:
            pass
        click_g = Gtk.GestureClick()
        click_g.set_button(1)
        click_g.connect("pressed", lambda *_: self.mostrar("lexa"))
        fila_g.add_controller(click_g)
        card.append(fila_g)
        return card

    def _al_leer_hoy(self):
        texto = hoy.como_texto_corto()

        def trabajo():
            try:
                recordatorios.mostrar_resumen_diario(texto, voz=False)
            except Exception:
                pass
            ok = hoy.leer_en_voz(hoy.texto_completo())
            if not ok:
                GLib.idle_add(lambda: self.aviso(tx.NO_VOZ_HABLAR) or False)
        threading.Thread(target=trabajo, daemon=True).start()

    def _barra_frac(self, frac, alerta=False):
        try:
            frac = max(0.0, min(1.0, float(frac or 0)))
        except (TypeError, ValueError):
            frac = 0.0
        outer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        outer.add_css_class("barra-gasto")
        if alerta:
            outer.add_css_class("alerta")
        outer.set_hexpand(True)
        inner = Gtk.Box()
        inner.add_css_class("barra-gasto-lleno")
        inner.set_hexpand(False)
        inner.set_size_request(max(2, int(round(frac * 240))), -1)
        outer.append(inner)
        return outer

    def _pag_lexa(self):
        """Una sola pantalla: estado y ejemplos, cuatro números y cinco bloques del mismo alto."""
        est = lexa.estado()
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_BLOQUES)
        root.add_css_class("pagina")
        root.add_css_class("pagina-justa")
        root.append(self._cabecera_pagina("lexa", tx.LEXA_SUB))
        self._parejos = None
        root.append(self._heroe_lexa(est))
        root.append(self._numeros_lexa())
        filas = (
            self._par(self._bloque_ordenes_lexa(), self._bloque_pedidos_lexa(), sep=SEPARACION_BLOQUES),
            self._par(self._bloque_no_entendio(), self._bloque_mejora(), sep=SEPARACION_BLOQUES),
            self._bloque_semanas_lexa(),
        )
        for w in filas:
            w.set_vexpand(True)   # lo que sobre de pantalla se reparte igual entre las tres filas
            root.append(w)
        self._parejos = _mismo_alto(root)
        if self._debe_animar() and not getattr(self, "_lexa_animada", False):
            self._lexa_animada = True
            self._entrada_bloques(root)
        self._graf_gasto = None
        self._graf_ordenes = None
        return self._scroll(root)

    def _bloque_lexa(self, titulo, accion=None, alto=ALTO_BLOQUE):
        """Tarjeta de alto parejo: título y, a la derecha, a lo sumo una acción suave. alto=0: el de su contenido."""
        card = _tarjeta()
        card.add_css_class("bloque-parejo" if alto else "bloque-libre")
        card.set_hexpand(True)
        if alto:
            card.set_size_request(-1, px(alto))
        cab = acomodo.fila(sep=8, sep_v=px(2))
        cab.add_css_class("cab-bloque")
        tit = _lab(titulo, "titulo-seccion")
        tit.set_hexpand(True)
        tit.set_ellipsize(Pango.EllipsizeMode.END)
        cab.append(tit)
        if accion is not None:
            accion.add_css_class("boton-mini")
            accion.set_valign(Gtk.Align.CENTER)
            cab.append(acomodo.marcar(accion, acomodo.BAJA))   # antes que cortar el título
        card.append(cab)
        return card

    @staticmethod
    def _repartir(filas, lleno=FILAS_BLOQUE):
        """Con el bloque lleno, las filas ocupan todo el alto en partes iguales."""
        if len(filas) >= lleno:
            for f in filas:
                f.set_vexpand(True)

    def _poner_filas(self, card, filas, lleno=FILAS_BLOQUE):
        """Filas de un bloque, pegadas y con una línea fina entre ellas."""
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        for i, fila in enumerate(filas):
            if i:
                caja.append(_sep())
            caja.append(fila)
        self._repartir(filas, lleno)
        card.append(caja)

    def _heroe_lexa(self, est):
        heroe = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(8))
        heroe.add_css_class("heroe-lexa")
        heroe.set_hexpand(True)
        orbe = esfera_viva(
            Gtk, px(36), reducir_fn=lambda: not self._debe_animar(), estado=est["clave"])
        orbe.set_valign(Gtk.Align.CENTER)
        self._orbe_lexa = orbe
        punto = Gtk.Box()
        punto.add_css_class("punto-estado")
        punto.add_css_class(est["clave"])
        punto.set_valign(Gtk.Align.CENTER)
        self._punto_estado = punto
        lab_e = _lab(est["texto"], "titulo-seccion")
        self._lab_estado_lexa = lab_e
        lab_d = _lab((est.get("mic_txt") or "").capitalize(), "meta")
        self._labs_estado_lexa = [lab_d]
        col_e = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        col_e.append(lab_e)
        col_e.append(lab_d)
        self._onda_lexa = None
        izq = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(12))
        izq.add_css_class("centro-lexa")
        izq.set_valign(Gtk.Align.CENTER)
        for w in (orbe, punto, col_e):
            izq.append(w)
        # Solo aparece si algo falla: lleva a donde se arregla con un botón.
        b_arr = _boton(tx.LEXA_ARREGLAR, "boton-vidrio", self._arreglar_lexa)
        b_arr.set_valign(Gtk.Align.CENTER)
        b_arr.set_visible(est["clave"] == "inactivo" or not est.get("microfono"))
        self._btn_arreglar_lexa = b_arr
        izq.append(b_arr)
        controles, cuerpo = self._barra.montar()
        cab = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(14))
        cab.append(izq)
        cab.append(controles)
        heroe.append(cab)
        heroe.append(cuerpo)

        heroe.append(self._ejemplos(tx.LEXA_EJEMPLOS, self._barra.mandar, tip=tx.LEXA_EJEMPLO_TIP_MANDA))
        return heroe

    @staticmethod
    def _ejemplos(frases, al_tocar, tip=None):
        """«Probá decirle» y tres frases que cambian cada día. Tocar una la manda (o la deja escrita, según al_tocar)."""
        fila = [_lab(tx.LEXA_PROBA, "meta")]
        fila[0].set_valign(Gtk.Align.CENTER)
        n = len(frases)
        base = paths.hoy().toordinal() * 3
        for i in range(min(3, n)):
            frase = frases[(base + i) % n]
            b = _boton(f"“{frase}”", "boton-ghost", lambda f=frase: al_tocar(f))
            b.add_css_class("boton-mini")
            b.add_css_class("ejemplo")
            b.set_tooltip_text(tip or tx.LEXA_EJEMPLO_TIP)
            fila.append(b)
        fb = _flujo(fila, 4, sep=8, homogeneo=False)
        # Juntos a la izquierda, no repartidos por todo el ancho. Adentro de una caja, y no con halign START: con eso
        # GTK 4.14 los apila de a uno sin pedir el alto, y se salen de la tarjeta.
        fb.set_hexpand(False)
        caja = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        caja.append(fb)
        return caja

    def _ejemplo_en_lexa(self, frase):
        """Un ejemplo tocado en otra pantalla: abre Lexa y se lo pide."""
        self.mostrar("lexa")
        self._barra.mandar(frase)

    def _heroe(self, titulo="", detalle="", contenido=None, ejemplos=()):
        """La cabecera de Lexa para las otras pantallas: el nudo, qué pasa ahora y qué se le puede pedir."""
        heroe = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(8))
        heroe.add_css_class("heroe-lexa")
        heroe.set_hexpand(True)
        nudo = esfera_viva(Gtk, px(36), reducir_fn=lambda: not self._debe_animar())
        nudo.set_valign(Gtk.Align.CENTER)
        fila = acomodo.fila(sep=px(12))
        fila.append(nudo)
        if contenido is None:
            contenido = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            heroe._tit = _lab(titulo, "titulo-seccion", wrap=True, lineas=1)
            heroe._det = _lab(detalle, "meta", wrap=True, lineas=2)
            contenido.append(heroe._tit)
            contenido.append(heroe._det)
            contenido.set_valign(Gtk.Align.CENTER)
        contenido.set_hexpand(True)
        fila.append(acomodo.marcar(contenido, comodo=px(180)))
        heroe._fila = fila
        heroe.append(fila)
        if ejemplos:
            heroe.append(self._ejemplos(ejemplos, self._ejemplo_en_lexa, tip=tx.LEXA_EJEMPLO_TIP_MANDA))
        return heroe

    def _numeros_lexa(self):
        """Cuatro tarjetas iguales: rótulo, número con su dibujo al lado y una aclaración."""
        reducir = lambda: not self._debe_animar()

        def barra(pct, color):
            return barra_pedido(Gtk, (pct or 0) / 100.0, retraso_ms=200, reducir_fn=reducir, color=color)

        def parte(bien, n):
            """Con pocas órdenes un porcentaje engaña: se dice «3 de 3»."""
            if not n:
                return None, str
            if n < MIN_PORCENTAJE:
                return bien, lambda v: tx.N_DE_M.format(n=v, m=n)
            return int(round(100.0 * bien / n)), lambda v: f"{v} %"

        def armar(p):
            o, d = lexa.del_periodo(p), estadisticas.del_periodo(p)
            sub, color = self._contra_antes(p, o["hechas"], o["hechas_antes"], tx.PERIODO_LARGO[p])
            n = o["medibles"]
            horas = [a + b for a, b in zip(o["horas"], d["horas"])]      # todo lo que se usa Lexa: dictar y pedir
            usos = max(horas)
            pico = horas.index(usos) if usos else None
            v_ent, f_ent = parte(o["bien"], n)
            v_loc, f_loc = parte(o["locales"], n)
            nada = tx.SOLO_CHARLA if o["charla"] else tx.SIN_ORDENES_AUN
            return (
                (tx.KPI_ORDENES, o["hechas"], miles, sub, self._mini(o["serie"]), color),
                (tx.ENTENDIO, v_ent, f_ent, (tx.de_ordenes(n) if n >= MIN_PORCENTAJE else tx.ORDENES_SUELTAS) if n else nada,
                 barra(100.0 * o["bien"] / n, _dib._verde if o["bien"] >= .8 * n else _dib._acento) if n else None, ""),
                (tx.HORA_PICO, pico, lambda v: tx.HORA_RANGO.format(a=v, b=(v + 1) % 24),
                 tx.usos_a_hora(usos) if usos else tx.SIN_USO,
                 tira_horas(Gtk, horas, alto=px(32), reducir_fn=reducir) if usos else None, ""),
                (tx.SIN_GASTAR_IA, v_loc, f_loc, tx.SE_RESUELVEN_LOCAL if n else nada,
                 barra(100.0 * o["locales"] / n, _dib._acento) if n else None, ""),
            )
        return self._bloque_numeros(armar, self._firma_numeros)

    def _tarjetas_numero(self, datos):
        """Tarjetas iguales: (rótulo, número o texto, cómo se escribe, aclaración, dibujo, color de la aclaración)."""
        tarjetas = []
        for tit, num, escribir, sub, dibujo, clase in datos:
            card = _tarjeta("tarjeta-kpi")
            card.add_css_class("numero-lexa")
            card.set_hexpand(True)
            rotulo = _lab(tit, "etiqueta")
            rotulo.set_ellipsize(Pango.EllipsizeMode.END)
            card.append(rotulo)
            fila = acomodo.fila(sep=px(16))
            fila.set_size_request(-1, px(36))
            es_texto = isinstance(num, str)
            escrito = num if es_texto else escribir(num) if num is not None else "—"
            lab_n = _lab(escrito, "numero")
            lab_n.set_valign(Gtk.Align.CENTER)
            if es_texto or len(escrito) > 7:        # «8:00 a 9:00» también es largo
                lab_n.set_ellipsize(Pango.EllipsizeMode.END)
            fila.append(lab_n)
            if dibujo is not None:
                dibujo.set_valign(Gtk.Align.CENTER)
                fila.append(acomodo.marcar(dibujo, acomodo.OPCIONAL, comodo=px(36)))     # más chico no dice nada
            card.append(fila)
            meta = _lab(sub, "meta")
            meta.set_ellipsize(Pango.EllipsizeMode.END)
            if clase:
                meta.add_css_class(clase)
            card.append(meta)
            if num and not es_texto:
                self._contar_al_mapear(lab_n, num, escribir)
            tarjetas.append(card)
        return tarjetas

    def _mini(self, serie):
        """La semana en una línea, al lado del número."""
        if len(serie) < 2 or not any(serie):
            return None
        return minigrafico(Gtk, serie, alto=px(32), reducir_fn=lambda: not self._debe_animar())

    def _barrita(self, parte, total):
        """Cuánto va de un total, al lado del número. Verde cuando está completo."""
        if not total:
            return None
        return barra_pedido(Gtk, min(1.0, parte / float(total)), retraso_ms=200,
                            reducir_fn=lambda: not self._debe_animar(),
                            color=_dib._verde if parte >= total else _dib._acento)

    def _bloque_ordenes_lexa(self):
        """Últimas 3 órdenes. «Ver todas» abre la lista larga con sus filtros."""
        b_mas = Gtk.Button(label=tx.VER_TODAS)
        b_mas.add_css_class("boton-ghost")
        b_mas.set_visible(bool(lexa.kpis()["mes"]))
        card = self._bloque_lexa(tx.ULTIMAS_ORDENES, b_mas)
        chips = Gtk.FlowBox()
        chips.set_selection_mode(Gtk.SelectionMode.NONE)
        chips.set_homogeneous(False)
        chips.set_max_children_per_line(8)
        chips.set_column_spacing(6)
        chips.set_row_spacing(6)
        chips.set_focusable(False)
        self._lexa_chips = []
        for clave, lab in lexa.FILTROS:
            b = Gtk.Button(label=lab)
            b.add_css_class("chip")
            if clave == (self._lexa_filtro or "todas"):
                b.add_css_class("activo")
            try:
                b.set_cursor_from_name("pointer")
            except Exception:
                pass
            b.connect("clicked", lambda *_a, c=clave: self._al_filtro_lexa(c))
            _marcar_accion(b, lambda c=clave: self._al_filtro_lexa(c))
            chips.append(b)
            self._lexa_chips.append((clave, b))
        card.append(chips)

        def pintar():
            abierto = bool(getattr(self, "_lexa_ver_mas", False))
            b_mas.set_label(tx.VER_MENOS if abierto else tx.VER_TODAS)
            chips.set_visible(abierto)
            grupo = getattr(self, "_parejos", None)
            if grupo is not None:
                (grupo.remove_widget if abierto else grupo.add_widget)(card)

        def alternar(*_a):
            self._lexa_ver_mas = not getattr(self, "_lexa_ver_mas", False)
            pintar()
            if not self._lexa_ver_mas:
                self._al_filtro_lexa("todas")   # cerrada no se ven los filtros: vuelve a mostrar todo
            else:
                self._llenar_ordenes_lexa()

        b_mas.connect("clicked", alternar)
        _marcar_accion(b_mas, alternar)
        pintar()
        self._lexa_ordenes_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self._lexa_ordenes_box.set_vexpand(True)
        card.append(self._lexa_ordenes_box)
        self._llenar_ordenes_lexa()
        return card

    def _bloque_pedidos_lexa(self):
        card = self._bloque_lexa(tx.LO_QUE_MAS)
        tops = lexa.top_pedidos(n=FILAS_BLOQUE)
        if not tops:
            card.append(_lab(tx.SIN_REPETIDOS, "vacio", wrap=True))
            return card
        max_n = max(int(t.get("n") or 1) for t in tops) or 1
        filas = []
        for i, t in enumerate(tops):
            n = int(t.get("n") or 0)
            fila = acomodo.fila(sep=px(12))
            fila.add_css_class("fila-bloque")
            flab = _lab_corta(t.get("frase") or "", "cuerpo", 26)
            flab.set_tooltip_text(t.get("frase") or "")
            fila.append(acomodo.marcar(flab, comodo=px(170)))     # la misma columna en todas: las barras arrancan juntas
            cuenta = _lab("0" if self._debe_animar() else str(n), "meta")

            def al_valor(k, lab=cuenta, n=n):
                lab.set_text(str(int(round(n * k))))

            barra = barra_pedido(
                Gtk, n / max_n, retraso_ms=140 + 70 * i, al_valor=al_valor,
                reducir_fn=lambda: not self._debe_animar(), color=_dib._acento)
            barra.set_valign(Gtk.Align.CENTER)
            barra.set_size_request(px(48), 14)
            fila.append(barra)
            cuenta.set_size_request(px(34), -1)
            cuenta.set_xalign(1)
            fila.append(cuenta)
            filas.append(fila)
        self._poner_filas(card, filas)
        return card

    def _bloque_no_entendio(self):
        cambios = lexa.repaso_cambios()
        b_apr = _boton(tx.LEXA_VER_APRENDIDO, "boton-ghost",
                       lambda: self._dialogo_aprendido(cambios)) if cambios else None
        card = self._bloque_lexa(tx.LEXA_NO_ENTENDI, b_apr)
        card.set_tooltip_text(tx.LEXA_NO_ENTENDI_DET)
        perdidas = lexa.no_entendidas(n=FILAS_BLOQUE)
        if not perdidas:
            card.append(_lab(tx.SIN_NO_ENTENDIDAS, "vacio", wrap=True))
        filas = []
        for i, pe in enumerate(perdidas):
            fila = acomodo.fila(sep=px(12))
            fila.add_css_class("fila-bloque")
            if self._debe_animar():
                fila.set_opacity(0.0)
                GLib.timeout_add(
                    300 + 60 * i,
                    lambda f=fila: (f.add_css_class("item-entra"), f.set_opacity(1.0), False)[-1],
                )
            flab = _lab_corta(f"“{pe['frase']}”", "cuerpo", 40)
            flab.set_tooltip_text(f"{pe['frase']} · {tx.una_o_n_veces(pe['n'])}")
            flab.set_hexpand(True)
            fila.append(acomodo.marcar(flab, comodo=px(210)))
            fila.append(acomodo.marcar(_lab(tx.una_o_n_veces(pe["n"]), "meta"), acomodo.OPCIONAL))
            ref = {}
            b_ens = _boton(
                tx.LEXA_ENSENAR, "boton-vidrio",
                lambda f=pe["frase"], r=ref, fl=fila: self._dialogo_ensenar(f, r.get("b"), fl),
            )
            b_ens.add_css_class("boton-mini")
            b_ens.set_valign(Gtk.Align.CENTER)
            ref["b"] = b_ens
            fila.append(b_ens)
            filas.append(fila)
        self._poner_filas(card, filas)
        return card

    def _bloque_mejora(self):
        semanas = lexa.acierto_por_semana()
        res = lexa.resolucion_mes()
        b_det = _boton(tx.VER_DETALLE, "boton-ghost",
                       lambda: self._dialogo_resolucion(res)) if sum(res.values()) else None
        card = self._bloque_lexa(tx.LEXA_MEJORA, b_det)
        if len(semanas) < 2:
            card.append(_lab(tx.MEJORA_FALTAN, "vacio", wrap=True))
            return card
        card.append(_lab(tx.frase_mejora(semanas[-1]["pct"], semanas[-2]["pct"]), "meta", wrap=True, lineas=1))
        etiq = []
        for w_ in semanas:
            d_ = w_["lunes"]
            etiq.append(f"{int(d_[8:10])} " + tx.MESES_CORTO[int(d_[5:7]) - 1])
        graf = linea_tendencia(Gtk, [w_["pct"] for w_ in semanas], etiq, alto=px(56),
                               reducir_fn=lambda: not self._debe_animar())
        graf.set_vexpand(True)
        card.append(graf)
        return card

    def _bloque_semanas_lexa(self):
        card = self._bloque_lexa(tx.LEXA_MAPA_CALOR)
        grid = lexa.mapa_calor()
        if not any(any(f) for f in grid):
            card.append(_lab(tx.SIN_ORDENES_4S, "vacio", wrap=True))
            return card
        mapa = mapa_calor(Gtk, grid, reducir_fn=lambda: not self._debe_animar(), alto=px(98))
        mapa.set_vexpand(True)
        card.append(mapa)
        return card

    def _dialogo_lista(self, titulo, cuerpo, caja):
        dlg = Adw.AlertDialog(heading=titulo, body=cuerpo)
        dlg.set_extra_child(caja)
        dlg.add_response("cerrar", tx.BTN_CERRAR)
        dlg.set_close_response("cerrar")
        dlg.set_default_response("cerrar")
        dlg.present(self)
        return dlg

    def _dialogo_aprendido(self, cambios):
        """Lo que Lexa aprendió sola, cada cosa con su «Deshacer»."""
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        ref = {}

        def deshacer(cid):
            if ref.get("d") is not None:
                ref["d"].close()
            self._deshacer_aprendido(cid)

        for i, ca in enumerate(cambios):
            if i:
                caja.append(_sep())
            if ca.get("tipo") == "correccion":
                txt = tx.AHORA_ES.format(mala=ca.get("mala"), buena=ca.get("buena"))
            else:
                txt = tx.OLVIDO_FRASE.format(frase=ca.get("frase"))
            fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            flab = _lab(txt, "cuerpo", wrap=True)
            flab.set_hexpand(True)
            flab.set_valign(Gtk.Align.CENTER)
            fila.append(flab)
            fila.append(_boton(tx.LEXA_REPASO_DESHACER, "boton-vidrio",
                               lambda c=ca.get("id"): deshacer(c)))
            caja.append(fila)
        ref["d"] = self._dialogo_lista(tx.LEXA_REPASO, tx.LEXA_REPASO_DET, caja)

    def _dialogo_resolucion(self, res):
        """Quién resolvió cada orden del mes, en palabras y con su parte del total."""
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        caja.append(barra_apilada(Gtk, [
            (tx.RESUELTO_SOLA, res["local"], "acento"), (tx.RESUELTO_IA, res["ia"], "claro"),
            (tx.CHARLA, res["charla"], "gris"), (tx.NO_ENTENDIO, res["fallo"], "grafito"),
        ], reducir_fn=lambda: not self._debe_animar()))
        caja.set_size_request(px(400), -1)
        self._dialogo_lista(tx.COMO_SE_RESOLVIO, tx.COMO_SE_RESOLVIO_DET, caja)

    def _deshacer_aprendido(self, cid):
        def trabajo():
            ok = lexa.repaso_deshacer(cid)
            GLib.idle_add(fin, ok)

        def fin(ok):
            self.aviso(tx.LISTO_DESHICE if ok else tx.NO_PUDE, check=ok)
            self._recargar()
            return False

        threading.Thread(target=trabajo, daemon=True).start()

    def _dialogo_ensenar(self, frase, boton=None, fila=None):
        dlg = Adw.AlertDialog(
            heading=tx.LEXA_ENSENAR_TIT,
            body=tx.LEXA_OYO.format(frase=frase),
        )
        entrada = Gtk.Entry()
        entrada.set_placeholder_text(tx.EJ_ABRI_YOUTUBE)
        entrada.set_activates_default(True)
        dlg.set_extra_child(entrada)
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("ok", tx.LEXA_ENSENAR)
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_close_response("cancel")
        dlg.set_default_response("ok")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "ok":
                return
            buena = entrada.get_text()
            if not buena.strip():
                self.aviso(tx.ESCRIBI_QUE_QUERIAS)
                return
            self.aviso(tx.PROBANDO_SEGUROS)
            if boton is not None:
                boton.set_sensitive(False)

            def work():
                ok, msg = lexa.ensenar(frase, buena)
                GLib.idle_add(fin, ok, msg)

            def fin(ok, msg):
                self.aviso(msg, check=ok)
                if boton is not None:
                    if ok and fila is not None:
                        self._animar(fila, 1.0, 0.0, 260, lambda v: fila.set_opacity(v))
                        GLib.timeout_add(300, lambda: fila.set_visible(False) or False)
                    else:
                        boton.set_sensitive(True)
                return False

            threading.Thread(target=work, daemon=True).start()

        dlg.choose(self, None, done)

    def _arreglar_lexa(self):
        """Botón «Arreglar» del estado de Lexa: si falta el agente de voz ofrece instalarlo; si no, va a Sistema."""
        if lexa.voz_cmd() is None:
            falta = instalar.pendiente("voz")
            if falta:
                return self._dialogo_instalar(falta, self._refrescar_estado_lexa)
        self.mostrar("ajustes", pestana="sistema")

    def _al_hablar_lexa(self):
        if lexa.voz_cmd() is not None and not lexa.microfono_disponible():
            self.aviso(tx.INICIO_SIN_MIC)   # sin micrófono no hay nada que escuchar: no decir que escucha
            return
        ok, motivo = lexa.iniciar_escucha()
        if ok:
            self.aviso(tx.LEXA_HABLAR, check=True)
            self._refrescar_estado_lexa()
        else:
            self.aviso(motivo or tx.NO_PUDE_ABRIR_LEXA)
    def _llenar_ordenes_lexa(self):
        box = getattr(self, "_lexa_ordenes_box", None)
        if box is None:
            return
        self._vaciar(box)
        filtro = self._lexa_filtro or "todas"
        ordenes = lexa.leer_ordenes(
            filtro=filtro, n=lexa.N_ORDENES if getattr(self, "_lexa_ver_mas", False) else FILAS_BLOQUE)
        if not ordenes:
            box.append(_lab(
                tx.SIN_ORDENES_LOG
                if filtro == "todas" else tx.NOTAS_VACIO_FILTRO,
                "vacio", wrap=True,
            ))
            return
        filas = []
        t0 = lexa.cambio_deshacible()
        ultima = lexa.orden_del_cambio(ordenes, t0)
        for i, o in enumerate(ordenes):
            if i:
                box.append(_sep())
            fila = acomodo.fila(sep=px(12))
            fila.add_css_class("fila-bloque")
            fila.set_hexpand(True)
            punto_o = Gtk.Box()
            punto_o.add_css_class("punto-orden")
            punto_o.add_css_class("orden-" + {
                "OK": "local", "OK-APR": "aprendido", "OK-IA": "ia", "OK-CHARLA": "charla",
                "CHARLA": "charla", "NOMATCH": "fallo",
            }.get(o.get("tipo") or "", "fallo"))
            punto_o.set_valign(Gtk.Align.CENTER)
            punto_o.set_tooltip_text(lexa._etiqueta_tipo(o.get("tipo") or "") or tx.RESUELTO_SOLA)
            fila.append(punto_o)
            frase = o.get("frase") or ""
            if o.get("sensible") and "diciendo" in frase.lower():
                frase = frase.split("diciendo", 1)[0].strip()
            flab = _lab_corta(frase, "cuerpo", 40)
            flab.set_hexpand(True)
            hizo = (o.get("resultado") or "").removesuffix(tx.PUNTO_IA)
            flab.set_tooltip_text(" · ".join(x for x in (frase, hizo) if x))
            fila.append(acomodo.marcar(flab, comodo=px(190)))      # igual en todas: o se ve en todas o en ninguna
            rlab = _lab_corta(hizo, "meta", 18)
            rlab.set_size_request(px(96), -1)
            rlab.set_tooltip_text(o.get("resultado") or "")
            fila.append(acomodo.marcar(rlab, acomodo.OPCIONAL))
            if o is ultima:
                b_d = _boton(tx.BTN_DESHACER, "boton-ghost boton-mini", lambda: self._al_deshacer_orden(t0))
                b_d.set_tooltip_text(tx.BARRA_DESHACER_TIP)
                fila.append(b_d)
            f_iso = o.get("fecha") or ""
            hora = formatear_hora(f_iso) if o.get("hoy") else (
                f"{int(f_iso[8:10])} {tx.MESES_CORTO[int(f_iso[5:7]) - 1]}" if f_iso[5:10].replace("-", "").isdigit() else f_iso)
            hlab = _lab(hora, "meta")
            hlab.set_size_request(px(44), -1)
            hlab.set_xalign(1)
            hlab.set_tooltip_text(f_iso)
            fila.append(hlab)
            filas.append(fila)
            box.append(fila)
            if self._debe_animar() and i < 12:
                fila.set_opacity(0.0)
                GLib.timeout_add(
                    40 + 32 * i,
                    lambda f=fila: (f.add_css_class("item-entra"), f.set_opacity(1.0), False)[-1],
                )

        if not getattr(self, "_lexa_ver_mas", False):
            self._repartir(filas)

    def _al_deshacer_orden(self, t0):
        def trabajo():
            ok = lexa.deshacer_orden(t0)

            def fin():
                self.aviso(tx.BARRA_DESHECHO if ok else tx.NO_DESHACER, check=ok)
                self._llenar_ordenes_lexa()
                return False
            GLib.idle_add(fin)
        threading.Thread(target=trabajo, daemon=True).start()

    def _al_filtro_lexa(self, clave):
        self._lexa_filtro = clave or "todas"
        for c, b in getattr(self, "_lexa_chips", []) or []:
            if c == self._lexa_filtro:
                b.add_css_class("activo")
            else:
                b.remove_css_class("activo")
        self._llenar_ordenes_lexa()

    def _al_abrir_log(self):
        r = lexa.abrir_log()
        if r:
            self.aviso(tx.LOG_LEXA, check=True)
        else:
            self.aviso(tx.NO_PUDE_ABRIR_LOG)

    def _al_modo_charla(self):
        cmd = lexa.modo_charla_cmd()
        if cmd is None:
            self.aviso(lexa.modo_charla_motivo() or tx.CHARLA_NO_INSTALADO)
            return
        try:
            import subprocess
            subprocess.Popen(
                [str(cmd)],
                start_new_session=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError as err:
            self.aviso(error_humano(err) if str(err) else tx.NO_PUDE_ABRIR_CHARLA)
            return
        self.aviso(tx.MODO_CHARLA)

    def _pag_grabaciones(self, seccion="grabaciones"):
        """Conversaciones o Notas de voz. Se ve una sola cosa por vez: el inicio (un botón y la lista) o lo que
        se eligió, con «volver» arriba: el resumen de un lado y lo que se dijo del otro. Sin pestañas ni filtros."""
        self._grab_dueno = seccion
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        root.set_hexpand(True)
        root.set_vexpand(True)

        cuerpo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        cuerpo.add_css_class("pagina")
        cuerpo.add_css_class("pagina-justa")
        cuerpo.add_css_class("pagina-grab")      # estilo simple solo en estas páginas (css._css_grab_simple)
        cuerpo.set_vexpand(True)

        def columna(hijo, ancho=GRAB_ANCHO):
            """Al medio y sin estirarse: un renglón de lado a lado de la pantalla no se puede leer."""
            clamp = Adw.Clamp()
            try:
                clamp.set_unit(Adw.LengthUnit.PX)
            except (AttributeError, TypeError):
                pass
            clamp.set_maximum_size(px(ancho))
            clamp.set_tightening_threshold(px(ancho))
            clamp.set_hexpand(True)
            clamp.set_vexpand(True)
            clamp.set_child(hijo)
            return clamp

        def desplazable(hijo):
            sw = Gtk.ScrolledWindow()
            sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            sw.set_hexpand(True)
            sw.set_child(hijo)
            return sw

        # ---- Inicio: el botón para grabar, cuatro números, la lista y, al lado, lo que quedó por hacer.
        inicio = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_BLOQUES)
        inicio.append(self._cabecera_pagina(seccion))
        inicio.append(self._heroe(contenido=self._acciones_grabar(),
                                  ejemplos=() if seccion == "notas" else tx.EJEMPLOS_GRABAR))
        self._grab_numeros = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        inicio.append(self._grab_numeros)
        busca = Gtk.SearchEntry()
        self._busca_lista = busca
        busca.set_placeholder_text(tx.NOTAS_BUSCAR)
        busca.set_text(self._llamada_q)
        busca.connect("search-changed", self._al_buscar_llamada)
        busca.connect("activate", lambda *_: self._flush_busca_llamada())
        self._lista_llamadas = Gtk.ListBox()
        self._lista_llamadas.add_css_class("lista-llamadas")
        self._lista_llamadas.set_selection_mode(Gtk.SelectionMode.NONE)
        self._lista_llamadas.connect("row-activated", self._al_abrir_llamada)
        lista_sw = desplazable(self._lista_llamadas)
        lista_sw.set_vexpand(True)
        lista_sw.set_min_content_height(px(ALTO_BLOQUE * 2))
        lista = self._bloque_lexa(tx.GRAB_LISTA_NOTAS if seccion == "notas" else tx.GRAB_LISTA, alto=0)
        lista.append(busca)
        lista.append(lista_sw)
        self._grab_lado = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_BLOQUES)
        self._grab_lado.set_hexpand(True)
        self._lista_panel = self._par(lista, self._grab_lado, sep=SEPARACION_BLOQUES)
        self._lista_panel.set_vexpand(True)
        inicio.append(self._lista_panel)
        self._grab_primera = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self._grab_primera.set_vexpand(True)
        self._grab_primera.append(self._vacio_amigable(tx.GRAB_VACIO_NOTAS_DET) if seccion == "notas"
                                  else self._pasos_grab())
        inicio.append(self._grab_primera)
        self._grab_firma = None

        # ---- Lo elegido: arriba «volver» y Borrar. A la izquierda el resumen, qué hay que hacer y, fijos,
        # Copiar y Guardar. A la derecha lo que se dijo y, fijo, el reproductor. Cada lado se desplaza solo.
        detalle = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(12))
        arriba = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(8))
        self._grab_volver = _boton(tx.GRAB_VOLVER_NOTAS if seccion == "notas" else tx.GRAB_VOLVER,
                                   "boton-ghost volver-lista", self._grab_atras)
        arriba.append(self._grab_volver)
        hueco = Gtk.Box()
        hueco.set_hexpand(True)
        arriba.append(hueco)
        self._grab_acciones = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        arriba.append(self._grab_acciones)
        detalle.append(arriba)
        panel = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        panel.add_css_class("panel-grab")
        panel.add_css_class("detalle-notas")
        panel.set_homogeneous(True)
        panel.set_vexpand(True)
        panel.set_overflow(Gtk.Overflow.HIDDEN)      # las esquinas redondeadas recortan también el scroll

        def lado(clase):
            caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            caja.add_css_class(clase)
            caja.set_hexpand(True)
            texto = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            texto.set_hexpand(True)
            texto.set_vexpand(True)
            sw = desplazable(texto)
            sw.set_vexpand(True)
            panel.append(caja)
            return caja, texto, sw

        self._lado_resumen, self._llamadas_detalle, self._det_sw = lado("lado-resumen")
        self._lado_dicho, self._trans_doc, self._trans_sw = lado("lado-dicho")
        self._preg_dock = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(8))
        self._preg_dock.add_css_class("dock-preguntar")
        self._preg_dock.set_visible(False)
        self._grab_pie = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(10))
        self._grab_pie.add_css_class("pie-grab")
        for parte in (self._det_sw, self._preg_dock, self._grab_pie):
            self._lado_resumen.append(parte)
        self._dicho_cab = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(8))
        self._dicho_cab.add_css_class("dicho-cab")
        self._busca_bar = self._armar_busca_trans()
        self._esc_dock = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(4))
        self._esc_dock.add_css_class("dock-escuchar")
        self._esc_dock.set_visible(False)
        for parte in (self._dicho_cab, self._busca_bar, self._trans_sw, self._esc_dock):
            self._lado_dicho.append(parte)
        detalle.append(panel)

        self._modo_lista = "grabaciones"
        sel = (llamadas.obtener(self._llamada_sel) or {}) if self._llamada_sel else {}
        if not sel or ((sel.get("tipo") or "") == "nota") != (seccion == "notas"):
            self._llamada_sel = None        # borrada, o es de la otra página
        self._grab_columna = columna(detalle, GRAB_ANCHO_LADOS)
        portada = desplazable(inicio)
        portada.set_vexpand(True)
        self._grab_partes = (portada, self._segun_ancho(self._grab_columna))
        for parte in self._grab_partes:
            cuerpo.append(parte)
        self._llenar_lista_llamadas()
        self._llenar_detalle_llamada()
        self._grab_ver()
        root.append(cuerpo)
        return root

    def _segun_ancho(self, hijo):
        """Avisa cuando no entran los dos lados: ahí se ve uno por vez."""
        self._grab_angosto = False
        try:
            caja = Adw.BreakpointBin()
            corte = Adw.Breakpoint.new(Adw.BreakpointCondition.parse(f"max-width: {px(GRAB_ANGOSTO)}px"))
        except (AttributeError, TypeError):
            return hijo                 # libadwaita vieja: siempre los dos lados
        caja.set_size_request(px(260), px(200))
        caja.set_vexpand(True)
        caja.set_child(hijo)

        def cambio(angosto):
            self._grab_angosto = angosto
            self._grab_mostrar_tab(getattr(self, "_grab_tab_activa", None) or "resumen")
        corte.connect("apply", lambda *_a: cambio(True))
        corte.connect("unapply", lambda *_a: cambio(False))
        caja.add_breakpoint(corte)
        return caja

    def _acciones_grabar(self):
        """Arriba de todo, lo único que se hace en esta página, con lo que hace escrito adentro. En
        Conversaciones, mientras graba, en su lugar queda una franja: cuánto va, si se escucha, Marcar y Terminar."""
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        caja.add_css_class("tarjeta-grabar")
        caja.set_hexpand(True)

        def accion(titulo, sub, clase, adorno, fn, pastilla=""):
            """pastilla: el texto va suelto y la acción se ve en una cápsula a la derecha, como el botón
            principal del resto de la app (antes todo el ancho era un bloque gris)."""
            b = Gtk.Button()
            b.add_css_class("accion-grab")
            b.add_css_class(clase)
            b.set_hexpand(True)
            fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(14))
            fila.set_valign(Gtk.Align.CENTER)
            adorno.set_halign(Gtk.Align.CENTER)
            adorno.set_valign(Gtk.Align.CENTER)
            if pastilla:
                b.add_css_class("accion-pastilla")
                capsula = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(8))
                capsula.add_css_class("pastilla-grabar")
                capsula.set_valign(Gtk.Align.CENTER)
                capsula.append(adorno)
                capsula.append(_lab(pastilla, "pastilla-grabar-txt"))
            else:
                hueco = Gtk.Box()
                hueco.set_size_request(px(24), -1)
                hueco.set_homogeneous(True)
                hueco.append(adorno)
                fila.append(hueco)
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            col.set_hexpand(True)
            col.set_size_request(0, -1)
            col.set_valign(Gtk.Align.CENTER)
            t, d = _lab(titulo, "grabar-tit"), _lab(sub, "grabar-sub", wrap=True, lineas=4)
            col.append(t)
            col.append(d)
            fila.append(col)
            if pastilla:
                fila.append(capsula)
            b.set_child(fila)
            b.connect("clicked", lambda *_a: fn())
            _marcar_accion(b, fn)
            try:
                b.set_cursor_from_name("pointer")
                b.update_property([Gtk.AccessibleProperty.LABEL], [f"{titulo}. {sub}"])
            except Exception:
                pass
            return b, t, d

        if self._grab_dueno == "notas":
            caja.append(self._accion_nota(accion))
            return caja
        punto = Gtk.Box()
        punto.add_css_class("punto-rojo")
        b_llamada, _t, _d = accion(tx.GRABAR_TIT, tx.GRABAR_SUB, "accion-llamada", punto, self._al_grabar,
                                    pastilla=tx.BTN_GRABAR)
        b_llamada.set_tooltip_text(tx.TIP_GRABAR)
        self._acciones_libres = b_llamada
        caja.append(b_llamada)

        franja = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(14))
        franja.add_css_class("franja-grabando")
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(4))
        col.set_hexpand(True)
        col.set_size_request(0, -1)
        col.set_valign(Gtk.Align.CENTER)
        self._lab_grab_tiempo = _lab(tx.GRABANDO_CERO, "grabar-tit")
        col.append(self._lab_grab_tiempo)
        self._lab_grab_sub = _lab(tx.GRAB_EN_CURSO_SUB, "grabar-sub", wrap=True, lineas=2)
        col.append(self._lab_grab_sub)
        franja.append(col)
        nivel = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        nivel.add_css_class("nivel-audio")
        nivel.set_valign(Gtk.Align.CENTER)
        nivel.set_size_request(px(120), -1)
        nivel.set_tooltip_text(tx.GRAB_NIVEL_TIP)
        lleno = Gtk.Box()
        lleno.add_css_class("nivel-audio-lleno")
        lleno.set_size_request(0, -1)
        self._barra_nivel = lleno
        nivel.append(lleno)
        franja.append(nivel)
        b_marcar = _boton(tx.GRAB_MARCAR, "boton-vidrio", self._al_marcar_momento)
        b_marcar.set_tooltip_text(tx.GRAB_MARCAR_TIP)
        franja.append(b_marcar)
        franja.append(self._boton_grabar())
        self._franja_grabando = franja
        caja.append(franja)
        self._actualizar_ui_grabacion(bool(self._grabando))
        return caja

    def _accion_nota(self, accion):
        mic = Gtk.Image.new_from_icon_name("audio-input-microphone-symbolic")
        mic.set_pixel_size(px(20))
        b_nota, t_nota, d_nota = accion(tx.NOTA_RAPIDA, tx.GRAB_NOTA_SUB, "accion-llamada", mic, self._al_nota_rapida)

        def pintar_nota(estado):
            t_nota.set_text({"grabando": tx.GRAB_NOTA_TERMINAR,
                             "procesando": tx.NOTA_RAPIDA_TRANS}.get(estado, tx.NOTA_RAPIDA))
            d_nota.set_texto({"grabando": tx.GRAB_NOTA_ESCUCHO,
                             "procesando": tx.GRAB_NOTA_ESPERA}.get(estado, tx.GRAB_NOTA_SUB))
            if estado == "grabando":
                b_nota.add_css_class("activa")
            else:
                b_nota.remove_css_class("activa")
        b_nota._lexa_pintar = pintar_nota
        b_nota._lexa_tip = tx.NOTA_RAPIDA_TIP
        b_nota.set_tooltip_text(tx.NOTA_RAPIDA_TIP)
        self._btn_nota = b_nota
        voz = self._voz_activa()
        if voz is not None:                     # la página se rearmó en medio de una nota
            self._pintar_boton_voz(b_nota, voz.get("estado") or "grabando")
        return b_nota

    def _al_marcar_momento(self):
        from flow_lexa import marcas
        try:
            ok, marca = marcas.marcar_en_curso()
        except Exception:
            ok, marca = False, ""
        if ok:
            self.aviso(tx.PILDORA_MARCADA.format(marca=marca), check=True)
        else:
            self.aviso(tx.GRAB_MARCAR_NO)

    def _grab_ver(self, detalle=None):
        """El inicio (botón y lista) o la reunión elegida: nunca los dos juntos."""
        if detalle is not None:
            self._grab_en_detalle = bool(detalle)
        partes = getattr(self, "_grab_partes", None)
        if partes is None:
            return
        en_detalle = self._grab_abierta()
        partes[0].set_visible(not en_detalle)
        partes[1].set_visible(en_detalle)
        if not en_detalle:
            self._esc_pausar()      # sin los controles a la vista no sigue sonando

    def _grab_abierta(self):
        return bool(getattr(self, "_grab_en_detalle", False)) and self._llamada_sel is not None

    def _grab_atras(self):
        """Un solo botón para volver, siempre en el mismo lugar: de «todo lo que se dijo» al resumen, y del
        resumen a la lista."""
        if getattr(self, "_grab_tab_activa", None) == "trans":
            self._grab_mostrar_tab("resumen")
            return
        lid = self._llamada_sel
        self._grab_ver(detalle=False)
        fila = self._lista_llamadas.get_first_child()
        while fila is not None:                 # el foco vuelve a la que se estaba leyendo
            if getattr(fila, "lid", None) == lid:
                fila.grab_focus()
                break
            fila = fila.get_next_sibling()

    def _al_abrir_llamada(self, _lista, row):
        lid = getattr(row, "lid", None)
        if lid is None:
            return
        self._llamada_sel = lid
        self._grab_tab_mem = (None, None)       # siempre se abre en el resumen
        self._cerrar_busca_trans()
        self._preg_abierta = None
        self._llenar_detalle_llamada()
        self._grab_ver(detalle=True)
        self._det_sw.get_vadjustment().set_value(0)
        self._trans_sw.get_vadjustment().set_value(0)
        self._grab_volver.grab_focus()
        self._resumir_si_falta(lid)

    def _resumir_si_falta(self, lid):
        """Una conversación sin resumen se resume sola al abrirla (si el automático está prendido, hay clave
        y no sale cara). Si falla no insiste: queda el botón."""
        c = llamadas.obtener(lid) or {}
        if (not c.get("transcripcion") or (c.get("resumen") or "").strip() or c.get("estado")
                or (c.get("tipo") or "") == "nota" or lid in self._resumiendo
                or not ajustes.resumir_llamadas_auto() or self._sin_clave_ia()
                or resumen.necesita_confirmar(self._texto_costo_resumen(lid))):
            return False
        self._al_reresumir(lid, None)
        return True

    def _al_tocar_menu(self, row):
        """Tocar «Conversaciones» en el menú estando adentro de una vuelve a la lista."""
        self._alternar_lado(False)
        if getattr(row, "clave", None) in GRAB_PAGINAS and row.clave == self._grab_dueno:
            self._grab_ver(detalle=False)

    def _refrescar_grab(self):
        if getattr(self, "_lista_llamadas", None) is not None:
            self._llenar_lista_llamadas()
            self._llenar_detalle_llamada()

    def _visibles_llamadas(self):
        override = getattr(self, "_visibles_override", None)
        if callable(override):
            return override()
        notas = self._grab_dueno == "notas"
        return [c for c in llamadas.listar(self._llamada_q, tipo="")
                if ((c.get("tipo") or "") == "nota") == notas]

    def _grab_vacio(self):
        """La búsqueda no encontró nada: qué se buscaba y cómo salir de ahí."""
        row = Gtk.ListBoxRow()
        row.set_activatable(False)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.add_css_class("fila-llamada")
        box.add_css_class("vacio-lista")
        box.append(_lab(tx.GRAB_VACIO_BUSCA.format(q=(self._llamada_q or "").strip()), "vacio", wrap=True))
        box.append(_boton(tx.GRAB_BORRAR_BUSCA, "boton-vidrio", self._borrar_busqueda_grab))
        row.set_child(box)
        return row

    def _borrar_busqueda_grab(self):
        entrada = getattr(self, "_busca_lista", None)
        if entrada is not None:
            entrada.set_text("")  # dispara search-changed y refresca la lista
        else:
            self._llamada_q = ""
            self._llenar_lista_llamadas()

    def _sin_clave_ia(self):
        return not (claves.tiene_ia() or claves.tiene_anthropic())

    def _falta_modelo(self):
        from flow_lexa import transcribir
        return transcribir.modelo_local_estado() == "sin_modelo"

    def _texto_fallo(self, txt):
        return grab_estados.es_texto_fallo(txt)

    def _bloque_con_accion(self, texto, boton, al_clic, clase="boton-principal"):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.add_css_class("bloque-estado")
        box.append(_lab(texto, "cuerpo", wrap=True))
        box.append(_boton(boton, clase, al_clic))
        return box

    def _bloque_resumen_fallo(self, c):
        """Resumen que no se pudo hacer: qué pasó y el único botón que lo arregla."""
        if not (c.get("transcripcion") or []):
            # Sin transcripción: se procesa de nuevo desde el audio que quedó guardado.
            return self._bloque_con_accion(
                (c.get("resumen") or "").strip() or tx.GRAB_PROCESO_FALLO,
                tx.NOTAS_PROCESAR_NUEVO, lambda i=c["id"]: self._al_procesar_incompleta(i))
        if self._sin_clave_ia():
            return self._bloque_con_accion(
                tx.GRAB_SIN_KEY, tx.PREG_ABRIR_CLAVES, lambda: self._abrir_conectar("ia"))
        txt = (c.get("resumen") or "").strip()
        if not txt or self._texto_fallo(txt):
            txt = tx.GRAB_RESUMEN_FALLO
        prob = self._problema("ia")
        if prob in ("saldo", "clave"):      # reintentar no alcanza: primero hay que arreglar la cuenta
            return self._bloque_con_accion(
                self._texto_problema("ia", prob), tx.ARREGLAR, lambda: self._abrir_conectar("ia"))
        return self._bloque_con_accion(
            txt, tx.GRAB_REINTENTAR, lambda i=c["id"]: self._al_reresumir(i, None))

    def _bloque_modelo_falta(self):
        return self._bloque_con_accion(tx.GRAB_SIN_MODELO, tx.DESCARGAR, self._bajar_modelo_grab)

    def _bajar_modelo_grab(self):
        self.aviso(tx.ARREGLANDO)

        def work():
            try:
                ok, msg = arreglar.ejecutar("modelo_local")
            except Exception:
                ok, msg = False, tx.ARR_ERROR.format(err="")

            def listo():
                self.aviso(msg, check=ok)
                self._llenar_detalle_llamada()
                return False
            GLib.idle_add(listo)

        threading.Thread(target=work, daemon=True).start()

    def _llenar_lista_llamadas(self):
        card = self._lista_llamadas
        if card is None:
            return
        hijo = card.get_first_child()
        while hijo is not None:
            nxt = hijo.get_next_sibling()
            card.remove(hijo)
            hijo = nxt
        visibles = self._visibles_llamadas()
        busca = getattr(self, "_busca_lista", None)
        if busca is not None:                   # con pocas filas se ven todas: el buscador recién ayuda después
            busca.set_visible(bool(self._llamada_q) or len(visibles) >= BUSCAR_DESDE)
        nada = not visibles and not (self._llamada_q or "").strip()
        self._lista_panel.set_visible(not nada)
        self._grab_primera.set_visible(nada)        # todavía no hay ninguna: cómo funciona, en tres pasos
        self._llenar_resumen_grab(nada)
        if not visibles:
            if not nada:
                card.append(self._grab_vacio())
            return
        primera = not self._ids_llamadas_vistos
        grupo_prev = None
        for c in visibles:
            g = grupo_dia(c.get("fecha"))
            if g != grupo_prev:
                grupo_prev = g
                hrow = Gtk.ListBoxRow()
                hrow.set_selectable(False)
                hrow.set_activatable(False)
                hrow.set_sensitive(False)
                hrow.add_css_class("grupo-header")
                hbox = Gtk.Box()
                hbox.add_css_class("fila-llamada")
                hbox.append(_lab(g, "grupo-dia"))
                hrow.set_child(hbox)
                card.append(hrow)
            row = Gtk.ListBoxRow()
            row.lid = c["id"]
            if (not primera) and c["id"] not in self._ids_llamadas_vistos:
                row.add_css_class("item-entra")
            self._ids_llamadas_vistos.add(c["id"])
            try:
                row.set_cursor_from_name("pointer")
            except Exception:
                pass
            box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            box.add_css_class("fila-llamada")
            box.set_valign(Gtk.Align.CENTER)
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            col.set_hexpand(True)
            col.set_valign(Gtk.Align.CENTER)
            col.set_size_request(0, -1)
            col.append(_lab(c["titulo"], "fila-titulo", wrap=True, lineas=1))
            hora = formatear_hora(c.get("fecha"))
            dur = formatear_duracion(c.get("duracion"))
            meta_txt = f"{hora} · {dur}" if dur else hora
            faltan = self._tareas_que_faltan(c)
            est = c.get("estado") or ""
            if est in ("transcribiendo", "resumiendo"):
                meta_txt = tx.GRAB_FILA_PROCESO
            elif faltan:
                meta_txt += " · " + (tx.GRAB_FILA_TAREA if faltan == 1 else tx.GRAB_FILA_TAREAS.format(n=faltan))
            col.append(_lab(meta_txt, "fila-meta", wrap=True, lineas=1))
            box.append(col)
            flecha = Gtk.Image.new_from_icon_name("go-next-symbolic")      # se abre: no es solo un renglón
            flecha.add_css_class("fila-flecha")
            flecha.set_pixel_size(px(14))
            box.append(flecha)
            row.set_child(box)
            card.append(row)

    def _llenar_resumen_grab(self, nada):
        """Los números y los dos bloques al lado de la lista. No dependen de lo que se busca."""
        self._grab_numeros.set_visible(not nada)
        if nada:
            self._grab_firma = None
            return
        notas = self._grab_dueno == "notas"
        todas = [c for c in llamadas.listar("", tipo="") if ((c.get("tipo") or "") == "nota") == notas]
        firma = [paths.hoy()] + [(c["id"], c.get("titulo"), c.get("duracion"), c.get("estado"), c.get("resumen"),
                 [(t["id"], t.get("texto"), t.get("hecha")) for t in c.get("tareas") or []]) for c in todas]
        if firma == self._grab_firma:
            return              # nada cambió: no se rearma ni se vuelven a contar los números
        self._grab_firma = firma
        for caja in (self._grab_numeros, self._grab_lado):
            while caja.get_first_child() is not None:
                caja.remove(caja.get_first_child())
        dur = lambda c: int(c.get("duracion") or 0)
        dias = [(paths.hoy() - datetime.timedelta(days=i)).isoformat() for i in range(6, -1, -1)]
        por_dia = [[d, int(round(sum(dur(c) for c in todas if str(c.get("fecha") or "").startswith(d)) / 60.0))]
                   for d in dias]
        faltan = [n for n in (self._tareas_que_faltan(c) for c in todas) if n]
        hechas = sum(1 for c in todas for t in c.get("tareas") or [] if t.get("hecha"))

        def armar(p):
            filas, _antes = periodos.separar(todas, p)
            con_dur = [dur(c) for c in filas if dur(c)]
            return (
                (tx.GRAB_N_CUANTAS, len(filas), str, tx.GRAB_N_TOTAL.format(n=len(todas)), self._mini(periodos.serie(filas, p)), ""),
                (tx.GRAB_N_TIEMPO, sum(con_dur), formatear_duracion, tx.PERIODO_LARGO[p],
                 self._mini(periodos.serie(filas, p, valor=dur)), ""),
                (tx.GRAB_N_HACER, sum(faltan), str, tx.grab_hechas(hechas) if faltan or hechas else tx.AL_DIA,
                 self._barrita(hechas, hechas + sum(faltan)), ""),
                (tx.GRAB_N_TIPICA, int(sum(con_dur) / len(con_dur)) if con_dur else None, formatear_duracion,
                 tx.GRAB_N_TIPICA_DET, self._mini(con_dur[:7][::-1]), ""),
            )
        self._grab_numeros.append(self._bloque_numeros(armar))

        hacer = self._bloque_lexa(tx.GRAB_POR_HACER)
        filas = []
        for c in todas:
            for t in c.get("tareas") or []:
                if t.get("hecha") or len(filas) >= FILAS_BLOQUE:
                    continue
                fila = acomodo.fila(sep=px(12))
                fila.add_css_class("fila-bloque")
                fila.append(self._check_tarea(False, f"l:{t['id']}"))
                txt = _lab(hoy.sin_emoji(t.get("texto")), "cuerpo", wrap=True, lineas=2)
                txt.set_hexpand(True)
                txt.set_valign(Gtk.Align.CENTER)
                txt.set_tooltip_text(f"{t.get('texto') or ''}\n{c.get('titulo') or ''}")
                fila.append(acomodo.marcar(txt, comodo=txt.ancho_natural))
                if t.get("responsable"):
                    fila.append(self._badge_responsable(t["responsable"], corto=True))
                filas.append(fila)
        if filas:
            self._poner_filas(hacer, filas)
        else:
            hacer.append(_lab(tx.GRAB_NADA_POR_HACER, "vacio", wrap=True))
        semana = self._bloque_lexa(tx.ULTIMOS_7)
        semana.append(_lab(tx.GRAB_MIN_SEMANA.format(n=sum(x[1] for x in por_dia)), "meta"))
        if any(x[1] for x in por_dia):
            graf = grafico_barras(Gtk, por_dia, alto=px(64))
            graf.set_vexpand(True)
            graf.set_valign(Gtk.Align.FILL)
            semana.append(graf)
        for b in (hacer, semana):
            b.set_vexpand(True)
            self._grab_lado.append(b)
        self._parejos_grab = _mismo_alto(self._grab_lado)

    def _tareas_que_faltan(self, c):
        """El mismo número en la lista y adentro: sin tildar + pendientes del resumen que no estén repetidos."""
        n = sum(1 for t in (c.get("tareas") or []) if not t.get("hecha"))
        txt = (c.get("resumen") or "").strip()
        en_proceso = (c.get("estado") or "") in ("transcribiendo", "resumiendo")
        if txt and txt != resumen.AVISO_SIN_VOZ and not grab_estados.es_fallo(c.get("estado") or "", txt, en_proceso):
            n += len(resumen.pendientes_nuevos(resumen.separar_resumen(txt)[1], c.get("tareas")))
        return n

    def _al_buscar_llamada(self, entry):
        self._llamada_q = entry.get_text() or ""
        if self._llamada_tid:
            GLib.source_remove(self._llamada_tid)
        self._llamada_tid = GLib.timeout_add(BUSCA_MS, self._flush_busca_llamada)

    def _flush_busca_llamada(self):
        self._llamada_tid = 0
        self._llenar_lista_llamadas()
        self._llenar_detalle_llamada()
        return False

    def _vaciar(self, box):
        hijo = box.get_first_child()
        while hijo is not None:
            nxt = hijo.get_next_sibling()
            box.remove(hijo)
            hijo = nxt

    def _check_tarea(self, hecha, tid):
        btn = Gtk.Button()
        btn.set_tooltip_text(tx.TAREA_DESMARCAR if hecha else tx.TAREA_MARCAR)
        btn.add_css_class("check-boton")
        if hecha:
            btn.add_css_class("hecho")
        btn.set_valign(Gtk.Align.CENTER)
        btn.set_can_focus(True)
        try:
            btn.set_cursor_from_name("pointer")
        except Exception:
            pass
        if hecha:
            ok = Gtk.Image.new_from_icon_name("object-select-symbolic")
            ok.set_pixel_size(px(11))
            ok.add_css_class("check-ok")
            ok.set_halign(Gtk.Align.CENTER)
            ok.set_valign(Gtk.Align.CENTER)
            btn.set_child(ok)
        btn.connect("clicked", lambda *_a, i=tid, h=hecha: self._toggle_tarea(i, not h))
        _marcar_accion(btn, lambda i=tid, h=hecha: self._toggle_tarea(i, not h))
        return btn

    def _toggle_tarea(self, tid, hecha):
        s = str(tid or "")
        uid = s if s.startswith(("t:", "l:")) else f"t:{s}"
        if hecha and str(uid).startswith("t:"):
            _o, tid_n = tareas.partir_uid(uid)
            d = tareas.obtener(tid_n) if tid_n is not None else None
            if d and (d.get("rrule") or "").strip():
                self._preguntar_serie(uid)
                return
        if s.startswith("t:") or s.startswith("l:"):
            tareas.marcar(s, hecha)
        else:
            llamadas.marcar_tarea(tid, hecha)
        if self._pagina in ("inicio", "agenda"):
            self._recargar()
            return
        if getattr(self, "_llamadas_detalle", None) is not None:
            self._llenar_detalle_llamada()
            self._llenar_lista_llamadas()

    def _preguntar_serie(self, uid):
        dlg = Adw.AlertDialog(
            heading=tx.TAREAS_SERIE_TIT,
            body=tx.TAREAS_SERIE_BODY,
        )
        dlg.add_response("esta", tx.TAREAS_COMPLETAR_ESTA)
        dlg.add_response("detener", tx.TAREAS_DETENER_SERIE)
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.set_response_appearance("esta", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_close_response("cancel")
        dlg.set_default_response("esta")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r == "esta":
                tareas.marcar(uid, True, serie="esta")
            elif r == "detener":
                tareas.marcar(uid, True, serie="detener")
            else:
                return
            self._recargar()

        dlg.choose(self, None, done)

    def _vacio_amigable(self, titulo, sub=None):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.add_css_class("vacio-amigable")
        box.set_halign(Gtk.Align.CENTER)
        box.set_valign(Gtk.Align.CENTER)
        box.set_hexpand(True)
        box.set_vexpand(True)
        box.append(esfera(Gtk, px(48)))
        for texto, clase in ((titulo, "vacio-tit"), (sub, "vacio")):
            if texto:
                lab = _lab(texto, clase)
                lab.set_halign(Gtk.Align.CENTER)
                lab.set_justify(Gtk.Justification.CENTER)
                lab.set_wrap(True)            # en una sola línea ensanchaba la página más que la ventana
                lab.set_max_width_chars(46)
                box.append(lab)
        return box

    def _md_box(self, texto):
        """Renderiza markdown simple: cada sección es un bloque aparte, con el color de lo que cuenta."""
        out = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(24))
        out.set_hexpand(True)
        out.add_css_class("notas-lexa-bloques")
        bruto = (texto or "").strip()
        if not bruto:
            out.append(_lab(tx.SIN_RESUMEN, "vacio", wrap=True))
            return out
        bloque = None
        cuerpo = None

        def _nuevo_bloque(titulo):
            nonlocal bloque, cuerpo
            bloque = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            bloque.add_css_class("bloque-md")
            bloque.set_hexpand(True)
            tipo = resumen.tipo_bloque(titulo)
            if tipo:
                bloque.add_css_class("bloque-resumen")
                bloque.add_css_class("bloque-" + tipo)
            if titulo:
                lab = Gtk.Label()
                lab.set_markup(markdown_a_pango(titulo))
                lab.add_css_class("md-h2")
                lab.set_xalign(0)
                lab.set_wrap(True)
                bloque.append(lab)
            cuerpo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(10))
            cuerpo.add_css_class("bloque-md-cuerpo")
            cuerpo.set_hexpand(True)
            bloque.append(cuerpo)
            out.append(bloque)

        for cruda in bruto.splitlines():
            linea = cruda.rstrip()
            if not linea.strip():
                continue
            s = linea.strip()
            if s.startswith("## "):
                _nuevo_bloque(s[3:])
                continue
            if s.startswith("# "):
                _nuevo_bloque(s[2:])
                continue
            if cuerpo is None:
                _nuevo_bloque("")
            if s.startswith("- ") or s.startswith("* "):
                fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(8))
                punto = _lab("•", "md-punto")
                punto.set_valign(Gtk.Align.START)
                fila.append(punto)
                lab = Gtk.Label()
                lab.set_markup(markdown_a_pango(s[2:]))
                lab.add_css_class("md-li")
                lab.set_xalign(0)
                lab.set_wrap(True)
                lab.set_hexpand(True)
                fila.append(lab)          # los renglones siguientes quedan alineados con el texto, no con el punto
                cuerpo.append(fila)
                continue
            lab = Gtk.Label()
            lab.set_markup(markdown_a_pango(s))
            lab.add_css_class("md-p")
            lab.set_xalign(0)
            lab.set_wrap(True)
            cuerpo.append(lab)
        return out

    def _al_copiar_grab(self, lid, para_ia=False):
        d = llamadas.obtener(lid)
        texto = exportar.texto_para_ia if para_ia else exportar.texto_para_pegar
        if d and clipboard.copiar(texto(d)):
            self.aviso(tx.GRAB_IA_COPIADO if para_ia else tx.GRAB_COPIADO, check=True)
        else:
            self.aviso(tx.NO_PUDE_GUARDAR)

    def _acciones_nota(self, c, est_c, tiene_resumen=False):
        """Arriba a la derecha, solo «Borrar». Abajo, fijos: copiar el resumen y guardarlo en PDF."""
        lid = c["id"]
        self._vaciar(self._grab_pie)
        b_copiar = self._boton_original("edit-copy-symbolic", tx.NOTAS_MENU_COPIAR if tiene_resumen else tx.GRAB_COPIAR,
                                        lambda: self._al_copiar_grab(lid))
        b_copiar.add_css_class("copiar-resumen")
        self._grab_pie.append(b_copiar)
        self._grab_pie.append(self._boton_original(
            "document-save-symbolic", tx.GRAB_GUARDAR_COMO.format(fmt="PDF"),
            lambda: self._aviso_export(exportar.exportar_llamada(lid, formato="pdf"))))
        info, peso = self._esc_info or {}, 0
        if (info.get("bytes") and info.get("estado") in ("ok", "roto")
                and (c.get("estado") or "") not in ("transcribiendo", "resumiendo")
                and lid not in (getattr(self, "_voces_trabajo", None) or {})):
            peso = info["bytes"]                # se puede borrar solo el audio: lo ofrece la pregunta de Borrar
        return _boton(tx.NOTAS_MENU_BORRAR, "boton-ghost boton-borrar-grab",
                      lambda t=c["titulo"], n=peso: self._confirmar_borrar_llamada(lid, t, n))

    # ---- detalle: el resumen con sus tareas de un lado, todo lo que se dijo del otro.

    def _grab_mostrar_tab(self, clave):
        """Con lugar se ven los dos lados. En ventana angosta, uno por vez: «resumen» o «trans» (lo que se dijo)."""
        vistas = getattr(self, "_grab_tabs", None) or {}
        angosto = bool(getattr(self, "_grab_angosto", False))
        dos = "trans" in vistas
        if clave not in vistas or not angosto:
            clave = "resumen"
        self._lado_resumen.set_visible(clave == "resumen")
        self._lado_dicho.set_visible(dos and (clave == "trans" or not angosto))
        volver = getattr(self, "_grab_volver", None)
        if volver is not None:
            volver.set_label(tx.GRAB_VOLVER_RESUMEN if clave == "trans" else
                             tx.GRAB_VOLVER_NOTAS if self._grab_dueno == "notas" else tx.GRAB_VOLVER)
        leer = getattr(self, "_btn_leer", None)
        if leer is not None:
            leer.set_visible(dos and angosto)
        self._grab_tab_mem = (getattr(self, "_grab_tab_lid", None), clave)
        self._grab_tab_activa = clave
        if clave != "trans" and angosto:
            self._cerrar_busca_trans()
        return clave

    def _agregar_mi_nota(self, lid):
        self._mis_notas_abierta = lid
        self._llenar_detalle_llamada()
        vista = getattr(self, "_mis_notas_view", None)
        if vista is not None:
            GLib.idle_add(lambda: vista.grab_focus() and False)

    def _programar_mis_notas(self, lid, buf):
        self._mis_notas_lid = lid
        if self._mis_notas_tid:
            GLib.source_remove(self._mis_notas_tid)
        self._mis_notas_tid = GLib.timeout_add(
            500, self._flush_mis_notas, lid, buf,
        )

    def _flush_mis_notas(self, lid, buf):
        self._mis_notas_tid = 0
        inicio = buf.get_start_iter()
        fin = buf.get_end_iter()
        texto = buf.get_text(inicio, fin, True)
        llamadas.guardar_mis_notas(lid, texto)
        return False

    def _programar_titulo(self, lid, entry):
        if self._titulo_tid:
            GLib.source_remove(self._titulo_tid)
        self._titulo_tid = GLib.timeout_add(
            400, self._flush_titulo, lid, entry,
        )

    def _flush_titulo(self, lid, entry):
        self._titulo_tid = 0
        llamadas.actualizar_titulo(lid, entry.get_text() or "")
        self._llenar_lista_llamadas()
        return False

    def _pasos_grab(self):
        """Primera vez, sin ninguna grabación: cómo funciona, en tres pasos."""
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(18))
        col.add_css_class("pasos-grab")
        col.set_valign(Gtk.Align.CENTER)
        col.set_halign(Gtk.Align.CENTER)
        col.set_vexpand(True)
        col.append(_lab(tx.GRAB_PASOS_TIT, "vacio-tit"))
        for i, (tit, det) in enumerate(tx.GRAB_PASOS, 1):
            fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(14))
            num = _lab(str(i), "paso-num")
            num.set_valign(Gtk.Align.START)
            num.set_xalign(0.5)
            num.set_size_request(px(28), px(28))
            fila.append(num)
            t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            t.set_size_request(px(320), -1)
            t.append(_lab(tit, "grabar-tit"))
            t.append(_lab(det, "grabar-sub", wrap=True))
            fila.append(t)
            col.append(fila)
        return col

    def _llenar_detalle_llamada(self):
        box = self._llamadas_detalle
        self._vaciar(box)
        for caja in (self._grab_acciones, self._grab_pie, self._preg_dock, self._trans_doc, self._dicho_cab):
            self._vaciar(caja)
        self._preg_dock.set_visible(False)
        self._preg_caja = self._btn_leer = None

        c = llamadas.obtener(self._llamada_sel) if self._llamada_sel else None
        info_audio = self._esc_sincronizar(c)
        self._trans_partes = []
        self._trans_filas = []
        self._trans_hits = []
        self._trans_hit_i = None
        self._esc_act = None
        self._llenar_dock(c, info_audio)
        if c is None:
            self._cerrar_busca_trans()
            self._llamada_sel = None        # se borró: de vuelta a la lista
            self._grab_ver()
            return

        doc = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        doc.add_css_class("doc-notas")
        doc.set_hexpand(True)

        estado = c.get("estado") or ""
        from flow_lexa.transcribir import texto_progreso
        segs = c.get("transcripcion") or []
        txt_r = (c.get("resumen") or "").strip()
        sin_voz = (
            not segs
            and estado not in ("transcribiendo", "resumiendo", "interrumpida")
            and txt_r in ("", resumen.AVISO_SIN_VOZ)
            and not (c.get("mis_notas") or "").strip()
        ) or txt_r == resumen.AVISO_SIN_VOZ
        tiene_resumen = bool(txt_r) and txt_r != resumen.AVISO_SIN_VOZ and not sin_voz
        en_proceso = estado in ("transcribiendo", "resumiendo")
        fallo = grab_estados.es_fallo(estado, txt_r, en_proceso)
        if fallo:
            tiene_resumen = False
        # Lo que se habló por un lado; los pendientes del resumen van con las tareas (no dos listas iguales).
        txt_mostrar, pend_resumen = resumen.separar_resumen(txt_r) if tiene_resumen else (txt_r, [])
        pend_resumen = resumen.pendientes_nuevos(pend_resumen, c.get("tareas"))
        est_c = llamadas.estado_cerebro(c["id"])
        es_nota = (c.get("tipo") or "") == "nota"

        # Título: se edita en el lugar.
        tit = Gtk.Entry()
        tit.add_css_class("titulo-doc")
        tit.set_text(c.get("titulo") or "")
        tit.set_hexpand(True)
        tit.set_width_chars(6)
        tit.connect(
            "changed",
            lambda e, i=c["id"]: self._programar_titulo(i, e),
        )
        tit.set_valign(Gtk.Align.CENTER)
        doc.append(tit)
        self._grab_acciones.append(self._acciones_nota(c, est_c, tiene_resumen=tiene_resumen))

        # Una línea de datos: cuándo y cuánto duró. Al final, rehacer el resumen. Si se escuchó mal, va abajo.
        meta = (
            f"{cuando_relativo(c.get('fecha'))} · "
            f"{formatear_duracion(c.get('duracion'))}"
        )
        meta_b = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        meta_b.add_css_class("meta-doc")
        meta_lab = _lab(meta, "fecha-saludo")
        meta_lab.set_valign(Gtk.Align.CENTER)
        meta_b.append(meta_lab)
        if tiene_resumen and segs and not en_proceso:
            meta_lab.set_hexpand(True)
            meta_b.append(self._boton_reresumir(c["id"]))
        doc.append(meta_b)
        if (c.get("calidad") or "") == "confusa":
            doc.append(self._tag_calidad())
        if est_c.get("enviado"):
            fecha_c = est_c.get("fecha") or ""
            doc.append(_lab(
                tx.ENVIADO_CEREBRO_FECHA.format(fecha=fecha_c) if fecha_c
                else tx.ENVIADO_CEREBRO,
                "cerebro-ok", wrap=True,
            ))

        grupos = hablantes.agrupar_intervenciones(segs) if segs else []
        hay_audio = not es_nota and not en_proceso and info_audio.get("estado") not in (None, "sin_audio")
        dos_lados = not es_nota and (bool(segs) or hay_audio)
        self._grab_columna.set_maximum_size(px(GRAB_ANCHO_LADOS if dos_lados else GRAB_ANCHO))
        self._grab_columna.set_tightening_threshold(px(GRAB_ANCHO_LADOS if dos_lados else GRAB_ANCHO))
        self._esc_dock.set_visible(hay_audio)
        if dos_lados:
            tit_d = _lab(tx.GRAB_CONVERSACION, "titulo-seccion")
            tit_d.set_hexpand(True)
            self._dicho_cab.append(tit_d)
            self._btn_leer = self._boton_original("lexa-grabaciones-symbolic", tx.GRAB_LEER_TODO,
                                                  lambda: self._grab_mostrar_tab("trans"))
            self._btn_leer.set_halign(Gtk.Align.START)
            self._btn_leer.set_margin_top(px(12))
            doc.append(self._btn_leer)

        # ---- Resumen: lo que se habló.
        lex = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        lex.add_css_class("seccion-doc")
        lex.add_css_class("seccion-lexa")
        if sin_voz:
            vac = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            vac.add_css_class("panel-sin-voz")
            vac.set_halign(Gtk.Align.CENTER)
            vac.set_valign(Gtk.Align.CENTER)
            vac.set_hexpand(True)
            vac.append(self._vacio_amigable(
                tx.NOTAS_SIN_VOZ, sub=tx.NOTAS_SIN_VOZ_AYUDA,
            ))
            btn_nv = _boton(
                tx.NOTAS_PROCESAR_NUEVO, "boton-principal",
                lambda i=c["id"]: self._al_procesar_incompleta(i),
            )
            btn_nv.set_halign(Gtk.Align.CENTER)
            vac.append(btn_nv)
            lex.append(vac)
        elif estado == "transcribiendo":
            lex.append(self._bloque_estado(texto_progreso() or tx.TRANSCRIBIENDO))
        elif estado == "resumiendo":
            lex.append(self._bloque_estado(
                texto_progreso() or tx.LEXA_RESUMIENDO
            ))
        elif estado in ("interrumpida", "fallo") and not segs and self._falta_modelo():
            lex.append(self._bloque_modelo_falta())
        elif estado == "interrumpida":
            lex.append(_lab(
                c.get("resumen") or tx.GRAB_CORTADA,
                "cuerpo", wrap=True,
            ))
            lex.append(_boton(
                tx.NOTAS_PROCESAR_NUEVO, "boton-principal",
                lambda i=c["id"]: self._al_procesar_incompleta(i),
            ))
        elif fallo:
            lex.append(self._bloque_resumen_fallo(c))
        elif segs and not tiene_resumen and self._sin_clave_ia():
            lex.append(self._bloque_con_accion(
                tx.GRAB_SIN_KEY, tx.PREG_ABRIR_CLAVES, lambda: self._abrir_conectar("ia")))
        elif not tiene_resumen and segs and c["id"] in self._resumiendo:
            lex.append(self._bloque_estado(tx.LEXA_RESUMIENDO))
        elif not tiene_resumen and segs:
            lex.append(self._ofrecer_resumen(c["id"]))
        else:
            lex.append(self._md_box(txt_mostrar if es_nota else resumen.en_bloques(txt_mostrar, c.get("decisiones"))))
        tab_res = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        tab_res.append(lex)
        tab_preg = None
        if segs and estado not in ("transcribiendo", "resumiendo", "interrumpida"):
            self._preg_con_audio = info_audio.get("estado") == "ok" and bool(reproductor.programa())
            tab_preg = self._armar_preguntas(c["id"])

        # ---- Tareas: la única lista de cosas por hacer, y a quién le toca cada una.
        tab_tar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(2))
        tab_tar.add_css_class("seccion-doc")
        tab_tar.add_css_class("lista-tareas-grab")
        tab_tar.add_css_class("bloque-resumen")
        tab_tar.add_css_class("bloque-hacer")
        mapa_t = hablantes.mapa_colores(c.get("transcripcion") or [])
        tab_tar.append(_lab(tx.GRAB_HACER, "titulo-seccion"))
        # Primero lo que te toca a vos. Los pendientes de resúmenes viejos son tareas como cualquier otra.
        todas = list(c.get("tareas") or []) + [{"id": None, "texto": p.replace("**", "")} for p in pend_resumen]
        todas.sort(key=lambda t: not (str(t.get("responsable") or "").strip().lower() == "yo"))
        for t in todas:
            fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            fila.add_css_class("fila-tarea-grab")
            fila.set_valign(Gtk.Align.START)
            hecho = bool(t.get("hecha"))
            chk = (self._check_tarea(hecho, t["id"]) if t["id"] is not None
                   else self._check_pendiente(c["id"], t["texto"]))
            chk.set_valign(Gtk.Align.START)
            chk.set_margin_top(px(1))
            fila.append(chk)
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            col.set_hexpand(True)
            col.set_size_request(0, -1)
            col.append(_lab(
                t.get("texto") or "",
                "hecho" if hecho else "cuerpo",
                wrap=True,
            ))
            if t.get("responsable"):
                col.append(self._badge_responsable(t.get("responsable"), mapa_t))
            fila.append(col)
            if not hecho:
                fila.append(self._botones_tarea(t))
            tab_tar.append(fila)

        # ---- Mis notas: lo que escribís vos. Aparece solo si hay algo escrito.
        mis = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        mis.add_css_class("seccion-doc")
        mis.add_css_class("seccion-mis-notas")
        mis.append(_lab(tx.NOTAS_MIS, "titulo-seccion"))
        if not es_nota:
            mis.append(_lab(tx.GRAB_MIS_NOTAS_AYUDA, "ayuda-pestana", wrap=True))
        view = Gtk.TextView()
        view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        view.set_accepts_tab(False)
        try:
            view.set_placeholder_text(tx.NOTAS_MIS_PLACEHOLDER)
        except Exception:
            pass
        buf = view.get_buffer()
        buf.set_text(c.get("mis_notas") or "")
        self._mis_notas_buf = buf
        buf.connect(
            "changed",
            lambda b, i=c["id"]: self._programar_mis_notas(i, b),
        )
        self._mis_notas_view = view
        caja = _caja_texto(view, alto=120)
        caja.add_css_class("caja-mis-notas")
        mis.append(caja)
        mis.append(self._boton_dictar(buf))

        # ---- Todo lo que se dijo: quién dijo qué. Arriba, llevárselo a otra IA y buscar.
        trans_inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        trans_inner.add_css_class("dicho-texto")
        self._trans_grupos = grupos
        self._trans_cuerpos = []
        self._trans_rev = Gtk.Revealer()
        self._trans_rev.set_transition_type(Gtk.RevealerTransitionType.NONE)
        self._trans_rev.set_reveal_child(True)
        self._mapa_voces = hablantes.mapa_colores(segs)
        nombres_voz = hablantes.nombres_de(segs)
        if dos_lados and not segs:
            trans_inner.append(_lab(tx.GRAB_DICHO_VACIO, "cuerpo", wrap=True))
        elif dos_lados:
            if not en_proceso:
                self._dicho_cab.append(self._boton_original(
                    "edit-copy-symbolic", tx.GRAB_IA_BTN, lambda i=c["id"]: self._al_copiar_grab(i, para_ia=True)))
            b_buscar = Gtk.Button.new_from_icon_name("lexa-buscar-symbolic")
            b_buscar.add_css_class("boton-icono")
            b_buscar.set_valign(Gtk.Align.CENTER)
            b_buscar.set_tooltip_text(tx.BUSCAR_TRANS + " (Ctrl+F)")
            try:
                b_buscar.set_cursor_from_name("pointer")
                b_buscar.update_property([Gtk.AccessibleProperty.LABEL], [tx.BUSCAR_TRANS])
            except Exception:
                pass
            b_buscar.connect("clicked", lambda *_a: self._abrir_busca_trans())
            _marcar_accion(b_buscar, self._abrir_busca_trans)
            self._dicho_cab.append(b_buscar)
            con_audio = info_audio.get("estado") == "ok" and bool(reproductor.programa())
            trans_cuerpo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(14))
            self._trans_rev.set_child(trans_cuerpo)
            trans_inner.append(self._trans_rev)
            for g in grupos:
                fila, cuerpo = self._fila_intervencion(g, con_audio=con_audio, lid=c["id"], nombres=nombres_voz)
                trans_cuerpo.append(fila)
                self._trans_filas.append(fila)
                self._trans_cuerpos.append(cuerpo)
                for parte in fila._partes:
                    parte["fila"] = fila
                    self._trans_partes.append(parte)
            # Arreglos (separar voces, una palabra mal escrita): al final y plegados.
            arreglos = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(10))
            b_voces = self._boton_separar_voces(c)
            if b_voces is not None:
                b_voces.set_halign(Gtk.Align.START)
                b_voces.set_margin_top(px(10))
                arreglos.append(b_voces)
            arreglos.append(self._fila_correccion(c))
            plegado = Gtk.Expander(label=tx.GRAB_ARREGLAR)
            plegado.add_css_class("mas-opciones")
            plegado.set_child(arreglos)
            plegado.set_expanded(getattr(self, "_voces_trabajo", None) is not None and c["id"] in self._voces_trabajo)
            trans_cuerpo.append(plegado)

        # ---- A la izquierda: resumen, tareas, tus notas y lo que preguntaste.
        if c.get("tareas") or pend_resumen:
            tab_res.append(tab_tar)
        if (c.get("mis_notas") or "").strip() or getattr(self, "_mis_notas_abierta", None) == c["id"]:
            tab_res.append(mis)
        vistas = {"resumen": tab_res}
        if tab_preg is not None:
            tab_res.append(tab_preg)
        doc.append(tab_res)
        if dos_lados:
            vistas["trans"] = trans_inner
            self._trans_doc.append(trans_inner)
        previa = getattr(self, "_grab_tab_mem", None) or (None, None)
        self._grab_tabs, self._grab_tab_lid = vistas, c["id"]
        self._grab_mostrar_tab(previa[1] if previa[0] == c["id"] else "resumen")
        box.append(doc)
        self._cols_llamada = None
        if not self._trans_partes:
            self._cerrar_busca_trans()
        elif self._busca_bar is not None and self._busca_bar.get_visible():
            self._al_busca_trans(self._trans_busca)      # el texto se rearmó: se vuelve a marcar
        self._esc_refrescar()


    def _ofrecer_resumen(self, lid):
        """Todavía no hay resumen: qué hace y qué se manda, y un botón que lo deja andando solo.
        Mandar el texto a la IA sin preguntar se prende únicamente acá o en Ajustes, y el botón lo dice."""
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(12))
        auto = ajustes.resumir_llamadas_auto()
        caja.append(_lab(tx.GRAB_OFRECE, "cuerpo", wrap=True))
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(8))

        def siempre():
            ajustes.guardar("resumir_llamadas_auto", "1")
            una_vez()

        una_vez = lambda: self._al_reresumir(lid, None)
        if auto:
            fila.append(_boton(tx.GRAB_RESUMIR, "boton-principal", una_vez))
        else:
            fila.append(_boton(tx.GRAB_RESUMIR_SIEMPRE, "boton-principal", siempre))
            fila.append(_boton(tx.GRAB_RESUMIR_UNA, "boton-vidrio", una_vez))
        caja.append(fila)
        return caja

    def _boton_reresumir(self, lid):
        """Si el resumen salió mal: rehacerlo, al lado de su título."""
        b = Gtk.Button.new_from_icon_name("view-refresh-symbolic")
        b.add_css_class("boton-icono")
        b.set_valign(Gtk.Align.CENTER)
        b.set_tooltip_text(tx.NOTAS_RERESUMIR)
        b.set_cursor_from_name("pointer")
        b.update_property([Gtk.AccessibleProperty.LABEL], [tx.NOTAS_RERESUMIR])
        fn = lambda: self._al_reresumir(lid, None)
        b.connect("clicked", lambda *_a: fn())
        _marcar_accion(b, fn)
        return b

    def _boton_original(self, icono, texto, fn):
        b = _boton(texto, "boton-vidrio", fn)
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(8))
        img = Gtk.Image.new_from_icon_name(icono)
        img.set_pixel_size(px(15))
        fila.append(img)
        fila.append(Gtk.Label(label=texto))
        b.set_child(fila)
        b.update_property([Gtk.AccessibleProperty.LABEL], [texto])
        return b

    def _esc_mostrar_dock(self):
        if self._esc_dock is not None and self._esc_dock.get_first_child() is not None:
            self._esc_dock.set_visible(True)

    def _check_pendiente(self, lid, texto):
        """Un pendiente que vino escrito en el resumen: al tildarlo pasa a ser una tarea hecha."""
        def tildar():
            llamadas.agregar_tarea(lid, texto, hecha=True)
            self._llenar_detalle_llamada()
            self._llenar_lista_llamadas()
        btn = Gtk.Button()
        btn.set_tooltip_text(tx.TAREA_MARCAR)
        btn.add_css_class("check-boton")
        btn.connect("clicked", lambda *_a: tildar())
        _marcar_accion(btn, tildar)
        return btn

    # ---- grabaciones: etiqueta de calidad, tareas, corregir palabra, nota rápida, dictado

    def _tag_calidad(self):
        t = _lab(tx.GRAB_CALIDAD_CLARO, "aviso-calidad", wrap=True)
        t.set_hexpand(True)
        t.set_tooltip_text(tx.GRAB_CALIDAD_TIP)
        return t

    def _botones_tarea(self, t):
        """Un solo «Recordarme» por tarea: abre un menú chico. Nada se crea sin el clic."""
        caja = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        caja.set_valign(Gtk.Align.START)
        mb = Gtk.MenuButton()
        mb.set_label(tx.TAREA_RECORDAR)      # con su nombre: un relojito solo no dice qué hace
        mb.add_css_class("boton-recordar")
        mb.set_tooltip_text(f"{tx.TAREA_RECORDAR} · {tx.TAREA_RECORDAR_TIP}")
        mb.set_valign(Gtk.Align.START)
        try:
            mb.update_property([Gtk.AccessibleProperty.LABEL], [tx.TAREA_RECORDAR])
        except Exception:
            pass
        pop = Gtk.Popover()
        pop.set_child(self._menu_recordar_tarea(t, pop))
        mb.set_popover(pop)
        _marcar_accion(mb, lambda: None)
        caja.append(mb)
        return caja

    def _menu_recordar_tarea(self, t, pop):
        from flow_lexa import tareas_grab
        texto, resp = t.get("texto") or "", t.get("responsable") or ""
        raiz = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(4))
        for lado in ("top", "bottom", "start", "end"):
            getattr(raiz, f"set_margin_{lado}")(px(8))
        principal = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(2))
        elegir = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(6))
        elegir.set_visible(False)

        def hecho(msg):
            pop.popdown()
            self.aviso(msg)

        def recordar(cuando):
            try:
                tareas_grab.recordarme(texto, resp, cuando=cuando)
            except Exception:
                pop.popdown()
                self.aviso(tx.TAREA_ERR)
                return
            hecho(tx.TAREA_RECORDADA.format(cuando=tareas_grab.cuando_texto(
                cuando, hoy=tx.TAREA_CUANDO_HOY, manana=tx.TAREA_CUANDO_MANANA, fecha=tx.TAREA_CUANDO_FECHA)))

        def agregar():
            try:
                tareas_grab.agendar(texto, resp)
            except Exception:
                pop.popdown()
                self.aviso(tx.TAREA_ERR)
                return
            hecho(tx.TAREA_AGENDADA)

        def opcion(etiqueta, al, clase="boton-ghost"):
            b = Gtk.Button(label=etiqueta)
            b.add_css_class(clase)
            b.set_halign(Gtk.Align.FILL)
            if isinstance(b.get_child(), Gtk.Label):
                b.get_child().set_xalign(0)
            b.connect("clicked", lambda *_a: al())
            _marcar_accion(b, al)
            return b

        principal.append(opcion(tx.TAREA_OP_MANANA, lambda: recordar(tareas_grab.manana_9())))
        principal.append(opcion(tx.TAREA_OP_HORA, lambda: recordar(tareas_grab.en_una_hora())))
        principal.append(opcion(tx.TAREA_OP_ELEGIR, lambda: (principal.set_visible(False), elegir.set_visible(True))))
        principal.append(opcion(tx.TAREA_OP_TAREAS, agregar))
        raiz.append(principal)

        cal = Gtk.Calendar()
        ahora = datetime.datetime.now()
        hora = Gtk.SpinButton.new_with_range(0, 23, 1)
        hora.set_value(9)
        minuto = Gtk.SpinButton.new_with_range(0, 55, 5)
        minuto.set_value(0)
        horario = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(6))
        horario.append(_lab(tx.TAREA_ELEGIR_HORA, "fila-meta"))
        horario.append(hora)
        horario.append(_lab(":", "fila-meta"))
        horario.append(minuto)
        elegir.append(cal)
        elegir.append(horario)
        ok = Gtk.Button(label=tx.TAREA_ELEGIR_OK)
        ok.add_css_class("boton-principal")

        def al_ok(*_a):
            d = cal.get_date()
            try:
                cuando = tareas_grab.desde_eleccion(
                    d.get_year(), d.get_month(), d.get_day_of_month(),
                    int(hora.get_value()), int(minuto.get_value()), ahora=ahora)
            except ValueError:
                self.aviso(tx.TAREA_PASADA)
                return
            recordar(cuando)

        ok.connect("clicked", al_ok)
        _marcar_accion(ok, al_ok)
        elegir.append(ok)
        volver = opcion(tx.TAREA_OP_VOLVER, lambda: (elegir.set_visible(False), principal.set_visible(True)))
        elegir.append(volver)
        raiz.append(elegir)
        return raiz

    def _alternar_trans(self, chev):
        rev = getattr(self, "_trans_rev", None)
        if rev is None:
            return
        abierta = not rev.get_reveal_child()
        rev.set_reveal_child(abierta)
        chev.set_from_icon_name("pan-up-symbolic" if abierta else "pan-down-symbolic")

    def _fila_correccion(self, c):
        """Corregir una palabra: va al diccionario personal y se cambia en esta grabación."""
        from flow_lexa import diccionario, llamadas as _ll
        wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        wrap.add_css_class("correccion-palabra")
        wrap.append(_lab(tx.DICC_TIT, "titulo-seccion"))
        caja = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        e_mal = Gtk.Entry()
        e_mal.set_placeholder_text(tx.DICC_MAL)
        e_mal.set_hexpand(True)
        e_bien = Gtk.Entry()
        e_bien.set_placeholder_text(tx.DICC_BIEN)
        e_bien.set_hexpand(True)
        b = Gtk.Button(label=tx.DICC_GUARDAR)
        b.add_css_class("boton-vidrio")
        msg = _lab("", "fila-meta", wrap=True)

        def guardar(*_a):
            mal, bien = e_mal.get_text().strip(), e_bien.get_text().strip()
            if not mal or not bien:
                msg.set_text(tx.DICC_VACIO)
                return
            try:
                diccionario.agregar(mal, bien)
                segs = diccionario.aplicar_segmentos(c.get("transcripcion") or [], [(mal, bien)])
                _ll.actualizar_resumen(c["id"], transcripcion=segs)
            except Exception:
                msg.set_text(tx.DICC_ERR)
                return
            self._llenar_detalle_llamada()

        _marcar_accion(b, lambda: None)
        b.connect("clicked", guardar)
        e_bien.connect("activate", guardar)
        caja.append(e_mal)
        caja.append(e_bien)
        caja.append(b)
        wrap.append(caja)
        wrap.append(msg)
        return wrap

    def _voz_activa(self):
        return getattr(self, "_voz", None)

    def _pintar_boton_voz(self, boton, estado):
        """estado: 'libre' | 'grabando' | 'procesando'."""
        if boton is None:
            return
        textos = {
            "libre": None,
            "grabando": tx.NOTA_RAPIDA_GRABANDO,
            "procesando": tx.NOTA_RAPIDA_TRANS,
        }
        boton.set_sensitive(estado != "procesando")
        pintar = getattr(boton, "_lexa_pintar", None)
        if pintar is not None:
            pintar(estado)
        elif estado == "grabando":
            boton.set_label(tx.NOTA_TERMINAR_CORTO)
        elif estado == "procesando":
            boton.set_label(tx.NOTA_RAPIDA_TRANS_CORTO)
        else:
            boton.set_label(getattr(boton, "_lexa_etiqueta", "") or boton.get_label())
        boton.set_tooltip_text(textos[estado] or getattr(boton, "_lexa_tip", ""))

    def _iniciar_voz(self, destino, boton):
        """Graba solo el micrófono hasta que se toque otra vez el botón. destino: 'nota' o callable(texto)."""
        from flow_lexa import grabador, nota_rapida
        from flow_lexa.util import error_humano
        if self._voz_activa() is not None:
            self._voz_activa()["parar"].set()
            return
        try:
            if grabador.esta_grabando():
                self.aviso(tx.NOTA_RAPIDA_OCUPADO)
                return
        except Exception:
            pass
        parar = threading.Event()
        self._voz = {"parar": parar, "boton": boton}
        ruta = nota_rapida.ruta_nueva()
        self._pintar_boton_voz(getattr(self, "_btn_nota", None), "grabando")
        if boton is not None:
            self._pintar_boton_voz(boton, "grabando")

        def trabajar():
            lid, texto, err = None, "", ""
            try:
                dur = nota_rapida.grabar_mic(ruta, parar.is_set)
                GLib.idle_add(self._pintar_voz_todos, "procesando")
                bruto = nota_rapida.transcribir_wav(ruta)
                texto = nota_rapida.preparar_texto(bruto)
                if texto and destino == "nota":
                    orden = nota_rapida.ordenar_con_ia(texto)
                    lid = nota_rapida.guardar(texto, dur, orden)
            except Exception as e:
                err = error_humano(e)
            finally:
                nota_rapida.borrar_wav(ruta)
            GLib.idle_add(self._voz_listo, destino, lid, texto, err)

        threading.Thread(target=trabajar, daemon=True).start()

    def _pintar_voz_todos(self, estado):
        v = self._voz_activa()
        if v:
            v["estado"] = estado
        self._pintar_boton_voz(getattr(self, "_btn_nota", None), estado)
        if v and v.get("boton") is not None:
            self._pintar_boton_voz(v["boton"], estado)
        return False

    def _voz_listo(self, destino, lid, texto, err):
        v = self._voz_activa()
        self._voz = None
        if v:
            self._pintar_boton_voz(getattr(self, "_btn_nota", None), "libre")
            self._pintar_boton_voz(v.get("boton"), "libre")
        if err:
            self.aviso(err)
        elif not texto:
            self.aviso(tx.NOTA_RAPIDA_VACIA)
        elif destino == "nota":
            if lid:
                self.aviso(tx.NOTA_RAPIDA_LISTA)
                self._seleccionar_grabacion(lid)
                self._refrescar_grab()
            else:
                self.aviso(tx.NOTA_RAPIDA_ERR)
        else:
            destino(texto)
        return False

    def _al_nota_rapida(self):
        self._iniciar_voz("nota", None)

    def _boton_dictar(self, buf):
        b = Gtk.Button(label=tx.NOTA_DICTAR)
        b._lexa_etiqueta = tx.NOTA_DICTAR
        b._lexa_tip = tx.NOTA_DICTAR_TIP
        b.add_css_class("boton-vidrio")
        b.set_halign(Gtk.Align.START)
        b.set_tooltip_text(tx.NOTA_DICTAR_TIP)

        def al_texto(texto):
            previo = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)
            sep = " " if previo and not previo.endswith((" ", "\n")) else ""
            buf.insert(buf.get_end_iter(), sep + texto)
            self.aviso(tx.NOTA_DICTADO_LISTO)

        _marcar_accion(b, lambda: None)
        b.connect("clicked", lambda *_a: self._iniciar_voz(al_texto, b))
        return b

    def _bloque_estado(self, texto):
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        box.add_css_class("estado-anillo")
        box.set_halign(Gtk.Align.START)
        box.append(anillo_progreso(
            Gtk, GLib, tam=px(36),
            reducir=not self._debe_animar(),
            visible_fn=lambda: self.get_mapped() and self.is_visible(),
        ))
        lab = _lab(texto, "estado-anillo")
        lab.set_valign(Gtk.Align.CENTER)
        box.append(lab)
        return box

    def _al_ancho_cols(self, cols, *_a):
        w = int(cols.get_width() or 0)
        if w <= 1:
            return
        if w < 640:
            cols.set_orientation(Gtk.Orientation.VERTICAL)
            cols.set_homogeneous(False)
        else:
            cols.set_orientation(Gtk.Orientation.HORIZONTAL)
            cols.set_homogeneous(True)

    # ---- preguntas a la grabación (respuesta con la frase exacta como respaldo)

    def _preg_mem(self):
        """Lo que tiene que sobrevivir a que la pantalla se rearme o se mire otra grabación:
        qué pregunta espera respuesta, el último error y lo que quedó escrito, por grabación."""
        m = getattr(self, "_preg_memoria", None)
        if m is None:
            m = self._preg_memoria = {"pend": {}, "error": {}, "borrador": {}}
        return m

    def _armar_preguntas(self, lid):
        """El campo va abajo, escondido (hoy ningún botón lo abre); devuelve la sección con lo
        ya preguntado, que va en la hoja."""
        mem = self._preg_mem()
        seccion = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(10))
        seccion.add_css_class("seccion-doc")
        seccion.add_css_class("seccion-preg")
        caja = self._preg_dock
        cab = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(8))
        tit = _lab(tx.PREG_HECHAS, "titulo-seccion")
        tit.set_hexpand(True)
        cab.append(tit)
        todas = _boton(tx.PREG_BORRAR_TODAS, "boton-ghost preg-todas", lambda: self._borrar_preguntas(lid))
        todas.set_visible(False)
        cab.append(todas)
        seccion.append(cab)
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(8))
        campo = _entry(tx.PREG_PLACEHOLDER, mem["borrador"].get(lid) or "")
        campo.set_size_request(px(120), px(34))
        campo.set_max_length(preguntas.MAX_CHARS_PREGUNTA)
        try:
            campo.update_property([Gtk.AccessibleProperty.LABEL], [tx.PREG_TIT])
        except Exception:
            pass
        campo.connect("activate", lambda *_a: self._al_preguntar(lid))      # Enter manda la pregunta
        campo.connect("changed", lambda e: self._al_escribir_pregunta(lid, e))
        fila.append(campo)
        btn = _boton(tx.PREG_BTN, "boton-principal", lambda: self._al_preguntar(lid))
        fila.append(btn)
        caja.append(fila)
        error = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(10))
        error.add_css_class("preg-error")
        error.set_visible(False)
        caja.append(error)
        # El aviso de privacidad se lee una vez: hasta la primera pregunta enviada. Después, un ícono.
        aviso_fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(6))
        self._preg_aviso_lab = _lab(tx.PREG_AVISO, "preg-nota", wrap=True)
        self._preg_aviso_lab.set_hexpand(True)
        self._preg_info = Gtk.Image.new_from_icon_name("dialog-information-symbolic")
        self._preg_info.set_pixel_size(px(14))
        self._preg_info.set_valign(Gtk.Align.START)
        self._preg_info.set_tooltip_text(tx.PREG_AVISO)
        self._preg_info.update_property([Gtk.AccessibleProperty.LABEL], [tx.PREG_AVISO])
        aviso_fila.append(self._preg_aviso_lab)
        aviso_fila.append(self._preg_info)
        caja.append(aviso_fila)
        self._pintar_aviso_preg()
        lista = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(10))
        lista.add_css_class("preg-lista")
        seccion.append(lista)
        caja.set_visible(self._preg_abierta == lid or lid in mem["pend"])
        self._preg_seccion = seccion
        self._preg_caja, self._preg_campo, self._preg_btn = caja, campo, btn
        self._preg_error, self._preg_lista, self._preg_todas = error, lista, todas
        self._preg_lid = lid
        self._pintar_preguntas(lid)
        return seccion

    def _preg_abrir(self, lid):
        if not self._preg_a_la_vista(lid):
            return
        self._preg_abierta = lid
        self._preg_dock.set_visible(True)
        self._preg_campo.grab_focus()

    def _preg_mostrar(self):
        """La respuesta aparece en la hoja: se lleva la vista hasta ahí."""
        self._grab_mostrar_tab("resumen")
        GLib.timeout_add(80, lambda: self._traer_a_la_vista(self._preg_seccion, 0, px(220)) and False)

    def _pregunta_enviada_antes(self):
        try:
            return ajustes.leer("preg_enviada") == "1"
        except Exception:
            return False

    def _pintar_aviso_preg(self):
        enviada = self._pregunta_enviada_antes()
        lab, ico = getattr(self, "_preg_aviso_lab", None), getattr(self, "_preg_info", None)
        if lab is None or ico is None:
            return
        lab.set_visible(not enviada)
        ico.set_visible(enviada)

    def _preg_a_la_vista(self, lid):
        return getattr(self, "_preg_caja", None) is not None and getattr(self, "_preg_lid", None) == lid

    def _al_escribir_pregunta(self, lid, entry):
        mem = self._preg_mem()
        texto = entry.get_text() or ""
        if texto.strip():
            mem["borrador"][lid] = texto
        else:
            mem["borrador"].pop(lid, None)

    def _al_preguntar(self, lid):
        mem = self._preg_mem()
        if lid in mem["pend"] or not self._preg_a_la_vista(lid):
            return
        texto = " ".join((self._preg_campo.get_text() or "").split())
        if not texto:
            self._preg_campo.grab_focus()       # sin pregunta, el botón lleva a escribirla
            return
        d = llamadas.obtener(lid)
        segs = (d or {}).get("transcripcion") or []
        mem["pend"][lid] = texto
        mem["error"].pop(lid, None)
        try:
            ajustes.guardar("preg_enviada", "1")
        except Exception:
            pass
        self._pintar_aviso_preg()
        self._preg_campo.set_text("")       # la pregunta pasa a la lista, esperando su respuesta
        self._pintar_preguntas(lid)
        self._preg_mostrar()

        def trabajo():
            # Fuera del hilo de la interfaz: acá no se toca ningún widget.
            try:
                r = preguntas.preguntar(texto, segs)
            except Exception:
                r = {"ok": False, "motivo": "red", "aviso": tx.PREG_ERR_RED}
            GLib.idle_add(self._fin_preguntar, lid, texto, r)

        threading.Thread(target=trabajo, daemon=True).start()

    def _fin_preguntar(self, lid, texto, r):
        """Llega la respuesta (hilo de la interfaz). Se guarda con SU grabación aunque ya se esté mirando
        otra; la pantalla solo se toca si sigue mostrando esa grabación."""
        mem = self._preg_mem()
        mem["pend"].pop(lid, None)
        guardada = None
        if r.get("ok"):
            try:
                guardada = llamadas.agregar_pregunta(lid, r)       # None si la grabación ya no está
            except Exception:
                r = {"ok": False, "motivo": "guardar", "aviso": tx.PREG_ERR_GUARDAR}
        if not r.get("ok"):
            mem["error"][lid] = {"aviso": r.get("aviso") or tx.PREG_ERR_RED, "motivo": r.get("motivo") or ""}
            mem["borrador"].setdefault(lid, texto)      # la pregunta vuelve al campo para reintentar
        if self._preg_a_la_vista(lid):
            if not r.get("ok") and not (self._preg_campo.get_text() or "").strip():
                self._preg_campo.set_text(mem["borrador"].get(lid) or "")
                self._preg_campo.set_position(-1)
            self._pintar_preguntas(lid)
            if r.get("ok"):
                self._preg_mostrar()
        return False

    def _preg_indice(self, lid, segs):
        """La transcripción lista para buscar citas; se rearma solo si la transcripción cambió."""
        clave = (lid, len(segs), hash(json.dumps(segs, ensure_ascii=False, sort_keys=True, default=str)))
        cache = getattr(self, "_preg_ix", None)
        if cache is None or cache[0] != clave:
            cache = self._preg_ix = (clave, preguntas.indice(preguntas._tramos(segs)))
        return cache[1]

    def _pintar_preguntas(self, lid):
        if not self._preg_a_la_vista(lid):
            return
        mem = self._preg_mem()
        lista = self._preg_lista
        self._vaciar(lista)
        d = llamadas.obtener(lid) or {}
        guardadas = d.get("preguntas") or []
        pend = mem["pend"].get(lid)
        self._preg_btn.set_sensitive(not pend)       # una consulta por vez en cada grabación
        self._preg_todas.set_visible(len(guardadas) > 1)
        self._vaciar(self._preg_error)
        err = mem["error"].get(lid)
        if err and not pend:
            icono = Gtk.Image.new_from_icon_name("dialog-warning-symbolic")
            icono.set_pixel_size(px(15))
            icono.set_valign(Gtk.Align.START)
            icono.set_margin_top(px(2))
            self._preg_error.append(icono)
            lab = _lab(err["aviso"], "preg-error-txt", wrap=True)
            lab.set_hexpand(True)
            lab.set_size_request(0, -1)
            lab.set_valign(Gtk.Align.CENTER)
            self._preg_error.append(lab)
            if err.get("motivo") == "key":
                self._preg_error.append(_boton(
                    tx.PREG_ABRIR_CLAVES, "boton-vidrio",
                    lambda: self._abrir_conectar("ia"),
                ))
        self._preg_error.set_visible(bool(err and not pend))
        if pend:
            lista.append(self._tarjeta_pregunta_pendiente(pend))
        ix = None
        for p in reversed(guardadas):
            if p["estado"] == preguntas.CON_CITA and ix is None:
                ix = self._preg_indice(lid, d.get("transcripcion") or [])
            lista.append(self._tarjeta_pregunta(lid, p, ix))
        self._preg_seccion.set_visible(bool(pend or guardadas))

    def _tarjeta_preg_base(self, pregunta):
        tarj = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(8))
        tarj.add_css_class("preg-tarjeta")
        tarj.set_hexpand(True)
        cab = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(8))
        q = _lab(pregunta, "preg-q", wrap=True)
        q.set_hexpand(True)
        q.set_size_request(0, -1)
        cab.append(q)
        tarj.append(cab)
        return tarj, cab

    def _tarjeta_pregunta_pendiente(self, pregunta):
        tarj, _cab = self._tarjeta_preg_base(pregunta)
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(8))
        fila.append(anillo_progreso(
            Gtk, GLib, tam=px(18),
            reducir=not self._debe_animar(),
            visible_fn=lambda: self.get_mapped() and self.is_visible(),
        ))
        lab = _lab(tx.PREG_BUSCANDO, "preg-nota")
        lab.set_valign(Gtk.Align.CENTER)
        fila.append(lab)
        tarj.append(fila)
        return tarj

    def _tarjeta_pregunta(self, lid, p, ix=None):
        tarj, cab = self._tarjeta_preg_base(p["pregunta"])
        borrar = Gtk.Button.new_from_icon_name("user-trash-symbolic")
        borrar.add_css_class("copiar-habla")
        borrar.set_tooltip_text(tx.PREG_BORRAR_TIP)
        borrar.set_valign(Gtk.Align.START)
        try:
            borrar.set_cursor_from_name("pointer")
            borrar.update_property([Gtk.AccessibleProperty.LABEL], [tx.PREG_BORRAR_TIP])
        except Exception:
            pass
        al_borrar = lambda i=p["id"]: self._borrar_pregunta(lid, i)
        borrar.connect("clicked", lambda *_a: al_borrar())
        _marcar_accion(borrar, al_borrar)
        cab.append(borrar)
        estado = p["estado"]
        hallada = None
        if estado == preguntas.CON_CITA:
            # La cita se vuelve a buscar en la transcripción de ahora: si se renombró a quien habla o se
            # transcribió de nuevo, el nombre y la hora son los actuales; si ya no está, no se muestra.
            hallada = preguntas.verificar_cita(p["cita"], ix, cerca_t=p["t"]) if ix else None
            if hallada is None:
                estado = "vieja"
        fijo = {preguntas.NO_DICE: tx.PREG_NO_DICE, preguntas.SIN_RESPALDO: tx.PREG_SIN_RESPALDO,
                "vieja": tx.PREG_CITA_VIEJA}.get(estado)
        if fijo:
            tarj.append(_lab(fijo, "preg-sin", wrap=True))
        elif estado != preguntas.CON_CITA:
            tarj.append(_lab(p["respuesta"] or tx.PREG_NO_DICE, "preg-sin", wrap=True))
        elif p["respuesta"]:
            tarj.append(_lab(p["respuesta"], "cuerpo", wrap=True))
        if hallada is not None:
            tarj.append(self._cita_pregunta(hallada))
        if p.get("recortada"):
            tarj.append(_lab(tx.PREG_RECORTADA, "preg-nota", wrap=True))
        return tarj

    def _cita_pregunta(self, hallada):
        """La frase tal cual está en la transcripción, con el mismo aspecto que una intervención."""
        colh = hablantes.color_hablante(hallada["quien"] or "", getattr(self, "_mapa_voces", None))
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(10))
        fila.add_css_class("intervencion")
        fila.add_css_class("preg-cita")
        fila.add_css_class(colh["clase"])
        fila.set_hexpand(True)
        barra = Gtk.Box()
        barra.add_css_class("barra-habla")
        barra.add_css_class(colh["clase"])
        barra.set_valign(Gtk.Align.FILL)
        fila.append(barra)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(2))
        col.set_hexpand(True)
        col.set_size_request(0, -1)
        hora = marca_tiempo(hallada["t"])
        cabeza = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(8))
        if hallada["quien"]:
            quien = _lab(hablantes.mostrar(hallada["quien"]), "quien-habla")
            quien.add_css_class(colh["clase"])
            quien.set_valign(Gtk.Align.BASELINE)
            cabeza.append(quien)
        marca = _lab(hora, "marca-habla")
        marca.set_valign(Gtk.Align.BASELINE)
        cabeza.append(marca)
        col.append(cabeza)
        col.append(_lab("\u201c" + hallada["cita"] + "\u201d", "cuerpo", wrap=True))
        if getattr(self, "_preg_con_audio", False):
            ir = lambda t=hallada["t"]: self._esc_ir(t, sonar=True, seguir=True)
            b = _boton(tx.PREG_IR, "boton-vidrio preg-ir", ir)
            b.set_tooltip_text(tx.PREG_IR_TIP.format(hora=hora))
            b.set_margin_top(px(8))
            col.append(b)
        fila.append(col)
        return fila

    def _borrar_pregunta(self, lid, pid):
        antes = (llamadas.obtener(lid) or {}).get("preguntas") or []
        if llamadas.borrar_pregunta(lid, pid):
            self._aviso_preguntas_borradas(lid, antes, tx.PREG_BORRADA)
        self._pintar_preguntas(lid)

    def _borrar_preguntas(self, lid):
        antes = (llamadas.obtener(lid) or {}).get("preguntas") or []
        if antes and llamadas.borrar_preguntas(lid):
            self._aviso_preguntas_borradas(lid, antes, tx.PREG_BORRADAS)
        self._pintar_preguntas(lid)

    def _aviso_preguntas_borradas(self, lid, antes, texto):
        """Borrar no pasa por la papelera, pero se puede deshacer mientras se ve el aviso."""
        aid = []

        def deshacer():
            llamadas.reponer_preguntas(lid, antes)
            self._pintar_preguntas(lid)
            if aid:
                self._cerrar_aviso(aid.pop())      # un solo uso: el aviso se va al deshacer

        aid.append(self._empujar_aviso(texto, dura=papelera.UNDO_MS, acciones=[(tx.BTN_DESHACER, deshacer)]))

    def _badge_responsable(self, nombre, mapa=None, corto=False):
        """A quién le toca una tarea, en gris. Los colores por persona quedan para la transcripción.
        corto: solo el nombre, para una fila con poco lugar; la frase entera queda al pasar el mouse."""
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        fila.set_halign(Gtk.Align.START)
        frase = tx.quien_hace(hablantes.mostrar(nombre), es_yo=str(nombre or "").strip().lower() == "yo")
        if corto:                         # recortado acá y no por GTK: al lado de un título largo no pierde letras
            quien = hablantes.mostrar(nombre)
            lab = _lab(quien if len(quien) <= 14 else quien[:13].rstrip() + "…", "meta")
        else:
            lab = _lab_corta(frase, "meta", 34)
        if corto or len(frase) > 34:
            fila.set_tooltip_text(frase)
        fila.append(lab)
        return fila

    # ---- quién habla: nombre de cada voz, unir dos voces, separar voces a pedido

    def _boton_voz(self, lid, nombre, nombres):
        """El nombre de quien habla, como botón: abre el cuadro para cambiarlo o unirlo con otra voz."""
        b = Gtk.Button(label=hablantes.mostrar(nombre))
        b.add_css_class("quien-habla")
        b.add_css_class("nombre-voz")
        b.set_halign(Gtk.Align.START)
        b.set_tooltip_text(tx.VOZ_TIP)
        try:
            b.set_cursor_from_name("pointer")
            b.update_property([Gtk.AccessibleProperty.DESCRIPTION], [tx.VOZ_TIP])
        except Exception:
            pass
        abrir = lambda: self._abrir_voz(b, lid, nombre, nombres)
        b.connect("clicked", lambda *_a: abrir())
        _marcar_accion(b, abrir)
        return b

    def _abrir_voz(self, boton, lid, nombre, nombres):
        if not boton.get_mapped():
            return
        viejo = getattr(self, "_voz_pop", None)
        if viejo is not None:
            try:
                viejo.popdown()
            except Exception:
                pass
        pop = Gtk.Popover()
        pop.add_css_class("menu")
        pop.add_css_class("voz-pop")
        pop.set_has_arrow(False)
        pop.set_position(Gtk.PositionType.BOTTOM)
        pop.set_halign(Gtk.Align.START)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(8))
        col.append(_lab(tx.VOZ_POP_TIT, "etiqueta"))
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(8))
        campo = _entry(tx.VOZ_PLACEHOLDER, hablantes.mostrar(nombre))
        campo.set_max_length(hablantes.NOMBRE_MAX)
        campo.set_width_chars(18)
        try:
            campo.update_property([Gtk.AccessibleProperty.LABEL], [tx.VOZ_POP_TIT])
        except Exception:
            pass
        fila.append(campo)

        def guardar():
            texto = hablantes.limpiar_nombre(campo.get_text())
            if not texto:
                campo.add_css_class("error")
                campo.set_placeholder_text(tx.VOZ_VACIO)
                return
            pop.popdown()
            if texto == hablantes.mostrar(nombre):          # no cambió nada (incluye «Me» en inglés)
                return
            self._renombrar_voz(lid, nombre, texto)

        campo.connect("activate", lambda *_a: guardar())
        campo.connect("changed", lambda *_a: campo.remove_css_class("error"))
        fila.append(_boton(tx.VOZ_GUARDAR, "boton-principal", guardar))
        col.append(fila)
        otras = [n for n in nombres if hablantes._norm(n) != hablantes._norm(nombre)]
        if otras:
            col.append(_lab(tx.VOZ_UNIR_TIT, "etiqueta"))
            lista = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(2))
            for otra in otras[:8]:
                al_unir = lambda o=otra: (pop.popdown(), self._renombrar_voz(lid, nombre, o))
                item = Gtk.Button()
                item.add_css_class("item-menu")
                item.add_css_class("voz-unir")
                cont = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(8))
                punto = Gtk.Box()
                punto.add_css_class("barra-habla")
                punto.add_css_class("punto-voz")
                punto.add_css_class(hablantes.color_hablante(otra, getattr(self, "_mapa_voces", None))["clase"])
                punto.set_valign(Gtk.Align.CENTER)
                cont.append(punto)
                lab = _lab_corta(hablantes.mostrar(otra), "cuerpo", chars=26)
                cont.append(lab)
                item.set_child(cont)
                try:
                    item.set_cursor_from_name("pointer")
                    item.update_property([Gtk.AccessibleProperty.LABEL],
                                         [tx.VOZ_UNIR_TIP.format(nombre=hablantes.mostrar(otra))])
                except Exception:
                    pass
                item.connect("clicked", lambda *_a, f=al_unir: f())
                _marcar_accion(item, al_unir)
                lista.append(item)
            col.append(lista)
        pop.set_child(col)
        pop.set_parent(boton)

        def soltar(*_a):
            # al cerrarse se suelta del botón (la fila puede rearmarse); fuera del recolector de Python
            def _ya():
                if pop.get_parent() is not None:
                    pop.unparent()
                if getattr(self, "_voz_pop", None) is pop:
                    self._voz_pop = None
                return False
            GLib.idle_add(_ya)

        pop.connect("closed", soltar)
        self._voz_pop = pop
        pop.popup()
        campo.grab_focus()
        campo.select_region(0, -1)

    def _renombrar_voz(self, lid, viejo, nuevo):
        """Cambia el nombre (o une, si `nuevo` ya es otra voz) y deja a mano el Deshacer."""
        if lid in (getattr(self, "_voces_trabajo", None) or {}):
            self.aviso(tx.VOCES_OCUPADO)        # separar reescribe la transcripción: esperar
            return
        try:
            r = llamadas.renombrar_hablante(lid, viejo, nuevo)
        except Exception as e:
            self.aviso(error_humano(e))
            return
        if not r.get("ok"):
            if r.get("motivo") == "vacio":
                self.aviso(tx.VOZ_VACIO)
            return
        fmt = tx.VOZ_UNIDAS if r.get("unidas") else tx.VOZ_RENOMBRADA
        self._tras_cambio_voces(lid, fmt.format(viejo=hablantes.mostrar(r["viejo"]),
                                                nuevo=hablantes.mostrar(r["nombre"])), r["antes"])

    def _tras_cambio_voces(self, lid, texto, antes):
        self._repintar_voces(lid)
        aid = []

        def deshacer():
            llamadas.reponer_hablantes(lid, antes)
            self._repintar_voces(lid)
            if aid:
                self._cerrar_aviso(aid.pop())

        aid.append(self._empujar_aviso(texto, check=True, dura=papelera.UNDO_MS,
                                       acciones=[(tx.BTN_DESHACER, deshacer)]))

    def _repintar_voces(self, lid):
        """Los nombres aparecen en la transcripción, las tareas, las preguntas y la lista: se rearma todo
        sin perder dónde estaba leyendo la persona."""
        if getattr(self, "_llamada_sel", None) == lid:
            donde = [(sw.get_vadjustment(), sw.get_vadjustment().get_value())
                     for sw in (self._det_sw, self._trans_sw) if sw is not None]
            self._llenar_detalle_llamada()

            def volver():
                for adj, v in donde:
                    adj.set_value(min(v, max(0.0, adj.get_upper() - adj.get_page_size())))
                return False
            GLib.idle_add(volver)
        try:
            self._llenar_lista_llamadas()
        except Exception:
            pass

    def _boton_separar_voces(self, c):
        """«Separar voces» en la cabecera de la transcripción. None si esta grabación no tiene audio."""
        lid = c["id"]
        motivo = llamadas.se_puede_separar(c)
        if motivo in ("sin_audio", "en_proceso", "sin_motor"):
            return None
        trabajando = getattr(self, "_voces_trabajo", {}).get(lid)
        b = _boton(trabajando or tx.VOCES_BTN, "boton-vidrio", lambda i=lid: self._al_separar_voces(i))
        b.set_tooltip_text(tx.VOCES_TIP)
        b.set_sensitive(not trabajando)
        self._voces_boton = (lid, b)
        return b

    def _al_separar_voces(self, lid, bajar=False):
        from flow_lexa import transcribir as tr, voces
        trabajo = getattr(self, "_voces_trabajo", None)
        if trabajo is None:
            trabajo = self._voces_trabajo = {}
        if trabajo:
            return
        if llamadas.en_proceso_ligero() or self._grabando:
            self.aviso(tx.VOCES_ESPERA)
            return
        d = llamadas.obtener(lid)
        motivo = llamadas.se_puede_separar(d)
        if motivo not in ("", "sin_modelo"):
            self.aviso({"sin_audio": tx.VOCES_SIN_AUDIO, "sin_motor": tx.VOCES_SIN_MOTOR}.get(motivo, tx.VOCES_ESPERA))
            return
        if motivo == "sin_modelo" and not bajar:
            # Bajar algo de internet nunca es sorpresa: se avisa cuánto pesa y lo decide la persona.
            aid = []

            def dale():
                if aid:
                    self._cerrar_aviso(aid.pop())
                self._al_separar_voces(lid, bajar=True)

            aid.append(self._empujar_aviso(tx.VOCES_FALTA.format(mb=voces.MODELO_MB), dura=papelera.UNDO_MS,
                                           acciones=[(tx.VOCES_BAJAR_BTN, dale)]))
            return
        trabajo[lid] = tx.VOCES_SEPARANDO
        estado = {"pct": None}

        def pintar():
            lid_b, b = getattr(self, "_voces_boton", (None, None))
            if b is not None and lid_b == lid:
                try:
                    b.set_label(trabajo.get(lid) or tx.VOCES_BTN)
                    b.set_sensitive(lid not in trabajo)
                except Exception:
                    pass

        def tick():
            if lid not in trabajo:
                return False
            if estado["pct"] is not None:
                trabajo[lid] = tx.VOCES_BAJANDO.format(pct=estado["pct"])
            else:
                trabajo[lid] = tr.texto_progreso() or tx.VOCES_SEPARANDO
            pintar()
            return True

        def work():
            r = {"ok": False, "motivo": "falla"}
            try:
                if motivo == "sin_modelo":
                    estado["pct"] = 0
                    ok, por = voces.bajar_modelo(
                        progreso=lambda b, t: estado.__setitem__("pct", int(100 * b / t) if t else 0))
                    estado["pct"] = None
                    if not ok:
                        r = {"ok": False, "motivo": por}
                        return
                r = llamadas.separar_voces(lid)
            except Exception as e:
                r = {"ok": False, "motivo": "falla", "error": str(e)}
            finally:
                GLib.idle_add(fin, r)

        def fin(r):
            trabajo.pop(lid, None)
            if not r.get("ok"):
                pintar()
                self.aviso({
                    "red": tx.VOCES_ERR_RED, "dañado": tx.VOCES_ERR_RED, "disco": tx.VOCES_ERR_DISCO,
                    "sin_motor": tx.VOCES_SIN_MOTOR, "sin_audio": tx.VOCES_SIN_AUDIO,
                    "sin_voz": tx.VOCES_SIN_VOZ, "en_proceso": tx.VOCES_ESPERA,
                }.get(r.get("motivo"), tx.VOCES_ERR))
                return False
            n = int(r.get("voces") or 0)
            d2 = llamadas.obtener(lid) or {}
            pistas = sum(1 for k in ("audio_yo", "audio_otra") if d2.get(k))
            texto = tx.VOCES_LISTO_N.format(n=n) if n > max(1, pistas) else tx.VOCES_LISTO_1
            self._tras_cambio_voces(lid, texto, r["antes"])
            return False

        pintar()
        GLib.timeout_add(500, tick)
        threading.Thread(target=work, daemon=True).start()

    def _fila_intervencion(self, g, con_audio=False, lid=None, nombres=None):
        """Una intervención: quién y, debajo, qué dijo. La hora y copiar aparecen al pasar el mouse (css);
        con audio, la hora es un botón que lleva ahí. Con `lid`, el nombre es un botón: cambiarlo o unir la voz con otra."""
        colh = hablantes.color_hablante(g.get("quien") or "", getattr(self, "_mapa_voces", None))
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(10))
        fila.add_css_class("intervencion")
        fila.add_css_class(colh["clase"])
        fila.set_hexpand(True)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(2))
        col.set_hexpand(True)
        col.set_size_request(0, -1)

        def hora(t, texto):
            if not con_audio:
                w = _lab(texto, "marca-habla")
            else:
                w = Gtk.Button(label=texto)
                w.add_css_class("marca-habla")
                w.set_tooltip_text(tx.ESCUCHAR_DESDE.format(marca=texto))
                try:
                    w.set_cursor_from_name("pointer")
                except Exception:
                    pass
                ir = lambda seg=t: self._esc_ir(seg, sonar=True, seguir=True)
                w.connect("clicked", lambda *_a: ir())
                _marcar_accion(w, ir)
            w.set_halign(Gtk.Align.START)
            return w

        textos = list(g.get("textos") or [g.get("texto") or ""])
        tiempos = list(g.get("tiempos") or [])
        if len(tiempos) != len(textos):
            tiempos = [g.get("t") or 0] * len(textos)
        cabeza = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(8))
        if lid is None:
            quien = _lab(hablantes.mostrar(g.get("quien") or ""), "quien-habla")
        else:
            quien = self._boton_voz(lid, g.get("quien") or "", nombres or [])
        quien.add_css_class(colh["clase"])
        quien.set_valign(Gtk.Align.BASELINE)
        cabeza.append(quien)
        if g.get("marca"):
            marca = hora(tiempos[0], g.get("marca"))
            marca.set_valign(Gtk.Align.BASELINE)
            cabeza.append(marca)
        col.append(cabeza)
        partes = []
        for t, texto in zip(tiempos, textos):
            caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(2))
            caja.add_css_class("parte-habla")
            cuerpo_k = _lab(texto, "cuerpo", wrap=True)
            caja.append(cuerpo_k)
            col.append(caja)
            try:
                seg = float(t or 0)
            except (TypeError, ValueError):
                seg = 0.0
            partes.append({"t": seg, "caja": caja, "cuerpo": cuerpo_k, "texto": texto})
        fila._partes = partes
        cuerpo = partes[0]["cuerpo"] if partes else None
        fila.append(col)
        copiar = Gtk.Button.new_from_icon_name("edit-copy-symbolic")
        copiar.add_css_class("copiar-habla")
        copiar.set_tooltip_text(tx.BTN_COPIAR)
        copiar.set_valign(Gtk.Align.START)
        try:
            copiar.set_cursor_from_name("pointer")
            copiar.update_property([Gtk.AccessibleProperty.LABEL], [tx.BTN_COPIAR])
        except Exception:
            pass
        al_copiar = lambda t=g.get("texto") or "": self._copiar(t)
        copiar.connect("clicked", lambda *_a: al_copiar())
        _marcar_accion(copiar, al_copiar)
        fila.append(copiar)
        return fila, cuerpo

    # ---- buscar dentro de la transcripción

    def _armar_busca_trans(self):
        """Renglón fijo arriba del detalle: campo, «3 de 12», anterior, siguiente y cerrar."""
        barra = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(6))
        barra.add_css_class("busca-trans")
        barra.set_visible(False)
        lupa = Gtk.Image.new_from_icon_name("lexa-buscar-symbolic")
        lupa.set_pixel_size(px(15))
        lupa.add_css_class("busca-lupa")
        barra.append(lupa)
        campo = Gtk.Entry()
        campo.add_css_class("campo")
        campo.set_placeholder_text(tx.BUSCAR_TRANS)
        campo.set_hexpand(True)
        campo.set_size_request(px(120), px(32))
        campo.connect("changed", self._al_busca_trans)
        barra.append(campo)
        cuenta = _lab("", "busca-cuenta")
        cuenta.set_valign(Gtk.Align.CENTER)
        barra.append(cuenta)

        def boton(icono, texto, fn):
            b = Gtk.Button.new_from_icon_name(icono)
            b.add_css_class("boton-icono")
            b.set_valign(Gtk.Align.CENTER)
            b.set_tooltip_text(texto)
            try:
                b.set_cursor_from_name("pointer")
                b.update_property([Gtk.AccessibleProperty.LABEL], [texto])
            except Exception:
                pass
            b.connect("clicked", lambda *_a: fn())
            _marcar_accion(b, fn)
            barra.append(b)
            return b

        self._busca_ant = boton("lexa-arriba-symbolic", tx.BUSCAR_TRANS_ANT, lambda: self._trans_siguiente(-1))
        self._busca_sig = boton("lexa-abajo-symbolic", tx.BUSCAR_TRANS_SIG, lambda: self._trans_siguiente(1))
        boton("lexa-cerrar-symbolic", tx.BUSCAR_TRANS_CERRAR, self._cerrar_busca_trans)
        self._trans_busca = campo
        self._busca_cuenta = cuenta
        return barra

    def _abrir_busca_trans(self):
        barra, campo = self._busca_bar, self._trans_busca
        if barra is None or campo is None or not self._trans_partes:
            return False
        if getattr(self, "_grab_tab_activa", None) != "trans" and "trans" in (getattr(self, "_grab_tabs", None) or {}):
            self._grab_mostrar_tab("trans")
        barra.set_visible(True)
        if getattr(self, "_trans_rev", None) is not None:
            self._trans_rev.set_reveal_child(True)   # la búsqueda necesita el texto a la vista
        campo.grab_focus()
        try:
            campo.select_region(0, -1)
        except Exception:
            pass
        self._al_busca_trans(campo)
        return True

    def _cerrar_busca_trans(self):
        barra, campo = self._busca_bar, self._trans_busca
        if barra is None or campo is None:
            return
        estaba = barra.get_visible()
        tenia_foco = estaba and self.get_focus() is not None and self.get_focus().is_ancestor(barra)
        barra.set_visible(False)
        if campo.get_text():
            campo.set_text("")
        self._trans_hits = []
        self._trans_hit_i = None
        self._pintar_hits_trans()
        if tenia_foco and self._trans_sw is not None:
            self._trans_sw.grab_focus()

    def _al_busca_trans(self, entry):
        q = (entry.get_text() or "").strip()
        hits = []
        for i, parte in enumerate(self._trans_partes):
            for a, z in hablantes.coincidencias(parte["texto"], q):
                hits.append((i, a, z))
        self._trans_hits = hits
        self._trans_hit_i = 0 if hits else None
        self._pintar_hits_trans()
        if hits:
            self._scroll_trans_a(0)

    def _pintar_hits_trans(self):
        hits = getattr(self, "_trans_hits", None) or []
        activo = self._trans_hit_i
        por_parte = {}
        for n, (i, a, z) in enumerate(hits):
            por_parte.setdefault(i, []).append((a, z, n))
        fila_activa = None
        for i, parte in enumerate(self._trans_partes):
            pares = por_parte.get(i) or []
            act = None
            for k, (_a, _z, n) in enumerate(pares):
                if n == activo:
                    act = k
                    fila_activa = parte.get("fila")
            parte["cuerpo"].set_hits([(a, z) for a, z, _n in pares], activo=act)
        for fila in self._trans_filas:
            if fila is fila_activa:
                fila.add_css_class("busca-fila")
            else:
                fila.remove_css_class("busca-fila")
        cuenta = getattr(self, "_busca_cuenta", None)
        if cuenta is not None:
            campo = self._trans_busca
            hay_texto = bool(campo is not None and (campo.get_text() or "").strip())
            if hits:
                cuenta.set_label(tx.BUSCAR_TRANS_N.format(i=(activo or 0) + 1, n=len(hits)))
            else:
                cuenta.set_label(tx.BUSCAR_TRANS_NADA if hay_texto else "")
            for b in (self._busca_ant, self._busca_sig):
                b.set_sensitive(len(hits) > 1)

    def _trans_siguiente(self, direccion=1):
        hits = getattr(self, "_trans_hits", None) or []
        if not hits:
            return
        self._trans_hit_i = hablantes.siguiente_hit(hits, self._trans_hit_i, direccion)
        self._pintar_hits_trans()
        self._scroll_trans_a(self._trans_hit_i)

    def _saltar_marca(self, marca):
        idx = hablantes.indice_marca(getattr(self, "_trans_grupos", None) or [], marca)
        if idx is None or not (0 <= idx < len(self._trans_filas)):
            self.aviso(tx.NO_MARCA_TIEMPO)
            return
        self._traer_a_la_vista(self._trans_filas[idx])

    def _scroll_trans_a(self, n):
        """Lleva la vista al resultado número n de la búsqueda (al renglón exacto, no solo a la fila)."""
        hits = getattr(self, "_trans_hits", None) or []
        if not (0 <= n < len(hits)):
            return
        i, a, _z = hits[n]
        cuerpo = self._trans_partes[i]["cuerpo"]

        def ir():
            try:
                y, alto = cuerpo.y_de(a)
            except Exception:
                y, alto = 0, 0
            self._traer_a_la_vista(cuerpo, y, alto or None)
            return False

        ir()
        GLib.idle_add(ir)       # recién armado todavía no tiene tamaño: se repite con el tamaño real

    def _lado_de(self, w):
        """(contenido, scroll) del lado donde está el widget."""
        if self._trans_doc is not None and w.is_ancestor(self._trans_doc):
            return self._trans_doc, self._trans_sw
        return self._llamadas_detalle, self._det_sw

    def _zona_en_detalle(self, w, y=0.0, alto=None):
        """(arriba, abajo) de un widget dentro del detalle, en las unidades del scroll. None si no se ve."""
        base = self._lado_de(w)[0]
        try:
            if base is None or not w.get_mapped():
                return None
            ok, rect = w.compute_bounds(base)
            if not ok:
                return None
        except Exception:
            return None
        arriba = float(rect.get_y()) + float(y or 0)
        return arriba, arriba + float(alto if alto else rect.get_height())

    def _a_la_vista(self, w):
        """True si al menos una parte del widget está dentro de lo que muestra el scroll."""
        zona, sw = self._zona_en_detalle(w), self._lado_de(w)[1]
        if zona is None or sw is None:
            return False
        adj = sw.get_vadjustment()
        return zona[1] > adj.get_value() and zona[0] < adj.get_value() + adj.get_page_size()

    def _traer_a_la_vista(self, w, y=0.0, alto=None):
        """Mueve el scroll lo justo para que se vea: si ya está a la vista, no toca nada."""
        if (self._grab_angosto and not w.get_mapped() and getattr(self, "_grab_tab_activa", None) != "trans"
                and w.is_ancestor(self._trans_doc)
                and "trans" in (getattr(self, "_grab_tabs", None) or {})):
            # Una cita o una marca de lo que se dijo mientras se ve el resumen: se pasa de lado.
            self._grab_mostrar_tab("trans")
            GLib.idle_add(lambda: self._traer_a_la_vista(w, y, alto) and False)
            return
        zona, sw = self._zona_en_detalle(w, y, alto), self._lado_de(w)[1]
        if zona is None or sw is None:
            return
        adj = sw.get_vadjustment()
        val, pag, aire = adj.get_value(), adj.get_page_size(), px(28)
        arriba, abajo = zona
        if arriba - aire < val:
            nuevo = arriba - aire
        elif abajo + aire > val + pag:
            nuevo = min(arriba - aire, abajo + aire - pag)
        else:
            return
        adj.set_value(max(0.0, min(nuevo, adj.get_upper() - pag)))

    # ---- escuchar la grabación

    def _esc_sincronizar(self, c):
        """Deja el reproductor en la grabación que se ve; cambiar de grabación corta el audio.
        Devuelve qué audio tiene (reproductor.analizar)."""
        lid = c["id"] if c else None
        if self._esc is not None and self._esc_lid != lid:
            self._esc_cerrar()
        self._esc_lid = lid
        if c is None:
            self._esc_info = None
        elif self._esc is None:
            self._esc_info = reproductor.analizar(c)
        return self._esc_info or {}

    def _esc_cerrar(self):
        r, self._esc = self._esc, None
        if self._esc_tid:
            GLib.source_remove(self._esc_tid)
            self._esc_tid = 0
        if self._esc_pend_tid:
            GLib.source_remove(self._esc_pend_tid)
            self._esc_pend_tid = 0
        self._esc_pend = None
        if r is not None:
            r.cerrar()

    def _esc_pausar(self):
        r = getattr(self, "_esc", None)
        if r is not None and r.sonando():
            r.pausar()
            self._esc_refrescar()

    def _esc_obtener(self):
        info = self._esc_info or {}
        if info.get("estado") != "ok":
            return None
        if self._esc is None:
            lid = self._esc_lid
            self._esc = reproductor.Reproductor(
                info, al_cambiar=lambda motivo: GLib.idle_add(self._esc_evento, lid, motivo))
        return self._esc

    def _esc_evento(self, lid, motivo):
        """Algo cambió solo: terminó, falló o lo cortaron de afuera. Llega desde el hilo del audio."""
        r = self._esc
        if r is None or lid != self._esc_lid:
            return False
        if motivo == "error":
            self._esc_avisar_error(r)
        elif motivo == "cortado" and grabador.esta_grabando():
            self.aviso(tx.ESCUCHAR_CORTADO_GRAB)
        self._esc_refrescar()
        return False

    def _esc_avisar_error(self, r):
        if r.error == "sin_programa":
            from flow_lexa import distro
            self.aviso(tx.ESCUCHAR_SIN_PROGRAMA.format(comando=distro.comando_instalar("pipewire")))
        else:
            self.aviso(tx.ESCUCHAR_NO_ARRANCA)

    def _esc_puede_sonar(self):
        if grabador.esta_grabando():
            self.aviso(tx.ESCUCHAR_GRABANDO)
            return False
        return True

    def _esc_alternar(self):
        r = self._esc_obtener()
        if r is None:
            return
        if r.sonando():
            r.pausar()
        elif self._esc_puede_sonar():
            self._esc_mostrar_dock()
            self._esc_aplicar_pend()
            if not r.reproducir():
                self._esc_avisar_error(r)
            self._esc_andar()
        self._esc_refrescar()

    def _esc_ir(self, seg, sonar=False, seguir=False):
        """Va a ese segundo. sonar=True arranca desde ahí; si no, respeta si estaba sonando o en pausa."""
        r = self._esc_obtener()
        if r is None:
            return
        if self._esc_pend_tid:
            GLib.source_remove(self._esc_pend_tid)
            self._esc_pend_tid = 0
        self._esc_pend = None
        self._esc_seguir = self._esc_seguir or seguir
        if sonar:
            if not self._esc_puede_sonar():
                return
            self._esc_mostrar_dock()
            ok = r.reproducir(desde=seg)
        else:
            ok = r.ir_a(seg)
        if not ok:
            self._esc_avisar_error(r)
        self._esc_andar()
        self._esc_refrescar()

    def _esc_saltar(self, delta):
        r = self._esc_obtener()
        if r is None:
            return
        base = self._esc_pend if self._esc_pend is not None else r.posicion()
        self._esc_ir(base + delta)

    def _esc_velocidad(self):
        """Cada toque pasa a la velocidad siguiente: 1× → 1,25× → 1,5× → 2× → 0,75× → 1×."""
        r = self._esc_obtener()
        if r is None:
            return
        vs = reproductor.VELOCIDADES
        orden = [v for v in vs if v >= 1.0] + [v for v in vs if v < 1.0]
        r.fijar_velocidad(orden[(orden.index(r.velocidad) + 1) % len(orden)] if r.velocidad in orden else 1.0)
        self._esc_andar()
        self._esc_refrescar()

    def _esc_al_arrastrar(self, _barra, _tipo, valor):
        """El usuario mueve la barra: la hora cambia ya, y el audio salta cuando deja de moverla."""
        r = self._esc_obtener()
        if r is None:
            return True
        self._esc_pend = max(0.0, min(float(valor), r.duracion))
        lab = self._esc_w.get("actual")
        if lab is not None:
            lab.set_label(reproductor.reloj(self._esc_pend))
        if self._esc_pend_tid:
            GLib.source_remove(self._esc_pend_tid)
        self._esc_pend_tid = GLib.timeout_add(160, self._esc_aplicar_pend)
        return False

    def _esc_aplicar_pend(self):
        self._esc_pend_tid = 0
        seg = self._esc_pend
        if seg is not None:
            self._esc_ir(seg)
        return False

    def _esc_andar(self):
        if not self._esc_tid:
            self._esc_tid = GLib.timeout_add(100, self._esc_tick)

    def _esc_tick(self):
        r = self._esc
        self._esc_refrescar()
        if r is None or not r.sonando():
            self._esc_tid = 0
            return False
        return True

    def _esc_refrescar(self):
        """Pone al día el botón, la barra, la hora y la frase marcada."""
        r, w = self._esc, self._esc_w
        if w:
            sonando = r is not None and r.sonando()
            pos = r.posicion() if r is not None else 0.0
            icono = "lexa-pausa-symbolic" if sonando else "lexa-play-symbolic"
            if w.get("icono") != icono:
                w["icono"] = icono
                w["play"].set_icon_name(icono)
                texto = tx.ESCUCHAR_PAUSA if sonando else tx.ESCUCHAR_PLAY
                w["play"].set_tooltip_text(texto)
                try:
                    w["play"].update_property([Gtk.AccessibleProperty.LABEL], [texto])
                except Exception:
                    pass
            if self._esc_pend is None:
                w["barra"].set_value(pos)
                w["actual"].set_label(reproductor.reloj(pos))
            vel = reproductor.texto_velocidad(r.velocidad if r is not None else 1.0)
            if w["vel"].get_label() != vel:
                w["vel"].set_label(vel)
        self._esc_marcar_frase()

    def _esc_marcar_frase(self):
        """Marca lo que se está diciendo. La vista lo sigue solo si la frase anterior estaba a la vista
        (o si se tocó una hora): quien se fue a leer otra parte no pierde su lugar."""
        partes, r = self._trans_partes, self._esc
        act = ()
        if partes and r is not None and r.activo():
            act = tuple(reproductor.activos([p["t"] for p in partes], r.posicion()))
        if act == self._esc_act:
            return
        previas = self._esc_act or ()
        se_veia = any(self._a_la_vista(partes[i]["caja"]) for i in previas if i < len(partes))
        self._esc_act = act
        filas = []
        for i, parte in enumerate(partes):
            if i in act:
                parte["caja"].add_css_class("sonando")
                filas.append(parte.get("fila"))
            else:
                parte["caja"].remove_css_class("sonando")
        for fila in self._trans_filas:
            if any(fila is f for f in filas):
                fila.add_css_class("sonando")
            else:
                fila.remove_css_class("sonando")
        if act and (se_veia or self._esc_seguir):
            self._esc_seguir = False
            self._traer_a_la_vista(partes[act[0]]["caja"])

    def _llenar_dock(self, c, info):
        """La barra de abajo: controles si hay audio; si no, por qué no se puede escuchar."""
        dock = self._esc_dock
        if dock is None:
            return
        self._vaciar(dock)
        self._esc_w = {}
        if c is None or (c.get("tipo") or "") == "nota":      # de las notas de voz no se guarda el audio
            dock.set_visible(False)
            return
        estado = info.get("estado")
        msj, boton = None, None
        if estado == "ok":
            if not reproductor.programa():
                from flow_lexa import distro
                msj = tx.ESCUCHAR_SIN_PROGRAMA.format(comando=distro.comando_instalar("pipewire"))
        elif estado == "borrado":
            msj = tx.ESCUCHAR_BORRADO
            if papelera.audio_en_papelera(c["id"]):
                boton = _boton(tx.ESCUCHAR_RECUPERAR, "boton-vidrio",
                               lambda i=c["id"]: self._al_recuperar_audio(i))
        elif estado == "roto":
            msj = tx.ESCUCHAR_ROTO
        elif estado == "falta":
            msj = tx.ESCUCHAR_FALTA
        else:
            msj = tx.ESCUCHAR_SIN_AUDIO
        if msj:
            fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(10))
            fila.set_valign(Gtk.Align.CENTER)
            img = Gtk.Image.new_from_icon_name("audio-x-generic-symbolic")
            img.set_pixel_size(px(16))
            img.add_css_class("esc-msj-icono")
            img.set_valign(Gtk.Align.START)
            img.set_margin_top(px(2))
            fila.append(img)
            fila.append(_lab(msj, "esc-msj", wrap=True))
            if boton is not None:
                boton.set_halign(Gtk.Align.END)
                fila.append(boton)
            dock.append(fila)
            return
        dur = float(info.get("duracion") or 0)
        r = self._esc

        def boton_txt(texto, clase, fn, tip):
            b = Gtk.Button(label=texto)
            b.add_css_class(clase)
            b.set_valign(Gtk.Align.CENTER)
            b.set_tooltip_text(tip)
            try:
                b.set_cursor_from_name("pointer")
                b.update_property([Gtk.AccessibleProperty.LABEL], [tip])
            except Exception:
                pass
            b.connect("clicked", lambda *_a: fn())
            _marcar_accion(b, fn)
            return b

        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(6))
        fila.set_valign(Gtk.Align.CENTER)
        play = Gtk.Button.new_from_icon_name("lexa-play-symbolic")
        play.add_css_class("esc-play")
        play.set_valign(Gtk.Align.CENTER)
        try:
            play.set_cursor_from_name("pointer")
        except Exception:
            pass
        play.connect("clicked", lambda *_a: self._esc_alternar())
        _marcar_accion(play, self._esc_alternar)
        fila.append(play)
        total = reproductor.reloj(dur)
        actual = _lab(reproductor.reloj(0), "esc-tiempo")
        actual.set_width_chars(len(total))
        actual.set_xalign(1.0)
        actual.set_margin_start(px(6))
        fila.append(actual)
        barra = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0.0, max(dur, 0.1), 1.0)
        barra.add_css_class("esc-barra")
        barra.set_draw_value(False)
        barra.set_hexpand(True)
        barra.set_size_request(px(80), -1)
        barra.set_increments(reproductor.SALTO_S, reproductor.SALTO_S * 3)
        barra.set_tooltip_text(tx.ESCUCHAR_POSICION)
        try:
            barra.update_property([Gtk.AccessibleProperty.LABEL], [tx.ESCUCHAR_POSICION])
        except Exception:
            pass
        barra.connect("change-value", self._esc_al_arrastrar)
        fila.append(barra)
        fila.append(_lab(total, "esc-tiempo"))
        vel = boton_txt(reproductor.texto_velocidad(r.velocidad if r is not None else 1.0), "esc-vel",
                        self._esc_velocidad, tx.ESCUCHAR_VELOCIDAD)
        vel.set_size_request(px(52), -1)
        fila.append(vel)
        dock.append(fila)
        notas = [{"solo_yo": tx.ESCUCHAR_SOLO_YO, "solo_otra": tx.ESCUCHAR_SOLO_OTRA,
                  "incompleto": tx.ESCUCHAR_INCOMPLETO}[n] for n in info.get("notas") or []]
        if notas:
            dock.append(_lab(" ".join(notas), "esc-msj", wrap=True))
        self._esc_w = {"play": play, "barra": barra, "actual": actual, "vel": vel, "icono": None}

    def _tecla_escuchar(self, keyval, state):
        """Teclas de la grabación, antes que los widgets: espacio = escuchar/pausar, flechas = saltar 10 s,
        y Enter/Escape dentro del buscador. No le saca el espacio a un campo de texto ni a un botón
        elegido con el teclado."""
        if self._pagina not in GRAB_PAGINAS or self._esc_dock is None:
            return False
        if (self._buscar_abierto or self._nota_abierto or self._resumir_abierto
                or getattr(self, "_diario_abierto", False)):
            return False
        try:
            if self.get_visible_dialog() is not None:
                return False
        except Exception:
            pass
        foco = self.get_focus()
        barra = self._busca_bar
        if foco is not None and barra is not None and barra.get_visible() and foco.is_ancestor(barra):
            if keyval == Gdk.KEY_Escape:
                self._cerrar_busca_trans()
                return True
            if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and isinstance(foco, (Gtk.Editable, Gtk.Text)):
                self._trans_siguiente(-1 if state & Gdk.ModifierType.SHIFT_MASK else 1)
                return True
            return False
        if state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK
                    | Gdk.ModifierType.SUPER_MASK | Gdk.ModifierType.SHIFT_MASK):
            return False
        if not self._grab_abierta():
            return False
        if keyval == Gdk.KEY_Escape and not isinstance(foco, (Gtk.Editable, Gtk.Text, Gtk.TextView)) \
                and (foco is None or foco.get_ancestor(Gtk.Popover) is None):
            self._grab_atras()
            return True
        if (self._esc_info or {}).get("estado") != "ok" or not self._esc_w:
            return False
        if foco is not None:
            if isinstance(foco, (Gtk.Editable, Gtk.Text, Gtk.TextView)):
                return False
            if foco.get_ancestor(Gtk.Popover) is not None:
                return False
        if keyval in (Gdk.KEY_space, Gdk.KEY_KP_Space):
            con_teclado = False
            try:
                con_teclado = bool(self.get_focus_visible())
            except Exception:
                pass
            if con_teclado and isinstance(foco, (Gtk.Button, Interruptor, Gtk.CheckButton)):
                return False        # eligió ese control con el teclado: el espacio es suyo
            self._esc_alternar()
            return True
        if keyval in (Gdk.KEY_Left, Gdk.KEY_KP_Left, Gdk.KEY_Right, Gdk.KEY_KP_Right):
            if self._esc is None or not self._esc.activo() or isinstance(foco, Gtk.Scale):
                return False        # sin audio en marcha, las flechas mueven el foco como siempre
            atras = keyval in (Gdk.KEY_Left, Gdk.KEY_KP_Left)
            self._esc_saltar(-reproductor.SALTO_S if atras else reproductor.SALTO_S)
            return True
        return False

    def _borrar_audio(self, lid):
        if self._esc_lid == lid:
            self._esc_cerrar()          # suelta los archivos antes de moverlos
        try:
            pid = papelera.tirar_audio(lid)
        except Exception as err:        # p. ej. disco de solo lectura: avisar, no fallar callado
            self.aviso(error_humano(err))
            return
        self._tras_borrar(pid)

    def _al_recuperar_audio(self, lid):
        pid = papelera.audio_en_papelera(lid)
        try:
            ok = bool(pid) and papelera.restaurar(pid)
        except Exception as err:
            self.aviso(error_humano(err))
            return
        if ok:
            self._undo_ids = [x for x in self._undo_ids if x != int(pid)]
            self.aviso(tx.AUDIO_RECUPERADO, check=True)
        else:
            self.aviso(tx.AUDIO_NO_RECUPERA)
        self._llenar_detalle_llamada()

    def _al_cerebro(self, lid, actualizar=False):
        if ajustes.confirmar_cerebro():
            self._confirmar_cerebro(lid, actualizar=actualizar)
            return
        self._enviar_cerebro(lid, actualizar=actualizar)

    def _confirmar_cerebro(self, lid, actualizar=False):
        preview = llamadas.nota_cerebro(lid) or ""
        dlg = Adw.AlertDialog(
            heading=tx.NOTAS_MENU_ACTUALIZAR if actualizar else tx.NOTAS_MENU_CEREBRO,
            body=tx.VISTA_PREVIA_CEREBRO,
        )
        view = Gtk.TextView()
        view.set_editable(False)
        view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        view.get_buffer().set_text(preview)
        sw = Gtk.ScrolledWindow()
        sw.set_min_content_height(px(180))
        sw.set_max_content_height(px(320))
        sw.set_child(view)
        dlg.set_extra_child(sw)
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("ok", tx.ACTUALIZAR if actualizar else tx.ENVIAR)
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_close_response("cancel")
        dlg.set_default_response("cancel")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "ok":
                return
            self._enviar_cerebro(lid, actualizar=actualizar)

        dlg.choose(self, None, done)

    def _enviar_cerebro(self, lid, actualizar=False):
        dest = llamadas.enviar_cerebro(lid, actualizar=actualizar)
        if dest is None:
            self.aviso(tx.NO_PUDE_ESCRIBIR_NOTA)
            return
        self.aviso(
            tx.NOTA_ACTUALIZADA if actualizar else tx.NOTA_OK,
            check=True,
        )
        self._llenar_detalle_llamada()

    def _al_quitar_cerebro(self, lid):
        dlg = Adw.AlertDialog(
            heading=tx.QUITAR_CEREBRO_TIT,
            body=(
                tx.QUITAR_CEREBRO_BODY.format(dias=tx.n_dias(papelera.dias_retencion()))
            ),
        )
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("ok", tx.QUITAR)
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_close_response("cancel")
        dlg.set_default_response("cancel")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "ok":
                return
            pid = llamadas.quitar_cerebro(lid)
            if pid:
                self._tras_borrar(pid)
            else:
                self.aviso(tx.NO_HABIA_NOTA)
            self._llenar_detalle_llamada()

        dlg.choose(self, None, done)

    def _al_procesar_incompleta(self, lid):
        self.aviso(tx.PROCESANDO_INTERRUMPIDA)

        def work():
            try:
                r = grabador.procesar_incompleta(lid)
                err = None
            except Exception as e:
                r, err = None, str(e)
            GLib.idle_add(self._fin_procesar_incompleta, r, err)

        threading.Thread(target=work, daemon=True).start()

    def _fin_procesar_incompleta(self, r, err):
        if err:
            self.aviso(error_humano(err))
            return False
        self.aviso(tx.LLAMADA_LISTA, check=True)
        self._llenar_detalle_llamada()
        self._llenar_lista_llamadas()
        return False

    def _texto_costo_resumen(self, lid):
        c = llamadas.obtener(lid)
        if not c:
            return ""
        from flow_lexa import transcribir as tr
        return resumen.cuerpo_granola(
            tr.como_texto(c.get("transcripcion")),
            c.get("mis_notas") or "",
        )

    def _al_reresumir(self, lid, plantilla):
        if self._mis_notas_tid and self._mis_notas_lid == lid:
            GLib.source_remove(self._mis_notas_tid)
            self._mis_notas_tid = 0
            view_buf = getattr(self, "_mis_notas_buf", None)
            if view_buf is not None:
                self._flush_mis_notas(lid, view_buf)
        texto = self._texto_costo_resumen(lid)
        if resumen.necesita_confirmar(texto):
            self._preguntar_costo_resumen(lid, plantilla)
            return
        self._lanzar_reresumir(lid, plantilla)

    def _preguntar_costo_resumen(self, lid, plantilla):
        texto = self._texto_costo_resumen(lid)
        usd = formatear_usd(resumen.estimado_usd(texto), 2)
        dlg = Adw.AlertDialog(
            heading=tx.RESUMEN_LARGO,
            body=tx.RESUMEN_COSTO_BODY.format(usd=usd),
        )
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("ok", tx.RESUMIR_TIT)
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_close_response("cancel")
        dlg.set_default_response("cancel")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "ok":
                return
            self._lanzar_reresumir(lid, plantilla, confirmar_usd=True)

        dlg.choose(self, None, done)

    def _lanzar_reresumir(self, lid, plantilla, confirmar_usd=None):
        if lid in self._resumiendo:
            return
        self._resumiendo.add(lid)
        if self._llamada_sel == lid:
            self._llenar_detalle_llamada()
        self.aviso(tx.LEXA_RESUMIENDO)

        def work():
            try:
                r = llamadas.re_resumir(
                    lid, plantilla, confirmar_usd=confirmar_usd,
                )
                err = None
            except Exception as e:
                r, err = None, str(e)
            GLib.idle_add(self._fin_reresumir, r, err, lid)

        threading.Thread(target=work, daemon=True).start()

    def _fin_reresumir(self, r, err, lid=None):
        self._resumiendo.discard(lid)
        if (err or not r or not r.get("ok")) and self._llamada_sel == lid:
            self._llenar_detalle_llamada()      # se va el «resumiendo» y vuelve el botón
        if err:
            self.aviso(error_humano(err))
            return False
        if not r or not r.get("ok"):
            self.aviso((r or {}).get("motivo") or tx.ERR_NO_RESUMEN)
            return False
        self.aviso(tx.RESUMEN_ACTUALIZADO, check=True)
        self._llenar_detalle_llamada()
        self._llenar_lista_llamadas()
        return False

    def _confirmar_borrar_llamada(self, lid, titulo, peso_audio=0):
        """Con audio guardado, además ofrece borrar solo eso y quedarse con el texto."""
        dlg = Adw.AlertDialog(
            heading=tx.BORRAR_LLAMADA_TIT,
            body=tx.BORRAR_LLAMADA_BODY2.format(
                dias=tx.n_dias(papelera.dias_retencion()), titulo=truncar(titulo, 80))
            + ("\n\n" + tx.AUDIO_BORRAR_AYUDA.format(tam=formatear_bytes(peso_audio)) if peso_audio else ""),
        )
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        if peso_audio:
            dlg.add_response("audio", tx.AUDIO_BORRAR_BTN)
        dlg.add_response("borrar", tx.AUDIO_BORRAR_TODO if peso_audio else tx.BTN_BORRAR)
        dlg.set_response_appearance("borrar", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_close_response("cancel")
        dlg.set_default_response("cancel")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r == "audio":
                self._borrar_audio(lid)
                return
            if r != "borrar":
                return
            pid = papelera.tirar_llamada(lid)
            if pid:
                self._llamada_sel = None
            self._tras_borrar(pid)

        dlg.choose(self, None, done)

    def _pag_calendario(self, embebido=False):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_BLOQUES)
        if not embebido:
            root.add_css_class("pagina")
        cabeza = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        cabeza.set_hexpand(True)
        cabeza.set_size_request(0, -1)
        if not embebido:
            titc = self._cabecera_pagina("calendario", gcal.frase_estado())
            titc.set_hexpand(True)
            titc.set_size_request(0, -1)
            cabeza.append(titc)
        hijos_acc = []
        if agenda.conectado() or gcal.logueado():
            cls = "boton-vidrio boton-chico" if embebido else "boton-vidrio"
            if embebido:
                frase = gcal.frase_estado()
                hora_sync = ""
                try:
                    est = gcal.estado()
                    if (est.get("logueado") and not est.get("revocado")
                            and not est.get("offline") and est.get("ultima_sync")):
                        try:
                            hora_sync = datetime.datetime.fromisoformat(
                                est["ultima_sync"]).strftime("%H:%M")
                        except ValueError:
                            hora_sync = str(est["ultima_sync"])
                except Exception:
                    hora_sync = ""
                ok_sync = bool(hora_sync)
                corto = tx.CAL_CHIP_SYNC.format(hora=hora_sync) if ok_sync else frase
                chip = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                chip.add_css_class("chip-sync")
                chip.set_valign(Gtk.Align.CENTER)
                chip.set_tooltip_text(frase)
                if ok_sync:
                    dot = Gtk.Box()
                    dot.add_css_class("punto-sync")
                    dot.set_valign(Gtk.Align.CENTER)
                    chip.append(dot)
                chip.append(_lab(corto, "meta"))
                hijos_acc.append(acomodo.marcar(chip, acomodo.OPCIONAL))
            self._btn_nuevo_cal = _boton(tx.MAS_NUEVO, cls, lambda: None)
            hijos_acc.append(self._btn_nuevo_cal)
            if gcal.logueado() and gcal.estado().get("revocado"):
                # Sincronizar no puede andar sin permiso: en su lugar va el arreglo.
                cls_re = "boton-principal boton-chico" if embebido else "boton-principal"
                hijos_acc.append(_boton(tx.GCAL_RECONECTAR, cls_re, self._al_gcal_login))
                hijos_acc.append(self._boton_ayuda(
                    tx.CAL_AYUDA_VENCIDO, tx.CAL_AYUDA_PUBLICAR, tx.CAL_URL_PUBLICAR))
            else:
                b_sync = _boton(tx.CAL_SYNC, cls, self._al_sync_gcal)
                b_sync.set_tooltip_text(gcal.frase_estado())
                hijos_acc.append(b_sync)
            hijos_acc.append(_boton(tx.CAL_ORDENAR, cls, self._al_ordenar_gcal))
            if gcal._ultimo_undo():
                hijos_acc.append(_boton(tx.CAL_DESHACER, cls, self._al_deshacer_gcal))
        # En Agenda van en un solo renglón (el cartel de sincronizado se esconde si no entra); sueltos, bajan.
        if embebido:
            acc = acomodo.fila(sep=8, fin=True)
            for h in hijos_acc:
                acc.append(h)
        else:
            acc = _flujo(hijos_acc, 8, sep=8, homogeneo=False)
        for h in hijos_acc:
            h.set_valign(Gtk.Align.CENTER)
        acc.set_valign(Gtk.Align.CENTER)
        acc.set_hexpand(False)
        if embebido:
            self._acc_cal = acc if acc.get_first_child() is not None else None
        else:
            cabeza.append(acc)
            root.append(cabeza)

        if not agenda.conectado() and not gcal.logueado():
            root.append(self._asistente_calendario())
            return root if embebido else self._scroll(root)

        if self._cal_orden is not None:
            root.append(self._tarjeta_ordenar())
            return root if embebido else self._scroll(root)

        alta = _tarjeta()
        entrada = _entry(tx.CAL_PLACEHOLDER)
        prev = _lab(
            (cal_parse.como_humano(self._cal_preview) if self._cal_preview else tx.CAL_PREVIEW),
            "meta", wrap=True,
        )
        self._cal_prev_lab = prev

        def al_enter(*_a):
            t = (entrada.get_text() or "").strip()
            if not t:
                return
            p = cal_parse.parse_evento(t)
            self._cal_preview = p
            prev.set_texto(cal_parse.como_humano(p) if hasattr(prev, "set_texto") else "")
            if hasattr(prev, "set_texto"):
                prev.set_texto(cal_parse.como_humano(p))
            else:
                try:
                    prev.set_text(cal_parse.como_humano(p))
                except Exception:
                    pass
            if p.get("ambiguo") or p.get("falta_hora") or not p.get("ok"):
                self.aviso(p.get("aviso") or tx.CAL_SIN_HORA)
                return
            self._confirmar_alta_gcal(p, entrada)

        entrada.connect("activate", al_enter)
        alta.append(entrada)
        alta.append(prev)
        rev_alta = Gtk.Revealer()
        rev_alta.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        rev_alta.set_transition_duration(200 if self._debe_animar() else 0)
        rev_alta.set_child(alta)
        rev_alta.set_reveal_child(False)

        def alternar_alta(*_a):
            ver = not rev_alta.get_reveal_child()
            rev_alta.set_reveal_child(ver)
            if ver:
                entrada.grab_focus()

        try:
            self._btn_nuevo_cal.connect("clicked", alternar_alta)
        except Exception:
            pass
        root.append(rev_alta)

        card = _tarjeta()
        card.set_size_request(-1, px(520))
        chips = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        chips.add_css_class("segmento")
        chips.set_homogeneous(True)
        chips.set_halign(Gtk.Align.START)
        for clave, lab in (("semana", tx.CAL_SEMANA), ("hoy", tx.CAL_HOY)):
            b = Gtk.Button(label=lab)
            b.add_css_class("chip")
            if clave == (self._cal_vista or "semana"):
                b.add_css_class("activo")
            try:
                b.set_cursor_from_name("pointer")
            except Exception:
                pass
            b.connect("clicked", lambda *_a, c=clave: self._al_vista_cal(c))
            _marcar_accion(b, lambda c=clave: self._al_vista_cal(c))
            chips.append(b)
        card.append(chips)
        vista = self._cal_vista or "semana"
        try:
            if vista == "semana":
                # 7 días desde hoy; "la semana" por voz sigue siendo de lunes a domingo.
                h0 = datetime.datetime.now().astimezone().replace(
                    hour=0, minute=0, second=0, microsecond=0)
                evs = gcal.eventos_rango(h0, h0 + datetime.timedelta(days=7), refrescar=False)
            else:
                evs = gcal.listar_vista(vista, refrescar=False)
        except Exception:
            evs = []
        if not evs:
            try:
                ahora = datetime.datetime.now().astimezone()
                d0 = ahora.date()
                if vista == "semana":
                    desde = datetime.datetime(d0.year, d0.month, d0.day, tzinfo=ahora.tzinfo)
                    hasta = desde + datetime.timedelta(days=7)
                else:
                    desde = datetime.datetime(d0.year, d0.month, d0.day, tzinfo=ahora.tzinfo)
                    hasta = desde + datetime.timedelta(days=1)
                evs = agenda.eventos(desde=desde, hasta=hasta, ahora=ahora, refrescar=False)
            except Exception:
                evs = []
        if vista == "semana":
            # En una ventana angosta la semana se desliza de costado, sin empujar la página.
            costado = Gtk.ScrolledWindow()
            costado.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
            costado.set_vexpand(True)
            costado.set_child(self._grilla_semana_cal(evs))
            card.append(costado)
        elif not evs:
            card.append(_lab(tx.CAL_VACIO, "vacio", wrap=True))
        else:
            dia_ant = None
            i = 0
            for e in evs:
                st = e.get("start")
                d = st.date() if hasattr(st, "date") else None
                if d is not None and d != dia_ant:
                    if i:
                        card.append(_sep())
                    card.append(_lab(fecha_larga(d), "etiqueta"))
                    dia_ant = d
                elif i:
                    card.append(_sep())
                i += 1
                card.append(self._fila_evento_cal(e))
        root.append(card)
        return root if embebido else self._scroll(root)

    def _fila_evento_cal(self, e):
        st = e.get("start")
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        fila.set_margin_top(6)
        fila.set_margin_bottom(6)
        fila.set_valign(Gtk.Align.START)
        if e.get("todo_el_dia"):
            hora_txt = tx.CAL_TODO_EL_DIA
        else:
            hora_txt = formatear_hora(
                st.isoformat() if hasattr(st, "isoformat") else str(st or "")
            )
        hora = _lab(hora_txt, "meta")
        hora.set_size_request(px(72), -1)
        fila.append(hora)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        col.set_hexpand(True)
        col.set_size_request(0, -1)
        col.append(_lab(hoy.sin_emoji(e.get("titulo")) or tx.EVENTO, "cuerpo", wrap=True))
        meta = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        if e.get("lugar"):
            meta.append(_lab(e["lugar"], "meta", wrap=True, lineas=1))
        col.append(meta)
        accf = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        accf.set_halign(Gtk.Align.END)
        accf.append(_boton(tx.CAL_EDITAR, "boton-vidrio",
                           lambda ev=e: self._editar_gcal(ev)))
        accf.append(_boton(tx.CAL_MOVER, "boton-vidrio",
                           lambda ev=e: self._mover_gcal(ev)))
        accf.append(_boton(tx.CAL_BORRAR, "boton-vidrio boton-peligro",
                           lambda ev=e: self._confirmar_borrar_gcal(ev)))
        col.append(accf)
        fila.append(col)
        return fila

    def _grilla_semana_cal(self, evs):
        """Vista semana ancha: columnas por día con eventos y horas."""
        wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        wrap.add_css_class("grilla-semana")
        wrap.set_hexpand(True)
        ahora = datetime.datetime.now().astimezone()
        d0 = ahora.date()
        dias = [d0 + datetime.timedelta(days=i) for i in range(7)]  # siempre desde hoy
        por_dia = {d: [] for d in dias}
        for e in evs or []:
            st = e.get("start")
            d = st.date() if hasattr(st, "date") else None
            if d in por_dia:
                por_dia[d].append(e)
        if not any(por_dia.values()):
            wrap.append(_lab(tx.CAL_VACIO, "vacio", wrap=True))
            return wrap
        grilla = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        grilla.set_homogeneous(True)
        grilla.set_hexpand(True)
        nombres = tx.DIAS_CORTO
        for d in dias:
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            col.add_css_class("col-dia-cal")
            if d == d0:
                col.add_css_class("col-hoy")
            col.set_hexpand(True)
            cab = f"{nombres[d.weekday()]} {d.day}"
            col.append(_lab(cab, "etiqueta"))
            items = por_dia.get(d) or []
            if not items:
                col.append(_lab("—", "meta"))
            else:
                for e in items:
                    celda = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                    celda.add_css_class("evento-cal-celda")
                    fin_e = e.get("end")
                    if hasattr(fin_e, "tzinfo") and fin_e < ahora:
                        celda.add_css_class("evento-pasado")
                    st = e.get("start")
                    if e.get("todo_el_dia"):
                        h = tx.CAL_TODO_EL_DIA
                    else:
                        h = formatear_hora(
                            st.isoformat() if hasattr(st, "isoformat") else str(st or "")
                        )
                    hora_l = _lab(h, "meta")
                    hora_l.add_css_class("hora-evento")
                    hora_l.set_hexpand(True)
                    fila_h = acomodo.fila(sep=2)
                    acc = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
                    acc.add_css_class("acc-evento")
                    for icono, tip, fn, extra in (
                        ("document-edit-symbolic", tx.CAL_EDITAR,
                         lambda *_a, ev=e: self._editar_gcal(ev), ""),
                        ("user-trash-symbolic", tx.CAL_BORRAR,
                         lambda *_a, ev=e: self._confirmar_borrar_gcal(ev), " boton-peligro"),
                    ):
                        bi = Gtk.Button.new_from_icon_name(icono)
                        for c in ("boton-ghost" + extra).split():
                            bi.add_css_class(c)
                        bi.set_tooltip_text(tip)
                        bi.connect("clicked", fn)
                        acc.append(bi)
                    fila_h.append(acomodo.marcar(hora_l, cede=True))
                    fila_h.append(acomodo.marcar(acc, acomodo.ENCIMA))
                    celda.append(fila_h)
                    titulo = hoy.sin_emoji(e.get("titulo")) or tx.EVENTO
                    celda.append(_lab(titulo, "cuerpo", wrap=True, lineas=3))
                    celda.set_tooltip_text(" · ".join(x for x in (titulo, e.get("lugar")) if x))
                    col.append(celda)
            grilla.append(col)
        wrap.append(grilla)
        return wrap

    def _boton_ayuda(self, texto, etiqueta, url):
        """«?» que abre una explicación corta con el link que hace falta."""
        mb = Gtk.MenuButton()
        mb.set_child(Gtk.Label(label="?"))   # con set_label GTK agrega una flecha
        mb.add_css_class("boton-ghost")
        mb.add_css_class("boton-ayuda")
        mb.set_valign(Gtk.Align.CENTER)
        mb.set_halign(Gtk.Align.END)
        mb.set_tooltip_text(tx.CAL_AYUDA_TIP)
        try:
            mb.update_property([Gtk.AccessibleProperty.LABEL], [tx.CAL_AYUDA_TIP])
        except Exception:
            pass
        _marcar_accion(mb)
        pop = Gtk.Popover()
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(10))
        for lado in ("top", "bottom", "start", "end"):
            getattr(caja, f"set_margin_{lado}")(px(10))
        caja.set_size_request(px(320), -1)
        lab = _lab(texto, "cuerpo", wrap=True)
        caja.append(lab)
        caja.append(_boton(etiqueta, "boton-vidrio", lambda: (pop.popdown(), self._abrir_web(url))))
        pop.set_child(caja)
        mb.set_popover(pop)
        return mb

    def _ayuda_como_funciona(self):
        """«?» de Conexiones: qué son el Oído, el Cerebro y la Voz. Se ve recién al tocarlo."""
        mb = Gtk.MenuButton()
        mb.set_child(Gtk.Label(label="?"))   # con set_label GTK agrega una flecha
        mb.add_css_class("boton-ghost")
        mb.add_css_class("boton-ayuda")
        mb.set_valign(Gtk.Align.START)
        mb.set_halign(Gtk.Align.START)
        mb.set_tooltip_text(tx.CON_COMO_TIT)
        try:
            mb.update_property([Gtk.AccessibleProperty.LABEL], [tx.CON_COMO_TIT])
        except Exception:
            pass
        _marcar_accion(mb)
        pop = Gtk.Popover()
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(12))
        for lado in ("top", "bottom", "start", "end"):
            getattr(caja, f"set_margin_{lado}")(px(12))
        caja.set_size_request(px(340), -1)
        caja.append(_lab(tx.CON_COMO_TIT, "cuerpo"))
        for titulo, texto in tx.CON_COMO_PARTES:
            parte = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            parte.append(_lab(titulo, "cuerpo"))
            parte.append(_lab(texto, "meta", wrap=True))
            caja.append(parte)
        pop.set_child(caja)
        mb.set_popover(pop)
        return mb

    def _ayuda_gcal(self):
        return self._boton_ayuda(tx.CAL_AYUDA_GCAL, tx.CAL_AYUDA_PUBLICAR, tx.CAL_URL_PUBLICAR)

    def _asistente_calendario(self):
        """Agenda sin calendario: un botón. Los pasos son los mismos de Ajustes › Conexiones."""
        card = _tarjeta()
        card.append(_lab(tx.CAL_VACIO_TIT, "titulo-seccion", wrap=True))
        card.append(_lab(tx.CAL_VACIO_DET, "meta", wrap=True))
        botones = [_boton(tx.CAL_WIZ_CONECTAR, "boton-principal", lambda: self._abrir_conectar("cal")),
                   _boton(tx.CAL_VACIO_EDITAR, "boton-vidrio", self._dialogo_gcal_client)]
        card.append(_flujo(botones, 8, sep=8, homogeneo=False))
        card.append(_lab(tx.CAL_VACIO_NOTA, "meta", wrap=True))
        return card

    def _abrir_web(self, url):
        import webbrowser
        try:
            webbrowser.open(url, new=1, autoraise=True)
        except Exception as err:
            self.aviso(error_humano(err))

    def _al_conectar_gcal(self, cid, secret):
        try:
            gcal.guardar_client(cid, secret)
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self._al_gcal_login()

    def _al_vista_cal(self, clave):
        self._cal_vista = clave
        self._recargar()

    def _al_sync_gcal(self):
        def trabajo():
            err = []
            try:
                gcal.sincronizar(forzar=True)
            except Exception as e:
                err.append(error_humano(e))
            def done():
                self.aviso(err[0] if err else tx.CAL_AL_DIA, check=not err)
                self._recargar()
                return False
            GLib.idle_add(done)
        threading.Thread(target=trabajo, daemon=True).start()

    def _gcal_en_hilo(self, trabajo, al_ok):
        """Corre `trabajo` (red) fuera del hilo de GTK; `al_ok(resultado)` y los
        errores vuelven al hilo de GTK con GLib.idle_add."""
        def correr():
            res = []
            err = []
            try:
                res.append(trabajo())
            except Exception as e:
                err.append(error_humano(e))
            def done():
                if err:
                    self.aviso(err[0])
                else:
                    al_ok(res[0] if res else None)
                return False
            GLib.idle_add(done)
        threading.Thread(target=correr, daemon=True).start()

    def _al_deshacer_gcal(self):
        def ok(_r):
            self.aviso(tx.DESHECHO, check=True)
            self._recargar()
        self._gcal_en_hilo(gcal.deshacer, ok)

    def _confirmar_alta_gcal(self, p, entrada):
        dlg = Adw.AlertDialog(
            heading=tx.CAL_CREAR_EVENTO,
            body=cal_parse.como_humano(p) or (p.get("titulo") or ""),
        )
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("ok", tx.CAL_BTN_CREAR)
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_close_response("cancel")
        dlg.set_default_response("ok")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "ok":
                return
            anotar(preguntar=True)

        def anotar(preguntar):
            vistos = []

            def trabajo():
                return gcal.insertar(
                    p.get("titulo") or tx.EVENTO,
                    p.get("inicio"),
                    fin=p.get("fin"),
                    lugar=p.get("lugar") or "",
                    recordar_min=p.get("recordar_min"),
                    todo_el_dia=bool(p.get("todo_el_dia")),
                    si_se_cruza=vistos.extend if preguntar else None,   # extend da None: frena y pregunta
                )

            def ok(ev):
                if ev is None:
                    return self._preguntar_cruce(gcal.frase_cruce(vistos), lambda: anotar(preguntar=False))
                entrada.set_text("")
                self._cal_preview = None
                self.aviso(tx.GCAL_YA_ESTABA.format(titulo=ev.get("titulo")) if ev.get("ya_estaba") else tx.CAL_CREADO,
                           check=True)
                self._recargar()
            self._gcal_en_hilo(trabajo, ok)

        dlg.choose(self, None, done)

    def _preguntar_cruce(self, frase, seguir):
        """El evento nuevo se cruza con otro: se anota solo si la persona lo confirma."""
        dlg = Adw.AlertDialog(heading=tx.CAL_CREAR_EVENTO, body=frase)
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("ok", tx.CAL_BTN_CREAR)
        dlg.set_close_response("cancel")
        dlg.set_default_response("cancel")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r == "ok":
                seguir()

        dlg.choose(self, None, done)

    def _editar_gcal(self, ev):
        dlg = Adw.AlertDialog(heading=tx.CAL_EDITAR_TIT, body=ev.get("titulo") or tx.GRABACIONES_SUB)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        tit = _entry(tx.CAL_TITULO_CAMPO, ev.get("titulo") or tx.GRABACIONES_SUB)
        lug = _entry("lugar", ev.get("lugar") or "")
        box.append(tit)
        box.append(lug)
        dlg.set_extra_child(box)
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("ok", tx.BTN_GUARDAR)
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_close_response("cancel")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "ok":
                return
            titulo_nuevo = (tit.get_text() or "").strip() or ev.get("titulo")
            lugar_nuevo = (lug.get_text() or "").strip()

            def trabajo():
                gcal.patch(
                    ev.get("id"), calendar_id=ev.get("calendar_id"),
                    titulo=titulo_nuevo,
                    lugar=lugar_nuevo,
                )

            def ok(_r):
                self.aviso(tx.CAL_EDITADO, check=True)
                self._recargar()
            self._gcal_en_hilo(trabajo, ok)

        dlg.choose(self, None, done)

    def _mover_gcal(self, ev):
        dlg = Adw.AlertDialog(
            heading=tx.CAL_MOVER_TIT,
            body=tx.MOVER_HINT,
        )
        campo = _entry(tx.NUEVO_INICIO)
        dlg.set_extra_child(campo)
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("ok", tx.CAL_MOVER)
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_close_response("cancel")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "ok":
                return
            bruto = (campo.get_text() or "").strip()
            ini = None
            if "T" in bruto or (len(bruto) >= 10 and bruto[4] == "-"):
                try:
                    ini = datetime.datetime.fromisoformat(bruto)
                except ValueError:
                    ini = None
            if ini is None:
                p = cal_parse.parse_evento(bruto)
                if p.get("inicio") is None:
                    self.aviso(p.get("aviso") or tx.NO_ENTENDI_HORA)
                    return
                ini = p["inicio"]
            def ok(_r):
                self.aviso(tx.CAL_MOVIDO, check=True)
                self._recargar()
            self._gcal_en_hilo(
                lambda: gcal.mover(ev.get("id"), ini, calendar_id=ev.get("calendar_id")),
                ok,
            )

        dlg.choose(self, None, done)

    def _confirmar_borrar_gcal(self, ev):
        self._dialogo_borrar(
            tx.CAL_BORRAR_TIT,
            ev.get("titulo") or "",
            lambda: self._borrar_gcal(ev),
        )

    def _borrar_gcal(self, ev):
        def ok(_r):
            self.aviso(tx.EVENTO_BASURA, check=True)
            self._recargar()
        self._gcal_en_hilo(
            lambda: gcal.borrar(ev.get("id"), calendar_id=ev.get("calendar_id"), confirmar=False),
            ok,
        )

    def _al_ordenar_gcal(self):
        props, aviso, _c = gcal.proponer_orden(con_ia=False)
        self._cal_orden = {"props": props, "sel": {p["id"] for p in props}, "aviso": aviso}
        self._recargar()

    def _tarjeta_ordenar(self):
        data = self._cal_orden or {"props": [], "sel": set()}
        card = _tarjeta()
        card.append(_lab(tx.CAL_PROPUESTAS, "etiqueta"))
        if data.get("aviso"):
            card.append(_lab(data["aviso"], "meta", wrap=True))
        if not data.get("props"):
            card.append(_lab(tx.CAL_NADA_ORDENAR, "vacio", wrap=True))
        else:
            for p in data["props"]:
                fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                fila.set_margin_top(4)
                fila.set_margin_bottom(4)
                chk = Gtk.CheckButton()
                chk.set_active(p["id"] in data["sel"])
                chk.connect(
                    "notify::active",
                    lambda b, _p, i=p["id"]: self._al_sel_orden(i, b.get_active()),
                )
                fila.append(chk)
                fila.append(_lab(hoy.sin_emoji(p.get("texto")), "cuerpo", wrap=True))
                card.append(fila)
        acc = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        acc.append(_boton(tx.CAL_APLICAR, "boton-principal", self._aplicar_orden_gcal))
        acc.append(_boton(tx.BTN_CANCELAR, "boton-vidrio", self._cancelar_orden_gcal))
        acc.append(_boton(tx.CAL_ORDENAR_IA, "boton-vidrio", self._ordenar_ia_gcal))
        card.append(acc)
        return card

    def _al_sel_orden(self, pid, on):
        if self._cal_orden is None:
            return
        if on:
            self._cal_orden["sel"].add(pid)
        else:
            self._cal_orden["sel"].discard(pid)

    def _cancelar_orden_gcal(self):
        self._cal_orden = None
        self._recargar()

    def _aplicar_orden_gcal(self):
        data = self._cal_orden or {}
        try:
            n = gcal.aplicar_orden(data.get("props") or [], list(data.get("sel") or []), argv=["--si"])
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self._cal_orden = None
        self.aviso(tx.CAL_APLIQUE.format(n=len(n)), check=True)
        self._recargar()

    def _ordenar_ia_gcal(self):
        costo = resumen.USD_TURNO
        dlg = Adw.AlertDialog(
            heading=tx.CAL_ORDENAR_IA_TIT,
            body=tx.CAL_ORDENAR_IA_BODY.format(costo=costo),
        )
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("ok", tx.CAL_ORDENAR)
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_close_response("cancel")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "ok":
                return
            def ok(r):
                props, aviso, _c = r
                self._cal_orden = {"props": props, "sel": {p["id"] for p in props}, "aviso": aviso}
                self._recargar()
            self._gcal_en_hilo(lambda: gcal.proponer_orden(con_ia=True), ok)

        dlg.choose(self, None, done)

    def _combo_aviso(self, clave="hora", extra_min=None):
        pares = tareas.etiquetas_aviso_combo(extra_min=extra_min)
        claves = [k for k, _ in pares]
        labels = [lab for _, lab in pares]
        combo = Gtk.DropDown.new_from_strings(labels)
        combo.add_css_class("combo-vidrio")
        combo.add_css_class("combo-aviso")
        combo.set_halign(Gtk.Align.FILL)
        combo.set_valign(Gtk.Align.CENTER)
        combo.set_hexpand(True)
        combo._claves_aviso = claves
        try:
            combo.set_cursor_from_name("pointer")
        except Exception:
            pass
        self._set_combo_aviso(combo, clave)
        return combo

    def _set_combo_aviso(self, combo, clave):
        claves = getattr(combo, "_claves_aviso", None) or []
        if clave not in claves and str(clave).isdigit():
            pares = tareas.etiquetas_aviso_combo(extra_min=int(clave))
            claves = [k for k, _ in pares]
            labels = [lab for _, lab in pares]
            combo._claves_aviso = claves
            try:
                modelo = Gtk.StringList.new(labels)
                combo.set_model(modelo)
            except Exception:
                pass
        try:
            combo.set_selected(claves.index(clave) if clave in claves else 1)
        except (ValueError, Exception):
            combo.set_selected(1)

    def _clave_combo_aviso(self, combo):
        claves = getattr(combo, "_claves_aviso", None) or []
        try:
            i = int(combo.get_selected())
        except (TypeError, ValueError):
            i = 1
        if 0 <= i < len(claves):
            return claves[i]
        return "hora"

    def _pag_tareas(self, embebido=False):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_BLOQUES if embebido else SEPARACION_PAGINA)
        root.set_hexpand(True)
        root.set_size_request(0, -1)
        if not embebido:
            root.add_css_class("pagina")
            root.append(self._cabecera_pagina("tareas", tx.TAREAS_SUB))

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_BLOQUES)
        card.set_hexpand(True)
        card.set_size_request(0, -1)
        hijos_f = []
        # Control segmentado: se distingue de las pestañas Calendario / Tareas de arriba
        chips = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        chips.add_css_class("segmento")
        chips.set_homogeneous(True)
        chips.set_halign(Gtk.Align.START)
        chips.set_valign(Gtk.Align.CENTER)
        self._tareas_chips = []
        # Solo Hoy / Próximas / Hechas (voice-first; sin proyectos chips de alta)
        filtros = [
            ("hoy", tx.FILTRO_HOY),
            ("proximas", tx.FILTRO_PROXIMAS),
            ("hechas", tx.FILTRO_HECHAS),
        ]
        for clave, lab in filtros:
            b = Gtk.Button(label=lab)
            b.add_css_class("chip")
            if clave == (self._tareas_filtro or "hoy"):
                b.add_css_class("activo")
            try:
                b.set_cursor_from_name("pointer")
            except Exception:
                pass
            b.connect("clicked", lambda *_a, c=clave: self._al_filtro_tareas(c))
            _marcar_accion(b, lambda c=clave: self._al_filtro_tareas(c))
            chips.append(b)
            self._tareas_chips.append((clave, b))
        hijos_f.append(chips)

        busca = Gtk.SearchEntry()
        busca.set_placeholder_text(tx.TAREAS_BUSCAR)
        busca.set_text(self._tareas_q or "")
        busca.connect("search-changed", lambda e: setattr(self, "_tareas_q", e.get_text() or ""))
        busca.connect("activate", lambda *_: self._recargar())
        self._tareas_busca = busca
        busca.set_halign(Gtk.Align.FILL)
        busca.set_valign(Gtk.Align.CENTER)
        busca.set_hexpand(True)
        busca.set_size_request(px(140), -1)
        hijos_f.append(busca)
        if not self._tareas_modo_sel:
            hijos_f.append(_boton(tx.TAREAS_SELECCIONAR, "boton-vidrio", self._entrar_seleccion))
        # La fila acomoda: en ventana angosta el buscador baja de renglón.
        fila_f = _flujo(hijos_f, 3, sep=12, homogeneo=False)
        for h in hijos_f:
            h.set_valign(Gtk.Align.CENTER)
        chips.set_halign(Gtk.Align.START)
        root.append(fila_f)

        self._llenar_lista_tareas(card)
        if self._tareas_modo_sel:
            root.append(self._barra_seleccion())
        root.append(card)
        if embebido:
            pie = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            pie.add_css_class("chip-sync")
            pie.set_halign(Gtk.Align.START)
            tecla = Gtk.Label(label=tecla_lexa.etiqueta())
            tecla.add_css_class("tecla-f12")
            pie.append(tecla)
            pista_voz = _lab(tx.PISTA_TAREAS_VOZ, "meta", wrap=True)
            pista_voz.set_hexpand(True)
            pie.append(pista_voz)
            root.append(pie)
            if not getattr(self, "_tareas_animada", False) and self._debe_animar():
                self._tareas_animada = True
                self._entrada_bloques(card)
        # Sin panel Detalle ni campo Nueva / chips de alta
        return root if embebido else self._scroll(root)

    def _subir_a_calendario(self, uid):
        """Crea el evento fuera del hilo de la interfaz (puede tardar si Google tarda)."""
        def trabajo():
            try:
                ok, msg = tareas.subir_a_calendario(uid)
            except Exception as err:
                ok, msg = False, error_humano(err)

            def avisar():
                self.aviso(msg, check=ok)
                if ok:
                    self._recargar()
                return False
            GLib.idle_add(avisar)
        threading.Thread(target=trabajo, daemon=True).start()

    def _sacar_de_calendario(self, uid):
        """Borra el evento vinculado; la tarea queda."""
        def trabajo():
            try:
                _o, tid = tareas.partir_uid(uid)
                ok, msg = tareas.borrar_evento_de_tarea(tid)
            except Exception as err:
                ok, msg = False, error_humano(err)

            def avisar():
                self.aviso(msg or (tx.BTN_OK if ok else tx.NO_PUDE), check=ok)
                self._recargar()
                return False
            GLib.idle_add(avisar)
        threading.Thread(target=trabajo, daemon=True).start()

    def _llenar_lista_tareas(self, card):
        q = self._tareas_q or None
        filtro = self._tareas_filtro or "hoy"
        uids = []
        bloques = []
        if filtro == "hoy":
            v = tareas.vista_hoy(q=q)
            if v["vencidas"]:
                bloques.append((tx.TAREAS_VENCIDAS, v["vencidas"], True))
            if v["hoy"]:
                bloques.append((tx.FILTRO_HOY, v["hoy"], False))
            if v["sin_fecha"]:
                bloques.append((tx.TAREAS_SIN_FECHA, v["sin_fecha"], False))
        elif filtro == "proximas":
            for g in tareas.vista_proximas(q=q):
                bloques.append((g["titulo"], g["items"], False))
        elif filtro == "proyectos":
            if self._tareas_proyecto_id:
                card.append(_boton(tx.TAREAS_VOLVER, "boton-vidrio",
                                   lambda: self._al_proyecto_ver(None)))
                items = tareas.listar(
                    filtro="pendientes", proyecto_id=int(self._tareas_proyecto_id), q=q,
                )
                bloques.append(("", items, False))
            else:
                pros = tareas.listar_proyectos()
                if not pros:
                    card.append(_lab(tx.TAREAS_VACIO_PROY, "vacio", wrap=True))
                    self._tareas_uids = []
                    return
                for p in pros:
                    fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                    fila.set_margin_top(6)
                    fila.set_margin_bottom(6)
                    fila.append(self._punto_proyecto(p.get("color")))
                    col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                    col.set_hexpand(True)
                    col.append(_lab("#" + (p.get("nombre") or ""), "cuerpo"))
                    col.append(_lab(str(p.get("n") or 0), "meta"))
                    fila.append(col)
                    click = Gtk.GestureClick()
                    click.connect(
                        "released",
                        lambda *_a, i=p.get("id"): self._al_proyecto_ver(i),
                    )
                    fila.add_controller(click)
                    card.append(fila)
                self._tareas_uids = []
                return
        else:
            items = tareas.listar(filtro=filtro, q=q)
            bloques.append(("", items, False))

        hay = any(bl[1] for bl in bloques)
        if not hay:
            card.append(_lab(tx.TAREAS_VACIO, "vacio", wrap=True))
            self._tareas_uids = []
            return
        uids_all = [it.get("uid") for _t, items, _v in bloques for it in items]
        self._tareas_elegidas &= set(uids_all)
        self._tareas_marcas = {}
        if os.environ.get("FLOW_LEXA_TAREAS_DETALLE") == "1" and uids_all and not self._tareas_sel:
            self._tareas_sel = uids_all[0]
        for titulo, items, venc_grupo in bloques:
            if not items:
                continue
            bloque = self._bloque_lexa(f"{titulo} · {len(items)}", alto=0) if titulo else _tarjeta()
            self._poner_filas(bloque, [
                self._fila_item_tarea(it, vencida=venc_grupo or tareas.es_vencida(it)) for it in items])
            uids += [it.get("uid") for it in items]
            card.append(bloque)
        self._tareas_uids = uids

    def _punto_proyecto(self, color):
        punto = Gtk.Box()
        punto.add_css_class("punto-proyecto")
        try:
            punto.set_size_request(10, 10)
            punto.set_valign(Gtk.Align.CENTER)
        except Exception:
            pass
        col = str(color or "#5B8DEF").strip()
        if not col.startswith("#") or len(col) not in (4, 7):
            col = "#5B8DEF"
        try:
            prov = Gtk.CssProvider()
            prov.load_from_string(
                f"box.punto-proyecto {{ background: {col}; }}"
            )
            punto.get_style_context().add_provider(
                prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 5
            )
        except Exception:
            pass
        return punto

    def _fila_item_tarea(self, it, vencida=False):
        uid = it.get("uid")
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        fila.add_css_class("fila-tarea")
        if vencida:
            fila.add_css_class("vencida")
        if uid and uid == self._tareas_sel:
            fila.add_css_class("sel")
        fila.set_valign(Gtk.Align.START)
        if self._tareas_modo_sel:
            fila.append(self._marca_seleccion(uid, fila))
        else:
            fila.append(self._check_tarea(bool(it.get("hecha")), uid))
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        col.set_hexpand(True)
        col.set_valign(Gtk.Align.CENTER)
        col.set_size_request(0, -1)
        cuerpo = _lab(hoy.sin_emoji(it.get("texto")), "cuerpo", wrap=True)
        cuerpo.add_css_class("titulo-tarea")
        if it.get("hecha"):
            cuerpo.add_css_class("hecho")
        col.append(cuerpo)
        meta = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        et = tareas.etiqueta_vencimiento(it.get("vencimiento"))
        if et:
            lab_et = _lab(et, "vencida" if vencida else "meta")
            if not vencida:
                lab_et.add_css_class("chip-fecha")
            meta.append(lab_et)
        if it.get("proyecto"):
            meta.append(_lab_corta("#" + it["proyecto"], "meta", 24))
        if it.get("rrule") or it.get("rrule_texto"):
            img = Gtk.Image.new_from_icon_name("view-refresh-symbolic")
            img.set_pixel_size(12)
            meta.append(img)
            if it.get("rrule_texto"):
                meta.append(_lab_corta(it["rrule_texto"], "meta", 24))
        rec_en = it.get("recordar_en") or ""
        if rec_en and not it.get("hecha"):
            img = Gtk.Image.new_from_icon_name("alarm-symbolic")
            img.add_css_class("aviso-campana")
            try:
                img.set_pixel_size(14)
            except Exception:
                pass
            img.set_tooltip_text(tareas.etiqueta_aviso(
                rec_en, it.get("recordar_min"), it.get("vencimiento"),
            ))
            meta.append(img)
            hh = tareas.hora_corta(rec_en)
            if hh:
                meta.append(_lab(hh, "aviso-hora"))
        if it.get("responsable"):
            meta.append(self._badge_responsable(it["responsable"]))
        if it.get("llamada"):
            meta.append(_lab(it["llamada"], "meta", wrap=True, lineas=1))
        prio = it.get("prioridad") or "p2"
        if prio == "p1" and not it.get("hecha"):
            meta.append(_lab(tx.PRIO_NOMBRE["p1"], "prio-p1"))
        elif prio == "p3":
            meta.append(_lab(tx.PRIO_NOMBRE["p3"], "prio-p3"))
        col.append(meta)
        fila.append(col)
        if not self._tareas_modo_sel:
            mb = Gtk.MenuButton(icon_name="view-more-horizontal-symbolic")
            mb.set_always_show_arrow(False)
            mb.set_valign(Gtk.Align.CENTER)
            mb.add_css_class("boton-ghost")
            mb.add_css_class("menu-mas")
            mb.set_tooltip_text(tx.CON_CAL_MAS)
            _marcar_accion(mb)
            pop = Gtk.Popover()
            menu = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            menu.append(_boton(
                tx.TAREAS_EDITAR, "boton-vidrio",
                lambda i=it, p=pop: (p.popdown(), self._dialogo_editar_tarea(i)),
            ))
            menu.append(_boton(
                tx.TAREAS_BORRAR, "boton-vidrio boton-peligro",
                lambda u=uid, p=pop: (p.popdown(), self._al_borrar_tarea(u)),
            ))
            pop.set_child(menu)
            mb.set_popover(pop)
            fila.append(mb)
        return fila

    def _marca_seleccion(self, uid, fila):
        btn = Gtk.Button()
        btn.add_css_class("check-boton")
        btn.set_valign(Gtk.Align.CENTER)
        ok = Gtk.Image.new_from_icon_name("object-select-symbolic")
        ok.set_pixel_size(px(11))
        ok.add_css_class("check-ok")
        ok.set_halign(Gtk.Align.CENTER)
        ok.set_valign(Gtk.Align.CENTER)
        btn.set_child(ok)
        btn.connect("clicked", lambda *_a, u=uid: self._alternar_eleccion(u))
        _marcar_accion(btn, lambda u=uid: self._alternar_eleccion(u))
        click = Gtk.GestureClick()
        click.connect("released", lambda *_a, u=uid: self._alternar_eleccion(u))
        fila.add_controller(click)
        try:
            fila.set_cursor_from_name("pointer")
        except Exception:
            pass
        self._tareas_marcas[uid] = (btn, ok)
        self._pintar_marca(uid)
        return btn

    def _pintar_marca(self, uid):
        par = self._tareas_marcas.get(uid)
        if not par:
            return
        elegida = uid in self._tareas_elegidas
        if elegida:
            par[0].add_css_class("hecho")
        else:
            par[0].remove_css_class("hecho")
        par[1].set_visible(elegida)

    def _barra_seleccion(self):
        barra = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        barra.set_hexpand(True)
        self._sel_todo = _boton(tx.TAREAS_SEL_TODO, "boton-vidrio", self._alternar_todas)
        barra.append(self._sel_todo)
        self._sel_cuenta = _lab("", "meta")
        self._sel_cuenta.set_hexpand(True)
        self._sel_cuenta.set_halign(Gtk.Align.START)
        self._sel_cuenta.set_valign(Gtk.Align.CENTER)
        barra.append(self._sel_cuenta)
        self._sel_borrar = _boton(tx.TAREAS_BORRAR, "boton-vidrio boton-peligro", self._borrar_elegidas)
        barra.append(self._sel_borrar)
        barra.append(_boton(tx.TAREAS_SEL_CANCELAR, "boton-vidrio", self._salir_seleccion))
        self._pintar_barra_seleccion()
        return barra

    def _pintar_barra_seleccion(self):
        if getattr(self, "_sel_cuenta", None) is None:
            return
        n = len(self._tareas_elegidas)
        total = len(self._tareas_marcas)
        self._sel_cuenta.set_text(tx.N_DE_TOPE.format(n=n, tope=total))
        self._sel_borrar.set_sensitive(n > 0)
        self._sel_todo.set_label(
            tx.TAREAS_SEL_NINGUNA if total and n == total else tx.TAREAS_SEL_TODO
        )

    def _entrar_seleccion(self):
        self._tareas_modo_sel = True
        self._tareas_elegidas = set()
        self._recargar()

    def _salir_seleccion(self):
        self._tareas_modo_sel = False
        self._tareas_elegidas = set()
        self._recargar()

    def _alternar_eleccion(self, uid):
        if uid in self._tareas_elegidas:
            self._tareas_elegidas.discard(uid)
        else:
            self._tareas_elegidas.add(uid)
        self._pintar_marca(uid)
        self._pintar_barra_seleccion()

    def _alternar_todas(self):
        todas = set(self._tareas_marcas)
        self._tareas_elegidas = set() if self._tareas_elegidas == todas else todas
        for uid in todas:
            self._pintar_marca(uid)
        self._pintar_barra_seleccion()

    def _borrar_elegidas(self):
        uids = list(self._tareas_elegidas)
        if not uids:
            return
        self._sel_borrar.set_sensitive(False)

        def trabajo():
            pids = []
            for uid in uids:
                try:
                    pid = tareas.borrar(uid)
                except Exception:
                    pid = None
                if pid:
                    pids.append(int(pid))
            GLib.idle_add(fin, pids)

        def fin(pids):
            self._tareas_modo_sel = False
            self._tareas_elegidas = set()
            if pids:
                self._undo_ids.append(pids)
                self._mostrar_deshacer()
            if len(pids) < len(uids):
                self.aviso(tx.NO_PUDE_BORRAR_TODAS)
            self._recargar()
            return False

        threading.Thread(target=trabajo, daemon=True).start()

    def _dialogo_editar_tarea(self, it):
        uid = it.get("uid")
        propia = it.get("origen") == "propia"
        dlg = Adw.AlertDialog(heading=tx.TAREAS_EDITAR_TIT)
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        tit = _entry(tx.TAREAS_EDITAR_TEXTO, it.get("texto") or "")
        tit.set_activates_default(True)
        caja.append(tit)
        fecha_e = hora_e = None
        if propia:
            fecha_txt, hora_txt = tareas.fecha_para_mostrar(it.get("vencimiento"))
            fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            fecha_e = _entry(tx.TAREAS_EDITAR_FECHA, fecha_txt)
            hora_e = _entry(tx.TAREAS_EDITAR_HORA, hora_txt)
            fecha_e.set_activates_default(True)
            hora_e.set_activates_default(True)
            fila.append(fecha_e)
            fila.append(hora_e)
            caja.append(fila)
        dlg.set_extra_child(caja)
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("ok", tx.BTN_GUARDAR)
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_close_response("cancel")
        dlg.set_default_response("ok")

        def done(d, res):
            try:
                if d.choose_finish(res) != "ok":
                    return
            except Exception:
                return
            texto = " ".join(tit.get_text().split())
            if not texto:
                self.aviso(tx.TAREAS_EDITAR_VACIA)
                return
            campos = {"texto": texto}
            if propia:
                venc = tareas.fecha_de_usuario(fecha_e.get_text(), hora_e.get_text())
                if venc is None:
                    self.aviso(tx.TAREAS_EDITAR_MAL_FECHA)
                    return
                campos["vencimiento"] = venc

            def trabajo():
                try:
                    ok = tareas.actualizar(uid, **campos)
                except Exception:
                    ok = False
                GLib.idle_add(fin, ok)

            def fin(ok):
                self.aviso(tx.TAREAS_EDITADA if ok else tx.NO_PUDE, check=ok)
                self._recargar()
                return False

            threading.Thread(target=trabajo, daemon=True).start()

        dlg.choose(self, None, done)

    def _panel_detalle_tarea(self):
        uid = self._tareas_sel
        card = _tarjeta()
        card.add_css_class("panel-detalle")
        card.append(_lab(tx.TAREAS_DETALLE, "etiqueta"))
        if not uid or not str(uid).startswith("t:"):
            card.append(_lab(tx.TAREAS_SIN_SEL, "vacio", wrap=True))
            return card
        _o, tid = tareas.partir_uid(uid)
        d = tareas.obtener(tid) if tid is not None else None
        if d is None:
            card.append(_lab(tx.TAREAS_SIN_SEL, "vacio", wrap=True))
            return card
        tit = _entry(tx.TAREAS_NUEVA, d.get("texto") or "")
        self._tareas_tit_e = tit
        tit.connect("activate", lambda *_: self._guardar_detalle_tarea(uid, tit=tit.get_text()))
        card.append(tit)
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        fecha_e = _entry(tx.TAREAS_FECHA, str(d.get("vencimiento") or "")[:10])
        hora_s = ""
        venc = d.get("vencimiento") or ""
        if "T" in venc or (len(venc) > 10 and ":" in venc):
            try:
                dt = datetime.datetime.fromisoformat(venc.replace(" ", "T"))
                hora_s = dt.strftime("%H:%M")
            except ValueError:
                hora_s = ""
        hora_e = _entry(tx.TAREAS_HORA, hora_s)
        quien_e = _entry(tx.TAREAS_RESPONSABLE, d.get("responsable") or "")
        proy_e = _entry(tx.TAREAS_PROYECTO, d.get("proyecto") or "")
        prio = {"v": d.get("prioridad") if d.get("prioridad") in tx.PRIO_NOMBRE else "p2"}
        prio_e = self._segmento(tuple(tx.PRIO_NOMBRE.items()), prio["v"], lambda v: prio.update(v=v))
        prio_e.set_tooltip_text(tx.TAREAS_PRIORIDAD)
        prio_e.set_valign(Gtk.Align.CENTER)
        fila.append(fecha_e)
        fila.append(hora_e)
        card.append(fila)
        fila2 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        fila2.append(quien_e)
        fila2.append(prio_e)
        card.append(fila2)
        card.append(proy_e)
        recu_e = _entry(tx.TAREAS_REPETIR, d.get("rrule_texto") or "")
        recu_e.set_tooltip_text(tx.REPETIR_EJEMPLOS)
        card.append(recu_e)
        fila_av = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        lab_av = _lab(tx.TAREAS_RECORDAR, "etiqueta")
        lab_av.set_valign(Gtk.Align.CENTER)
        fila_av.append(lab_av)
        extra = tareas.minutos_antes(
            d.get("vencimiento") or "", d.get("recordar_en") or "", d.get("recordar_min"),
        )
        combo_av = self._combo_aviso(
            tareas.clave_aviso(
                d.get("recordar_en") or "", d.get("recordar_min"), d.get("vencimiento") or "",
            ),
            extra_min=extra if extra not in (None, 0, 5, 10, 15, 30, 60) else None,
        )
        fila_av.append(combo_av)
        card.append(fila_av)
        notas_e = _entry(tx.TAREAS_NOTAS, (d.get("notas") or "").replace("\n", " "))
        self._tareas_notas = notas_e
        card.append(notas_e)

        # Interruptor «En el calendario» si la tarea tiene fecha
        tiene_fecha = bool(str(d.get("vencimiento") or "").strip())
        if tiene_fecha:
            en_cal = bool(str(d.get("calendar_event_id") or "").strip())

            def al_cal(sw, *_a):
                activo = bool(sw.get_active())
                if activo and not en_cal:
                    self._subir_a_calendario(uid)
                elif (not activo) and en_cal:
                    self._sacar_de_calendario(uid)

            fila_cal, _sw_cal = self._fila_sw(
                tx.TAREAS_EN_CAL, tx.TAREAS_EN_CAL_DET, en_cal, al_cal,
            )
            card.append(fila_cal)

        def guardar(*_a):
            self._guardar_detalle_tarea(
                uid, tit=tit.get_text(), fecha=fecha_e.get_text(),
                hora=hora_e.get_text(), proyecto=proy_e.get_text(),
                prioridad=prio["v"], rrule_texto=recu_e.get_text(),
                recordar=self._clave_combo_aviso(combo_av), notas=notas_e.get_text(),
                responsable=quien_e.get_text(),
            )

        for e in (fecha_e, hora_e, quien_e, proy_e, recu_e, notas_e):
            e.connect("activate", guardar)
        accg = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        accg.append(_boton(tx.BTN_GUARDAR, "boton-principal", guardar))
        card.append(accg)
        if d.get("rrule"):
            acc = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            acc.append(_boton(tx.TAREAS_COMPLETAR_ESTA, "boton-vidrio",
                              lambda: (tareas.marcar(uid, True, serie="esta"), self._recargar())))
            acc.append(_boton(tx.TAREAS_DETENER_SERIE, "boton-vidrio",
                              lambda: (tareas.marcar(uid, True, serie="detener"), self._recargar())))
            card.append(acc)
        return card

    def _al_filtro_tareas(self, clave):
        self._tareas_filtro = clave or "hoy"
        self._tareas_elegidas = set()
        self._tareas_proyecto_id = None
        self._recargar()

    def _al_proyecto_ver(self, pid):
        self._tareas_filtro = "proyectos"
        self._tareas_proyecto_id = pid
        self._recargar()

    def _al_sel_tarea(self, uid):
        self._tareas_sel = uid
        self._recargar()

    def _al_borrar_tarea(self, uid):
        pid = tareas.borrar(uid)
        if uid == self._tareas_sel:
            self._tareas_sel = None
        self._tras_borrar(pid)

    def _guardar_detalle_tarea(self, uid, tit=None, fecha=None, hora=None,
                               proyecto=None, prioridad=None, rrule_texto=None,
                               recordar=None, notas=None, responsable=None):
        venc = None
        if fecha is not None:
            f = (fecha or "").strip()
            h = (hora or "").strip()
            if f:
                venc = f[:10]
                if h:
                    venc = f"{venc}T{h.replace('.', ':')}:00"
            else:
                venc = ""
        rrule = None
        rrt = None
        if rrule_texto is not None:
            from flow_lexa import recurrencia
            rrule, rrt, _ = recurrencia.extraer(rrule_texto)
            if not rrule:
                rrt = (rrule_texto or "").strip()
        rec_en = None
        rec_min = None
        if recordar is not None:
            clave = str(recordar or "").strip()
            venc_ref = venc
            if venc_ref is None:
                _o, tid = tareas.partir_uid(uid)
                d0 = tareas.obtener(tid) if tid is not None else None
                venc_ref = (d0 or {}).get("vencimiento") or ""
            if clave in ("", "sin"):
                rec_en = ""
                rec_min = ""
            elif clave in ("hora", "a la hora"):
                rec_min = 0
                rec_en = venc_ref if tareas.tiene_hora(venc_ref) else ""
            elif clave.isdigit():
                rec_min = int(clave)
                rec_en = (
                    tareas._recordar_desde_venc(venc_ref, rec_min)
                    if tareas.tiene_hora(venc_ref) else ""
                ) or ""
            else:
                rec_en = clave.replace(" ", "T")
                rec_min = None
        try:
            tareas.actualizar(
                uid, texto=tit, vencimiento=venc, prioridad=prioridad,
                responsable=responsable, proyecto=proyecto, rrule=rrule, rrule_texto=rrt,
                recordar_en=rec_en if recordar is not None else None,
                recordar_min=rec_min if recordar is not None else None,
                notas=notas,
            )
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.BTN_GUARDAR, check=True)
        self._recargar()

    def _al_atajo_tareas(self, accion):
        if accion == "nueva":
            e = self._tareas_alta
            if e is not None:
                e.grab_focus()
            return True
        if accion == "buscar":
            e = self._tareas_busca
            if e is not None:
                e.grab_focus()
            return True
        if accion == "ayuda":
            self._mostrar_ayuda_tareas()
            return True
        uids = list(self._tareas_uids or [])
        if accion == "abajo":
            if not uids:
                return True
            if self._tareas_sel in uids:
                i = min(len(uids) - 1, uids.index(self._tareas_sel) + 1)
            else:
                i = 0
            self._tareas_sel = uids[i]
            self._recargar()
            return True
        if accion == "arriba":
            if not uids:
                return True
            if self._tareas_sel in uids:
                i = max(0, uids.index(self._tareas_sel) - 1)
            else:
                i = 0
            self._tareas_sel = uids[i]
            self._recargar()
            return True
        if accion == "completar":
            if self._tareas_sel:
                self._toggle_tarea(self._tareas_sel, True)
            return True
        if accion == "editar":
            e = getattr(self, "_tareas_tit_e", None)
            if e is not None:
                e.grab_focus()
            elif self._tareas_sel:
                self._recargar()
            return True
        if accion == "papelera":
            if self._tareas_sel:
                self._al_borrar_tarea(self._tareas_sel)
            return True
        return False

    def _mostrar_ayuda_tareas(self):
        lineas = [f"{k}  {d}" for k, d in atajos.ayuda()]
        dlg = Adw.AlertDialog(
            heading=tx.ATAJOS_TAREAS_TIT,
            body=tx.ATAJOS_TAREAS_SUB + "\n\n" + "\n".join(lineas),
        )
        dlg.add_response("ok", tx.BTN_OK)
        dlg.set_default_response("ok")
        dlg.choose(self, None, lambda *_a: None)

    def _al_rec_listo(self, rid):
        recordatorios.completar(rid)
        self.aviso(tx.REC_LISTO, check=True)
        self._recargar()

    def _al_rec_posponer(self, rid):
        recordatorios.posponer(rid)
        self.aviso(tx.REC_EN_10)
        self._recargar()

    def _pag_historial(self, embebido=False):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_BLOQUES)
        if not embebido:
            root.add_css_class("pagina")
            root.append(self._cabecera_pagina("historial", tx.HIST_SUB))

        cab = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        busca = Gtk.SearchEntry()
        busca.set_placeholder_text(tx.HIST_BUSCAR)
        busca.set_text(self._hist_q)
        busca.set_hexpand(True)
        busca.connect("search-changed", self._al_buscar)
        busca.connect("activate", lambda *_: self._flush_hist())
        self._hist_busca = busca
        cab.append(busca)
        mb = Gtk.MenuButton(icon_name="view-more-horizontal-symbolic")
        mb.set_always_show_arrow(False)
        mb.add_css_class("boton-ghost")
        mb.add_css_class("menu-mas")
        mb.set_tooltip_text(tx.CON_CAL_MAS)
        _marcar_accion(mb)
        pop = Gtk.Popover()
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        col.append(_boton(tx.HIST_RESUMIR, "boton-vidrio",
                          lambda p=pop: (p.popdown(), self._abrir_resumir(origen="sel"))))
        col.append(_boton(tx.HIST_HOY, "boton-vidrio",
                          lambda p=pop: (p.popdown(), self._abrir_resumir(origen="hoy"))))
        col.append(_boton(tx.HIST_PEGAR, "boton-vidrio",
                          lambda p=pop: (p.popdown(), self._abrir_resumir(origen="pegar"))))
        sub = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        for lab, fmt in (("PDF", "pdf"), (tx.FMT_DOCX, "docx"), ("Markdown", "md"),
                         (tx.FMT_TXT, "txt")):
            sub.append(_boton(
                lab, "boton-vidrio",
                lambda f=fmt, p=pop: (p.popdown(), self._exportar_hist(f)),
            ))
        exp = Gtk.Expander(label=tx.NOTAS_MENU_GUARDAR)
        exp.add_css_class("mas-opciones")
        exp.set_child(sub)
        col.append(exp)
        pop.set_child(col)
        mb.set_popover(pop)
        cab.append(mb)
        root.append(cab)

        self._hist_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_BLOQUES)
        self._hist_card.set_hexpand(True)
        self._hist_card.set_size_request(0, -1)
        self._llenar_hist()
        root.append(self._hist_card)
        return root if embebido else self._scroll(root)
    def _llenar_hist(self):
        card = self._hist_card
        hijo = card.get_first_child()
        while hijo is not None:
            nxt = hijo.get_next_sibling()
            card.remove(hijo)
            hijo = nxt
        entradas = historial.buscar(self._hist_q)
        if not entradas:
            if self._hist_q:
                msg = tx.HIST_VACIO_Q
            else:
                msg = tx.HIST_VACIO.format(dictar=arranque.teclas_dictado()[0])
            card.append(_lab(msg, "vacio", wrap=True))
            return
        primera = not self._ids_hist_vistos
        # Tope: cientos de filas trababan la página al llegar y al moverse con el teclado.
        limite = getattr(self, "_hist_limite", HIST_FILAS)
        dias = []       # un bloque por día
        for e in entradas[:limite]:
            fila = self._fila_hist(e)
            hid = e.get("_i")
            if (not primera) and hid not in self._ids_hist_vistos:
                fila.add_css_class("item-entra")
            if hid is not None:
                self._ids_hist_vistos.add(hid)
            dia = grupo_dia(e.get("fecha"))
            if not dias or dias[-1][0] != dia:
                dias.append((dia, []))
            dias[-1][1].append(fila)
        for dia, filas in dias:
            bloque = self._bloque_lexa(dia, alto=0)
            self._poner_filas(bloque, filas)
            card.append(bloque)
        if len(entradas) > limite:
            def mas():
                self._hist_limite = limite + HIST_FILAS
                self._llenar_hist()
            card.append(_boton(tx.VER_MAS_N.format(n=len(entradas) - limite), "boton-vidrio", mas))

    def _al_buscar(self, entry):
        self._hist_q = entry.get_text() or ""
        self._hist_limite = HIST_FILAS
        if self._hist_tid:
            GLib.source_remove(self._hist_tid)
        self._hist_tid = GLib.timeout_add(BUSCA_MS, self._flush_hist)

    def _flush_hist(self):
        self._hist_tid = 0
        self._llenar_hist()
        return False

    def _fila_hist(self, e):
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        fila.add_css_class("fila-hover-acc")
        fila.add_css_class("fila-hist")
        fila.set_hexpand(True)
        fila.set_halign(Gtk.Align.FILL)
        fila.set_size_request(0, -1)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        col.set_hexpand(True)
        col.set_size_request(0, -1)
        col.append(_lab(e.get("texto") or "", "cuerpo", wrap=True, lineas=4))
        meta = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        meta.append(_lab_corta(" · ".join(x for x in (e.get("app"), formatear_hora(e.get("fecha"))) if x), "meta", 60))
        col.append(meta)
        fila.append(col)
        texto = e.get("texto") or ""
        idx = e.get("_i")
        # Copiar como ícono (hover)
        try:
            cop = Gtk.Button.new_from_icon_name("edit-copy-symbolic")
        except Exception:
            cop = Gtk.Button(label="⎘")
        cop.add_css_class("boton-icono")
        cop.set_tooltip_text(tx.HIST_COPIAR)
        cop.connect("clicked", lambda *_a, t=texto: self._copiar(t))
        _marcar_accion(cop, lambda t=texto: self._copiar(t))
        fila.append(cop)
        mb = Gtk.MenuButton(icon_name="view-more-horizontal-symbolic")
        mb.set_always_show_arrow(False)
        mb.add_css_class("boton-ghost")
        mb.add_css_class("menu-mas")
        mb.set_tooltip_text(tx.CON_CAL_MAS)
        _marcar_accion(mb)
        pop = Gtk.Popover()
        menu = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        menu.append(_boton(
            tx.HIST_RESUMIR, "boton-vidrio",
            lambda t=texto, p=pop: (p.popdown(), self._abrir_resumir(origen="pegar", pegado=t)),
        ))
        menu.append(_boton(
            tx.HIST_BORRAR, "boton-vidrio boton-peligro",
            lambda i=idx, t=texto, p=pop: (p.popdown(), self._confirmar_borrar(i, t)),
        ))
        pop.set_child(menu)
        mb.set_popover(pop)
        fila.append(mb)
        return fila
    def _exportar_hist(self, fmt):
        if self._hist_sel:
            entradas = [e for e in historial.leer() if e.get("_i") in self._hist_sel]
            titulo = tx.DICTADOS_SEL
        else:
            dia = paths.hoy().isoformat()
            entradas = [
                e for e in historial.leer()
                if str(e.get("fecha") or "").startswith(dia)
            ]
            titulo = tx.DICTADOS_HOY
        r = exportar.exportar_dictados(entradas, formato=fmt, titulo=titulo)
        self._aviso_export(r)

    def _al_sel_hist(self, idx, on):
        if idx is None:
            return
        if on:
            self._hist_sel.add(idx)
        else:
            self._hist_sel.discard(idx)

    def _copiar(self, texto):
        if clipboard.copiar(texto):
            self.aviso(tx.COPIADO, check=True)
        else:
            self.aviso(tx.NO_PUDE_COPIAR_WL)

    def _confirmar_borrar(self, idx, texto):
        dlg = Adw.AlertDialog(
            heading=tx.BORRAR_DICTADO_TIT,
            body=truncar(texto, 180),
        )
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("borrar", tx.BTN_BORRAR)
        dlg.set_response_appearance("borrar", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_close_response("cancel")
        dlg.set_default_response("cancel")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "borrar":
                return
            entrada = None
            for e in historial.leer():
                if e.get("_i") == idx:
                    entrada = e
                    break
            if entrada is None:
                entrada = {"_i": idx, "texto": texto}
            self._tras_borrar(papelera.tirar_historial(entrada))

        dlg.choose(self, None, done)

    def _pag_diccionario(self, embebido=False):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_BLOQUES)
        if not embebido:
            root.add_css_class("pagina")
            root.append(self._cabecera_pagina("diccionario", tx.DICC_SUB))

        form = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        mal = _entry(tx.DICC_MAL)
        bien = _entry(tx.DICC_BIEN)
        mal.connect("activate", lambda *_: bien.grab_focus())
        bien.connect("activate", lambda *_: self._agregar_override(mal.get_text(), bien.get_text()))
        form.append(mal)
        form.append(bien)
        form.append(_boton(tx.AGREGAR, "boton-principal",
                           lambda: self._agregar_override(mal.get_text(), bien.get_text())))
        if embebido:
            alta = _tarjeta()
            alta.append(_lab(tx.DICCIONARIO, "titulo-seccion"))
            alta.append(_lab(tx.DICC_SUB, "meta", wrap=True))
            alta.append(form)
            root.append(alta)
        else:
            root.append(form)

        pares = diccionario.leer()
        card = _tarjeta()
        if not pares:
            card.append(_lab(
                tx.DICC_VACIO,
                "vacio", wrap=True,
            ))
        else:
            for i, (a, b) in enumerate(pares):
                if i:
                    card.append(_sep())
                fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                fila.set_margin_top(6)
                fila.set_margin_bottom(6)
                col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                col.set_hexpand(True)
                col.set_size_request(0, -1)
                col.append(_lab(a, "cuerpo", wrap=True))
                col.append(_lab("→  " + b, "meta", wrap=True))
                fila.append(col)
                fila.append(_boton(tx.BTN_BORRAR, "boton-vidrio boton-peligro",
                                   lambda x=a: self._confirmar_borrar_override(x)))
                card.append(fila)
        root.append(card)
        return root if embebido else self._scroll(root)

    def _agregar_override(self, mal, bien):
        mal, bien = (mal or "").strip(), (bien or "").strip()
        if not mal or not bien:
            self.aviso(tx.COMPLETA_DOS)
            return
        pares = [(a, b) for a, b in diccionario.leer() if a != mal]
        pares.append((mal, bien))
        try:
            diccionario.guardar(pares)
        except (OSError, ValueError, FileNotFoundError) as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.GUARDADO_BACKUP, check=True)
        self._recargar()

    def _confirmar_borrar_override(self, mal):
        self._dialogo_borrar(
            tx.SACAR_CORRECCION,
            mal,
            lambda: self._borrar_override(mal),
        )

    def _borrar_override(self, mal):
        try:
            pid = papelera.tirar_diccionario(mal)
        except (OSError, ValueError, FileNotFoundError) as err:
            self.aviso(error_humano(err))
            return
        self._tras_borrar(pid)

    def _fila_export_dictado(self, texto_estado):
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        fila.set_valign(Gtk.Align.CENTER)
        lab = _lab(texto_estado, "meta", wrap=True)
        lab.set_hexpand(True)
        fila.append(lab)
        fila.append(_boton(tx.BTN_PROBAR, "boton-vidrio", self._abrir_probar_dictado))
        return fila

    def _abrir_probar_dictado(self):
        from flow_lexa.export_dictado import simular_frase, ventana_activa
        dlg = Adw.AlertDialog(heading=tx.PROBAR_TIT, body=tx.PROBAR_DET)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        campo = _entry(tx.PROBAR_CAMPO)
        out = _lab("", "cuerpo", wrap=True)
        estilo_l = _lab("", "meta", wrap=True)

        def _set(lab, t):
            if hasattr(lab, "set_texto"):
                lab.set_texto(t)
            else:
                lab.set_text(t)

        def probar():
            frase = campo.get_text() or ""
            clase, titulo = ventana_activa()
            r = simular_frase(frase, clase=clase, titulo=titulo)
            if not frase.strip():
                _set(out, "")
                _set(estilo_l, "")
                return
            if r.get("cambio") or r.get("exacto"):
                _set(out, r.get("texto") or "")
            else:
                _set(out, tx.PROBAR_SIN_CAMBIO)
            _set(estilo_l, tx.PROBAR_ESTILO.format(estilo=tx.ESTILO_NOMBRE.get(r.get("estilo"), tx.ESTILO_NOMBRE["normal"])))

        campo.connect("activate", lambda *_: probar())
        box.append(campo)
        box.append(_boton(tx.BTN_PROBAR, "boton-principal", probar))
        box.append(out)
        box.append(estilo_l)
        dlg.set_extra_child(box)
        dlg.add_response("close", tx.BTN_CERRAR)
        dlg.set_close_response("close")
        dlg.choose(self, None, lambda *_a: None)

    def _pag_snippets(self, embebido=False):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_BLOQUES)
        if not embebido:
            root.add_css_class("pagina")
            root.append(self._cabecera_pagina("snippets", tx.SNIP_SUB))
        alta = self._bloque_lexa(tx.TITULO_PAGINA["snippets"], alto=0) if embebido else root
        if embebido:
            alta.append(_lab(tx.SNIP_SUB, "meta", wrap=True))
            root.append(alta)
        alta.append(self._fila_export_dictado(tx.SNIP_USA))

        form = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        trig = _entry(tx.DISPARADOR_EJ)
        exp = Gtk.TextView()
        exp.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        exp.set_size_request(-1, px(80))
        trig.connect("activate", lambda *_: self._agregar_snip(trig, exp))
        form.append(_lab(tx.SNIP_DECIS, "cuerpo"))
        form.append(trig)
        form.append(_lab(tx.SNIP_ESCRIBE, "cuerpo"))
        form.append(_caja_texto(exp, 80))
        form.append(_boton(tx.AGREGAR, "boton-principal",
                           lambda: self._agregar_snip(trig, exp)))
        alta.append(form)

        items = store.listar_snippets()
        card = _tarjeta()
        if not items:
            card.append(_lab(
                tx.SNIP_VACIO,
                "vacio", wrap=True,
            ))
        else:
            for i, s in enumerate(items):
                if i:
                    card.append(_sep())
                fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                fila.set_margin_top(6)
                fila.set_margin_bottom(6)
                col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                col.set_hexpand(True)
                col.set_size_request(0, -1)
                col.append(_lab(s["trigger"], "cuerpo", wrap=True))
                col.append(_lab(s["expansion"].replace("\n", " ↵ "), "meta", wrap=True, lineas=3))
                fila.append(col)
                fila.append(_boton(tx.BTN_BORRAR, "boton-vidrio boton-peligro",
                                   lambda sid=s["id"], t=s["trigger"]: self._confirmar_borrar_snip(sid, t)))
                card.append(fila)
        root.append(card)
        return root if embebido else self._scroll(root)

    def _agregar_snip(self, trig, view):
        buf = view.get_buffer()
        start, end = buf.get_start_iter(), buf.get_end_iter()
        expansion = buf.get_text(start, end, True)
        try:
            store.agregar_snippet(trig.get_text(), expansion)
        except ValueError:
            self.aviso(tx.ERR_COMPLETA_DISPARADOR)
            return
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.OK_SNIP, check=True)
        self._recargar()

    def _confirmar_borrar_snip(self, sid, trigger):
        self._dialogo_borrar(
            tx.BORRAR_SNIPPET_TIT,
            trigger,
            lambda: self._borrar_snip(sid),
        )

    def _borrar_snip(self, sid):
        self._tras_borrar(papelera.tirar_snippet(sid))

    def _combo_estilo(self, actual, al_elegir=None):
        """Desplegable con las formas de escribir, con nombres de todos los días."""
        combo = Gtk.DropDown.new_from_strings([tx.ESTILO_NOMBRE[e] for e in store.ESTILOS_VALIDOS])
        combo.add_css_class("combo-vidrio")
        try:
            combo.set_cursor_from_name("pointer")
        except Exception:
            pass
        combo.set_valign(Gtk.Align.CENTER)
        combo.set_size_request(px(150), px(34))
        combo.set_selected(store.ESTILOS_VALIDOS.index(actual))
        if al_elegir:
            combo.connect("notify::selected",
                          lambda c, _p: al_elegir(store.ESTILOS_VALIDOS[int(c.get_selected())]))
        return combo

    def _nombre_regla(self, patron):
        """(nombre, detalle) de una regla: la persona ve apps, no la expresión que las reconoce."""
        if patron in tx.ESTILO_APPS:
            return tx.ESTILO_APPS[patron]
        limpio = re.sub(r"^(class|title):", "", patron.strip(), flags=re.I)
        return re.sub(r"\\(.)", r"\1", limpio).replace("|", ", "), tx.ESTILO_TUYA

    def _pag_estilos(self, embebido=False):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_BLOQUES)
        if not embebido:
            root.add_css_class("pagina")
            root.append(self._cabecera_pagina("estilos", tx.ESTILOS_SUB))
        alta = self._bloque_lexa(tx.TITULO_PAGINA["estilos"], alto=0) if embebido else root
        if embebido:
            alta.append(_lab(tx.ESTILOS_SUB, "meta", wrap=True))
            root.append(alta)
        alta.append(self._fila_export_dictado(tx.ESTILOS_USA))

        def cambiar(r, estilo):
            try:
                store.actualizar_estilo(r["id"], r["patron"], estilo)
            except Exception as err:
                self.aviso(error_humano(err))
                return
            self.aviso(tx.OK_ESTILO, check=True)

        de_fabrica = {p for p, _e in store.ESTILOS_DEFAULT}
        filas = []
        for r in store.listar_estilos():
            nombre, detalle = self._nombre_regla(r["patron"])
            ctrl = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            ctrl.set_valign(Gtk.Align.CENTER)
            combo = self._combo_estilo(r["estilo"], lambda e, r=r: cambiar(r, e))
            try:
                combo.update_property([Gtk.AccessibleProperty.LABEL], [nombre])
            except Exception:
                pass
            if r["patron"] not in de_fabrica:
                ctrl.append(_boton(tx.BTN_BORRAR, "boton-vidrio boton-peligro",
                                   lambda eid=r["id"], t=nombre: self._confirmar_borrar_est(eid, t)))
            ctrl.append(combo)
            filas.append(self._fila_ajustes(nombre, detalle, control=ctrl))
        self._grupo_ajustes(root, "", filas)

        otra = _tarjeta()
        otra.append(_lab(tx.ESTILO_OTRA, "cuerpo"))
        otra.append(_lab(tx.ESTILO_OTRA_DET, "meta", wrap=True))
        form = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        app = _entry(tx.ESTILO_APP_EJ)
        combo = self._combo_estilo("mail")
        app.connect("activate", lambda *_: self._agregar_est(app.get_text(), combo))
        form.append(app)
        form.append(combo)
        form.append(_boton(tx.AGREGAR, "boton-principal", lambda: self._agregar_est(app.get_text(), combo)))
        otra.append(form)
        root.append(otra)
        return root if embebido else self._scroll(root)

    def _agregar_est(self, nombre, combo):
        estilo = store.ESTILOS_VALIDOS[int(combo.get_selected())]
        nombre = (nombre or "").strip()
        # Quien ya sabe puede seguir escribiendo class:… o title:…; lo demás se busca tal cual.
        patron = nombre if re.match(r"(class|title):", nombre, re.I) else re.escape(nombre)
        try:
            store.agregar_estilo(patron, estilo)
        except ValueError:
            self.aviso(tx.ERR_COMPLETA_ESTILO)
            return
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.OK_ESTILO, check=True)
        self._recargar()

    def _confirmar_borrar_est(self, eid, patron):
        self._dialogo_borrar(
            tx.BORRAR_ESTILO_TIT,
            patron,
            lambda: self._borrar_est(eid),
        )

    def _borrar_est(self, eid):
        self._tras_borrar(papelera.tirar_estilo(eid))

    def _dialogo_borrar(self, heading, body, al_ok):
        dlg = Adw.AlertDialog(heading=heading, body=truncar(body, 180) or "")
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("borrar", tx.BTN_BORRAR)
        dlg.set_response_appearance("borrar", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_close_response("cancel")
        dlg.set_default_response("cancel")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "borrar":
                return
            al_ok()

        dlg.choose(self, None, done)

    def _pag_papelera(self):
        return self._scroll(self._cuerpo_papelera(con_titulo=True))

    def _cuerpo_papelera(self, con_titulo=False):
        """Contenido de la papelera (también sección dentro de Ajustes)."""
        items = papelera.listar()
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_PAGINA)
        if con_titulo:
            root.add_css_class("pagina")
        cabeza = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        cabeza.set_hexpand(True)
        if con_titulo:
            tit = self._cabecera_pagina(
                "papelera", tx.PAPELERA_SUB.format(n=papelera.dias_retencion()),
            )
        else:
            tit = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            tit.append(_lab(
                tx.PAPELERA_SUB.format(n=papelera.dias_retencion()), "meta", wrap=True,
            ))
        tit.set_hexpand(True)
        cabeza.append(tit)
        if items:
            vaciar = _boton(tx.PAPELERA_VACIAR_LARGO, "boton-vidrio boton-peligro", self._confirmar_vaciar)
            vaciar.set_halign(Gtk.Align.END)
            vaciar.set_valign(Gtk.Align.CENTER)
            cabeza.append(vaciar)
        root.append(cabeza)
        if not items:
            card = _tarjeta()
            card.append(_lab(tx.PAPELERA_VACIA_DET, "vacio", wrap=True))
            root.append(card)
            return root
        card = _tarjeta()
        for i, it in enumerate(items):
            if i:
                card.append(_sep())
            card.append(self._fila_papelera(it))
        root.append(card)
        return root

    def _fila_papelera(self, it):
        fila = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        fila.set_hexpand(True)
        fila.set_margin_top(8)
        fila.set_margin_bottom(8)
        meta = (
            f"{it.get('etiqueta_tipo') or it.get('tipo')}  ·  "
            f"{formatear_fecha(it.get('borrado_en'))}  ·  {it.get('plazo')}"
        )
        fila.append(_lab(meta, "meta"))
        fila.append(_lab(it.get("titulo") or "—", "cuerpo", wrap=True, lineas=2))
        acc = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        acc.set_halign(Gtk.Align.END)
        acc.append(_boton(tx.PAPELERA_RESTAURAR, "boton-vidrio",
                          lambda i=it["id"]: self._al_restaurar(i)))
        acc.append(_boton(tx.PAPELERA_ELIMINAR_SIEMPRE, "boton-vidrio boton-peligro",
                          lambda i=it["id"], t=it.get("titulo") or "": self._confirmar_eliminar(i, t)))
        fila.append(acc)
        return fila

    def _al_restaurar(self, pid):
        try:
            ok = papelera.restaurar(pid)
        except Exception as err:
            self.aviso(error_humano(err))
            return
        if ok:
            self._undo_ids = [x for x in self._undo_ids if x != int(pid)]
            self.aviso(tx.RESTAURADO, check=True)
            self._recargar()
        else:
            self.aviso(tx.NO_RESTAURAR)

    def _confirmar_eliminar(self, pid, titulo):
        dlg = Adw.AlertDialog(
            heading=tx.ELIMINAR_SIEMPRE_TIT,
            body=tx.ELIMINAR_BODY.format(titulo=truncar(titulo, 80)),
        )
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("borrar", tx.PAPELERA_ELIMINAR)
        dlg.set_response_appearance("borrar", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_close_response("cancel")
        dlg.set_default_response("cancel")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "borrar":
                return
            if papelera.eliminar_para_siempre(pid):
                self._undo_ids = [x for x in self._undo_ids if x != int(pid)]
                self.aviso(tx.ELIMINADO)
                self._recargar()
            else:
                self.aviso(tx.NO_ELIMINAR)

        dlg.choose(self, None, done)

    def _confirmar_vaciar(self):
        dlg = Adw.AlertDialog(
            heading=tx.VACIAR_PAPELERA_TIT,
            body=tx.VACIAR_PAPELERA_BODY,
        )
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("borrar", tx.PAPELERA_VACIAR)
        dlg.set_response_appearance("borrar", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_close_response("cancel")
        dlg.set_default_response("cancel")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "borrar":
                return
            n = papelera.vaciar()
            self._undo_ids = []
            self._ocultar_deshacer()
            self.aviso(tx.PAPELERA_OK_VACIA if n else tx.PAPELERA_YA_VACIA)
            self._recargar()

        dlg.choose(self, None, done)

    def _fila_sw(self, titulo, detalle, activo, al_cambiar, icono=None):
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        fila.add_css_class("fila-interruptor")
        fila.add_css_class("fila-ajustes")
        fila.set_hexpand(True)
        fila.set_valign(Gtk.Align.CENTER)
        fila.set_size_request(0, px(58))
        if icono:
            img = Gtk.Image.new_from_icon_name(icono)
            img.add_css_class("fila-ajustes-icono")
            img.set_pixel_size(px(20))
            img.set_valign(Gtk.Align.CENTER)
            fila.append(img)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        col.set_hexpand(True)
        col.set_valign(Gtk.Align.CENTER)
        col.set_size_request(0, -1)
        col.append(_lab(titulo, "fila-ajustes-tit", wrap=True))
        if (detalle or "").strip():
            col.append(_lab(detalle.strip(), "fila-ajustes-sub", wrap=True))
        sw = Interruptor(active=bool(activo))
        sw.set_valign(Gtk.Align.CENTER)
        sw.set_etiqueta(titulo)

        def _cambio(*a):
            al_cambiar(*a)
            # Los interruptores se guardan solos: una confirmación breve para que se note.
            try:
                if sw.get_mapped():
                    self._avisar_guardado()
            except Exception:
                pass

        sw.connect("notify::active", _cambio)
        conectar_fila(fila, sw, zona=col)
        fila.append(col)
        fila.append(sw)
        return fila, sw

    def _fila_ajustes(self, titulo, detalle="", icono=None, control=None):
        """Fila tipo macOS: ícono + título/subtítulo + control a la derecha (abajo, si no entran los dos)."""
        fila = acomodo.fila(sep=12, sep_v=px(8))
        fila.add_css_class("fila-ajustes")
        fila.set_hexpand(True)
        fila.set_valign(Gtk.Align.CENTER)
        fila.set_size_request(0, px(58))
        if icono:
            img = Gtk.Image.new_from_icon_name(icono)
            img.add_css_class("fila-ajustes-icono")
            img.set_pixel_size(px(20))
            img.set_valign(Gtk.Align.CENTER)
            fila.append(img)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        col.set_hexpand(True)
        col.set_valign(Gtk.Align.CENTER)
        col.set_size_request(0, -1)
        tit = _lab(titulo, "fila-ajustes-tit", wrap=True)
        col.append(tit)
        if (detalle or "").strip():
            col.append(_lab(detalle.strip(), "fila-ajustes-sub", wrap=True))
        fila.append(acomodo.marcar(col, comodo=lambda: min(tit.ancho_natural(), px(230))))
        if control is not None:
            try:
                control.set_valign(Gtk.Align.CENTER)
                control.set_halign(Gtk.Align.END)
            except Exception:
                pass
            fila.append(acomodo.marcar(control, acomodo.BAJA))
        return fila

    def _ctrl_hora_popover(self, hh, mm, al_guardar):
        """Botón compacto '08:00' que abre un popover de hora."""
        btn = Gtk.MenuButton()
        btn.add_css_class("boton-hora")
        btn.add_css_class("boton-vidrio")
        btn.set_label(f"{int(hh):02d}:{int(mm):02d}")
        btn.set_halign(Gtk.Align.END)
        btn.set_valign(Gtk.Align.CENTER)
        try:
            btn.set_cursor_from_name("pointer")
        except Exception:
            pass
        pop = Gtk.Popover()
        pop.add_css_class("popover-hora")
        col = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        col.set_margin_top(8)
        col.set_margin_bottom(8)
        col.set_margin_start(10)
        col.set_margin_end(10)
        spin_h = Gtk.SpinButton.new_with_range(0, 23, 1)
        spin_h.set_value(int(hh))
        spin_h.add_css_class("hora-compacta")
        spin_m = Gtk.SpinButton.new_with_range(0, 59, 5)
        spin_m.set_value(int(mm))
        spin_m.add_css_class("hora-compacta")

        def _aplicar(*_a):
            try:
                h = int(spin_h.get_value())
                m = int(spin_m.get_value())
            except Exception:
                return
            btn.set_label(f"{h:02d}:{m:02d}")
            al_guardar(h, m)

        spin_h.connect("value-changed", _aplicar)
        spin_m.connect("value-changed", _aplicar)
        col.append(spin_h)
        col.append(_lab(":", "meta"))
        col.append(spin_m)
        pop.set_child(col)
        btn.set_popover(pop)
        _marcar_accion(btn)
        return btn

    def _pag_ajustes(self):
        root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        root.set_hexpand(True)
        root.set_vexpand(True)

        aside = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        aside.add_css_class("ajustes-lado")
        self._ajustes_rotulos = [_lab(tx.TITULO_PAGINA["ajustes"], "titulo-pagina")]
        aside.append(self._ajustes_rotulos[0])
        lista = Gtk.ListBox()
        lista.add_css_class("lista-ajustes")
        lista.set_selection_mode(Gtk.SelectionMode.SINGLE)
        icono_nav = {c: _icono_nav(i) for c, _t, i in PAGINAS_NAV}     # la misma sección, el mismo dibujo
        cats = (
            ("claves", tx.AJUSTES_CAT_CLAVES, "dialog-password-symbolic"),
            ("general", tx.AJUSTES_CAT_GENERAL, "preferences-system-symbolic"),
            ("atajos", tx.AJUSTES_CAT_ATAJOS, "input-keyboard-symbolic"),
            ("dictado", tx.AJUSTES_CAT_DICTADO, icono_nav["dictado"]),
            ("grabaciones", tx.AJUSTES_CAT_GRABACIONES, icono_nav["grabaciones"]),
            ("lexa_voz", tx.AJUSTES_CAT_LEXA, "audio-speakers-symbolic"),
            ("aprende", tx.AJUSTES_CAT_APRENDE, "lexa-aprende-symbolic"),
            ("privacidad", tx.AJUSTES_CAT_PRIV, "security-high-symbolic"),
            ("sistema", tx.AJUSTES_CAT_SIST, "computer-symbolic"),
        )
        stack = Gtk.Stack()
        stack.set_hexpand(True)
        stack.set_vexpand(True)
        # Solo la página visible manda el ancho: una página ancha no recorta las demás.
        stack.set_hhomogeneous(False)
        stack.set_vhomogeneous(False)
        stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        stack.set_transition_duration(160 if self._debe_pasar() else 0)
        builders = {
            "claves": self._ajustes_claves,
            "general": self._ajustes_general,
            "atajos": self._ajustes_atajos,
            "dictado": self._ajustes_dictado,
            "grabaciones": self._ajustes_notas,
            "lexa_voz": self._ajustes_lexa_voz,
            "aprende": self._ajustes_aprende,
            "privacidad": self._ajustes_privacidad,
            "sistema": self._ajustes_sistema,
            # Páginas de adentro: se abren desde otra y vuelven a ella.
            "calendario": self._ajustes_calendario,
            "papelera": self._ajustes_papelera,
        }
        padres = {"calendario": "claves", "papelera": "privacidad"}
        pend_cat = set()
        for clave, titulo, icono in cats:
            row = Gtk.ListBoxRow()
            row.clave = clave
            box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            box.add_css_class("fila-ajuste-cat")
            img = Gtk.Image.new_from_icon_name(icono)
            img.set_pixel_size(px(17))
            box.append(img)
            self._ajustes_rotulos.append(_lab(titulo, "cuerpo"))
            box.append(self._ajustes_rotulos[-1])
            row.set_child(box)
            row.set_tooltip_text(titulo)
            row.update_property([Gtk.AccessibleProperty.LABEL], [titulo])
            lista.append(row)
        for clave in builders:
            # Perezoso: cada categoría se arma al abrirla (antes se armaban todas juntas).
            stack.add_named(Gtk.Box(), clave)
            pend_cat.add(clave)

        def construir_cat(clave):
            if clave not in pend_cat:
                return
            pend_cat.discard(clave)

            def armar():
                with perf.medir(f"ajustes/{clave} (primera vez)", "NAV"):
                    v = builders[clave]()
                    self._emparejar_tarjetas(v)
                return v
            vista = self._a_prueba_de_fallas(f"ajustes/{clave}", armar, lambda: rearmar(clave))
            vieja = stack.get_child_by_name(clave)
            if vieja is not None:
                stack.remove(vieja)
            stack.add_named(self._scroll(vista), clave)

        def rearmar(clave):
            """Arma de nuevo una página ya abierta (cambió algo que muestra)."""
            if clave in pend_cat or clave not in builders:
                return
            visible = stack.get_visible_child_name() == clave
            pend_cat.add(clave)
            construir_cat(clave)
            if visible:
                stack.set_visible_child_full(clave, Gtk.StackTransitionType.NONE)

        st = {"solo_marcar": False}

        def ir(clave):
            if clave not in builders:
                clave = "claves"
            construir_cat(clave)
            fila = lista.get_first_child()
            while fila is not None and fila.clave != padres.get(clave, clave):
                fila = fila.get_next_sibling()
            st["solo_marcar"] = True
            lista.select_row(fila)
            st["solo_marcar"] = False
            stack.set_visible_child_name(clave)
            self._pestana["ajustes"] = clave
            if self._pagina == "ajustes" and clave in tx.TITULO_PAGINA:
                self.set_title(tx.titulo_ventana(clave))

        self._ajustes_construir = construir_cat
        self._ajustes_rearmar = rearmar
        self._ajustes_ir = ir

        def al_sel(_lb, row):
            if row is not None and not st["solo_marcar"]:
                ir(row.clave)

        lista.connect("row-selected", al_sel)
        # Desde una página de adentro, tocar su sección (ya marcada) también vuelve.
        lista.connect("row-activated", al_sel)
        aside.append(lista)
        root.append(aside)
        root.append(stack)
        self._ajustes_stack = stack
        self._ajustes_lista = lista
        self._ajustes_a_iconos(self.has_css_class("angosta"))
        self._stacks_pestana["ajustes"] = stack
        ir(self._pestana.get("ajustes") or "claves")
        return root

    def _ajustes_caja(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_BLOQUES)
        box.add_css_class("pagina")
        return box

    def _emparejar_tarjetas(self, w):
        """Las tarjetas de Ajustes hechas solo de filas llevan todas el mismo aire (grupo-ajustes)."""
        hijo = w.get_first_child()
        while hijo is not None:
            if hijo.has_css_class("tarjeta"):
                f = hijo.get_first_child()
                solo_filas = f is not None
                while f is not None:
                    if f.get_visible() and not any(f.has_css_class(c) for c in ("fila-ajustes", "fila-atajo", "sep")):
                        solo_filas = False
                    f = f.get_next_sibling()
                if solo_filas:
                    hijo.add_css_class("grupo-ajustes")
            else:
                self._emparejar_tarjetas(hijo)
            hijo = hijo.get_next_sibling()

    def _grupo_ajustes(self, box, titulo, filas):
        """Un título chico (opcional) y una sola tarjeta con las filas separadas por una línea fina."""
        if titulo:
            box.append(_lab(titulo, "titulo-grupo-ajustes"))
        card = _tarjeta()
        card.add_css_class("grupo-ajustes")
        for i, fila in enumerate(filas):
            if i:
                card.append(_sep())
            card.append(fila)
        box.append(card)
        return card

    def _ajustes_general(self):
        box = self._ajustes_caja()
        box.append(self._titulo_ajustes(tx.AJUSTES_CAT_GENERAL, tx.GENERAL_SUB))

        # Apariencia: tema, idioma y movimiento.
        chips = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        chips.add_css_class("segmento")
        chips.add_css_class("segmento-compacto")  # deja lugar al texto de la fila
        chips.set_homogeneous(True)
        actual = ajustes.tema()
        self._tema_chips = []
        for clave, lab in (
            ("sistema", tx.TEMA_SISTEMA),
            ("claro", tx.TEMA_CLARO),
            ("oscuro", tx.TEMA_OSCURO),
        ):
            b = Gtk.Button(label=lab)
            b.add_css_class("chip")
            if clave == actual:
                b.add_css_class("activo")
            try:
                b.set_cursor_from_name("pointer")
            except Exception:
                pass
            b.connect("clicked", lambda *_a, c=clave: self._al_tema(c))
            chips.append(b)
            self._tema_chips.append((clave, b))
        tema = self._fila_ajustes(
            tx.TEMA, tx.TEMA_DET,
            icono="preferences-desktop-appearance-symbolic", control=chips,
        )
        ichips = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        ichips.add_css_class("segmento")
        ichips.add_css_class("segmento-compacto")  # deja lugar al texto de la fila
        ichips.set_homogeneous(True)
        guardado = (ajustes.leer("idioma") or "").strip().lower()
        idioma_sel = guardado if guardado in tx.IDIOMAS else tx.IDIOMA_ACTUAL
        self._idioma_chips = []
        for clave, lab in (("es", tx.IDIOMA_APP_ES), ("en", tx.IDIOMA_APP_EN)):
            b = Gtk.Button(label=lab)
            b.add_css_class("chip")
            if clave == idioma_sel:
                b.add_css_class("activo")
            try:
                b.set_cursor_from_name("pointer")
            except Exception:
                pass
            b.connect("clicked", lambda *_a, c=clave: self._al_idioma(c))
            ichips.append(b)
            self._idioma_chips.append((clave, b))
        fila_idioma = self._fila_ajustes(
            tx.IDIOMA_APP, tx.IDIOMA_APP_DET,
            icono="preferences-desktop-locale-symbolic", control=ichips,
        )
        fila_m = self._fila_ajustes(
            tx.ANIMACIONES, tx.ANIMACIONES_DET, icono="preferences-desktop-accessibility-symbolic",
            control=self._segmento((("todas", tx.ANIM_TODAS), ("suaves", tx.ANIM_SUAVES), ("ninguna", tx.ANIM_NINGUNA)),
                                   ajustes.animaciones(), self._al_animaciones),
        )
        fila_tr, self._sw_transparente = self._fila_sw(
            tx.TRANSPARENTE, tx.TRANSPARENTE_DET,
            ajustes.transparente(), self._al_transparente,
            icono="image-x-generic-symbolic",
        )
        self._grupo_ajustes(box, tx.AJUSTES_GRUPO_APARIENCIA, (tema, fila_tr, fila_idioma, fila_m))

        # Avisos: silencio y voz de recordatorios.
        fila_sil, _sw_sil = self._fila_sw(
            tx.MODO_SILENCIO, tx.MODO_SILENCIO_DET,
            ajustes.modo_silencio(), self._al_modo_silencio,
            icono="notifications-disabled-symbolic",
        )
        fila_s, sw_s = self._fila_sw(
            tx.SONIDO_REC,
            tx.SONIDO_REC_DET,
            ajustes.sonido_recordatorio() and not ajustes.modo_silencio(),
            self._al_sonido,
            icono="audio-volume-high-symbolic",
        )
        self._sw_sonido = sw_s
        sw_s.set_sensitive(not ajustes.modo_silencio())
        fila_auto, _sw_auto = self._fila_sw(
            tx.AVISOS_AUTO, tx.AVISOS_AUTO_DET,
            ajustes.avisos_automaticos(), self._al_avisos_auto,
            icono="alarm-symbolic",
        )
        self._grupo_ajustes(box, tx.AJUSTES_GRUPO_AVISOS, (fila_auto, fila_sil, fila_s))

        # Aplicación: guía y actualizaciones.
        btn_arr = _boton(tx.ARRANQUE_REABRIR, "boton-vidrio", self._reabrir_arranque)
        fila_arr = self._fila_ajustes(
            tx.ARRANQUE_TIT, tx.RECORRIDO_DET,
            icono="help-about-symbolic", control=btn_arr,
        )
        fila_a, _sw_a = self._fila_sw(
            tx.ACT_SW, tx.ACT_SW_DET, ajustes.avisar_actualizacion(),
            self._al_avisar_actualizacion, icono="software-update-available-symbolic",
        )
        self._btn_buscar_act = _boton(tx.ACT_BUSCAR, "boton-vidrio", self._al_buscar_actualizacion)
        fila_buscar = self._fila_ajustes(
            tx.ACT_TIT, tx.ACT_VERSION.format(v=actualizar.version_instalada()),
            icono="view-refresh-symbolic", control=self._btn_buscar_act,
        )
        self._grupo_ajustes(box, tx.AJUSTES_GRUPO_APP, (fila_arr, fila_a, fila_buscar))
        return box

    def _ajustes_lexa_voz(self):
        """Voz de Lexa: quién habla, a qué velocidad y un botón para escucharla."""
        box = self._ajustes_caja()
        box.append(self._titulo_ajustes(tx.AJUSTES_CAT_LEXA, tx.VOZ_SUB))
        try:
            con = claves.motores_con_clave()
            cual = claves.motor_en_uso() if claves.voz_premium_activa() and con else "compu"
        except Exception:
            con, cual = [], "compu"
        # Con una sola voz natural dice «Natural»; con las dos, el nombre de cada una para poder cambiar.
        opciones = [("compu", tx.VOZ_COMPU)] + (
            [(m, claves.MOTORES_VOZ[m][0]) for m in con] if len(con) > 1 else [(con[0] if con else "natural", tx.VOZ_NATURAL)])

        def al_voz(v):
            if v == "natural":        # todavía no hay ninguna conectada
                self._abrir_conectar("xai")
                return False
            try:
                claves.poner_voz_premium(v != "compu", motor=v)
            except Exception as err:
                self.aviso(error_humano(err))
                return False
            self._avisar_guardado()

        def al_velocidad(v):
            try:
                claves.guardar_velocidad_voz(v)
            except Exception as err:
                self.aviso(error_humano(err))
                return False
            self._avisar_guardado()

        vel = claves.velocidad_voz()
        velocidades = ((1.0, tx.VOZ_LENTA), (claves.VELOCIDAD_VOZ, tx.VOZ_NORMAL), (1.35, tx.VOZ_RAPIDA))
        cerca = min(velocidades, key=lambda o: abs(o[0] - vel))[0]
        control_voz = acomodo.fila(sep=px(8))
        control_voz.set_valign(Gtk.Align.CENTER)
        control_voz.append(self._segmento(opciones, cual, al_voz))
        if len(con) == 1:      # sin ninguna, «Natural» ya abre los pasos
            control_voz.append(acomodo.marcar(
                _boton(tx.VOZ_OTRA_CON, "boton-vidrio", lambda: self._abrir_conectar("xai")), acomodo.BAJA))
        self._btn_probar_voz = _boton(tx.VOZ_ESCUCHAR, "boton-vidrio", self._probar_voz)
        volviendo = [False]

        def al_oido(sw, *_a):
            if volviendo[0]:
                return
            ok, aviso, _args = barra_lexa.poner_oido(sw.get_active(), _burbuja_abierta(), barra_lexa.oido_vivo())
            if not ok:
                volviendo[0] = True
                sw.set_active(not sw.get_active())
                volviendo[0] = False
                self.aviso(aviso)

        fila_oido, self._sw_oido = self._fila_sw(
            tx.BARRA_OIDO, tx.BARRA_OIDO_TIP, barra_lexa.oido_vivo(), al_oido,
            icono="audio-input-microphone-symbolic")
        self._grupo_ajustes(box, "", (fila_oido,))
        self._grupo_ajustes(box, "", (
            self._fila_ajustes(
                tx.VOZ_CUAL, tx.VOZ_CUAL_DET, icono="audio-speakers-symbolic",
                control=control_voz),
            self._fila_ajustes(
                tx.VOZ_VELOCIDAD, "", icono="media-record-symbolic",
                control=self._segmento(velocidades, cerca, al_velocidad)),
            self._fila_ajustes(
                tx.VOZ_PROBALA, f"«{tx.VOZ_PRUEBA}»", icono="audio-volume-high-symbolic",
                control=self._btn_probar_voz),
        ))
        return box

    def _probar_voz(self):
        btn = self._btn_probar_voz
        btn.set_sensitive(False)

        def trabajo():
            ok = hoy.leer_en_voz(tx.VOZ_PRUEBA)

            def fin():
                btn.set_sensitive(True)
                if not ok:
                    self.aviso(tx.NO_VOZ_HABLAR)
                return False
            GLib.idle_add(fin)
        threading.Thread(target=trabajo, daemon=True).start()

    def _titulo_ajustes(self, titulo, sub="", volver=None):
        """Título de la página, una línea que dice para qué sirve y, en las páginas de adentro, cómo volver."""
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        if volver:
            b = _boton(f"‹ {tx.TITULO_PAGINA[volver]}", "boton-ghost", lambda: self._ajustes_ir(volver))
            caja.append(b)
        caja.append(_lab(titulo, "titulo-pagina"))
        if sub:
            caja.append(_lab(sub, "meta", wrap=True))
        return caja

    def _segmento(self, opciones, actual, al_elegir):
        """Botones pegados para elegir uno. al_elegir(valor) devuelve False si no se pudo (no cambia)."""
        caja = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        caja.set_layout_manager(acomodo.Parejo(sep=2))
        acomodo.marcar(caja, elastico=True)
        caja.add_css_class("segmento")
        caja.add_css_class("segmento-compacto")
        botones = []

        def elegir(valor):
            if al_elegir(valor) is False:
                return
            for v, b in botones:
                (b.add_css_class if v == valor else b.remove_css_class)("activo")

        for valor, texto in opciones:
            b = Gtk.Button(label=texto)
            b.add_css_class("chip")
            if valor == actual:
                b.add_css_class("activo")
            try:
                b.set_cursor_from_name("pointer")
            except Exception:
                pass
            _marcar_accion(b, lambda v=valor: elegir(v))
            b.connect("clicked", lambda *_a, v=valor: elegir(v))
            caja.append(b)
            botones.append((valor, b))
        return caja

    def _segmento_num(self, valores, actual, texto, al_elegir):
        """Como _segmento, con números. Si el valor guardado no está en la lista, se suma: nunca se pierde.
        0 es «sin límite» y va último."""
        try:
            actual = float(str(actual).replace(",", "."))
        except ValueError:
            actual = valores[0]
        todos = sorted({float(v) for v in valores} | {actual}, key=lambda v: (v == 0, v))
        return self._segmento([(v, texto(v)) for v in todos], actual, al_elegir)

    def _fila_quien_oye(self):
        oye = self._conexion("groq")
        return self._fila_ajustes(
            tx.DICTADO_QUIEN, tx.CON_CONECTADO.format(con=oye) if oye else tx.CON_FALTA, icono="audio-input-microphone-symbolic",
            control=_boton(tx.CON_CAMBIAR if oye else tx.CAL_WIZ_CONECTAR, "boton-vidrio", lambda: self._abrir_conectar("groq")))

    def _ajustes_dictado(self):
        box = self._ajustes_caja()
        box.append(self._titulo_ajustes(tx.AJUSTES_CAT_DICTADO, tx.DICTADO_AJ_SUB))
        dcfg = dictado.leer()

        def al_idioma(v):
            try:
                claves.guardar_idioma_dictado(v)
            except Exception as err:
                self.aviso(error_humano(err))
                return False
            self._avisar_guardado()

        fila_i = self._fila_ajustes(
            tx.IDIOMA_FILA, tx.IDIOMA_FILA_DET, icono="preferences-desktop-locale-symbolic",
            control=self._segmento(
                (("auto", tx.IDIOMA_CORTO_AUTO), ("es", tx.IDIOMA_APP_ES), ("en", tx.IDIOMA_CORTO_EN)),
                gasto.leer_idioma(), al_idioma))
        fila_ml, self._sw_dictado_ml = self._fila_sw(
            tx.MANOS_LIBRES, tx.MANOS_LIBRES_DET2,
            dcfg.get("DICTADO_MANOS_LIBRES") != "0",
            lambda sw, *_: self._al_dictado_sw("DICTADO_MANOS_LIBRES", sw),
            icono="input-touchpad-symbolic",
        )
        fila_esc, self._sw_dictado_esc = self._fila_sw(
            tx.ESC_CANCELA, tx.ESC_DET2,
            dcfg.get("DICTADO_ESC") != "0",
            lambda sw, *_: self._al_dictado_sw("DICTADO_ESC", sw),
            icono="edit-undo-symbolic",
        )

        def seg_txt(v):
            if not v:
                return tx.NUNCA
            return tx.N_MIN.format(n=f"{v / 60:g}") if v % 60 == 0 else tx.N_SEG.format(n=f"{v:g}")

        fila_t = self._fila_ajustes(
            tx.TOPE_GRAB_TIT, tx.TOPE_GRAB_DET2, icono="media-playback-stop-symbolic",
            control=self._segmento_num(
                (60, 300, 600, 0), dcfg.get("DICTADO_MAX_SEGUNDOS") or "300", seg_txt,
                lambda v: self._guardar_dictado_max(f"{v:g}")))
        self._grupo_ajustes(box, "", (self._fila_quien_oye(), fila_i, fila_ml, fila_esc, fila_t))

        def abrir(pest):
            return _boton(tx.ABRIR, "boton-vidrio", lambda: self.mostrar("dictado", pestana=pest))
        self._grupo_ajustes(box, tx.TUS_PALABRAS, (
            self._fila_ajustes(tx.TITULO_PAGINA["diccionario"], tx.DICC_AJ_DET,
                               icono="document-open-recent-symbolic", control=abrir("diccionario")),
            self._fila_ajustes(tx.TITULO_PAGINA["snippets"], tx.SNIP_AJ_DET,
                               icono="document-send-symbolic", control=abrir("snippets")),
            self._fila_ajustes(tx.TITULO_PAGINA["estilos"], tx.ESTILOS_AJ_DET,
                               icono="document-edit-symbolic", control=abrir("estilos")),
        ))
        return box

    def _ajustes_notas(self):
        box = self._ajustes_caja()
        box.append(self._titulo_ajustes(tx.AJUSTES_CAT_GRABACIONES, tx.GRAB_AJ_SUB))
        from flow_lexa import detector_llamadas as det
        acard = _tarjeta()
        fila_a, _sw_a = self._fila_sw(
            tx.AVISO_LLAMADA_SW, tx.AVISO_LLAMADA_SW_DET, det.activo(),
            self._al_aviso_llamada, icono="call-start-symbolic",
        )
        acard.append(fila_a)
        self._aviso_mudas_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        acard.append(self._aviso_mudas_box)
        self._pintar_apps_mudas()
        acard.add_css_class("grupo-ajustes")
        box.append(acard)
        fila_r, _sw_r = self._fila_sw(
            tx.RESUMIR_AUTO_SW, tx.RESUMIR_AUTO_DET, ajustes.resumir_llamadas_auto(),
            self._al_resumir_auto, icono="document-edit-symbolic",
        )
        fila_v, _sw_v = self._fila_sw(
            tx.VIVO_SW, f"{tx.VIVO_SW_DET} {tx.VIVO_MEMORIA}", ajustes.transcripcion_viva(),
            self._al_transcripcion_viva, icono="media-record-symbolic",
        )
        self._grupo_ajustes(box, "", (fila_r, fila_v))

        def horas(clave):
            def guardar(v):
                try:
                    ajustes.guardar(clave, f"{v:g}")
                except Exception as err:
                    self.aviso(error_humano(err))
                    return False
                self._avisar_guardado()
            return guardar

        def h_txt(v):
            return tx.N_HORAS.format(n=f"{v:g}") if v else tx.NUNCA
        self._grupo_ajustes(box, tx.LIMITES, (
            self._fila_ajustes(
                tx.AVISO_PILDORA, tx.AVISO_PILDORA_DET, icono="alarm-symbolic",
                control=self._segmento_num((1, 2, 3), ajustes.leer("llamada_aviso_horas") or "2",
                                           h_txt, horas("llamada_aviso_horas"))),
            self._fila_ajustes(
                tx.MAX_HORAS, tx.MAX_HORAS_DET, icono="media-playback-stop-symbolic",
                control=self._segmento_num((2, 4, 8), ajustes.leer("llamada_max_horas") or "4",
                                           h_txt, horas("llamada_max_horas"))),
        ))
        # Solo con carpeta de Obsidian: _refrescar_obsidian la muestra u oculta.
        fila_c, self._sw_confirmar_cerebro = self._fila_sw(
            tx.CEREBRO_CONF, tx.CEREBRO_CONF_DET2,
            ajustes.confirmar_cerebro(), self._al_confirmar_cerebro,
            icono="object-select-symbolic",
        )
        self._card_confirmar_cerebro = self._grupo_ajustes(box, "", (fila_c,))
        self._card_confirmar_cerebro.set_visible(paths.cerebro_activo())
        return box

    def _ajustes_calendario(self):
        """Página de adentro de Conexiones: qué mostrar, a dónde van las tareas y la cuenta de Google."""
        box = self._ajustes_caja()
        box.append(self._titulo_ajustes(tx.AJUSTES_CAT_CAL, tx.CAL_AJ_SUB, volver="claves"))
        box.append(self._bloque_ajustes_calendario())
        return box

    # --- Conexiones: un bloque por servicio, y una ventanita con los pasos -------------------------

    def _servicios(self):
        """Los cuatro bloques: (tipo, ícono, nombre, para qué sirve, hace falta)."""
        return (
            ("ia", "applications-science-symbolic", tx.CON_IA, tx.CON_IA_DET, True),
            ("groq", "audio-input-microphone-symbolic", tx.CON_GROQ, tx.CON_GROQ_DET, True),
            ("xai", "audio-speakers-symbolic", tx.CON_XAI, tx.CON_XAI_DET, False),
            ("cal", "x-office-calendar-symbolic", tx.CON_CAL, tx.CON_CAL_DET, False),
        )

    def _conexion(self, tipo):
        """Con qué está conectado ese servicio, o '' si falta."""
        try:
            if tipo == "ia":
                p = claves.leer_ia()["proveedor"]
                if not claves.tiene_ia():
                    return ""
                if p == "ollama":
                    return tx.CON_COMPU
                return tx.IA_PROVEEDORES[claves.PROVEEDORES_IA.index(p)].partition(" (")[0]
            if tipo == "groq":
                m = oido.conectado()
                return tx.CON_COMPU if m == "compu" else oido.MOTORES[m][0] if m else ""
            if tipo == "xai":
                natural = claves.voz_natural_conectada()
                if natural and claves.voz_premium_activa():
                    return natural
                return tx.CON_COMPU if self._voz_compu_lista() else ""
            if gcal.logueado():
                return "Google"
            return tx.CON_CAL_LINK if agenda.conectado() else ""
        except Exception:
            return ""

    @staticmethod
    def _voz_compu_lista():
        """La voz gratis de la compu (Piper) está instalada."""
        return estado_sistema.chequear_piper()["estado"] == estado_sistema.OK

    def _ajustes_claves(self):
        box = self._ajustes_caja()
        hay = {t: self._conexion(t) for t, *_r in self._servicios()}
        faltan = sum(1 for t, _i, _n, _d, hace_falta in self._servicios() if hace_falta and not hay[t])
        sub = (tx.CON_TODO if not faltan else tx.CON_FALTA_UNA if faltan == 1
               else tx.CON_FALTAN.format(n=faltan))
        # El «cómo funciona» no ocupa la página: está detrás de un «?» al lado del título.
        cabeza = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(10))
        cabeza.append(self._titulo_ajustes(tx.AJUSTES_CAT_CLAVES, sub))
        cabeza.append(self._ayuda_como_funciona())
        box.append(cabeza)
        if faltan:
            box.append(self._tarjeta_empezar())
        self._botones_conexion = {}
        bloques = [self._bloque_conexion(*s, hay[s[0]]) for s in self._servicios()]
        for i in (0, 2):
            fila = self._par(bloques[i], bloques[i + 1], sep=SEPARACION_BLOQUES)
            fila.set_vexpand(False)   # el texto empuja su botón abajo, pero la fila no se estira
            box.append(fila)
        nota = _lab(tx.CLAVES_SIN_LLAVERO, "meta", wrap=True)
        nota.set_visible(False)

        def mirar_llavero():   # en hilo: el primer sondeo del llavero puede tardar
            try:
                sin = claves.estado_cifrado() == "sin_llavero"
            except Exception:
                return
            if sin:
                GLib.idle_add(lambda: nota.set_visible(True) and False)
        threading.Thread(target=mirar_llavero, daemon=True).start()
        box.append(nota)
        self._grupo_ajustes(box, "", (self._fila_ajustes(
            tx.CON_APRENDE_TIT, tx.CON_APRENDE_DET, icono="lexa-aprende-symbolic",
            control=_boton(tx.CON_VER, "boton-vidrio", lambda: self._ajustes_ir("aprende"))),))
        self._grupo_ajustes(box, tx.CON_NOTAS, (self._fila_obsidian(),))
        self._grupo_ajustes(box, tx.CON_GASTO, (self._fila_presupuesto(),))
        self._grupo_ajustes(box, "", (self._fila_ajustes(
            tx.CON_QUE_ES, tx.CON_QUE_ES_DET, icono="dialog-question-symbolic",
            control=_boton(tx.CON_VER, "boton-vidrio", self._dialogo_que_es_clave)),))
        self._revisar_claves()
        return box

    def _fila_obsidian(self):
        """La carpeta de notas, con cómo elegirla y sacarla."""
        ctl_o = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        ctl_o.set_valign(Gtk.Align.CENTER)
        self._lab_obsidian = Gtk.Label(label="")
        self._lab_obsidian.add_css_class("meta")
        self._lab_obsidian.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        self._lab_obsidian.set_max_width_chars(28)
        ctl_o.append(self._lab_obsidian)
        ctl_o.append(_boton(tx.OBSIDIAN_ELEGIR, "boton-vidrio", self._elegir_obsidian))
        self._btn_obsidian_quitar = _boton(
            tx.OBSIDIAN_QUITAR, "boton-vidrio", self._quitar_obsidian)
        ctl_o.append(self._btn_obsidian_quitar)
        fila_o = self._fila_ajustes(
            tx.OBSIDIAN_CARPETA, tx.OBSIDIAN_CARPETA_DET,
            icono="folder-symbolic", control=ctl_o,
        )
        self._refrescar_obsidian()
        return fila_o

    def _faltan_conexiones(self):
        """Lo que hace falta y todavía no está, en orden."""
        return [t for t, _i, _n, _d, hace_falta in self._servicios() if hace_falta and not self._conexion(t)]

    def _tarjeta_empezar(self):
        """Para quien recién llega: qué hace falta, cuánto cuesta y un solo botón que lo lleva de la mano."""
        card = _tarjeta()
        card.append(_lab(tx.CON_EMPEZAR_TIT, "titulo-bloque"))
        card.append(_lab(tx.CON_EMPEZAR_DET, "meta", wrap=True))
        btn = _boton(tx.CON_EMPEZAR, "boton-principal", self._empezar_gratis)
        btn.set_halign(Gtk.Align.START)
        card.append(btn)
        self._btn_empezar = btn
        return card

    def _empezar_gratis(self):
        faltan = self._faltan_conexiones()
        if faltan:
            return self._abrir_conectar(faltan[0], seguir=True)
        return None

    def _dialogo_que_es_clave(self):
        dlg = Adw.AlertDialog(heading=tx.CON_QUE_ES)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(14))
        col.set_size_request(px(430), -1)
        for titulo, texto in tx.CON_QUE_ES_PARTES:
            parte = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            parte.append(_lab(titulo, "cuerpo"))
            parte.append(_lab(texto, "meta", wrap=True))
            col.append(parte)
        dlg.set_extra_child(col)
        dlg.add_response("cerrar", tx.CON_ENTENDIDO)
        dlg.set_close_response("cerrar")
        dlg.present(self)
        return dlg

    def _problema(self, tipo):
        """'clave', 'saldo', 'limite' o '': qué le pasa a algo que ya está conectado."""
        try:
            if not self._conexion(tipo):
                return ""
            prob = getattr(self, "_claves_mal", {}).get(tipo, "")
            return prob or (claves.estado_cuenta_ia().get("motivo", "") if tipo == "ia" else "")
        except Exception:
            return ""

    def _texto_problema(self, tipo, prob):
        nombre = self._conexion(tipo)
        return {"clave": tx.CON_PROB_CLAVE, "saldo": tx.CON_PROB_SALDO, "limite": tx.CON_PROB_LIMITE}[prob].format(nombre=nombre)

    def _olvidar_problema(self, tipo):
        getattr(self, "_claves_mal", {}).pop(tipo, None)
        if tipo == "ia":
            try:
                claves.olvidar_estado_cuenta()
            except OSError:
                pass

    def _revisar_claves(self, forzar=False):
        """Al abrir Conexiones prueba lo guardado (no gasta nada), como mucho cada 10 minutos: una clave
        borrada o vencida se ve acá, y no recién cuando Lexa no contesta."""
        ahora = time.monotonic()
        if not forzar and (paths.es_test() or ahora - getattr(self, "_claves_vistas", -1e9) < 600):
            return
        self._claves_vistas = ahora

        def trabajo():
            mal = {}
            for tipo in ("ia", "groq", "xai"):
                try:
                    r = claves.probar_guardada(tipo)
                except Exception:
                    continue
                if r in (claves.INVALIDA, claves.SIN_SALDO):
                    mal[tipo] = "clave" if r == claves.INVALIDA else "saldo"

            def listo():
                if mal != getattr(self, "_claves_mal", {}):
                    self._claves_mal = mal
                    self._refrescar_conexiones()
                return False
            GLib.idle_add(listo)
        threading.Thread(target=trabajo, daemon=True).start()

    def _bloque_conexion(self, tipo, icono, nombre, detalle, hace_falta, con):
        card = _tarjeta()
        card.add_css_class("bloque-conexion")
        arriba = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        img = Gtk.Image.new_from_icon_name(icono)
        img.add_css_class("fila-ajustes-icono")
        img.set_pixel_size(px(22))
        img.set_halign(Gtk.Align.START)
        img.set_hexpand(True)
        arriba.append(img)
        punto = Gtk.Box()
        punto.add_css_class("punto-estado")
        prob = self._problema(tipo)
        if prob:
            punto.add_css_class("amarillo" if prob == "limite" else "rojo")
        elif con:
            punto.add_css_class("verde")
        elif hace_falta:
            punto.add_css_class("amarillo")
        punto.set_valign(Gtk.Align.CENTER)
        arriba.append(punto)
        estado = self._estado_conexion(con, prob, hace_falta)
        arriba.append(_lab(estado, "estado-conexion"))
        card.append(arriba)
        card.append(_lab(nombre, "titulo-bloque"))
        det = _lab(self._texto_problema(tipo, prob) if prob else detalle, "meta", wrap=True)
        det.set_vexpand(True)
        det.set_valign(Gtk.Align.START)
        card.append(det)
        arreglar = prob in ("clave", "saldo")
        btn = _boton(tx.ARREGLAR if arreglar else tx.CON_CAMBIAR if con else tx.CAL_WIZ_CONECTAR,
                     "boton-principal" if arreglar else "boton-vidrio",
                     lambda: self._abrir_conectar(tipo))
        btn.set_valign(Gtk.Align.END)
        # Cuatro botones dicen lo mismo: el lector de pantalla necesita saber de cuál es cada uno.
        try:
            btn.update_property([Gtk.AccessibleProperty.LABEL], [f"{btn.get_label()}: {nombre}. {estado}"])
        except Exception:
            pass
        card.append(btn)
        self._botones_conexion[tipo] = btn
        return card

    def _estado_conexion(self, con, prob, hace_falta):
        if prob:
            return {"clave": tx.CON_EST_CLAVE, "saldo": tx.CON_EST_SALDO, "limite": tx.CON_EST_LIMITE}[prob]
        return tx.CON_CONECTADO.format(con=con) if con else tx.CON_FALTA if hace_falta else tx.CON_OPCIONAL

    def _paso_conectar(self, n, titulo, *hijos):
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(12))
        num = Gtk.Label(label=str(n))
        num.add_css_class("paso-num")
        num.set_valign(Gtk.Align.START)
        fila.append(num)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(8))
        col.set_hexpand(True)
        col.append(_lab(titulo, "cuerpo", wrap=True))
        for h in hijos:
            col.append(h)
        fila.append(col)
        return fila

    def _opciones_conectar(self, tipo):
        """{id: (nombre, dato corto, explicación, pasos, url)}. Los pasos salen de la ayuda «?» de siempre."""
        def de_ayuda(texto):
            intro, _s, lista = texto.partition("\n\n")
            pasos = [l.partition(". ")[2] for l in lista.splitlines() if l.strip()]
            return intro, pasos[:-1] if len(pasos) > 1 else pasos   # el último es «pegala en Lexa»: tiene su propio paso
        if tipo == "cal":
            return {
                "google": ("Google", "", "", tx.CAL_PASOS_GOOGLE, tx.CAL_URL_GCAL),
                "outlook": ("Outlook", "", "", tx.CAL_PASOS_OUTLOOK, "https://outlook.live.com/calendar/0/options/calendar/SharedCalendars"),
                "icloud": ("iCloud", "", "", tx.CAL_PASOS_ICLOUD, "https://www.icloud.com/calendar"),
                "otro": (tx.CAL_OTRO, "", "", tx.CAL_PASOS_OTRO, ""),
            }
        compu = {"compu": (tx.CON_COMPU, "", "", (), "")}      # sin clave: ver _pasos_compu
        if tipo == "groq":
            return {"groq": ("Groq", "", *de_ayuda(tx.CLAVE_PASOS_GROQ), arranque.URL_CLAVE_GROQ),
                    "openai": ("OpenAI", "", *de_ayuda(tx.CLAVE_PASOS_OPENAI), claves.URL_CLAVE_IA["openai"]),
                    "eleven": ("ElevenLabs", "", *de_ayuda(tx.OIDO_PASOS_ELEVEN), claves.URL_CLAVE_ELEVEN), **compu}
        if tipo == "xai":
            return {"xai": ("xAI", "", *de_ayuda(tx.CLAVE_PASOS_XAI), arranque.URL_CLAVE_XAI),
                    "eleven": ("ElevenLabs", "", *de_ayuda(tx.CLAVE_PASOS_ELEVEN), claves.URL_CLAVE_ELEVEN), **compu}
        # Solo el nombre, sin «recomendada» ni «muy buena calidad»: Lexa no empuja hacia ninguna.
        textos = {"gemini": (tx.CLAVE_PASOS_GEMINI, ""),
                  "openai": (tx.CLAVE_PASOS_OPENAI, ""),
                  "anthropic": (tx.CLAVE_PASOS_CLAUDE, ""),
                  "openrouter": (tx.CLAVE_PASOS_OPENROUTER, "")}
        return {**{p: (tx.IA_PROVEEDORES[claves.PROVEEDORES_IA.index(p)], dato, *de_ayuda(ayuda), claves.URL_CLAVE_IA[p])
                   for p, (ayuda, dato) in textos.items()}, **compu}

    def _opcion_en_uso(self, tipo):
        """Cuál de las opciones de ese servicio está andando ahora, o ''."""
        if tipo == "cal" or not self._conexion(tipo):
            return ""
        if tipo == "groq":
            return oido.conectado()
        if tipo == "xai":
            return (claves.motor_en_uso() if claves.voz_premium_activa() else "") or "compu"
        p = claves.leer_ia()["proveedor"]
        return "compu" if p == "ollama" else p

    def _clave_a_mano(self, tipo, op):
        """La clave de ese servicio que Lexa ya tiene (de otro bloque, o de antes): no hace falta pegarla de nuevo."""
        try:
            if tipo == "groq":
                return oido.clave(op)
            if tipo == "xai":
                return claves._valor_env(claves.xai_env_path(), claves.MOTORES_VOZ[op][1]) or (oido.clave(op) if op == "eleven" else "")
            return oido.clave("openai") if op == "openai" else ""
        except Exception:
            return ""

    def _pasos_compu(self, tipo, n, decir, listo):
        """«Tu compu»: sin clave. Qué gana la persona, qué falta (si falta algo) y un solo botón."""
        det = {"ia": tx.COMPU_IA_DET, "groq": tx.COMPU_OIDO_DET, "xai": tx.COMPU_VOZ_DET}[tipo]
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(8))
        paso = self._paso_conectar(n, tx.CON_COMPU, _lab(det, "meta", wrap=True), caja)

        def boton(texto, accion):
            b = _boton(texto, "boton-principal", accion)
            b.set_halign(Gtk.Align.START)
            caja.append(b)
            return b

        def guardar(fn):
            try:
                fn()
            except Exception as err:
                decir(error_humano(err), True)
                return
            listo(tx.CON_LISTO.format(nombre=tx.CON_COMPU))

        def bajar():
            """Baja lo que falta y, si salió bien, la deja elegida."""
            b.set_sensitive(False)
            decir(tx.COMPU_BAJANDO)

            def trabajo():
                ok, msg = arreglar.ejecutar("modelo_local")

                def fin():
                    b.set_sensitive(True)
                    if ok:
                        guardar(lambda: oido.usar("compu"))
                    else:
                        decir(msg, True)
                    return False
                GLib.idle_add(fin)
            threading.Thread(target=trabajo, daemon=True).start()

        def falta(texto):
            caja.append(_lab(texto, "meta", wrap=True))
            if not self._en_guia():
                boton(tx.COMPU_IR_ESTADO, self._ir_a_estado)

        if tipo == "ia":
            self._elegir_ollama(caja, boton, guardar)
        elif tipo == "xai":
            if self._voz_compu_lista():
                boton(tx.COMPU_USAR, lambda: guardar(lambda: claves.poner_voz_premium(False)))
            else:
                falta(tx.COMPU_SIN_VOZ)
        else:
            est = oido.local_estado()
            if est == "ok":
                boton(tx.COMPU_USAR, lambda: guardar(lambda: oido.usar("compu")))
            elif est == "sin_modelo":
                b = boton(tx.COMPU_BAJAR_OIDO, bajar)
            else:
                falta(tx.COMPU_SIN_DICTADO)
        return paso

    def _elegir_ollama(self, caja, boton, guardar):
        """Busca Ollama sola: si está, se elige el modelo; si no, cómo instalarlo y «Buscar de nuevo»."""
        self._vaciar(caja)
        caja.append(_lab(tx.OLLAMA_BUSCANDO, "meta"))

        def mostrar(modelos):
            self._vaciar(caja)
            if not modelos:
                cerrado = modelos is None
                caja.append(_lab(tx.OLLAMA_CERRADO if cerrado else tx.OLLAMA_SIN_MODELO, "meta", wrap=True))
                fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(8))
                fila.append(_boton(tx.CON_ABRIR.format(nombre="Ollama"), "boton-vidrio", lambda: self._abrir_web(
                    "https://ollama.com/download" if cerrado else "https://ollama.com/search")))
                fila.append(_boton(tx.OLLAMA_BUSCAR, "boton-principal", lambda: self._elegir_ollama(caja, boton, guardar)))
                caja.append(fila)
                return False
            combo = Gtk.DropDown.new_from_strings(modelos)
            combo.add_css_class("combo-vidrio")
            actual = claves.leer_ia()
            if actual["proveedor"] == "ollama" and actual["modelo"] in modelos:
                combo.set_selected(modelos.index(actual["modelo"]))
            caja.append(_lab(tx.OLLAMA_MODELO, "meta"))
            caja.append(combo)
            boton(tx.COMPU_USAR, lambda: guardar(
                lambda: claves.guardar_ia("ollama", "", modelos[combo.get_selected()], claves.URL_DEFECTO_LOCAL)))
            return False
        threading.Thread(target=lambda: GLib.idle_add(mostrar, oido.modelos_ollama()), daemon=True).start()

    def _ir_a_estado(self):
        """Cierra la ventanita y lleva a donde se instala lo que falta."""
        dlg = getattr(self, "_dlg_conectar", None)
        if dlg is not None:
            dlg.force_close()
        self._ajustes_ir("sistema")

    def _cuerpo_conectar(self, tipo, al_ok=None, elegida=""):
        """Los pasos para conectar un servicio: elegir, abrir la página y pegar. Al pegar se prueba sola."""
        opciones = self._opciones_conectar(tipo)
        cal = tipo == "cal"
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(16))
        caja.set_size_request(px(430), -1)
        varias = len(opciones) > 1
        st = {"op": "" if varias else next(iter(opciones)), "ocupado": False, "largo": 0, "reloj": 0}
        en_uso = self._opcion_en_uso(tipo)
        if en_uso in opciones:
            st["op"] = en_uso
        elif elegida in opciones:
            st["op"] = elegida
        botones = {}
        pasos = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(16))
        entry = self._entry_secreto(tx.CON_PEGA_LINK if cal else tx.IA_CAMPO_CLAVE)
        estado = _lab(tx.CON_CAL_SOLA if cal else tx.CON_SE_PRUEBA, "meta", wrap=True)
        btn = _boton(tx.CAL_WIZ_CONECTAR, "boton-principal", lambda: conectar())
        btn.set_visible(False)      # con «Pegar» alcanza; aparece si alguien escribe la clave a mano
        campo = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(8))
        campo.append(entry)
        btn_pegar = _boton(tx.CON_PEGAR, "boton-principal", lambda: pegar())
        campo.append(btn_pegar)

        def decir(msg, mal=False):
            estado.set_texto(msg)
            (estado.add_css_class if mal else estado.remove_css_class)("estado-mal")

        def pegar():
            def leido(portapapeles, res):
                try:
                    texto = portapapeles.read_text_finish(res)
                except Exception:
                    texto = None
                recibir(texto)
            self.get_clipboard().read_text_async(None, leido)

        def recibir(texto):
            if st["ocupado"]:
                return
            if not (texto or "").strip():
                decir(tx.CON_NADA_LINK if cal else tx.CON_NADA_COPIADO, True)
                return
            entry.set_text(texto.strip())
            conectar()

        def listo_compu(msg):
            self._olvidar_problema(tipo)
            decir(msg)
            self.aviso(msg, check=True)
            if al_ok is not None:
                al_ok()

        def pintar(pegar_otra=False):
            """pegar_otra: mostrar el campo aunque Lexa ya tenga una clave de ese servicio."""
            for op, b in botones.items():
                (b.add_css_class if op == st["op"] else b.remove_css_class)("elegida")
            for w in (campo, estado, btn):
                if w.get_parent() is not None:
                    w.get_parent().remove(w)
            self._vaciar(pasos)
            if not st["op"]:
                return
            if st["op"] == "compu":
                pasos.append(self._pasos_compu(tipo, 2, decir, listo_compu))
                pasos.append(estado)
                return
            a_mano = "" if cal or pegar_otra or st["op"] == en_uso else self._clave_a_mano(tipo, st["op"])
            if a_mano:
                fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(8))
                fila.append(_boton(tx.CON_USAR_ESA, "boton-principal", lambda: recibir(a_mano)))
                fila.append(_boton(tx.CON_OTRA_CLAVE, "boton-vidrio", lambda: pintar(True)))
                pasos.append(self._paso_conectar(2, tx.CON_YA_TENES.format(nombre=opciones[st["op"]][0]), fila, estado))
                return
            nombre, _dato, intro, lista, url = opciones[st["op"]]
            n = 2 if varias else 1
            if not cal:
                entry.set_placeholder_text(tx.CON_CLAVE_DE.format(nombre=nombre))   # la clave que se pide es la de ese
            hijos = [_lab(f"• {p}", "meta", wrap=True) for p in lista]
            if intro:
                hijos.insert(0, _lab(intro, "meta", wrap=True))
            abrir = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(8))
            if url:
                abrir.append(_boton(tx.CON_ABRIR.format(nombre=nombre), "boton-vidrio", lambda: self._abrir_web(url)))
            pago = claves.URL_SALDO.get(st["op"])
            if pago:
                abrir.append(_boton(tx.CON_CARGAR_SALDO, "boton-vidrio", lambda: self._abrir_web(pago)))
            if abrir.get_first_child() is not None:
                hijos.append(abrir)
            pasos.append(self._paso_conectar(
                n, (tx.CAL_PASO_OTRO if st["op"] == "otro" else tx.CON_PASO_LINK if cal else tx.CON_PASO_CLAVE).format(nombre=nombre), *hijos))
            pasos.append(self._paso_conectar(
                n + 1, tx.CON_PASO_PEGAR_LINK if cal else tx.CON_PASO_PEGAR, campo, estado, btn))

        def elegir(op):
            if st["ocupado"] or op == st["op"]:
                return
            st["op"] = op
            decir("" if op == "compu" else tx.CON_CAL_SOLA if cal else tx.CON_SE_PRUEBA)
            pintar()

        def probar(op, valor):
            """(ok, mensaje). Corre en un hilo: usa la red."""
            nombre = opciones[op][0]
            if cal:
                ok, msg, _n = (agenda.probar_otro if op == "otro" else agenda.probar_url)(valor)
                return ok, msg
            if tipo == "ia":
                r = claves.probar_ia(op, valor, "")
                if r in claves.SIRVEN:
                    previa = claves.leer_ia()
                    claves.guardar_ia(op, valor, previa["modelo"] if previa["proveedor"] == op else "", "")
            else:
                r = arranque.probar_clave(op, valor) if tipo == "xai" or op == "groq" else oido.probar(op, valor)
                if r in claves.SIRVEN and tipo == "groq":
                    oido.usar(op, valor)
                elif r in claves.SIRVEN:
                    (claves.guardar_eleven if op == "eleven" else claves.guardar_xai)(valor)
                    claves.poner_voz_premium(True, motor=op)
            if r == claves.SIN_SALDO:
                return True, tx.CON_LISTO_SALDO.format(nombre=nombre)
            return (True, tx.CON_LISTO.format(nombre=nombre)) if r in claves.SIRVEN else (False, self._msg_clave_mal(r))

        def objecion(valor):
            """Lo que se ve mal sin preguntarle a nadie: la clave de otro servicio o una copiada a medias."""
            if cal:
                return ""
            if claves.parece_recortada(valor):
                return tx.CON_RECORTADA
            de = claves.servicio_de(valor)
            donde = {"groq": ("Groq", tx.CON_GROQ), "xai": ("xAI", tx.CON_XAI), "eleven": ("ElevenLabs", tx.CON_XAI)}.get(de)
            if donde is None and de:
                donde = (tx.IA_PROVEEDORES[claves.PROVEEDORES_IA.index(de)], tx.CON_IA)
            if donde and de not in opciones:
                return tx.CON_ES_DE_OTRO.format(nombre=donde[0], bloque=donde[1])
            if " " in valor or len(valor) < 16:
                return tx.CON_NO_PARECE
            return ""

        def conectar():
            crudo = (entry.get_text() or "").strip()
            valor = crudo if cal else claves.limpiar_pegado(crudo)
            if st["ocupado"]:
                return
            if st["reloj"]:
                GLib.source_remove(st["reloj"])
                st["reloj"] = 0
            if not valor:
                decir(tx.CON_PEGA_LINK if cal else tx.CLAVES_FALTA)
                entry.grab_focus()
                return
            # Una frase entera copiada por error: limpiar_pegado le saca los espacios, así que se mira lo crudo.
            pero = objecion(crudo if len(crudo.split()) > 3 else valor)
            if pero:
                decir(pero, True)
                return
            op = st["op"]
            st["ocupado"] = True
            decir(tx.CLAVES_PROBANDO)
            btn_pegar.set_sensitive(False)
            btn.set_sensitive(False)
            entry.set_sensitive(False)

            def trabajo():
                try:
                    ok, msg = probar(op, valor)
                except Exception as err:
                    ok, msg = False, error_humano(err)

                def listo():
                    st["ocupado"] = False
                    btn.set_sensitive(True)
                    btn_pegar.set_sensitive(True)
                    entry.set_sensitive(True)
                    if ok:
                        entry.set_text("")
                        self._olvidar_problema(tipo)
                    decir(msg, not ok)
                    self.aviso(msg, check=ok)
                    if ok and al_ok is not None:
                        al_ok()
                    return False
                GLib.idle_add(listo)
            threading.Thread(target=trabajo, daemon=True).start()

        def al_escribir(e):
            texto = (e.get_text() or "").strip()
            btn.set_visible(bool(texto))
            pegado = len(texto) - st["largo"] >= 12      # entró de golpe: es un pegado, no alguien tipeando
            st["largo"] = len(texto)
            if not cal:
                d = claves.servicio_de(claves.limpiar_pegado(texto))
                if d in opciones and d != st["op"]:
                    st["op"] = d
                    GLib.idle_add(lambda: pintar(True) and False)
            if st["reloj"]:
                GLib.source_remove(st["reloj"])
                st["reloj"] = 0
            if pegado:
                def ya():
                    st["reloj"] = 0
                    if e.get_root() is not None or paths.es_test():
                        conectar()
                    return False
                st["reloj"] = GLib.timeout_add(350, ya)

        entry.connect("changed", al_escribir)
        entry.connect("activate", lambda *_: conectar())
        if cal:
            # Copiás el link en el navegador, volvés a Lexa y se conecta sola: sin buscar dónde pegarlo.
            def al_volver(win, _p):
                if caja.get_root() is None:
                    win.disconnect(st["volver"])
                    return
                if not win.is_active() or st["ocupado"] or (entry.get_text() or "").strip():
                    return

                def leido(portapapeles, res):
                    try:
                        texto = (portapapeles.read_text_finish(res) or "").strip()
                    except Exception:
                        return
                    if agenda.parece_link_calendario(texto) and texto != st.get("visto"):
                        st["visto"] = texto        # un link que ya falló no se reintenta cada vez que volvés
                        recibir(texto)
                self.get_clipboard().read_text_async(None, leido)
            st["volver"] = self.connect("notify::is-active", al_volver)
        if varias:
            grilla = Gtk.Grid(column_homogeneous=True, column_spacing=px(8), row_spacing=px(8))
            for i, (op, (nombre, dato, *_r)) in enumerate(opciones.items()):
                b = _boton("", "boton-vidrio opcion-ia", lambda o=op: elegir(o))
                col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
                col.set_valign(Gtk.Align.CENTER)
                tit_op = _lab(nombre, "cuerpo")
                tit_op.set_halign(Gtk.Align.CENTER)
                col.append(tit_op)
                if dato:
                    col.append(_lab(dato, "meta"))
                b.set_child(col)
                b.set_halign(Gtk.Align.FILL)
                b.set_hexpand(True)
                try:
                    b.update_property([Gtk.AccessibleProperty.LABEL], [f"{nombre}. {dato}" if dato else nombre])
                except Exception:
                    pass
                botones[op] = b
                ancho = 3 if len(opciones) in (3, 5, 6) else 2
                grilla.attach(b, i % ancho, i // ancho, 1, 1)
            caja.append(self._paso_conectar(1, tx.CON_PASO_CAL if cal else tx.CON_PASO_VOZ if tipo == "xai" else tx.CON_PASO_OIDO if tipo == "groq" else tx.CON_PASO_IA, grilla))
        caja.append(pasos)
        pintar()
        self._conectar = {"recibir": recibir, "pegar": btn_pegar, "entry": entry, "btn": btn, "estado": estado, "opciones": botones, "st": st}
        return caja

    def _abrir_conectar(self, tipo, seguir=False):
        """Ventanita para conectar, cambiar o desconectar un servicio. Con seguir, al terminar pasa sola
        a lo próximo que falte (así «Empezar gratis» deja todo andando)."""
        if tipo == "cal" and gcal.logueado():
            self._ajustes_ir("calendario")        # con cuenta de Google se maneja desde su página
            return None
        servicio = next(s for s in self._servicios() if s[0] == tipo)
        hecho = {"cambio": False}
        prob = self._problema(tipo)
        dlg = Adw.AlertDialog(heading=servicio[2], body=self._texto_problema(tipo, prob) if prob else servicio[3])

        def quedo():
            """Anduvo: se lee «conectado» un momento y se cierra sola."""
            hecho["cambio"] = True
            GLib.timeout_add(1400, lambda: dlg.close() and False)

        dlg.set_extra_child(self._cuerpo_conectar(tipo, al_ok=quedo, elegida={"ia": "gemini", "groq": "groq"}.get(tipo, "") if seguir else ""))
        self._dlg_conectar = dlg
        en_guia = self._en_guia()
        if tipo == "cal" and not en_guia:
            dlg.add_response("mas", tx.CON_CAL_MAS)
        if self._conexion(tipo) and not (tipo == "xai" and self._opcion_en_uso("xai") == "compu"):   # la voz de la compu está siempre
            dlg.add_response("quitar", tx.CON_DESCONECTAR)
            dlg.set_response_appearance("quitar", Adw.ResponseAppearance.DESTRUCTIVE)
        if prob in ("saldo", "limite"):
            dlg.add_response("ya", tx.CON_YA_CARGUE if prob == "saldo" else tx.CON_ENTENDIDO)
        dlg.add_response("cerrar", tx.CON_DESPUES if seguir else tx.BTN_CERRAR)
        dlg.set_close_response("cerrar")

        def fin(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                r = "cerrar"
            if r == "ya":
                self._olvidar_problema(tipo)
            if hecho["cambio"] or r == "ya":
                self._refrescar_conexiones(tipo)
                if tipo == "cal" and self._pagina == "agenda":
                    self._recargar()        # se conectó desde la Agenda: que aparezcan los eventos
            if hecho["cambio"] and seguir:
                faltan = self._faltan_conexiones()
                if faltan:
                    GLib.timeout_add(350, lambda: self._abrir_conectar(faltan[0], seguir=True) and False)
                else:
                    self.aviso(tx.CON_TODO_LISTO, check=True)
            elif r == "quitar":
                self._confirmar_desconectar(tipo, servicio[2])
            elif r == "mas":
                self._ajustes_ir("calendario")

        dlg.choose(self, None, fin)
        return dlg

    def _confirmar_desconectar(self, tipo, nombre):
        dlg = Adw.AlertDialog(heading=tx.CON_QUITAR_TIT.format(nombre=nombre),
                              body=tx.CON_QUITAR_CAL if tipo == "cal" else tx.CON_QUITAR_CLAVE)
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("quitar", tx.CON_DESCONECTAR)
        dlg.set_response_appearance("quitar", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_close_response("cancel")
        dlg.set_default_response("cancel")

        def fin(d, res):
            try:
                if d.choose_finish(res) != "quitar":
                    return
            except Exception:
                return
            self._desconectar(tipo)

        dlg.choose(self, None, fin)

    def _desconectar(self, tipo):
        antes = self._conexion(tipo)
        try:
            if tipo == "cal":
                agenda.guardar_url_secreta("")
            else:
                {"ia": claves.quitar_ia, "groq": oido.quitar, "xai": claves.quitar_xai}[tipo]()
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self._olvidar_problema(tipo)
        ahora = self._conexion(tipo)
        if tipo != "cal" and ahora and ahora != antes:      # queda otro andando: Groq, o la voz de la compu
            self.aviso(tx.CON_QUEDA.format(nombre=ahora), check=True)
        else:                # si sigue el mismo, por ejemplo, la clave viene de una variable del sistema
            self.aviso(tx.CON_SIGUE if ahora else tx.CON_DESCONECTADO, check=not ahora)
        self._refrescar_conexiones(tipo)

    def _refrescar_conexiones(self, tipo=None):
        """Vuelve a armar las páginas que muestran si algo está conectado, sin perder el foco."""
        if self._en_guia():
            self._pintar_arranque()
        if getattr(self, "_ajustes_rearmar", None) is None:     # todavía no se abrió Ajustes
            return
        foco = self.get_focus()
        if foco is not None and foco.is_ancestor(self._ajustes_stack):
            self.set_focus(None)    # se va a borrar: que GTK no elija otro (caía en el menú y cambiaba de página)
        for clave in ("claves", "dictado", "lexa_voz", "privacidad", "sistema", "calendario"):
            self._ajustes_rearmar(clave)
        btn = getattr(self, "_botones_conexion", {}).get(tipo)
        if btn is not None and self._pestana.get("ajustes") == "claves":
            GLib.idle_add(lambda: btn.grab_focus() and False)

    def _fila_presupuesto(self):
        """Tope mensual de la API (USD) y cuánto se gastó este mes."""
        pres = presupuesto.leer()

        def guardar(v):
            try:
                presupuesto.guardar(f"{v:g}")
            except Exception as err:
                self.aviso(str(err) if isinstance(err, ValueError) else error_humano(err))
                return False
            self.aviso(tx.PRESU_GUARDADO.format(v=f"{v:g}"), check=True)

        control = acomodo.fila(sep=px(8))
        control.append(self._segmento_num((5, 10, 20), pres["presupuesto"], lambda v: f"{v:g} USD", guardar))
        control.append(acomodo.marcar(
            _boton(tx.PRESU_OTRO, "boton-vidrio", lambda: self._dialogo_tope(pres["presupuesto"])), acomodo.BAJA))
        return self._fila_ajustes(
            tx.PRESU_API,
            tx.PRESU_LLEVAS.format(usd=formatear_usd(pres['gastado'], 2)),
            icono="security-high-symbolic",
            control=control,
        )

    def _dialogo_tope(self, actual):
        """Un tope que no está entre los de la lista: se escribe el monto."""
        dlg = Adw.AlertDialog(heading=tx.PRESU_OTRO_TIT, body=tx.PRESU_OTRO_DET)
        campo = Gtk.Entry()
        campo.set_input_purpose(Gtk.InputPurpose.NUMBER)
        campo.set_placeholder_text(tx.PRESU_OTRO_CAMPO)
        campo.set_text(f"{float(actual):g}")
        campo.set_size_request(px(220), -1)
        dlg.set_extra_child(campo)
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("guardar", tx.BTN_GUARDAR)
        dlg.set_response_appearance("guardar", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_close_response("cancel")
        dlg.set_default_response("guardar")
        campo.set_activates_default(True)

        def fin(d, res):
            try:
                if d.choose_finish(res) != "guardar":
                    return
            except Exception:
                return
            self._guardar_tope(campo.get_text())

        dlg.choose(self, None, fin)
        self._dlg_tope = {"dlg": dlg, "campo": campo}
        return dlg

    def _guardar_tope(self, texto):
        try:
            v = presupuesto.guardar(texto)
        except Exception as err:
            self.aviso(str(err) if isinstance(err, ValueError) else error_humano(err))
            return False
        self.aviso(tx.PRESU_GUARDADO.format(v=f"{v:g}"), check=True)
        self._refrescar_conexiones("ia")     # el monto nuevo aparece como una opción más, ya elegida
        return True

    def _ajustes_atajos(self):
        """Todas las teclas a la vista: las que se pueden cambiar son botones; las fijas, texto."""
        box = self._ajustes_caja()
        box.append(self._titulo_ajustes(tx.AJUSTES_CAT_ATAJOS, tx.ATAJOS_SUB))
        self._btn_tecla_lexa = self._boton_keycap(tecla_lexa.etiqueta(), self._cambiar_tecla_lexa)
        self._btn_tecla_dictar = self._boton_keycap(arranque.teclas_dictado()[0], self._cambiar_tecla_dictar)

        def fija(tecla):
            return _lab(self._keycap_label(tecla), "meta")
        fijas = {desc: tecla for tecla, desc in lexa.ATAJOS}
        self._grupo_ajustes(box, "", (
            self._fila_ajustes(tx.ATAJO_HABLAR, tx.ATAJO_HABLAR_DET,
                               icono="audio-input-microphone-symbolic", control=self._btn_tecla_lexa),
            self._fila_ajustes(tx.ATAJO_DICTAR, tx.ATAJO_DICTAR_DET,
                               icono="document-edit-symbolic", control=self._btn_tecla_dictar),
            self._fila_ajustes(tx.MANOS_LIBRES, tx.MANOS_LIBRES_DET2,
                               icono="input-touchpad-symbolic", control=_lab(fijas[tx.MANOS_LIBRES], "meta")),
            self._fila_ajustes(tx.BTN_CANCELAR, "", icono="edit-undo-symbolic", control=fija("Esc")),
        ))
        self._grupo_ajustes(box, tx.ATAJOS_GLOBALES, (
            self._fila_ajustes(tx.AT_MODO_COMANDO, tx.ATAJO_COMANDO_DET,
                               icono="document-send-symbolic", control=fija(fijas[tx.AT_MODO_COMANDO])),
            self._fila_ajustes(tx.AT_HISTORIAL, "", icono="document-open-recent-symbolic",
                               control=fija(fijas[tx.AT_HISTORIAL_CORTO])),
        ))
        mapa = atajos.mapa_actual()
        filas = []
        for clave, tecla_def, desc in atajos.EDITABLES:
            btn = self._boton_keycap(mapa.get(clave) or tecla_def, lambda c=clave: self._capturar_atajo_keycap(c))
            btn._atajo_clave = clave
            filas.append(self._fila_ajustes(desc, "", icono="input-keyboard-symbolic", control=btn))
        self._atajos_card = self._grupo_ajustes(box, tx.ATAJOS_TAREAS, filas)
        return box

    def _ajustes_privacidad(self):
        box = self._ajustes_caja()
        box.append(self._titulo_ajustes(tx.AJUSTES_CAT_PRIV, tx.PRIV_SUB))
        # Lo que anda en la compu no sale.
        ia, oye = ("" if c == tx.CON_COMPU else c for c in (self._conexion("ia"), self._conexion("groq")))
        xai = claves.voz_natural_conectada()

        def fila(titulo, det, estado, icono):
            return self._fila_ajustes(titulo, det, icono=icono, control=_lab(estado, "estado-conexion"))
        filas = [
            fila(tx.PRIV_VOZ, tx.PRIV_VOZ_DET, tx.PRIV_SALE.format(a=oye) if oye else tx.PRIV_NO_SALE,
                 "audio-input-microphone-symbolic"),
            fila(tx.PRIV_TEXTO, tx.PRIV_TEXTO_DET, tx.PRIV_SALE.format(a=ia) if ia else tx.PRIV_NO_SALE,
                 "document-send-symbolic"),
            fila(tx.PRIV_PEDIDO, tx.PRIV_PEDIDO_DET, tx.PRIV_SI_PEDIS, "computer-symbolic"),
        ]
        if xai:
            filas.append(fila(tx.CON_XAI, tx.PRIV_XAI_DET,
                              tx.PRIV_SALE.format(a=xai) if claves.voz_premium_activa() else tx.PRIV_NO_SALE,
                              "audio-speakers-symbolic"))
        filas.append(fila(tx.PRIV_VERSION, tx.PRIV_VERSION_DET,
                          tx.PRIV_SALE.format(a="GitHub") if ajustes.avisar_actualizacion() else tx.PRIV_NO_SALE,
                          "view-refresh-symbolic"))
        self._grupo_ajustes(box, "", filas)
        self._grupo_ajustes(box, tx.PRIV_BORRAR, (
            self._fila_ajustes(
                tx.MEMORIA_TIT, tx.PRIV_APRENDE_DET, icono="user-info-symbolic",
                control=_boton(tx.ABRIR, "boton-vidrio", lambda: self._ajustes_ir("aprende"))),
            self._fila_ajustes(
                tx.AJUSTES_CAT_PAPELERA, tx.PAPELERA_SUB.format(n=papelera.dias_retencion()),
                icono="edit-undo-symbolic",
                control=_boton(tx.ABRIR, "boton-vidrio", lambda: self._ajustes_ir("papelera"))),
            self._fila_ajustes(
                tx.BORRAR_DATOS, tx.BORRAR_DATOS_DET2, icono="user-trash-symbolic",
                control=_boton(tx.BORRAR_DATOS, "boton-vidrio boton-peligro", self._confirmar_borrar_datos)),
        ))
        return box

    def _ajustes_aprende(self):
        """Todo lo que Lexa aprendió sola, junto y con cómo borrarlo."""
        box = self._ajustes_caja()
        box.append(self._titulo_ajustes(tx.AJUSTES_CAT_APRENDE, tx.APRENDE_SUB))
        self._caja_memoria, self._caja_corrigio, self._caja_palabras = (_tarjeta() for _ in range(3))
        for caja in (self._caja_memoria, self._caja_corrigio, self._caja_palabras):
            caja.add_css_class("grupo-ajustes")   # mismo aire arriba y abajo que los demás grupos
            box.append(caja)
        self._llenar_memoria()
        self._llenar_corregido(None)
        self._cargar_corregido()
        self._llenar_palabras()
        self._grupo_ajustes(box, tx.APRENDE_ENSENAR, (self._fila_ajustes(
            tx.TITULO_PAGINA["diccionario"], tx.DICC_AJ_DET, icono="document-edit-symbolic",
            control=_boton(tx.ABRIR, "boton-vidrio", lambda: self.mostrar("dictado", pestana="diccionario"))),))
        box.append(_lab(tx.APRENDE_PIE, "meta", wrap=True))
        return box

    def _llenar_aprendido(self, caja, titulo, detalle, icono, vacio, filas, control=None):
        """Una tarjeta con lo aprendido. filas: (texto, detalle, botón, acción)."""
        self._vaciar(caja)
        caja.append(self._fila_ajustes(titulo, detalle, icono=icono, control=control))
        if not filas:
            nada = _lab(vacio, "meta", wrap=True)
            nada.set_margin_start(px(33))    # empieza donde el título de la fila, no bajo el ícono
            nada.set_margin_bottom(px(13))
            caja.append(nada)
        for texto, det, rotulo, accion in filas:
            caja.append(_sep())
            caja.append(self._fila_ajustes(texto, det, control=_boton(rotulo, "boton-vidrio", accion)))

    def _llenar_corregido(self, cambios):
        """cambios None: todavía se está leyendo."""
        filas = [(tx.AHORA_ES.format(mala=c.get("mala"), buena=c.get("buena")) if c.get("tipo") == "correccion"
                  else tx.OLVIDO_FRASE.format(frase=c.get("frase")), c.get("motivo") or "", tx.LEXA_REPASO_DESHACER,
                  lambda cid=c.get("id"): self._deshacer_corregido(cid)) for c in cambios or ()]
        self._llenar_aprendido(self._caja_corrigio, tx.APRENDE_CORRIGIO, tx.APRENDE_CORRIGIO_DET, "view-refresh-symbolic",
                               tx.LEXA_REPASO_VACIO if cambios is not None else tx.APRENDE_LEYENDO, filas)

    def _cargar_corregido(self):
        caja = self._caja_corrigio

        def fin(cambios):
            if caja is self._caja_corrigio:       # la página pudo rearmarse mientras leía
                self._llenar_corregido(cambios)
            return False
        threading.Thread(target=lambda: GLib.idle_add(fin, lexa.repaso_cambios(8)), daemon=True).start()

    def _deshacer_corregido(self, cid):
        def fin(ok):
            self.aviso(tx.LISTO_DESHICE if ok else tx.NO_PUDE, check=ok)
            self._cargar_corregido()
            return False
        threading.Thread(target=lambda: GLib.idle_add(fin, lexa.repaso_deshacer(cid)), daemon=True).start()

    def _llenar_palabras(self):
        def borrar(p):
            try:
                palabras.borrar(p)
            except Exception as err:
                self.aviso(error_humano(err))
                return
            self._llenar_palabras()
        self._llenar_aprendido(
            self._caja_palabras, tx.APRENDE_PALABRAS, tx.APRENDE_PALABRAS_DET, "document-open-recent-symbolic", tx.APRENDE_PALABRAS_VACIO,
            [(p, "", tx.MEMORIA_BORRAR, lambda p=p: borrar(p)) for p in palabras.leer()])

    def _ajustes_sistema(self):
        box = self._ajustes_caja()
        box.append(self._titulo_ajustes(tx.AJUSTES_CAT_SIST, tx.AVANZADO_SUB))
        card = self._tarjeta_estado_sistema()

        def revisar():
            self._llenar_estado_sistema(card)
            self.aviso(tx.REVISADO, check=True)
        self._grupo_ajustes(box, "", (self._fila_ajustes(
            tx.REVISAR_TIT, tx.REVISAR_DET, icono="view-refresh-symbolic",
            control=_boton(tx.REVISAR, "boton-vidrio", revisar)),))
        box.append(card)
        self._grupo_ajustes(box, tx.TECNICAS, (
            self._fila_ajustes(
                tx.TEC_IA, tx.TEC_IA_DET, icono="applications-science-symbolic",
                control=_boton(tx.CONFIGURAR, "boton-vidrio", self._dialogo_ia_tecnica)),
            self._fila_ajustes(
                tx.TEC_CAL, tx.TEC_CAL_DET, icono="x-office-calendar-symbolic",
                control=_boton(tx.CONFIGURAR, "boton-vidrio", lambda: self._ajustes_ir("calendario"))),
        ))
        return box

    def _dialogo_ia_tecnica(self):
        """Modelo, IA local o cualquier servicio compatible: el bloque completo de siempre."""
        cuerpo = self._bloque_ia()
        cuerpo.set_size_request(px(430), -1)
        dlg = Adw.AlertDialog(heading=tx.TEC_IA, body=tx.TEC_IA_DET)
        dlg.set_extra_child(cuerpo)
        dlg.add_response("cerrar", tx.BTN_CERRAR)
        dlg.set_close_response("cerrar")

        def fin(d, res):
            try:
                d.choose_finish(res)
            except Exception:
                pass
            self._refrescar_conexiones()
        dlg.choose(self, None, fin)

    def _ajustes_papelera(self):
        box = self._ajustes_caja()
        box.append(self._titulo_ajustes(tx.AJUSTES_CAT_PAPELERA, volver="privacidad"))
        self._grupo_ajustes(box, "", (self._fila_ajustes(
            tx.RETENCION, tx.PAPELERA_DIAS_DET, icono="user-trash-symbolic",
            control=self._segmento_num(
                (7, 15, 30), papelera.dias_retencion(), lambda v: f"{v:g} {tx.UNIDAD_DIAS}",
                lambda v: self._guardar_papelera_dias(f"{v:g}"))),))
        box.append(self._cuerpo_papelera(con_titulo=False))
        return box

    def _tarjeta_link_calendario(self):
        """Estado del calendario por link; se conecta con los mismos pasos que en Conexiones."""
        card = _tarjeta()
        con = bool(agenda.leer_url_secreta())
        card.append(self._fila_ajustes(
            tx.CAL_LINK_TITULO, tx.CLAVES_GCAL_SI if con else tx.CAL_LINK_DET,
            icono="x-office-calendar-symbolic",
            control=_boton(tx.CON_CAMBIAR if con else tx.CAL_WIZ_CONECTAR, "boton-vidrio",
                           lambda: self._abrir_conectar("cal")),
        ))
        return card

    def _ir_cargar_clave(self, tipo="ia"):
        self.mostrar("ajustes", pestana="claves")
        if tipo == "gcal":
            self._dialogo_gcal_client()
            return
        self._abrir_conectar(tipo if tipo in ("groq", "xai", "cal") else "ia")

    def _pintar_apps_mudas(self):
        """Apps con «No preguntar más»: una fila cada una, con el botón para deshacerlo."""
        from flow_lexa import detector_llamadas as det
        caja = getattr(self, "_aviso_mudas_box", None)
        if caja is None:
            return
        self._vaciar(caja)
        mudas = det.silenciadas()
        caja.set_visible(bool(mudas))
        for m in mudas:
            caja.append(_sep())
            caja.append(self._fila_ajustes(
                m["nombre"], tx.AVISO_LLAMADA_MUDA_DET, icono="audio-input-microphone-symbolic",
                control=_boton(tx.AVISO_LLAMADA_VOLVER, "boton-vidrio",
                               lambda k=m["clave"]: self._al_volver_a_preguntar(k)),
            ))

    def _al_volver_a_preguntar(self, clave):
        from flow_lexa import detector_llamadas as det
        try:
            det.volver_a_preguntar(clave)
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self._pintar_apps_mudas()
        self._avisar_guardado()

    def _al_aviso_llamada(self, sw, *_a):
        try:
            ajustes.guardar("aviso_llamada", "1" if sw.get_active() else "0")
        except Exception as err:
            self.aviso(error_humano(err))

    def _al_resumir_auto(self, sw, *_a):
        try:
            ajustes.guardar("resumir_llamadas_auto", "1" if sw.get_active() else "0")
        except Exception as err:
            self.aviso(error_humano(err))

    def _al_transcripcion_viva(self, sw, *_a):
        try:
            ajustes.guardar("transcripcion_viva", "1" if sw.get_active() else "0")
        except Exception as err:
            self.aviso(error_humano(err))

    def _keycap_label(self, tecla):
        """Dibuja la tecla como keycap (⌘/Ctrl, ↑, ↓, Supr, ?…)."""
        s = str(tecla or "").strip()
        mapa = {
            "Up": "↑", "uparrow": "↑", "Down": "↓", "downarrow": "↓",
            "Delete": "Supr", "KP_Delete": "Supr", "slash": "/",
            "question": "?", "Left": "←", "Right": "→",
            "Control_L": "Ctrl", "Control_R": "Ctrl", "Ctrl": "Ctrl",
            "Primary": "Ctrl", "<Primary>": "Ctrl",
            "Meta_L": "⌘", "Meta_R": "⌘", "Super_L": "⌘", "Super_R": "⌘",
        }
        if s in mapa:
            return mapa[s]
        if s.startswith("<") and s.endswith(">"):
            s = s[1:-1]
        partes = []
        for p in s.replace("+", " ").split():
            partes.append(mapa.get(p, mapa.get(p.capitalize(), p)))
        return " + ".join(partes) if partes else s

    def _boton_keycap(self, tecla, al_clic):
        b = Gtk.Button(label=self._keycap_label(tecla))
        b.add_css_class("keycap")
        b.set_halign(Gtk.Align.END)
        b.set_valign(Gtk.Align.CENTER)
        try:
            b.set_cursor_from_name("pointer")
        except Exception:
            pass
        b.set_tooltip_text(tx.CLIC_CAMBIAR)
        _marcar_accion(b, al_clic)
        b.connect("clicked", lambda *_: al_clic())
        return b

    def _capturar_atajo_keycap(self, accion):
        """Igual que _capturar_atajo pero actualiza el botón keycap."""
        btn_ref = {"btn": None}
        card = getattr(self, "_atajos_card", None)
        if card is not None:
            w = card.get_first_child()
            while w is not None:
                b = w.get_last_child() if hasattr(w, "get_last_child") else None
                if b is not None and getattr(b, "_atajo_clave", None) == accion:
                    btn_ref["btn"] = b
                    break
                w = w.get_next_sibling()
        win = self

        class _Lab:
            def set_text(self, nom):
                b = btn_ref["btn"]
                if b is not None:
                    try:
                        b.set_label(win._keycap_label(nom))
                    except Exception:
                        pass

        self._capturar_atajo(accion, _Lab())

    def _ajustes_uso(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_PAGINA)
        box.set_hexpand(True)
        box.set_size_request(0, -1)
        k = lexa.kpis()
        u = gasto.unificado()
        busq = lexa.leer_busquedas()
        kpis = Gtk.Grid()
        kpis.set_column_homogeneous(True)
        kpis.set_column_spacing(14)
        kpis.set_row_spacing(14)
        for i, card in enumerate((
            self._kpi(tx.KPI_ORDENES_HOY, k["hoy"], tx.UNIDAD_ORDENES),
            self._kpi(tx.KPI_ORDENES_MES, k["mes"], tx.UNIDAD_ORDENES),
            self._kpi(tx.KPI_RESUELTAS, k["resueltas_mes"], formato="pct"),
            self._kpi(tx.KPI_LOCAL, k["local_mes"], formato="pct"),
        )):
            card.set_hexpand(True)
            kpis.attach(card, i % 2, i // 2, 1, 1)
        box.append(kpis)
        gcard = self._bloque_lexa(tx.GASTO_TIT, alto=0)

        def _usd(n):
            return tx.GASTO_MENOS if 0 < n < 0.005 else formatear_usd(n, 2) + " USD"
        mes_u, hoy_u = u["mes_p"], u["hoy"]
        gcard.append(_lab(tx.GASTO_DE_TOPE.format(usd=_usd(mes_u["total"]), tope=formatear_usd(u["presupuesto"], 0)), "cuerpo", wrap=True))
        gcard.append(self._barra_frac(min(1.0, u["fraccion"]), alerta=u["fraccion"] >= gasto.AVISO_FRAC))
        gcard.append(_lab(tx.GASTO_RITMO.format(hoy=_usd(hoy_u["total"]), proy=_usd(u["proyeccion"])), "meta", wrap=True))
        for a in u.get("avisos") or []:
            gcard.append(_lab(a, "alerta", wrap=True))
        filas = [(nom, usd, tx.GASTO_IA_DET) for nom, usd in mes_u["modelos"]]
        if mes_u["groq"]:
            filas.append((tx.GASTO_GROQ, mes_u["groq"], tx.GASTO_GROQ_DET))
        if u["xai_desde"]:
            filas.append((tx.GASTO_XAI, mes_u["xai"], tx.GASTO_XAI_DET.format(dia=tx.fecha_corta(u["xai_desde"]))))
        if u["eleven_desde"]:
            filas.append((tx.GASTO_ELEVEN, mes_u["eleven"], tx.GASTO_XAI_DET.format(dia=tx.fecha_corta(u["eleven_desde"]))))
        for m, nom in (("oido_openai", tx.GASTO_OIDO_OPENAI), ("oido_eleven", tx.GASTO_OIDO_ELEVEN)):
            if u[m + "_desde"]:
                filas.append((nom, mes_u[m], tx.GASTO_OIDO_DET.format(dia=tx.fecha_corta(u[m + "_desde"]))))
        for nom, usd, det in filas:
            gcard.append(_sep())
            gcard.append(self._fila_ajustes(nom, det, control=_lab(_usd(usd), "cuerpo")))
        graf_g = grafico_barras(Gtk, u["serie"], formato="usd")
        self._graf_gasto = graf_g
        gcard.append(graf_g)
        box.append(gcard)
        bcard = _tarjeta()
        bcard.append(_lab(tx.BUSQUEDAS_MES, "titulo-seccion"))
        bcard.append(_lab(tx.BUSQUEDAS_CUENTA.format(n=busq["n"], tope=busq["tope"], aviso=busq["aviso"]), "cuerpo", wrap=True))
        frac_b = (busq["n"] / busq["tope"]) if busq["tope"] else 0
        bcard.append(self._barra_frac(frac_b, alerta=busq.get("alerta")))
        box.append(bcard)
        groq_c = _tarjeta()
        groq_c.append(_lab(tx.GROQ_ESTIM, "etiqueta"))
        hora = str(ajustes.leer("groq_usd_hora") or "0.04")
        tope = str(ajustes.leer("groq_tope_usd") or "2")
        fila_g = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        fila_g.add_css_class("fila-ajustes")
        col_g = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        col_g.set_hexpand(True)
        col_g.append(_lab(tx.USD_HORA_TOPE, "fila-ajustes-tit"))
        col_g.append(_lab(tx.USD_HORA_TOPE_VAL.format(hora=hora, tope=tope), "fila-ajustes-sub"))
        fila_g.append(col_g)
        groq_c.append(fila_g)
        groq_c.append(_lab(tx.GROQ_GRATIS, "meta", wrap=True))
        box.append(groq_c)
        return box

    def _llenar_memoria(self):
        datos = memoria.leer()
        control = _boton(tx.MEMORIA_BORRAR_TODO, "boton-vidrio boton-peligro", lambda *_: self._borrar_memoria()) if datos else None
        self._llenar_aprendido(
            self._caja_memoria, tx.MEMORIA_TIT, tx.MEMORIA_DET, "user-info-symbolic", tx.MEMORIA_VACIA,
            [(d["texto"], d.get("fecha", ""), tx.MEMORIA_BORRAR, lambda t=d["texto"]: self._borrar_memoria(t)) for d in datos], control)

    def _borrar_memoria(self, texto=None):
        memoria.borrar(texto)
        self._llenar_memoria()

    def _confirmar_borrar_datos(self):
        def cuerpo(claves):
            """En palabras comunes: qué se va. Las rutas quedan aparte, en «Ver archivos»."""
            n2, t2 = borrar_datos.resumen(claves=claves)
            k2 = t2 / 1024.0
            tam2 = f"{k2 / 1024.0:.1f} MB" if k2 >= 1024 else f"{k2:.0f} KB"
            que = tx.BORRAR_QUE + (" " + tx.BORRAR_QUE_CLAVES if claves else "")
            return (tx.BORRAR_DATOS_CUERPO.format(n=n2, tam=tam2) + "\n\n"
                    + tx.BORRAR_DATOS_LISTA.format(rutas=que))

        dlg = Adw.AlertDialog(heading=tx.BORRAR_DATOS_TIT, body=cuerpo(False))
        chk = Gtk.CheckButton(label=tx.BORRAR_DATOS_CLAVES)   # por defecto NO: claves y ajustes se conservan
        chk.set_tooltip_text(tx.BORRAR_DATOS_CLAVES_DET)
        archivos = _lab("\n".join(borrar_datos.rutas(claves=False)) or "-", "meta", wrap=True)
        ver = Gtk.Expander(label=tx.BORRAR_VER_ARCHIVOS)
        ver.add_css_class("mas-opciones")
        ver.set_child(archivos)

        def al_marcar(c):
            dlg.set_body(cuerpo(c.get_active()))
            archivos.set_texto("\n".join(borrar_datos.rutas(claves=c.get_active())) or "-")

        chk.connect("toggled", al_marcar)
        extra = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(10))
        extra.set_size_request(px(430), -1)
        extra.append(chk)
        extra.append(ver)
        dlg.set_extra_child(extra)
        self._dlg_borrar = {"dlg": dlg, "chk": chk, "ver": ver, "archivos": archivos}
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("borrar", tx.BORRAR_DATOS)
        dlg.set_response_appearance("borrar", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_close_response("cancel")
        dlg.set_default_response("cancel")

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r != "borrar":
                return
            borrar_datos.borrar_todo(claves=chk.get_active())
            self._undo_ids = []
            self._ocultar_deshacer()
            self.aviso(tx.BORRAR_DATOS_OK, check=True)
            self._recargar()

        dlg.choose(self, None, done)

    def _bloque_ajustes_calendario(self):
        """Calendario Google + .ics + tareas→cal (filas macOS)."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=SEPARACION_PAGINA)
        ccard = _tarjeta()
        fila_ca, sw_ca = self._fila_sw(
            tx.TAREAS_A_CAL,
            tx.TAREAS_A_CAL_DET,
            ajustes.tareas_calendario_auto(),
            lambda sw, *_a: ajustes.guardar("tareas_calendario_auto", "1" if sw.get_active() else "0"),
            icono="view-list-symbolic",
        )
        ccard.append(fila_ca)
        box.append(self._tarjeta_link_calendario())
        box.append(ccard)

        gcal_c = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        estado = gcal.frase_estado()
        # «Salir» solo si entró con su cuenta de Google: con el calendario por link no hay sesión que cerrar.
        conectado = bool(gcal.logueado())
        btn_salir = _boton(tx.SALIR, "boton-vidrio", self._al_gcal_logout)
        btn_entrar = _boton(tx.ENTRAR, "boton-principal", self._al_gcal_login)
        ctrl_cta = btn_salir if conectado else btn_entrar
        gcal_c.append(self._fila_ajustes(
            tx.CLAVES_GCAL,
            estado if conectado else tx.SIN_CUENTA,
            icono="x-office-calendar-symbolic",
            control=ctrl_cta,
        ))
        gcal_c.append(_sep())

        try:
            cals = gcal.listar_calendarios(refrescar=False)
        except Exception:
            cals = []
        eleg = set(gcal.calendarios_elegidos())
        ids_c = [c.get("id") or "" for c in cals] or ["primary"]
        labs_c = [
            ((c.get("resumen") or c.get("id") or tx.GRABACIONES_SUB) + (tx.PRINCIPAL_PAR if c.get("primario") else tx.GRABACIONES_SUB))
            for c in cals
        ] or [tx.PRINCIPAL]
        combo_w = Gtk.DropDown.new_from_strings(labs_c)
        combo_w.add_css_class("combo-vidrio")
        combo_w.set_halign(Gtk.Align.END)
        combo_w.set_valign(Gtk.Align.CENTER)
        actual_w = gcal.calendario_escritura()
        try:
            combo_w.set_selected(ids_c.index(actual_w) if actual_w in ids_c else 0)
        except ValueError:
            combo_w.set_selected(0)
        combo_w.connect("notify::selected", lambda *_a: self._al_gcal_escritura(combo_w, ids_c))
        sub_cal = (
            tx.DONDE_EVENTOS
            if cals else
            tx.GCAL_ENTRA_LISTA
        )
        gcal_c.append(self._fila_ajustes(
            tx.AJUSTES_CAT_CAL, sub_cal,
            icono="x-office-calendar-symbolic", control=combo_w,
        ))
        if cals:
            for c in cals:
                cid = c.get("id") or ""
                nom = c.get("resumen") or cid
                if c.get("primario"):
                    nom += tx.PRINCIPAL_PAR
                activo = cid in eleg or (c.get("primario") and "primary" in eleg)
                gcal_c.append(_sep())
                fila_c, _sw_c = self._fila_sw(
                    nom, tx.INCLUIR_AGENDA, activo,
                    lambda sw, _p, i=cid: self._al_gcal_cal(i, sw),
                )
                gcal_c.append(fila_c)

        gcal_c.append(_sep())
        fila_ia, sw_ia = self._fila_sw(
            tx.PARSER_CLAUDE,
            tx.PARSER_CLAUDE_DET,
            ajustes.gcal_parser_ia(), self._al_gcal_parser_ia,
            icono="applications-science-symbolic",
        )
        gcal_c.append(fila_ia)
        self._sw_gcal_ia = sw_ia

        hh, mm = ajustes.gcal_resumen_hora()
        btn_hora = self._ctrl_hora_popover(
            hh, mm,
            lambda h, m: self._guardar_gcal_hora(f"{h:02d}:{m:02d}"),
        )
        fila_rs, sw_rs = self._fila_sw(
            tx.RESUMEN_DIARIO,
            tx.RESUMEN_HORA_DET,
            ajustes.gcal_resumen_activo(), self._al_gcal_resumen,
            icono="alarm-symbolic",
        )
        try:
            fila_rs.remove(sw_rs)
            fila_rs.append(btn_hora)
            fila_rs.append(sw_rs)
        except Exception:
            fila_rs.append(btn_hora)
        # A la vista, en su propia tarjeta: no depende de entrar con Google y antes estaba escondido adentro.
        rcard = _tarjeta()
        rcard.add_css_class("grupo-ajustes")
        rcard.append(fila_rs)
        self._sw_gcal_resumen = sw_rs
        rcard.append(_sep())
        fila_vz, sw_vz = self._fila_sw(
            tx.LEER_EL_RESUMEN,
            tx.LEER_EL_RESUMEN_DET,
            ajustes.gcal_resumen_voz(), self._al_gcal_resumen_voz,
            icono="audio-speakers-symbolic",
        )
        rcard.append(fila_vz)
        self._sw_gcal_voz = sw_vz
        box.append(rcard)

        # Avanzado: credenciales + .ics local + URL secreta
        try:
            cl = gcal.leer_client() or {}
        except Exception:
            cl = {}
        cid_e = _entry(tx.CAL_WIZ_ID, cl.get("client_id") or "")
        sec_e = Gtk.Entry()
        sec_e.add_css_class("campo")
        sec_e.set_placeholder_text(tx.CAL_WIZ_SECRETO)
        sec_e.set_visibility(False)
        sec_e.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        if cl.get("client_secret"):
            sec_e.set_text(cl["client_secret"])
        sec_e.set_hexpand(True)
        sec_e.set_size_request(-1, px(34))

        ics = _entry(tx.ARCHIVO_CAL, ajustes.leer("ics_path") or tx.GRABACIONES_SUB)
        ics.connect("activate", lambda *_: self._guardar_ics(ics.get_text()))
        hosts = _entry(tx.HOSTS_CAMPO, ajustes.leer("ics_hosts") or tx.GRABACIONES_SUB)
        hosts.connect("activate", lambda *_: self._guardar_ics_hosts(hosts.get_text()))

        adv = Gtk.Expander(label=tx.AVANZADO)
        adv.add_css_class("mas-opciones")
        try:
            adv.set_expanded(False)
        except Exception:
            pass
        adv_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        adv_box.add_css_class("cuerpo-avanzado")
        adv_box.append(self._fila_ajustes(
            tx.CAL_ID_CORTO, tx.SOLO_TU_MAQUINA,
            icono="dialog-password-symbolic", control=cid_e,
        ))
        adv_box.append(_sep())
        adv_box.append(self._fila_ajustes(
            tx.SECRETO, tx.NO_SE_SUBE,
            icono="dialog-password-symbolic", control=sec_e,
        ))
        btn_cred = _boton(
            tx.GUARDAR_CREDENCIALES, "boton-vidrio",
            lambda: self._guardar_gcal_client(cid_e.get_text(), sec_e.get_text()),
        )
        fila_cred = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        fila_cred.set_halign(Gtk.Align.END)
        fila_cred.append(self._ayuda_gcal())
        fila_cred.append(btn_cred)
        adv_box.append(fila_cred)
        if conectado:
            btn_re = _boton(tx.ENTRAR_DE_NUEVO, "boton-ghost", self._al_gcal_login)
            btn_re.set_halign(Gtk.Align.END)
            adv_box.append(btn_re)
        adv_box.append(_sep())
        ics_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        ics_col.set_hexpand(True)
        ics_col.append(ics)
        ics_col.append(_boton(
            tx.BTN_GUARDAR, "boton-vidrio",
            lambda: self._guardar_ics(ics.get_text()),
        ))
        adv_box.append(self._fila_ajustes(
            tx.ICS_LOCAL_CORTO, tx.ICS_DISCO,
            icono="document-open-symbolic", control=ics_col,
        ))
        adv_box.append(_sep())
        hosts_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        hosts_col.append(hosts)
        hosts_col.append(_boton(
            tx.GUARDAR_HOSTS2, "boton-vidrio",
            lambda: self._guardar_ics_hosts(hosts.get_text()),
        ))
        adv_box.append(self._fila_ajustes(
            tx.HOSTS_PERMITIDOS, tx.DOMINIOS_ICS,
            icono="network-server-symbolic", control=hosts_col,
        ))
        adv.set_child(adv_box)
        gcal_c.append(_sep())
        gcal_c.append(adv)
        # Google pide credenciales propias de Google Cloud: queda como opción avanzada.
        g_card = _tarjeta()
        g_exp = Gtk.Expander(label=tx.GCAL_AVANZADO)
        g_exp.add_css_class("mas-opciones")
        rotulo = g_exp.get_label_widget()
        rotulo.set_wrap(True)
        rotulo.set_xalign(0)
        try:
            g_exp.set_expanded(bool(conectado))
        except Exception:
            pass
        g_exp.set_child(gcal_c)
        g_card.append(g_exp)
        box.append(g_card)
        return box
    def _tarjeta_estado_sistema(self):
        card = _tarjeta()
        self._llenar_estado_sistema(card)
        return card

    def _arreglar_en_hilo(self, card, arreglo_id=None, filas=None):
        """Corre un arreglo (o todos) fuera del hilo de GTK y refresca la tarjeta al volver."""
        self._correr_arreglo(arreglo_id, lambda: self._llenar_estado_sistema(card), filas)

    def _correr_arreglo(self, arreglo_id, al_fin, filas=None):
        """Arregla en un hilo. Si hace falta instalar algo (contraseña), lo explica y ofrece hacerlo."""
        self.aviso(tx.ARREGLANDO)

        def trabajo():
            falta = None
            try:
                if arreglo_id:
                    ok, msg = arreglar.ejecutar(arreglo_id)
                    if not ok:
                        falta = instalar.pendiente(arreglo_id)
                else:
                    _n_ok, n_mal, msg = arreglar.ejecutar_todo(filas or [])
                    ok = n_mal == 0
            except Exception:
                ok, msg = False, tx.ARR_ERROR.format(err="")
            GLib.idle_add(fin, ok, msg, falta)

        def fin(ok, msg, falta):
            if falta:
                # Sin repintar: borraría el botón con el foco y, al cerrar el diálogo, el foco caía en el menú
                # y Lexa saltaba a Inicio.
                self._dialogo_instalar(falta, al_fin)
            else:
                self.aviso(msg, check=ok)
                al_fin()
            return False

        threading.Thread(target=trabajo, daemon=True).start()

    def _dialogo_instalar(self, falta, al_fin):
        """Explica qué falta y, si la persona acepta, abre la ventana que lo instala (o la página)."""
        cmd, url = falta.get("comando"), falta.get("url")
        dlg = Adw.AlertDialog(heading=falta["titulo"], body=falta["detalle"])
        if cmd:
            exp = Gtk.Expander()
            exp.add_css_class("mas-opciones")
            exp.set_label_widget(_lab(tx.INST_QUE_HACE, "cuerpo"))
            lab = _lab(cmd, "meta", wrap=True)
            exp.set_child(lab)
            dlg.set_extra_child(exp)
        dlg.add_response("cancel", tx.INST_AHORA_NO)
        dlg.add_response("ok", falta.get("boton") or (tx.INST_BOTON if cmd else tx.CLAVE_ABRIR_PAGINA))
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_close_response("cancel")

        def done(d, res):
            try:
                if d.choose_finish(res) != "ok":
                    return
            except Exception:
                return
            if cmd:
                self._instalar_en_ventana(falta, al_fin)
            else:
                self._abrir_web(url)

        dlg.choose(self, None, done)
        return dlg

    def _instalar_en_ventana(self, falta, al_fin):
        cmd = falta["comando"]
        try:
            abierta = instalar.abrir(cmd, ventanas=True) if falta.get("ventanas") else instalar.abrir(cmd)
        except OSError:
            abierta = None
        if abierta is None:
            try:
                clipboard.copiar(cmd)
            except Exception:
                pass
            self.aviso(tx.INST_SIN_VENTANA)
            return
        self.aviso(tx.INST_SEGUI)

        def esperar():
            ok = instalar.esperar(abierta)
            if ok is None:      # cerraron la ventana antes de terminar
                return

            def listo():
                if ok and falta.get("sigue"):
                    self._correr_arreglo(falta["id"], al_fin)   # termina lo que falte: encender, permisos
                else:
                    self.aviso(tx.INST_REENTRAR if ok else tx.INST_NO_TERMINO, check=ok)
                    al_fin()
                return False
            GLib.idle_add(listo)

        threading.Thread(target=esperar, daemon=True).start()

    def _dialogo_atajo_manual(self):
        """Escritorio que Lexa no conoce: los pasos para poner la tecla a mano, con el texto para copiar."""
        dlg = Adw.AlertDialog(heading=tx.ATAJO_MANUAL_TIT, body=tx.ATAJO_MANUAL_PASOS)
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("ok", tx.ATAJO_MANUAL_COPIAR)
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_close_response("cancel")

        def done(d, res):
            try:
                if d.choose_finish(res) == "ok":
                    clipboard.copiar("voz --f12")
                    self.aviso(tx.ATAJO_MANUAL_COPIADO, check=True)
            except Exception as err:
                self.aviso(error_humano(err))

        dlg.choose(self, None, done)

    def _llenar_estado_sistema(self, card):
        foco = self.get_focus()
        if foco is not None and foco.is_ancestor(card):
            self.set_focus(None)    # se va a borrar: que GTK no elija otro (caía en el menú y cambiaba de página)
        h = card.get_first_child()
        while h is not None:
            sig = h.get_next_sibling()
            card.remove(h)
            h = sig
        card.append(_lab(tx.ESTADO_SIST, "etiqueta"))
        card.append(_lab(tx.ESTADO_SIST_DET, "meta", wrap=True))
        try:
            filas = estado_sistema.chequear_todo()
        except Exception:
            filas = []
        arreglables = [f for f in filas if f.get("auto")
                       and f.get("estado") in (estado_sistema.AVISO, estado_sistema.MAL)]
        if len(arreglables) >= 2:
            card.append(_boton(
                tx.ARREGLAR_TODO, "boton-vidrio",
                lambda c=card, fs=list(filas): self._arreglar_en_hilo(c, filas=fs),
            ))
        for f in filas:
            fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            fila.add_css_class("fila-estado-sistema")
            punto = Gtk.Box()
            punto.add_css_class("punto-estado")
            est = f.get("estado") or estado_sistema.MAL
            if est == estado_sistema.OK:
                punto.add_css_class("verde")
            elif est == estado_sistema.AVISO:
                punto.add_css_class("amarillo")
            else:
                punto.add_css_class("rojo")
            punto.set_valign(Gtk.Align.CENTER)
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            col.set_hexpand(True)
            nom = f.get("nombre") or f.get("id") or ""
            det = f.get("detalle") or tx.SIN_DETALLE
            col.append(_lab(nom if nom.strip() else tx.SERVICIO, "cuerpo", wrap=True))
            col.append(_lab(det if str(det).strip() else tx.SIN_DETALLE, "meta", wrap=True))
            fila.append(punto)
            fila.append(col)
            if est in (estado_sistema.AVISO, estado_sistema.MAL):
                if f.get("arreglo"):
                    fila.append(_boton(
                        tx.ARREGLAR, "boton-vidrio",
                        lambda c=card, a=f["arreglo"]: self._arreglar_en_hilo(c, arreglo_id=a),
                    ))
                elif f.get("accion") == "cargar_clave":
                    tipo = f.get("clave_tipo") or f.get("id") or "ia"
                    fila.append(_boton(
                        f.get("accion_label") or tx.CARGAR_CLAVE, "boton-vidrio",
                        lambda t=tipo: self._ir_cargar_clave(t),
                    ))
                elif f.get("id") == "atajos":
                    fila.append(_boton(tx.COMO_ARREGLAR, "boton-vidrio", self._dialogo_atajo_manual))
                elif f.get("id") == "gcal":
                    fila.append(_boton(
                        tx.CAL_WIZ_CONECTAR, "boton-vidrio",
                        lambda: self._abrir_conectar("cal"),
                    ))
            card.append(fila)

    def _entry_secreto(self, placeholder, texto=""):
        e = Gtk.Entry()
        e.add_css_class("campo")
        e.set_placeholder_text(placeholder)
        e.set_visibility(False)
        e.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        if texto:
            e.set_text(texto)
        e.set_hexpand(True)
        e.set_size_request(-1, px(34))
        e.set_valign(Gtk.Align.CENTER)
        return e

    def _bloque_ia(self):
        """UN bloque de IA para cualquier proveedor. Lo usan Ajustes y la guía de primer uso."""
        ids = list(claves.PROVEEDORES_IA)
        nombres = list(tx.IA_PROVEEDORES)
        # El desplegable empieza en «Elegí un proveedor…» (ids[0] == ""): ninguno viene preseleccionado.
        etiquetas = [tx.IA_ELEGIR] + [
            tx.IA_ETIQ_GEMINI if p == "gemini" else tx.IA_ETIQ_CLAUDE if p == "anthropic" else n
            for p, n in zip(ids, nombres)]
        ids = [""] + ids
        nombres = [""] + nombres
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        caja.append(_lab(tx.IA_TIT, "cuerpo"))
        clave = self._entry_secreto(tx.IA_CAMPO_CLAVE)
        drop = Gtk.DropDown.new_from_strings(etiquetas)
        drop.add_css_class("combo-vidrio")
        drop.set_hexpand(True)
        url = Gtk.Entry()
        url.add_css_class("campo")
        url.set_placeholder_text(claves.URL_DEFECTO_LOCAL)
        url.set_size_request(-1, px(34))
        fila_url = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        fila_url.append(_lab(tx.IA_URL, "meta"))
        fila_url.append(url)
        fila_url.set_visible(False)
        modelo = Gtk.Entry()
        modelo.add_css_class("campo")
        modelo.set_placeholder_text(tx.IA_MODELO)
        modelo.set_size_request(-1, px(34))
        avanzado = Gtk.Expander()
        avanzado.add_css_class("mas-opciones")
        # Label propio con color de la app: el del tema de sistema salía casi invisible en claro.
        avanzado.set_label_widget(_lab(tx.IA_AVANZADO, "cuerpo"))
        avanzado.set_child(modelo)
        lab = _lab("", "meta", wrap=True)
        link = Gtk.LinkButton.new_with_label(claves.URL_CLAVE_IA["gemini"], tx.CLAVES_CONSEGUIR)
        link.set_halign(Gtk.Align.START)
        link.set_visible(False)

        def set_lab(msg):
            try:
                lab.set_texto(msg)
            except Exception:
                pass

        def prov():
            i = drop.get_selected()
            return ids[i] if 0 <= i < len(ids) else ""

        def nombre(pid):
            return nombres[ids.index(pid)] if pid in ids else pid

        def estado_guardado():
            c = claves.leer_ia()
            if claves.tiene_ia() and c["proveedor"] == prov():
                m = claves.enmascarar(c["key"])
                set_lab(tx.IA_CONFIGURADO.format(nombre=nombre(prov()), mascara=m) if m
                        else tx.IA_CONFIGURADO_SIN.format(nombre=nombre(prov())))
            else:
                set_lab("")

        def al_proveedor(*_a):
            u = claves.URL_CLAVE_IA.get(prov())
            link.set_visible(bool(u))
            for pid, a in ayudas.items():
                a.set_visible(pid == prov())
            if u:
                link.set_uri(u)
                link.set_label(tx.IA_CONSEGUIR_CLAVE.format(nombre=nombre(prov())))
            local = prov() in claves.CLAVE_OPCIONAL
            fila_url.set_visible(local)
            clave.set_placeholder_text(tx.IA_CAMPO_CLAVE_OPC if local else tx.IA_CAMPO_CLAVE)
            if prov() == "ollama" and not url.get_text().strip():
                url.set_text(claves.URL_DEFECTO_LOCAL)

        def al_clave(e):
            d = claves.detectar_proveedor(e.get_text())
            if d and d != prov():
                drop.set_selected(ids.index(d))
            if d:
                set_lab(tx.IA_DETECTADO.format(nombre=nombre(d)))

        def clave_efectiva():
            v = (clave.get_text() or "").strip()
            if not v:
                c = claves.leer_ia()
                if c["proveedor"] == prov():
                    v = c["key"]
            return v

        def conectar(*_a):
            """Prueba y, si anda, guarda. Un servicio propio («compatible») se guarda igual:
            algunos no tienen la lista de modelos con la que se prueba."""
            p, k, u = prov(), clave_efectiva(), (url.get_text() or "").strip()
            m = modelo.get_text()
            if not p:
                set_lab(tx.IA_ELEGI_PROVEEDOR)
                self.aviso(tx.IA_ELEGI_PROVEEDOR)
                return
            if not k and p not in claves.CLAVE_OPCIONAL:
                set_lab(tx.CLAVES_FALTA)
                self.aviso(tx.CLAVES_FALTA)
                return
            set_lab(tx.CLAVES_PROBANDO)
            btn.set_sensitive(False)

            def work():
                err = info = None
                try:
                    r = claves.probar_ia(p, k, u)
                    if r == claves.OK or p == "compatible":
                        info = claves.guardar_ia(p, k, m, u)
                except ValueError as e:
                    r, err = claves.INVALIDA, str(e)
                except Exception as e:
                    r, err = claves.SIN_RED, error_humano(e)

                def listo():
                    btn.set_sensitive(True)
                    if info is None:
                        msg = err or (tx.IA_LOCAL_CERRADA if p == "ollama" else self._msg_clave_mal(r))
                        set_lab(msg)
                        self.aviso(msg)
                        return False
                    clave.set_text("")
                    masc = info.get("mascara") or ""
                    msg = (tx.IA_CONFIGURADO.format(nombre=nombre(p), mascara=masc) if masc
                           else tx.IA_CONFIGURADO_SIN.format(nombre=nombre(p)))
                    if r != claves.OK:
                        msg = tx.IA_GUARDADO_SIN_PROBAR
                    set_lab(msg)
                    self.aviso(msg, check=(r == claves.OK))
                    arr = getattr(self, "_arr", None)
                    if isinstance(arr, dict):
                        arr["ok"]["ia"] = True
                    return False
                GLib.idle_add(listo)

            threading.Thread(target=work, daemon=True).start()

        btn = _boton(tx.CAL_WIZ_CONECTAR, "boton-principal", conectar)
        clave.connect("activate", conectar)
        ayudas = {pid: self._ayuda_clave(pid) for pid in claves.URL_CLAVE_IA}

        # estado inicial: lo ya guardado (incluye la vieja LEXA_ANTHROPIC_KEY → Claude); sin nada guardado queda «Elegí un proveedor…»
        c = claves.leer_ia()
        if c["proveedor"] in ids:
            drop.set_selected(ids.index(c["proveedor"]))
        url.set_text(c["url"])
        modelo.set_text(c["modelo"])
        if c["modelo"]:
            avanzado.set_expanded(True)
        al_proveedor()
        estado_guardado()
        drop.connect("notify::selected", al_proveedor)
        clave.connect("changed", al_clave)

        caja.append(_lab(tx.IA_SUGERENCIA, "meta", wrap=True))
        caja.append(drop)
        fila_l = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        fila_l.append(link)
        for a in ayudas.values():
            fila_l.append(a)
        caja.append(fila_l)
        caja.append(clave)
        caja.append(fila_url)
        caja.append(avanzado)
        caja.append(btn)
        caja.append(lab)
        caja.append(_lab(tx.CLAVES_ANTHROPIC_DESBLOQUEA, "meta", wrap=True))
        caja.append(_lab(tx.IA_SIN_CLAVE, "meta", wrap=True))
        self._entry_clave_ia = clave
        return caja

    def _dialogo_gcal_client(self):
        """Crear y mover eventos necesita una cuenta de Google propia: los pasos, uno por uno, con su link."""
        try:
            cl = gcal.leer_client() or {}
        except Exception:
            cl = {}
        dlg = Adw.AlertDialog(heading=tx.CAL_VACIO_EDITAR, body=tx.CAL_WIZ_EDITAR_INTRO)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(14))
        col.set_size_request(px(430), -1)
        pasos = ((tx.CAL_WIZ_E1, tx.CAL_URL_PROYECTO), (tx.CAL_WIZ_E2, tx.CAL_URL_API), (tx.CAL_WIZ_E3, tx.CAL_URL_APP),
                 (tx.CAL_WIZ_E3B, tx.CAL_URL_PUBLICAR), (tx.CAL_WIZ_E4, tx.CAL_URL_CLIENTE))
        for n, (texto, url) in enumerate(pasos, 1):
            col.append(self._paso_conectar(n, texto, _boton(
                tx.CAL_ABRIR, "boton-vidrio", lambda u=url: self._abrir_web(u))))
        cid = self._entry_secreto(tx.CAL_WIZ_ID, cl.get("client_id") or "")
        cid.set_visibility(True)
        sec = self._entry_secreto(tx.CAL_WIZ_SECRETO, cl.get("client_secret") or "")
        col.append(self._paso_conectar(len(pasos) + 1, tx.CAL_WIZ_E5, cid, sec))
        dlg.set_extra_child(col)
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.add_response("conectar", tx.CAL_WIZ_CONECTAR)
        dlg.set_response_appearance("conectar", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_close_response("cancel")
        dlg.set_default_response("conectar")

        def completo(*_a):       # sin los dos datos no hay nada para conectar: no se cierra perdiendo lo escrito
            dlg.set_response_enabled("conectar", bool(cid.get_text().strip() and sec.get_text().strip()))
        cid.connect("changed", completo)
        sec.connect("changed", completo)
        completo()

        def done(d, res):
            try:
                r = d.choose_finish(res)
            except Exception:
                return
            if r == "conectar":
                self._al_conectar_gcal(cid.get_text().strip(), sec.get_text().strip())

        dlg.choose(self, None, done)
        return dlg

    def _ayuda_clave(self, tipo):
        """«?» con los pasos para conseguir la clave de ese servicio."""
        textos = {"gemini": tx.CLAVE_PASOS_GEMINI, "anthropic": tx.CLAVE_PASOS_CLAUDE,
                  "openai": tx.CLAVE_PASOS_OPENAI, "openrouter": tx.CLAVE_PASOS_OPENROUTER,
                  "groq": tx.CLAVE_PASOS_GROQ, "xai": tx.CLAVE_PASOS_XAI, "eleven": tx.CLAVE_PASOS_ELEVEN}
        urls = {**claves.URL_CLAVE_IA, "groq": arranque.URL_CLAVE_GROQ, "xai": arranque.URL_CLAVE_XAI, "eleven": claves.URL_CLAVE_ELEVEN}
        return self._boton_ayuda(textos[tipo], tx.CLAVE_ABRIR_PAGINA, urls[tipo])

    def _msg_clave_mal(self, r):
        return {claves.SIN_RED: tx.CLAVES_SIN_RED, claves.SIN_SALDO: tx.CON_EST_SALDO,
                claves.LIMITE: tx.CON_EST_LIMITE}.get(r, tx.CLAVES_MALA_AYUDA)

    def _reabrir_arranque(self):
        try:
            arranque.resetear()
        except Exception:
            pass
        self._arranque_forzar = True
        self._abrir_arranque()

    def _abrir_arranque(self):
        if getattr(self, "_arranque_rev", None) is None:
            self._armar_arranque()
        self._arranque_paso = 0
        self._arr = {
            "idioma": tx.IDIOMA_ACTUAL, "txt": {}, "ok": {}, "sistema": None,
            "idioma_inicial": tx.IDIOMA_ACTUAL,
        }
        self._pintar_arranque()
        rev = self._arranque_rev
        if rev is None:
            return False
        try:
            rev.set_can_target(True)
        except AttributeError:
            pass
        rev.set_reveal_child(True)
        return False

    def _cerrar_arranque(self, marcar=True):
        if marcar:
            try:
                arranque.marcar_completo()
            except Exception:
                pass
        rev = getattr(self, "_arranque_rev", None)
        if rev is not None:
            rev.set_reveal_child(False)
            try:
                rev.set_can_target(False)
            except AttributeError:
                pass
        arr = getattr(self, "_arr", None) or {}
        if arr.get("idioma") and arr.get("idioma") != arr.get("idioma_inicial"):
            arr["idioma_inicial"] = arr["idioma"]
            GLib.timeout_add(300, lambda: (self._reiniciar_app(), False)[1])
        return False

    def _armar_arranque(self):
        rev = self._revealer_overlay()
        fondo = Gtk.Box()
        fondo.add_css_class("buscar-fondo")
        fondo.set_hexpand(True)
        fondo.set_vexpand(True)
        ov = Gtk.Overlay()
        ov.set_hexpand(True)
        ov.set_vexpand(True)
        ov.set_child(fondo)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        card.add_css_class("buscar-vidrio")
        card.add_css_class("arranque-vidrio")
        card.set_halign(Gtk.Align.CENTER)
        card.set_valign(Gtk.Align.CENTER)
        card.set_halign(Gtk.Align.FILL)
        card.append(_lab(tx.ARRANQUE_TIT, "titulo-seccion"))
        # Solo en el primer paso: repetido en los ocho tapaba lo que hay que hacer en cada uno.
        self._arranque_intro = [_lab(tx.ARRANQUE_SUB, "meta", wrap=True), _lab(tx.PRIVACIDAD, "meta", wrap=True)]
        for lab in self._arranque_intro:
            card.append(lab)
        cuerpo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self._arranque_cuerpo = cuerpo
        # En pantallas bajas (768 px) el paso se desplaza y los botones quedan siempre a la vista.
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_propagate_natural_height(True)
        scroll.set_max_content_height(px(330))
        scroll.set_child(cuerpo)
        card.append(scroll)
        acc = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._arranque_saltear = _boton(tx.ARRANQUE_SALTEAR, "boton-vidrio",
                                        lambda: self._cerrar_arranque(marcar=True))
        acc.append(self._arranque_saltear)
        self._arranque_atras = _boton(tx.ARRANQUE_ATRAS, "boton-vidrio", self._arranque_atras_fn)
        self._arranque_sig = _boton(tx.ARRANQUE_SIGUIENTE, "boton-principal", self._arranque_sig_fn)
        acc.append(self._arranque_atras)
        acc.append(self._arranque_sig)
        card.append(acc)
        ov.add_overlay(self._clamp_dialogo(card, px(440)))
        rev.set_child(ov)
        self._arranque_rev = rev
        return rev

    def _pintar_arranque(self):
        cuerpo = getattr(self, "_arranque_cuerpo", None)
        if cuerpo is None:
            return
        hijo = cuerpo.get_first_child()
        while hijo is not None:
            nxt = hijo.get_next_sibling()
            cuerpo.remove(hijo)
            hijo = nxt
        if not getattr(self, "_arr", None):
            self._arr = {"idioma": tx.IDIOMA_ACTUAL, "txt": {}, "ok": {}, "sistema": None,
                         "idioma_inicial": tx.IDIOMA_ACTUAL}
        paso = max(0, min(int(self._arranque_paso or 0), len(arranque.PASOS)))
        total = len(arranque.PASOS)
        resumen = paso >= total
        for lab in getattr(self, "_arranque_intro", None) or ():
            lab.set_visible(paso == 0)
        if resumen:
            self._arranque_paso_resumen(cuerpo)
        else:
            cuerpo.append(_lab(
                tx.ARRANQUE_PASO_DE.format(n=paso + 1, total=total), "meta"))
            getattr(self, "_arranque_paso_" + arranque.PASOS[paso])(cuerpo)
        atras = getattr(self, "_arranque_atras", None)
        sig = getattr(self, "_arranque_sig", None)
        salt = getattr(self, "_arranque_saltear", None)
        if atras is not None:
            atras.set_sensitive(paso > 0)
        if sig is not None:
            sig.set_label(tx.ARRANQUE_EMPEZAR if resumen else tx.ARRANQUE_SIGUIENTE)
        if salt is not None:
            salt.set_visible(not resumen)

    def _arranque_sistema_datos(self):
        """Detección en un hilo (puede lanzar systemctl); repinta al terminar."""
        arr = self._arr
        if arr.get("sistema") is not None or arr.get("sistema_buscando"):
            return arr.get("sistema")
        arr["sistema_buscando"] = True

        def work():
            try:
                d = arranque.detectar_sistema()
            except Exception:
                d = {"mensaje": tx.SISTEMA_DESCONOCIDO, "mic_mensaje": tx.SISTEMA_MIC_NO,
                     "microfono": False}

            def listo():
                arr["sistema"] = d
                arr["sistema_buscando"] = False
                if int(self._arranque_paso or 0) in (1, 6, 7, len(arranque.PASOS)):
                    self._pintar_arranque()
                return False
            GLib.idle_add(listo)

        threading.Thread(target=work, daemon=True).start()
        return None

    def _arranque_paso_idioma(self, cuerpo):
        cuerpo.append(_lab(tx.ARRANQUE_P_IDIOMA, "etiqueta"))
        cuerpo.append(_lab(tx.ARRANQUE_IDIOMA_DET, "cuerpo", wrap=True))
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        fila.add_css_class("segmento")
        fila.set_homogeneous(True)
        chips = []
        for clave, lab in (("es", tx.IDIOMA_APP_ES), ("en", tx.IDIOMA_APP_EN)):
            b = Gtk.Button(label=lab)
            b.add_css_class("chip")
            if clave == self._arr.get("idioma"):
                b.add_css_class("activo")
            b.connect("clicked", lambda *_a, c=clave: self._arranque_elegir_idioma(c, chips))
            fila.append(b)
            chips.append((clave, b))
        cuerpo.append(fila)
        cuerpo.append(_lab(tx.ARRANQUE_IDIOMA_REINICIA, "meta", wrap=True))

    def _arranque_elegir_idioma(self, clave, chips):
        if clave not in tx.IDIOMAS:
            return
        try:
            ajustes.guardar("idioma", clave)   # mismo ajuste que Ajustes > General
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self._arr["idioma"] = clave
        for c, b in chips:
            if c == clave:
                b.add_css_class("activo")
            else:
                b.remove_css_class("activo")

    def _arranque_paso_sistema(self, cuerpo):
        cuerpo.append(_lab(tx.ARRANQUE_P_SISTEMA, "etiqueta"))
        cuerpo.append(_lab(tx.ARRANQUE_SISTEMA_DET, "cuerpo", wrap=True))
        d = self._arranque_sistema_datos()
        if d is None:
            cuerpo.append(_lab(tx.CLAVES_PROBANDO, "meta"))
            return
        cuerpo.append(_lab(d.get("mensaje") or "", "cuerpo", wrap=True))
        cuerpo.append(_lab(d.get("mic_mensaje") or "", "meta", wrap=True))
        cuerpo.append(_sep())
        cuerpo.append(_lab(tx.ARRANQUE_CIUDAD, "cuerpo"))
        e = Gtk.Entry()
        e.set_placeholder_text(tx.ARRANQUE_CIUDAD_EJ)
        try:
            e.set_text(claves.leer_ciudad())
        except Exception:
            pass
        e.connect("changed", self._arranque_ciudad_cambio)
        cuerpo.append(e)
        cuerpo.append(_lab(tx.ARRANQUE_CIUDAD_DET, "meta", wrap=True))

    def _arranque_ciudad_cambio(self, entry):
        """Opcional: se guarda donde lo lee el clima (LEXA_CIUDAD en config.txt)."""
        try:
            claves.guardar_ciudad(entry.get_text())
        except Exception as err:
            self.aviso(error_humano(err))

    def _en_guia(self):
        rev = getattr(self, "_arranque_rev", None)
        return bool(rev is not None and rev.get_reveal_child())

    def _fila_conexion(self, tipo):
        """Una conexión en un renglón (la guía): qué hace, cómo está y el botón."""
        _t, icono, nombre, detalle, hace_falta = next(x for x in self._servicios() if x[0] == tipo)
        con, prob = self._conexion(tipo), self._problema(tipo)
        txt = f"{self._estado_conexion(con, prob, hace_falta)}. {detalle}" if not con or prob else tx.CON_CONECTADO.format(con=con)
        btn = _boton(tx.ARREGLAR if prob in ("clave", "saldo") else tx.CON_CAMBIAR if con else tx.CAL_WIZ_CONECTAR,
                     "boton-vidrio", lambda: self._abrir_conectar(tipo))
        return self._fila_ajustes(nombre, txt, icono=icono, control=btn)

    def _arranque_paso_claves(self, cuerpo):
        cuerpo.append(_lab(tx.ARRANQUE_P_CLAVES, "etiqueta"))
        cuerpo.append(_lab(tx.ARRANQUE_CLAVES_DET, "cuerpo", wrap=True))
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        if self._faltan_conexiones():
            fila.append(_boton(tx.CON_EMPEZAR, "boton-principal", self._empezar_gratis))
        fila.append(_boton(tx.CON_QUE_ES, "boton-vidrio", self._dialogo_que_es_clave))
        cuerpo.append(fila)
        for tipo in ("ia", "groq", "xai"):
            cuerpo.append(self._fila_conexion(tipo))

    def _arranque_gcal_conectado(self):
        try:
            return bool(agenda.conectado() or gcal.logueado())
        except Exception:
            return False

    def _arranque_paso_gcal(self, cuerpo):
        cuerpo.append(_lab(tx.ARRANQUE_P_GCAL, "etiqueta"))
        cuerpo.append(_lab(tx.ARRANQUE_GCAL_DET, "cuerpo", wrap=True))
        cuerpo.append(_lab(
            tx.CLAVES_GCAL_SI if self._arranque_gcal_conectado() else tx.CLAVES_GCAL_NO,
            "meta"))
        cuerpo.append(self._tarjeta_link_calendario())

    def _arranque_paso_obsidian(self, cuerpo):
        cuerpo.append(_lab(tx.ARRANQUE_P_OBSIDIAN, "etiqueta"))
        cuerpo.append(_lab(tx.ARRANQUE_OBSIDIAN_DET, "cuerpo", wrap=True))
        raiz = paths.cerebro_raiz()
        self._arranque_lab_obs = _lab(str(raiz) if raiz else tx.OBSIDIAN_NINGUNA, "meta", wrap=True)
        cuerpo.append(self._arranque_lab_obs)
        cuerpo.append(_boton(tx.OBSIDIAN_ELEGIR, "boton-vidrio", self._elegir_obsidian))

    def _arranque_paso_microfono(self, cuerpo):
        cuerpo.append(_lab(tx.ARRANQUE_P_MIC, "etiqueta"))
        cuerpo.append(_lab(tx.ARRANQUE_MIC_DET, "cuerpo", wrap=True))
        d = self._arranque_sistema_datos()
        if d is None:
            cuerpo.append(_lab(tx.CLAVES_PROBANDO, "meta"))
            return
        cuerpo.append(_lab(d.get("mic_mensaje") or "", "meta", wrap=True))
        if not d.get("microfono"):
            cuerpo.append(_boton(tx.ARREGLAR, "boton-vidrio",
                                 lambda: self._arranque_arreglar("microfono")))

    def _arranque_paso_teclas(self, cuerpo):
        cuerpo.append(_lab(tx.ARRANQUE_P_TECLAS, "etiqueta"))
        cuerpo.append(_lab(tx.ARRANQUE_TECLAS_DET, "cuerpo", wrap=True))
        dictar, lexa_t = arranque.teclas_dictado()
        for titulo, sub, tecla, que, attr in (
            (tx.TECLAS_DICTAR_TIT, tx.TECLAS_DICTAR_SUB, dictar, teclas.DICTAR, "_btn_tecla_dictar_arr"),
            (tx.TECLAS_LEXA_TIT, tx.TECLAS_LEXA_SUB, lexa_t, teclas.LEXA, "_btn_tecla_lexa_arr"),
        ):
            fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            fila.add_css_class("fila-atajo")
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            col.set_hexpand(True)
            col.append(_lab(titulo, "fila-ajustes-tit", wrap=True))
            col.append(_lab(sub, "fila-ajustes-sub", wrap=True))
            fila.append(col)
            kbd = self._boton_keycap(tecla, lambda q=que: self._cambiar_tecla(q))
            setattr(self, attr, kbd)
            fila.append(kbd)
            cuerpo.append(fila)
        cuerpo.append(_lab(tx.TECLAS_COMO_TIT, "etiqueta"))
        cuerpo.append(_lab(tx.TECLAS_COMO, "cuerpo", wrap=True))
        cuerpo.append(_lab(tx.TECLAS_CAMBIAR_DESPUES, "meta", wrap=True))

    def _arranque_paso_dictado(self, cuerpo):
        cuerpo.append(_lab(tx.ARRANQUE_P_DICTADO, "etiqueta"))
        dictar, lexa = arranque.teclas_dictado()
        cuerpo.append(_lab(tx.ARRANQUE_DICTADO_DET.format(dictar=dictar, lexa=lexa),
                           "cuerpo", wrap=True))
        d = self._arranque_sistema_datos()
        if d is None:
            cuerpo.append(_lab(tx.CLAVES_PROBANDO, "meta"))
            return
        est = arranque.estado_dictado(activo=bool(d.get("hyprwhspr")))
        if est == "ok":
            cuerpo.append(_lab(tx.DICTADO_HW_OK, "meta", wrap=True))
        elif est == "falta":
            cuerpo.append(_lab(tx.DICTADO_HW_FALTA, "cuerpo", wrap=True))
            cuerpo.append(_boton(tx.INST_BOTON, "boton-principal",
                                 lambda: self._arranque_arreglar("hyprwhspr")))
        else:
            cuerpo.append(_lab(tx.DICTADO_HW_APAGADO, "cuerpo", wrap=True))
            cuerpo.append(_boton(tx.ARREGLAR, "boton-vidrio",
                                 lambda: self._arranque_arreglar("hyprwhspr")))
        # Las grabaciones se transcriben en local aunque dictes con Groq.
        from flow_lexa import transcribir
        if transcribir.modelo_local_estado() == "sin_modelo":
            cuerpo.append(_lab(tx.ARRANQUE_MODELO_FALTA, "cuerpo", wrap=True))
            cuerpo.append(_boton(tx.ARRANQUE_MODELO_BAJAR, "boton-vidrio",
                                 self._arranque_bajar_modelo))
        elif transcribir.modelo_local_listo():
            cuerpo.append(_lab(tx.ARRANQUE_MODELO_OK, "meta", wrap=True))
        # Prueba real opcional: el dictado de hyprwhspr pega en el campo con foco.
        cuerpo.append(_lab(tx.DICTADO_PRUEBA_TIT, "etiqueta"))
        cuerpo.append(_lab(tx.DICTADO_PRUEBA_DET.format(dictar=dictar), "meta", wrap=True))
        campo = _entry(tx.DICTADO_PRUEBA_PH)
        ok = _lab("", "meta", wrap=True)
        campo.connect("changed", lambda w, lb=ok: lb.set_text(
            tx.DICTADO_PRUEBA_OK if (w.get_text() or "").strip() else ""))
        cuerpo.append(campo)
        cuerpo.append(ok)

    def _arranque_bajar_modelo(self):
        self.aviso(tx.ARREGLANDO)

        def work():
            try:
                ok, msg = arreglar.ejecutar("modelo_local")
            except Exception:
                ok, msg = False, tx.ARR_ERROR.format(err="")

            def listo():
                self.aviso(msg, check=ok)
                if int(self._arranque_paso or 0) == len(arranque.PASOS) - 1:
                    self._pintar_arranque()
                return False
            GLib.idle_add(listo)

        threading.Thread(target=work, daemon=True).start()

    def _arranque_arreglar(self, arreglo_id):
        paso = int(self._arranque_paso or 0)

        def al_fin():
            if self._arr is not None:
                self._arr["sistema"] = None   # re-detecta
            if int(self._arranque_paso or 0) == paso:
                self._pintar_arranque()

        self._correr_arreglo(arreglo_id, al_fin)

    def _arranque_paso_resumen(self, cuerpo):
        cuerpo.append(_lab(tx.ARRANQUE_RESUMEN_TIT, "etiqueta"))
        cuerpo.append(_lab(tx.ARRANQUE_RESUMEN_DET, "cuerpo", wrap=True))
        d = self._arranque_sistema_datos() or {}
        raiz = paths.cerebro_raiz()
        est = {
            "idioma": self._arr.get("idioma"),
            "ia": self._arr["ok"].get("ia") or claves.tiene_ia(),
            "groq": self._arr["ok"].get("groq") or bool(oido.conectado()),
            "gcal": self._arranque_gcal_conectado(),
            "obsidian": str(raiz) if raiz else "",
            "microfono": d.get("microfono"),
            "dictado": bool(d.get("hyprwhspr")),
        }
        for etiqueta, valor in arranque.resumen_lineas(est):
            cuerpo.append(_lab(f"{etiqueta}: {valor}", "meta", wrap=True))

    def _arranque_atras_fn(self):
        self._arranque_paso = max(0, int(self._arranque_paso or 0) - 1)
        self._pintar_arranque()

    def _arranque_sig_fn(self):
        paso = int(self._arranque_paso or 0)
        if paso >= len(arranque.PASOS):
            self._cerrar_arranque(marcar=True)
            return
        self._arranque_paso = paso + 1
        self._pintar_arranque()

    def _al_dictado_sw(self, clave, sw):
        try:
            dictado.guardar({clave: "1" if sw.get_active() else "0"})
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.OK_DICTADO, check=True)

    def _guardar_dictado_max(self, bruto):
        try:
            dictado.guardar({"DICTADO_MAX_SEGUNDOS": bruto})
        except ValueError:
            self.aviso(tx.ERR_SEGUNDOS)
            return False
        except Exception as err:
            self.aviso(error_humano(err))
            return False
        self.aviso(tx.OK_DICTADO, check=True)

    def _al_animaciones(self, nivel):
        try:
            ajustes.guardar_animaciones(nivel)
        except Exception as err:
            self.aviso(error_humano(err))
            return False
        self._aplicar_reducir()
        self._avisar_guardado()

    def _al_modo_silencio(self, sw, *_a):
        try:
            on = bool(sw.get_active())
            ajustes.guardar("modo_silencio", "1" if on else "0")
            sw_s = getattr(self, "_sw_sonido", None)
            if sw_s is not None:   # No molestar tapa el sonido sin borrar tu preferencia
                self._sonido_sync = True
                sw_s.set_active(False if on else ajustes.sonido_recordatorio())
                self._sonido_sync = False
                sw_s.set_sensitive(not on)
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.NO_MOLESTAR_ON if sw.get_active() else tx.NO_MOLESTAR_OFF, check=True)

    def _al_idioma(self, clave):
        """Guarda el idioma de la interfaz. Aplica al reiniciar: textos.py elige idioma al importarse."""
        if clave not in tx.IDIOMAS:
            return
        ajustes.guardar("idioma", clave)
        for c, b in getattr(self, "_idioma_chips", []) or []:
            if c == clave:
                b.add_css_class("activo")
            else:
                b.remove_css_class("activo")
        if clave != tx.IDIOMA_ACTUAL:
            self._empujar_aviso(
                tx.REINICIAR_APLICAR, check=True, dura=60000,
                acciones=((tx.REINICIAR_BTN, self._reiniciar_app),),
            )

    def _reiniciar_app(self):
        """Relanza el proceso con los mismos argumentos (y la ventana a la vista)."""
        import signal
        args = [a for a in sys.argv[1:] if a != "--smoke"]
        if "--residente" in args and "--mostrar" not in args:
            args.append("--mostrar")
        try:
            signal.signal(signal.SIGUSR1, signal.SIG_IGN)
        except (ValueError, OSError):
            pass
        os.execv(sys.executable, [sys.executable, sys.argv[0], *args])

    def _al_transparente(self, sw, *_a):
        from flow_lexa import css as css_mod
        activo = bool(sw.get_active())
        try:
            ajustes.guardar("tema", ajustes.tema())   # separa el "liquido" viejo
            ajustes.guardar("transparente", "1" if activo else "0")
        except Exception as err:
            self.aviso(error_humano(err))
            return
        css_mod.cambio_parejo(self)
        css_mod.sync_clase_oscuro(self, css_mod.oscuro_activo(Adw), transparente=activo)

    def _al_tema(self, clave):
        self._aplicar_tema(clave, aviso=True, inicial=False)

    def _aplicar_tema(self, clave, aviso=True, inicial=False):
        from flow_lexa import css as css_mod
        clave = css_mod.normalizar_tema(clave)
        transparente = ajustes.transparente()
        if not inicial:
            try:
                # El "liquido" viejo guardaba las dos cosas juntas: se separan acá.
                ajustes.guardar("transparente", "1" if transparente else "0")
                ajustes.guardar("tema", clave)
            except Exception as err:
                self.aviso(error_humano(err))
                return
        for c, b in getattr(self, "_tema_chips", []) or []:
            if c == clave:
                b.add_css_class("activo")
            else:
                b.remove_css_class("activo")
        css_mod.cambio_parejo(self)     # antes de tocar el esquema: libadwaita cambia sus colores ahí
        oscuro = css_mod.aplicar_esquema(Adw, clave)
        css_mod.sync_clase_oscuro(self, oscuro, transparente=transparente)
        self._conectar_tema_sistema(clave)
        if aviso:
            self.aviso(tx.TEMA_AVISO.format(tema={"sistema": tx.TEMA_SISTEMA, "claro": tx.TEMA_CLARO, "oscuro": tx.TEMA_OSCURO}.get(clave, clave)), check=True)

    def _vigilar_fondo(self):
        """Al cambiar el fondo de pantalla, el transparente claro vuelve a elegir el color de las letras."""
        from flow_lexa import fondo
        try:
            self._mon_fondo = Gio.File.new_for_path(fondo.ruta_noctalia()).monitor_file(
                Gio.FileMonitorFlags.WATCH_MOVES, None)
        except Exception:
            self._mon_fondo = None
            return

        def al_cambiar(*_a):
            if self._fondo_src:
                GLib.source_remove(self._fondo_src)
            self._fondo_src = GLib.timeout_add(400, aplicar)

        def aplicar():
            self._fondo_src = 0
            if ajustes.transparente():
                from flow_lexa import css as css_mod
                css_mod.sync_clase_oscuro(self, css_mod.oscuro_activo(Adw), transparente=True)
            return False

        self._fondo_src = 0
        self._mon_fondo.connect("changed", al_cambiar)

    def _conectar_tema_sistema(self, clave):
        """Si tema=sistema, sincroniza clase CSS cuando cambia el oscuro del SO."""
        from flow_lexa import css as css_mod
        try:
            sm = Adw.StyleManager.get_default()
        except Exception:
            return
        if self._tema_sig is not None:
            try:
                sm.disconnect(self._tema_sig)
            except Exception:
                pass
            self._tema_sig = None
        if clave != "sistema":
            return

        def al_dark(_sm, _pspec=None):
            if ajustes.tema() != "sistema":
                return
            css_mod.cambio_parejo(self)
            css_mod.sync_clase_oscuro(self, css_mod.oscuro_activo(Adw), transparente=ajustes.transparente())

        try:
            self._tema_sig = sm.connect("notify::dark", al_dark)
        except Exception:
            self._tema_sig = None

    def _capturar_atajo(self, accion, lab_k):
        dlg = Adw.AlertDialog(
            heading=tx.ATAJO_CAMBIAR,
            body=tx.ATAJO_CAPTURANDO,
        )
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.set_close_response("cancel")
        estado = {"hecho": False}

        def al_tecla(_c, keyval, _keycode, state):
            if estado["hecho"]:
                return False
            # Ignorar solo modificadores
            nom = Gtk.accelerator_name(keyval, state & Gtk.accelerator_get_default_mod_mask())
            if not nom or nom in ("Control_L", "Control_R", "Shift_L", "Shift_R",
                                  "Alt_L", "Alt_R", "Super_L", "Super_R"):
                return False
            # Preferir letra simple si no hay mods
            mods = state & Gtk.accelerator_get_default_mod_mask()
            if mods == 0:
                ch = chr(Gdk.keyval_to_unicode(keyval)) if Gdk.keyval_to_unicode(keyval) else ""
                if ch and ch.isprintable() and not ch.isspace():
                    nom = ch
                else:
                    nom = Gdk.keyval_name(keyval) or nom
            estado["hecho"] = True
            if atajos.guardar_tecla(accion, nom):
                try:
                    lab_k.set_text(nom)
                except Exception:
                    pass
                self.aviso(tx.ATAJO_AVISO.format(nom=nom), check=True)
            else:
                self.aviso(tx.TECLA_REPETIDA)
            try:
                dlg.close()
            except Exception:
                pass
            return True

        ctl = Gtk.EventControllerKey()
        ctl.connect("key-pressed", al_tecla)
        try:
            dlg.add_controller(ctl)
        except Exception:
            self.add_controller(ctl)
            self._atajo_captura = ctl
        dlg.choose(self, None, lambda *_: None)

    def _cambiar_tecla_lexa(self):
        self._cambiar_tecla(teclas.LEXA)

    def _cambiar_tecla_dictar(self):
        self._cambiar_tecla(teclas.DICTAR)

    def _etiqueta_de(self, que):
        return tecla_lexa.etiqueta() if que == teclas.LEXA else tecla_lexa.etiqueta_dictar()

    def _cambiar_tecla(self, que):
        """Captura la tecla nueva de `que` (Lexa o dictado) y la pone en tu escritorio, sea cual sea."""
        dlg = Adw.AlertDialog(
            heading=tx.TECLA_LEXA_TIT if que == teclas.LEXA else tx.TECLA_DICTAR_TIT,
            body=tx.TECLA_LEXA_BODY,
        )
        dlg.add_response("cancel", tx.BTN_CANCELAR)
        dlg.set_close_response("cancel")
        estado = {"hecho": False}
        solo_mods = ("Control_L", "Control_R", "Shift_L", "Shift_R", "Alt_L", "Alt_R",
                     "Super_L", "Super_R", "Meta_L", "Meta_R", "ISO_Level3_Shift")

        def al_tecla(_c, keyval, _keycode, state):
            if estado["hecho"]:
                return False
            nom = Gdk.keyval_name(keyval) or ""
            if not nom or nom in solo_mods or nom == "Escape":
                return False
            mods = []
            for flag, nombre in ((Gdk.ModifierType.SUPER_MASK, "SUPER"),
                                 (Gdk.ModifierType.CONTROL_MASK, "CTRL"),
                                 (Gdk.ModifierType.ALT_MASK, "ALT"),
                                 (Gdk.ModifierType.SHIFT_MASK, "SHIFT")):
                if state & flag:
                    mods.append(nombre)
            estado["hecho"] = True
            dlg.close()
            combo = " + ".join(mods + [nom])

            def trabajo():
                try:
                    tecla, activa = teclas.aplicar(que, combo)
                except ValueError as err:
                    GLib.idle_add(lambda: self.aviso(str(err)) or False)
                    return
                except Exception as err:
                    GLib.idle_add(lambda: self.aviso(error_humano(err)) or False)
                    return

                def listo():
                    for attr in ("_btn_tecla_lexa" if que == teclas.LEXA else "_btn_tecla_dictar",
                                 "_btn_tecla_lexa_arr" if que == teclas.LEXA else "_btn_tecla_dictar_arr"):
                        b = getattr(self, attr, None)
                        if b is not None:
                            try:
                                b.set_label(self._keycap_label(self._etiqueta_de(que)))
                            except Exception:
                                pass
                    nombre = tecla.replace(" + ", "+")
                    if activa:
                        self.aviso(tx.TECLA_LEXA_AVISO.format(tecla=nombre), check=True)
                    else:
                        self.aviso(tx.TECLA_LEXA_RELOAD)
                    return False
                GLib.idle_add(listo)
            threading.Thread(target=trabajo, daemon=True).start()
            return True

        ctl = Gtk.EventControllerKey()
        ctl.connect("key-pressed", al_tecla)
        try:
            dlg.add_controller(ctl)
        except Exception:
            self.add_controller(ctl)
            self._atajo_captura = ctl
        dlg.choose(self, None, lambda *_: None)

    def _refrescar_obsidian(self):
        """Muestra la carpeta y oculta (no deshabilita) lo de Obsidian si no hay."""
        raiz = paths.cerebro_raiz()
        lab = getattr(self, "_lab_obsidian", None)
        if lab is not None:
            lab.set_text(str(raiz) if raiz else tx.OBSIDIAN_NINGUNA)
            if raiz:
                lab.set_tooltip_text(str(raiz))
        btn = getattr(self, "_btn_obsidian_quitar", None)
        if btn is not None:
            btn.set_visible(bool(ajustes.leer("cerebro_carpeta")))
        card = getattr(self, "_card_confirmar_cerebro", None)
        if card is not None:
            card.set_visible(raiz is not None)
        lab_a = getattr(self, "_arranque_lab_obs", None)
        if lab_a is not None:
            try:
                lab_a.set_text(str(raiz) if raiz else tx.OBSIDIAN_NINGUNA)
            except Exception:
                pass

    def _elegir_obsidian(self, *_a):
        dlg = Gtk.FileDialog()
        dlg.set_title(tx.OBSIDIAN_ELEGIR_TIT)
        raiz = paths.cerebro_raiz()
        if raiz and raiz.is_dir():
            dlg.set_initial_folder(Gio.File.new_for_path(str(raiz)))

        def listo(d, res):
            try:
                f = d.select_folder_finish(res)
            except GLib.Error:
                return
            ruta = f.get_path() if f else None
            if not ruta:
                return
            try:
                ajustes.guardar("cerebro_carpeta", ruta)
            except Exception as err:
                self.aviso(error_humano(err))
                return
            self._refrescar_obsidian()
            self.aviso(tx.OK_OBSIDIAN_CARPETA, check=True)

        dlg.select_folder(self, None, listo)

    def _quitar_obsidian(self, *_a):
        try:
            ajustes.guardar("cerebro_carpeta", "")
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self._refrescar_obsidian()

    def _al_confirmar_cerebro(self, sw, *_a):
        try:
            ajustes.guardar("confirmar_cerebro", "1" if sw.get_active() else "0")
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.OK_CEREBRO, check=True)

    def _guardar_gcal_client(self, cid, secret):
        try:
            gcal.guardar_client(cid, secret)
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.CREDS_GUARDADAS, check=True)

    def _al_gcal_login(self):
        # Se puede tocar de nuevo si se cerró el navegador: un intento viejo que
        # vence no debe avisar error encima del nuevo.
        self._gcal_intento = intento = getattr(self, "_gcal_intento", 0) + 1

        def trabajo():
            err = []
            est = {}
            try:
                est = gcal.login(timeout=600)
            except Exception as e:
                err.append(error_humano(e))
            else:
                try:
                    gcal.sincronizar(forzar=True)
                except Exception:
                    pass  # ya entró; el estado de la Agenda muestra si falta sincronizar
            def done():
                if err:
                    if intento == self._gcal_intento:
                        self.aviso(err[0])
                else:
                    self._gcal_intento += 1
                    self.aviso(tx.ENTRASTE_COMO + (est.get("cuenta") or "Google"), check=True)
                    self._recargar()
                return False
            GLib.idle_add(done)
        threading.Thread(target=trabajo, daemon=True).start()
        self.aviso(tx.GCAL_ABRE)

    def _al_gcal_logout(self):
        try:
            gcal.logout()
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.SESION_CERRADA, check=True)
        self._recargar()

    def _al_gcal_cal(self, cid, sw):
        ids = [x for x in gcal.calendarios_elegidos() if x]
        on = sw.get_active()
        primario = False
        try:
            for c in gcal.listar_calendarios(refrescar=False):
                if c.get("id") == cid and c.get("primario"):
                    primario = True
                    break
        except Exception:
            pass
        if on:
            if cid not in ids:
                ids.append(cid)
            if primario and "primary" not in ids:
                ids.append("primary")
        else:
            ids = [x for x in ids if x != cid]
            if primario:
                ids = [x for x in ids if x != "primary"]
        try:
            gcal.set_calendarios_elegidos(ids)
        except Exception as err:
            self.aviso(error_humano(err))

    def _al_gcal_escritura(self, combo, ids):
        i = int(combo.get_selected())
        cid = ids[i] if 0 <= i < len(ids) else "primary"
        try:
            gcal.set_calendario_escritura(cid)
        except Exception as err:
            self.aviso(error_humano(err))
            return
        if combo.get_mapped():
            self._avisar_guardado()

    def _al_gcal_parser_ia(self, sw, *_a):
        try:
            ajustes.guardar("gcal_parser_ia", "1" if sw.get_active() else "0")
        except Exception as err:
            self.aviso(error_humano(err))

    def _al_gcal_resumen(self, sw, *_a):
        try:
            ajustes.guardar("gcal_resumen_activo", "1" if sw.get_active() else "0")
        except Exception as err:
            self.aviso(error_humano(err))

    def _al_gcal_resumen_voz(self, sw, *_a):
        try:
            ajustes.guardar("gcal_resumen_voz", "1" if sw.get_active() else "0")
        except Exception as err:
            self.aviso(error_humano(err))

    def _guardar_gcal_hora(self, bruto):
        s = str(bruto or "").strip().replace(".", ":")
        partes = s.split(":")
        try:
            h = int(partes[0])
            m = int(partes[1]) if len(partes) > 1 else 0
        except (TypeError, ValueError):
            self.aviso(tx.ERR_HORA)
            return
        if not (0 <= h <= 23 and 0 <= m <= 59):
            self.aviso(tx.ERR_HORA)
            return
        try:
            ajustes.guardar("gcal_resumen_hora", f"{h:02d}:{m:02d}")
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.OK_HORA_RESUMEN, check=True)

    def _guardar_ics(self, ruta):
        ruta = (ruta or "").strip()
        low = ruta.lower()
        if "://" in low and any(low.startswith(s) for s in ("http://", "https://", "webcal://")):
            self.aviso(tx.SOLO_ICS_LOCAL)
            return
        try:
            ajustes.guardar("ics_path", ruta)
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.OK_CAL_GUARDADO if ruta else tx.OK_CAL_QUITADO, check=True)

    def _guardar_ics_hosts(self, bruto):
        try:
            ajustes.guardar("ics_hosts", (bruto or "").strip())
        except Exception as err:
            self.aviso(error_humano(err))
            return
        self.aviso(tx.HOSTS_GUARDADOS, check=True)

    def _al_avisos_auto(self, sw, *_a):
        try:
            ajustes.guardar("avisos_automaticos", "1" if sw.get_active() else "0")
        except Exception as err:
            self.aviso(error_humano(err))

    def _al_sonido(self, sw, *_a):
        if getattr(self, "_sonido_sync", False):
            return
        try:
            ajustes.guardar("recordatorio_sonido", "1" if sw.get_active() else "0")
        except Exception as err:
            self.aviso(error_humano(err))
            return

    def _guardar_papelera_dias(self, bruto):
        try:
            n = int(str(bruto or "").strip())
        except (TypeError, ValueError):
            self.aviso(tx.ERR_NUMERO_DIAS)
            return False
        if n < 1:
            self.aviso(tx.ERR_MIN_DIA)
            return False
        try:
            ajustes.guardar("papelera_dias", str(n))
        except Exception as err:
            self.aviso(error_humano(err))
            return False
        self.aviso(tx.papelera_se_guarda(n), check=True)
        self._rearmar_luego("privacidad", "papelera")

    def _rearmar_luego(self, *claves_pag):
        """Otras páginas de Ajustes muestran este valor: se rearman cuando termina el clic, no en el medio."""
        def hacer():
            rearmar = getattr(self, "_ajustes_rearmar", None)
            foco = self.get_focus()
            if rearmar is not None and foco is not None and foco.is_ancestor(self._ajustes_stack):
                self.set_focus(None)
            for c in claves_pag:
                try:
                    if rearmar is not None:
                        rearmar(c)
                except Exception:
                    pass
            return False
        GLib.idle_add(hacer)


perf.instrumentar_clase(Ventana)  # no-op sin FLOW_LEXA_PERF=1
