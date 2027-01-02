"""Respaldo del dictado: si Groq se queda sin cupo prueba su otro modelo, y si no hay caso transcribe en la compu.

Lo carga sitecustomize.py dentro de hyprwhspr, sin tocar /usr/lib/hyprwhspr. Orden: Whisper en la placa de video si está
instalado y el audio dura hasta PLACA_HASTA (más rápido, no gasta cupo y el audio no sale), el modelo de config.json, el otro
whisper de Groq (cada uno tiene su cupo: 100 pedidos por día) y Parakeet local, en un proceso aparte que queda cargado
un rato (OCIO) para no pagar la carga en cada frase, y después libera la memoria.
El dictado le deja a la burbuja los últimos RESERVA pedidos del otro modelo.
La burbuja (voz_oir.py) usa estas mismas funciones; qué modelo está sin cupo se anota en CUPO para que lo sepan todos.
Quién oye se elige en Ajustes › Conexiones › Oído (VOZ_OIDO en ~/.config/voz/config.txt): groq (de fábrica), openai, eleven
o compu. hyprwhspr siempre pide a Groq; acá se desvía al elegido, así el cambio vale en el acto y sin reiniciar nada.
Con «compu» el audio no sale nunca.
Apagar: VOZ_RESPALDO_DICTADO=0 en el servicio.
"""
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time

PAREJA = {"whisper-large-v3-turbo": "whisper-large-v3", "whisper-large-v3": "whisper-large-v3-turbo"}
ESPERA = 60.0        # si Groq no dice cuánto falta
VAD_DESDE = 30       # audios más largos se cortan por silencios
PLACA_HASTA = 25     # segundos: hasta acá la placa le gana a Groq; más largo tarda más (medido: 82 s de audio, 6,8 s)
CUPO = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache/voz/run"), "voz", "groq-cupo.json")
VENV = os.path.expanduser("~/.local/share/hyprwhspr/venv/bin/python")   # el que tiene onnx_asr

DURACION = os.path.join(os.path.dirname(CUPO), "dictado-duracion.json")   # cuánto duró el último audio dictado
SOCKET = os.path.join(os.path.dirname(CUPO), "parakeet.sock")
OCIO = 1200          # segundos sin pedidos para cerrarse (ocupa ~1,2 GB)
HILOS = 6            # con todos los núcleos tarda el doble
RESERVA = 40         # pedidos del otro modelo que el dictado no toca: son de la burbuja
DIA = 86400


def _log(msg):
    print(f"[Lexa] dictado: {msg}", flush=True)


def segundos_de_espera(resp):
    """Cuánto falta para que vuelva el cupo: cabecera retry-after o "try again in 14m24s"."""
    try:
        return float(resp.headers.get("retry-after"))
    except (TypeError, ValueError, AttributeError):
        pass
    m = re.search(r"try again in (?:(\d+)h)?(?:(\d+)m(?!s))?(?:([\d.]+)s)?", getattr(resp, "text", "") or "")
    total = sum(float(x or 0) * k for x, k in zip(m.groups(), (3600, 60, 1))) if m else 0
    return total or ESPERA


