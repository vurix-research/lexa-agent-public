"""Workspaces desde el socket2 de Hyprland (eventos). `hyprctl` solo una vez al arrancar (workspaces + clients).
Eventos: workspacev2, createworkspacev2, destroyworkspacev2, focusedmonv2/focusedmon, openwindow, closewindow,
movewindowv2. La lógica (EstadoWS) es pura y se prueba con líneas de ejemplo."""
import json
import os
import socket
import threading
import time

from . import correr, esperas, registrar_lanza


def parsear_evento(linea):
    """'workspacev2>>2,2' -> ('workspacev2', ['2', '2']). Los argumentos se parten en comas (el último puede
    llevar comas: título de ventana)."""
    nombre, _, resto = (linea or "").partition(">>")
    return nombre, resto.split(",") if resto else []


def _entero(s):
    try:
        return int(s)
    except (TypeError, ValueError):
        return None


class EstadoWS:
    """Workspaces normales (id > 0): cuántos mostrar, cuál está activo y cuáles tienen ventanas."""

    def __init__(self, minimo=5):
        self.minimo = minimo
        self.activo = 1
        self.existentes = set()
        self.ventanas = {}      # dirección -> id de workspace
        self.nombre_a_id = {}   # nombre -> id (por si el nombre no es el número)
        # 2026-12-25: la barra vive en un monitor; los escritorios de otro (HDMI, pantalla virtual) no van en ella.
        # Antes aparecían como puntos de más y tocarlos mandaba el foco a la otra pantalla ("se tilda").
        self.monitor = None     # conector del monitor de la barra; None = sin filtro
        self.mon_foco = None    # monitor con el foco
        self.ajenos = set()     # ids de escritorios que están en otro monitor

    def fijar_monitores(self, workspaces):
        """Recalcula qué escritorios son de otro monitor (lista de `hyprctl workspaces -j`)."""
        if not self.monitor:
            return
        self.ajenos = {i for w in workspaces or [] for i in [_entero(w.get("id"))]
                       if i and i > 0 and w.get("monitor") != self.monitor}

    def _mio(self, i):
        return i not in self.ajenos and (not self.monitor or not self.mon_foco or self.mon_foco == self.monitor)

    def cargar(self, workspaces, activo=None, clientes=(), monitor=None, mon_foco=None):
        """workspaces: lista de `hyprctl workspaces -j`; clientes: lista de `hyprctl clients -j`.
        monitor: conector de la barra (activo debe ser el escritorio visible en ese monitor)."""
        self.monitor, self.mon_foco = monitor, mon_foco
        self.fijar_monitores(workspaces)
        for w in workspaces or []:
            i = _entero(w.get("id"))
            if i and i > 0:
                self.existentes.add(i)
                self.nombre_a_id[str(w.get("name"))] = i
        if activo:
            self.activo = _entero(activo) or self.activo
        for c in clientes or []:
            i = _entero((c.get("workspace") or {}).get("id"))
            if i and i > 0 and c.get("address"):
                self.ventanas[c["address"].replace("0x", "")] = i

    def aplicar(self, nombre, a):
        """Aplica un evento. Devuelve True si cambió algo visible."""
        antes = self.estado()
        if nombre == "workspacev2" and a:
            i = _entero(a[0])
            if i and i > 0:
                self.existentes.add(i)
                if self._mio(i):
                    self.activo = i
                elif self.monitor and self.mon_foco and self.mon_foco != self.monitor:
                    self.ajenos.add(i)          # se abrió en la otra pantalla
        elif nombre == "focusedmonv2" and len(a) >= 2:
            self.mon_foco = a[0]
            i = _entero(a[1])
            if i and i > 0 and self._mio(i):
                self.activo = i
        elif nombre == "focusedmon" and len(a) >= 2:
            self.mon_foco = a[0]
            i = self.nombre_a_id.get(a[1]) or _entero(a[1])
            if i and i > 0 and self._mio(i):
                self.activo = i
        elif nombre == "createworkspacev2" and len(a) >= 2:
            i = _entero(a[0])
            if i and i > 0:
                self.existentes.add(i)
                self.nombre_a_id[a[1]] = i
        elif nombre == "destroyworkspacev2" and a:
            i = _entero(a[0])
            self.existentes.discard(i)
            self.ajenos.discard(i)
            for d in [d for d, w in self.ventanas.items() if w == i]:
                del self.ventanas[d]
        elif nombre == "openwindow" and len(a) >= 2:
            i = self.nombre_a_id.get(a[1]) or _entero(a[1])
            if i and i > 0:
                self.ventanas[a[0]] = i
        elif nombre == "closewindow" and a:
            self.ventanas.pop(a[0], None)
        elif nombre == "movewindowv2" and len(a) >= 2:
            i = _entero(a[1])
            if i and i > 0:
                self.ventanas[a[0]] = i
            else:
                self.ventanas.pop(a[0], None)   # a un especial: ya no cuenta
        return self.estado() != antes

    def estado(self):
        n = max([self.minimo, self.activo] + list(self.existentes - self.ajenos))
        return {"n": n, "activo": self.activo, "ocupados": sorted(set(self.ventanas.values()) - self.ajenos)}


