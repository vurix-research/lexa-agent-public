#!/usr/bin/env python3
"""Un turno de la charla: oye el micrófono por cuadros y transcribe directo con Groq (sin el daemon de hyprwhspr, así
nunca choca con Copilot). Imprime SILENCIO, COPILOT o VOZ y, en la línea siguiente, lo transcripto.
Uso: voz_oir.py GRACIA_SEG CORTE_SEG WAV_ORIGINAL [DEBUG_LOG]
Pruebas: VOZ_OIR_MIC=comando reemplaza al micrófono; VOZ_OIR_TRANSCRIBIR=comando (recibe el wav) reemplaza a Groq."""
import json
import math
import os
import re
import shlex
import signal
import subprocess
import sys
import tempfile
import threading
import time
import types
import http.client
import urllib.error
import urllib.parse
import urllib.request
import uuid
from array import array

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import voz_path  # noqa: F401,E402  (suma ~/.local/bin después de este bin/)
import voz_audio

PASTILLA = os.path.expanduser("~/.local/share/voz-lexa/pastilla")
sys.path += [os.path.join(os.path.dirname(os.path.realpath(__file__)), "../../dictation/config/pill"), PASTILLA]
try:
    import respaldo_dictado as respaldo     # el mismo del dictado: otro modelo de Groq y, si no, en la compu
    respaldo._log = lambda m: print(f"[oir] {m}", file=sys.stderr)      # stdout es la respuesta
except ImportError:
    respaldo = None

RATE = 16000
CUADRO = 960            # 30 ms
PRE = 17                # medio segundo antes de la voz
MIN_VOZ = 8             # 240 ms de voz: menos es un golpe o una tos
MAX_SEG = 45
ESTADO = os.environ.get("VOZ_RECORDING_STATUS") or os.path.expanduser("~/.config/hyprwhspr/recording_status")
CONFIG = os.path.expanduser("~/.config/hyprwhspr/config.json")
CRED = os.path.expanduser("~/.local/share/hyprwhspr/credentials")


