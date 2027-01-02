"""Ventana de la barra: GTK4 + gtk4-layer-shell. Todo lo que no es GTK está en los otros módulos (probable sin
pantalla). Aquí cada llamada a GTK vive en una función chica y comentada.
Lo no verificable sin pantalla se prueba a mano."""
import argparse
import json
import math
import os
import sys
import time

from . import ojos as ojos_mod
from . import BIN, ctl, dibujo, escenas_voz, estado as E, juegos, forma, medidas as M, panel as P, texto, vozlexa
from .avisos import demonio, escenas, historial, logica, vista as avisos_vista
from . import menus as menus_mod
from .menus import avisos as menu_avisos, musica as musica_menu, apagar as apagar_menu
from . import anim, colores, widgets
from .menus import base as menus_base, io as menus_io

NS = "lexa"              # namespace de la capa: Hyprland lo usa para blur / ignorealpha
NS_FUERA = "lexa-fuera"  # superficie transparente que atrapa clics fuera de un menú abierto
APP_ID = "ar.lexa.barra"
T_PRUEBA = 1.0           # instante fijo del modo prueba (ticker estable)
ROTA_CADA = 4.8
POLL_VOZ_MS = 100        # cada cuánto se lee voz_estado (como POLL_MS de voz-isla)


# ================================================================ lógica pura (sin GTK)
def parsear_cli(argv):
    p = argparse.ArgumentParser(prog="voz-barra", description="Barra Lexa (GTK4 + layer-shell + Cairo).")
    p.add_argument("--prueba", action="store_true", help="vidrio opaco, datos de fixtures, reloj fijo 10:54 jue 5 nov 2026")
    p.add_argument("--menu", metavar="NOMBRE", help="abre este menú al arrancar")
    p.add_argument("--sin-animacion", action="store_true", help="los resortes saltan al destino")
    p.add_argument("--nombre-dbus", default=APP_ID,
                   help="nombre D-Bus del demonio de avisos (solo con --avisos; por defecto org.lexa.Notifications)")
    p.add_argument("--avisos", action="store_true",
                   help="reclama el nombre D-Bus de avisos (por defecto NO: no pelea con Noctalia)")
    p.add_argument("--escena", metavar="NOMBRE", choices=escenas.ESCENAS,
                   help="con --png: dibuja una escena de aviso (" + ", ".join(escenas.ESCENAS) + ")")
    p.add_argument("--voz", metavar="NOMBRE", choices=vozlexa.ESCENAS_CTL,
                   help="con --png: dibuja una escena de la voz (" + ", ".join(vozlexa.ESCENAS_CTL) + ")")
    p.add_argument("--musica", action="store_true", help="con --prueba: el chip de música con el tema de ejemplo (fixtures/musica.json)")
    p.add_argument("--png", metavar="RUTA", help="renderiza un cuadro a PNG con cairo puro (sin GTK) y sale")
    p.add_argument("--escala", type=float, default=1.0, metavar="N", help="con --png: resolución (1.5 = igual que la pantalla)")
    a = p.parse_args(argv)
    if a.menu and a.menu not in M.MENUS:
        p.error("menú desconocido: " + a.menu + " (" + ", ".join(sorted(M.MENUS)) + ")")
    return a


def estado_inicial(prueba):
    """Estado de arranque: en prueba, el fixture (hora fija, ws 2 de 5); si no, vacío hasta que lleguen las fuentes."""
    if prueba:
        return E.Estado(E.cargar_fixture("estado"))
    return E.Estado()


def con_musica(est, a):
    """--prueba --musica: el estado trae el tema del fixture (chip visible)."""
    if a.prueba and getattr(a, "musica", False):
        est.poner("musica", E.cargar_fixture("musica"))
    return est


def renderizar_png(a):
    """--png: un cuadro de la barra con cairo puro. Con --menu, con el panel ya abierto (sin animación)."""
    forma.ESCALA[0] = min(4.0, max(1.0, getattr(a, "escala", 1.0) or 1.0))
    if a.escena:
        escenas.escena_png(a.escena, a.png, prueba=a.prueba)
        return 0
    if a.voz:
        escenas_voz.escena_png(a.voz, a.png, prueba=a.prueba)
        return 0
    est = con_musica(estado_inicial(a.prueba), a)
    pn = P.Panel(reduce=True)
    if menus_mod.es_nuevo(a.menu):
        return renderizar_menu_png(a, est, pn)
    if a.menu:
        est.poner("menu", a.menu)
        pn.abrir(a.menu)
    pw, ph, cx = pn.forma()
    dibujo.render_png(a.png, est.copia(), T_PRUEBA, None, pw, ph, cx, prueba=a.prueba)
    return 0


def datos_menu(nombre, prueba, ahora, io=None, dnd=False):
    """Datos de un menú: fixtures en --prueba; si no, los reales (bloquea: la ventana lo llama en un hilo)."""
    if prueba:
        d = menus_mod.fixture(nombre, ahora)
        if nombre == "control":
            d["dnd"] = bool(dnd)
        return d
    mod = menus_mod.modulo(nombre)
    return mod.cargar(io, dnd=dnd) if nombre == "control" else mod.cargar(io)


def modo_teclado(menu, teclado, juego):
    """Quién tiene el teclado, como nombre de KeyboardMode. `juego`: None, "toma" (recién tocaste el juego: lo pide) o "tiene"
    (a pedido: cambiar de ventana o de escritorio lo suelta). Fuera de eso la barra nunca lo toma."""
    if menu == "buscar":
        return "EXCLUSIVE" if teclado else "ON_DEMAND"
    if menu is not None:
        return "EXCLUSIVE" if teclado else "NONE"
    return {"toma": "EXCLUSIVE", "tiene": "ON_DEMAND"}.get(juego, "NONE")


def toma_teclado(antes, ahora):
    """¿Este clic en el panel le da el teclado al juego? Solo si el juego ya estaba a la vista: abrir la pestaña no alcanza."""
    return antes == "juego" and ahora == "juego"


def clave_contenido(menu, escena, partida, abierta):
    """Identifica lo que muestra el panel de la voz: si cambia, lo viejo se funde con lo nuevo en vez de saltar."""
    if escena == "juego":
        return "%s:juego:%s" % (menu, partida)
    if escena == "charla":
        return "%s:charla:%s" % (menu, bool(abierta))
    return menu + ":" + escena if escena in ("agenda", "capacidades") else menu


def ahora_de(prueba):
    import datetime
    from .fuentes import menus as fdatos
    return fdatos.ahora_prueba() if prueba else datetime.datetime.now()


def construir_menu(nombre, datos, prueba, pest=None):
    """`pest`: pestaña del panel de Lexa desde la que se abrió (Correo, Música): mismo ancho y mismo pie que las demás."""
    if not pest:
        return menus_mod.modulo(nombre).construir(datos, ahora=ahora_de(prueba))
    return escenas_voz.con_pestanas(menus_mod.modulo(nombre).construir(datos, ahora=ahora_de(prueba), ancho=M.PW_P), pest)


def renderizar_menu_png(a, est, pn, ui=None, datos=None):
    """--menu <nuevo> --png: el menú anclado bajo su gadget, con cairo puro (misma ruta que la ventana)."""
    barra = dibujo.Barra(prueba=a.prueba)
    if os.environ.get("LEXA_NODIBUJA"):                  # diagnóstico: sin dibujo, mide el costo del resto (GTK + animación)
        barra.dibujar = lambda *a_, **k_: None
    it = next((i for i in barra.items(est.copia()) if i.get("menu") == a.menu), None)
    from . import caratula as _caratula
    _caratula.SINCRONO[0] = True                         # PNG: el ambiente de la tapa se calcula en el acto
    datos = datos if datos is not None else datos_menu(a.menu, a.prueba, ahora_de(a.prueba))
    m = construir_menu(a.menu, datos, a.prueba)
    est.poner("menu", a.menu)
    pn.abrir(a.menu, dibujo.centro_x(it) if it else None, it["w"] if it else 0, (m.pw, m.ph))
    pw, ph, cx = pn.forma()
    dibujo.render_png(a.png, est.copia(), T_PRUEBA, None, pw, ph, cx, prueba=a.prueba,
                      contenido=lambda cr, cx_, pw_, ph_: m.dibujar(cr, cx_, pw_, ph_, 10.0, ui or {}))
    return 0


# ================================================================ GTK (no se prueba sin pantalla)
def cargar_gtk():
    """Importa GTK4 + Gtk4LayerShell. RuntimeError con mensaje claro si falta algo (GTK3 no sirve)."""
    os.environ.setdefault("GSK_RENDERER", "cairo")
    try:
        import gi
        gi.require_version("Gtk", "4.0")
        gi.require_version("Gdk", "4.0")
        gi.require_version("Gtk4LayerShell", "1.0")
        from gi.repository import Gdk, Gio, GLib, Gtk, Gtk4LayerShell
        import cairo
    except (ImportError, ValueError) as e:
        raise RuntimeError(f"falta GTK4 / Gtk4LayerShell: {e}") from e
    if not Gtk4LayerShell.is_supported():
        raise RuntimeError("el compositor no soporta layer-shell")
    return Gtk, Gdk, GLib, Gio, Gtk4LayerShell, cairo


def monitor_barra():
    """Monitor de la barra: LEXA_MONITOR (conector, p. ej. HDMI-A-1) o la pantalla interna (eDP*). Sin esto, con un
    monitor externo conectado el compositor podía poner la barra en el externo. None = que elija Hyprland."""
    try:
        from gi.repository import Gdk
        mons = Gdk.Display.get_default().get_monitors()
        lista = [mons.get_item(i) for i in range(mons.get_n_items())]
    except Exception:  # noqa: BLE001
        return None
    quiero = os.environ.get("LEXA_MONITOR", "")
    for m in lista:
        if quiero and m.get_connector() == quiero:
            return m
    return next((m for m in lista if (m.get_connector() or "").startswith("eDP")), None)


def preparar_layer_shell(L, win):
    """Capa TOP del namespace 'lexa', anclada arriba+izq+der (ancho completo), zona exclusiva = 79 (alto de la
    barra + margen: las ventanas empiezan debajo) y teclado a pedido (EXCLUSIVE solo con el buscador abierto)."""
    L.init_for_window(win)
    L.set_namespace(win, NS)
    mon = monitor_barra()
    if mon is not None:
        L.set_monitor(win, mon)
    L.set_layer(win, L.Layer.TOP)
    for borde in (L.Edge.TOP, L.Edge.LEFT, L.Edge.RIGHT):
        L.set_anchor(win, borde, True)
        L.set_margin(win, borde, 0)
    L.set_anchor(win, L.Edge.BOTTOM, False)
    L.set_exclusive_zone(win, M.YB)
    L.set_keyboard_mode(win, L.KeyboardMode.NONE)    # sin teclado: no le roba el foco a la terminal (solo el buscador lo pide)


def preparar_layer_shell_fuera(L, win):
    """Superficie OVERLAY de pantalla completa, transparente, sin zona exclusiva (-1), solo para capturar el
    clic fuera del menú. Existe únicamente mientras hay un menú abierto."""
    L.init_for_window(win)
    L.set_namespace(win, NS_FUERA)
    mon = monitor_barra()
    if mon is not None:
        L.set_monitor(win, mon)
    L.set_layer(win, L.Layer.OVERLAY)
    for borde in (L.Edge.TOP, L.Edge.LEFT, L.Edge.RIGHT, L.Edge.BOTTOM):
        L.set_anchor(win, borde, True)
    L.set_exclusive_zone(win, -1)
    L.set_keyboard_mode(win, L.KeyboardMode.NONE)


def aplicar_css(Gtk, Gdk):
    """Ventana sin fondo propio: lo que se ve es solo lo que dibuja Cairo."""
    prov = Gtk.CssProvider()
    css = "window.lexa-barra, window.lexa-fuera { background: none; }"
    try:
        prov.load_from_string(css)           # GTK >= 4.12
    except AttributeError:
        prov.load_from_data(css.encode())
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)


def aplicar_region_fuera(win, cairo, rects, pantalla=(1920, 1200)):
    """La superficie de 'clic afuera' recibe clics en toda la pantalla MENOS la barra y el panel."""
    surf = win.get_surface()
    if surf is None:
        return False
    reg = cairo.Region(cairo.RectangleInt(0, 0, pantalla[0], pantalla[1]))
    for x, y, w, h in rects:
        reg.subtract(cairo.RectangleInt(x, y, w, h))
    surf.set_input_region(reg)
    return True


