"""Escuchar una grabación: junta las dos pistas (micrófono y sistema) y las manda a pw-cat.

Solo biblioteca estándar: nada de GStreamer ni numpy. El audio nunca sale de la computadora.

Cómo suena
- pw-cat con --raw (PipeWire nuevo): Lexa le pasa el audio por un tubo. Si Lexa se cierra, se cuelga o
  se reinicia, el tubo se corta y pw-cat termina solo: no queda nada sonando. La posición sale de
  cuánto leyó pw-cat del tubo, no de un reloj.
- pw-cat sin --raw (PipeWire viejo): se escribe un WAV temporal y pw-cat lo reproduce, vigilado por un
  sh que lo corta si Lexa desaparece. La posición sale del reloj.
Saltar, pausar o cambiar la velocidad = arrancar de nuevo desde ese punto.
"""
import array
import operator
import atexit
import bisect
import fcntl
import math
import os
import shutil
import signal
import struct
import subprocess
import termios
import threading
import time
import weakref
from pathlib import Path

from flow_lexa.paths import es_test, runtime_dir

RATE = 16000
ANCHO = 2                     # bytes por muestra (16 bits)
TUBO_BYTES = 16384
TROZO_S = 0.25                # cuánto audio se prepara por vuelta
VELOCIDADES = (0.75, 1.0, 1.25, 1.5, 2.0)
SALTO_S = 10
LATENCIA_TUBO_S = 0.06        # lo que tarda en oírse lo que pw-cat ya leyó
ARRANQUE_ARCHIVO_S = 0.15     # lo que tarda pw-cat en empezar a sonar un archivo
ADELANTO_ARCHIVO_S = 30.0     # cuánto audio se escribe por delante de lo que suena
MARCA = "lexa_escuchar"       # nombre del nodo: así se reconoce el proceso propio

_mul = operator.mul
DETENIDO, SONANDO, PAUSADO, ERROR = "detenido", "sonando", "pausado", "error"


class PistaRota(Exception):
    pass


# ---------------------------------------------------------------- pistas

def _cabecera(raw, size):
    """(offset_datos, bytes_datos, rate, canales, bits, incompleto) de un WAV PCM."""
    if len(raw) < 12 or raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
        raise PistaRota("no es WAV")
    pos, fmt = 12, None
    while pos + 8 <= len(raw):
        cid = raw[pos:pos + 4]
        clen = struct.unpack_from("<I", raw, pos + 4)[0]
        if cid == b"fmt " and pos + 24 <= len(raw):
            tag, canales, rate, _br, _al, bits = struct.unpack_from("<HHIIHH", raw, pos + 8)
            fmt = (tag, canales, rate, bits)
        elif cid == b"data":
            if fmt is None:
                raise PistaRota("sin formato")
            tag, canales, rate, bits = fmt
            if tag not in (1, 0xFFFE) or bits != 16 or canales != 1 or rate <= 0:
                raise PistaRota("formato no soportado")
            off = pos + 8
            real = max(0, size - off)
            incompleto = clen in (0, 0xFFFFFFFF) or clen > real or real - clen > 8
            n = real if incompleto else clen
            return off, n - (n % ANCHO), rate, canales, bits, incompleto
        nxt = pos + 8 + clen + (clen % 2)
        if nxt <= pos:
            break
        pos = nxt
    raise PistaRota("sin datos")


def leer_pista(path):
    """Datos de una pista, sin cargarla. PistaRota si no se puede reproducir; OSError si no está."""
    path = Path(path)
    size = path.stat().st_size
    with open(path, "rb") as f:
        raw = f.read(min(size, 65536))
    off, n, rate, _c, _b, incompleto = _cabecera(raw, size)
    if n < ANCHO:
        raise PistaRota("vacía")
    return {"path": str(path), "offset": off, "bytes": n, "rate": rate, "frames": n // ANCHO,
            "incompleto": incompleto, "tam": size}


