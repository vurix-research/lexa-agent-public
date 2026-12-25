"""Voces de xAI para Lexa: Iris en español de Argentina y Eve en inglés. Se prende con VOZ_TTS=xai en ~/.config/voz/config.txt.
La clave sale de ~/.config/xai.env (XAI_API_KEY). El texto que se lee viaja a xAI."""
import http.client
import json
import os
import time
from urllib.parse import urlsplit

CONFIG = os.path.expanduser("~/.config/voz/config.txt")
CLAVE = os.path.expanduser("~/.config/xai.env")
URL = "https://api.x.ai/v1/tts"


def _valor(ruta, nombre):
    try:
        with open(ruta, encoding="utf-8") as f:
            for linea in f:
                k, _, v = linea.strip().removeprefix("export ").partition("=")
                if k.strip() == nombre:
                    return v.strip().strip("\"'")
    except OSError:
        pass
    return ""


def _clave_llavero():
    """XAI_API_KEY cifrada en el llavero (Lexa la pasa ahí al abrirse); '' si no hay llavero."""
    try:
        import voz_secreto
        return voz_secreto.leer("XAI_API_KEY") or ""
    except Exception:
        return ""


def activa():
    return (os.environ.get("VOZ_TTS") or _valor(CONFIG, "VOZ_TTS")) == "xai"


TOPE = "Llegaste al tope del mes: uso la voz de tu compu."
motivo = ""       # por qué no se pudo, para el cartel ("" = el de siempre)
_clave = None
_con = None


def clave():
    global _clave
    if _clave is None:
        _clave = _clave_llavero() or _valor(CLAVE, "XAI_API_KEY") or os.environ.get("XAI_API_KEY", "")
    return _clave


def _conectar():
    """La conexión queda abierta entre frases: sin repetir el saludo TLS, cada una suena unos 0,1 s antes."""
    global _con
    if _con is None:
        _con = http.client.HTTPSConnection(urlsplit(URL).netloc, timeout=20)
    if _con.sock is None:
        _con.connect()
    return _con


def cerrar():
    global _con
    if _con is not None:
        _con.close()
    _con = None


def calentar():
    """Deja lista la clave y la conexión antes de que llegue la primera frase."""
    try:
        if clave():
            _conectar()
    except OSError:
        cerrar()


def _pedir(cuerpo, cab):
    for intento in (1, 2):
        try:
            c = _conectar()
            c.request("POST", urlsplit(URL).path, cuerpo, cab)
            return c.getresponse()
        except (OSError, http.client.HTTPException):    # el servidor cerró la que estaba abierta
            cerrar()
            if intento == 2:
                raise


def anotar_uso(letras, servicio="xai", modelo="tts"):
    """xAI y ElevenLabs cobran por letra leída y no lo informan: se anota para «Uso y gasto». Nunca frena la voz."""
    try:
        base = os.environ.get("LEXA_BOT_DATA") or os.path.join(
            os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "lexa-bot")
        os.makedirs(base, mode=0o700, exist_ok=True)
        fila = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "servicio": servicio, "modelo": modelo, "letras": letras}
        with open(os.open(os.path.join(base, "servicios.jsonl"), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600), "a",
                  encoding="utf-8") as f:
            f.write(json.dumps(fila) + "\n")
    except OSError:
        pass


def cabe(texto, servicio="xai"):
    """¿Cabe en el tope del mes (IA + oído + voz) leer este texto? Sin poder medir, no: se habla con la voz local."""
    try:
        import sys
        import voz_repo
        carpeta = voz_repo.dir_servicio("lexa_bot/gasto.py")
        if carpeta is None:
            return False
        if str(carpeta) not in sys.path:
            sys.path.insert(0, str(carpeta))
        from lexa_bot import gasto  # type: ignore
        return gasto.cabe_llamada(gasto.usd_voz(servicio, len(texto)))
    except Exception:
        return False


def flujo(texto, rate, velocidad=1.0, idioma="en", pedir=None):
    """Pedazos de PCM s16 mono a `rate`, apenas llegan. None si no se pudo (sin clave, sin crédito, sin red).
    idioma: "es" o "en"; se fija siempre, porque con "auto" el español sale con acento inglés.
    VOZ_XAI_VOZ_ES y VOZ_XAI_VOZ (inglés) en config.txt cambian la voz; VOZ_XAI_IDIOMA_ES, el código de idioma del español."""
    global motivo
    motivo = ""
    if not texto.strip() or not clave():
        return None
    if not cabe(texto):         # antes de cada pedido pago: si no entra en el tope, la frase sale con la voz local
        motivo = TOPE
        return None
    voz = _valor(CONFIG, "VOZ_XAI_VOZ_ES") or "iris" if idioma == "es" else _valor(CONFIG, "VOZ_XAI_VOZ") or "eve"
    # "es-AR" hace que xAI lea lo corto con fonética inglesa ("Dale, te escucho" -> "Del", "Ya está" -> "Yeah"): medido el
    # 2026-12-17 con 44 frases x 2, 29 de 88 mal contra 10 con "es-MX" (casi todas diferencias de escritura del que escucha).
    lengua = _valor(CONFIG, "VOZ_XAI_IDIOMA_ES") or "es-MX" if idioma == "es" else "en"
    cuerpo = {"text": texto, "voice_id": voz, "language": lengua, "speed": velocidad,
              "optimize_streaming_latency": 1, "output_format": {"codec": "pcm", "sample_rate": rate}}
    try:
        r = (pedir or _pedir)(json.dumps(cuerpo).encode("utf-8"), {"Authorization": f"Bearer {clave()}", "Content-Type": "application/json"})
        if r.status >= 400:
            r.read()
            return None
        if pedir is None:           # en las pruebas no hay pedido de verdad
            anotar_uso(len(texto))
        primero = r.read1(16384)
    except (OSError, ValueError, http.client.HTTPException):
        cerrar()
        return None
    if not primero:
        return None

    def pedazos():
        yield primero
        try:
            while parte := r.read1(16384):
                yield parte
        except (OSError, http.client.HTTPException):     # se cortó a la mitad: suena lo que llegó
            cerrar()
    return pedazos()