def _cupo():
    try:
        with open(CUPO, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def agotado(modelo):
    """¿Groq ya dijo que este modelo está sin cupo y todavía no volvió?"""
    try:
        return time.time() < float(_cupo().get(modelo, 0))
    except (TypeError, ValueError):
        return False


def _guardar_cupo(**cambios):
    try:
        os.makedirs(os.path.dirname(CUPO), mode=0o700, exist_ok=True)
        tmp = f"{CUPO}.{os.getpid()}.{threading.get_ident()}"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({**_cupo(), **cambios}, f)
        os.replace(tmp, CUPO)
    except OSError as e:
        _log(f"no pude anotar el cupo: {type(e).__name__}")


def agotar(modelo, segundos):
    """Anota hasta cuándo no vale la pena preguntarle a este modelo."""
    _guardar_cupo(**{modelo: time.time() + segundos, f"quedan:{modelo}": [0, time.time()]})
    _log(f"{modelo} sin cupo por {segundos / 60:.0f} min")
    if all(map(agotado, PAREJA)):
        precalentar()


SERVICIOS = os.path.join(os.environ.get("LEXA_BOT_DATA") or os.path.join(
    os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "lexa-bot"), "servicios.jsonl")


def cabe_groq(modelo, segundos):
    """¿Cabe en el tope del mes (IA + Groq + xAI) este pedido a Groq? Sin poder medir, no: queda la compu."""
    try:
        import sys
        raices = [os.environ.get("LEXA_AGENT_ROOT"), os.environ.get("VOZ_REPO")]
        try:
            raices.append(open(os.path.expanduser("~/.config/voz/repo"), encoding="utf-8").read().strip())
        except OSError:
            pass
        raices += [os.path.expanduser("~/lexa-agent")]
        for r in raices:
            if not r:
                continue
            for sub in ("service", "servicio"):
                cand = os.path.join(os.path.expanduser(r), sub)
                if os.path.isfile(os.path.join(cand, "lexa_bot", "gasto.py")):
                    if cand not in sys.path:
                        sys.path.insert(0, cand)
                    from lexa_bot import gasto  # type: ignore
                    return gasto.cabe_llamada(gasto.usd_groq(segundos or 0.0, modelo))
        return False
    except Exception:
        return False


def anotar_uso(modelo, segundos=None, servicio="groq"):
    """Un pedido atendido, para «Uso y gasto». Sin duración, a Groq se le cuenta el mínimo que cobra (10 s)."""
    try:
        os.makedirs(os.path.dirname(SERVICIOS), mode=0o700, exist_ok=True)
        fila = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "servicio": servicio, "modelo": modelo}
        if segundos:
            fila["segundos"] = round(float(segundos), 1)
        with open(os.open(SERVICIOS, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600), "a", encoding="utf-8") as f:
            f.write(json.dumps(fila) + "\n")
    except (OSError, ValueError, TypeError) as e:
        _log(f"no pude anotar el uso: {type(e).__name__}")


def anotar_quedan(modelo, cabeceras, segundos=None):
    """Groq atendió un pedido: lo suma al gasto y anota cuántos le quedan hoy a este modelo."""
    anotar_uso(modelo, segundos)
    try:
        _guardar_cupo(**{f"quedan:{modelo}": [int(cabeceras.get("x-ratelimit-remaining-requests")), time.time()]})
    except (TypeError, ValueError, AttributeError):
        pass


def quedan(modelo):
    """Pedidos que le quedan hoy, o None si no se sabe. El cupo se va llenando de a poco (100 por día = 1 cada 14 min)."""
    try:
        n, t = _cupo()[f"quedan:{modelo}"]
        return min(100, int(n + (time.time() - t) * 100 / DIA))
    except (KeyError, TypeError, ValueError):
        return None


def alcanza(modelo, minimo):
    """¿Quedan al menos `minimo` pedidos? Si no se sabe, sí."""
    n = quedan(modelo)
    return not agotado(modelo) and (n is None or n >= minimo)


CONFIG = os.path.expanduser("~/.config/voz/config.txt")
CRED = os.path.expanduser("~/.local/share/hyprwhspr/credentials")
# Los otros servicios de Oído. cred: nombre de su clave en CRED (el mismo que usa hyprwhspr).
NUBES = {
    "openai": {"cred": "openai", "url": "https://api.openai.com/v1/audio/transcriptions", "modelo": "gpt-transcribe"},
    "eleven": {"cred": "elevenlabs", "url": "https://api.elevenlabs.io/v1/speech-to-text", "modelo": "scribe_v2"},
}
OIDOS = ("groq", *NUBES, "compu")


def _opcion(nombre):
    """Una opción del entorno o, si no está, de config.txt; "" si nadie la puso."""
    v = os.environ.get(nombre) or ""
    if not v:
        try:
            with open(CONFIG, encoding="utf-8") as f:
                for linea in f:
                    k, igual, resto = linea.partition("=")
                    if igual and k.strip() == nombre:
                        v = resto.strip().strip("\"'")
        except OSError:
            pass
    return v


def oido():
    """Quién pasa la voz a texto. Sin elegir (o con algo raro escrito), Groq con la compu de respaldo, como siempre."""
    v = _opcion("VOZ_OIDO")
    return v if v in OIDOS else "groq"


def cabe_nube(motor, segundos):
    """¿Cabe este pedido en el tope del mes? Sin poder medir, no: queda la compu."""
    try:
        cabe_groq("whisper-large-v3-turbo", segundos)       # deja lexa_bot a mano
        from lexa_bot import gasto  # type: ignore
        return gasto.cabe_llamada(gasto.usd_oido(motor, segundos or 0.0))
    except Exception:
        return False