MARCA_BORRADO = ".audio-borrado"


def marca_borrado(carpeta):
    return Path(carpeta) / MARCA_BORRADO


def analizar(c):
    """Qué audio tiene una grabación (dict de llamadas.obtener).

    estado: "ok" | "sin_audio" (nunca tuvo) | "falta" (no está en disco) | "borrado" (lo sacó el usuario)
            | "roto". notas: "solo_yo", "solo_otra", "incompleto". bytes = lo que ocupa en disco.
    """
    out = {"estado": "sin_audio", "pistas": [], "duracion": 0.0, "bytes": 0, "notas": [], "rate": RATE}
    rutas = [(k, (c or {}).get(k)) for k in ("audio_yo", "audio_otra")]
    rutas = [(k, p) for k, p in rutas if p]
    if not rutas:
        return out
    rotas, faltan, buenas = 0, 0, []
    for clave, p in rutas:
        try:
            pista = leer_pista(p)
        except PistaRota:
            rotas += 1
            try:
                out["bytes"] += Path(p).stat().st_size
            except OSError:
                pass
            continue
        except OSError:
            faltan += 1
            continue
        pista["clave"] = clave
        out["bytes"] += pista["tam"]
        buenas.append(pista)
    if buenas and len({p["rate"] for p in buenas}) > 1:
        buenas = buenas[:1]     # no se pueden juntar: se escucha la primera
    if not buenas:
        carpeta = Path(rutas[0][1]).parent
        if rotas:
            out["estado"] = "roto"
        elif marca_borrado(carpeta).exists():
            out["estado"] = "borrado"
        else:
            out["estado"] = "falta"
        return out
    out["estado"] = "ok"
    out["pistas"] = buenas
    out["rate"] = buenas[0]["rate"]
    out["duracion"] = max(p["frames"] for p in buenas) / float(out["rate"])
    if len(buenas) == 1 and len(rutas) > 1:
        out["notas"].append("solo_yo" if buenas[0]["clave"] == "audio_yo" else "solo_otra")
    if any(p["incompleto"] for p in buenas):
        out["notas"].append("incompleto")
    return out


# ---------------------------------------------------------------- mezcla

_MASCARAS = {}


def _mascaras(n):
    m = _MASCARAS.get(n)
    if m is None:
        if len(_MASCARAS) > 8:
            _MASCARAS.clear()
        m = (int.from_bytes(b"\x00\x80" * n, "little"), int.from_bytes(b"\xff\x7f" * n, "little"))
        _MASCARAS[n] = m
    return m


def mezclar(a, b):
    """Suma dos tramos PCM de 16 bits (little-endian) con tope, sin recorrer muestra por muestra.

    Los tramos se tratan como dos números enormes y se suman de una vez, cuidando que una muestra no
    le pase el acarreo a la de al lado. El más corto se completa con silencio.
    """
    na, nb = len(a) - (len(a) % ANCHO), len(b) - (len(b) % ANCHO)
    a, b = bytes(a[:na]), bytes(b[:nb])
    if na < nb:
        a, b, na, nb = b, a, nb, na
    if nb == 0:
        return a
    cola = a[nb:]
    n = nb // ANCHO
    alto, bajo = _mascaras(n)
    x = int.from_bytes(a[:nb], "little")
    y = int.from_bytes(b, "little")
    s = ((x & bajo) + (y & bajo)) ^ ((x ^ y) & alto)
    pasa = ((x ^ y) ^ alto) & (x ^ s) & alto        # mismo signo los dos y el resultado cambió de signo
    if pasa:
        m = (pasa >> 15) * 0xFFFF
        tope = bajo + ((x & alto) >> 15)            # 0x7FFF si era positivo, 0x8000 si era negativo
        s ^= (s ^ tope) & m
    return s.to_bytes(nb, "little") + cola


