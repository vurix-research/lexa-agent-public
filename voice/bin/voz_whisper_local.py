#!/usr/bin/env python3
"""Whisper large-v3-turbo en la compu, con la placa de video (whisper.cpp + Vulkan). Es el servidor que deja prendido
voz-whisper-local.service; lo instala voz-whisper-instalar. El audio no sale de la compu y no gasta cupo de nadie.
Medido el 2026-12-24 con 19 frases del usuario (Radeon 890M): 17 palabras mal de cada 100 contra 27 de Parakeet, 0,5 s.
Uso: voz_whisper_local.py archivo.wav   -> imprime el texto.
VOZ_SIN_WHISPER_LOCAL=1 lo apaga."""
import http.client
import json
import math
import os
import re
import subprocess
import sys
import threading
import time
import uuid

DIR = os.environ.get("VOZ_WHISPER_DIR") or os.path.expanduser("~/.local/share/voz-lexa/whisper")
SERVIDOR = os.path.join(DIR, "whisper-server")
MODELO = os.path.join(DIR, "modelo.bin")
PUERTO = int(os.environ.get("VOZ_WHISPER_PUERTO") or 18177)
UNIDAD = "voz-whisper-local.service"
# Whisper mira siempre 30 s de audio; con una frase corta alcanza con lo que dura más un margen, y tarda la tercera parte.
# Margen medido: 128 -> 26 mal de cada 100; 384 -> 20; 512 -> 19,6 (0,52 s); todo -> 20,4 (0,97 s).
MARGEN = int(os.environ.get("VOZ_WHISPER_MARGEN") or 512)       # VOZ_WHISPER_MARGEN=384: un poco más rápido, 1 palabra más mal de cada 100
ESPERA = 4.0
_ultimo_arranque = [-99.0]
_caliente = []


def disponible():
    return (os.environ.get("VOZ_SIN_WHISPER_LOCAL") != "1" and os.access(SERVIDOR, os.X_OK)
            and os.path.exists(MODELO))


def arrancar():
    """Pide el servidor a systemd sin esperar: esta frase la lee otro motor y la próxima ya lo encuentra."""
    if not disponible() or time.monotonic() - _ultimo_arranque[0] < 30:
        return
    _ultimo_arranque[0] = time.monotonic()
    try:
        subprocess.Popen(["systemctl", "--user", "start", "--no-block", UNIDAD],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass


def pista():
    """El vocabulario de la persona, como en la medición: sube los nombres bien escritos de 33 a 40 de 47."""
    try:
        import voz_vocabulario
        v = voz_vocabulario.apunte(650)
    except Exception:
        v = ""
    return "Órdenes y dictado en español rioplatense, con nombres y términos en inglés" + (f": {v}." if v else ".")


def _plano(t):
    return re.findall(r"\w+", (t or "").lower())


def se_repite(texto, segundos):
    """Whisper a veces queda repitiendo la misma frase hasta llenar el renglón: eso no lo dijo nadie."""
    p = _plano(texto)
    if len(p) > segundos * 6 + 12:          # nadie dice más de 6 palabras por segundo
        return True
    veces = {}
    for i in range(len(p) - 3):
        k = tuple(p[i:i + 4])
        veces[k] = veces.get(k, 0) + 1
    return any(n >= 3 for n in veces.values())


def es_la_pista(texto, pista_usada):
    """Con silencio, Whisper devuelve un pedazo de la pista."""
    t = " ".join(_plano(texto))
    return len(t) >= 12 and t in " ".join(_plano(pista_usada))


def _pedir(datos, segundos, pista_usada, espera):
    campos = {"language": "es", "response_format": "json", "temperature": "0.0", "temperature_inc": "0.0",
              "beam_size": "1", "best_of": "1",
              "audio_ctx": str(min(1500, int(math.ceil(segundos * 50)) + MARGEN))}
    if pista_usada:
        campos["prompt"] = pista_usada
    lim = uuid.uuid4().hex
    cuerpo = b"".join(f'--{lim}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
                      for k, v in campos.items())
    cuerpo += (f'--{lim}\r\nContent-Disposition: form-data; name="file"; filename="a.wav"\r\n'
               "Content-Type: audio/wav\r\n\r\n").encode() + datos + f"\r\n--{lim}--\r\n".encode()
    c = http.client.HTTPConnection("127.0.0.1", PUERTO, timeout=espera)
    try:
        c.request("POST", "/inference", cuerpo, {"Content-Type": f"multipart/form-data; boundary={lim}"})
        r = c.getresponse()
        if r.status != 200:
            raise OSError(f"whisper local {r.status}")
        return " ".join(str(json.loads(r.read()).get("text") or "").split())
    finally:
        c.close()


def leer(wav, espera=ESPERA):
    """El texto del wav (16 kHz mono); "" si no se oyó nada; None si no está instalado, no contestó a tiempo o salió
    algo que no es una frase (el que llama sigue con otro motor)."""
    if not disponible():
        return None
    try:
        with open(wav, "rb") as f:
            datos = f.read()
    except OSError:
        return None
    segundos = max(0.5, (len(datos) - 44) / 32000)
    p = pista()
    try:
        texto = _pedir(datos, segundos, p, espera)
        if se_repite(texto, segundos):
            texto = _pedir(datos, segundos, "", espera)       # sin pista casi nunca se engancha
            if se_repite(texto, segundos):
                return None
    except ConnectionRefusedError:
        arrancar()
        return None
    except (OSError, ValueError, http.client.HTTPException):
        return None
    return "" if es_la_pista(texto, p) else texto


def calentar():
    """La primera lectura después de prender tarda 1 s más (prepara la placa): se gasta acá, con medio segundo de
    silencio, y no en tu primera frase. Una vez por proceso y sin frenar a nadie."""
    if _caliente or not disponible():
        return
    _caliente.append(1)

    def f():
        silencio = (b"RIFF" + (36 + 16000).to_bytes(4, "little") + b"WAVEfmt " + (16).to_bytes(4, "little")
                    + (1).to_bytes(2, "little") + (1).to_bytes(2, "little") + (16000).to_bytes(4, "little")
                    + (32000).to_bytes(4, "little") + (2).to_bytes(2, "little") + (16).to_bytes(2, "little")
                    + b"data" + (16000).to_bytes(4, "little") + bytes(16000))
        try:
            _pedir(silencio, 0.5, "", 8)
        except ConnectionRefusedError:
            arrancar()
        except (OSError, ValueError, http.client.HTTPException):
            pass
    threading.Thread(target=f, daemon=True).start()


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
    t0 = time.monotonic()
    t = leer(sys.argv[1]) if len(sys.argv) > 1 else None
    if t is None:
        print("(whisper local no contestó: ¿está instalado y prendido? voz-whisper-instalar)", file=sys.stderr)
        sys.exit(1)
    print(t)
    print(f"{time.monotonic() - t0:.2f}s", file=sys.stderr)
