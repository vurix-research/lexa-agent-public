"""Quién habla dentro de una pista: separa las voces en local. El audio nunca sale de la computadora.

Cómo: la pista ya viene cortada en tramos de voz (transcribir.cortes_por_pausas). Cada tramo se recorre
con ventanas cortas; un modelo chico (WeSpeaker ResNet34-LM, ONNX) saca la «huella» de la voz de cada
ventana y las huellas parecidas se agrupan: cada grupo es una persona. No hace falta saber cuántas son.

Sin modelo, sin numpy o ante cualquier falla devuelve None y todo queda como siempre
(Yo / Otra persona): este módulo nunca rompe una transcripción.
"""
import hashlib
import os
import sys
import wave
from pathlib import Path

from flow_lexa.paths import es_test

# Modelo: WeSpeaker ResNet34-LM entrenado con VoxCeleb2 (licencia CC BY 4.0, sin cuenta ni token).
# Elegido midiendo; la tabla está en el informe de la etapa 5.
MODELO_REPO = "Wespeaker/wespeaker-voxceleb-resnet34-LM"
MODELO_REV = "f0c48c298fd835726c27956a5d617bad7115627e"
MODELO_ARCHIVO = "voxceleb_resnet34_LM.onnx"
MODELO_SHA256 = "7bb2f06e9df17cdf1ef14ee8a15ab08ed28e8d0ef5054ee135741560df2ec068"
MODELO_BYTES = 26530309
MODELO_MB = 27
MODELO_URL = f"https://huggingface.co/{MODELO_REPO}/resolve/{MODELO_REV}/{MODELO_ARCHIVO}"

RATE = 16000
VENTANA_S = 1.5         # largo de cada ventana
PASO_S = 0.5            # cada cuánto arranca una
VENTANA_MIN_S = 0.6     # un tramo más corto que esto no alcanza para reconocer una voz
UMBRAL = 0.6            # agrupado fino: distancia (1 - coseno) hasta la que dos grupos de ventanas se juntan
UNIR_SIM = 0.72         # dos grupos grandes con centros más parecidos que esto son la misma persona
MAX_AGRUPAR = 900       # ventanas que entran al agrupado; el resto se asigna al grupo más parecido
MAX_VOCES = 6           # tope por pista (hay 6 colores)
VOZ_MIN_S = 6.0         # un grupo con menos voz que esto no es una persona: va con el más parecido
VOZ_MIN_PARTE = 0.01    # ...o con menos de esta parte de la voz de la pista
CAMBIO_MIN_S = 0.7      # una voz que aparece menos que esto entre dos tramos de otra es un error
LOTE = 32
HILOS = 2


def _numpy():
    try:
        import numpy
        return numpy
    except Exception:
        return None


# --- Modelo -----------------------------------------------------------------------------------

def modelo_path():
    """Dónde vive el modelo. FLOW_LEXA_MODELO_VOCES lo pisa (tests, instalaciones sin internet)."""
    e = os.environ
    if e.get("FLOW_LEXA_MODELO_VOCES"):
        return Path(e["FLOW_LEXA_MODELO_VOCES"])
    base = Path(e["XDG_CACHE_HOME"]) if e.get("XDG_CACHE_HOME") else Path.home() / ".cache"
    return base / "flow-lexa" / "modelos" / MODELO_ARCHIVO


def _onnxruntime_a_mano():
    """True si onnxruntime se puede importar (el del sistema o el del venv de hyprwhspr). Solo mira archivos."""
    import importlib.util
    try:
        if importlib.util.find_spec("onnxruntime") is not None:
            return True
    except (ImportError, ValueError):
        pass
    from flow_lexa import transcribir
    return (transcribir._venv_site() / "onnxruntime").is_dir()


def modelo_estado():
    """'ok' | 'sin_motor' | 'sin_modelo'. Solo mira archivos: sin red, sin cargar nada."""
    if _numpy() is None or not _onnxruntime_a_mano():
        return "sin_motor"
    p = modelo_path()
    try:
        if p.is_file() and p.stat().st_size > 1_000_000:
            return "ok"
    except OSError:
        pass
    return "sin_modelo"


