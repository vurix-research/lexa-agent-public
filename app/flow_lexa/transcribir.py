"""Transcribe cada pista en local (Parakeet / onnx-asr). Nunca manda audio a internet."""
import array
import json
import math
import os
import struct
import sys
import wave
from pathlib import Path

from flow_lexa.paths import es_test, hyprwhspr_venv_python, progreso_path
from flow_lexa.util import marca_tiempo
from flow_lexa import textos as tx

RATE = 16000
TROZO_S = 30
YO = "Yo"
OTRA = "Otra persona"
VENV_SITE = "lib/python3.14/site-packages"
_RIFF_ABIERTA = 0xFFFFFFFF


def _falso():
    return os.environ.get("FLOW_LEXA_FAKE_ASR") == "1" or es_test()


def _chunk_data(raw):
    """Offset del chunk 'data' o None."""
    if not raw or len(raw) < 12 or raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
        return None
    pos = 12
    n = len(raw)
    while pos + 8 <= n:
        cid = raw[pos:pos + 4]
        clen = struct.unpack_from("<I", raw, pos + 4)[0]
        if cid == b"data":
            return pos
        nxt = pos + 8 + clen
        if clen % 2:
            nxt += 1
        if nxt <= pos:
            break
        pos = nxt
    return None


def wav_incompleto(path):
    """True si RIFF/data no cierran (pw-record murió sin cabecera final)."""
    path = Path(path)
    try:
        size = path.stat().st_size
        with open(path, "rb") as f:
            raw = f.read(min(size, 4096))
    except OSError:
        return False
    if size < 44 or raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
        return size > 0
    riff = struct.unpack_from("<I", raw, 4)[0]
    if riff in (0, _RIFF_ABIERTA) or riff != size - 8:
        if abs(int(riff) - (size - 8)) > 8:
            return True
    off = _chunk_data(raw)
    if off is None:
        return True
    dlen = struct.unpack_from("<I", raw, off + 4)[0]
    esperado = size - (off + 8)
    if dlen in (0, _RIFF_ABIERTA) or abs(int(dlen) - esperado) > 8:
        return True
    return False


def reparar_cabecera_wav(path):
    """Reescribe tamaños RIFF/data según el archivo real. True si cambió algo."""
    path = Path(path)
    try:
        size = path.stat().st_size
        with open(path, "r+b") as f:
            raw = f.read(min(size, 8192))
            if size < 12 or raw[:4] != b"RIFF":
                return False
            if raw[8:12] != b"WAVE":
                return False
            off = _chunk_data(raw)
            if off is None:
                return False
            riff = size - 8
            data = max(0, size - (off + 8))
            f.seek(4)
            f.write(struct.pack("<I", riff))
            f.seek(off + 4)
            f.write(struct.pack("<I", data))
        return True
    except (OSError, struct.error):
        return False


