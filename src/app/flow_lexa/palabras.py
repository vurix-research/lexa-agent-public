"""Las palabras que Lexa aprendió sola (voz-palabras las suma a vocabulario.txt, debajo de su título)."""
import os
from pathlib import Path

from flow_lexa import io_atomico
from flow_lexa.paths import exigir_escritura_ok, voz_config

TITULO = "# Aprendidas solas"


def _ruta():
    return Path(os.environ.get("VOZ_VOCABULARIO") or Path(voz_config()).parent / "vocabulario.txt")


def _lineas():
    try:
        return _ruta().read_text(encoding="utf-8").splitlines()
    except OSError:
        return []


def _corte(lineas):
    return next((n for n, l in enumerate(lineas) if l.startswith(TITULO)), None)


def leer():
    lineas = _lineas()
    i = _corte(lineas)
    return [] if i is None else [l.strip() for l in lineas[i + 1:] if l.strip() and not l.startswith("#")]


def borrar(palabra):
    """Saca una aprendida sola; voz-palabras no la vuelve a sumar. Las que escribió la persona no se tocan."""
    ruta = _ruta()
    exigir_escritura_ok(ruta)
    with io_atomico.bloqueo(ruta):
        lineas = _lineas()
        i = _corte(lineas)
        if i is None:
            return
        quedan = lineas[:i + 1] + [l for l in lineas[i + 1:] if l.strip() != palabra]
        io_atomico.escribir_unico(ruta, "\n".join(quedan) + "\n", 0o600)