def modelo_listo():
    return modelo_estado() == "ok"


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def bajar_modelo(progreso=None, abrir=None):
    """Descarga explícita del modelo (unos 27 MB), con progreso y verificación. (ok, motivo).

    motivo: '' | 'sin_motor' | 'red' | 'dañado' | 'disco'. `progreso(bajado, total)` en bytes.
    Solo baja un archivo público: no manda nada de la persona ni pide cuenta.
    """
    est = modelo_estado()
    if est == "ok":
        return True, ""
    if est == "sin_motor":
        return False, "sin_motor"
    destino = modelo_path()
    tmp = destino.with_name(destino.name + ".parte")
    try:
        destino.parent.mkdir(parents=True, exist_ok=True)
    except OSError:
        return False, "disco"
    if abrir is None:
        import urllib.request

        def abrir(url):
            req = urllib.request.Request(url, headers={"User-Agent": "lexa"})
            return urllib.request.urlopen(req, timeout=30)
    try:
        with abrir(MODELO_URL) as r, open(tmp, "wb") as f:
            total = MODELO_BYTES
            try:
                total = int(r.headers.get("Content-Length") or 0) or MODELO_BYTES
            except (AttributeError, TypeError, ValueError):
                pass
            bajado = 0
            while True:
                bloque = r.read(1 << 16)
                if not bloque:
                    break
                f.write(bloque)
                bajado += len(bloque)
                if progreso:
                    try:
                        progreso(bajado, total)
                    except Exception:
                        pass
        if _sha256(tmp) != MODELO_SHA256:
            tmp.unlink()
            return False, "dañado"
        os.replace(tmp, destino)
        return True, ""
    except OSError as e:
        try:
            tmp.unlink()
        except OSError:
            pass
        import errno
        return False, "disco" if getattr(e, "errno", None) in (errno.ENOSPC, errno.EACCES, errno.EROFS) else "red"
    except Exception:
        try:
            tmp.unlink()
        except OSError:
            pass
        return False, "red"


_sesion = None


def _cargar_sesion(path=None, hilos=HILOS):
    """Sesión de onnxruntime sobre el modelo. Lanza si falta algo (quien llama lo ataja)."""
    global _sesion
    path = Path(path) if path else modelo_path()
    if _sesion is not None and _sesion[0] == str(path):
        return _sesion[1]
    os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")
    try:
        import onnxruntime as rt
    except ImportError:
        from flow_lexa import transcribir
        site = transcribir._venv_site()
        if site.is_dir() and str(site) not in sys.path:
            sys.path.insert(0, str(site))
        import onnxruntime as rt
    o = rt.SessionOptions()
    o.intra_op_num_threads, o.inter_op_num_threads = int(hilos), 1
    o.log_severity_level = 3
    ses = rt.InferenceSession(str(path), sess_options=o, providers=["CPUExecutionProvider"])
    _sesion = (str(path), ses)
    return ses


# --- De audio a huellas -----------------------------------------------------------------------

_MEL = {}


