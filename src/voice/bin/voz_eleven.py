"""Voz de ElevenLabs para Lexa (Flash v2.5). Se prende con VOZ_TTS=eleven en ~/.config/voz/config.txt.
La clave (ELEVENLABS_API_KEY) sale del llavero o de ~/.config/xai.env. El texto que se lee viaja a ElevenLabs.
La voz es una de la cuenta de la persona: no va fija acá porque ElevenLabs da de baja las suyas (las «default» se van el
2026-12-31). VOZ_ELEVEN_VOZ_ES y VOZ_ELEVEN_VOZ (inglés) en config.txt eligen otra por su id."""
import hashlib
import http.client
import json
import os
import time

import voz_xai
from voz_xai import CLAVE, CONFIG, _valor

HOST = "api.elevenlabs.io"
MODELO = "eleven_flash_v2_5"
VOCES_VALE = 7 * 86400        # segundos que sirve la lista de voces guardada
SIN_VOCES = "Tu cuenta de ElevenLabs no tiene voces: agregá una en su página. Uso la voz de tu compu."

motivo = ""                   # por qué no se pudo, para el cartel ("" = el de siempre)
_clave = None
_con = None


def activa():
    return (os.environ.get("VOZ_TTS") or _valor(CONFIG, "VOZ_TTS")) == "eleven"


def clave():
    global _clave
    if _clave is None:
        try:
            import voz_secreto
            _clave = voz_secreto.leer("ELEVENLABS_API_KEY") or ""
        except Exception:
            _clave = ""
        _clave = _clave or _valor(CLAVE, "ELEVENLABS_API_KEY") or os.environ.get("ELEVENLABS_API_KEY", "")
    return _clave


def cerrar():
    global _con
    if _con is not None:
        _con.close()
    _con = None


def _pedir(metodo, ruta, cuerpo=None):
    """Una conexión abierta entre frases, como en voz_xai: si el servidor la cerró, se rehace una vez."""
    global _con
    cab = {"xi-api-key": clave()}
    if cuerpo is not None:
        cab["Content-Type"] = "application/json"
    for intento in (1, 2):
        try:
            if _con is None:
                _con = http.client.HTTPSConnection(HOST, timeout=20)
            _con.request(metodo, ruta, cuerpo, cab)
            return _con.getresponse()
        except (OSError, http.client.HTTPException):
            cerrar()
            if intento == 2:
                raise


def _cache():
    return os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "voz", "eleven-voces.json")


def _huella():
    """De qué cuenta es la lista guardada, sin guardar la clave."""
    return hashlib.sha256(clave().encode()).hexdigest()[:12]


def elegir(voces, idioma):
    """El id de la mejor voz de la cuenta para ese idioma: que lo hable, que no sea de las que se dan de baja y femenina."""
    def puntos(v):
        et = v.get("labels") or {}
        habla = et.get("language") == idioma or any(x.get("language") == idioma for x in v.get("verified_languages") or [])
        return habla, v.get("category") != "premade", et.get("gender") == "female"
    voces = [v for v in voces if isinstance(v, dict) and v.get("voice_id")]
    return max(voces, key=puntos)["voice_id"] if voces else ""


def voz(idioma, pedir=_pedir, de_nuevo=False):
    """Id de la voz: la fijada en config.txt o una de la cuenta (se pregunta una vez por semana; no gasta)."""
    fija = _valor(CONFIG, "VOZ_ELEVEN_VOZ_ES" if idioma == "es" else "VOZ_ELEVEN_VOZ")
    if fija:
        return fija
    if not de_nuevo:
        try:
            with open(_cache(), encoding="utf-8") as f:
                d = json.load(f)
            if d["cuenta"] == _huella() and 0 <= time.time() - d["ts"] < VOCES_VALE and d[idioma]:
                return d[idioma]
        except (OSError, ValueError, KeyError, TypeError):
            pass
    r = pedir("GET", "/v2/voices?page_size=100")
    datos = r.read()
    if r.status >= 400:
        return ""
    voces = json.loads(datos).get("voices") or []
    d = {"cuenta": _huella(), "ts": time.time(), "es": elegir(voces, "es"), "en": elegir(voces, "en")}
    if d[idioma]:
        try:
            os.makedirs(os.path.dirname(_cache()), exist_ok=True)
            with open(_cache(), "w", encoding="utf-8") as f:
                json.dump(d, f)
        except OSError:
            pass
    else:
        global motivo
        motivo = SIN_VOCES
    return d[idioma]


def calentar():
    """Deja listas la clave, la voz y la conexión antes de que llegue la primera frase."""
    global _con
    try:
        if clave() and voz("es") and _con is None:
            _con = http.client.HTTPSConnection(HOST, timeout=20)
            _con.connect()
    except (OSError, ValueError, http.client.HTTPException):
        cerrar()


def flujo(texto, rate, velocidad=1.0, idioma="en", pedir=None):
    """Pedazos de PCM s16 mono a `rate`, apenas llegan. None si no se pudo (sin clave, sin crédito, sin voces, sin red).
    Misma interfaz que voz_xai.flujo; en las pruebas, pedir(metodo, ruta, cuerpo) reemplaza a la red."""
    global motivo
    motivo = ""
    if not texto.strip() or not clave():
        return None
    if not voz_xai.cabe(texto, "eleven"):       # antes de cada pedido pago: si no entra en el tope, sale con la voz local
        motivo = voz_xai.TOPE
        return None
    red = pedir or _pedir
    cuerpo = json.dumps({"text": texto, "model_id": MODELO, "language_code": idioma,
                         "voice_settings": {"speed": min(1.2, max(0.7, velocidad))}}).encode("utf-8")   # su rango
    try:
        for intento in (1, 2):
            v = voz(idioma, red, de_nuevo=intento == 2)
            if not v:
                return None
            r = red("POST", f"/v1/text-to-speech/{v}/stream?output_format=pcm_{rate}", cuerpo)
            if r.status < 400:
                break
            r.read()
            if r.status not in (400, 404) or intento == 2:      # 400/404: esa voz ya no está; se busca otra, una vez
                return None
        if pedir is None:           # en las pruebas no hay pedido de verdad
            voz_xai.anotar_uso(len(texto), "eleven", MODELO)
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
