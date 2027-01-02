"""Píldora chica flotante (GTK4 layer-shell) mientras se graba: punto, tiempo, ondas y parar.
Al tocarla se abre un panel con lo que se dice (pildora_vivo.py); al tocarla de nuevo, se cierra.
Proceso aparte: `flow-lexa pildora --t0 MONOTONIC`. Namespace flow-lexa-llamada.
Detener escribe el archivo de parada. Esc/cerrar NO detiene la grabación.

Arrastre: overlay del monitor + Gtk.Fixed (el compositor no mueve la ventana
en cada evento; el gesto queda 1:1 al cursor). Umbral clic/arrastre 4 px.
"""
import math
import os
import signal
import sys
import time

from flow_lexa.css import CSS_PILDORA, px
from flow_lexa.motion import TOAST_IN_MS, TOAST_OUT_MS
from flow_lexa import textos as tx

NS = "flow-lexa-llamada"
AVISO = tx.AVISO_CONSENT
MARGEN = 12              # lugar para la sombra
AVISO_INICIO_SEG = 6     # al empezar recuerda avisar a la otra persona; después queda solo el tiempo
AVISO_LARGO_SEG = 10     # «Llevás 2 h grabando» se ve este rato
TICK_MS = 100
MARGEN_INF_DEFAULT = 40
CSS = CSS_PILDORA
DRAG_UMBRAL = 4
SNAP_UMBRAL = 24
HIT_MIN = 36


class Estado:
    codigo = 0
    app = None


class EstadoPildora:
    """Cerrada = solo la píldora. Abierta = además el panel con lo que se dice."""

    def __init__(self, abierta=False):
        self.abierta = bool(abierta)

    def alternar(self):
        self.abierta = not self.abierta
        return self.abierta


def aviso_visible(elapsed, aviso_seg=0):
    """Texto corto que se ve un rato en lugar de las ondas, o "" casi siempre."""
    if elapsed < AVISO_INICIO_SEG:
        return tx.PILDORA_AVISO
    if aviso_seg and aviso_seg <= elapsed < aviso_seg + AVISO_LARGO_SEG:
        return tx.LLEVAS_H.format(h=horas_enteras(aviso_seg))
    return ""


def acomodar(base, w, h, mon_w, mon_h):
    """Dónde va la ventana de w×h para que la píldora (base = x, y, w, h cerrada) no se mueva.
    Crece parejo a los costados; hacia arriba si la píldora está en la mitad de abajo."""
    bx, by, bw, bh = base
    y = by - (h - bh) if by + bh / 2 > mon_h / 2 else by
    return clamp_posicion(bx - (w - bw) / 2, y, mon_w, mon_h, w, h)


def _marca(seg):
    t = max(0, int(seg))
    h, m = divmod(t, 3600)
    if h:
        return f"{h}:{m // 60:02d}:{t % 60:02d}"
    return f"{t // 60}:{t % 60:02d}"


def horas_enteras(seg):
    try:
        seg = float(seg or 0)
    except (TypeError, ValueError):
        seg = 0.0
    return max(1, int(round(seg / 3600.0)))


def texto_pildora(elapsed, aviso_seg=0, unificado=True):
    """Título de la píldora. Aviso: 'Llevás 2 h grabando'. Con unificado, suma dictado/Lexa."""
    marca = _marca(elapsed)
    try:
        elapsed = float(elapsed or 0)
        aviso_seg = float(aviso_seg or 0)
    except (TypeError, ValueError):
        aviso_seg = 0.0
    if aviso_seg > 0 and elapsed >= aviso_seg:
        h = horas_enteras(aviso_seg)
        base = tx.LLEVAS_H_MARCA.format(h=h, marca=marca)
    else:
        base = tx.GRABANDO_MARCA.format(marca=marca)
    if not unificado:
        return base
    try:
        from flow_lexa import modo_audio
        modo_audio.sync_desde_externos()
        r = modo_audio.resumen_ui()
        extras = [p for p in r.get("partes") or [] if p != "Grabando"]
        if extras:
            cabeza, cola = base.rsplit(" · ", 1)
            return f"{cabeza} · {' · '.join(extras)} · {cola}"
    except Exception:
        pass
    return base


