"""Avisa cuando cambian las tareas, los recordatorios o los eventos guardados por Lexa (flow-lexa.db), para que los paneles
de la barra se actualicen al momento. Sin consultas repetidas: inotify (Gio.FileMonitor) despierta y recién ahí se mira.
Leer el calendario también escribe en la base (fecha de la última sincronización): por eso se compara el contenido y no la
fecha del archivo; si no, cada lectura dispararía otra. Solo lee, y guarda nada más que una huella en memoria."""
import hashlib
import os
import sqlite3

from . import Antirrebote

TABLAS = ("tareas", "tareas_llamada", "recordatorios", "gcal_eventos")
SIN = {"gcal_eventos": {"raw", "actualizado"}}            # cambian en cada sincronización aunque el evento sea el mismo
ESPERA_MS = 150


def ruta_db(env=None):
    env = os.environ if env is None else env
    if env.get("FLOW_LEXA_DATA_DIR"):
        return os.path.join(env["FLOW_LEXA_DATA_DIR"], "flow-lexa.db")
    base = env.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(base, "flow-lexa", "flow-lexa.db")


def huella(ruta):
    """Huella del contenido que muestran los paneles; None si la base no se puede leer ahora."""
    from urllib.parse import quote
    if not os.path.isfile(ruta):
        return None
    h = hashlib.sha256()
    try:
        con = sqlite3.connect(f"file:{quote(ruta)}?mode=ro", uri=True, timeout=2)
        try:
            con.execute("BEGIN")                           # todas las tablas del mismo momento
            for t in TABLAS:
                cols = [c[1] for c in con.execute(f"PRAGMA table_info({t})") if c[1] not in SIN.get(t, ())]
                if cols:
                    lista = ", ".join(f'"{c}"' for c in cols)
                    h.update(repr((t, sorted(map(repr, con.execute(f"SELECT {lista} FROM {t}"))))).encode())
        finally:
            con.close()
    except sqlite3.Error:
        return None
    return h.hexdigest()


class DatosLexa:
    """`al_cambiar()` se llama en un hilo aparte, una vez por cambio real."""

    def __init__(self, al_cambiar, ruta=None):
        self.al_cambiar, self.ruta = al_cambiar, ruta or ruta_db()
        self._huella, self._mon = huella(self.ruta), None
        self._junta = Antirrebote(ESPERA_MS, self.revisar)

    def iniciar(self):
        from gi.repository import Gio
        self._mon = Gio.File.new_for_path(self.ruta).monitor_file(Gio.FileMonitorFlags.NONE, None)
        self._mon.set_rate_limit(100)
        self._mon.connect("changed", lambda *_: self._junta.disparar())

    def revisar(self):
        h = huella(self.ruta)
        if h is None or h == self._huella:
            return False
        self._huella = h
        self.al_cambiar()
        return True

    def parar(self):
        if self._mon:
            self._mon.cancel()
            self._mon = None