class Fuente:
    """Lee las pistas de a tramos y las entrega ya mezcladas. Nunca carga un archivo entero."""

    def __init__(self, pistas, rate=RATE):
        self.pistas = list(pistas)
        self.rate = int(rate)
        self.frames = max((p["frames"] for p in self.pistas), default=0)
        self._fs = []

    @property
    def duracion(self):
        return self.frames / float(self.rate) if self.rate else 0.0

    def _abrir(self):
        if not self._fs:
            self._fs = [open(p["path"], "rb") for p in self.pistas]

    def leer(self, frame, n):
        """n frames desde `frame`, mezclados; menos si se termina. b"" al final."""
        frame = max(0, int(frame))
        n = max(0, min(int(n), self.frames - frame))
        if n <= 0:
            return b""
        self._abrir()
        out = None
        for p, f in zip(self.pistas, self._fs):
            quedan = p["frames"] - frame
            if quedan <= 0:
                continue
            f.seek(p["offset"] + frame * ANCHO)
            dato = f.read(min(n, quedan) * ANCHO)
            dato = dato[:len(dato) - (len(dato) % ANCHO)]
            out = dato if out is None else mezclar(out, dato)
        out = out or b""
        if len(out) < n * ANCHO:
            out += bytes(n * ANCHO - len(out))
        return out

    def cerrar(self):
        for f in self._fs:
            try:
                f.close()
            except OSError:
                pass
        self._fs = []


# ---------------------------------------------------------------- velocidad sin cambiar el tono

class Estirador:
    """Acelera o frena la voz sin volverla aguda ni grave (WSOLA, de a tramos).

    Arma la salida solapando ventanas de 40 ms; cada ventana se busca un poco antes o después de
    donde tocaría, en el punto que mejor continúa la onda anterior, para que no se oigan saltos.
    `vel` 1.5 = la salida dura 1/1.5 de la entrada.
    """
    H = 320           # avance de la salida (20 ms a 16 kHz)
    TOL = 160         # cuánto se puede correr cada ventana (10 ms)
    PASO = 2          # cada cuántas muestras se prueba un corrimiento
    DIEZ = 4          # de cada cuántas muestras se mira una al comparar

    def __init__(self, vel):
        self.vel = float(vel)
        h = self.H
        self._w = [0.5 - 0.5 * math.cos(2 * math.pi * i / (2 * h)) for i in range(2 * h)]
        self._buf = []        # muestras de entrada todavía útiles
        self._base = 0        # índice absoluto de _buf[0]
        self._ideal = 0.0     # dónde tocaría empezar la próxima ventana
        self._nat = None      # dónde sigue naturalmente la ventana anterior
        self._cola = None     # mitad final de la ventana anterior, ya con su peso
        self._fin = None      # dónde termina la entrada de verdad, cuando ya no llega más

    def _elegir(self, ideal):
        h, tol = self.H, self.TOL
        if self._nat is None:
            return ideal
        if abs(self._nat - ideal) <= tol:
            return self._nat          # la continuación natural cae en el margen: sin costura
        buf, base, d = self._buf, self._base, self.DIEZ
        ref = buf[self._nat - base:self._nat - base + h:d]
        mejor, mejor_c = ideal, None
        for cand in range(max(base, ideal - tol), ideal + tol + 1, self.PASO):
            i = cand - base
            tramo = buf[i:i + h:d]
            if len(tramo) < len(ref):
                break
            c = sum(map(_mul, ref, tramo))
            if mejor_c is None or c > mejor_c:
                mejor, mejor_c = cand, c
        return mejor

    def _ventanas(self, final=False):
        h, w = self.H, self._w
        out = array.array("h")
        while True:
            ideal = int(round(self._ideal))
            hasta = ideal + self.TOL + 2 * h
            disponibles = self._base + len(self._buf)
            if final and self._fin is None:
                self._fin = disponibles
            if hasta > disponibles:
                if not final or ideal >= self._fin:
                    break
                self._buf.extend([0] * (hasta - disponibles))
            elif final and ideal >= self._fin:
                break
            ini = self._elegir(ideal)
            i = ini - self._base
            marco = self._buf[i:i + 2 * h]
            if self._cola is None:
                primera = marco[:h]
            else:
                primera = [int(c + m * k) for c, m, k in zip(self._cola, marco[:h], w[:h])]
            out.extend([32767 if v > 32767 else (-32768 if v < -32768 else v) for v in primera])
            self._cola = [m * k for m, k in zip(marco[h:], w[h:])]
            self._nat = ini + h
            self._ideal += h * self.vel
            # Lo que ya no puede hacer falta se suelta.
            guardar = min(int(self._ideal) - self.TOL, self._nat) - self._base
            if guardar > 4 * h:
                del self._buf[:guardar]
                self._base += guardar
        return out

    def pasar(self, pcm):
        """Recibe PCM de 16 bits y devuelve lo que ya se puede oír."""
        m = array.array("h")
        m.frombytes(bytes(pcm[:len(pcm) - (len(pcm) % ANCHO)]))
        self._buf.extend(m)
        return self._ventanas().tobytes()

    def terminar(self):
        return self._ventanas(final=True).tobytes()