def nivel(c):
    a = array("h", c[: len(c) // 2 * 2])
    return math.sqrt(sum(x * x for x in a) / len(a)) if a else 0.0


def dictando():
    try:
        with open(ESTADO, encoding="utf-8") as f:
            return f.read().strip() == "true"
    except OSError:
        return False


EN_VIVO = os.environ.get("VOZ_OIR_VIVO", "1") != "0" and not os.environ.get("VOZ_OIR_MIC")
PARCIAL_CADA = 2.0


def _publicar(**campos):
    """Estado en vivo para la barra (pildora.json). Nunca rompe la escucha."""
    if not EN_VIVO:
        return
    try:
        import voz_estado
        voz_estado.publicar(modo="charla", **campos)
    except Exception:
        pass


def _parcial_vivo(frase, t0):
    """Transcribe lo dicho hasta ahora en la compu y lo publica como parcial. Antes iba a Groq cada 2 s solo para mostrarlo:
    con unos 100 pedidos por día, una frase larga se comía varios. Si la compu no está cargada, no hay parcial."""
    try:
        a = array("h", b"".join(frase)[: len(b"".join(frase)) // 2 * 2])
        _fd, wav = tempfile.mkstemp(prefix="voz-parcial-", suffix=".wav", dir=os.environ.get("XDG_RUNTIME_DIR") or None)
        os.close(_fd)
        voz_audio.escribir(wav, voz_audio.normalizar_pico(a))
        try:
            texto = " ".join(rapida(wav).split())
        finally:
            try:
                os.unlink(wav)
            except OSError:
                pass
        if texto:
            _publicar(estado="escuchando", parcial=texto, palabras=len(texto.split()),
                      segundos=int(time.monotonic() - t0))
    except Exception:
        pass


def oir(gracia, corte):
    """(estado, audio): SILENCIO, COPILOT o VOZ con los bytes de la frase."""
    cmd = shlex.split(os.environ.get("VOZ_OIR_MIC") or
                      f"parec --format=s16le --rate={RATE} --channels=1 --latency-msec=30")
    mic = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    signal.signal(signal.SIGTERM, lambda *_: (mic.kill(), os._exit(0)))
    piso, pre, frase, recientes = None, [], [], []
    en_voz, quietos, voz_total, n = False, 0, 0, 0
    max_quietos = int(corte / 0.03)
    t_nivel, t_parcial, t_voz, hilo = 0.0, 0.0, 0.0, None
    _publicar(estado="escuchando", parcial=None, palabras=None, nivel_mic=0.0)
    try:
        while True:
            c = mic.stdout.read(CUADRO)
            if not c:
                return ("VOZ", b"".join(frase)) if voz_total >= MIN_VOZ else ("SILENCIO", b"")
            n += 1
            if n % 4 == 0 and dictando():
                return "COPILOT", b""
            v = nivel(c)
            ahora = time.monotonic()
            if ahora - t_nivel >= 0.1:
                t_nivel = ahora
                _publicar(estado="escuchando", nivel_mic=round(min(1.0, v / 3000.0), 3))
            piso = min(v, 150.0) if piso is None else piso
            voz = v > max(piso * 3, 150.0)
            if not en_voz:
                piso = piso * 0.98 + v * 0.02 if v > piso else v
                pre = (pre + [c])[-PRE:]
                recientes = (recientes + [voz])[-6:]
                if sum(recientes) >= 4:
                    en_voz, frase, voz_total, quietos = True, list(pre), sum(recientes), 0
                elif n * 0.03 >= gracia:
                    return "SILENCIO", b""
                continue
            frase.append(c)
            if not t_voz:
                t_voz = ahora
            if ahora - t_parcial >= PARCIAL_CADA and EN_VIVO and (hilo is None or not hilo.is_alive()):
                t_parcial = ahora
                import threading
                hilo = threading.Thread(target=_parcial_vivo, args=(list(frase), t_voz), daemon=True)
                hilo.start()
            quieto = v < max(piso * 2, 100.0)
            quietos = quietos + 1 if quieto else 0
            voz_total += voz
            if quietos >= max_quietos or len(frase) * 0.03 >= MAX_SEG:
                if voz_total >= MIN_VOZ:
                    return "VOZ", b"".join(frase[:-max(0, quietos - 10)] if quietos > 10 else frase)
                en_voz, pre, recientes = False, [], []   # fue un golpe: sigue esperando
    finally:
        mic.kill()


class SinServicio(OSError):
    """Groq sin cupo, caído o sin internet: vale la pena probar otra cosa."""


def _ocultar(t):
    try:
        import voz_seguridad
        return voz_seguridad.ocultar(t)
    except Exception:
        return t


PRINCIPAL = "whisper-large-v3-turbo"


def motor():
    """Quién oye, elegido en Ajustes › Conexiones › Oído: 'groq' (de fábrica), 'openai', 'eleven' o 'compu'."""
    try:
        return respaldo.oido()
    except AttributeError:          # sin respaldo, o uno instalado de antes
        return "groq"


def _otro_motor(modelo):
    """None con Groq. Con otro servicio hay una sola lectura (la del principal); con la compu, ninguna afuera."""
    m = motor()
    return None if m == "groq" else m != "compu" and modelo == PRINCIPAL


def con_cupo(modelo):
    otro = _otro_motor(modelo)
    if otro is not None:
        return otro
    return respaldo is None or not respaldo.agotado(modelo)


def alcanza(modelo, minimo):
    """¿Le quedan a este modelo al menos `minimo` pedidos hoy?"""
    otro = _otro_motor(modelo)
    if otro is not None:
        return otro
    return respaldo is None or respaldo.alcanza(modelo, minimo)


def en_la_compu_lista(siempre=False):
    """Sin cupo en ningún modelo, deja cargada la transcripción local antes de que haga falta. siempre: la charla la usa en
    cada frase (para el texto en vivo y para saber si terminaste de hablar), haya cupo o no."""
    if respaldo is not None and (siempre or all(map(respaldo.agotado, respaldo.PAREJA))):
        respaldo.precalentar()
    if siempre:
        try:
            import voz_whisper_local
            voz_whisper_local.calentar()
        except Exception:
            pass


def duracion(wav):
    """Segundos de audio de un wav de 16 kHz mono (lo que Groq cobra); None si no se puede saber."""
    try:
        return max(0.0, (os.path.getsize(wav) - 44) / (2 * RATE))
    except OSError:
        return None


def con_vocabulario(texto):
    """Arregla la palabra que suena igual a una del vocabulario de la persona ("Bersel" -> "Vercel"). Nunca rompe la escucha."""
    try:
        import voz_vocabulario
        return voz_vocabulario.corregir(texto)
    except Exception:
        return texto


PISTA_MAX = 880         # Groq acepta 896 caracteres de pista


def pista(base, contexto=""):
    """La pista para Whisper: la frase fija del dictado, el vocabulario de la persona que todavía no esté ahí y, al final
    (lo que Whisper más pesa), lo último de la charla."""
    base, contexto = " ".join((base or "").split()), " ".join((contexto or "").split())[-300:]
    libre = PISTA_MAX - len(base) - len(contexto) - 4
    extra = ""
    try:
        import voz_vocabulario
        ya = voz_vocabulario._plano(base)
        for t in voz_vocabulario.terminos():
            if voz_vocabulario._plano(t) in ya:
                continue
            if len(extra) + len(t) + 2 > libre:
                break
            extra += (", " if extra else "") + t
    except Exception:
        extra = ""
    return " ".join(p for p in (base, extra + "." if extra else "", contexto) if p)[-PISTA_MAX:]


def rapida(wav):
    """Transcripción local solo si ya está cargada (0,1 a 0,4 s, gratis); "" si no."""
    if respaldo is None or os.environ.get("VOZ_SIN_PARAKEET") == "1":
        return ""
    c = respaldo._conectar()
    if c is None:
        respaldo.precalentar()      # se cerró por estar 20 minutos sin uso: la próxima frase ya la encuentra
        return ""
    c.close()
    with open(wav, "rb") as f:
        texto = respaldo.local(f.read()) or ""
    return "" if solo_ruido(texto) else con_vocabulario(texto)


def solo_ruido(texto):
    """La transcripción local no deja fijar el idioma: un ruido corto sale como "Yeah." o "Mm-hmm."."""
    return bool(re.fullmatch(r"\W*(?:(?:yeah|yep|yes|uh|huh|mm|hmm|mhm|oh|so|okay|right|you|the|bye)\W*){1,3}", texto or "", re.I))


_INGLES = re.compile(r"\b(please|by|did|you|your|the|what|is|are|can|could|my|see|screen|this|that|it|it's|i|i'm|do|does|"
                     r"how|why|and|of|to|for|with|have|was|just|okay|hey|hi|hello|last|look|thanks|thank|we|they|there)\b", re.I)


def parece_ingles(texto):
    """La compu no deja fijar el idioma y una frase corta en español sale en inglés ("Please by mi pantasza.",
    "Did you last?"). Ese texto no sirve: mejor Groq, que sí oye en español."""
    return bool(_INGLES.search(texto or ""))


def cabe_groq(wav, modelo):
    """Antes de CADA pedido paga a Groq: ¿cabe en el tope del mes (IA + Groq + xAI)? Sin poder medir, no: queda la compu.
    Lo local (whisper, Parakeet) no se mide ni se corta."""
    try:
        import voz_repo
        servicio = voz_repo.dir_servicio("lexa_bot/gasto.py")
        if servicio is None:
            return False
        if str(servicio) not in sys.path:
            sys.path.insert(0, str(servicio))
        from lexa_bot import gasto  # type: ignore
        return gasto.cabe_llamada(gasto.usd_groq(duracion(wav) if wav else 0.0, modelo))
    except Exception:
        return False


def revisar(modelo, codigo, cabeceras, texto, segundos=None):
    """Con 429 anota hasta cuándo no hay cupo. Con 429 o 5xx tira SinServicio; cualquier otro error, OSError.
    segundos: lo que duró el audio, para el gasto (sin eso se cuentan 10 s, el mínimo que cobra Groq)."""
    if codigo < 400:
        if respaldo:
            try:
                respaldo.anotar_quedan(modelo, cabeceras, segundos)
            except TypeError:       # respaldo instalado de antes, sin la duración
                respaldo.anotar_quedan(modelo, cabeceras)
        return
    if codigo == 429 and respaldo:
        respaldo.agotar(modelo, respaldo.segundos_de_espera(types.SimpleNamespace(headers=cabeceras, text=texto)))
    raise (SinServicio if codigo == 429 or codigo >= 500 else OSError)(f"groq {codigo}")


def whisper_local(wav):
    """Whisper turbo en la compu con la placa de video (voz_whisper_local): escribe como Groq (16 palabras mal de cada 100
    en la medición, contra 27 de Parakeet), en 0,5 s, sin cupo y sin que el audio salga de acá.
    None si no está instalado, está apagado o no contestó: el que llama sigue con Groq.
    VOZ_OIR_PRINCIPAL=groq vuelve al orden de antes."""
    if (os.environ.get("VOZ_OIR_PRINCIPAL", "compu") != "compu" or os.environ.get("VOZ_SIN_PARAKEET") == "1"
            or os.environ.get("VOZ_OIR_MIC")):
        return None
    try:
        import voz_whisper_local
        texto = voz_whisper_local.leer(wav)
    except Exception:
        return None
    if texto is None:
        return None
    return "" if solo_ruido(texto) else con_vocabulario(texto)


def con_respaldo(wav, modelo, pedir):
    """Primero Whisper en la compu; si no está, pedir(modelo) con Groq; sin cupo, pedir(el otro); si tampoco, Parakeet.
    None si nada de esto sirvió. "" es que no se oyó nada.
    Con otro servicio elegido: ese y, si no anda, la compu. Con «Tu compu», nada sale."""
    m = motor()
    if m != "groq":
        return con_otro(wav, m)
    texto = whisper_local(wav)
    if texto is not None:
        return texto
    if respaldo is None or modelo not in respaldo.PAREJA:
        try:
            return pedir(modelo)
        except Exception as e:
            print(_ocultar(f"[oir] groq directo falló: {e}"), file=sys.stderr)
            return None
    for m in (modelo, respaldo.PAREJA[modelo]):
        if not con_cupo(m):
            continue
        try:
            return pedir(m)
        except SinServicio as e:
            print(_ocultar(f"[oir] {m}: {e}"), file=sys.stderr)
        except urllib.error.URLError as e:      # sin internet: el otro modelo tampoco anda
            print(_ocultar(f"[oir] groq no contesta: {e}"), file=sys.stderr)
            break
        except TimeoutError:
            print("[oir] groq no contesta a tiempo", file=sys.stderr)
            break
        except Exception as e:                  # sin clave, clave mala...: no es falta de cupo
            print(_ocultar(f"[oir] groq directo falló: {e}"), file=sys.stderr)
            return None
    with open(wav, "rb") as f:
        texto = respaldo.local(f.read())
    return "" if solo_ruido(texto) else texto


def con_otro(wav, m):
    """OpenAI o ElevenLabs con la compu de respaldo, o solo la compu. Nunca None: el camino que sigue llama a hyprwhspr,
    que podría mandar el audio a Groq."""
    if m != "compu":
        try:
            with open(CONFIG, encoding="utf-8") as f:
                cfg = json.load(f)
        except (OSError, ValueError):
            cfg = {}
        try:
            with open(wav, "rb") as f:
                texto = respaldo.nube(m, f.read(), cfg.get("language") or "es", pista(cfg.get("whisper_prompt_es")), timeout=8)
            return con_vocabulario(texto)
        except Exception as e:
            print(_ocultar(f"[oir] {m} falló: {e}"), file=sys.stderr)
    texto = whisper_local(wav)
    if texto is None:
        with open(wav, "rb") as f:
            texto = respaldo.local(f.read()) or ""
        texto = "" if solo_ruido(texto) else con_vocabulario(texto)
    return texto


def con_hyprwhspr(wav):
    """Último recurso, y el camino normal de quien no usa Groq."""
    r = subprocess.run(["hyprwhspr", "transcribe", wav], capture_output=True, text=True, env={**os.environ, "PYTHONPATH": PASTILLA})
    return "\n".join(l for l in (r.stdout + r.stderr).splitlines()
                     if "Configuration loaded" not in l and not l.startswith("[Lexa]")).strip()


def modelo_elegido(cfg=None):
    if cfg is None:
        try:
            with open(CONFIG, encoding="utf-8") as f:
                cfg = json.load(f)
        except (OSError, ValueError):
            cfg = {}
    return (cfg.get("rest_body") or {}).get("model") or "whisper-large-v3-turbo"


def clave_groq():
    """La clave de Groq de hyprwhspr. Si ahí solo está la marca «${GROQ_API_KEY}», la de verdad está cifrada en el llavero."""
    with open(CRED, encoding="utf-8") as f:
        clave = json.load(f)["groq"]
    if clave.startswith("${"):
        import voz_secreto
        clave = voz_secreto.leer("GROQ_API_KEY")
        if not clave:
            raise SinServicio("el llavero no dio la clave de Groq")      # con_respaldo cae a la compu
    return clave


def groq(wav, modelo=None):
    if motor() != "groq":
        raise SinServicio("el oído elegido no es Groq")
    key = clave_groq()
    with open(CONFIG, encoding="utf-8") as f:
        cfg = json.load(f)
    modelo = modelo or modelo_elegido(cfg)
    if not con_cupo(modelo):
        raise SinServicio(f"{modelo} sin cupo")
    if not cabe_groq(wav, modelo):
        raise SinServicio(f"{modelo}: se acabó el presupuesto del mes")   # con_respaldo cae a la compu
    campos = {"model": modelo, "response_format": "text",
              "language": cfg.get("language") or "es", "prompt": pista(cfg.get("whisper_prompt_es"))}
    limite = uuid.uuid4().hex
    cuerpo = b"".join(f'--{limite}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in campos.items())
    with open(wav, "rb") as f:
        cuerpo += (f'--{limite}\r\nContent-Disposition: form-data; name="file"; filename="a.wav"\r\n'
                   "Content-Type: audio/wav\r\n\r\n").encode() + f.read() + f"\r\n--{limite}--\r\n".encode()
    cab = {"Authorization": f"Bearer {key}", "Content-Type": f"multipart/form-data; boundary={limite}",
           "User-Agent": "lexa-agent"}
    codigo, cabeceras, datos = _post(cfg["rest_endpoint_url"], cuerpo, cab)
    texto = datos.decode("utf-8", "replace")
    revisar(modelo, codigo, cabeceras, texto, duracion(wav))
    return con_vocabulario(texto.strip())


# Conexiones HTTPS a Groq que quedan abiertas entre pedidos (la burbuja vive horas y lee cada frase): sin repetir el saludo
# TLS, cada lectura sale ~0,1-0,2 s antes. Una por hilo que la usa a la vez; si el servidor la cerró, se rehace y se reintenta.
_libres = []
_lock = threading.Lock()


def _post(url, cuerpo, cab, timeout=8):
    """(código, cabeceras, cuerpo) de un POST. Errores de red: urllib.error.URLError / TimeoutError como con urlopen."""
    u = urllib.parse.urlsplit(url)
    if u.scheme != "https":
        req = urllib.request.Request(url, data=cuerpo, method="POST", headers=cab)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.headers, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers, e.read()
    ruta = u.path + (f"?{u.query}" if u.query else "")
    for intento in (1, 2):
        with _lock:
            con = next((_libres.pop(i)[1] for i, (h, _c) in enumerate(_libres) if h == u.netloc), None)
        reusada = con is not None
        if con is None:
            con = http.client.HTTPSConnection(u.netloc, timeout=timeout)
        try:
            con.timeout = timeout
            if con.sock is not None:
                con.sock.settimeout(timeout)
            con.request("POST", ruta, cuerpo, cab)
            r = con.getresponse()
            datos = r.read()
        except (OSError, http.client.HTTPException) as e:
            con.close()
            if reusada and intento == 1:        # la que estaba abierta se cerró del otro lado: una nueva
                continue
            if isinstance(e, TimeoutError):
                raise
            raise urllib.error.URLError(e)
        if r.will_close:
            con.close()
        else:
            with _lock:
                _libres.append((u.netloc, con))
        return r.status, r.headers, datos


def transcribir(wav_boost):
    fijo = os.environ.get("VOZ_OIR_TRANSCRIBIR")
    if fijo:
        return subprocess.run([*shlex.split(fijo), wav_boost], capture_output=True, text=True).stdout.strip()
    texto = con_respaldo(wav_boost, modelo_elegido(), lambda m: groq(wav_boost, m))
    if texto is None:
        texto = con_hyprwhspr(wav_boost)
    try:
        import voz_dictado
        return voz_dictado.sin_alucinaciones(texto)
    except Exception:
        return texto


def main():
    gracia, corte, wav = float(sys.argv[1]), float(sys.argv[2]), sys.argv[3]
    log = sys.argv[4] if len(sys.argv) > 4 else os.devnull
    estado, audio = oir(gracia, corte)
    if estado != "VOZ":
        print(estado)
        return 0
    t0 = time.monotonic()
    a = array("h", audio[: len(audio) // 2 * 2])
    voz_audio.escribir(wav, a)
    boost = wav + ".boost.wav"
    b = voz_audio.normalizar_pico(a)
    voz_audio.escribir(boost, b[RATE - 3200:])   # 0,2 s de silencio adelante alcanzan
    texto = transcribir(boost)
    try:
        os.unlink(boost)
    except OSError:
        pass
    with open(log, "a", encoding="utf-8") as f:
        f.write(f"[tiempos] audio={len(a) / RATE:.1f}s groq={time.monotonic() - t0:.2f}s\n")
    print("VOZ")
    print(" ".join(texto.split()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