def wav_solo_cabecera(path, segundos, rate=RATE):
    """WAV de `segundos` solo con cabecera (sin PCM). Para tests de 90 min sin GB."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    nframes = max(1, int(float(segundos) * rate))
    data_bytes = nframes * 2
    with open(path, "wb") as f:
        f.write(b"RIFF")
        f.write(struct.pack("<I", 36 + data_bytes))
        f.write(b"WAVE")
        f.write(b"fmt ")
        f.write(struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16))
        f.write(b"data")
        f.write(struct.pack("<I", data_bytes))
    return path


def duracion_wav(path):
    path = Path(path)
    try:
        with wave.open(str(path), "rb") as w:
            n, r = w.getnframes(), w.getframerate()
            if r:
                return n / r
    except (OSError, wave.Error):
        pass
    try:
        size = path.stat().st_size
    except OSError:
        return 0.0
    if size <= 44:
        return 0.0
    return (size - 44) / float(RATE * 2)


def escribir_progreso(fase, hecho_min, total_min, lid=None):
    """Archivo de progreso para la UI. No carga audio."""
    d = {
        "fase": fase or "",
        "hecho_min": int(hecho_min or 0),
        "total_min": int(total_min or 0),
        "lid": lid,
    }
    p = progreso_path()
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(d), encoding="utf-8")
    except OSError:
        pass
    return d


def leer_progreso():
    p = progreso_path()
    try:
        d = json.loads(p.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError, TypeError):
        return None
    if not isinstance(d, dict):
        return None
    return d


def borrar_progreso():
    try:
        progreso_path().unlink()
    except OSError:
        pass


def texto_progreso(d=None):
    d = d if d is not None else leer_progreso()
    if not d:
        return ""
    fase = d.get("fase") or ""
    hecho = int(d.get("hecho_min") or 0)
    total = int(d.get("total_min") or 0)
    if fase == "transcribiendo" and total:
        return tx.TRANSCRIBIENDO_N.format(hecho=hecho, total=total)
    if fase == "resumiendo":
        return tx.LEXA_RESUMIENDO
    if fase == "transcribiendo":
        return tx.TRANSCRIBIENDO
    if fase == "voces":
        return tx.VOCES_SEPARANDO
    return ""


def _iter_offsets(duracion, trozo=TROZO_S):
    try:
        duracion = float(duracion or 0)
        trozo = float(trozo or TROZO_S)
    except (TypeError, ValueError):
        return
    if duracion <= 0 or trozo <= 0:
        return
    t = 0.0
    while t < duracion - 1e-9:
        yield t
        t += trozo


def _escribir_wav(path, muestras, rate=RATE):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not isinstance(muestras, array.array):
        muestras = array.array("h", muestras)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(muestras.tobytes())
    return path


def _wav_silencio(path, segundos=1, rate=RATE):
    n = max(1, int(float(segundos) * rate))
    return _escribir_wav(path, array.array("h", [0]) * n, rate)


def _wav_tono(path, segundos=1, rate=RATE, hz=440, amp=8000):
    n = max(1, int(float(segundos) * rate))
    muestras = array.array("h")
    for i in range(n):
        muestras.append(int(amp * math.sin(2 * math.pi * hz * i / rate)))
    return _escribir_wav(path, muestras, rate)


def partir_wav(path, segundos=TROZO_S):
    """Genera (offset_s, path_trozo) sin cargar el WAV entero. Caller borra el trozo."""
    path = Path(path)
    with wave.open(str(path), "rb") as w:
        rate = w.getframerate() or RATE
        nch = w.getnchannels()
        sw = w.getsampwidth()
        por = max(1, int(float(segundos) * rate))
        i = 0
        while True:
            data = w.readframes(por)
            if not data:
                break
            trozo = path.with_name(f".{path.stem}-trozo{i}.wav")
            with wave.open(str(trozo), "wb") as o:
                o.setnchannels(nch)
                o.setsampwidth(sw)
                o.setframerate(rate)
                o.writeframes(data)
            yield i * float(segundos), trozo
            i += 1


def _etiqueta_quien(v):
    s = " ".join(str(v or "").split())
    if not s:
        return OTRA
    low = s.lower()
    if low in ("yo", "vos", "mic", "micrófono", "microfono"):
        return YO
    if low in ("otra", "otra persona", "monitor", "sistema"):
        return OTRA
    return s


def intercalar(segmentos):
    """Ordena por tiempo. Empate: Yo antes que Otra persona."""
    def clave(s):
        try:
            t = float(s.get("t") or 0)
        except (TypeError, ValueError):
            t = 0.0
        quien = 0 if s.get("quien") == YO else 1
        return (t, quien)
    out = []
    for s in sorted(segmentos or [], key=clave):
        texto = " ".join(str(s.get("texto") or "").split())
        if not texto:
            continue
        try:
            t = float(s.get("t") or 0)
        except (TypeError, ValueError):
            t = 0.0
        quien = _etiqueta_quien(s.get("quien"))
        d = {"t": t, "marca": marca_tiempo(t), "quien": quien, "texto": texto}
        # Campos finos opcionales (ver _intervenciones): pasan tal cual si vienen bien formados.
        try:
            if s.get("fin") is not None and float(s["fin"]) >= t:
                d["fin"] = float(s["fin"])
        except (TypeError, ValueError):
            pass
        if isinstance(s.get("palabras"), list) and s["palabras"]:
            d["palabras"] = s["palabras"]
        out.append(d)
    return out


def como_texto(segmentos):
    lineas = []
    for s in intercalar(segmentos):
        lineas.append(f"{s['marca']} {s['quien']}: {s['texto']}")
    return "\n".join(lineas)


MODELO_REPO = "istupakov/parakeet-tdt-0.6b-v3-onnx"
MODELO_ID = "nemo-parakeet-tdt-0.6b-v3"
MODELO_MB = 670
_MODELO_ARCHIVOS = ("encoder-model.int8.onnx", "decoder_joint-model.int8.onnx", "vocab.txt")


class ModeloLocalFaltante(RuntimeError):
    """No hay venv con onnx_asr o falta el modelo en caché (la grabación no se pierde)."""


def _hub_cache():
    """Carpeta hub de Hugging Face, respetando HF_HUB_CACHE / HF_HOME / XDG_CACHE_HOME / $HOME."""
    e = os.environ
    if e.get("HF_HUB_CACHE"):
        return Path(e["HF_HUB_CACHE"])
    if e.get("HF_HOME"):
        return Path(e["HF_HOME"]) / "hub"
    base = Path(e["XDG_CACHE_HOME"]) if e.get("XDG_CACHE_HOME") else Path.home() / ".cache"
    return base / "huggingface" / "hub"


def _venv_site():
    """site-packages del venv de hyprwhspr; el que tenga onnx_asr, sea cual sea su Python 3.x."""
    venv = hyprwhspr_venv_python().parent.parent
    fijo = venv / VENV_SITE
    if (fijo / "onnx_asr").is_dir():
        return fijo
    for site in sorted(venv.glob("lib/python3*/site-packages")):
        if (site / "onnx_asr").is_dir():
            return site
    return fijo


def modelo_local_estado():
    """'ok' | 'sin_venv' | 'sin_modelo'. Solo mira archivos: sin red, sin importar nada."""
    site = _venv_site()
    if not (site / "onnx_asr").is_dir():
        return "sin_venv"
    snaps = _hub_cache() / ("models--" + MODELO_REPO.replace("/", "--")) / "snapshots"
    try:
        for snap in snaps.iterdir():
            if all((snap / a).is_file() and (snap / a).stat().st_size > 0
                   for a in _MODELO_ARCHIVOS):
                return "ok"
    except OSError:
        pass
    return "sin_modelo"


def modelo_local_listo():
    return modelo_local_estado() == "ok"


def bajar_modelo_local(run=None):
    """Descarga explícita (con red) del modelo usando el venv de hyprwhspr. (ok, mensaje)."""
    import subprocess
    if modelo_local_estado() == "sin_venv":
        return False, tx.ARR_MODELO_SIN_VENV
    env = {k: v for k, v in os.environ.items() if k != "HF_HUB_OFFLINE"}
    cmd = [str(hyprwhspr_venv_python()), "-c",
           "import onnx_asr; onnx_asr.load_model(%r, quantization='int8')" % MODELO_ID]
    try:
        if run is not None:
            rc = run(cmd)
            rc = rc[0] if isinstance(rc, tuple) else rc
        else:
            rc = subprocess.run(cmd, env=env, capture_output=True, timeout=3600,
                                check=False).returncode
    except (OSError, subprocess.SubprocessError):
        rc = 1
    if rc == 0 and modelo_local_listo():
        return True, tx.ARR_MODELO_OK
    return False, tx.ARR_MODELO_FALLO


def _activar_venv():
    """Usa el site-packages del venv de hyprwhspr (onnx_asr). No instala nada."""
    os.environ["HF_HUB_OFFLINE"] = "1"
    # onnxruntime >= 1.2x en Linux manda telemetría de uso a Microsoft al crear una sesión. Apagada.
    os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    site = _venv_site()
    if site.is_dir() and str(site) not in sys.path:
        sys.path.insert(0, str(site))
    return site.is_dir()


def _cargar_modelo():
    if not modelo_local_listo():
        raise ModeloLocalFaltante(tx.ERR_MODELO_LOCAL.format(mb=MODELO_MB))
    if not _activar_venv():
        raise ModeloLocalFaltante(tx.ERR_MODELO_LOCAL.format(mb=MODELO_MB))
    import onnx_asr
    import onnxruntime as rt
    o = rt.SessionOptions()
    o.intra_op_num_threads, o.inter_op_num_threads = 4, 1
    return onnx_asr.load_model(
        MODELO_ID, quantization="int8", sess_options=o
    )


def _texto_de(res):
    if res is None:
        return ""
    if isinstance(res, str):
        return res
    return str(getattr(res, "text", res) or "")


_modelo = None


def _modelo_cached():
    global _modelo
    if _modelo is None:
        _modelo = _cargar_modelo()
    return _modelo


# --- Corte por pausas -------------------------------------------------------------------------
# Antes: trozos fijos de 30 s. Medido (banco en ~/.cache/lexa-grabaciones/calidad): partía palabras
# y, peor, Parakeet se comía oraciones enteras cuando en un mismo trozo cambiaba el idioma o la voz.
# Ahora cada trozo es un tramo de voz entre pausas; el silencio no se transcribe.
PAUSA_S = 0.5           # una pausa así separa dos tramos
TRAMO_MAX_S = 12        # tramo sin pausas (ruido de fondo, alguien que no para): se parte en lo más callado
MARGEN_S = 0.2          # aire que se deja a cada lado del tramo
VOZ_MIN_S = 0.12        # menos que esto es un clic, no voz
PAUSA_FRASE_S = 0.7     # dentro de un tramo largo, separa intervenciones (tiempos del modelo)
GUARDAR_PALABRAS = False  # True: cada segmento lleva "palabras": [[t, palabra], ...] (el JSON crece ~5 veces)
_COLA_PALABRA_S = 0.4   # el modelo da el inicio de cada palabra; el fin del segmento es la última + esto
_PISO = 10 ** (-72 / 20)      # por debajo de -72 dBFS nunca es voz (un micrófono bajo sí puede serlo a -60)
_REL = 10 ** (-35 / 20)       # ni a más de 35 dB por debajo de lo fuerte de la pista
_SOBRE_RUIDO = 2.8            # la voz tiene que pasar el ruido de fondo por unos 9 dB...
_TOPE_RUIDO = 10 ** (-14 / 20)  # ...pero el umbral nunca sube a menos de 14 dB de lo fuerte


def _numpy():
    try:
        import numpy
        return numpy
    except Exception:
        return None


def _energia_wav(path, np):
    """RMS por trama de 20 ms, leyendo de a 30 s (nunca el WAV entero). (energía, rate, trama) o None."""
    with wave.open(str(path), "rb") as w:
        rate, nch, sw = w.getframerate() or RATE, w.getnchannels(), w.getsampwidth()
        if sw != 2 or nch < 1:
            return None
        trama = max(1, int(round(rate * 0.02)))
        bloque = trama * 1500
        partes = []
        while True:
            data = w.readframes(bloque)
            if not data:
                break
            x = np.frombuffer(data[: len(data) // (2 * nch) * 2 * nch], dtype="<i2").astype(np.float32)
            if nch > 1:
                x = x.reshape(-1, nch).mean(axis=1)
            n = len(x) // trama
            if n:
                partes.append(np.sqrt(np.mean(np.square(x[: n * trama].reshape(n, trama)), axis=1)) / 32768.0)
    if not partes:
        return None
    return np.concatenate(partes), rate, trama


def _partir_largo(e, a, b, tope, np):
    """Tramo sin pausas más largo que el tope: cortar en el punto más callado de su segunda mitad."""
    k = 10
    out = []
    while b - a > tope:
        ini, fin = a + tope // 2, a + tope
        suave = np.convolve(e[ini:fin], np.ones(k) / k, mode="same")
        j = ini + int(np.argmin(suave))
        out.append((a, j))
        a = j
    out.append((a, b))
    return out


def cortes_por_pausas(path, max_s=TRAMO_MAX_S, pausa_s=PAUSA_S):
    """[(muestra_ini, muestra_fin)] de los tramos con voz. [] si la pista es silencio. None: no se pudo."""
    np = _numpy()
    if np is None:
        return None
    try:
        r = _energia_wav(path, np)
    except (OSError, wave.Error, ValueError, EOFError):
        return None
    if r is None:
        return None
    e, rate, trama = r
    fps = rate / float(trama)
    fuerte = float(np.percentile(e, 95))
    umbral = max(_PISO, fuerte * _REL, min(float(np.percentile(e, 10)) * _SOBRE_RUIDO, fuerte * _TOPE_RUIDO))
    activas = np.flatnonzero(e > umbral)
    if not len(activas):
        return []
    hueco = max(1, int(pausa_s * fps))
    saltos = np.flatnonzero(np.diff(activas) - 1 >= hueco)
    inicios = np.concatenate(([activas[0]], activas[saltos + 1]))
    fines = np.concatenate((activas[saltos], [activas[-1]])) + 1
    tramos = [(int(a), int(b)) for a, b in zip(inicios, fines) if b - a >= int(VOZ_MIN_S * fps)]
    m, tope = int(MARGEN_S * fps), int(max_s * fps)
    out = []
    for k, (a, b) in enumerate(tramos):
        a2 = max(a - m, tramos[k - 1][1] if k else 0)
        b2 = min(b + m, tramos[k + 1][0] if k + 1 < len(tramos) else len(e))
        for p, q in _partir_largo(e, a2, b2, tope, np):
            out.append((p * trama, q * trama))
    return out


def _leer_tramo(w, ini, fin, np):
    """Muestras [ini, fin) de un WAV de 16 bits abierto, como float32 mono en -1..1."""
    nch = w.getnchannels()
    w.setpos(int(ini))
    data = w.readframes(int(fin - ini))
    x = np.frombuffer(data[: len(data) // (2 * nch) * 2 * nch], dtype="<i2").astype(np.float32) / 32768.0
    if nch > 1:
        x = x.reshape(-1, nch).mean(axis=1)
    return x


def _voz_palabras(g, base, turnos, fin_grupo):
    """Voz de cada palabra de un grupo [[t, palabra], ...] según los turnos de voces.voz_en.

    Una palabra suelta de otra voz en medio de una frase seguida es casi siempre un error de borde:
    se queda con la voz de al lado (una intervención de verdad viene separada por una pausa).
    """
    from flow_lexa.voces import voz_en
    vs = []
    for k, (t, _p) in enumerate(g):
        sig = g[k + 1][0] if k + 1 < len(g) else fin_grupo
        vs.append(voz_en(turnos, base + t, base + min(max(sig, t + 0.05), t + 0.6)))
    k = 0
    while k < len(vs):
        j = k
        while j + 1 < len(vs) and vs[j + 1] == vs[k]:
            j += 1
        if j == k and len(vs) > 1:
            vs[k] = vs[k - 1] if k else vs[k + 1]
        k = j + 1
    return vs


def _intervenciones(res, base, quien, dur=0.0, turnos=None):
    """Resultado del motor -> segmentos finos {t, fin, quien, texto[, palabras][, voz]}.

    `t` y `fin` son segundos desde el inicio de la grabación. Con tiempos por token (Parakeet los da)
    se separa en las pausas largas y `t` es donde empieza de verdad la frase; sin tiempos, el tramo entero.
    Los campos de siempre ({t, quien, texto}) no cambian: lo nuevo es opcional para quien lo lea.
    Con `turnos` (voces.separar) cada segmento lleva además "voz" (número de voz dentro de la pista)
    y se parte donde cambia la voz aunque no haya pausa.
    """
    texto = " ".join(_texto_de(res).split())
    if not texto:
        return []
    base = float(base)
    fin_tramo = base + max(0.0, float(dur or 0.0))
    entero = [{"t": base, "fin": round(fin_tramo, 2), "quien": quien, "texto": texto}]
    if turnos:
        from flow_lexa.voces import voz_en
        entero[0]["voz"] = voz_en(turnos, base, fin_tramo)
    tokens, tiempos = getattr(res, "tokens", None), getattr(res, "timestamps", None)
    if not tokens or not tiempos or len(tokens) != len(tiempos):
        return entero
    grupos, palabras, previo = [], [], None
    for tok, t in zip(tokens, tiempos):
        try:
            t = float(t)
        except (TypeError, ValueError):
            return entero
        tok = str(tok)
        if tok[:1].isspace() or not palabras:
            if palabras and previo is not None and t - previo > PAUSA_FRASE_S:
                grupos.append(palabras)
                palabras = []
            palabras.append([t, tok.strip()])
        else:
            palabras[-1][1] += tok
        previo = t
    if palabras:
        grupos.append(palabras)
    grupos = [[p for p in g if p[1]] for g in grupos]
    grupos = [g for g in grupos if g]
    voces_de = [None] * len(grupos)
    if turnos:
        # cada grupo se parte donde cambia la voz
        partidos, voces_de = [], []
        for k, g in enumerate(grupos):
            fin_g = grupos[k + 1][0][0] if k + 1 < len(grupos) else max(float(dur or 0.0), g[-1][0] + _COLA_PALABRA_S)
            vs = _voz_palabras(g, base, turnos, fin_g)
            ini = 0
            for i in range(1, len(g) + 1):
                if i == len(g) or vs[i] != vs[ini]:
                    partidos.append(g[ini:i])
                    voces_de.append(vs[ini])
                    ini = i
        grupos = partidos
    segs = []
    for k, g in enumerate(grupos):
        sig = grupos[k + 1][0][0] if k + 1 < len(grupos) else None
        fin = min(g[-1][0] + _COLA_PALABRA_S, sig if sig is not None else (dur or g[-1][0] + _COLA_PALABRA_S))
        seg = {"t": round(base + g[0][0], 2), "fin": round(base + max(fin, g[0][0]), 2), "quien": quien,
               "texto": " ".join(p[1] for p in g)}
        if voces_de[k] is not None:
            seg["voz"] = voces_de[k]
        if GUARDAR_PALABRAS:
            seg["palabras"] = [[round(base + t, 2), p] for t, p in g]
        segs.append(seg)
    # Si los tokens no reconstruyen el texto (otro motor), no arriesgar: un solo segmento.
    if "".join("".join(x["texto"].split()) for x in segs) != "".join(texto.split()):
        return entero
    return segs


_con_tiempos = {}


def _motor_con_tiempos(motor):
    """Variante del motor que devuelve tiempos por token, si la tiene (onnx_asr: with_timestamps)."""
    k = id(motor)
    if k not in _con_tiempos:
        try:
            _con_tiempos[k] = (motor, motor.with_timestamps())
        except Exception:
            _con_tiempos[k] = (motor, motor)
    return _con_tiempos[k][1]


def _transcribir_por_pausas(path, quien, motor, cortes, prog, turnos=None):
    np = _numpy()
    motor = _motor_con_tiempos(motor)
    segs, ultimo = [], -1
    with wave.open(str(path), "rb") as w:
        rate = w.getframerate() or RATE
        for ini, fin in cortes:
            base = ini / float(rate)
            hecho = int(base // 60)
            if hecho != ultimo:
                prog(hecho)
                ultimo = hecho
            try:
                res = motor.recognize(_leer_tramo(w, ini, fin, np), sample_rate=rate)
            except Exception:
                continue
            segs.extend(_intervenciones(res, base, quien, (fin - ini) / float(rate), turnos))
    return segs


def _separar_voces(path, cortes, lid=None):
    """Turnos de voces de la pista, o None si no se puede (sin modelo, apagado, falla): sigue como siempre."""
    try:
        from flow_lexa import ajustes, voces
        if not ajustes.separar_voces() or not voces.modelo_listo():
            return None
        dur = duracion_wav(path)
        total = max(1, int(math.ceil(dur / 60.0))) if dur else 0

        def avance(hecho, de):
            if total and de:
                escribir_progreso("voces", int(total * hecho / de), total, lid=lid)

        return voces.separar(path, cortes, avance=avance)
    except Exception:
        return None


def _pista(path, quien, modelo=None, progreso=None, lid=None, con_voces=True):
    """(segmentos, voces). Con voces separadas cada segmento lleva "voz"; `voces` es lo que da
    voces.separar (o None: no se separó)."""
    path = Path(path) if path else None
    if path is None or not path.is_file():
        return [], None
    dur = duracion_wav(path)
    total_min = max(1, int(math.ceil(dur / 60.0))) if dur else 0

    def _prog(hecho):
        if total_min:
            escribir_progreso("transcribiendo", hecho, total_min, lid=lid)
        if progreso:
            try:
                progreso(hecho, total_min)
            except Exception:
                pass

    if _falso():
        ultimo = -1
        for offset in _iter_offsets(dur, TROZO_S):
            hecho = int(offset // 60)
            if hecho != ultimo:
                _prog(hecho)
                ultimo = hecho
        if total_min:
            _prog(total_min)
        etiqueta = "micrófono" if quien == YO else "monitor"
        return [{"t": 0.0, "quien": quien,
                 "texto": f"pista de prueba ({etiqueta}, {dur:.1f}s)"}], None
    segs = []
    motor = modelo or _modelo_cached()
    cortes = cortes_por_pausas(path)
    if cortes is not None:
        info = _separar_voces(path, cortes, lid=lid) if con_voces and cortes else None
        segs = _transcribir_por_pausas(path, quien, motor, cortes, _prog, (info or {}).get("turnos"))
        if total_min:
            _prog(total_min)
        return segs, info
    # Sin numpy o con un WAV que no es de 16 bits: camino viejo, trozos fijos.
    ultimo = -1
    for offset, trozo in partir_wav(path, TROZO_S):
        hecho = int(float(offset) // 60)
        if hecho != ultimo:
            _prog(hecho)
            ultimo = hecho
        try:
            bruto = motor.recognize(str(trozo), sample_rate=RATE)
            texto = " ".join(_texto_de(bruto).split())
        except Exception:
            texto = ""
        finally:
            try:
                trozo.unlink()
            except OSError:
                pass
        if texto:
            segs.append({"t": float(offset), "quien": quien, "texto": texto})
    if total_min:
        _prog(total_min)
    return segs, None


def nombre_otra(k):
    """0 -> «Otra persona», 1 -> «Otra persona 2»… (los colores de hablantes.py ya siguen esta cuenta)."""
    return OTRA if int(k) <= 0 else f"{OTRA} {int(k) + 1}"


def _segundos_por_voz(segs):
    out = {}
    for s in segs:
        v = s.get("voz")
        if v is None:
            continue
        try:
            d = max(0.0, float(s.get("fin") or 0) - float(s.get("t") or 0))
        except (TypeError, ValueError):
            d = 0.0
        out[v] = out.get(v, 0.0) + d + 1e-3
    return out


def _nombrar(segs_yo, segs_otra):
    """Pone nombre a cada voz y saca la clave interna "voz".

    Pista del sistema: «Otra persona», «Otra persona 2»… por orden de aparición.
    Micrófono: la voz que más habla es «Yo»; si hay más (alguien al lado), siguen la cuenta de las otras.
    Sin voces separadas no cambia nada: Yo / Otra persona.
    """
    orden_o = []
    for s in sorted(segs_otra, key=lambda x: x.get("t") or 0):
        v = s.get("voz")
        if v is not None and v not in orden_o:
            orden_o.append(v)
    for s in segs_otra:
        v = s.pop("voz", None)
        s["quien"] = nombre_otra(orden_o.index(v)) if v is not None else OTRA
    seg_y = _segundos_por_voz(segs_yo)
    principal = max(seg_y, key=seg_y.get) if seg_y else None
    orden_y = []
    for s in sorted(segs_yo, key=lambda x: x.get("t") or 0):
        v = s.get("voz")
        if v is not None and v != principal and v not in orden_y:
            orden_y.append(v)
    base = max(1, len(orden_o))
    for s in segs_yo:
        v = s.pop("voz", None)
        s["quien"] = YO if v is None or v == principal else nombre_otra(base + orden_y.index(v))
    return segs_yo, segs_otra


# --- Eco ------------------------------------------------------------------------------------------
# Con parlantes (sin auriculares) la voz de la otra persona entra al micrófono y saldría otra vez,
# como si la hubiera dicho «Yo». Con las voces separadas se nota: en el micrófono aparece una voz
# que se parece a una de la pista del sistema y que habla justo cuando suena esa pista.
ECO_SIM = 0.6           # parecido mínimo entre la voz del micrófono y una de la otra pista (medido: dos personas
                        # distintas llegan a 0,47; el eco simulado da 0,93 o más)
ECO_PISADO = 0.7        # parte de lo que dice esa voz que coincide con voz en la otra pista
ECO_SEG_PISADO = 0.5    # un segmento de esa voz se saca solo si al menos esta parte coincide con la otra pista
_ECO_MARGEN_S = 0.4


def _pisado(a, b, turnos):
    """Segundos de [a, b] en los que hay voz en `turnos` (con un margen: el eco llega con retardo y cola)."""
    m = _ECO_MARGEN_S
    s = 0.0
    for x, y, _v in turnos:
        if y + m <= a:
            continue
        if x - m >= b:
            break
        s += max(0.0, min(b, y + m) - max(a, x - m))
    return min(s, b - a)


def voces_de_eco(segs_yo, info_yo, info_otra):
    """Voces del micrófono que son eco de la pista del sistema (conjunto de números de voz)."""
    np = _numpy()
    if np is None or not info_yo or not info_otra:
        return set()
    try:
        cy, co = np.asarray(info_yo["centros"]), np.asarray(info_otra["centros"])
        turnos_o = sorted(info_otra["turnos"])
        if not len(cy) or not len(co) or not turnos_o:
            return set()
        eco = set()
        for v in {s.get("voz") for s in segs_yo} - {None}:
            if not 0 <= int(v) < len(cy) or float(np.max(co @ cy[int(v)])) < ECO_SIM:
                continue
            total = pisado = 0.0
            for s in segs_yo:
                if s.get("voz") != v:
                    continue
                a, b = float(s["t"]), float(s.get("fin") or s["t"])
                if b <= a:
                    b = a + 0.5
                total += b - a
                pisado += _pisado(a, b, turnos_o)
            if total > 0 and pisado / total >= ECO_PISADO:
                eco.add(v)
        return eco
    except Exception:
        return set()


def quitar_eco(segs_yo, info_yo, segs_otra, info_otra):
    """Saca del micrófono lo que es eco de la otra pista. Sin voces separadas no toca nada."""
    eco = voces_de_eco(segs_yo, info_yo, info_otra)
    if not eco:
        return segs_yo
    turnos_o = sorted(info_otra["turnos"])
    out = []
    for s in segs_yo:
        if s.get("voz") in eco:
            a, b = float(s["t"]), float(s.get("fin") or s["t"])
            if b <= a:
                b = a + 0.5
            if _pisado(a, b, turnos_o) >= ECO_SEG_PISADO * (b - a):
                continue
            s = {k: v for k, v in s.items() if k != "voz"}
        out.append(s)
    return out


def transcribir_pista(path, quien, modelo=None, progreso=None, lid=None, con_voces=True):
    """Una pista → segmentos {t, quien, texto}. Falso: no carga el motor.

    Corta por pausas (un tramo de voz = un segmento con su tiempo real) y saltea el silencio.
    `progreso(hecho_min, total_min)` para la UI. Nunca carga el WAV entero.
    Si está el modelo de voces, separa a las personas de la pista (ver voces.py y _nombrar).
    """
    segs, _info = _pista(path, quien, modelo=modelo, progreso=progreso, lid=lid, con_voces=con_voces)
    if quien == YO:
        _nombrar(segs, [])
    else:
        _nombrar([], segs)
    return segs


def transcribir_llamada(yo, otra, modelo=None, progreso=None, lid=None, con_voces=True):
    """Micrófono = Yo, monitor = Otra persona (o varias, si se separan las voces). Intercalado por tiempo."""
    segs_yo, info_yo = _pista(yo, YO, modelo=modelo, progreso=progreso, lid=lid, con_voces=con_voces)
    segs_otra, info_otra = _pista(otra, OTRA, modelo=modelo, progreso=progreso, lid=lid, con_voces=con_voces)
    segs_yo = quitar_eco(segs_yo, info_yo, segs_otra, info_otra)
    _nombrar(segs_yo, segs_otra)
    return intercalar(segs_yo + segs_otra)