def nube(motor, audio, idioma="", pista="", nombre="audio.wav", mime="audio/wav", timeout=15):
    """Transcribe con el servicio elegido. Devuelve el texto; OSError si no se pudo (el que llama sigue en la compu)."""
    import urllib.request
    import uuid
    s = NUBES[motor]
    try:
        seg = duracion(bytes(audio))
    except Exception:
        seg = None
    if not cabe_nube(motor, seg):
        raise OSError("tope del mes")
    with open(CRED, encoding="utf-8") as f:
        clave = str((json.load(f) or {}).get(s["cred"]) or "").strip()
    if not clave:
        raise OSError("falta la clave")
    if motor == "eleven":
        campos = {"model_id": s["modelo"], "tag_audio_events": "false", "language_code": idioma}
        cab = {"xi-api-key": clave}
    else:
        campos = {"model": s["modelo"], "response_format": "json", "languages[]": idioma, "prompt": pista}
        cab = {"Authorization": f"Bearer {clave}"}
    lim = uuid.uuid4().hex
    cuerpo = b"".join(f'--{lim}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
                      for k, v in campos.items() if v)
    cuerpo += (f'--{lim}\r\nContent-Disposition: form-data; name="file"; filename="{nombre}"\r\n'
               f"Content-Type: {mime}\r\n\r\n").encode() + bytes(audio) + f"\r\n--{lim}--\r\n".encode()
    req = urllib.request.Request(s["url"], data=cuerpo, method="POST", headers={
        **cab, "Content-Type": f"multipart/form-data; boundary={lim}", "User-Agent": "lexa-agent"})
    with _abrir(req, timeout) as r:
        try:
            texto = json.loads(r.read())["text"]
        except (ValueError, KeyError, TypeError) as e:
            raise OSError(f"respuesta rara: {type(e).__name__}") from e
    anotar_uso(s["modelo"], seg, servicio=f"oido_{motor}")
    return " ".join(str(texto or "").split())


def _abrir(req, timeout):
    import urllib.request
    return urllib.request.urlopen(req, timeout=timeout)


def en_la_placa(audio, idioma=""):
    """Whisper con la placa de video (voz_whisper_local), solo en español, que es como quedó puesto, y hasta PLACA_HASTA
    segundos. "" si no se oyó nada; None si no está, el audio es largo o no contestó."""
    if idioma == "es" and bytes(audio[:4]) == b"RIFF":
        try:
            for d in (os.path.expanduser("~/.local/bin"),
                      os.path.join(os.path.dirname(os.path.realpath(__file__)), "../../../voice/bin")):
                if os.path.isfile(os.path.join(d, "voz_whisper_local.py")) and d not in sys.path:
                    sys.path.append(d)
            import voz_whisper_local
            seg = duracion(bytes(audio)) or 0
            if voz_whisper_local.disponible() and 0 < seg <= PLACA_HASTA:
                with tempfile.NamedTemporaryFile(suffix=".wav", dir=os.path.dirname(SOCKET)) as f:   # solo en memoria
                    f.write(audio)
                    f.flush()
                    return voz_whisper_local.leer(f.name)
        except Exception as e:
            _log(f"whisper en la compu falló: {type(e).__name__}")
    return None


def en_la_compu(audio, idioma=""):
    """Lo mejor que haya instalado: Whisper con la placa de video o, si no se pudo, Parakeet (corta los largos por
    silencios). None si no se pudo."""
    texto = en_la_placa(audio, idioma)
    return local(audio) if texto is None else texto


def _conectar():
    c = None
    try:
        c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        c.settimeout(120)
        c.connect(SOCKET)
        return c
    except OSError:
        if c:
            c.close()
        return None


def precalentar():
    """Deja Parakeet cargado, sin esperar. No hace nada si ya está."""
    if os.environ.get("VOZ_SIN_PARAKEET") == "1":
        return
    c = _conectar()
    if c:
        c.close()
        return
    entorno = {**os.environ, "HF_HUB_OFFLINE": "1", "ORT_DISABLE_TELEMETRY": "1"}
    entorno.pop("PYTHONPATH", None)
    try:
        subprocess.Popen([VENV if os.path.exists(VENV) else sys.executable, os.path.realpath(__file__), "--servidor"],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True, env=entorno)
    except OSError as e:
        _log(f"no pude cargar la transcripción local: {type(e).__name__}")


def local(wav):
    """Transcribe en la compu, sin internet. "" si no se oye nada, None si no se pudo."""
    c = _conectar()
    if c is None:
        precalentar()
        limite = time.monotonic() + 15
        while c is None and time.monotonic() < limite:
            time.sleep(0.05)
            c = _conectar()
    if c is None:
        _log("la transcripción local no arrancó")
        return None
    try:
        with c:
            c.sendall(wav)
            c.shutdown(socket.SHUT_WR)
            datos = b""
            while parte := c.recv(65536):
                datos += parte
        r = json.loads(datos)
    except (OSError, ValueError) as e:
        _log(f"la transcripción local falló: {type(e).__name__}")
        return None
    if "error" in r:
        _log(f"la transcripción local falló: {r['error']}")
        return None
    return " ".join(r["texto"].split())


