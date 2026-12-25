"""Marcas de momento durante una grabación: «Marcar» en la píldora o `flow-lexa marcar`.

Cada marca es el segundo (desde el inicio) en que se tocó. Se guardan en marcas.json, dentro de la
carpeta de la grabación (al lado de yo.wav / otra.wav). Al terminar, el grabador las pasa a la
llamada y el resumen las recibe como momentos a destacar. Nunca sale audio: son solo números y una
nota corta que escribe quien graba.
"""
import json
import time
from pathlib import Path

from flow_lexa.io_atomico import escribir_atomico

ARCHIVO = "marcas.json"
INICIO = "inicio.json"
MAX_MARCAS = 200
MAX_NOTA = 120


def fmt_tiempo(seg):
    """mm:ss (o h:mm:ss) para mostrar un segundo."""
    try:
        t = max(0, int(float(seg or 0)))
    except (TypeError, ValueError):
        t = 0
    h, resto = divmod(t, 3600)
    if h:
        return f"{h}:{resto // 60:02d}:{resto % 60:02d}"
    return f"{resto // 60}:{resto % 60:02d}"


def _ruta(carpeta):
    return Path(carpeta) / ARCHIVO


def escribir_inicio(carpeta, epoch=None):
    """Guarda cuándo empezó la grabación (epoch) para que `flow-lexa marcar` calcule el segundo."""
    epoch = time.time() if epoch is None else float(epoch)
    escribir_atomico(Path(carpeta) / INICIO, json.dumps({"epoch": epoch}))


def segundos_desde_inicio(carpeta, ahora=None):
    """Segundos desde que arrancó la grabación de esa carpeta; None si no se sabe."""
    try:
        epoch = float(json.loads((Path(carpeta) / INICIO).read_text(encoding="utf-8"))["epoch"])
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
        return None
    ahora = time.time() if ahora is None else float(ahora)
    return max(0.0, ahora - epoch)


def _limpia(v):
    """Entrada de marca válida o None (un JSON roto o a mano no rompe nada)."""
    if not isinstance(v, dict):
        return None
    try:
        t = float(v.get("t"))
    except (TypeError, ValueError):
        return None
    if t != t or t < 0:  # NaN o negativo
        return None
    nota = " ".join(str(v.get("nota") or "").split())[:MAX_NOTA]
    return {"t": round(t, 1), "nota": nota}


def leer(carpeta):
    """Lista de marcas [{t, nota}] ordenada por tiempo. Lista vacía si no hay archivo o está roto."""
    try:
        bruto = json.loads(_ruta(carpeta).read_text(encoding="utf-8"))
    except (OSError, ValueError, json.JSONDecodeError):
        return []
    if not isinstance(bruto, list):
        return []
    limpias = [m for m in (_limpia(v) for v in bruto) if m is not None]
    limpias.sort(key=lambda m: m["t"])
    return limpias[:MAX_MARCAS]


def agregar(carpeta, segundos, nota=""):
    """Suma una marca en `segundos` y la devuelve. No duplica: dos toques en el mismo segundo cuentan una vez."""
    m = _limpia({"t": segundos, "nota": nota})
    if m is None:
        raise ValueError("segundo inválido")
    actuales = leer(carpeta)
    if any(abs(x["t"] - m["t"]) < 1.0 for x in actuales):
        return next(x for x in actuales if abs(x["t"] - m["t"]) < 1.0)
    lista = sorted(actuales + [m], key=lambda x: x["t"])[-MAX_MARCAS:]
    escribir_atomico(_ruta(carpeta), json.dumps(lista, ensure_ascii=False))
    return m


def texto_para_resumen(marcas):
    """Bloque de texto que se suma al material del resumen. "" si no hay marcas."""
    lineas = []
    for m in marcas or []:
        limpia = _limpia(m)
        if limpia is None:
            continue
        linea = f"- {fmt_tiempo(limpia['t'])}"
        if limpia["nota"]:
            linea += f": {limpia['nota']}"
        lineas.append(linea)
    if not lineas:
        return ""
    return ("Momentos que marcó quien grabó (destacalos en el resumen si el contenido los respalda):\n"
            + "\n".join(lineas))


def marcar_en_curso(nota="", ahora=None):
    """Marca el segundo actual en la grabación en curso. (ok, texto para mostrar)."""
    from flow_lexa.grabador import leer_sesion
    carpeta = leer_sesion()
    if carpeta is None:
        return False, ""
    seg = segundos_desde_inicio(carpeta, ahora=ahora)
    if seg is None:
        return False, ""
    m = agregar(carpeta, seg, nota=nota)
    return True, fmt_tiempo(m["t"])


def cmd_marcar(argv=None):
    """`flow-lexa marcar [nota]`: marca el momento en la grabación en curso (para un atajo de teclado)."""
    import sys
    from flow_lexa import textos as tx
    argv = list(sys.argv[1:] if argv is None else argv)
    ok, marca = marcar_en_curso(" ".join(argv))
    if not ok:
        print(tx.PILDORA_SIN_SESION, file=sys.stderr)
        return 1
    print(tx.PILDORA_MARCADA.format(marca=marca))
    return 0