def crear_area(Gtk, ancho, alto, alto_activo):
    """Área de dibujo que le pide a GTK solo la franja activa (barra + panel + sombra) en vez de toda la superficie
    ancho x alto (1920 x 1014 = 7,8 MB subidos a la GPU en cada cuadro). Mismas coordenadas que antes (origen 0,0).
    Solo con LEXA_AREA_ACTIVA=1 (experimento del plan 004: no bajó la CPU, quedó apagado). Si no, o ante cualquier fallo,
    Gtk.DrawingArea de siempre."""
    def completa():
        da = Gtk.DrawingArea()
        da.set_content_width(ancho)
        da.set_content_height(alto)
        return da
    if not os.environ.get("LEXA_AREA_ACTIVA"):
        return completa()
    try:
        import gi
        gi.require_version("Graphene", "1.0")
        from gi.repository import Graphene

        class AreaActiva(Gtk.Widget):
            __gtype_name__ = "LexaAreaActiva"

            def __init__(self):
                super().__init__()
                self._f = None

            def set_draw_func(self, f):
                self._f = f

            def do_measure(self, orientation, _for_size):
                n = ancho if orientation == Gtk.Orientation.HORIZONTAL else alto
                return (n, n, -1, -1)

            def do_snapshot(self, snapshot):
                if self._f is None:
                    return
                a = max(1, min(alto, int(math.ceil(alto_activo()))))
                cr = snapshot.append_cairo(Graphene.Rect().init(0, 0, ancho, a))
                self._f(self, cr, ancho, a)
        return AreaActiva()
    except Exception:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        return completa()


def escala_ventana(win):
    """Escala real de la pantalla donde está la barra (1,5 en la Zenbook). El dibujo de GTK llega con coordenadas
    lógicas y no la dice: sin esto las capas guardadas salían a 1x, estiradas y borrosas."""
    surf = win.get_surface()
    if surf is None:
        return 1.0
    try:
        return float(surf.get_scale())             # GTK >= 4.12: la fraccionaria
    except AttributeError:
        return float(surf.get_scale_factor())


def aplicar_region_entrada(win, cairo, rects):
    """Gdk.Surface.set_input_region: solo estos rectángulos reciben clics; el resto deja pasar."""
    surf = win.get_surface()
    if surf is None:
        return False
    reg = cairo.Region()
    for x, y, w, h in rects:
        reg.union(cairo.RectangleInt(x, y, w, h))
    surf.set_input_region(reg)
    return True