def _banco_mel(np, n_mel=80, n_fft=512, rate=RATE, bajo=20.0):
    """Filtros triangulares en escala mel, como los de Kaldi (con los que se entrenó el modelo)."""
    clave = (n_mel, n_fft, rate)
    if clave not in _MEL:
        mel = lambda f: 1127.0 * np.log(1.0 + f / 700.0)
        m = np.linspace(mel(bajo), mel(rate / 2.0), n_mel + 2)
        f = mel(np.arange(n_fft // 2) * rate / float(n_fft))
        izq, cen, der = m[:-2, None], m[1:-1, None], m[2:, None]
        w = np.maximum(0.0, np.minimum((f - izq) / (cen - izq), (der - f) / (der - cen)))
        _MEL[clave] = np.pad(w, ((0, 0), (0, 1))).T.astype(np.float32)      # (n_fft/2+1, n_mel)
    return _MEL[clave]


def fbank(x, np=None):
    """Energías log-mel de 80 bandas (25 ms cada 10 ms), sin la media: (tramas, 80).

    x: float32 mono a 16 kHz. El volumen no importa: al restar la media se va.
    """
    np = np or _numpy()
    x = np.asarray(x, dtype=np.float32)
    if len(x) < 400:
        x = np.pad(x, (0, 400 - len(x)))
    t = np.lib.stride_tricks.sliding_window_view(x * 32768.0, 400)[::160]
    t = t - t.mean(axis=1, keepdims=True)
    t = np.concatenate((t[:, :1] * (1 - 0.97), t[:, 1:] - 0.97 * t[:, :-1]), axis=1)
    t = t * np.hamming(400).astype(np.float32)
    pot = np.abs(np.fft.rfft(t, 512)).astype(np.float32) ** 2
    f = np.log(np.maximum(pot @ _banco_mel(np), np.finfo(np.float32).eps))
    return (f - f.mean(axis=0, keepdims=True)).astype(np.float32)


def ventanas(cortes, rate=RATE, ventana_s=VENTANA_S, paso_s=PASO_S, min_s=VENTANA_MIN_S):
    """[(muestra_ini, muestra_fin)] que recorren cada tramo de voz. Un tramo corto es una sola ventana."""
    v, p, m = int(ventana_s * rate), int(paso_s * rate), int(min_s * rate)
    out = []
    for a, b in cortes or []:
        a, b = int(a), int(b)
        if b - a < m:
            continue
        if b - a <= v:
            out.append((a, b))
            continue
        i = a
        while i + v < b:
            out.append((i, i + v))
            i += p
        out.append((b - v, b))
    return out


def huellas(path, vents, sesion, np=None, avance=None):
    """Una huella (vector de norma 1) por ventana: (n, D). Lee el WAV de a pedazos."""
    np = np or _numpy()
    from flow_lexa.transcribir import _leer_tramo
    entrada = sesion.get_inputs()[0].name
    largo = int(VENTANA_S * 100) - 2
    out = []
    with wave.open(str(path), "rb") as w:
        rate = w.getframerate() or RATE
        if rate != RATE or w.getsampwidth() != 2:
            raise ValueError("la pista no es de 16 kHz y 16 bits")
        for i in range(0, len(vents), LOTE):
            lote = []
            for a, b in vents[i:i + LOTE]:
                f = fbank(_leer_tramo(w, a, b, np), np)
                if len(f) < largo:          # ventana corta: se repite hasta llenar
                    f = np.resize(f, (largo, f.shape[1]))
                lote.append(f[:largo])
            e = sesion.run(None, {entrada: np.stack(lote)})[0]
            out.append(e)
            if avance:
                try:
                    avance(min(len(vents), i + LOTE), len(vents))
                except Exception:
                    pass
    if not out:
        return np.zeros((0, 1), np.float32)
    e = np.concatenate(out).astype(np.float32)
    return e / (np.linalg.norm(e, axis=1, keepdims=True) + 1e-9)


# --- Agrupar ----------------------------------------------------------------------------------

def _aglomerar(e, umbral, np, max_grupos=None):
    """Agrupado jerárquico con enlace promedio sobre distancia coseno. Devuelve etiquetas 0..k-1."""
    n = len(e)
    if n == 0:
        return np.zeros(0, int)
    if n == 1:
        return np.zeros(1, int)
    d = 1.0 - e @ e.T
    np.fill_diagonal(d, np.inf)
    tam = np.ones(n)
    vivo = np.ones(n, bool)
    eti = np.arange(n)
    quedan = n
    while quedan > 1:
        k = int(np.argmin(d))
        i, j = divmod(k, n)
        if d[i, j] > umbral and (max_grupos is None or quedan <= max_grupos):
            break
        nuevo = (d[i] * tam[i] + d[j] * tam[j]) / (tam[i] + tam[j])
        d[i, :] = nuevo
        d[:, i] = nuevo
        d[i, i] = np.inf
        d[j, :] = np.inf
        d[:, j] = np.inf
        tam[i] += tam[j]
        vivo[j] = False
        eti[eti == j] = i
        quedan -= 1
    _, eti = np.unique(eti, return_inverse=True)
    return eti


def _centros(e, eti, np):
    c = np.stack([e[eti == k].mean(axis=0) for k in range(int(eti.max()) + 1)])
    return c / (np.linalg.norm(c, axis=1, keepdims=True) + 1e-9)


def _unir_parecidos(centros, pesos, unir, max_voces, np):
    """Une los grupos cuyos centros se parecen más que `unir` (son la misma persona) y, si aun así
    quedan más que `max_voces`, los dos más parecidos hasta llegar al tope."""
    centros = [c for c in centros]
    pesos = list(pesos)
    while len(centros) > 1:
        c = np.stack(centros)
        sim = c @ c.T
        np.fill_diagonal(sim, -1.0)
        k = int(np.argmax(sim))
        i, j = divmod(k, len(centros))
        if sim[i, j] < unir and len(centros) <= max_voces:
            break
        m = centros[i] * pesos[i] + centros[j] * pesos[j]
        centros[i] = m / (np.linalg.norm(m) + 1e-9)
        pesos[i] += pesos[j]
        del centros[j], pesos[j]
    return np.stack(centros)


def agrupar(e, dur=None, np=None, umbral=UMBRAL, unir=UNIR_SIM, max_voces=MAX_VOCES, voz_min_s=VOZ_MIN_S,
            voz_min_parte=VOZ_MIN_PARTE, paso_s=PASO_S):
    """Huellas -> (etiquetas, centros). `dur`: segundos de cada ventana.

    1. Las ventanas completas se agrupan fino (quedan grupos puros y muchos grupitos sueltos: ventanas
       donde justo cambia quien habla, una risa, un ruido).
    2. Solo los grupos con bastante voz son personas; dos grupos grandes con centros casi iguales
       son la misma persona y se unen.
    3. Cada ventana, también las cortas y las sueltas, va a la persona más parecida.
    """
    np = np or _numpy()
    n = len(e)
    if n == 0:
        return np.zeros(0, int), np.zeros((0, e.shape[1] if e.ndim == 2 else 1), np.float32)
    dur = np.ones(n, np.float32) if dur is None else np.asarray(dur, np.float32)
    llenas = np.flatnonzero(dur >= dur.max() * 0.99)
    if len(llenas) < 2:
        llenas = np.arange(n)
    buenas = llenas
    if len(buenas) > MAX_AGRUPAR:
        buenas = buenas[np.linspace(0, len(buenas) - 1, MAX_AGRUPAR).astype(int)]
    eti_b = _aglomerar(e[buenas], umbral, np)
    seg_por_ventana = paso_s * len(llenas) / float(len(buenas))       # voz que representa cada ventana
    cuenta = np.bincount(eti_b)
    piso = max(voz_min_s, voz_min_parte * paso_s * len(llenas)) / seg_por_ventana
    grandes = [k for k in range(len(cuenta)) if cuenta[k] >= piso]
    if not grandes:
        grandes = [int(np.argmax(cuenta))]
    todos = _centros(e[buenas], eti_b, np)
    centros = _unir_parecidos(todos[grandes], cuenta[grandes].astype(float), unir, max_voces, np)
    for _ in range(2):
        eti = np.argmax(e @ centros.T, axis=1)
        nuevos, pesos = [], []
        for k in range(len(centros)):
            m = eti == k
            c = (e[m] * dur[m, None]).sum(axis=0) if m.any() else centros[k]
            nuevos.append(c / (np.linalg.norm(c) + 1e-9))
            pesos.append(float(dur[m].sum()) + 1e-6)
        centros = _unir_parecidos(nuevos, pesos, unir, max_voces, np)
    eti = np.argmax(e @ centros.T, axis=1)
    usados = np.unique(eti)
    if len(usados) < len(centros):
        centros = centros[usados]
        eti = np.argmax(e @ centros.T, axis=1)
    return eti, centros


def turnos_de(vents, eti, rate=RATE, cambio_min_s=CAMBIO_MIN_S):
    """Ventanas etiquetadas -> [(t_ini, t_fin, voz)] en segundos, sin solapes y en orden.

    Donde dos ventanas vecinas de distinta voz se pisan, el cambio va al medio. Una voz que asoma
    menos de `cambio_min_s` entre dos tramos de la misma otra voz se toma como error y se absorbe.
    """
    if not vents:
        return []
    orden = sorted(range(len(vents)), key=lambda i: (vents[i][0] + vents[i][1]))
    piezas = []
    for i in orden:
        a, b = vents[i][0] / float(rate), vents[i][1] / float(rate)
        piezas.append([a, b, int(eti[i])])
    # cada ventana «manda» alrededor de su centro: los bordes entre vecinas van al punto medio de los centros
    out = []
    for k, (a, b, v) in enumerate(piezas):
        c = (a + b) / 2.0
        ini, fin = a, b
        if k > 0:
            pa, pb, _ = piezas[k - 1]
            if pb > a:
                ini = max(a, min(b, ((pa + pb) / 2.0 + c) / 2.0))
        if k + 1 < len(piezas):
            sa, sb, _ = piezas[k + 1]
            if sa < b:
                fin = max(ini, min(b, (c + (sa + sb) / 2.0) / 2.0))
        if fin <= ini:
            continue
        if out and out[-1][2] == v and ini - out[-1][1] < 1e-6:
            out[-1][1] = fin
        else:
            out.append([ini, fin, v])
    # absorber parpadeos: A · b corto · A, pegados
    cambio = True
    while cambio:
        cambio = False
        for k in range(1, len(out) - 1):
            a, b, c = out[k - 1], out[k], out[k + 1]
            if (a[2] == c[2] != b[2] and b[1] - b[0] < cambio_min_s
                    and b[0] - a[1] < 0.05 and c[0] - b[1] < 0.05):
                out[k - 1:k + 2] = [[a[0], c[1], a[2]]]
                cambio = True
                break
    return [(round(a, 3), round(b, 3), v) for a, b, v in out]


def voz_en(turnos, t0, t1=None):
    """Voz que más habla entre t0 y t1 (o la del turno más cercano a t0). None sin turnos."""
    if not turnos:
        return None
    if t1 is None or t1 <= t0:
        t1 = t0 + 0.01
    mejor, cuanto = None, 0.0
    suma = {}
    for a, b, v in turnos:
        if b <= t0:
            continue
        if a >= t1:
            break
        s = min(b, t1) - max(a, t0)
        if s > 0:
            suma[v] = suma.get(v, 0.0) + s
    for v, s in suma.items():
        if s > cuanto:
            mejor, cuanto = v, s
    if mejor is not None:
        return mejor
    m = (t0 + t1) / 2.0
    return min(turnos, key=lambda x: 0.0 if x[0] <= m <= x[1] else min(abs(x[0] - m), abs(x[1] - m)))[2]


def separar(path, cortes, sesion=None, avance=None, **opc):
    """Pista + tramos de voz -> {"turnos": [(t_ini, t_fin, voz)], "centros": matriz, "segundos": {voz: s}}.

    Las voces se numeran 0, 1, 2… por orden de aparición. None si no se puede (falta el modelo, pista
    rara, cualquier error): quien llama sigue sin separar.
    """
    if es_test() and sesion is None and not os.environ.get("FLOW_LEXA_MODELO_VOCES"):
        return None
    np = _numpy()
    if np is None or not cortes:
        return None
    try:
        if sesion is None:
            if not modelo_listo():
                return None
            sesion = _cargar_sesion()
        vents = ventanas(cortes, **{k: opc[k] for k in ("ventana_s", "paso_s", "min_s") if k in opc})
        if not vents:
            return None
        e = huellas(path, vents, sesion, np, avance)
        dur = np.array([(b - a) / float(RATE) for a, b in vents], np.float32)
        eti, centros = agrupar(e, dur, np, **{k: opc[k] for k in ("umbral", "unir", "max_voces", "voz_min_s",
                                                                      "voz_min_parte", "paso_s") if k in opc})
        turnos = turnos_de(vents, eti, cambio_min_s=opc.get("cambio_min_s", CAMBIO_MIN_S))
        # numerar por orden de aparición
        orden = []
        for _, _, v in turnos:
            if v not in orden:
                orden.append(v)
        nuevo = {v: i for i, v in enumerate(orden)}
        turnos = [(a, b, nuevo[v]) for a, b, v in turnos]
        segundos = {}
        for a, b, v in turnos:
            segundos[v] = segundos.get(v, 0.0) + (b - a)
        return {"turnos": turnos, "centros": centros[orden] if orden else centros, "segundos": segundos}
    except Exception:
        return None
