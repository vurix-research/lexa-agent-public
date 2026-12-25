"""Fila de las manos de Lexa: el piloto web y el de escritorio hacen una tarea por vez, en el orden en que se pidieron.

Un pedido que llega mientras otro trabaja no se rechaza: queda en la fila y arranca solo cuando le toca. «Lexa, pará»
frena lo que está andando y vacía la fila (frenar_todo). Sin IA, sin red: solo archivos en $XDG_RUNTIME_DIR/voz.

    with voz_fila.turno("web", pedido, avisar, frenado):   # espera su turno; Cancelado si dijiste «pará»
        ... la tarea ...
"""
import contextlib
import fcntl
import json
import os
import time

RUN = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache/voz/run"), "voz")
LOCK = os.path.join(RUN, "manos.lock")          # tomado mientras una tarea trabaja
FILA = os.path.join(RUN, "manos-fila.json")     # [{"id", "pid", "quien", "pedido", "t"}] los que esperan
CANDADO = os.path.join(RUN, "manos-fila.lock")  # para leer y escribir la fila sin pisarse
VACIAR = os.path.join(RUN, "manos-vaciar")      # su hora: «pará»; los que esperaban desde antes se van
ESPERA_MAX = 600   # segundos: un pedido que espera más que esto se descarta (ya no es lo que querías)
PASO = 0.15        # cada cuánto mira si le toca: lo que tarda en arrancar el siguiente


class Cancelado(Exception):
    """Dijiste «pará» (o esperó demasiado) antes de que le tocara."""


def _carpeta():
    os.makedirs(RUN, mode=0o700, exist_ok=True)


@contextlib.contextmanager
def _candado():
    _carpeta()
    with open(CANDADO, "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def _vivo(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, ValueError, TypeError):
        return False


def _leer():
    try:
        with open(FILA, encoding="utf-8") as f:
            fila = json.load(f)
        return [e for e in fila if isinstance(e, dict) and _vivo(e.get("pid"))] if isinstance(fila, list) else []
    except (OSError, ValueError):
        return []


def _escribir(fila):
    tmp = FILA + ".tmp"
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        json.dump(fila, f, ensure_ascii=False)
    os.replace(tmp, FILA)


def _anotar(quien, pedido):
    with _candado():
        fila = _leer()
        e = {"id": f"{time.time():.6f}-{os.getpid()}", "pid": os.getpid(), "quien": quien,
             "pedido": (pedido or "")[:200], "t": time.time()}
        fila.append(e)
        _escribir(fila)
        return e, len(fila)


def _borrar(eid):
    with _candado():
        _escribir([e for e in _leer() if e["id"] != eid])


def _primero(eid):
    fila = _leer()
    return bool(fila) and fila[0]["id"] == eid


def _vaciada_desde(t):
    try:
        return os.path.getmtime(VACIAR) >= t
    except OSError:
        return False


def lista():
    """Los que esperan, en orden."""
    return _leer()


def trabajando():
    """True si alguna tarea tiene las manos ahora."""
    _carpeta()
    with open(LOCK, "w") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return True
        fcntl.flock(f, fcntl.LOCK_UN)
        return False


def _esperar(quien, pedido, avisar, frenado, listo, tomar):
    """Espera ser el primero de la fila con las manos libres (y listo()). Devuelve el archivo del lock si tomar."""
    e, puesto = _anotar(quien, pedido)
    avisado, t0 = False, time.monotonic()
    try:
        while True:
            if frenado() or _vaciada_desde(e["t"]):
                raise Cancelado("Listo, no lo hago.")
            if time.monotonic() - t0 > ESPERA_MAX:
                raise Cancelado("Esperé demasiado y lo dejé.")
            if _primero(e["id"]) and listo():
                f = open(LOCK, "w")
                try:
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    if tomar:
                        return f
                    fcntl.flock(f, fcntl.LOCK_UN)
                    f.close()
                    return None
                except OSError:
                    f.close()
            if not avisado and time.monotonic() - t0 > PASO * 2:
                avisado = True
                avisar("Lo hago apenas termine lo otro." if puesto <= 1 else f"Lo hago después: hay {puesto - 1} antes.")
            time.sleep(PASO)
    finally:
        _borrar(e["id"])


@contextlib.contextmanager
def turno(quien, pedido, avisar=lambda t: None, frenado=lambda: False):
    """Tiene las manos durante el bloque. Si hay otra tarea, espera su turno (Cancelado si dijiste «pará»)."""
    f = _esperar(quien, pedido, avisar, frenado, lambda: True, tomar=True)
    try:
        yield
    finally:
        with contextlib.suppress(OSError):
            fcntl.flock(f, fcntl.LOCK_UN)
        f.close()


def esperar_turno(quien, pedido, avisar=lambda t: None, frenado=lambda: False, listo=lambda: True):
    """Como turno() pero sin quedarse las manos: para pasarle el pedido a un piloto que ya está abierto."""
    _esperar(quien, pedido, avisar, frenado, listo, tomar=False)


def frenar_todo():
    """«Lexa, pará»: frena las tareas que trabajan y vacía la fila. Devuelve True si había algo."""
    _carpeta()
    habia = bool(_leer()) or trabajando()
    for nombre in ("piloto", "escritorio"):
        try:
            with open(os.path.join(RUN, nombre + "-ocupado"), encoding="utf-8") as f:
                pid = int(f.read())
        except (OSError, ValueError):
            continue
        if _vivo(pid):
            habia = True
            open(os.path.join(RUN, nombre + "-freno"), "w").close()
    with open(VACIAR, "w") as f:
        f.write(str(time.time()))
    return habia