def mostrar(a):
    Gtk, Gdk, GLib, Gio, L, cairo = cargar_gtk()
    aplicar_css(Gtk, Gdk)
    est = con_musica(estado_inicial(a.prueba), a)
    barra = dibujo.Barra(prueba=a.prueba)
    pn = P.Panel(reduce=P.sin_animacion(a.sin_animacion))
    if pn.reduce:
        os.environ["LEXA_SIN_ANIMACION"] = "1"     # reducir movimiento: interruptor, escritorios y fundidos saltan al destino
    S = {"ui": {}, "items": None, "rects": None, "tick": None, "t0": time.monotonic(), "t_prev": None,
         "fuera": None, "win": None, "ver": -1, "dnd_antes": None}
    app = Gtk.Application(application_id=APP_ID, flags=Gio.ApplicationFlags.NON_UNIQUE)
    # ---- avisos: la lógica (historial, cola, DND) vive siempre; el nombre D-Bus se reclama solo con --avisos
    svc = logica.Gestor(historial.Historial(), al_cambiar=lambda: GLib.idle_add(on_cambio))
    S["escena"], S["menu_av"], S["uic"] = None, None, {}
    S["t_abierto"], S["reloj_av"], S["t_av"], S["cx_av"] = time.monotonic(), None, 0.0, None
    S["nm"], S["cx_nm"], S["arr"], S["arr_t"] = None, None, None, 0.0     # menú nuevo abierto, ancla, arrastre de deslizador
    S["juegos"], S["juego_modo"], S["mem_pares"] = {}, "memoria", juegos.NIVELES[0]      # cada partida sigue donde quedó al cambiar de pestaña o cerrar el panel
    S["tec_juego"], S["encima"], S["encima_t"] = None, False, None      # teclado de los juegos y mouse sobre el panel de la voz
    S["voz_ui"] = {}                                                                          # lo que tocaste en la escena (ruta, resumen, juego)
    S["voz"], S["voz_dec"], S["voz_clave"], S["voz_esc"], S["voz_est"] = vozlexa.Voz(), None, None, None, {}   # la VOZ
    S["t_dib"] = T_PRUEBA
    from .teclas import VigiaTeclas
    S["teclas"] = VigiaTeclas(lambda: GLib.idle_add(tecla_afuera),
                              lambda: GLib.idle_add(esc_fisico))
    from concurrent.futures import ThreadPoolExecutor
    cargas = ThreadPoolExecutor(max_workers=3, thread_name_prefix="cargas")      # lecturas al abrir un menú: no esperan a las acciones
    trabajo = ThreadPoolExecutor(max_workers=1, thread_name_prefix="menus")      # cargas y acciones, fuera del hilo de dibujo
    io_menus = menus_io.IO(dnd=lambda v: GLib.idle_add(lambda: (svc.set_dnd(v), False)[1]))

    def items():
        # la disposición depende solo del estado visible: se recalcula cuando cambia la versión del estado
        if S["items"] is None or S["ver"] != est.version:
            S["items"], S["ver"] = barra.items(est.copia()), est.version
        return S["items"]

    def cambio(clave, valor):
        """Llamado desde hilos de las fuentes: pasa el cambio al hilo principal de GTK."""
        GLib.idle_add(aplicar_dato, clave, valor)

    def animar_volumen(valor):
        """El número del volumen cuenta suave hasta el valor nuevo (~220 ms, ease-out) en vez de saltar."""
        viejo = (est.copia().get("volumen") or {}).get("pct")
        nuevo = valor.get("pct")
        S["vol_obj"] = valor
        if pn.reduce or viejo is None or nuevo is None or S["arr"] is not None or abs(nuevo - viejo) < 2:
            return False
        t0, dur = time.monotonic(), 0.22

        def paso():
            if S.get("vol_obj") is not valor:              # llegó otro valor: esa animación manda
                return False
            u = min(1.0, (time.monotonic() - t0) / dur)
            v = viejo + (nuevo - viejo) * (1 - (1 - u) ** 3)
            if est.poner("volumen", dict(valor, pct=nuevo if u >= 1 else round(v))):
                S["items"] = None
                pedir_cuadro()
            return u < 1
        GLib.timeout_add(16, paso)
        return True

    def aplicar_dato(clave, valor):
        if clave == "volumen" and animar_volumen(valor):
            return GLib.SOURCE_REMOVE
        if clave == "bateria" and valor.get("presente"):         # historial de 24 h del menú Batería (solo si cambió)
            from .fuentes import menus as fdatos
            fdatos.anotar_bateria(valor["pct"], valor.get("cargando"))
        if est.poner(clave, valor):
            S["items"] = None
            if clave in ("musica", "spotify"):
                musica_cambio(valor, clave)
            pedir_cuadro(dibujo.WS_DUR + .05 if clave == "ws" else 0.0)    # la pastilla del escritorio viaja
        return GLib.SOURCE_REMOVE

    # ---- música: eventos del --follow; el eq late a ~20 cuadros/s solo mientras suena
    def musica_cambio(m, clave="musica"):
        n = S["nm"]
        if n is not None and n["nombre"] == "musica" and S["arr"] is None and clave == musica_menu.fuente_de(n.get("pest")):
            if m.get("presente") or n["datos"] is not None:
                n["datos"] = musica_menu.datos_de_estado(m, n["datos"])
                rearmar_nuevo()
        if m.get("sonando") and not S.get("anim_musica"):
            S["anim_musica"] = True
            GLib.timeout_add(140 if pn.reduce else 50, anim_musica)     # reducir movimiento: el ritmo de antes

    def anim_musica():
        if not est.copia()["musica"].get("sonando"):
            S["anim_musica"] = False
            pedir_cuadro()                       # un último cuadro: el eq queda quieto
            return GLib.SOURCE_REMOVE
        pedir_cuadro()
        return GLib.SOURCE_CONTINUE

    def progreso_musica():
        """Con el menú abierto: la barra y los tiempos avanzan solos (interpolación, sin consultar a playerctl)."""
        n = S["nm"]
        if n is None or n["nombre"] != "musica" or pn.menu != "musica":
            S["prog_musica"] = False
            return GLib.SOURCE_REMOVE
        if n["datos"] is not None and n["datos"].get("sonando") and S["arr"] is None:
            n["menu"] = construir_menu("musica", n["datos"], a.prueba, n.get("pest"))
            pedir_cuadro()
        return GLib.SOURCE_CONTINUE

    # el ambiente de la tapa (fondo y acento de la pestaña Música) se calcula en un hilo: al quedar listo, un cuadro
    # más y el fundido de 0,6 s (anim.cambio). Solo si el panel de Música está abierto: cerrado no se pide nada.
    def ambiente_listo():
        if pn.menu == "musica":
            pedir_cuadro(0.7)
        return False
    from . import caratula as _caratula
    _caratula.AL_LISTO[:] = [lambda: GLib.idle_add(ambiente_listo)]

    # ---- avisos (hilo principal)
    def sincronizar():
        for k, v in svc.estado().items():
            if est.poner(k, v):
                S["items"] = None

    def on_cambio():
        """Algo cambió en los avisos (llegó, venció, se cerró, DND, leído): estado, panel y reloj al día."""
        sincronizar()
        if not svc.linea:
            if S.get("linea_t"):
                GLib.source_remove(S["linea_t"])
            S["linea_t"], S["linea_prog"] = None, None
        elif svc.linea != S.get("linea_prog"):     # aviso sin tarjeta (Dictado): una línea en la isla y se va sola
            # un solo reloj por línea: antes cada on_cambio (cualquier cambio de avisos) sumaba otro y un reloj viejo
            # podía borrar antes de tiempo una línea nueva
            if S.get("linea_t"):
                GLib.source_remove(S["linea_t"])

            def fin_linea():
                S["linea_t"], S["linea_prog"] = None, None
                svc.limpiar_linea()
                return False
            S["linea_prog"] = svc.linea
            S["linea_t"] = GLib.timeout_add_seconds(logica.SEG_LINEA, fin_linea)
        refrescar_aviso()
        arrancar_reloj_avisos()
        if pn.menu == "avisos":
            armar_menu_avisos()
        pedir_cuadro()
        return GLib.SOURCE_REMOVE

    def refrescar_aviso():
        """El aviso usa el panel central salvo que haya un menú abierto (el menú tiene prioridad)."""
        esc = avisos_vista.escena_de(svc.escena())
        S["escena"] = esc
        if esc is not None and (pn.menu in (None, "aviso") or voz_duena()) and not (mirar_abierto() and voz_duena()):
            if pn.menu is None:
                S["t_abierto"] = time.monotonic()
            pn.abrir("aviso", tam=(esc.pw, esc.ph))
            pedir_cuadro(0.7)
        elif esc is None and pn.menu == "aviso":
            pn.cerrar()
            refrescar_voz()

    # ---- la VOZ de Lexa: escenas en el panel central y estado del Nudo / botón Charla
    def voz_duena():
        """El panel 'lexa' lo abrió la voz (no un menú pedido con `menu lexa`)."""
        return pn.menu == "lexa" and S.get("menu_est") is None

    def mirar_abierto():
        """voz-ojos mirar tiene su panel abierto en la barra (escena 'mirar')."""
        return (S.get("voz_dec") or {}).get("escena") == "mirar"

    def refrescar_voz():
        esc = S["voz_esc"]
        idm = ((S.get("voz_dec") or {}).get("datos") or {}).get("id") if mirar_abierto() else None
        if esc is not None and idm and idm != S.get("ojos_tomado"):
            S["ojos_tomado"] = idm       # una sola vez por pregunta: si después abrís otro menú a mano, se respeta
            if pn.menu == "aviso":
                pn.cerrar()                 # el aviso sigue en su cola y en el historial; solo cede el panel
            elif pn.menu is not None and not voz_duena():
                cerrar_menu()               # lo que Lexa mira tiene prioridad sobre el menú abierto (la música sigue sonando; los avisos esperan)
        if esc is not None and (pn.menu is None or voz_duena()):
            if pn.menu is None:
                S["t_abierto"] = time.monotonic()
            pn.abrir("lexa", tam=(esc.pw, esc.ph))
        elif esc is None and voz_duena():
            pn.cerrar()

    def sondear_voz():
        """Cada ~100 ms: lee voz_estado.estado_efectivo() y compañía. Una falla de lectura nunca tumba la barra."""
        try:
            dec = S["voz"].sondear()
        except Exception as e:
            from .fuentes import registrar_lanza
            registrar_lanza(["voz-error", repr(e)[:120]])
            return GLib.SOURCE_CONTINUE
        if dec["escena"] == "juego":
            nd = juegos.avanzar(partida(), time.time())        # tapar las cartas, pasar de pregunta
            if nd is not None:
                S["juegos"][clave_partida()] = juegos.anotar(nd)
        S["voz_dec"] = dec
        al_cambiar_escena(dec["escena"])
        S["voz_est"] = vozlexa.para_barra(dec)
        sincronizar_fuera()
        est.poner("voz", {k: dec[k] for k in ("escena", "estado", "charla", "modo", "origen")})
        k = vozlexa.clave(dec) + json.dumps(tocado(dec["escena"]), sort_keys=True, default=str)
        if not dec["escena"]:
            S["voz_ui"].clear()
        if k != S["voz_clave"]:
            S["voz_clave"] = k
            S["voz_esc"] = escenas_voz.construir(dec["escena"], datos_voz(dec)) if dec["escena"] else None
            refrescar_voz()
            pedir_cuadro(0.7)
        if dec["animar"] and (not dec["escena"] or escenas_voz.se_mueve(dec["escena"], datos_voz(dec))):
            pedir_cuadro(0.25)
        return GLib.SOURCE_CONTINUE

    def datos_voz(dec):
        """Datos de la escena con lo que el usuario tocó en ella (modo de la ruta, resumen elegido, partida del juego)."""
        d = dict(dec["datos"], **(tocado(dec["escena"]) or {}))
        if dec["escena"] == "agenda" and "mails" not in d:      # Hoy: solo para el puntito de Correo del pie (caché, nunca consulta)
            d["mails"] = vozlexa.mails_hoy()
        return d

    def tocado(escena):
        return partida() if escena == "juego" else S["voz_ui"].get(escena)

    def clave_partida():
        return "memoria:%d" % S["mem_pares"] if S["juego_modo"] == "memoria" else S["juego_modo"]      # una partida por nivel

    def partida():
        k = clave_partida()
        if k not in S["juegos"] or juegos.quedo_vieja(S["juegos"][k]):
            S["juegos"][k] = juegos.anotar(juegos.nuevo(S["juego_modo"], None, S["mem_pares"]))
        return S["juegos"][k]

    def jugar(d):
        """Guarda la jugada (y el récord si terminó) y mantiene el panel abierto."""
        S["juegos"][clave_partida()] = juegos.anotar(d)
        S["voz"].forzar("juego", vozlexa.SEG_PANEL)

    def ir_pestana(menu):
        """Las pestañas del pie, siempre en el mismo panel: Hoy, Juegos y Más son escenas; Correo y Música, menús con el mismo pie."""
        if menu in ("correo", "musica"):
            abrir_menu(menu, pest=menu)
            return
        if menu == "charla":
            cerrar_menu()
            abrir_chat()
            S["voz_clave"] = None
            sondear_voz()
            return
        if menu == "hoy":
            vozlexa.elegir_dia(None)
            menu = "agenda"
        S["voz_ui"].clear()
        S["voz"].forzar(menu, vozlexa.SEG_PANEL)
        S["voz_clave"] = None
        cerrar_menu()
        sondear_voz()
        pedir_cuadro(0.4)

    def tocar_voz(escena, **cambios):
        """Guarda un cambio de la escena y la mantiene abierta un rato más (la forzada vence sola a los 8 s)."""
        S["voz_ui"].setdefault(escena, {}).update(cambios)
        S["voz"].forzar(escena, vozlexa.SEG_INTERACTIVA)

    def lanzar_voz(cmd, **kw):
        if a.prueba:
            from .fuentes import registrar_lanza
            registrar_lanza(["(prueba, no se lanza)"] + list(cmd))
            return None
        return vozlexa.lanzar(cmd, **kw)

    def charla_clic(clic):
        """Botón Oído de la barra: prende o apaga el oído (voz-escucha) a mano. Por defecto está apagado; prendido escucha
        "Lexa, <orden>" sin parar hasta que lo apagues. El clic derecho no hace nada."""
        if clic == "der":
            return
        dec = S["voz_dec"] or {}
        if a.prueba:
            from .fuentes import registrar_lanza
            registrar_lanza(["(prueba) oído", "apagar" if dec.get("charla") == "on" else "encender"])
        elif dec.get("charla") == "on":
            apagar_oido()
        elif dec.get("chat"):
            lanzar_voz(vozlexa.comando_charla("apagar"))   # se ve prendido por el modo charla: tocarlo lo apaga
        else:
            encender_oido()
        S["voz"].olvidar_charla()
        GLib.timeout_add(500, lambda: (S["voz"].olvidar_charla(), sondear_voz(), False)[2])

    def abrir_chat():
        """Pestaña Charla del menú: el modo charla (chat hablado con Lexa). Si ya está corriendo, solo muestra el panel."""
        dec = S["voz_dec"] or {}
        if not dec.get("chat"):
            lanzar_voz(vozlexa.comando_charla("encender"))
            S["voz"].olvidar_chat()
        S["voz"].forzar("ninguna")

    def accion_voz(z):
        """Clic en una zona de la escena de voz."""
        i, dec = z["id"], S["voz_dec"] or {}
        if i == "deshacer":
            cmd = vozlexa.cmd_deshacer(dec.get("datos"))
            if cmd:
                lanzar_voz(cmd)
                d = dec["datos"]["deshacer"]
                S["voz"].deshecho(d.get("id"))
        elif i == "entrar":
            cmd = vozlexa.cmd_entrar(z.get("link"))
            if cmd:
                lanzar_voz(cmd)
        elif i == "nomolestar":
            if not a.prueba:
                vozlexa.alternar_no_molestar()
            pedir_cuadro()
            if S["voz"].forzada is not None:
                S["voz"].forzar(S["voz"].forzada[0], vozlexa.SEG_PANEL)
        elif i == "cerrar":
            descartar_todo()
            return
        elif i.startswith("dia:"):
            vozlexa.elegir_dia(i[4:])
            S["voz_ui"].get("agenda", {}).pop("desde", None)      # otro día: el horario arranca en su lugar de siempre
            S["voz"].forzar("agenda", vozlexa.SEG_PANEL)
            S["voz_clave"] = None
            sondear_voz()
            pedir_cuadro(0.4)
        elif i.startswith("tab:"):
            if z.get("menu"):
                ir_pestana(z["menu"])
            return
        elif i.startswith("ir:"):               # un renglón de "Qué puedo hacer" que abre algo
            if z.get("menu") == "buscar":
                abrir_menu("buscar", next((it for it in items() if it.get("menu") == "buscar"), None))
            elif z.get("menu"):
                ir_pestana(z["menu"])
            return
        elif i.startswith("r:"):
            tocar_voz("resumen", modo=i[2:])
        elif i.startswith("modo:"):
            tocar_voz("ruta", modo=i[5:])
        elif i in ("maps", "fuentes"):
            cmd = vozlexa.cmd_entrar(z.get("link"))
            if cmd:
                lanzar_voz(cmd)
        elif i == "importantes":
            ir_pestana("correo")
            return
        elif i == "otra" and dec.get("escena") == "juego":
            jugar(escenas_voz.juego_reiniciar(partida()))
        elif i[:2] in ("g:", "n:") and dec.get("escena") == "juego":        # otro juego u otro nivel: su partida sigue donde quedó
            if i[0] == "g":
                S["juego_modo"] = i[2:]
            else:
                S["mem_pares"] = int(i[2:])
            if juegos.terminado(partida()):
                jugar(escenas_voz.juego_reiniciar(partida()))
            else:
                S["voz"].forzar("juego", vozlexa.SEG_PANEL)
        elif i.startswith("m:") and dec.get("escena") == "juego":
            jugar(juegos.memoria_tocar(partida(), int(i[2:]), time.time()))
        elif i.startswith("t:") and dec.get("escena") == "juego":
            jugar(juegos.trivia_responder(partida(), int(i[2:]), time.time()))
        elif i == "sig" and dec.get("escena") == "juego":
            jugar(juegos.siguiente(partida()))
        elif i.startswith("k:") and dec.get("escena") == "juego":
            jugar(juegos.calculo_responder(partida(), int(i[2:])))
        elif i.startswith("j:") and dec.get("escena") == "juego" and hasattr(juegos, "accion"):
            nd = juegos.accion(partida(), i[2:], time.time())      # acciones nuevas de los juegos (comodín, categoría, modo de cálculo…): las resuelve juegos.accion
            if nd is not None:
                jugar(nd)
        elif i == "gmail" or i.startswith("mail:"):                # Hoy: la bandeja o un mail, en Chrome con la cuenta guardada
            if not a.prueba:
                io_menus.abrir_gmail(hilo=z.get("hilo"), asunto=z.get("asunto"), redactar=bool(z.get("redactar")))
            else:
                from .fuentes import registrar_lanza
                registrar_lanza(["(prueba) gmail", "hilo" if z.get("hilo") else "asunto" if z.get("asunto") else "bandeja"])
            if S["voz"].forzada is not None:
                S["voz"].forzar(S["voz"].forzada[0], vozlexa.SEG_PANEL)
        elif i == "apagar_charla":               # botón Apagar del panel de charla: corta el modo charla
            lanzar_voz(vozlexa.comando_charla("apagar"))
            S["voz"].olvidar_chat()
            S["voz"].forzar("ninguna")
        elif i == "apagar":                      # botón redondo de la cinta: apaga el oído, igual que el botón Oído
            if dec.get("charla") == "on":
                charla_clic("izq")
        elif i == "chat_mic":                    # micrófono del campo "Escribile o hablale": entra al modo charla
            abrir_chat()
        elif i == "pausar":                      # (sin uso: el oído no se pausa a mano)
            charla_clic("der")
        elif i == "historial":                   # botón Historial de Charlando: abre / cierra los últimos turnos
            tocar_voz("charla", historial_abierto=not (S["voz_ui"].get("charla") or {}).get("historial_abierto"))
        elif i == "copiar":
            if not a.prueba:
                vozlexa.copiar(z.get("texto", ""))
        elif i == "ojos_cerrar":
            cerrar_ojos()
        elif i.startswith("ojos_buscar:") and dec.get("escena") == "mirar":      # solo buscar el NOMBRE en Google, nunca una URL del modelo
            try:
                o = dec["datos"]["opciones"][int(i[12:])]
            except (ValueError, IndexError, KeyError, TypeError):
                o = None
            cmd = ojos_mod.cmd_buscar(o["nombre"]) if o else None
            if cmd:
                lanzar_voz(cmd)
        elif i.startswith("aviso:"):
            S["voz"].clic_aviso(int(i[6:]))
        sondear_voz()

    def mouse_encima(dentro):
        """El mouse entró o salió del panel de la voz. En la charla abre la respuesta completa (y la vuelve a achicar); en los
        juegos, al salir se devuelve el teclado. La demora evita que cruzar la pantalla con el mouse lo abra."""
        dentro = bool(dentro) and voz_duena()
        if dentro == S["encima"]:
            return
        S["encima"] = dentro
        if S["encima_t"] is not None:
            GLib.source_remove(S["encima_t"])

        def aplicar():
            S["encima_t"] = None
            # se anota aunque ahora se vea otra escena: si el mouse se va mientras tanto, la charla tiene que volver chica
            S["voz_ui"].setdefault("charla", {})["abierta"] = S["encima"]
            if (S["voz_dec"] or {}).get("escena") == "charla":
                sondear_voz()
            if not S["encima"] and S["tec_juego"]:
                S["tec_juego"] = None
                sincronizar_fuera()
            return False
        S["encima_t"] = GLib.timeout_add(130 if dentro else 180, aplicar)

    def al_cambiar_escena(escena):
        """Sin panel no hay mouse encima: la próxima vez que salga, arranca chico. Y si se llega a la charla desde las pestañas,
        el próximo movimiento del mouse sobre ella cuenta como entrar."""
        if not escena or (escena == "charla" and S["encima_t"] is None and "abierta" not in (S["voz_ui"].get("charla") or {})):
            S["encima"] = False

    def al_activar(*_):
        """La barra perdió el teclado (cambiaste de ventana o de escritorio): el juego lo suelta del todo. Si quedara «a pedido»,
        Hyprland se lo devolvería al mover el mouse sobre el panel."""
        if S["tec_juego"] == "tiene" and not S["win"].is_active():
            S["tec_juego"] = None
            sincronizar_fuera()

    def tomar_teclado():
        """Tocaste el juego: 1 a 4 y Enter son para él hasta que saques el mouse, lo cierres o cambies de ventana."""
        if S["tec_juego"] and S["win"] is not None and S["win"].is_active():
            return
        S["encima"], S["tec_juego"] = True, "toma"
        sincronizar_fuera()

        def a_pedido():                      # exclusivo solo un instante: alcanza para que Hyprland le dé el foco
            if S["tec_juego"] == "toma":
                S["tec_juego"] = "tiene"
                sincronizar_fuera()
            return False
        GLib.timeout_add(80, a_pedido)

    def cerrar_ojos():
        """Esc o ×: cierra el panel de ojos (borra el JSON y la miniatura)."""
        S["voz"].ojos.cerrar()
        S["voz_clave"] = None
        sondear_voz()
        pedir_cuadro(0.7)

    def forzar_voz(nombre, seg):
        S["voz_ui"].clear()
        S["voz"].forzar(nombre, seg)
        S["voz_clave"] = None
        sondear_voz()

    def arrancar_reloj_avisos():
        # vencimientos: un cronómetro de 100 ms que solo existe mientras haya avisos mostrándose
        if S["reloj_av"] is None and svc.activos:
            S["t_av"] = time.monotonic()
            S["reloj_av"] = GLib.timeout_add(100, reloj_avisos)

    def reloj_avisos():
        ahora = time.monotonic()
        dt, S["t_av"] = ahora - S["t_av"], ahora
        svc.tick(dt)
        if svc.activos:
            return GLib.SOURCE_CONTINUE
        S["reloj_av"] = None
        return GLib.SOURCE_REMOVE

    S["av_abiertas"] = {}              # {app: cuántos avisos mostrar} tras tocar "+N más" (se olvida al volver a abrir el menú)

    def armar_menu_avisos():
        items = [dict(e, leido=False) if e["id"] in S.get("nuevos", ()) else e for e in svc.hist.copia()]
        m = menu_avisos.construir(items, svc.dnd, svc.silenciados, abiertas=S["av_abiertas"])
        S["menu_av"] = m
        S["uic"]["scroll"] = min(S["uic"].get("scroll", 0), m.scroll_max)
        if pn.menu == "avisos" and S["cx_av"]:
            pn.abrir("avisos", S["cx_av"][0], S["cx_av"][1], (m.pw, m.ph))

    # ---- menús
    CACHE_MENUS = {}
    S["leyendo"], S["tibios"] = set(), set()

    def calentar(n):
        """Dibuja el panel una vez fuera de la pantalla: con la letra y los íconos ya cargados, abrirlo no pierde cuadros."""
        if n in S["tibios"] or pn.menu is not None or time.monotonic() < max(S.get("tick_hasta", 0), M.ANIM_HASTA[0]):
            return
        if n not in ("avisos", "buscar", "apagar") and not CACHE_MENUS.get(n):
            return                                                # sin datos todavía: leerlos acá trabaría la barra
        S["tibios"] |= {n}
        espacio, anim.ESPACIO[0] = anim.ESPACIO[0], "tibio"       # sus transiciones no se mezclan con las del panel de verdad
        try:
            m = menu_avisos.construir(svc.hist.copia()) if n == "avisos" else construir_menu(
                n, CACHE_MENUS.get(n) or datos_menu(n, False, None, io_menus, svc.dnd), False)
            m.dibujar(cairo.Context(dibujo.lienzo(8, 8, barra.escala)), M.CX, m.pw, m.ph)
        except Exception:  # noqa: BLE001
            pass                                                  # es solo una ayuda: si algo falla, se verá al abrirlo
        finally:
            anim.ESPACIO[0] = espacio

    def precargar():
        """Lee en segundo plano los datos de los menús rápidos para que abran sin 'Cargando…'."""
        try:
            from . import apps_indice as _ai
            def iconos_y_resto():                 # índice de apps y sus íconos (una vez; luego solo si cambian las carpetas)
                _ai.precargar()
                for n in ("avisos", "buscar", "apagar"):
                    GLib.idle_add(lambda n=n: (calentar(n), False)[1])
            cargas.submit(iconos_y_resto)
        except Exception:
            pass
        for n in ("control", "red", "hoy", "calendario", "bateria", "audio", "correo"):
            if n in menus_mod.TODOS:
                def t(n=n):
                    try:
                        d = menus_mod.modulo(n).ultimo() if n == "correo" else datos_menu(n, False, None, io_menus, svc.dnd)
                        if d is None and n == "correo":
                            return                                # nunca se leyó: se consulta recién al abrirlo
                        GLib.idle_add(lambda: (CACHE_MENUS.__setitem__(n, d), n in ("correo", "red") or calentar(n), False)[2])
                    except Exception:
                        pass
                cargas.submit(t)
        return GLib.SOURCE_CONTINUE

    GLib.timeout_add_seconds(2, lambda: (precargar(), False)[1])
    GLib.timeout_add_seconds(45, precargar)

    def abrir_nuevo(nombre, cx_b, w_b, pest=None):
        """Los menús se abren al instante con 'Cargando…' y los datos llegan desde un hilo."""
        mod = menus_mod.modulo(nombre)
        S["cx_nm"], S["uic"] = (cx_b, w_b), {}
        S["nm"] = {"nombre": nombre, "mod": mod, "datos": None, "pest": pest,
                   "menu": escenas_voz.con_pestanas(menus_mod.cargando(nombre, M.PW_P), pest) if pest else menus_mod.cargando(nombre)}
        est.poner("menu_confirma", None)
        if a.prueba or nombre in ("apagar", "buscar"):
            S["nm"]["datos"] = datos_menu(nombre, a.prueba, ahora_de(a.prueba), io_menus, svc.dnd)
            S["nm"]["menu"] = construir_menu(nombre, S["nm"]["datos"], a.prueba, pest)
        else:
            if nombre == "musica":
                # el estado en vivo (o el vacío con sus recientes) se ve al instante; la lectura única llega después
                S["nm"]["datos"] = musica_menu.datos_de_estado(est.copia()[musica_menu.fuente_de(pest)])
                S["nm"]["menu"] = construir_menu(nombre, S["nm"]["datos"], False, pest)
            elif nombre in CACHE_MENUS:
                # últimos datos conocidos: se abre ya con contenido (nunca 'Cargando…') y se refresca por detrás
                S["nm"]["datos"] = dict(CACHE_MENUS[nombre], _actualizando=True) if nombre == "correo" and mod.vencido() else CACHE_MENUS[nombre]
                S["nm"]["menu"] = construir_menu(nombre, S["nm"]["datos"], False, pest)
            elif nombre == "correo":       # sin nada leído todavía: filas esqueleto en vez de «Cargando…»
                S["nm"]["datos"] = {"mails": [], "_actualizando": True}
                S["nm"]["menu"] = construir_menu(nombre, S["nm"]["datos"], False, pest)
            def tarea():
                try:
                    d = (mod.cargar_al_abrir(io_menus) if nombre == "correo" else mod.cargar(io_menus, pest) if nombre == "musica"
                         else datos_menu(nombre, False, None, io_menus, svc.dnd))
                finally:
                    S["leyendo"].discard(nombre)
                GLib.idle_add(lambda: (llegaron(nombre, d, pest), False)[1])
                if nombre in ("hoy", "calendario"):       # ya se ve lo último conocido: se confirma con Google por si cambió en el celular
                    releer_lexa()
            if nombre != "correo":
                cargas.submit(tarea)
            elif nombre not in S["leyendo"]:       # leer el correo tarda: abrirlo dos veces seguidas no lanza dos consultas
                S["leyendo"] |= {nombre}
                cargas.submit(tarea)
        return (S["nm"]["menu"].pw, S["nm"]["menu"].ph)

    def llegaron(nombre, datos, pest=None):
        CACHE_MENUS[nombre] = datos
        if S["nm"] is None or S["nm"]["nombre"] != nombre or (nombre == "musica" and S["nm"].get("pest") != pest):
            return
        if nombre == "correo":
            if (S["nm"]["datos"] or {}).get("filtro"):        # el filtro del correo sigue puesto al actualizarse
                datos = dict(datos, filtro=S["nm"]["datos"]["filtro"])
            from . import remitente                           # logos que todavía bajan: redibujar cuando lleguen
            remitente.pedir(datos.get("mails"), lambda: GLib.idle_add(lambda: (pedir_cuadro(0.2), False)[1]))
        if nombre == "calendario":
            datos = S["nm"]["mod"].al_llegar(S["nm"]["datos"], datos)
            if datos is None:
                return
        S["nm"]["datos"] = datos
        rearmar_nuevo()

    def mes_llego(anio, mes, d):
        """Terminó de leerse un mes: si es el que se está mirando en Calendario, sus eventos aparecen solos."""
        n = S["nm"]
        nd = n["mod"].mes_leido(n["datos"], anio, mes, d) if n is not None and n["nombre"] == "calendario" and n["datos"] else None
        if nd is not None:
            n["datos"] = nd
            rearmar_nuevo()

    from .fuentes import menus as fmenus
    fmenus.AL_LEER_MES[:] = [lambda *x: GLib.idle_add(lambda: (mes_llego(*x), False)[1])]

    def lexa_a_la_vista(*_):
        """Pasa a los paneles lo último leído de Hoy y Calendario; si uno está abierto y algo cambió, se redibuja solo."""
        for n in ("hoy", "calendario"):
            d = datos_menu(n, False, None, io_menus, svc.dnd)
            GLib.idle_add(lambda n=n, d=d: (CACHE_MENUS.get(n) == d or llegaron(n, d), False)[1])

    def releer_lexa():
        """Cambió una tarea, un recordatorio o un evento (o se abrió el panel): se lee de nuevo ya, sin esperar al TTL."""
        if fmenus.releer_lexa():
            lexa_a_la_vista()

    fmenus.AL_LEER_HOY[:] = [lexa_a_la_vista]

    def rearmar_nuevo():
        n = S["nm"]
        if n is None or n["datos"] is None:
            return
        n["menu"] = construir_menu(n["nombre"], n["datos"], a.prueba, n.get("pest"))
        est.poner("menu_confirma", n["datos"].get("confirma"))
        if pn.menu == n["nombre"] and S["cx_nm"]:
            pn.abrir(n["nombre"], S["cx_nm"][0], S["cx_nm"][1], (n["menu"].pw, n["menu"].ph))
        pedir_cuadro(cola_entrada(n["nombre"]))

    def cola_entrada(nombre):
        """Cuadros extra tras abrir/rearmar un menú: solo lo que dura la entrada del contenido (Avisos entra escalonado
        0,08 + 0,3 + 0,04 s por bloque; antes eran 0,7 s fijos que cortaban listas largas y sobraban en el resto)."""
        if pn.reduce:
            return 0.05
        # el último bloque termina en 0,08 (demora) + 0,04 x índice tope + 0,3 (entrada): Avisos tope 9 (3 + min(i, 6)),
        # menús nuevos tope 8 (min(i, 8)). Cuenta desde que se abrió (t_abierto): al rearmar no se alarga de más.
        # (Antes: Avisos 0,45 + 0,04 por aviso del historial, hasta 2,5 s de cuadros completos sin nada que mover.)
        fin = 0.08 + 0.04 * (9 if nombre == "avisos" else 8) + 0.3 + 0.02
        return max(0.05, S["t_abierto"] + fin - time.monotonic())

    def aplicar_accion(accion):
        """Ejecuta la acción de un menú nuevo (en el hilo de trabajo) y rearma el menú con los datos nuevos."""
        n = S["nm"]
        if n is None or n["datos"] is None:
            return False
        if n["nombre"] == "buscar":
            accion = dict(accion, texto=S["uic"].get("texto", ""))
        datos, nombre = n["datos"], n["nombre"]
        if nombre == "correo" and accion.get("id") in ("actualizar", "reintentar"):
            actualizar_correo()
            return True

        if accion.get("tipo") in ("texto", "dia") or (nombre == "calendario" and accion.get("tipo") in ("nav", "btn")):   # escribir o moverse por el calendario: no espera a nadie, directo (la cola de trabajo puede estar ocupada)
            aplicado(nombre, n["mod"].reducir(datos, accion, io_menus))
            return True

        desl = accion.get("tipo") == "desl"
        if desl:
            S["desl_pend"] = S.get("desl_pend", 0) + 1

        def tarea():
            try:
                nd = n["mod"].reducir(datos, accion, io_menus)
                GLib.idle_add(lambda: (aplicado(nombre, nd), False)[1])
            finally:
                if desl:
                    GLib.idle_add(lambda: (desl_listo(), False)[1])
        trabajo.submit(tarea)
        return True

    def actualizar_correo():
        """Actualizar de la pestaña Correo: gira la flecha y la consulta va por el hilo de cargas (de a una)."""
        if a.prueba or "correo" in S["leyendo"]:
            return
        S["leyendo"] |= {"correo"}
        S["nm"]["datos"] = dict(S["nm"]["datos"], _actualizando=True)
        rearmar_nuevo()
        mod = S["nm"]["mod"]

        def tarea():
            try:
                d = mod.actualizar(io_menus)
            finally:
                S["leyendo"].discard("correo")
            GLib.idle_add(lambda: (llegaron("correo", d), False)[1])
        cargas.submit(tarea)

    def desl_listo():
        """El sistema contestó un pedido del deslizador: con el último, y sin nadie arrastrando, la perilla vuelve a leer los datos."""
        S["desl_pend"] = max(0, S.get("desl_pend", 0) - 1)
        if not S["desl_pend"] and S["arr"] is None and S["uic"].pop("valor", None):
            pedir_cuadro()

    def aplicado(nombre, nd):
        if S["nm"] is None or S["nm"]["nombre"] != nombre:
            return
        cerrar = nd.pop("cerrar", False)
        ir = nd.pop("ir_menu", None)            # p. ej. Hoy → 'Ver calendario': abre otro menú bajo su gadget
        S["nm"]["datos"] = nd
        rearmar_nuevo()
        if cerrar:
            cerrar_menu()
        elif ir:
            abrir_menu(ir, next((i for i in items() if i.get("menu") == ir), None))

    def abrir_menu(nombre, it=None, teclado=False, pest=None):
        if nombre == "vpn":              # escudo VPN: abre la app de Proton VPN
            import shutil
            import subprocess
            if shutil.which("protonvpn-app"):
                cmd = ["abrir-aqui", "protonvpn-app"] if shutil.which("abrir-aqui") else ["protonvpn-app"]
                try:
                    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
                except OSError:
                    pass
            return
        if nombre == "red":              # Wi-Fi/VPN: abre el panel Network de Noctalia (pide clave, redes guardadas, olvidar, auto-conectar)
            import shutil
            import subprocess
            if shutil.which("noctalia"):
                try:
                    subprocess.Popen(["noctalia", "msg", "panel-toggle", "control-center", "network"],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    cerrar_menu()
                    S["red_noctalia"] = True
                    return
                except OSError:
                    pass                 # sin noctalia: sigue con el menú de red propio de la barra
        if S.pop("red_noctalia", False):   # el panel de red es de Noctalia: si quedó abierto, taparía este menú
            import subprocess
            try:
                subprocess.Popen(["noctalia", "msg", "panel-close", "control-center"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError:
                pass
        S["teclado"] = teclado         # abierto desde un atajo: la barra toma el teclado (flechas, Enter, Esc) mientras esté abierto
        if S["voz"].forzada is not None:        # un menú de la barra reemplaza a "Tu día" (si no, al cerrarse el menú vuelve la agenda)
            S["voz"].forzar("ninguna")
            S["voz_clave"] = None
            sondear_voz()
        cx_b, w_b = (dibujo.centro_x(it), it["w"]) if it else (None, 0)
        tam = None
        if menus_mod.es_nuevo(nombre):
            tam = abrir_nuevo(nombre, cx_b, w_b, pest)
        else:
            S["nm"] = None
        if nombre == "avisos":
            # se ven los no leídos de esta apertura (punto lav) aunque abrir el menú ya los marque leídos
            S["nuevos"] = {e["id"] for e in svc.hist.copia() if not e["leido"]}
            S["cx_av"] = (cx_b, w_b)
            S["uic"] = {}
            S["av_abiertas"] = {}
            items = [dict(e, leido=False) if e["id"] in S["nuevos"] else e for e in svc.hist.copia()]
            S["menu_av"] = menu_avisos.construir(items, svc.dnd, svc.silenciados, abiertas=S["av_abiertas"])
            tam = (S["menu_av"].pw, S["menu_av"].ph)
        if nombre == "musica" and not S.get("prog_musica"):
            S["prog_musica"] = True
            GLib.timeout_add(500, progreso_musica)
        S["t_abierto"] = time.monotonic()
        pn.abrir(nombre, cx_b, w_b, tam)
        est.poner("menu", nombre)
        S["menu_est"] = nombre
        svc.set_menu_abierto(True)
        if nombre == "avisos":
            svc.abrir_menu_avisos()
        mostrar_fuera()
        pedir_cuadro(cola_entrada(nombre))

    def cerrar_menu():
        if est.copia()["menu"] is None:
            return
        pn.cerrar()
        est.poner("menu", None)
        S["menu_est"] = None
        S["mant"] = None                                  # un "mantener para apagar" en curso se cancela al cerrar
        S["uic"].pop("mantener", None)
        est.poner("menu_confirma", None)
        S["nm"], S["arr"] = None, None
        ocultar_fuera()
        svc.set_menu_abierto(False)
        refrescar_voz()
        pedir_cuadro()

    def clic_panel(x, y):
        """Clic dentro del panel (bajo la barra): avisos emergentes y menú Avisos."""
        cx = pn.forma()[2]
        if voz_duena() and S["voz_esc"] is not None:
            z = avisos_vista.zona_en(S["voz_esc"].zonas(cx), x, y)
            if z is not None:
                accion_voz(z)
            elif (S["voz_dec"] or {}).get("escena") == "aviso":
                S["voz"].cerrar_aviso_sin_botones()      # tocar el texto de un aviso sin botones lo cierra
                sondear_voz()
            return
        if S["nm"] is not None and pn.menu == S["nm"]["nombre"]:
            m = S["nm"]["menu"]
            z = menus_base.zona_en(m.zonas(cx, S["uic"].get("scroll", 0)), x, y)
            if z is not None and S["nm"].get("pest") and (z["id"].startswith("tab:") or z["id"] in ("nomolestar", "cerrar")):
                accion_voz(z)
                return
            if z is not None and z["tipo"] != "desl":      # los deslizadores actúan al presionar y arrastrar
                S["uic"]["foco"] = z["id"] if z.get("foco") else S["uic"].get("foco")
                if S["nm"]["nombre"] == "apagar" and z["id"] in apagar_menu.MANTENER:
                    aplicar_accion({"id": z["id"], "tipo": "fila", "solo_aviso": True})     # se confirma manteniendo
                    return
                aplicar_accion(m.accion_clic(z, x))
            return
        if pn.menu == "aviso" and S["escena"] is not None:
            z = avisos_vista.zona_en(S["escena"].zonas(cx), x, y)
            if z is None:
                return
            if z["tipo"] == "boton":
                svc.invocar(z["id"], z["clave"])
            elif z["tipo"] == "mas":
                avisos_vista.alternar_expandido(z["id"])
                refrescar_aviso()
            elif z["tipo"] == "tarjeta":
                svc.tarjeta(z["id"])
            elif z["tipo"] == "pila":
                svc.expandir(True)
            elif z["tipo"] == "cerrar_todo":
                svc.cerrar_todos()
        elif pn.menu == "avisos" and S["menu_av"] is not None:
            m = S["menu_av"]
            z = avisos_vista.zona_en(m.zonas(cx, S["uic"].get("scroll", 0)), x, y)
            if z is None:
                return
            if z["tipo"] == "borrar_todo":
                svc.borrar(None)
            elif z["tipo"] == "dnd":
                svc.set_dnd(not svc.dnd)
            elif z["tipo"] == "borrar":
                borrar_deslizando(z["id"])
            elif z["tipo"] == "mas":
                S["av_abiertas"][z["app"]] = z["ver"]      # 0 = plegada
                armar_menu_avisos()
                hover_panel(x, y)
                pedir_cuadro()
            elif z["tipo"] == "borrar_grupo":
                for i_ in z["ids"]:
                    borrar_deslizando(i_)
            elif z["tipo"] == "fila":
                for i_ in z.get("ids") or [z["id"]]:
                    svc.marcar_leidos(i_)

    def borrar_deslizando(id_):
        """La fila se corre 24 px a la derecha y se desvanece (160 ms); después se borra del historial.
        Avanza con el reloj de cuadros (en cada dibujo), no con un timer aparte que desfasa de la pantalla."""
        if pn.reduce:                       # reducir movimiento: se borra sin deslizar
            svc.borrar(id_)
            return
        S["uic"].setdefault("borrando", {})[id_] = 0.0
        S.setdefault("borr_t0", {})[id_] = time.monotonic()
        pedir_cuadro(0.2)

    def avanzar_borrados(ahora):
        t0s = S.get("borr_t0")
        if not t0s:
            return
        for id_, t0 in list(t0s.items()):
            p = min(1.0, (ahora - t0) / 0.16)
            S["uic"].setdefault("borrando", {})[id_] = p
            if p >= 1.0:
                t0s.pop(id_, None)
                GLib.idle_add(lambda i=id_: (S["uic"].get("borrando", {}).pop(i, None), svc.borrar(i), False)[2])
        S["tick_hasta"] = max(S.get("tick_hasta", 0), ahora + 0.05)

    def hover_panel(x, y):
        """Puntero sobre el panel: pausa el vencimiento del aviso y resalta lo que está debajo."""
        cx, pw, ph = pn.forma()[2], pn.forma()[0], pn.forma()[1]
        dentro = abs(x - cx) <= pw / 2 and M.YB <= y <= M.YB + ph
        if pn.menu == "aviso":
            svc.pausar(dentro)
            h = None
            if dentro and S["escena"] is not None:
                z = avisos_vista.zona_en(S["escena"].zonas(cx), x, y)
                if z and z["tipo"] == "boton":
                    h = (z["id"], z["clave"])
                elif z and z["tipo"] == "cerrar_todo":
                    h = "cerrar_todo"
            if h != S["uic"].get("hover"):
                S["uic"]["hover"] = h
                pedir_cuadro()
        elif voz_duena() and S["voz_esc"] is not None:
            z = avisos_vista.zona_en(S["voz_esc"].zonas(cx), x, y) if dentro else None
            h = z["id"] if z else None
            if h != S["uic"].get("hover"):
                S["uic"]["hover"] = h
                pedir_cuadro()
            mouse_encima(dentro)
        elif S["nm"] is not None and pn.menu == S["nm"]["nombre"]:
            z = menus_base.zona_en(S["nm"]["menu"].zonas(cx, S["uic"].get("scroll", 0)), x, y) if dentro else None
            h = z["id"] if z else None
            if h != S["uic"].get("hover"):
                S["uic"]["hover"] = h
                pedir_cuadro()
            if S["arr"] is not None:
                arrastrar(x)
        elif pn.menu == "avisos" and S["menu_av"] is not None:
            z = avisos_vista.zona_en(S["menu_av"].zonas(cx, S["uic"].get("scroll", 0)), x, y) if dentro else None
            nuevo = {"hover_fila": z["id"] if z and z["tipo"] in ("fila", "borrar", "borrar_grupo", "mas") else None,
                     "hover_mas": z["id"] if z and z["tipo"] == "mas" else None,
                     "hover": z["tipo"] if z and z["tipo"] == "borrar_todo" else None}
            if any(S["uic"].get(k) != v for k, v in nuevo.items()):
                S["uic"].update(nuevo)
                pedir_cuadro()

    def arrastrar(x, final=False):
        """Deslizador bajo el puntero: la perilla lo sigue en cada cuadro; al sistema se le avisa a lo sumo cada 80 ms, y siempre
        al soltar."""
        ahora = time.monotonic()
        if S["arr"] is None or S["nm"] is None:
            return
        z = next((z for z in S["nm"]["menu"].zonas(pn.forma()[2], S["uic"].get("scroll", 0)) if z["id"] == S["arr"]), None)
        if z is None:
            return
        if z.get("perilla"):
            S["uic"]["valor"] = {z["id"]: 100 * menus_base.frac_desl(z, x)}
            pedir_cuadro()
        if not (final or ahora - S["arr_t"] >= (0.03 if S["arr"] == "seek" else 0.08)):
            return
        S["arr_t"] = ahora
        v = menus_base.valor_desl(z, x)
        if z["id"] == "seek" and not final and S["nm"]["datos"]:
            d = S["nm"]["datos"]                  # el progreso se ve mientras se arrastra; playerctl se llama al soltar
            d["pos"], d["t0"] = d.get("dur", 0) * v / 100.0, time.monotonic()
            S["nm"]["menu"] = construir_menu("musica", d, a.prueba, S["nm"].get("pest"))
            pedir_cuadro()
            return
        aplicar_accion({"id": z["id"], "tipo": "desl", "valor": v})

    def lanzar_buscador():
        from .fuentes import registrar_lanza
        import subprocess
        import shutil
        if not shutil.which("walker"):
            return
        registrar_lanza(["walker"])
        try:
            subprocess.Popen(["walker"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
        except OSError:
            pass

    def ir_a_workspace(n):
        from .fuentes import registrar_lanza
        import subprocess
        # Hyprland con config en Lua no acepta "dispatch workspace N" (daba error y el clic no hacía nada)
        orden = ["hyprctl", "dispatch", f"hl.dsp.focus({{ workspace = {int(n)} }})"]
        registrar_lanza(orden)
        try:
            subprocess.Popen(orden, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass

    # ---- superficie de clic afuera (solo con menú abierto)
    def mostrar_fuera():
        if S["fuera"] is not None:
            return
        try:
            w = Gtk.Window(application=app)
            w.set_decorated(False)
            w.add_css_class("lexa-fuera")
            w.remove_css_class("background")
            w.set_default_size(M.SUPERFICIE_W, 1200)
            preparar_layer_shell_fuera(L, w)
            da = Gtk.DrawingArea()
            da.set_content_width(M.SUPERFICIE_W)
            da.set_content_height(1200)
            da.set_draw_func(lambda _a, cr, _w, _h: (cr.set_source_rgba(0, 0, 0, 0.004), cr.paint()))
            w.set_child(da)
            g = Gtk.GestureClick()
            g.connect("pressed", lambda *_: descartar_todo())
            da.add_controller(g)
            w.present()
            S["fuera"] = w
            S["rects_fuera"] = None

            def poner_region():
                # sin menú ni animación no hay cuadro nuevo que recalcule la región: se aplica ya con la última forma
                if S["fuera"] is not w:
                    return False
                if S["rects"] is not None and aplicar_region_fuera(w, cairo, S["rects"]):
                    S["rects_fuera"] = S["rects"]
                    da.queue_draw()                 # el cambio de región se confirma con el siguiente cuadro
                    return False
                return True
            GLib.timeout_add(40, poner_region)
        except Exception:
            import traceback
            traceback.print_exc()

    def descartar_todo():
        """Clic o tecla fuera de la barra: cierra el menú y la escena que el usuario abrió (Tu día, etc.).
        El panel de ojos NO se cierra así (se lee mientras seguís trabajando): solo con Esc, × o al vencer."""
        if mirar_abierto():
            return
        if S["voz"].forzada is not None:
            S["voz"].forzar("ninguna")
            S["voz_clave"] = None
            sondear_voz()
        cerrar_menu()
        sincronizar_fuera()

    def esc_fisico():
        """Esc con el teclado en otra ventana: cierra lo que Lexa mira o el panel con pestañas (que muestra «Esc»)."""
        if mirar_abierto():
            cerrar_ojos()
        elif not (S["win"] is not None and S["win"].is_active()) and (S["voz"].forzada is not None or (S["nm"] or {}).get("pest")):
            descartar_todo()
        return False

    def tecla_afuera():
        """Tecla física pulsada: si la barra no tiene el teclado (se escribe en otra ventana), cierra lo abierto."""
        if not (S["win"] is not None and S["win"].is_active()):
            descartar_todo()
        return False

    def sincronizar_fuera():
        """La superficie de clic afuera y el vigía de teclas existen solo con un menú o una escena del usuario abierta."""
        quiere = est.copia()["menu"] is not None or S["voz"].forzada is not None
        if (S["voz_dec"] or {}).get("escena") != "juego" or not voz_duena():
            S["tec_juego"] = None
        if S.get("win") is not None and S.get("L") is not None:
            menu_abierto = est.copia()["menu"]
            modo_t = getattr(S["L"].KeyboardMode, modo_teclado(menu_abierto, S.get("teclado"), S["tec_juego"]))
            S["L"].set_keyboard_mode(S["win"], modo_t)
        if quiere and S["fuera"] is None:
            mostrar_fuera()
        elif not quiere and S["fuera"] is not None:
            ocultar_fuera()
        if quiere or mirar_abierto():
            S["teclas"].encender()
        else:
            S["teclas"].apagar()

    def ocultar_fuera():
        if S["fuera"] is not None:
            S["fuera"].destroy()
            S["fuera"] = None

    class Acciones:        # lo que puede pedir el socket de control (desde otro hilo)
        menu = staticmethod(lambda n, teclado=False: GLib.idle_add(lambda: (abrir_menu(n, next((i for i in items() if i.get("menu") == n), None), teclado), False)[1]))
        cerrar = staticmethod(lambda: GLib.idle_add(lambda: (cerrar_menu(), False)[1]))
        dnd = staticmethod(lambda v: GLib.idle_add(lambda: (svc.set_dnd(v), False)[1]))
        avisos = svc

        @staticmethod
        def accion(id_, valor=None):
            """Orden del socket: `accion <id> [valor]` sobre el menú nuevo abierto. True si lo aceptó."""
            def f():
                n = S["nm"]
                z = n["menu"].zona(id_) if n else None
                if z is not None and n["datos"] is not None:
                    acc = {"id": id_, "tipo": z["tipo"]}
                    if valor is not None:
                        acc["valor"] = valor
                    aplicar_accion(acc)
                return False
            GLib.idle_add(f)
            return True
        @staticmethod
        def musica(cmd):
            """Orden del socket: `musica play|pause|next|prev|seek N|vol N` (cmd ya validado por ctl). El estado vuelve
            solo por el --follow de playerctl."""
            trabajo.submit(lambda: io_menus.run(cmd))
        recargar = staticmethod(lambda: GLib.idle_add(lambda: (arrancar_fuentes(), False)[1]))
        ojos_cerrar = staticmethod(lambda: GLib.idle_add(lambda: (cerrar_ojos(), False)[1]))
        escena = staticmethod(lambda n, seg: GLib.idle_add(lambda: (forzar_voz(n, seg), False)[1]))

        @staticmethod
        def oido(prender=None):
            """Orden del socket: `oido on|off|toggle` (None = toggle). Igual que tocar el botón Oído."""
            def f():
                p = _OIDO["p"]
                vivo = _OIDO["quiere"] or (p is not None and p.poll() is None)
                (encender_oido if (not vivo if prender is None else prender) else apagar_oido)()
                S["voz"].olvidar_charla()
                GLib.timeout_add(500, lambda: (S["voz"].olvidar_charla(), sondear_voz(), False)[2])
                return False
            GLib.idle_add(f)

    def activate(_app):
        win = Gtk.Window(application=app)
        win.set_decorated(False)
        win.set_resizable(False)
        win.set_title("Lexa")
        S["win"] = win
        win.remove_css_class("background")
        win.add_css_class("lexa-barra")
        preparar_layer_shell(L, win)
        S["L"], S["win"] = L, win
        win.connect("notify::is-active", al_activar)
        da = crear_area(Gtk, M.SUPERFICIE_W, M.SUPERFICIE_H, lambda: M.YB + max(pn.h.valor, pn.h.objetivo, 0.0) + M.Si(51))
        win.set_child(da)

        SAL = {"clave": None, "pat": None, "cx": 0.0, "sal": None}     # foto del último contenido y la que se está yendo
        SAL_DUR = 0.16

        def contenido(cr, cx, pw, ph):
            """El contenido se pinta en un grupo (recortado al panel) y queda como foto. Cuando el panel se
            cierra o cambia de menú, esa foto se desvanece en 160 ms y sube 4 px mientras entra lo nuevo (antes lo
            viejo desaparecía de golpe y la forma se achicaba vacía)."""
            clave = pn.menu
            if voz_duena():
                clave = clave_contenido(clave, (S["voz_dec"] or {}).get("escena"), clave_partida(), (S["voz_ui"].get("charla") or {}).get("abierta"))
            ahora = time.monotonic()
            if clave != SAL["clave"]:
                if SAL["pat"] is not None and not pn.reduce:
                    SAL["sal"] = (SAL["pat"], SAL["cx"], ahora)
                SAL["clave"], SAL["pat"] = clave, None
            sal = SAL["sal"]
            if sal is not None:
                u = (ahora - sal[2]) / SAL_DUR
                if u >= 1:
                    SAL["sal"] = None
                else:
                    M.ANIM_HASTA[0] = max(M.ANIM_HASTA[0], sal[2] + SAL_DUR + .03)
                    e = 1 - (1 - u) ** 2
                    cr.save()
                    cr.rectangle(cx - pw / 2, M.YB, pw, ph)
                    cr.clip()
                    cr.translate(cx - sal[1], -M.Si(4) * e)
                    cr.set_source(sal[0])
                    cr.paint_with_alpha(1 - e)
                    cr.restore()
            if clave is None:
                return
            anim.ESPACIO[0] = pn.menu
            cr.save()
            cr.rectangle(cx - pw / 2, M.YB, pw, ph)
            cr.clip()
            cr.push_group()
            contenido_directo(cr, cx, pw, ph)
            pat = cr.pop_group()
            cr.set_source(pat)
            cr.paint()
            cr.restore()
            SAL["pat"], SAL["cx"] = pat, cx

        def contenido_directo(cr, cx, pw, ph):
            prog = 10.0 if pn.reduce else time.monotonic() - S["t_abierto"] - 0.08     # el contenido entra 80 ms después de abrir (sin animación: ya entró)
            if pn.menu == "aviso" and S["escena"] is not None:
                S["escena"].dibujar(cr, cx, pw, ph, prog, S["uic"])
            elif pn.menu == "avisos" and S["menu_av"] is not None:
                S["menu_av"].dibujar(cr, cx, pw, ph, prog, S["uic"])
            elif voz_duena() and S["voz_esc"] is not None:
                S["voz_esc"].dibujar(cr, cx, pw, ph, prog, dict(S["uic"], t=S["t_dib"], ahora=time.time(),
                                                                 nivel_mic=(S["voz_est"] or {}).get("nivel_mic")))
            elif S["nm"] is not None and pn.menu == S["nm"]["nombre"]:
                S["nm"]["menu"].dibujar(cr, cx, pw, ph, prog, S["uic"])
                mt = S["uic"].get("mantener")
                if mt and S.get("mant") is not None and S["mant"]["id"] == mt[0]:
                    mt = (mt[0], progreso_mant(S["mant"], time.monotonic()))      # al cuadro, no al temporizador de 16 ms
                if mt and mt[1] > 0:                        # mantener para confirmar: la fila se llena de rojo
                    z = next((z for z in S["nm"]["menu"].zonas(cx, S["uic"].get("scroll", 0)) if z["id"] == mt[0]), None)
                    if z is not None:
                        zx, zy, zw, zh = z["rect"]
                        cr.save()
                        dibujo._pastilla(cr, zx, zy, zw, zh, z.get("radio", widgets.FILA_R))
                        cr.clip()
                        cr.rectangle(zx, zy, zw * mt[1], zh)
                        cr.set_source_rgba(*colores.ROJO_APPLE[:3], 0.30)
                        cr.fill()
                        cr.restore()

        def valor_pulso(ahora):
            """Escala actual del botón pulsado (0,97 al apretar, vuelve a 1 al soltar, salida ease-out). None si no hay."""
            p = S.get("pulso")
            if not p:
                return None
            u = min(1.0, (ahora - p["t0"]) / p["dur"])
            if p["hacia"] == 1.0:      # al soltar vuelve con un rebote mínimo (pasa apenas de 1 y se asienta), como iOS
                c1 = 2.2
                e = 1 + (c1 + 1) * (u - 1) ** 3 + c1 * (u - 1) ** 2
            else:
                e = 1 - (1 - u) ** 3
            k = p["desde"] + (p["hacia"] - p["desde"]) * e
            if u >= 1.0 and p["hacia"] == 1.0:
                S["pulso"] = None
                return None
            return p["id"], round(k, 3), u < 1.0

        def mover_pulso(id_, hacia, dur):
            if pn.reduce:
                S["pulso"] = None
                return
            ahora = time.monotonic()
            act = valor_pulso(ahora)
            if id_ is None and (act is None or hacia != 1.0):      # apretar fuera de un botón no vuelve a achicar el anterior
                return
            S["pulso"] = {"id": id_ or act[0], "t0": ahora, "desde": act[1] if act else 1.0, "hacia": hacia, "dur": dur}

        def dibujar(_area, cr, _w, _h):
            ahora = time.monotonic()
            avanzar_borrados(ahora)
            t = T_PRUEBA if a.prueba else ahora - S["t0"]
            S["t_dib"] = t
            dt = 0.0 if S["t_prev"] is None else ahora - S["t_prev"]
            S["t_prev"] = ahora
            movio = pn.paso(dt)
            pw, ph, cx = pn.forma()
            cr.set_operator(cairo.OPERATOR_CLEAR)
            cr.paint()
            cr.set_operator(cairo.OPERATOR_OVER)
            est.poner("panel", {"w": round(pw, 1), "h": round(ph, 1), "cx": round(cx, 1), "menu": pn.menu})
            e = est.copia()
            e.update(S["voz_est"])                      # Nudo, botón Charla, ticker fijo y nivel: cambian a cada rato
            if not os.environ.get("LEXA_NODIBUJA"):     # diagnóstico: la ventana viva no dibuja nada (mide GTK + animación)
                barra.poner_escala(escala_ventana(win))
                ui_b = S["ui"]
                pul = valor_pulso(ahora)
                if pul:
                    ui_b = dict(ui_b, escala=pul[:2])
                    if pul[2]:              # solo mientras se mueve: apretado y quieto (0,97) no pide cuadros
                        S["tick_hasta"] = max(S.get("tick_hasta", 0), ahora + 0.05)
                barra.dibujar(cr, e, t, ui_b, pw, ph, cx, animando=movio, contenido=contenido)
            if S["tick"] is None and M.ANIM_HASTA[0] > time.monotonic():   # una micro-animación arrancó en este cuadro
                GLib.idle_add(lambda: (S["pedir"](), False)[1])
            S["ultimo_panel"] = (pw, ph, cx)
            actualizar_region(pw, ph, cx)

        if os.environ.get("LEXA_CPROFILE"):              # diagnóstico: perfil de Python de todo el proceso durante 25 s
            import cProfile, io, pstats
            _pr = cProfile.Profile()
            _pr.enable()

            def _volcar():
                _pr.disable()
                _pr.dump_stats(os.path.expanduser("~/.cache/lexa.prof"))
                b = io.StringIO()
                pstats.Stats(_pr, stream=b).sort_stats("tottime").print_stats(28)
                open(os.path.expanduser("~/.cache/lexa-cprofile.txt"), "w").write(b.getvalue())
                return False
            GLib.timeout_add_seconds(25, _volcar)
        if os.environ.get("LEXA_PERFIL"):                # diagnóstico: LEXA_PERFIL=1 -> ms por cuadro en ~/.cache/lexa-perfil.log
            _dib0, _acc = dibujar, {"n": 0, "t": 0.0, "mx": 0.0, "ult": time.monotonic()}

            _fase = {"m": {}, "acc": {}}

            def _marcar(n):
                ahora = time.perf_counter()
                m = _fase["m"]
                orden = ("update", "layout", "paint", "after-paint")
                if n == "update":
                    if "after-paint" in m:       # hueco entre el fin de un cuadro y el inicio del siguiente
                        _fase["acc"]["hueco"] = _fase["acc"].get("hueco", 0.0) + (ahora - m["after-paint"]) * 1000
                    m.clear()
                elif n in orden and orden[orden.index(n) - 1] in m:
                    k = orden[orden.index(n) - 1] + ">" + n
                    _fase["acc"][k] = _fase["acc"].get(k, 0.0) + (ahora - m[orden[orden.index(n) - 1]]) * 1000
                m[n] = ahora

            def dibujar(_area, cr, _w, _h):
                if "fc" not in _fase:
                    fc = _area.get_frame_clock()
                    if fc is not None:
                        _fase["fc"] = fc
                        for nombre in ("update", "layout", "paint", "after-paint"):
                            fc.connect(nombre, lambda _c, n=nombre: _marcar(n))
                t0 = time.perf_counter()
                _dib0(_area, cr, _w, _h)
                d = (time.perf_counter() - t0) * 1000
                _acc["n"] += 1
                _acc["t"] += d
                _acc["mx"] = max(_acc["mx"], d)
                if time.monotonic() - _acc["ult"] > 1.0 and _acc["n"] > 3:
                    with open(os.path.expanduser("~/.cache/lexa-perfil.log"), "a") as f:
                        f.write(f"{time.strftime('%T')} cuadros/s={_acc['n']} callback={_acc['t'] / _acc['n']:.1f}ms max={_acc['mx']:.1f}ms | fases/s(ms totales): " + " ".join(f"{k}={v:.0f}" for k, v in _fase["acc"].items()) + "\n")
                    _fase["acc"].clear()
                    _acc.update(n=0, t=0.0, mx=0.0, ult=time.monotonic())
        da.set_draw_func(dibujar)

        def actualizar_region(pw, ph, cx):
            # recalculada en cada cuadro cuyo contorno cambió
            rects = forma.region_entrada(pw, ph, cx)
            esc = (S["voz_dec"] or {}).get("escena")
            if esc in ("escuchando", "pensando", "hablando") and est.copia()["menu"] is None:
                rects = rects[:1]      # paneles que solo muestran: los clics pasan a la ventana de abajo
            if rects != S["rects"] and aplicar_region_entrada(win, cairo, rects):
                S["rects"] = rects
            if S["fuera"] is not None and rects != S.get("rects_fuera"):
                if aplicar_region_fuera(S["fuera"], cairo, rects):
                    S["rects_fuera"] = rects
                    S["fuera"].get_child().queue_draw()

        def pieza(x, y):
            if y >= M.YB:
                return None
            return dibujo.pieza_en(items(), x, y)

        # hover: fondo del botón bajo el puntero
        mov = Gtk.EventControllerMotion()

        def al_mover(_c, x, y):
            if S["arr"] is not None:
                arrastrar(x)
            if y >= M.YB:
                hover_panel(x, y)
            else:
                mouse_encima(False)
                if svc.puntero:
                    svc.pausar(False)
            p = pieza(x, y)
            h = p["id"] if p and p["tipo"] == "btn" else None
            if h != S["ui"].get("hover"):
                S["ui"]["hover"] = h
                pedir_cuadro()

        def al_salir(_c):
            svc.pausar(False)
            mouse_encima(False)
            if S["arr"] is None and S["uic"].pop("hover", None) is not None:
                pedir_cuadro()
            if S["ui"].pop("hover", None) is not None:
                pedir_cuadro()
        mov.connect("motion", al_mover)
        mov.connect("leave", al_salir)
        da.add_controller(mov)

        # clic: presionado (rebote) y al soltar actúa
        clic = Gtk.GestureClick()
        clic.set_button(1)

        def progreso_mant(m, ahora):
            if m["soltado"] is None:
                return min(1.0, (ahora - m["t0"]) / apagar_menu.MANT_DUR)
            return m["p_suelta"] * max(0.0, 1 - (ahora - m["soltado"]) / 0.25)

        def mant_tick():
            m = S.get("mant")
            if m is None:
                S["uic"].pop("mantener", None)
                return False
            ahora = time.monotonic()
            if m["soltado"] is None:
                p = min(1.0, (ahora - m["t0"]) / apagar_menu.MANT_DUR)
                if p >= 1 and not m["hecho"]:
                    m["hecho"] = True
                    aplicar_accion({"id": m["id"], "tipo": "fila", "mantenido": True})
            else:                                           # soltó antes: se vacía en 0,25 s
                p = m["p_suelta"] * max(0.0, 1 - (ahora - m["soltado"]) / 0.25)
                if p <= 0:
                    S["mant"] = None
                    S["uic"].pop("mantener", None)
                    pedir_cuadro()
                    return False
            S["uic"]["mantener"] = (m["id"], p)
            pedir_cuadro()
            return not m["hecho"] or m["soltado"] is None and p < 1

        def empezar_mantener(id_):
            S["mant"] = {"id": id_, "t0": time.monotonic(), "hecho": False, "soltado": None, "p_suelta": 0.0}
            GLib.timeout_add(16, mant_tick)

        def al_presionar(_g, _n, x, y):
            if y >= M.YB:                                   # el control del panel que se aprieta se hunde apenas
                S["uic"]["presionado"] = S["uic"].get("hover")
            if y >= M.YB and S["nm"] is not None and pn.menu == S["nm"]["nombre"]:
                z = menus_base.zona_en(S["nm"]["menu"].zonas(pn.forma()[2], S["uic"].get("scroll", 0)), x, y)
                if z is not None and S["nm"]["nombre"] == "apagar" and z["id"] in apagar_menu.MANTENER:
                    empezar_mantener(z["id"])
                if z is not None and z["tipo"] == "desl":
                    S["arr"] = z["id"]
                    S["uic"]["foco"] = z["id"]
                    arrastrar(x, True)
                    return
            p = pieza(x, y)
            S["ui"]["presionado"] = p["id"] if p and p["tipo"] == "btn" else None
            mover_pulso(S["ui"]["presionado"], 0.96, 0.10)
            pedir_cuadro(0.2)

        def al_soltar(_g, _n, x, y):
            S["uic"].pop("presionado", None)
            m = S.get("mant")
            if m is not None:
                if m["hecho"]:                              # ya se confirmó manteniendo: soltar no hace nada más
                    S["ui"].pop("presionado", None)
                    S["mant"] = None
                    return
                m["soltado"] = time.monotonic()
                m["p_suelta"] = (S["uic"].get("mantener") or (None, 0.0))[1]
            S["ui"].pop("presionado", None)
            mover_pulso(None, 1.0, 0.34)
            pedir_cuadro(0.25)
            if S["arr"] is not None:
                arrastrar(x, True)
                S["arr"] = None
                return
            if y >= M.YB:
                antes = (S["voz_dec"] or {}).get("escena") if voz_duena() else None
                clic_panel(x, y)
                if voz_duena() and toma_teclado(antes, (S["voz_dec"] or {}).get("escena")):
                    tomar_teclado()
                return
            if vozlexa.en_boton(x, y, (S["voz_dec"] or {}).get("charla", "off")):
                charla_clic("izq")
                return
            pm = pieza(x, y)
            if y < M.YB and M.FILA_X <= x < M.FILA_X + M.FILA_W and not (pm and pm.get("menu") == "musica"):      # clic en Lexa (el chip de música abre su menú) (Nudo, nombre o texto): abre o cierra "Tu día"
                if S["voz_esc"] is not None and voz_duena() and (S["voz_dec"] or {}).get("escena") != "cinta":
                    S["voz"].forzar("ninguna")
                else:
                    if S["nm"] is not None and S["nm"].get("pest"):          # con Correo o Música abiertos, tocar Lexa cierra
                        descartar_todo()
                        return
                    vozlexa.elegir_dia(None)
                    S["voz"].forzar("agenda", vozlexa.SEG_PANEL)
                    if pn.menu is not None and not voz_duena():
                        cerrar_menu()
                S["voz_clave"] = None                               # fuerza a sondear_voz a rearmar la escena ya
                pedir_cuadro(0.7)
                return
            p = pieza(x, y)
            if p is None:
                pedir_cuadro()
                return
            if p["tipo"] == "ws":
                ir_a_workspace(p["n"])
            elif est.copia()["menu"] == p["menu"]:
                cerrar_menu()
            else:
                abrir_menu(p["menu"], p, teclado=(p["menu"] == "buscar"))
            pedir_cuadro()
        def al_cancelar(_g, _seq):
            # el gesto se canceló (otro tomó el puntero): sin "released", el botón quedaba presionado y achicado
            S["uic"].pop("presionado", None)
            if S["ui"].pop("presionado", None) is not None or S.get("pulso"):
                mover_pulso(None, 1.0, 0.34)
                pedir_cuadro(0.25)
            S["arr"] = None
        clic.connect("pressed", al_presionar)
        clic.connect("released", al_soltar)
        clic.connect("cancel", al_cancelar)
        da.add_controller(clic)
        clic_der = Gtk.GestureClick()          # botón derecho sobre Charla: pausar
        clic_der.set_button(3)
        clic_der.connect("released", lambda _g, _n, x, y: y < M.YB and vozlexa.en_boton(x, y, (S["voz_dec"] or {}).get("charla", "off")) and charla_clic("der"))
        da.add_controller(clic_der)

        # Esc cierra el menú
        tec = Gtk.EventControllerKey()
        TECLAS = {Gdk.KEY_Up: "arriba", Gdk.KEY_Down: "abajo", Gdk.KEY_Left: "izq", Gdk.KEY_Right: "der",
                  Gdk.KEY_Return: "enter", Gdk.KEY_KP_Enter: "enter", Gdk.KEY_space: "espacio", Gdk.KEY_BackSpace: "retroceso",
                  Gdk.KEY_Tab: "abajo", Gdk.KEY_ISO_Left_Tab: "arriba"}

        def al_tecla(_c, kv, _kc, estado_mod):
            if kv == Gdk.KEY_Escape:
                if mirar_abierto():
                    cerrar_ojos()
                elif est.copia()["menu"] is None and S["voz"].forzada is not None:
                    descartar_todo()                # con el teclado en un juego, Esc cierra el panel
                elif est.copia()["menu"] is None:
                    svc.cerrar_visible()            # sin menú, Esc descarta el aviso del tope
                elif S["nm"] is not None and S["nm"]["datos"] and S["nm"]["datos"].get("confirma"):
                    aplicar_accion({"id": "cancelar", "tipo": "cancelar"})      # Apagar/Reiniciar: Esc primero cancela
                else:
                    cerrar_menu()
                return True
            if S["nm"] is None and voz_duena() and (S["voz_dec"] or {}).get("escena") == "juego":
                if estado_mod & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK | Gdk.ModifierType.SUPER_MASK):
                    return False
                u = Gdk.keyval_to_unicode(kv)
                nom = TECLAS.get(kv) if kv not in (Gdk.KEY_space, Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab) else None
                # a juegos.tecla le llega el carácter, o el nombre de la tecla si no escribe nada: "enter", "retroceso", "izq", "der", "arriba", "abajo"
                z = juegos.tecla(partida(), nom or (chr(u) if u >= 32 else ""))
                if z:
                    accion_voz({"id": z})
                elif u >= 32 and chr(u).isalpha():
                    descartar_todo()                # te pusiste a escribir: se cierra y el foco vuelve a tu ventana, como siempre
                return True
            if S["nm"] is None and voz_duena() and S["voz_esc"] is not None and kv in (Gdk.KEY_Right, Gdk.KEY_Left, Gdk.KEY_Tab):
                destinos = ((S["voz_dec"] or {}).get("datos") or {}).get("destinos")
                m = "musica" if kv == Gdk.KEY_Left else "correo"      # desde "Tu día": → Correo, ← Música
                if destinos is None or m in destinos:
                    ir_pestana(m)
                return True
            if S["nm"] is None or pn.menu != S["nm"]["nombre"]:
                return False
            k = TECLAS.get(kv)
            if k is None and not (estado_mod & Gdk.ModifierType.CONTROL_MASK):
                u = Gdk.keyval_to_unicode(kv)
                k = chr(u) if u >= 32 else None
            if k is None:
                return False
            acc = S["nm"]["menu"].tecla(S["uic"], k)
            if acc is not None:
                aplicar_accion(acc)
            pedir_cuadro()
            return True
        tec.connect("key-pressed", al_tecla)

        # rueda: desplaza la lista del menú Avisos, recorre el horario de Hoy y mueve el volumen de Música
        rue = Gtk.EventControllerScroll.new(Gtk.EventControllerScrollFlags.VERTICAL)
        acum = {}

        def rueda_pasos(clave, dy):
            """Pasos enteros de la rueda: un panel táctil manda fracciones y se juntan hasta sumar uno."""
            v = acum.get(clave, 0.0) + dy
            n = int(v)
            acum[clave] = v - n
            return n

        def al_rueda(_c, _dx, dy):
            if S["nm"] is not None and pn.menu == S["nm"]["nombre"] and S["nm"]["nombre"] == "musica" \
                    and S["uic"].get("hover") in ("vol", "vol_ic") and (S["nm"]["datos"] or {}).get("vol") is not None:
                paso = rueda_pasos("vol", -dy)             # Música: la rueda sobre el volumen lo sube y lo baja de a 5
                if paso:
                    v = max(0, min(100, int(S["nm"]["datos"]["vol"]) + 5 * paso))
                    S["nm"]["datos"]["vol"] = v              # se ve ya; playerctl va por la cola de trabajo
                    rearmar_nuevo()
                    aplicar_accion({"id": "vol", "tipo": "desl", "valor": v})
                return True
            if voz_duena() and (S.get("voz_dec") or {}).get("escena") == "agenda" and S["voz_esc"] is not None:
                c = getattr(S["voz_esc"], "c", None) or {}
                if c.get("hoy_max", 0) > 0:                # Hoy con muchos eventos: la rueda recorre el horario por dentro
                    paso = rueda_pasos("hoy", dy)
                    nuevo = min(max(0, c.get("hoy_desde", 0) + paso), c["hoy_max"])
                    if paso and nuevo != c.get("hoy_desde"):
                        S["voz_ui"].setdefault("agenda", {})["desde"] = nuevo
                        S["voz"].forzar("agenda", vozlexa.SEG_PANEL)
                        sondear_voz()
                    return True
            if S["nm"] is not None and pn.menu == S["nm"]["nombre"]:
                S["uic"]["scroll"] = min(max(0, S["uic"].get("scroll", 0) + dy * M.Si(24)), S["nm"]["menu"].scroll_max)
                pedir_cuadro()
                return True
            if pn.menu == "avisos" and S["menu_av"] is not None:
                S["uic"]["scroll"] = min(max(0, S["uic"].get("scroll", 0) + dy * M.Si(24)), S["menu_av"].scroll_max)
                pedir_cuadro()
                return True
            return False
        rue.connect("scroll", al_rueda)
        da.add_controller(rue)
        win.add_controller(tec)

        # ---- cuadros: tick solo mientras algo se mueve; el resto del tiempo la ventana duerme
        def tick(_w, _clock):
            S["tick_hasta"] = S.get("tick_hasta", 0)
            da.queue_draw()
            if pn.quieto() and time.monotonic() > max(S["tick_hasta"], M.ANIM_HASTA[0]):
                S["tick"] = None
                return GLib.SOURCE_REMOVE
            return GLib.SOURCE_CONTINUE

        def pedir_cuadro(extra=0.0):
            if extra:
                S["tick_hasta"] = max(S.get("tick_hasta", 0), time.monotonic() + extra)
            if S["tick"] is None:
                S["tick"] = da.add_tick_callback(tick)
            da.queue_draw()
        S["pedir"] = pedir_cuadro

        def rotar():
            # el ticker rota cada 4.8 s: un ratito de cuadros para la animación de 280 ms.
            # Solo si hay algo que rotar (2+ elementos): con el ticker vacío redibujaba toda la barra para nada (~35 % de un núcleo).
            if len(est.copia().get("ticker") or []) > 1:
                pedir_cuadro(0.4)
            return GLib.SOURCE_CONTINUE

        win.present()
        sincronizar()
        if a.avisos:
            iniciar_demonio()
        sondear_voz()
        GLib.timeout_add(POLL_VOZ_MS, sondear_voz)      # la voz se lee también en --prueba (escena forzada con voz-barra-ctl)
        if not a.prueba:
            GLib.timeout_add(int(ROTA_CADA * 1000), rotar)
            arrancar_fuentes()
        if a.menu:
            GLib.idle_add(lambda: (abrir_menu(a.menu, next((i for i in items() if i.get("menu") == a.menu), None)), False)[1])
        servidor_ctl()

    def pedir_cuadro(extra=0.0):
        if "pedir" in S:
            S["pedir"](extra)

    # ---- fuentes de datos (eventos, sin consultas repetidas)
    S["fuentes"] = []

    def arrancar_fuentes():
        from .fuentes import audio, auriculares, bateria, datos_lexa, hypr, musica, ram, red, reloj
        for f in S["fuentes"]:
            if hasattr(f, "parar"):
                f.parar()
        S["fuentes"] = []
        reloj.Reloj(cambio, lambda ms, fn: GLib.timeout_add(ms, lambda: (fn(), False)[1])).iniciar()
        for f in (ram.Ram(cambio), hypr.Hypr(cambio), auriculares.Auriculares(cambio)):
            f.start()
            S["fuentes"].append(f)
        for f in (audio.Audio(cambio), red.Red(cambio), bateria.Bateria(cambio), musica.Musica(cambio),
                  musica.Musica(cambio, player=musica.SPOTIFY, clave="spotify"), datos_lexa.DatosLexa(releer_lexa)):
            f.iniciar()
            S["fuentes"].append(f)

    def iniciar_demonio():
        """Reclama el nombre D-Bus de avisos. Solo con --avisos; por defecto el de prueba (org.lexa.Notifications)."""
        nombre = a.nombre_dbus if a.nombre_dbus != APP_ID else demonio.NOMBRE_PRUEBA
        try:
            S["demonio"] = demonio.Demonio(svc, nombre)
            S["demonio"].iniciar()
        except Exception as e:      # sin bus o sin Gio: la barra sigue, sin avisos
            print("voz-barra: no pude iniciar el demonio de avisos:", e, file=sys.stderr)

    def servidor_ctl():
        srv = ctl.Servidor(est, Acciones)
        try:
            srv.abrir()
            srv.start()
            S["ctl"] = srv
        except OSError as e:
            print("voz-barra: no pude abrir el socket de control:", e, file=sys.stderr)

    app.connect("activate", activate)
    app.connect("shutdown", lambda *_: (S.get("ctl") and S["ctl"].cerrar(), cortar_oido()))
    return app.run([sys.argv[0]])


def precargar_layer_shell():
    """gtk4-layer-shell debe cargarse antes que libwayland: se reinicia el lanzador con LD_PRELOAD (igual que voz-isla)."""
    if "libgtk4-layer-shell" in os.environ.get("LD_PRELOAD", "") or os.environ.get("VOZ_BARRA_PRECARGA") == "1":
        return
    lib = next((os.path.realpath(p) for p in (  # Arch / Fedora y openSUSE / Debian y Ubuntu
        "/usr/lib/libgtk4-layer-shell.so.0", "/usr/lib64/libgtk4-layer-shell.so.0",
        f"/usr/lib/{os.uname().machine}-linux-gnu/libgtk4-layer-shell.so.0") if os.path.isfile(p)), "")
    if not os.path.isfile(lib):
        return
    env = dict(os.environ, VOZ_BARRA_PRECARGA="1", LD_PRELOAD=" ".join(x for x in (lib, os.environ.get("LD_PRELOAD", "")) if x))
    try:
        os.execve(sys.executable, [sys.executable, *sys.argv], env)
    except OSError:
        pass


_OIDO = {"p": None, "quiere": False, "vigila": False}


def _lanzar_oido(ruta):
    import subprocess
    env = {k: v for k, v in os.environ.items() if k != "LD_PRELOAD"}
    env["VOZ_ESFERA_PID"] = str(os.getpid())
    try:
        _OIDO["p"] = subprocess.Popen([ruta], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                      stderr=subprocess.DEVNULL, env=env)
    except OSError:
        pass


def encender_oido():
    """Prende el oído de "Lexa, <orden>" (voz-escucha) a mano; se reabre solo si se cae, hasta que lo apagues."""
    from gi.repository import GLib
    ruta = os.path.join(BIN, "voz-escucha")
    if not os.path.isfile(ruta):
        return
    _OIDO["quiere"] = True
    p = _OIDO["p"]
    if p is None or p.poll() is not None:
        _lanzar_oido(ruta)
    if not _OIDO["vigila"]:
        _OIDO["vigila"] = True

        def vigilar():
            if not _OIDO["quiere"]:
                _OIDO["vigila"] = False
                return False
            q = _OIDO["p"]
            if q is None or q.poll() is not None:
                _lanzar_oido(ruta)
            return True
        GLib.timeout_add_seconds(15, vigilar)


def apagar_oido():
    """Apaga el oído: voz-escucha se corta y no se vuelve a abrir solo."""
    _OIDO["quiere"] = False
    cortar_oido()


def cortar_oido():
    p = _OIDO["p"]
    if p is not None and p.poll() is None:
        try:
            p.terminate()
        except OSError:
            pass


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    a = parsear_cli(argv)
    falta = texto.faltan_fuentes()
    if falta:
        print("voz-barra: aviso: faltan las fuentes " + ", ".join(falta) + " (uso sans/monospace; no instalo nada)", file=sys.stderr)
    if a.png:
        return renderizar_png(a)
    precargar_layer_shell()
    try:
        return mostrar(a)
    except RuntimeError as e:
        print("voz-barra:", e, file=sys.stderr)
        return 1
