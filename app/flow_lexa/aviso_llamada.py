"""Aviso «¿Grabo esta llamada?». Proceso aparte: `flow-lexa aviso-llamada --app Zoom --clave zoom`.

Escribe la respuesta en la salida: `grabar`, `no` o `silenciar`. Solo un clic en «Grabar» da `grabar`;
cerrar, Esc, el tiempo cumplido o cualquier falla dan `no`. Este proceso no graba: decide quien lo llamó.

Tres formas de mostrarse, la primera que el escritorio permita (FLOW_LEXA_AVISO_MODO la fuerza):
- capa: tarjeta flotante arriba a la derecha con layer-shell (Hyprland, KDE, sway, labwc...). No roba el teclado.
- notificacion: aviso del sistema con botones (GNOME no tiene layer-shell; su servidor sí muestra botones).
- ventana: ventana chica común, si no hay ni una cosa ni la otra.
"""
import os
import sys

from flow_lexa import textos as tx
from flow_lexa.css import CSS_AVISO_LLAMADA, px
from flow_lexa.paths import es_test

NS = "flow-lexa-llamada"       # el mismo de la píldora: las reglas de desenfoque del escritorio ya lo conocen
DURA_S = 30
ANCHO = 400
MODOS = ("capa", "notificacion", "ventana")
BUS = "org.freedesktop.Notifications"
RUTA = "/org/freedesktop/Notifications"


def textos_aviso(app):
    app = str(app or "").strip() or "Una app"
    return {
        "titulo": tx.AVISO_LLAMADA_TIT,
        "detalle": tx.AVISO_LLAMADA_DET.format(app=app),
        "grabar": tx.AVISO_LLAMADA_GRABAR,
        "no": tx.AVISO_LLAMADA_NO,
        "silenciar": tx.AVISO_LLAMADA_SILENCIAR.format(app=app),
    }


def acciones_notificacion(app):
    """Lista plana id, etiqueta que pide org.freedesktop.Notifications."""
    t = textos_aviso(app)
    return ["grabar", t["grabar"], "no", t["no"], "silenciar", t["silenciar"]]


def respuesta_de_accion(clave):
    """Acción de la notificación → respuesta. Tocar el cuerpo («default») o cerrarla no graba."""
    return clave if clave in ("grabar", "silenciar") else "no"


def elegir_modo(capa_ok, acciones_ok, pedido=None):
    pedido = (pedido if pedido is not None else os.environ.get("FLOW_LEXA_AVISO_MODO") or "").strip().lower()
    if pedido in MODOS and (pedido != "capa" or capa_ok):
        return pedido
    if capa_ok:
        return "capa"
    return "notificacion" if acciones_ok else "ventana"


def _args(argv):
    app, clave, dura = "", "", DURA_S
    argv = list(argv or [])
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("--app", "--clave", "--dura") and i + 1 < len(argv):
            v = argv[i + 1]
            if a == "--app":
                app = v
            elif a == "--clave":
                clave = v
            else:
                try:
                    dura = max(1, int(float(v)))
                except ValueError:
                    pass
            i += 2
            continue
        i += 1
    return app, clave, dura