# ---------------------------------------------------------------- qué frase suena

def tiempos_ordenados(tiempos):
    return sorted(float(t or 0) for t in tiempos)


def activos(tiempos, pos):
    """Índices de `tiempos` (cualquier orden) que suenan en `pos`: los del último inicio <= pos.

    Si dos frases empiezan a la misma hora (una por pista), suenan las dos. Antes de la primera, nada.
    """
    if not tiempos:
        return []
    orden = tiempos_ordenados(tiempos)
    k = bisect.bisect_right(orden, float(pos) + 1e-6) - 1
    if k < 0:
        return []
    t = orden[k]
    return [i for i, x in enumerate(tiempos) if abs(float(x or 0) - t) < 1e-6]


def reloj(seg):
    """83 -> '1:23'; 3725 -> '1:02:05'."""
    try:
        s = max(0, int(float(seg)))
    except (TypeError, ValueError):
        s = 0
    h, r = divmod(s, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def texto_velocidad(v):
    """1.0 -> '1×'; 1.25 -> '1,25×' (o '1.25×' en inglés)."""
    from flow_lexa import textos as tx
    s = f"{float(v):g}"
    if tx.IDIOMA_ACTUAL != "en":
        s = s.replace(".", ",")
    return s + "×"


# ---------------------------------------------------------------- el programa que suena

_MODOS = {}


def programa():
    """Ruta de pw-cat (o pw-play), o None si no está instalado."""
    forzado = os.environ.get("FLOW_LEXA_PW_CAT")
    if forzado:
        return shutil.which(forzado) or (forzado if os.access(forzado, os.X_OK) else None)
    if es_test():
        return None               # los tests nunca hacen sonar los parlantes
    return shutil.which("pw-cat") or shutil.which("pw-play")


def modo_de(prog):
    """'tubo' si este pw-cat acepta audio crudo por la entrada; si no, 'archivo'."""
    forzado = os.environ.get("FLOW_LEXA_ESCUCHAR_MODO")
    if forzado in ("tubo", "archivo"):
        return forzado
    if prog not in _MODOS:
        try:
            r = subprocess.run([prog, "--help"], capture_output=True, text=True, timeout=4, check=False,
                               stdin=subprocess.DEVNULL)
            ayuda = (r.stdout or "") + (r.stderr or "")
        except (OSError, subprocess.SubprocessError):
            ayuda = ""
        _MODOS[prog] = "tubo" if "--raw" in ayuda else "archivo"
    return _MODOS[prog]


def _propiedades():
    return '{ application.name="Lexa" media.name="Lexa" node.name="%s" }' % MARCA


def _cmd(prog, modo, rate, destino):
    cmd = [prog, "--playback", "-P", _propiedades()]
    sink = os.environ.get("FLOW_LEXA_ESCUCHAR_SINK")
    if sink:
        cmd += ["--target", sink]
    if modo == "tubo":
        cmd += ["--raw", "--rate", str(rate), "--channels", "1", "--format", "s16", "-"]
    else:
        cmd.append(str(destino))
    return cmd


# El sh vigila la entrada: cuando Lexa la cierra (o muere), corta a pw-cat. Sale con el código de pw-cat.
_VIGIA = 'exec 3<&0; "$@" </dev/null 3<&- & p=$!; { read _x <&3; kill "$p" 2>/dev/null; } & wait "$p"'


def carpeta_temporal():
    cache = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(cache) / "flow-lexa" / "escuchar"


def limpiar_temporales():
    """Borra los WAV temporales que haya dejado una Lexa que se cerró mal."""
    d = carpeta_temporal()
    try:
        for f in d.glob("*.wav"):
            try:
                pid = int(f.name.split("-")[0])
            except ValueError:
                pid = 0
            if pid and (pid == os.getpid() or Path(f"/proc/{pid}").exists()):
                continue          # de una Lexa que sigue viva
            try:
                f.unlink()
            except OSError:
                pass
    except OSError:
        pass


def _cabecera_wav(frames, rate):
    n = int(frames) * ANCHO
    return (b"RIFF" + struct.pack("<I", 36 + n) + b"WAVE" + b"fmt "
            + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * ANCHO, ANCHO, 16)
            + b"data" + struct.pack("<I", n))


