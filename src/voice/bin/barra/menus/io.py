"""Efectos de los menús: todo lo que toca el sistema pasa por un objeto IO (en pruebas se reemplaza por uno falso que
solo anota). Cada subproceso se anota en barra.log ('lanza ...'). Sin GTK."""
import subprocess

from ..fuentes import menus as D, registrar_lanza


class IO:
    def __init__(self, dnd=None):
        self._dnd = dnd             # callable(bool) que cambia No molestar (lo da la app)

    def run(self, cmd, timeout=4):
        """Orden corta y síncrona (wpctl, brightnessctl, nmcli...). Devuelve True si salió bien."""
        registrar_lanza(cmd)
        try:
            return subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=timeout).returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False

    def lanzar(self, cmd):
        """Proceso suelto y desacoplado (walker, hyprlock, apagar...)."""
        registrar_lanza(cmd)
        try:
            subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
            return True
        except OSError:
            return False

    def abrir(self, url):
        """Entrar a una reunión / abrir un enlace: `abrir-aqui url <link>` si existe; si no, xdg-open."""
        p = D.script("abrir-aqui")
        return self.lanzar([p, "url", url] if p else ["xdg-open", url])

    def abrir_gmail(self, hilo=None, asunto=None, redactar=False):
        """Gmail en Chrome con la cuenta y el perfil guardados (barra/gmail.py): la bandeja, un mail (por id del hilo o,
        si no hay, buscando el asunto) o un mail nuevo. Sin ese navegador, el link se abre como cualquier otro."""
        from .. import gmail
        destino = gmail.url(hilo=hilo, asunto=asunto, redactar=redactar)
        cmd = gmail.comando(destino)
        return self.lanzar(cmd) if cmd else self.abrir(destino)

    def dnd(self, v):
        if self._dnd:
            self._dnd(bool(v))

    def script(self, nombre):
        return D.script(nombre)

    def cargar_mes(self, anio, mes):
        """Al pasar de mes: lo último conocido ya (None si nunca se leyó); lo que falte llega solo, por detrás."""
        return D.cargar_mes_ya(anio, mes)

    def precargar_meses(self, anio, mes):
        D.precargar_meses(anio, mes)