def es_arrastre(dx, dy, umbral=DRAG_UMBRAL):
    """True si el movimiento supera el umbral (clic vs arrastre)."""
    try:
        dx, dy, umbral = float(dx), float(dy), float(umbral)
    except (TypeError, ValueError):
        return False
    return math.hypot(dx, dy) >= umbral


def parsear_posicion(xs, ys):
    """Strings de ajustes → (x, y) o None."""
    try:
        if xs is None or ys is None or str(xs).strip() == "" or str(ys).strip() == "":
            return None
        return int(xs), int(ys)
    except (TypeError, ValueError):
        return None


def parsear_posicion_xy(s):
    """'120,640' → (120, 640) o None."""
    s = str(s or "").strip()
    if "," not in s:
        return None
    a, b = s.split(",", 1)
    return parsear_posicion(a, b)


def clave_monitor(monitor_id):
    mid = str(monitor_id or "").strip()
    if not mid:
        return ""
    limpio = "".join(ch if ch.isalnum() or ch in "._-+x" else "_" for ch in mid)
    return f"pildora_pos_{limpio}" if limpio else ""


def posicion_default(mon_w, mon_h, pill_w, pill_h, margen_inf=MARGEN_INF_DEFAULT):
    """Abajo al centro, ~40 px del borde inferior."""
    try:
        mon_w, mon_h = int(mon_w), int(mon_h)
        pill_w, pill_h = int(pill_w), int(pill_h)
        margen_inf = int(margen_inf)
    except (TypeError, ValueError):
        return 0, 0
    x = max(0, (mon_w - pill_w) // 2)
    y = max(0, mon_h - pill_h - margen_inf)
    return x, y


def clamp_posicion(x, y, mon_w, mon_h, pill_w, pill_h):
    try:
        x, y = int(round(float(x))), int(round(float(y)))
        mon_w, mon_h = int(mon_w), int(mon_h)
        pill_w, pill_h = int(pill_w), int(pill_h)
    except (TypeError, ValueError):
        return 0, 0
    max_x = max(0, mon_w - pill_w)
    max_y = max(0, mon_h - pill_h)
    return max(0, min(x, max_x)), max(0, min(y, max_y))


def magnetismo(x, y, mon_w, mon_h, pill_w, pill_h,
               umbral=SNAP_UMBRAL, margen_inf=MARGEN_INF_DEFAULT):
    """Al soltar, pega a bordes/esquinas/centro inferior si está a < umbral px."""
    x, y = clamp_posicion(x, y, mon_w, mon_h, pill_w, pill_h)
    try:
        umbral = int(umbral)
    except (TypeError, ValueError):
        umbral = SNAP_UMBRAL
    max_x = max(0, int(mon_w) - int(pill_w))
    max_y = max(0, int(mon_h) - int(pill_h))
    cx, cy = posicion_default(mon_w, mon_h, pill_w, pill_h, margen_inf)
    if abs(x - cx) <= umbral and abs(y - cy) <= umbral:
        return cx, cy
    if x <= umbral:
        x = 0
    elif x >= max_x - umbral:
        x = max_x
    if y <= umbral:
        y = 0
    elif y >= max_y - umbral:
        y = max_y
    return x, y


def leer_posicion(monitor_id=None, path=None):
    from flow_lexa import ajustes
    clave = clave_monitor(monitor_id)
    if clave:
        v = ajustes.leer(clave, default="", path=path)
        parsed = parsear_posicion_xy(v)
        if parsed is not None:
            return parsed
    return parsear_posicion(
        ajustes.leer("pildora_x", default="", path=path),
        ajustes.leer("pildora_y", default="", path=path),
    )


def guardar_posicion(x, y, monitor_id=None, path=None):
    from flow_lexa import ajustes
    xi, yi = int(x), int(y)
    ajustes.guardar("pildora_x", str(xi), path=path)
    ajustes.guardar("pildora_y", str(yi), path=path)
    clave = clave_monitor(monitor_id)
    if clave:
        ajustes.guardar(clave, f"{xi},{yi}", path=path)
    return xi, yi


def precargar_layer_shell():
    if "libgtk4-layer-shell" in os.environ.get("LD_PRELOAD", ""):
        return
    if os.environ.get("FLOW_LEXA_PILDORA_PRECARGA") == "1":
        return
    lib = next((os.path.realpath(p) for p in (  # Arch / Fedora y openSUSE / Debian y Ubuntu
        "/usr/lib/libgtk4-layer-shell.so.0", "/usr/lib64/libgtk4-layer-shell.so.0",
        f"/usr/lib/{os.uname().machine}-linux-gnu/libgtk4-layer-shell.so.0") if os.path.isfile(p)), "")
    if not os.path.isfile(lib):
        return
    env = dict(os.environ, FLOW_LEXA_PILDORA_PRECARGA="1",
               LD_PRELOAD=" ".join(x for x in (lib, os.environ.get("LD_PRELOAD", "")) if x))
    try:
        os.execve(sys.executable, [sys.executable, *sys.argv], env)
    except OSError:
        pass


def _parse_args(argv):
    t0 = time.monotonic()
    max_seg = 0.0
    aviso_seg = 0.0
    argv = list(argv or [])
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--t0" and i + 1 < len(argv):
            try:
                t0 = float(argv[i + 1])
            except ValueError:
                pass
            i += 2
            continue
        if a.startswith("--t0="):
            try:
                t0 = float(a.split("=", 1)[1])
            except ValueError:
                pass
            i += 1
            continue
        if a == "--max-seg" and i + 1 < len(argv):
            try:
                max_seg = float(argv[i + 1])
            except ValueError:
                pass
            i += 2
            continue
        if a.startswith("--max-seg="):
            try:
                max_seg = float(a.split("=", 1)[1])
            except ValueError:
                pass
            i += 1
            continue
        if a == "--aviso-seg" and i + 1 < len(argv):
            try:
                aviso_seg = float(argv[i + 1])
            except ValueError:
                pass
            i += 2
            continue
        if a.startswith("--aviso-seg="):
            try:
                aviso_seg = float(a.split("=", 1)[1])
            except ValueError:
                pass
            i += 1
            continue
        i += 1
    return t0, max_seg, aviso_seg


def detener(cancelar=False):
    """Crea el archivo de parada que lee el grabador. No cierra esta ventana. Con `cancelar`, lo grabado
    va a la papelera sin transcribir ni resumir."""
    from flow_lexa.grabador import pedir_detener, stop_path
    pedir_detener(cancelar=cancelar)
    try:
        return stop_path().is_file()
    except OSError:
        return False


def _modo_prueba():
    v = (os.environ.get("FLOW_LEXA_PILDORA_PRUEBA") or "").strip().lower()
    return v if v not in ("0", "false", "no") else ""


def cmd_pildora(argv=None):
    """Subcomando `flow-lexa pildora`. Proceso aparte; no comparte Gtk.Application."""
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "pildora":
        argv = argv[1:]
    t0, max_seg, aviso_seg = _parse_args(argv)
    prueba = _modo_prueba()
    if prueba:
        print('{"subcomando":"pildora","aviso":"%s"}' % AVISO)
        if prueba == "detener" or os.environ.get("FLOW_LEXA_PILDORA_DETENER") == "1":
            detener()
        return 0
    precargar_layer_shell()
    try:
        return mostrar(t0=t0, max_seg=max_seg, aviso_seg=aviso_seg)
    except Exception:
        fallback_notify()
        return 0


def fallback_notify():
    import subprocess
    try:
        subprocess.run(
            ["notify-send", "-a", "Lexa", "-u", "critical",
             "Grabando llamada",
             AVISO + ". Para parar: flow-lexa detener"],
            timeout=3, check=False,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError):
        pass
    return 0


def _cargar_gtk():
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Gdk", "4.0")
    gi.require_version("Gtk4LayerShell", "1.0")
    from gi.repository import Gtk, Gdk, GLib, Gio, Gtk4LayerShell
    if not Gtk4LayerShell.is_supported():
        raise RuntimeError("layer-shell no soportado")
    return Gtk, Gdk, GLib, Gio, Gtk4LayerShell


def _monitor_de(win, Gdk, LayerShell=None):
    display = Gdk.Display.get_default()
    if display is None:
        return None
    mon = None
    try:
        surface = win.get_surface() if win is not None else None
    except Exception:
        surface = None
    if surface is not None:
        try:
            mon = display.get_monitor_at_surface(surface)
        except AttributeError:
            mon = None
    if mon is None and LayerShell is not None and win is not None:
        try:
            mon = LayerShell.get_monitor(win)
        except Exception:
            mon = None
    if mon is None:
        try:
            mons = display.get_monitors()
            if mons.get_n_items() > 0:
                mon = mons.get_item(0)
        except Exception:
            mon = None
    return mon


def monitor_id_de(mon):
    if mon is None:
        return "default"
    for attr in ("get_connector", "get_description", "get_model"):
        fn = getattr(mon, attr, None)
        if not fn:
            continue
        try:
            v = (fn() or "").strip()
        except Exception:
            v = ""
        if v:
            return v
    try:
        geo = mon.get_geometry()
        return f"{int(geo.width)}x{int(geo.height)}+{int(geo.x)}+{int(geo.y)}"
    except Exception:
        return "default"


def _monitor_tam(win, Gdk, LayerShell=None):
    mon = _monitor_de(win, Gdk, LayerShell)
    if mon is None:
        return 1920, 1080, "default"
    geo = mon.get_geometry()
    return int(geo.width), int(geo.height), monitor_id_de(mon)


def _wid_tam(w):
    """Tamaño que pide el contenido ahora (no espera a que el compositor lo dibuje)."""
    from gi.repository import Gtk
    ancho = w.measure(Gtk.Orientation.HORIZONTAL, -1)[1]
    return max(ancho, 1), max(w.measure(Gtk.Orientation.VERTICAL, ancho)[1], 1)


def aplicar_posicion(win, LayerShell, Edge, x, y):
    """Ancla top+left; x/y son márgenes en el monitor (no mueve un overlay invisible)."""
    LayerShell.set_anchor(win, Edge.TOP, True)
    LayerShell.set_anchor(win, Edge.LEFT, True)
    LayerShell.set_anchor(win, Edge.BOTTOM, False)
    LayerShell.set_anchor(win, Edge.RIGHT, False)
    LayerShell.set_margin(win, Edge.TOP, max(0, int(y)))
    LayerShell.set_margin(win, Edge.LEFT, max(0, int(x)))
    LayerShell.set_margin(win, Edge.BOTTOM, 0)
    LayerShell.set_margin(win, Edge.RIGHT, 0)


def cursor_global():
    """Posición del cursor en el layout de Hyprland. None si no hay hyprctl."""
    import subprocess
    try:
        r = subprocess.run(
            ["hyprctl", "cursorpos"],
            capture_output=True, text=True, timeout=0.15, check=False,
        )
        s = (r.stdout or "").strip().replace(" ", "")
        if r.returncode == 0 and "," in s:
            a, b = s.split(",", 1)
            return int(a), int(b)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    return None


def _es_control(widget):
    """True en un botón, el campo de preguntar o el panel: ahí no se arrastra ni se cierra."""
    from gi.repository import Gtk
    w = widget
    while w is not None:
        if isinstance(w, (Gtk.Button, Gtk.Editable)) or w.has_css_class("panel-grab"):
            return True
        w = w.get_parent()
    return False


class Ondas:
    """Cinco barritas con el volumen reciente (la voz más fuerte de las dos). Quietas = silencio."""

    N, ALTO_MIN, ALTO_MAX = 5, 3, 16

    def __init__(self, Gtk):
        self.root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=3)
        self.root.add_css_class("ondas-grab")
        self.root.set_valign(Gtk.Align.CENTER)
        self.root.set_size_request(-1, self.ALTO_MAX)
        self.niveles = [0.0] * self.N
        self.barras = []
        for _i in range(self.N):
            b = Gtk.Box()
            b.set_valign(Gtk.Align.CENTER)
            b.set_size_request(3, self.ALTO_MIN)
            self.root.append(b)
            self.barras.append(b)

    def sumar(self, nivel):
        self.niveles = self.niveles[1:] + [max(0.0, min(1.0, float(nivel or 0.0)))]
        for b, n in zip(self.barras, self.niveles):
            alto = self.ALTO_MIN + (self.ALTO_MAX - self.ALTO_MIN) * math.sqrt(n)
            b.set_size_request(3, int(round(alto)))


