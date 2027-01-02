"""Brillo del fondo de pantalla: el transparente claro lo necesita para elegir letras negras o blancas."""
import os
import tomllib

# Por debajo de este brillo medio (0 a 255) las letras negras no se leen sobre un vidrio claro y fino.
BRILLO_OSCURO = 100
# Zona del fondo que ya molesta: clara bajo letras blancas, oscura bajo letras negras.
CLARO_MOLESTA = 110
OSCURO_MOLESTA = 150
_CACHE = {}


def ruta_noctalia():
    base = os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
    return os.path.join(base, "noctalia", "settings.toml")


def ruta_fondo():
    """Imagen de fondo actual (Noctalia o hyprpaper), o None si no se sabe."""
    forzada = os.environ.get("FLOW_LEXA_FONDO")
    if forzada:
        return forzada
    try:
        with open(ruta_noctalia(), "rb") as f:
            w = tomllib.load(f).get("wallpaper") or {}
        for d in (*(w.get("monitors") or {}).values(), w.get("last") or {}, w.get("default") or {}):
            if d.get("path"):
                return os.path.expanduser(d["path"])
    except (OSError, ValueError, AttributeError):
        pass
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    try:
        with open(os.path.join(base, "hypr", "hyprpaper.conf"), encoding="utf-8") as f:
            for linea in f:
                clave, _, valor = linea.partition("=")
                if clave.strip() == "wallpaper" and "," in valor:
                    return os.path.expanduser(valor.split(",", 1)[1].strip())
    except (OSError, ValueError):
        pass
    return None


def _medir(ruta):
    """(brillo medio, zonas más oscuras, zonas más claras), de 0 a 255, o None si no se puede leer."""
    try:
        clave = (ruta, os.stat(ruta).st_mtime_ns)
        if clave not in _CACHE:
            from gi.repository import GdkPixbuf
            p = GdkPixbuf.Pixbuf.new_from_file_at_scale(ruta, 48, 48, True)
            datos, n, salto = p.get_pixels(), p.get_n_channels(), p.get_rowstride()
            luces = []
            for y in range(p.get_height()):
                for x in range(p.get_width()):
                    i = y * salto + x * n
                    luces.append(0.2126 * datos[i] + 0.7152 * datos[i + 1] + 0.0722 * datos[i + 2])
            luces.sort()
            n = len(luces)
            _CACHE.clear()
            _CACHE[clave] = (sum(luces) / n, luces[n // 20], luces[-1 - n // 20])
        return _CACHE[clave]
    except Exception:
        return None


def brillo(ruta):
    """Brillo medio de la imagen, de 0 a 255, o None si no se puede leer."""
    m = _medir(ruta)
    return m and m[0]


def pide_firme(letras_blancas):
    """True si alguna zona del fondo se come las letras: ahí el vidrio tiene que tapar más."""
    ruta = ruta_fondo()
    m = _medir(ruta) if ruta else None
    if m is None:
        return False        # sin dato, el claro ya usa su propio vidrio denso
    return m[2] > CLARO_MOLESTA if letras_blancas else m[1] < OSCURO_MOLESTA


def es_oscuro():
    """True u False según el fondo actual; None si no se sabe."""
    ruta = ruta_fondo()
    b = brillo(ruta) if ruta else None
    return None if b is None else b < BRILLO_OSCURO
