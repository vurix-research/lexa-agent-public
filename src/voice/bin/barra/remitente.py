"""Quién manda un mail, en imagen: el logo de la marca (ícono del dominio, guardado en ~/.cache/lexa/logos/<dominio>.png;
si la marca solo da un JPEG se convierte a PNG al bajarlo) o, si no hay, un círculo con las iniciales. Lo usan la pestaña Correo y la columna Correo de Hoy. Sin GTK.

Contrato (no cambiar las firmas: lo usan dos pantallas):
- dominio(mail)   -> "dillards.com" | ""        (de mail["email"]; casillas personales y mails sin email: "")
- ruta_logo(mail) -> ruta del PNG ya guardado | None     (nunca toca la red)
- pedir(mails, al_llegar=None)   encola la descarga de los logos que falten y vuelve enseguida (nunca frena el dibujo)
- pintar(cr, x, y, lado, mail)   dibuja el logo o las iniciales en el cuadrado (x, y, lado)

Un mail es un dict con "de" (nombre) y, si la fuente lo trae, "email"."""
import io
import os
import re
import struct
import threading
import time
import urllib.request
from urllib.parse import quote, urlsplit

import cairo

from . import caratula, colores as C, widgets as W

PERSONALES = {"gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "live.com", "msn.com", "yahoo.com", "icloud.com",
              "me.com", "mac.com", "aol.com", "proton.me", "protonmail.com", "pm.me", "gmx.com", "zoho.com"}