def pid_path():
    return runtime_dir() / "escuchar.pid"


def _es_propio(pid):
    try:
        with open(f"/proc/{int(pid)}/cmdline", "rb") as f:
            return MARCA.encode() in f.read()
    except (OSError, ValueError):
        return False


def cortar_externo():
    """Corta lo que esté sonando desde otro proceso (lo llama el grabador al empezar una llamada,
    para que la grabación no se lleve el audio viejo). True si cortó algo."""
    try:
        pid = int(pid_path().read_text().strip())
    except (OSError, ValueError):
        return False
    if pid <= 1 or not _es_propio(pid):
        return False
    try:
        os.killpg(pid, signal.SIGTERM)
    except OSError:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            return False
    return True


class _Sesion:
    """Un arranque de pw-cat: desde dónde, a qué velocidad y cuánto lleva."""

    def __init__(self, desde, vel, modo):
        self.desde = float(desde)
        self.vel = float(vel)
        self.modo = modo
        self.proc = None
        self.hilo = None
        self.wfd = None
        self.escritos = 0          # bytes de audio entregados
        self.leidos_fin = None     # bytes que pw-cat llegó a leer, cuando ya no se puede preguntar
        self.t0 = None             # reloj al arrancar pw-cat (modo archivo)
        self.t_fin = None
        self.parar = threading.Event()
        self.archivo = None
        self.candado = threading.Lock()


_VIVOS = weakref.WeakSet()


def detener_todo():
    """Corta todo lo que esté sonando en este proceso (cerrar ventana, salir, reiniciarse)."""
    for r in list(_VIVOS):
        try:
            r.cerrar()
        except Exception:
            pass


atexit.register(detener_todo)


