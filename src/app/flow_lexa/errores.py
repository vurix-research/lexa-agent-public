"""Los errores de la app quedan en ~/.cache/lexa/errores.log (solo en esta compu; no se manda a ningún lado).

GTK se traga las excepciones de los botones y la app suele abrirse sin terminal: sin esto se perdían."""
import datetime
import faulthandler
import sys
import threading
import traceback

TOPE_BYTES = 200_000
_archivo_caidas = None      # faulthandler necesita el archivo abierto mientras viva el proceso


def ruta():
    from flow_lexa.actualizar import dir_cache
    return dir_cache() / "errores.log"


def _preparar():
    """La carpeta lista y el archivo por debajo del tope (se queda con la mitad más nueva)."""
    p = ruta()
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists() and p.stat().st_size > TOPE_BYTES:
        p.write_bytes(p.read_bytes()[-TOPE_BYTES // 2:])
    return p


def anotar(donde, tipo=None, valor=None, tb=None):
    """Guarda un error con su traza (por defecto, el que se está atendiendo). Nunca lanza."""
    try:
        if tipo is None:
            tipo, valor, tb = sys.exc_info()
        texto = "".join(traceback.format_exception(tipo, valor, tb))
        with open(_preparar(), "a", encoding="utf-8") as f:
            f.write(f"--- {datetime.datetime.now():%Y-%m-%d %H:%M:%S} {donde}\n{texto}\n")
        print(texto, file=sys.stderr)
    except Exception:  # noqa: BLE001 - anotar un error no puede romper nada
        pass


def instalar():
    """Engancha las excepciones sueltas (GTK e hilos) y las caídas del proceso."""
    global _archivo_caidas
    sys.excepthook = lambda t, v, tb: (sys.__excepthook__(t, v, tb) if issubclass(t, KeyboardInterrupt)
                                       else anotar("app", t, v, tb))
    threading.excepthook = lambda a: (None if a.exc_type is SystemExit
                                      else anotar("hilo", a.exc_type, a.exc_value, a.exc_traceback))
    try:
        _archivo_caidas = open(_preparar(), "a", encoding="utf-8")  # noqa: SIM115
        faulthandler.enable(_archivo_caidas)
    except (OSError, ValueError, RuntimeError):
        _archivo_caidas = None