def cmd_aviso_llamada(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "aviso-llamada":
        argv = argv[1:]
    app, _clave, dura = _args(argv)
    prueba = (os.environ.get("FLOW_LEXA_AVISO_PRUEBA") or "").strip().lower()
    if es_test() and prueba:            # solo en pruebas: contesta sin pantalla
        print(prueba if prueba in ("grabar", "silenciar") else "no")
        return 0
    from flow_lexa.pildora import precargar_layer_shell
    if (os.environ.get("FLOW_LEXA_AVISO_MODO") or "").strip().lower() in ("", "capa"):
        precargar_layer_shell()
    try:
        r = mostrar(app, dura=dura)
    except Exception as e:
        print(f"aviso-llamada: {e}", file=sys.stderr)
        r = "no"
    print(r if r in ("grabar", "silenciar") else "no", flush=True)
    return 0


def _capa():
    """Gtk4LayerShell si este escritorio lo soporta; si no, None."""
    try:
        import gi
        gi.require_version("Gtk4LayerShell", "1.0")
        from gi.repository import Gtk4LayerShell
        return Gtk4LayerShell if Gtk4LayerShell.is_supported() else None
    except Exception:
        return None


def _servidor_con_acciones(Gio, GLib):
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        r = bus.call_sync(BUS, RUTA, BUS, "GetCapabilities", None, GLib.VariantType("(as)"),
                          Gio.DBusCallFlags.NONE, 1500, None)
        return bus if "actions" in r.unpack()[0] else None
    except Exception:
        return None


def mostrar(app, dura=DURA_S):
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Gdk", "4.0")
    from gi.repository import Gdk, Gio, GLib, Gtk
    Gtk.init()
    if Gdk.Display.get_default() is None:
        raise RuntimeError("sin pantalla")
    capa = _capa()
    pedido = (os.environ.get("FLOW_LEXA_AVISO_MODO") or "").strip().lower()
    bus = None
    if capa is None or pedido == "notificacion":
        bus = _servidor_con_acciones(Gio, GLib)
    modo = elegir_modo(capa is not None, bus is not None, pedido)
    if modo == "notificacion" and bus is not None:
        return _notificacion(app, dura, bus, Gio, GLib)
    return _tarjeta(app, dura, capa if modo == "capa" else None, Gtk, Gdk, Gio, GLib)


def _notificacion(app, dura, bus, Gio, GLib):
    t = textos_aviso(app)
    lazo = GLib.MainLoop()
    est = {"r": "no", "id": 0}

    def al_evento(_c, _s, _p, _i, senal, params):
        datos = params.unpack()
        if not est["id"] or datos[0] != est["id"]:
            return
        if senal == "ActionInvoked":
            est["r"] = respuesta_de_accion(datos[1])
        lazo.quit()

    sub = [bus.signal_subscribe(BUS, BUS, s, RUTA, None, Gio.DBusSignalFlags.NONE, al_evento)
           for s in ("ActionInvoked", "NotificationClosed")]
    hints = {"urgency": GLib.Variant("y", 2),               # se queda a la vista hasta contestar
             "desktop-entry": GLib.Variant("s", "flow-lexa"),
             "category": GLib.Variant("s", "call.incoming")}
    r = bus.call_sync(BUS, RUTA, BUS, "Notify",
                      GLib.Variant("(susssasa{sv}i)", ("Lexa", 0, "flow-lexa", t["titulo"], t["detalle"],
                                                       acciones_notificacion(app), hints, dura * 1000)),
                      GLib.VariantType("(u)"), Gio.DBusCallFlags.NONE, 3000, None)
    est["id"] = r.unpack()[0]

    def vencio():
        try:
            bus.call_sync(BUS, RUTA, BUS, "CloseNotification", GLib.Variant("(u)", (est["id"],)),
                          None, Gio.DBusCallFlags.NONE, 1500, None)
        except Exception:
            pass
        lazo.quit()
        return False

    GLib.timeout_add_seconds(dura, vencio)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, 15, vencio)
    lazo.run()
    for s in sub:
        bus.signal_unsubscribe(s)
    return est["r"]