_SEGUNDO = {"com", "co", "org", "net", "gob", "gov", "edu", "ac"}      # dillards.com.ar, bbc.co.uk: tres etiquetas
_EMAIL = re.compile(r"[^@\s<>]+@([a-z0-9-]+(?:\.[a-z0-9-]+)+)")
_DOMINIO = re.compile(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+")

URL_LOGO = "https://www.google.com/s2/favicons?domain=%s&sz=128"
MAX_BYTES, LADO_MIN, LADO_MAX = 200 * 1024, 16, 1024      # 16: hay marcas (universidades) que solo publican el ícono chico
CHICO, EN_PLACA = .6, .58       # un ícono menor que el 60 % del cuadrado va centrado en la placa, sin estirarlo a todo el lado
REINTENTO = 7 * 86400
_HOSTS = ("google.com", "gstatic.com")
_CANDADO = threading.Lock()
_PENDIENTES = set()
_AVISAR = []


def dir_logos():
    return os.environ.get("LEXA_BARRA_LOGOS") or os.path.expanduser("~/.cache/lexa/logos")


def dominio(mail):
    """Dominio de la marca que escribe: 'hello@style.dillards.com' → 'dillards.com'. '' sin email o si es una casilla
    personal (Gmail, Outlook…): ahí van las iniciales."""
    m = _EMAIL.fullmatch(str((mail or {}).get("email") or "").strip().lower())
    if not m:
        return ""
    p = m.group(1).split(".")
    n = 3 if len(p) >= 3 and len(p[-1]) == 2 and p[-2] in _SEGUNDO else 2
    d = ".".join(p[-n:])
    return "" if d in PERSONALES or not _DOMINIO.fullmatch(d) else d


def ruta_de(dom):
    return os.path.join(dir_logos(), dom + ".png")


def ruta_logo(mail):
    d = dominio(mail)
    if not d:
        return None
    r = ruta_de(d)
    try:
        return r if os.path.getsize(r) > 0 else None
    except OSError:
        return None


def _host_permitido(url):
    p = urlsplit(url)
    h = p.hostname or ""
    return p.scheme == "https" and any(h == x or h.endswith("." + x) for x in _HOSTS)


class _SoloGoogle(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _host_permitido(newurl):
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _bajar(url):
    """Los bytes de `url` (hasta MAX_BYTES + 1). Sin cookies; redirecciones solo dentro de Google."""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.build_opener(_SoloGoogle).open(req, timeout=5) as r:
        return r.read(MAX_BYTES + 1)


_descargar = _bajar          # las pruebas ponen acá una descarga simulada


def _png_valido(b):
    if not b or len(b) > MAX_BYTES or b[:8] != b"\x89PNG\r\n\x1a\n" or b[12:16] != b"IHDR" or len(b) < 24:
        return False
    w, h = struct.unpack(">II", b[16:24])        # el tamaño se mira antes de decodificar
    if not (LADO_MIN <= min(w, h) and max(w, h) <= LADO_MAX):
        return False
    try:
        cairo.ImageSurface.create_from_png(io.BytesIO(b))
    except Exception:  # noqa: BLE001  (PNG roto: cairo lanza Error, MemoryError u OSError según el daño)
        return False
    return True


def _lado_jpeg(b):
    """(ancho, alto) de un JPEG leyendo solo sus marcas, sin decodificarlo; None si no se entiende."""
    i, n = 2, len(b)
    while i + 9 <= n:
        if b[i] != 0xFF:
            return None
        m = b[i + 1]
        if m == 0xFF:                               # relleno entre marcas
            i += 1
        elif m == 0x01 or 0xD0 <= m <= 0xD9:        # marcas sin longitud
            i += 2
        elif 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
            alto, ancho = struct.unpack(">HH", b[i + 5:i + 9])
            return ancho, alto
        else:
            i += 2 + struct.unpack(">H", b[i + 2:i + 4])[0]
    return None


def _a_png(b):
    """Los bytes listos para guardar: el PNG tal cual o, si llegó un JPEG (hay marcas que solo dan eso), convertido con
    GdkPixbuf. None si no es una imagen válida. El tamaño del JPEG se mira en su cabecera, antes de decodificar."""
    if not b or len(b) > MAX_BYTES:
        return None
    if b[:3] == b"\xff\xd8\xff":
        lados = _lado_jpeg(b)
        if not lados or not (LADO_MIN <= min(lados) and max(lados) <= LADO_MAX):
            return None
        try:
            import gi
            gi.require_version("GdkPixbuf", "2.0")
            from gi.repository import GdkPixbuf
            cargador = GdkPixbuf.PixbufLoader.new_with_type("jpeg")
            try:
                cargador.write(b)
            finally:
                cargador.close()
            hecho, png = cargador.get_pixbuf().save_to_bufferv("png", [], [])
            b = bytes(png) if hecho else None
        except Exception:  # noqa: BLE001  (sin GdkPixbuf o JPEG roto: quedan las iniciales)
            return None
    return b if _png_valido(b) else None


def _escribir(ruta, datos):
    tmp = "%s.%d.tmp" % (ruta, threading.get_ident())
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(datos)
    os.replace(tmp, ruta)


def _fallo_reciente(dom):
    try:
        return time.time() - os.path.getmtime(os.path.join(dir_logos(), dom + ".no")) < REINTENTO
    except OSError:
        return False


def _traer(dominios):
    hubo = False
    for d in dominios:
        try:
            try:
                b = _descargar(URL_LOGO % quote(d, safe=""))
            except Exception:  # noqa: BLE001  (sin red, 404, redirección ajena: se anota como fallido)
                b = None
            os.makedirs(dir_logos(), mode=0o700, exist_ok=True)
            png = _a_png(b)
            if png:
                _escribir(ruta_de(d), png)
                hubo = True
            else:
                _escribir(os.path.join(dir_logos(), d + ".no"), b"")
        except OSError:
            pass
        finally:
            with _CANDADO:
                _PENDIENTES.discard(d)
    with _CANDADO:
        avisar = list(_AVISAR) if hubo else []
        if not _PENDIENTES:
            _AVISAR.clear()
    for f in avisar:
        try:
            f()
        except Exception:  # noqa: BLE001
            pass


def pedir(mails, al_llegar=None):
    """Encola la descarga de los logos que falten de `mails` y vuelve enseguida. `al_llegar()` se llama (desde otro hilo)
    cuando llegó alguno, para redibujar. Sin red o sin logo no pasa nada: quedan las iniciales.
    Solo sale de la máquina el dominio de la marca."""
    doms = {dominio(m) for m in mails or [] if isinstance(m, dict)} - {""}
    faltan = [d for d in sorted(doms) if ruta_logo({"email": "x@" + d}) is None and not _fallo_reciente(d)]
    with _CANDADO:
        nuevos = [d for d in faltan if d not in _PENDIENTES]
        _PENDIENTES.update(nuevos)
        if al_llegar and faltan:          # aunque otro ya lo esté bajando, quien pregunta también quiere enterarse
            _AVISAR.append(al_llegar)
    if nuevos:
        threading.Thread(target=_traer, args=(nuevos,), daemon=True, name="logos").start()
    return None


_NATIVO = {}         # ruta -> lado menor del PNG guardado


def _nativo(ruta):
    if ruta not in _NATIVO:
        try:
            with open(ruta, "rb") as f:
                cab = f.read(24)
            _NATIVO[ruta] = min(struct.unpack(">II", cab[16:24])) if cab[:8] == b"\x89PNG\r\n\x1a\n" else 0
        except (OSError, struct.error):
            return 0
    return _NATIVO[ruta]


def pintar(cr, x, y, lado, mail, alfa=1.0):
    """El remitente en el cuadrado (x, y, lado): su logo sobre una placa clara de esquinas redondas (como el ícono de
    una app), o un círculo con sus iniciales. Un ícono chico (16 o 32 px) va centrado en la placa, no estirado."""
    ruta = ruta_logo(mail)
    t = int(lado)
    if ruta and 0 < _nativo(ruta) < lado * CHICO:
        t = int(round(lado * EN_PLACA))
    img = caratula.cargar(ruta, t * caratula.ESC) if ruta else None
    if img is None:
        W.avatar(cr, x, y, lado, str((mail or {}).get("de") or "?"))
        return False
    r = lado * .28
    cr.save()
    cr.new_path()
    caratula._camino(cr, x, y, lado, lado, r)
    cr.clip()
    cr.set_source_rgba(*C.con_alfa(C.TEXTO_C, .96 * alfa))
    cr.paint()
    caratula.estampar(cr, img, x + round((lado - t) / 2), y + round((lado - t) / 2), t, alfa)
    cr.restore()
    return True