def servidor():
    """Parakeet cargado, atendiendo por SOCKET (solo este usuario). Se cierra solo tras OCIO segundos sin pedidos."""
    import fcntl
    os.makedirs(os.path.dirname(SOCKET), mode=0o700, exist_ok=True)
    candado = open(SOCKET + ".lock", "w")
    try:
        fcntl.flock(candado, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return 0         # ya hay otro cargándose
    import wave
    import onnx_asr
    import onnxruntime
    op = onnxruntime.SessionOptions()
    op.intra_op_num_threads = HILOS
    op.add_session_config_entry("session.intra_op.allow_spinning", "0")
    m = onnx_asr.load_model("nemo-parakeet-tdt-0.6b-v3", quantization="int8", providers=["CPUExecutionProvider"], sess_options=op)
    con_cortes = None

    def leer(datos):
        nonlocal con_cortes
        with tempfile.NamedTemporaryFile(suffix=".audio", dir=os.path.dirname(SOCKET)) as f, \
                tempfile.NamedTemporaryFile(suffix=".wav", dir=os.path.dirname(SOCKET)) as g:      # solo en memoria
            f.write(datos)
            f.flush()
            ruta = f.name
            if datos[:4] != b"RIFF":         # el dictado manda mp3
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f.name, "-ar", "16000", "-ac", "1", "-f", "wav", g.name],
                               check=True, stdin=subprocess.DEVNULL)
                ruta = g.name
            with wave.open(ruta) as w:
                largo = w.getnframes() / w.getframerate()
            if largo <= VAD_DESDE:
                return m.recognize(ruta)
            if con_cortes is None:
                con_cortes = m.with_vad(onnx_asr.load_vad("silero", providers=["CPUExecutionProvider"]))
            return " ".join(x.text.strip() for x in con_cortes.recognize(ruta))

    try:
        os.unlink(SOCKET)
    except FileNotFoundError:
        pass
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    viejo = os.umask(0o177)
    s.bind(SOCKET)
    os.umask(viejo)
    s.listen(8)
    s.settimeout(OCIO)
    try:
        while True:
            c, _ = s.accept()
            with c:
                try:
                    c.settimeout(10)
                    datos = b""
                    while parte := c.recv(1 << 20):
                        datos += parte
                    if not datos:       # solo miraba si estaba
                        continue
                    try:
                        r = {"texto": leer(datos)}
                    except Exception as e:
                        r = {"error": f"{type(e).__name__}: {e}"[:200]}
                    c.sendall(json.dumps(r).encode())
                except OSError:
                    pass
    except TimeoutError:
        return 0
    finally:
        os.unlink(SOCKET)


def duracion(audio):
    """Segundos de un audio WAV o MP3, sin transcribirlo ni guardarlo. None si no se puede leer."""
    if audio[:4] == b"RIFF":
        import io
        import wave
        with wave.open(io.BytesIO(audio)) as w:
            return w.getnframes() / w.getframerate()
    i, total = 0, 0.0
    if audio[:3] == b"ID3":
        i = 10 + (audio[6] << 21 | audio[7] << 14 | audio[8] << 7 | audio[9])
    while i + 4 <= len(audio):
        a, b, c = audio[i], audio[i + 1], audio[i + 2]
        version, capa, tasa, hz = (b >> 3) & 3, (b >> 1) & 3, c >> 4, (c >> 2) & 3
        if a != 0xFF or b < 0xE0 or version == 1 or capa != 1 or tasa in (0, 15) or hz == 3:
            i += 1
            continue
        v1 = version == 3
        kbps = ((0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320) if v1 else
                (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160))[tasa]
        frec = (44100, 48000, 32000)[hz] // {3: 1, 2: 2, 0: 4}[version]
        muestras = 1152 if v1 else 576
        total += muestras / frec
        i += muestras // 8 * kbps * 1000 // frec + ((c >> 1) & 1)
    return total or None


def anotar_duracion(audio):
    """Deja cuánto duró este dictado para las estadísticas (voz_dictado.tomar_duracion). Nunca frena el dictado."""
    try:
        seg = duracion(bytes(audio))
        if not seg:
            return
        os.makedirs(os.path.dirname(DURACION), mode=0o700, exist_ok=True)
        tmp = f"{DURACION}.{os.getpid()}"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"segundos": round(seg, 1), "ts": time.time()}, f)
        os.replace(tmp, DURACION)
    except Exception as e:
        _log(f"no pude medir la duración: {type(e).__name__}")