class Reproductor:
    """Reproduce una grabación. Los métodos se llaman desde el hilo de la interfaz; `al_cambiar(motivo)`
    llega desde otro hilo cuando algo cambia solo ("fin", "error", "cortado")."""

    def __init__(self, info, al_cambiar=None, reloj_fn=None):
        self.info = info
        self.fuente = Fuente(info.get("pistas") or [], info.get("rate") or RATE)
        self.rate = self.fuente.rate
        self.duracion = self.fuente.duracion
        self.velocidad = 1.0
        self.estado = DETENIDO
        self.error = ""
        self._pos = 0.0
        self._ses = None
        self._al_cambiar = al_cambiar
        self._reloj = reloj_fn or time.monotonic
        self._candado = threading.RLock()
        self._reintentos = 0
        _VIVOS.add(self)

    # ---- lectura

    def posicion(self):
        with self._candado:
            s = self._ses
            if s is None or self.estado != SONANDO:
                return self._pos
            return self._pos_sesion(s)

    def _pos_sesion(self, s):
        if s.modo == "tubo":
            leidos = s.leidos_fin
            if leidos is None:
                leidos = s.escritos
                with s.candado:
                    if s.wfd is not None:
                        try:
                            pend = struct.unpack("i", fcntl.ioctl(s.wfd, termios.FIONREAD, b"\0\0\0\0"))[0]
                            leidos = max(0, s.escritos - pend)
                        except OSError:
                            pass
            seg = leidos / float(ANCHO * self.rate) - LATENCIA_TUBO_S
        else:
            if s.t0 is None:
                seg = 0.0
            else:
                seg = (s.t_fin or self._reloj()) - s.t0 - ARRANQUE_ARCHIVO_S
        return min(self.duracion, s.desde + max(0.0, seg) * s.vel)

    def sonando(self):
        return self.estado == SONANDO

    def activo(self):
        """Sonando, o en pausa a mitad de camino: las flechas saltan en el audio."""
        return self.estado == SONANDO or (self.estado == PAUSADO and self._pos > 0)

    # ---- órdenes

    def reproducir(self, desde=None):
        with self._candado:
            if desde is not None:
                self._pos = self._acotar(desde)
            elif self.estado == SONANDO:
                return True
            elif self._pos >= self.duracion - 0.05:
                self._pos = 0.0
            self._cortar()
            self._reintentos = 0
            return self._arrancar()

    def pausar(self):
        with self._candado:
            if self.estado == SONANDO:
                self._pos = self.posicion()
                self._cortar()
                self.estado = PAUSADO

    def alternar(self):
        if self.estado == SONANDO:
            self.pausar()
            return False
        return self.reproducir()

    def ir_a(self, seg):
        """Mueve la posición; si estaba sonando, sigue sonando desde ahí."""
        with self._candado:
            sonaba = self.estado == SONANDO
            self._pos = self._acotar(seg)
            if sonaba:
                self._cortar()
                self._reintentos = 0
                return self._arrancar()
            if self.estado in (DETENIDO, ERROR):
                self.estado = PAUSADO if self._pos > 0 else DETENIDO
            return True

    def saltar(self, delta):
        return self.ir_a(self.posicion() + float(delta))

    def fijar_velocidad(self, v):
        v = float(v)
        if v not in VELOCIDADES:
            v = 1.0
        with self._candado:
            if v == self.velocidad:
                return
            sonaba = self.estado == SONANDO
            if sonaba:
                self._pos = self.posicion()
                self._cortar()
            self.velocidad = v
            if sonaba:
                self._arrancar()

    def detener(self):
        """Corta y vuelve al principio."""
        with self._candado:
            self._cortar()
            self._pos = 0.0
            self.estado = DETENIDO

    def cerrar(self):
        with self._candado:
            if self.estado == SONANDO:
                self._pos = self.posicion()
                self.estado = PAUSADO
            self._cortar()
            self.fuente.cerrar()

    # ---- por dentro

    def _acotar(self, seg):
        try:
            seg = float(seg)
        except (TypeError, ValueError):
            seg = 0.0
        return max(0.0, min(seg, self.duracion))

    def _avisar(self, motivo):
        fn = self._al_cambiar
        if fn is not None:
            try:
                fn(motivo)
            except Exception:
                pass

    def _cortar(self):
        s, self._ses = self._ses, None
        if s is None:
            return
        s.parar.set()
        if s.modo != "tubo" and s.hilo is not None and s.hilo is not threading.current_thread():
            s.hilo.join(timeout=2.0)      # que no lance pw-cat justo después de cortar
        p = s.proc
        with s.candado:
            if s.wfd is not None:
                try:
                    os.close(s.wfd)
                except OSError:
                    pass
                s.wfd = None
        if p is not None:
            try:
                os.killpg(p.pid, signal.SIGTERM)
            except OSError:
                try:
                    p.terminate()
                except OSError:
                    pass
            try:
                p.wait(timeout=1.5)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except OSError:
                    pass
                try:
                    p.wait(timeout=1.5)
                except subprocess.TimeoutExpired:
                    pass
        self._soltar(s)

    def _soltar(self, s):
        if s.archivo is not None:
            try:
                os.unlink(s.archivo)
            except OSError:
                pass
            s.archivo = None
        try:
            if int(pid_path().read_text().strip()) == (s.proc.pid if s.proc else -1):
                pid_path().unlink()
        except (OSError, ValueError):
            pass

    def _arrancar(self):
        prog = programa()
        if not prog:
            self.estado, self.error = ERROR, "sin_programa"
            return False
        if self.duracion <= 0:
            self.estado, self.error = ERROR, "roto"
            return False
        s = _Sesion(self._pos, self.velocidad, modo_de(prog))
        self.error = ""
        try:
            if s.modo == "tubo":
                self._lanzar(s, prog)
        except OSError:
            self.estado, self.error = ERROR, "no_arranca"
            return False
        self._ses = s
        self.estado = SONANDO
        s.hilo = threading.Thread(target=self._alimentar, args=(s, prog), daemon=True)
        s.hilo.start()
        return True

    def _lanzar(self, s, prog):
        cmd = _cmd(prog, s.modo, self.rate, s.archivo)
        if s.modo != "tubo":
            cmd = ["sh", "-c", _VIGIA, "sh"] + cmd
        s.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL, start_new_session=True)
        s.wfd = os.dup(s.proc.stdin.fileno())
        s.proc.stdin.close()
        try:    # tubo corto: si Lexa muere, lo que queda por sonar es medio segundo, no dos
            fcntl.fcntl(s.wfd, fcntl.F_SETPIPE_SZ, TUBO_BYTES)
        except (OSError, AttributeError):
            pass
        s.t0 = self._reloj()
        try:
            d = pid_path().parent
            d.mkdir(parents=True, exist_ok=True)
            pid_path().write_text(str(s.proc.pid))
        except OSError:
            pass

    def _trozos(self, s):
        """Audio listo para sonar, de a tramos, desde s.desde y a la velocidad de la sesión."""
        frame = int(round(s.desde * self.rate))
        paso = max(1, int(TROZO_S * self.rate))
        est = Estirador(s.vel) if abs(s.vel - 1.0) > 1e-6 else None
        fuente = Fuente(self.fuente.pistas, self.rate)      # lectura propia de este hilo
        try:
            while not s.parar.is_set():
                dato = fuente.leer(frame, paso)
                if not dato:
                    break
                frame += len(dato) // ANCHO
                if est is not None:
                    dato = est.pasar(dato)
                if dato:
                    yield dato
            if est is not None and not s.parar.is_set():
                cola = est.terminar()
                if cola:
                    yield cola
        finally:
            fuente.cerrar()

    def _alimentar(self, s, prog):
        try:
            if s.modo == "tubo":
                self._alimentar_tubo(s)
            else:
                self._alimentar_archivo(s, prog)
        except Exception:
            pass
        self._al_terminar(s)

    def _alimentar_tubo(self, s):
        try:
            for dato in self._trozos(s):
                vista = memoryview(dato)
                while vista and not s.parar.is_set():
                    fd = s.wfd
                    if fd is None:
                        return
                    n = os.write(fd, vista)
                    s.escritos += n
                    vista = vista[n:]
            # Lo que quedó en el tubo todavía tiene que sonar: se espera a que pw-cat lo lea.
            while not s.parar.is_set() and s.proc.poll() is None:
                with s.candado:
                    if s.wfd is None:
                        return
                    pend = struct.unpack("i", fcntl.ioctl(s.wfd, termios.FIONREAD, b"\0\0\0\0"))[0]
                if pend <= 0:
                    break
                time.sleep(0.03)
        except OSError:
            pass                      # pw-cat se fue: lo decide _al_terminar
        finally:
            if not s.parar.is_set():
                with s.candado:
                    if s.wfd is not None:
                        try:
                            pend = struct.unpack("i", fcntl.ioctl(s.wfd, termios.FIONREAD, b"\0\0\0\0"))[0]
                        except OSError:
                            pend = 0
                        s.leidos_fin = max(0, s.escritos - pend)
                        try:
                            os.close(s.wfd)
                        except OSError:
                            pass
                        s.wfd = None

    def _alimentar_archivo(self, s, prog):
        d = carpeta_temporal()
        d.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(d, 0o700)
        except OSError:
            pass
        s.archivo = str(d / f"{os.getpid()}-{id(s):x}.wav")
        quedan = max(0, self.fuente.frames - int(round(s.desde * self.rate)))
        total = int(quedan / s.vel) + (Estirador.H * 4 if abs(s.vel - 1.0) > 1e-6 else 0)
        bps = float(ANCHO * self.rate)
        fd = os.open(s.archivo, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            os.write(fd, _cabecera_wav(total, self.rate))
            for dato in self._trozos(s):
                if s.parar.is_set():
                    return
                os.write(fd, dato)
                s.escritos += len(dato)
                if s.proc is None and s.escritos / bps >= 1.5:
                    self._lanzar(s, prog)
                    s.t0 = self._reloj()
                # Sin apuro: alcanza con ir medio minuto por delante de lo que suena.
                while (s.proc is not None and not s.parar.is_set() and s.proc.poll() is None
                       and s.escritos / bps - (self._reloj() - s.t0) > ADELANTO_ARCHIVO_S):
                    time.sleep(0.2)
        finally:
            os.close(fd)
        if s.parar.is_set():
            return
        if s.proc is None:
            self._lanzar(s, prog)

    def _al_terminar(self, s):
        """El hilo terminó de entregar: espera a pw-cat y decide cómo quedó."""
        rc = None
        if s.proc is not None and not s.parar.is_set():
            try:
                rc = s.proc.wait()
            except Exception:
                rc = None
        motivo = None
        with self._candado:
            if self._ses is not s or s.parar.is_set():
                return                      # lo cortó una orden: ya está resuelto
            s.t_fin = self._reloj()
            pos = self._pos_sesion(s)
            entregado = s.escritos / float(ANCHO * self.rate) * s.vel
            completo = s.desde + entregado >= self.duracion - 0.3
            if s.modo == "tubo":
                oyo = (s.leidos_fin if s.leidos_fin is not None else 0) > 0
                llego = s.leidos_fin is not None and s.leidos_fin >= s.escritos
            else:
                oyo = s.t0 is not None and (s.t_fin - s.t0) > 0.5
                llego = pos >= self.duracion - 0.5
            self._ses = None
            self._soltar(s)
            with s.candado:
                if s.wfd is not None:
                    try:
                        os.close(s.wfd)
                    except OSError:
                        pass
                    s.wfd = None
            matado = rc is not None and (rc < 0 or rc in (130, 137, 143))     # una señal, no un fallo
            if s.proc is None or (rc not in (0, None) and not oyo and not matado):
                self.estado, self.error = ERROR, "no_arranca"
                motivo = "error"
            elif completo and llego and rc == 0:
                self._pos = self.duracion
                self.estado = DETENIDO
                motivo = "fin"
            elif s.modo != "tubo" and rc == 0 and self._reintentos < 3:
                # pw-cat alcanzó al que escribía el archivo: sigue desde donde quedó.
                self._reintentos += 1
                self._pos = pos
                if self._arrancar():
                    return
                motivo = "error"
            else:
                self._pos = pos               # lo cortaron de afuera (empezó una grabación, mataron el proceso)
                self.estado = PAUSADO
                motivo = "cortado"
        if motivo:
            self._avisar(motivo)
