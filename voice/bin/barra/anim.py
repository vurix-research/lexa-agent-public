"""Micro-animaciones estilo macOS (2026-12-20), por tiempo y sin estado de cuadros: el valor depende solo de cuándo
empezó cada transición, así da igual cuántas veces por cuadro (o cada cuánto) se pregunte.

- nivel(clave, activo): fondo de hover que aparece en 120 ms y se va en 220 ms (0..1, ease).
- rodar(clave, texto): dígitos que ruedan cuando cambia un número de la barra (hora, batería, RAM).
- foco(x, y, w, h, r): el anillo de foco del teclado se desliza de un control al siguiente.

Todo salta al destino con LEXA_SIN_ANIMACION=1 (reducir movimiento). La primera vez que se ve una clave arranca ya en
su destino: un render suelto (pruebas, PNG) sale idéntico al de antes."""
import os
import time

from . import medidas as M

ENTRA, SALE = 0.12, 0.22          # hover: entra rápido, se va más lento (como macOS)
RODAR_DUR = 0.32
FOCO_DUR = 0.20
ESPACIO = [None]                  # menú que se está dibujando: separa las claves de un menú de las del otro

_NIV = {}                         # clave -> [desde, hacia, t0, dur, ult]
_CAM = {}                         # clave -> [valor, t0] (una por lugar de la pantalla: no crece)
_ROD = {}                         # clave -> [viejo, nuevo, t0]
_FOCO = {}                        # "r" (destino), "d" (desde), "t0", "ult", "esp"
_PODA = [0.0]


def quieto():
    return os.environ.get("LEXA_SIN_ANIMACION") == "1"


def _ease(u):
    u = min(1.0, max(0.0, u))
    return 1 - (1 - u) ** 3          # ease-out cúbico


def _suave(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def _seguir(hasta):
    M.ANIM_HASTA[0] = max(M.ANIM_HASTA[0], hasta + .03)


def _podar(ahora):
    if ahora - _PODA[0] < 2.0:
        return
    _PODA[0] = ahora
    for k in [k for k, e in _NIV.items() if e[1] == 0.0 and ahora - e[4] > 2.0 and ahora - e[2] > e[3]]:
        del _NIV[k]
    for k in [k for k, e in _ROD.items() if ahora - e[2] > 30.0 and e[0] == e[1]]:
        del _ROD[k]


def nivel(clave, activo, entra=ENTRA, sale=SALE):
    """0..1 del fondo de hover de `clave`. `activo`: el puntero está encima ahora."""
    hacia = 1.0 if activo else 0.0
    if quieto():
        return hacia
    ahora = time.monotonic()
    clave = (ESPACIO[0], clave)
    e = _NIV.get(clave)
    if e is None:
        _NIV[clave] = [hacia, hacia, ahora - 1.0, ENTRA, ahora]
        _podar(ahora)
        return hacia
    e[4] = ahora
    if e[1] != hacia:
        e[0] = _valor(e, ahora)
        e[1], e[2], e[3] = hacia, ahora, entra if activo else sale
    v = _valor(e, ahora)
    if ahora - e[2] < e[3]:
        _seguir(e[2] + e[3])
    return v


def _valor(e, ahora):
    u = (ahora - e[2]) / e[3]
    return e[0] + (e[1] - e[0]) * (_ease(u) if e[1] > e[0] else _suave(u))


def cambio(clave, valor, dur=.28):
    """0..1 desde que `valor` cambió para `clave` (1 si está quieto o es la primera vez): lo nuevo entra, no salta."""
    if quieto():
        return 1.0
    ahora, clave = time.monotonic(), (ESPACIO[0], clave)
    e = _CAM.get(clave)
    if e is None or e[0] != valor:
        _CAM[clave] = e = [valor, ahora if e is not None else ahora - 10.0]
    u = (ahora - e[1]) / dur
    if u >= 1:
        return 1.0
    _seguir(e[1] + dur)
    return _ease(u)


def rodar(clave, s):
    """(viejo, u 0..1) mientras `s` reemplaza al texto anterior de `clave`; None si está quieto."""
    if quieto():
        return None
    ahora = time.monotonic()
    clave = (ESPACIO[0], clave)
    e = _ROD.get(clave)
    if e is None:
        _ROD[clave] = [s, s, ahora - 10.0]
        return None
    if e[1] != s:
        e[0] = e[1] if ahora - e[2] >= RODAR_DUR else e[0]     # un cambio a mitad de camino sigue desde el más viejo
        e[1], e[2] = s, ahora
    u = (ahora - e[2]) / RODAR_DUR
    if u >= 1.0:
        e[0] = e[1]
        return None
    _seguir(e[2] + RODAR_DUR)
    return e[0], u


def activos(espacio):
    """Claves de hovers y textos de `espacio` que se están moviendo ahora mismo."""
    ahora = time.monotonic()
    a = {k[1] for k, e in _NIV.items() if k[0] == espacio and ahora - e[2] < e[3]}
    a |= {k[1] for k, e in _ROD.items() if k[0] == espacio and e[0] != e[1] and ahora - e[2] < RODAR_DUR}
    return a


def foco(x, y, w, h, r):
    """Rectángulo (x, y, w, h, r) donde dibujar el anillo de foco ahora: se desliza desde el control anterior."""
    dest = (x, y, w, h, r)
    if quieto():
        return dest
    ahora = time.monotonic()
    f = _FOCO
    nuevo = not f or f["esp"] != ESPACIO[0] or ahora - f["ult"] > 0.25      # no se veía: aparece ahí, sin viajar
    if nuevo:
        f.update(r=dest, d=dest, t0=ahora - 1.0, esp=ESPACIO[0])
    elif f["r"] != dest:
        f["d"], f["r"], f["t0"] = _foco_actual(ahora), dest, ahora
    f["ult"] = ahora
    return _foco_actual(ahora)


def _foco_actual(ahora):
    f = _FOCO
    u = (ahora - f["t0"]) / FOCO_DUR
    if u >= 1:
        return f["r"]
    _seguir(f["t0"] + FOCO_DUR)
    e = _ease(u)
    return tuple(a + (b - a) * e for a, b in zip(f["d"], f["r"]))