class Respuesta:
    """Lo que hyprwhspr espera de requests, con el texto transcripto en la compu."""
    status_code = 200
    headers = {}

    def __init__(self, texto):
        self.text = texto

    def json(self):
        return {"text": self.text}

    def close(self):
        pass


class Cliente:
    """requests, con respaldo en los pedidos de transcripción a Groq. Todo lo demás pasa igual."""

    def __init__(self, real, en_la_compu=local, placa=en_la_placa):
        self._real = real
        self._local = en_la_compu
        self._placa = placa

    def __getattr__(self, nombre):
        return getattr(self._real, nombre)

    def post(self, url, files=None, data=None, **kw):
        modelo = (data or {}).get("model")
        if not str(url).startswith("https://api.groq.com/") or modelo not in PAREJA or not files:
            return self._real.post(url, files=files, data=data, **kw)
        try:
            anotar_duracion(files["file"][1])
            seg = duracion(bytes(files["file"][1]))
        except Exception:
            seg = None
        motor = oido()
        if motor != "groq":
            idioma = str(data.get("language") or "")
            texto = None
            if motor in NUBES:
                nombre, audio, mime = (*files["file"], "audio/wav")[:3]
                try:
                    texto = nube(motor, audio, idioma, str(data.get("prompt") or ""), nombre, mime)
                except Exception as e:
                    _log(f"{motor} no anduvo ({getattr(e, 'code', '') or type(e).__name__}): transcribo en la compu")
            else:
                anotar_uso("compu", seg, servicio="compu")      # gratis: solo para no contarlo como de Groq
            if texto is None:
                texto = en_la_compu(files["file"][1], idioma) if self._local is local else self._local(files["file"][1])
            return Respuesta(texto or "")
        if _opcion("DICTADO_PLACA") != "0":
            t0 = time.monotonic()
            texto = self._placa(files["file"][1], str(data.get("language") or ""))
            if texto:       # vacío o None: que lo intente Groq, para no perder un dictado
                anotar_uso("compu", seg, servicio="compu")      # gratis: solo para no contarlo como de Groq
                _log(f"en la placa: {seg or 0:.0f} s de audio en {time.monotonic() - t0:.2f} s")
                return Respuesta(texto)
        resp = error = None
        if "headers" in kw and "Authorization" not in (kw["headers"] or {}):      # llavero cerrado: sin clave no hay Groq
            _log("sin la clave de Groq: transcribo en la compu")
            return Respuesta(self._local(files["file"][1]) or "")
        if not cabe_groq(modelo, seg):      # tope del mes: no sale ningún pedido a Groq; queda la compu
            _log("tope del mes: transcribo en la compu")
            texto = self._local(files["file"][1])
            return Respuesta(texto or "")
        for m in (modelo, PAREJA[modelo]):
            if agotado(m) or (m != modelo and not (alcanza(m, RESERVA) and cabe_groq(m, seg))):    # el otro puede ser más caro
                continue
            try:
                resp = self._real.post(url, files=files, data={**data, "model": m}, **kw)
            except (self._real.exceptions.ConnectionError, self._real.exceptions.Timeout) as e:
                error = e
                _log(f"Groq no contesta ({type(e).__name__})")
                break      # sin internet el otro modelo tampoco anda
            if resp.status_code == 429:
                agotar(m, segundos_de_espera(resp))
            elif resp.status_code < 500:
                if resp.status_code < 400:
                    anotar_quedan(m, resp.headers, seg)
                return resp    # salió, o es un error que cambiar de modelo no arregla
            else:
                _log(f"{m} falló ({resp.status_code})")
        _log("transcribo en la compu")
        texto = self._local(files["file"][1])
        if texto:
            return Respuesta(texto)
        if error is not None:
            raise error
        return resp if resp is not None else self._real.post(url, files=files, data=data, **kw)


def ajustar(mod):
    if os.environ.get("VOZ_RESPALDO_DICTADO") == "0":
        return
    clase = mod.RestApiBackend
    original = clase._requests_client

    def _requests_client(self, *a, **k):
        return Cliente(original(self, *a, **k))

    clase._requests_client = _requests_client
    _log("respaldo listo")


if __name__ == "__main__" and sys.argv[1:] == ["--servidor"]:
    sys.exit(servidor())
