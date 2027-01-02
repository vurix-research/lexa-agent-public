"""Huella de voz: con la burbuja abierta, Lexa obedece solo a quien la entrenó y no a la tele, un video u otra persona.

voz-huella graba unas frases tuyas y guarda el promedio de sus huellas (256 números; no se puede volver a oír tu voz).
voz-escucha compara cada frase que empieza con "Lexa" antes de mandarla a transcribir: si no sos vos, el audio no sale
de la compu. Todo corre acá, sin IA de internet y sin gastar tokens.

Sin huella guardada, sin el modelo o si algo falla, Lexa escucha a todos como siempre: nunca se queda sorda.
No es una cerradura: una grabación tuya pasa. Lo peligroso sigue pidiendo confirmación.

Modelo: WeSpeaker ResNet34-LM (VoxCeleb, CC BY 4.0) con onnxruntime.
"""
import hashlib
import os
from functools import lru_cache

DIR = os.environ.get("VOZ_HUELLA_DIR") or os.path.expanduser("~/.local/share/lexa-escucha/huella")
MODELO = os.path.join(DIR, "wespeaker-resnet34-LM.onnx")
DUENO = os.path.join(DIR, "dueno.npy")
APAGADA = os.path.join(DIR, "apagada")
URL = "https://huggingface.co/Wespeaker/wespeaker-voxceleb-resnet34-LM/resolve/main/voxceleb_resnet34_LM.onnx"
SHA256 = "7bb2f06e9df17cdf1ef14ee8a15ab08ed28e8d0ef5054ee135741560df2ec068"
RATE = 16000
UMBRAL = 0.30  # medido con 5 voces sintéticas: la misma da 0,70 o más; otra, 0,28 o menos
POR_POCO = 0.08
MIN_VOZ = 0.8  # con menos segundos de voz ("Lexa" solo) no se puede juzgar


def modelo_ok():
    try:
        with open(MODELO, "rb") as f:
            return hashlib.file_digest(f, "sha256").hexdigest() == SHA256
    except OSError:
        return False


def bajar_modelo():
    """Baja el modelo (26 MB) y lo guarda solo si la firma coincide."""
    import urllib.request
    if modelo_ok():
        return True
    os.makedirs(DIR, mode=0o700, exist_ok=True)
    tmp = MODELO + ".parte"
    try:
        with urllib.request.urlopen(URL, timeout=60) as r, open(tmp, "wb") as f:
            while trozo := r.read(1 << 16):
                f.write(trozo)
        os.replace(tmp, MODELO)
    except OSError:
        return False
    if modelo_ok():
        return True
    os.remove(MODELO)
    return False


@lru_cache(maxsize=1)
def _filtros():
    """80 filtros mel triangulares sobre 256 bandas (20 Hz a 8 kHz), como los de Kaldi."""
    import numpy as np

    def mel(f):
        return 1127.0 * np.log(1.0 + np.asarray(f, dtype=np.float64) / 700.0)

    bordes = np.linspace(mel(20.0), mel(RATE / 2), 82)
    bandas = mel(np.arange(256) * RATE / 512)
    izq, centro, der = (bordes[i:i + 80, None] for i in range(3))
    return np.clip(np.minimum((bandas - izq) / (centro - izq), (der - bandas) / (der - centro)), 0.0, None)


def rasgos(pcm):
    """Audio s16 mono a 16 kHz -> (cuadros, 80) log-mel sin la media, lo que espera el modelo."""
    import numpy as np
    x = np.frombuffer(pcm[:len(pcm) // 2 * 2], dtype="<i2").astype(np.float64)
    cuantos = 1 + (len(x) - 400) // 160
    if cuantos < 10:
        raise ValueError("audio muy corto")
    c = np.lib.stride_tricks.sliding_window_view(x, 400)[::160][:cuantos]
    c = c - c.mean(axis=1, keepdims=True)
    c = np.concatenate([c[:, :1] * 0.03, c[:, 1:] - 0.97 * c[:, :-1]], axis=1)
    ventana = (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(400) / 399)) ** 0.85
    potencia = np.abs(np.fft.rfft(c * ventana, 512)[:, :256]) ** 2
    mel = np.log(np.maximum(potencia @ _filtros().T, 1.19e-7))
    return (mel - mel.mean(axis=0)).astype(np.float32)


@lru_cache(maxsize=1)
def _sesion():
    # onnxruntime intenta mandar telemetría a Microsoft: se apaga antes de cargarlo y otra vez ya cargado.
    os.environ["ORT_DISABLE_TELEMETRY"] = "1"
    import onnxruntime as ort
    ort.disable_telemetry_events()
    o = ort.SessionOptions()
    o.intra_op_num_threads = 2
    o.log_severity_level = 3
    return ort.InferenceSession(MODELO, o, providers=["CPUExecutionProvider"])


def huella(pcm):
    import numpy as np
    s = _sesion()
    v = s.run(None, {s.get_inputs()[0].name: rasgos(pcm)[None]})[0][0]
    return v / np.linalg.norm(v)


def segundos_de_voz(pcm):
    """Cuánto del audio es voz y no silencio: cuadros de 20 ms por encima del 15 % del más fuerte."""
    import numpy as np
    x = np.frombuffer(pcm[:len(pcm) // 640 * 640], dtype="<i2").astype(np.float64).reshape(-1, 320)
    if not len(x):
        return 0.0
    r = np.sqrt((x ** 2).mean(axis=1))
    return float((r > 0.15 * r.max()).sum() * 0.02) if r.max() > 0 else 0.0


def guardar(clips):
    """Guarda la huella del dueño: el promedio de varias frases. Solo la lee tu usuario."""
    import numpy as np
    m = np.mean([huella(c) for c in clips], axis=0)
    os.makedirs(DIR, mode=0o700, exist_ok=True)
    tmp = DUENO + ".tmp.npy"
    np.save(tmp, m / np.linalg.norm(m))
    os.chmod(tmp, 0o600)
    os.replace(tmp, DUENO)


def activa():
    return os.path.exists(DUENO) and os.path.exists(MODELO) and not os.path.exists(APAGADA)


def parecido(pcm):
    """De -1 a 1, cuánto se parece a la voz guardada. None si es muy corto para juzgar."""
    import numpy as np
    if segundos_de_voz(pcm) < MIN_VOZ:
        return None
    return float(huella(pcm) @ np.load(DUENO))


def umbral():
    try:
        return float(os.environ.get("VOZ_HUELLA_UMBRAL") or UMBRAL)
    except ValueError:
        return UMBRAL


def es_el_dueno(pcm, log=lambda m: None, por_poco=lambda: None):
    """False solo si la huella está activa y la voz claramente es de otro. Ante cualquier falla, True.
    por_poco(): no llegó al mínimo pero estuvo cerca; puede ser el dueño resfriado o lejos del micrófono."""
    if not activa():
        return True
    try:
        p = parecido(pcm)
    except Exception as e:
        log(f"huella falló ({type(e).__name__}): dejo pasar")
        return True
    log("huella: muy corto para juzgar" if p is None else f"huella: parecido {p:.2f} (mínimo {umbral():.2f})")
    if p is None or p >= umbral():
        return True
    if p >= umbral() - POR_POCO:
        por_poco()
    return False