def _tarjeta(app, dura, capa, Gtk, Gdk, Gio, GLib):
    t = textos_aviso(app)
    est = {"r": "no"}
    prov = Gtk.CssProvider()
    try:
        prov.load_from_string(CSS_AVISO_LLAMADA)
    except AttributeError:
        prov.load_from_data(CSS_AVISO_LLAMADA.encode())
    Gtk.StyleContext.add_provider_for_display(
        Gdk.Display.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
    gapp = Gtk.Application(application_id="ar.lexa.flow.aviso", flags=Gio.ApplicationFlags.NON_UNIQUE)

    def salir(r=None):
        if r:
            est["r"] = r
        gapp.quit()
        return False

    def activar(_a):
        win = Gtk.Window()
        win.set_application(gapp)
        win.set_decorated(False)
        win.set_resizable(False)
        win.set_title(t["titulo"])
        win.remove_css_class("background")
        win.add_css_class("flow-pildora")
        if capa is None:
            win.add_css_class("sin-capa")
        try:
            gi = __import__("gi")
            gi.require_version("Adw", "1")
            from gi.repository import Adw
            from flow_lexa import ajustes, css
            Adw.init()
            css.sync_clase_oscuro(win, css.aplicar_esquema(Adw, ajustes.tema()),
                                  transparente=ajustes.transparente())
        except Exception:
            pass
        if capa is not None:
            capa.init_for_window(win)
            capa.set_namespace(win, NS)
            capa.set_layer(win, capa.Layer.OVERLAY)
            capa.set_keyboard_mode(win, capa.KeyboardMode.NONE)     # no le saca el teclado a la llamada
            for borde in (capa.Edge.TOP, capa.Edge.RIGHT):
                capa.set_anchor(win, borde, True)
                capa.set_margin(win, borde, px(20))

        tarjeta = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(12))
        tarjeta.add_css_class("pildora")
        tarjeta.add_css_class("aviso-llamada")
        tarjeta.set_size_request(px(ANCHO), -1)
        cab = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(12))
        try:
            from flow_lexa.dibujo import esfera
            logo = esfera(Gtk, px(26))
            logo.set_valign(Gtk.Align.START)
            cab.append(logo)
        except Exception:
            pass
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(3))
        col.set_hexpand(True)
        tit = Gtk.Label(label=t["titulo"])
        tit.add_css_class("titulo-pildora")
        tit.set_xalign(0)
        det = Gtk.Label(label=t["detalle"])
        det.add_css_class("aviso-pildora")
        det.set_xalign(0)
        det.set_wrap(True)
        det.set_max_width_chars(42)
        col.append(tit)
        col.append(det)
        cab.append(col)
        tarjeta.append(cab)

        def boton(texto, clase, r):
            b = Gtk.Button(label=texto)
            b.add_css_class(clase)
            b.set_cursor_from_name("pointer")
            b.connect("clicked", lambda *_: salir(r))
            return b

        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(8))
        b_no = boton(t["no"], "boton-esconder", "no")
        b_si = boton(t["grabar"], "boton-detener", "grabar")
        b_no.set_hexpand(True)
        b_si.set_hexpand(True)
        fila.append(b_no)
        fila.append(b_si)
        tarjeta.append(fila)
        b_mudo = boton(t["silenciar"], "enlace-aviso", "silenciar")
        b_mudo.set_halign(Gtk.Align.CENTER)
        lab = b_mudo.get_child()
        if isinstance(lab, Gtk.Label):
            lab.set_ellipsize(3)
            lab.set_max_width_chars(46)
        tarjeta.append(b_mudo)

        marco = Gtk.Box()
        m = px(16) if capa is not None else px(10)      # lugar para la sombra
        for poner in (marco.set_margin_top, marco.set_margin_bottom, marco.set_margin_start, marco.set_margin_end):
            poner(m)
        marco.append(tarjeta)
        win.set_child(marco)
        tecla = Gtk.EventControllerKey()
        tecla.connect("key-pressed", lambda _c, k, *_: (salir("no"), True)[1] if k == Gdk.KEY_Escape else False)
        win.add_controller(tecla)
        win.connect("close-request", lambda *_: salir("no"))
        win.present()
        if capa is None:
            win.set_focus(b_no)      # Enter sin mirar no graba
        est["win"] = win

    gapp.connect("activate", activar)
    GLib.timeout_add_seconds(dura, salir)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, 15, salir)
    gapp.run([])
    return est["r"]