def nivel_grabacion(carpeta):
    """Volumen de ahora, 0..1: el más alto entre el micrófono y la otra persona."""
    from flow_lexa import grabador
    if carpeta is None:
        return 0.0
    return max(grabador.nivel_pista_viva(carpeta / p) or 0.0 for p in ("yo.wav", "otra.wav"))


def _cursor(widget, nombre):
    try:
        widget.set_cursor_from_name(nombre)
    except Exception:
        pass


def mostrar(t0=None, on_detener=None, max_seg=0, evento=None, aviso_seg=0):
    """Ventana overlay. Detener escribe el stop file. Esc/cerrar solo oculta la píldora."""
    if _modo_prueba():
        print('{"subcomando":"pildora","aviso":"%s"}' % AVISO)
        if _modo_prueba() == "detener" or os.environ.get("FLOW_LEXA_PILDORA_DETENER") == "1":
            detener()
        return 0
    t0 = t0 if t0 is not None else time.monotonic()
    Gtk, Gdk, GLib, Gio, Gtk4LayerShell = _cargar_gtk()
    def _pildora_anima():
        try:
            from flow_lexa import ajustes
            if ajustes.reducir_movimiento():
                return False
        except Exception:
            pass
        try:
            s = Gtk.Settings.get_default()
            if s is not None and not s.get_property("gtk-enable-animations"):
                return False
        except Exception:
            pass
        return True

    anima = _pildora_anima()
    display = Gdk.Display.get_default()
    if display is None:
        raise RuntimeError("sin display")
    provider = Gtk.CssProvider()
    try:
        provider.load_from_string(CSS)
    except AttributeError:
        provider.load_from_data(CSS.encode())
    Gtk.StyleContext.add_provider_for_display(
        display, provider, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)

    app = Gtk.Application(application_id="ar.lexa.flow.pildora",
                          flags=Gio.ApplicationFlags.NON_UNIQUE)
    Estado.app = app
    ui = EstadoPildora()
    pos = {"x": 0, "y": 0, "sx": 0, "sy": 0, "arrastre": False,
           "doble": False, "tocada": False, "mid": "default", "base": None, "tam": None}

    cerrando = {"v": False}

    def solo_cerrar(*_a):
        if cerrando["v"]:
            return True
        cerrando["v"] = True
        rev = getattr(Estado, "revelador", None)
        if anima and rev is not None:
            try:
                rev.set_transition_duration(TOAST_OUT_MS)
                rev.set_reveal_child(False)
            except Exception:
                pass

            def _quit():
                if Estado.app is not None:
                    Estado.app.quit()
                return False

            GLib.timeout_add(TOAST_OUT_MS + 20, _quit)
            return True
        if Estado.app is not None:
            Estado.app.quit()
        return True

    def al_detener(*_a):
        detener()
        if on_detener:
            try:
                on_detener()
            except Exception:
                pass
        solo_cerrar()

    def al_cancelar(*_a):
        detener(cancelar=True)
        solo_cerrar()

    def al_senal(_sig, _frm):
        GLib.idle_add(solo_cerrar)

    try:
        signal.signal(signal.SIGTERM, al_senal)
        signal.signal(signal.SIGINT, al_senal)
    except ValueError:
        pass

    def activate(_app):
        win = Gtk.Window()
        win.set_application(app)
        win.set_decorated(False)
        win.set_resizable(False)
        win.set_title("Grabando llamada")
        win.remove_css_class("background")
        win.add_css_class("flow-pildora")
        if not anima:
            win.add_css_class("reducir-movimiento")
        try:
            import gi as _gi
            _gi.require_version("Adw", "1")
            from gi.repository import Adw as _Adw
            from flow_lexa import ajustes as _aj
            from flow_lexa import css as _css
            _Adw.init()
            _tema = _aj.tema()
            osc = _css.aplicar_esquema(_Adw, _tema)
            _css.sync_clase_oscuro(win, osc, transparente=_aj.transparente())
        except Exception:
            pass
        Gtk4LayerShell.init_for_window(win)
        Gtk4LayerShell.set_namespace(win, NS)
        Gtk4LayerShell.set_layer(win, Gtk4LayerShell.Layer.OVERLAY)
        Gtk4LayerShell.set_keyboard_mode(win, Gtk4LayerShell.KeyboardMode.ON_DEMAND)
        Gtk4LayerShell.set_exclusive_zone(win, -1)
        Edge = Gtk4LayerShell.Edge

        def _btn_cursor(b):
            _cursor(b, "pointer")
            return b

        card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(8))
        card.add_css_class("grab-chica")
        card.set_halign(Gtk.Align.CENTER)
        card.set_tooltip_text(tx.PILDORA_TIP)
        punto = Gtk.Box()
        punto.add_css_class("punto-rojo")
        punto.set_valign(Gtk.Align.CENTER)
        card.append(punto)
        lab_t = Gtk.Label(label="0:00")
        lab_t.add_css_class("tiempo-grab")
        card.append(lab_t)
        lab_a = Gtk.Label(label=tx.PILDORA_AVISO)
        lab_a.add_css_class("aviso-grab")
        lab_a.set_visible(False)
        card.append(lab_a)
        ondas = Ondas(Gtk)
        card.append(ondas.root)
        btn = _btn_cursor(Gtk.Button())
        btn.add_css_class("parar-grab")
        btn.set_tooltip_text(tx.ACCION_DETENER)
        btn.update_property([Gtk.AccessibleProperty.LABEL], [tx.ACCION_DETENER])
        btn.set_size_request(HIT_MIN, HIT_MIN)
        btn.set_valign(Gtk.Align.CENTER)
        circulo = Gtk.CenterBox()
        circulo.add_css_class("circulo-parar")
        circulo.set_halign(Gtk.Align.CENTER)
        circulo.set_valign(Gtk.Align.CENTER)
        cuadrado = Gtk.Box()
        cuadrado.add_css_class("cuadrado-parar")
        cuadrado.set_halign(Gtk.Align.CENTER)
        cuadrado.set_valign(Gtk.Align.CENTER)
        circulo.set_center_widget(cuadrado)
        btn.set_child(circulo)
        btn.connect("clicked", al_detener)
        card.append(btn)
        b_x = _btn_cursor(Gtk.Button.new_from_icon_name("window-close-symbolic"))
        b_x.add_css_class("cancelar-grab")
        b_x.set_tooltip_text(tx.PILDORA_CANCELAR)
        b_x.update_property([Gtk.AccessibleProperty.LABEL], [tx.PILDORA_CANCELAR])
        b_x.set_size_request(HIT_MIN, HIT_MIN)
        b_x.set_valign(Gtk.Align.CENTER)
        b_x.connect("clicked", al_cancelar)
        card.append(b_x)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(6))
        for lado in ("start", "end", "top", "bottom"):
            getattr(outer, f"set_margin_{lado}")(MARGEN)
        outer.append(card)
        carpeta = None
        try:  # lo que se dice, preguntar y marcar (ver pildora_vivo.py); nace cerrado
            from flow_lexa import ajustes as _aj_vivo, grabador as _gb_vivo, vivo as _vivo_m
            from flow_lexa.pildora_vivo import PanelVivo
            carpeta = _gb_vivo.leer_sesion()
            panel = PanelVivo(
                Gtk, GLib, carpeta, px, lambda w: _cursor(w, "pointer"),
                ajustes_on=_aj_vivo.transcripcion_viva(),
                privacidad_vista=_vivo_m.privacidad_vista(),
            )
            panel.root.set_visible(False)
            outer.append(panel.root)
        except Exception:
            panel = None

        mw0, mh0, mid0 = _monitor_tam(None, Gdk, Gtk4LayerShell)
        pos["mid"] = mid0
        bw, bh = _wid_tam(outer)   # cerrada y sin aviso: el tamaño de referencia
        try:
            saved = leer_posicion(mid0)
        except Exception:
            saved = None
        if saved is None:
            x0, y0 = posicion_default(mw0, mh0, bw, bh)
        else:
            x0, y0 = clamp_posicion(saved[0], saved[1], mw0, mh0, bw, bh)
        pos["base"] = (x0, y0, bw, bh)
        pos["c0"] = None

        rev = Gtk.Revealer()
        try:
            tipo = (Gtk.RevealerTransitionType.CROSSFADE
                    if anima else Gtk.RevealerTransitionType.NONE)
        except AttributeError:
            tipo = Gtk.RevealerTransitionType.NONE
        rev.set_transition_type(tipo)
        rev.set_transition_duration(TOAST_IN_MS if anima else 0)
        rev.set_reveal_child(False)
        rev.set_child(outer)
        Estado.revelador = rev
        win.set_child(rev)
        win.connect("close-request", solo_cerrar)
        _cursor(outer, "grab")

        def med():
            mw, mh, mid = _monitor_tam(win, Gdk, Gtk4LayerShell)
            pos["mid"] = mid
            ww, hh = _wid_tam(outer)
            return mw, mh, ww, hh

        def aplicar_xy(nx, ny):
            mw, mh, ww, hh = med()
            pos["x"], pos["y"] = clamp_posicion(nx, ny, mw, mh, ww, hh)
            aplicar_posicion(win, Gtk4LayerShell, Edge, pos["x"], pos["y"])

        def reubicar(*_a):
            """Si cambió el tamaño (aviso, panel, texto nuevo), la píldora queda en su lugar."""
            mw, mh, ww, hh = med()
            pos["tam"] = (ww, hh)
            # El panel va del lado hacia donde crece: arriba de la píldora en la mitad de abajo.
            _x, by, _w, alto = pos["base"]
            if panel is not None:
                if by + alto / 2 > mh / 2:
                    outer.reorder_child_after(card, panel.root)
                else:
                    outer.reorder_child_after(panel.root, card)
            pos["x"], pos["y"] = acomodar(pos["base"], ww, hh, mw, mh)
            aplicar_posicion(win, Gtk4LayerShell, Edge, pos["x"], pos["y"])
            return False

        def fijar_base(bx, by):
            pos["base"] = (int(bx), int(by), bw, bh)
            try:
                guardar_posicion(bx, by, pos["mid"])
            except Exception:
                pass
            reubicar()

        def al_default():
            mw, mh, _w, _h = med()
            fijar_base(*posicion_default(mw, mh, bw, bh))

        def al_alternar():
            if panel is None:
                return
            panel.root.set_visible(ui.alternar())
            if ui.abierta:
                panel.actualizar_texto()
            reubicar()

        win.connect("map", lambda *_a: GLib.idle_add(reubicar))

        drag = Gtk.GestureDrag()
        drag.set_button(1)

        def al_drag_begin(g, x, y):
            pos["tocada"] = False
            destino = outer.pick(x, y, Gtk.PickFlags.DEFAULT)
            if destino is None or _es_control(destino):
                g.set_state(Gtk.EventSequenceState.DENIED)
                return
            pos["tocada"] = True
            pos["sx"], pos["sy"] = pos["x"], pos["y"]
            pos["c0"] = cursor_global()
            pos["arrastre"] = False
            pos["doble"] = False
            outer.add_css_class("arrastrando")
            _cursor(outer, "grabbing")
            _cursor(win, "grabbing")

        def al_drag_update(_g, dx, dy):
            if not pos["tocada"] or (not es_arrastre(dx, dy) and not pos["arrastre"]):
                return
            pos["arrastre"] = True
            cur = cursor_global()
            if cur is not None and pos.get("c0") is not None:
                nx = pos["sx"] + (cur[0] - pos["c0"][0])
                ny = pos["sy"] + (cur[1] - pos["c0"][1])
            else:
                nx = pos["sx"] + dx
                ny = pos["sy"] + dy
            aplicar_xy(nx, ny)

        def al_drag_end(_g, _dx, _dy):
            # GTK avisa el final también cuando el gesto se rechazó por caer en un botón. Si acá se abría el
            # panel, la píldora se movía con el dedo todavía apretado y el botón perdía el clic.
            if not pos["tocada"]:
                return
            pos["tocada"] = False
            outer.remove_css_class("arrastrando")
            _cursor(outer, "grab")
            _cursor(win, "default")
            if pos["arrastre"]:
                pos["arrastre"] = False
                mw, mh, ww, hh = med()
                abajo = pos["base"][1] + bh / 2 > mh / 2
                bx = pos["x"] + (ww - bw) / 2
                by = pos["y"] + (hh - bh if abajo else 0)
                fijar_base(*magnetismo(bx, by, mw, mh, bw, bh))
                return
            if not pos.get("doble"):
                al_alternar()

        drag.connect("drag-begin", al_drag_begin)
        drag.connect("drag-update", al_drag_update)
        drag.connect("drag-end", al_drag_end)
        outer.add_controller(drag)

        click = Gtk.GestureClick()
        click.set_button(1)

        def al_click(g, n_press, x, y):
            if n_press != 2:
                return
            destino = outer.pick(x, y, Gtk.PickFlags.DEFAULT)
            if destino is None or _es_control(destino):
                return
            pos["doble"] = True
            al_alternar()   # deshace el primer clic: el doble solo la devuelve a su lugar
            al_default()

        click.connect("pressed", al_click)
        outer.add_controller(click)

        teclas = Gtk.EventControllerKey()

        def al_tecla(_c, keyval, _code, _state):
            if keyval == Gdk.KEY_Escape:
                solo_cerrar()
                return True
            return False

        teclas.connect("key-pressed", al_tecla)
        win.add_controller(teclas)

        def tick():
            elapsed = time.monotonic() - t0
            marca = _marca(elapsed)
            if lab_t.get_text() != marca:
                lab_t.set_text(marca)
            aviso = aviso_visible(elapsed, float(aviso_seg or 0))
            if aviso:
                lab_a.set_text(aviso)
            lab_a.set_visible(bool(aviso))
            ondas.root.set_visible(not aviso)
            try:
                ondas.sumar(nivel_grabacion(carpeta))
                if panel is not None and ui.abierta:
                    panel.tick()
            except Exception:
                pass
            if not pos["arrastre"] and _wid_tam(outer) != pos["tam"]:
                reubicar()
            if max_seg and elapsed >= float(max_seg):
                solo_cerrar()
                return False
            if evento is not None:
                try:
                    if evento.is_set():
                        solo_cerrar()
                        return False
                except Exception:
                    pass
            return True

        tick()
        GLib.timeout_add(TICK_MS, tick)
        win.present()
        GLib.idle_add(lambda: rev.set_reveal_child(True) or False)

    app.connect("activate", activate)
    app.run(None)
    Estado.app = None
    return Estado.codigo


if __name__ == "__main__":
    sys.exit(cmd_pildora(sys.argv[1:]))
