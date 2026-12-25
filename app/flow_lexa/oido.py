"""Oído: quién pasa la voz a texto. Se elige en Ajustes › Conexiones y lo respetan el dictado y la voz.

La elección es VOZ_OIDO en ~/.config/voz/config.txt; la lee dictation/config/pill/respaldo_dictado.py en cada pedido, así
que el cambio vale en el acto. Las claves van al archivo de claves de hyprwhspr, con el nombre que usa cada servicio."""
import json
import os
import struct
import urllib.request
import uuid
from pathlib import Path

from flow_lexa import claves, io_atomico
from flow_lexa.paths import exigir_escritura_ok, hyprwhspr_credentials, voz_config

# valor de VOZ_OIDO: (nombre a mostrar, nombre de su clave en credentials)
MOTORES = {"groq": ("Groq", "groq"), "openai": ("OpenAI", "openai"), "eleven": ("ElevenLabs", "elevenlabs"), "compu": ("", "")}


def elegido(config_path=None):
    """El motor de VOZ_OIDO; 'groq' si nunca se eligió (igual que respaldo_dictado.oido)."""
    v = claves._valor_env(config_path or voz_config(), "VOZ_OIDO")
    return v if v in MOTORES else "groq"


def _guardada(motor):
    """La clave cargada para el Oído, o ''."""
    cred = claves._leer_json(hyprwhspr_credentials())
    return str(cred.get(MOTORES[motor][1]) or "").strip() if isinstance(cred, dict) else ""


def clave(motor):
    """La clave de ese servicio que Lexa ya tiene, aunque se haya cargado para el Cerebro o la Voz. '' si no hay."""
    if motor == "groq":
        return claves.leer_groq()
    if motor not in MOTORES or motor == "compu":
        return ""
    if _guardada(motor):
        return _guardada(motor)
    if motor == "openai":
        ia = claves.leer_ia()
        return ia["key"] if ia["proveedor"] == "openai" else ""
    return claves._valor_env(claves.xai_env_path(), "ELEVENLABS_API_KEY")


def local_estado():
    """'ok', 'sin_modelo' (falta bajarlo) o 'sin_venv' (falta instalar el dictado)."""
    base = Path(os.environ.get("VOZ_WHISPER_DIR") or os.path.expanduser("~/.local/share/voz-lexa/whisper"))
    if (base / "whisper-server").is_file() and (base / "modelo.bin").is_file():
        return "ok"
    from flow_lexa import transcribir
    return transcribir.modelo_local_estado()


def conectado():
    """El motor en uso si de verdad puede oír; '' si falta algo."""
    m = elegido()
    if m == "groq":
        return "groq" if claves.tiene_groq() else ""
    if m == "compu":
        return "compu" if local_estado() == "ok" else ""
    return m if len(_guardada(m)) >= 8 else ""


def _credencial(nombre, valor):
    """Escribe (o saca, con '') una clave de credentials sin tocar las demás."""
    path = Path(hyprwhspr_credentials())
    if not valor and not path.is_file():
        return
    exigir_escritura_ok(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with io_atomico.bloqueo(path):
        data = claves._leer_json(path)
        if not isinstance(data, dict):
            data = {}
        if valor:
            data[nombre] = valor
        else:
            data.pop(nombre, None)
        io_atomico.escribir_unico(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n", 0o600)


def usar(motor, valor=""):
    """Elige quién oye. Con valor, además guarda su clave."""
    if motor not in MOTORES:
        raise ValueError(motor)
    if valor and motor == "groq":
        claves.guardar_groq(valor)
    elif valor:
        _credencial(MOTORES[motor][1], valor)
    claves._poner_config("VOZ_OIDO", motor)


def quitar():
    """Desconecta el que está en uso (y su clave de Oído). Si quedaba Groq conectado, vuelve a ese."""
    m = elegido()
    if m == "groq":
        claves.quitar_groq()
    elif m != "compu":
        _credencial(MOTORES[m][1], "")
    claves._poner_config("VOZ_OIDO", "")


def probar(motor, valor):
    """claves.OK, INVALIDA, SIN_SALDO… BLOQUEA: usar en hilo."""
    if motor == "groq":
        return claves.probar_groq(valor)
    if motor == "openai":
        return claves.probar_ia("openai", valor)
    return _probar_eleven(valor)


def _probar_eleven(valor):
    """Medio segundo de silencio: es la única forma de saber si esa clave tiene permiso para pasar voz a texto."""
    valor = str(valor or "").strip()
    if len(valor) < 8:
        return claves.INVALIDA
    n = 16000
    wav = (b"RIFF" + struct.pack("<I", 36 + n) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, 16000, 32000, 2, 16)
           + b"data" + struct.pack("<I", n) + bytes(n))
    lim = uuid.uuid4().hex
    cuerpo = (f'--{lim}\r\nContent-Disposition: form-data; name="model_id"\r\n\r\nscribe_v2\r\n'
              f'--{lim}\r\nContent-Disposition: form-data; name="file"; filename="a.wav"\r\nContent-Type: audio/wav\r\n\r\n'
              ).encode() + wav + f"\r\n--{lim}--\r\n".encode()
    req = urllib.request.Request("https://api.elevenlabs.io/v1/speech-to-text", data=cuerpo, method="POST", headers={
        "xi-api-key": valor, "Content-Type": f"multipart/form-data; boundary={lim}", "User-Agent": "flow-lexa"})
    try:
        with claves._urlopen(req, timeout=claves.TIMEOUT_PROBAR_S) as r:
            r.read(256)
        return claves.OK
    except Exception as err:
        if getattr(err, "code", 0) in (400, 422):      # la clave pasó; lo que no le gustó fue el silencio
            return claves.OK
        return claves._clasificar_http_error(err)


def modelos_ollama(timeout=2.0):
    """Los modelos que hay en Ollama, o None si no está abierto. BLOQUEA: usar en hilo."""
    try:
        with claves._urlopen(urllib.request.Request(claves.URL_DEFECTO_LOCAL + "/models"), timeout=timeout) as r:
            datos = json.loads(r.read())
        return [str(m["id"]) for m in datos.get("data") or [] if isinstance(m, dict) and m.get("id")]
    except Exception:
        return None