EV_MONITOR = ("createworkspacev2", "moveworkspacev2", "monitoraddedv2", "monitorremovedv2", "monitoradded",
              "monitorremoved")


def monitor_de_barra(monitores, env=None):
    """Conector del monitor de la barra, igual que app.monitor_barra: LEXA_MONITOR o la pantalla interna (eDP*)."""
    env = os.environ if env is None else env
    nombres = [str(x.get("name") or "") for x in monitores or []]
    quiero = env.get("LEXA_MONITOR", "")
    if quiero in nombres:
        return quiero
    return next((n for n in nombres if n.startswith("eDP")), None)


def ruta_socket2(env=None):
    env = os.environ if env is None else env
    base = env.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    firma = env.get("HYPRLAND_INSTANCE_SIGNATURE", "")
    return os.path.join(base, "hypr", firma, ".socket2.sock") if firma else None


class Hypr(threading.Thread):
    """Lee el socket2 en un hilo; relanza la conexión con espera creciente si se corta."""

    def __init__(self, emitir, env=None):
        super().__init__(daemon=True, name="hypr")
        self.emitir, self.env, self.ws, self._p = emitir, env, EstadoWS(), threading.Event()

    def _inicial(self):
        try:
            w = json.loads(correr(["hyprctl", "workspaces", "-j"]) or "[]")
            a = json.loads(correr(["hyprctl", "activeworkspace", "-j"]) or "{}")
            c = json.loads(correr(["hyprctl", "clients", "-j"]) or "[]")
            m = json.loads(correr(["hyprctl", "monitors", "-j"]) or "[]")
        except ValueError:
            return
        mio, foco, act = monitor_de_barra(m, self.env), None, a.get("id")
        for x in m:
            if x.get("focused"):
                foco = x.get("name")
            if mio and x.get("name") == mio:
                act = (x.get("activeWorkspace") or {}).get("id") or act
        self.ws = EstadoWS()
        self.ws.cargar(w, act, c, monitor=mio, mon_foco=foco)
        self.emitir("ws", self.ws.estado())

    def _monitores(self):
        """Un escritorio o una pantalla cambió de lugar: se vuelve a preguntar cuáles son de otro monitor."""
        try:
            w = json.loads(correr(["hyprctl", "workspaces", "-j"]) or "[]")
        except ValueError:
            return
        antes = self.ws.estado()
        self.ws.fijar_monitores(w)
        if self.ws.estado() != antes:
            self.emitir("ws", self.ws.estado())

    def run(self):
        ruta = ruta_socket2(self.env)
        if not ruta:
            return
        espera = esperas()
        while not self._p.is_set():
            try:
                registrar_lanza(f"socket {ruta}")
                s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                s.connect(ruta)
                self._inicial()   # tras conectar: no se pierde ningún evento entre la lectura y la escucha
                t0 = time.monotonic()
                buf = b""
                while not self._p.is_set():
                    d = s.recv(4096)
                    if not d:
                        break
                    buf += d
                    *lineas, buf = buf.split(b"\n")
                    cambio = mover = False
                    for l in lineas:
                        n, a = parsear_evento(l.decode("utf-8", "replace"))
                        cambio = self.ws.aplicar(n, a) or cambio
                        mover = mover or n in EV_MONITOR
                    if cambio:
                        self.emitir("ws", self.ws.estado())
                    if mover:
                        self._monitores()
                if time.monotonic() - t0 > 10:
                    espera = esperas()
            except OSError:
                pass
            self._p.wait(next(espera))

    def parar(self):
        self._p.set()
