"""Batería de unos auriculares Bluetooth, tomada de un archivo JSON que escribe otro programa de la compu
(por defecto ~/.config/jbl-app/vigia.json, del panel de los JBL: {"bateria": 90}; null = desconectados).
Opcional: si esa carpeta no existe, la fuente no arranca y la barra no muestra nada. Sin subprocesos."""
import json
import os
import threading
import time

INTERVALO_S = 15
VIEJO_S = 300          # un dato sin renovar en 5 min se toma como "no están"
AUSENTE = {"presente": False, "pct": 0}


def ruta():
    return os.environ.get("LEXA_BARRA_AURICULARES") or os.path.expanduser("~/.config/jbl-app/vigia.json")


def parsear(texto, edad_s=0):
    """('{"bateria": 90}', 3) -> {'presente': True, 'pct': 90}; null, basura o dato viejo -> ausente."""
    try:
        b = json.loads(texto).get("bateria")
    except (ValueError, AttributeError):
        return dict(AUSENTE)
    if isinstance(b, bool) or not isinstance(b, (int, float)) or edad_s > VIEJO_S:
        return dict(AUSENTE)
    return {"presente": True, "pct": max(0, min(100, int(b)))}


def leer(archivo=None):
    archivo = archivo or ruta()
    try:
        edad = time.time() - os.path.getmtime(archivo)
        with open(archivo, encoding="utf-8") as f:
            return parsear(f.read(), edad)
    except OSError:
        return dict(AUSENTE)


class Auriculares(threading.Thread):
    def __init__(self, emitir, intervalo=INTERVALO_S):
        super().__init__(daemon=True, name="auriculares")
        self.emitir, self.intervalo, self._p = emitir, intervalo, threading.Event()

    def start(self):
        if os.path.isdir(os.path.dirname(ruta())):       # sin el panel de auriculares instalado no hay nada que mirar
            super().start()

    def run(self):
        while not self._p.is_set():
            self.emitir("auriculares", leer())
            self._p.wait(self.intervalo)

    def parar(self):
        self._p.set()
