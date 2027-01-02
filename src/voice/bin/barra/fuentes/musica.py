"""Música (Spotify por MPRIS): UN proceso `playerctl -p spotify --follow metadata --format ...` que emite una línea por
cada cambio (pausa, tema nuevo, volumen). Sin consultas repetidas: la posición viene en la misma línea ({{position}}) y
entre eventos se interpola con el reloj monotónico. La carátula (mpris:artUrl) se baja UNA vez en un hilo a
~/.cache/lexa/caratulas/<sha1 de la url>.jpg; mientras no llega (o si falla) va el ícono de la app.
Estado que emite: emitir("musica", dict). Sin GTK."""
import hashlib
import json
import os
import re
import subprocess
import threading
import time
import urllib.parse
import urllib.request

from . import ProcesoVivo, correr, existe

SPOTIFY = "spotify"  # la pestaña Música sigue solo a este, suene lo que suene en el resto de la compu
PLAYER = ""          # "" = cualquier reproductor MPRIS (Spotify, YouTube/Netflix en el navegador...); playerctl elige el activo
SEP = "\t"
FORMATO = SEP.join("{{%s}}" % c for c in ("status", "title", "artist", "mpris:artUrl", "mpris:length", "volume", "position",
                                                       "playerInstance", "xesam:url", "xesam:album", "shuffle", "loop"))


def cmd_leer(player=PLAYER, seguir=False):
    return ["playerctl"] + (["-p", player] if player else []) + (["--follow"] if seguir else []) + ["metadata", "--format", FORMATO]


MAX_TAPA = 3 * 1024 * 1024
TOPE_CACHE = 80                       # carátulas guardadas (las más viejas se borran)
SUBCOMANDOS = ("play", "pause", "next", "prev", "seek", "vol")

AUSENTE = {"presente": False}
LOOPS = ("None", "Playlist", "Track")
TOPE_HISTORIAL = 200
_ID_PISTA = re.compile(r"(?:open\.spotify\.com/(?:intl-[a-z-]+/)?track/|spotify:track:|/com/spotify/track/)([A-Za-z0-9]{22})(?![A-Za-z0-9])")


def spotify_abierto(player=PLAYER):
    """Hay algún reproductor abierto (o ese) aunque no haya nada cargado (entonces el --follow no emite nada)."""
    try:
        lista = subprocess.run(["playerctl", "-l"], capture_output=True, text=True, timeout=3).stdout.split()
        return any(not player or j.split(".")[0] == player for j in lista)
    except (OSError, subprocess.SubprocessError):
        return False


NAVEGADORES = ("firefox", "librewolf", "chromium", "chrome", "brave", "vivaldi", "opera", "msedge", "zen")
_NOMBRES = {"firefox": "Firefox", "librewolf": "LibreWolf", "chromium": "Chromium", "chrome": "Google Chrome", "msedge": "Edge", "vlc": "VLC",
            "mpv": "mpv"}
_POR_URL = (("music.youtube.com", "YouTube Music"), ("youtube.com", "YouTube"), ("youtu.be", "YouTube"), ("netflix.com", "Netflix"),
            ("spotify.com", "Spotify"), ("soundcloud.com", "SoundCloud"), ("twitch.tv", "Twitch"), ("primevideo.com", "Prime Video"),
            ("disneyplus.com", "Disney+"), ("music.apple.com", "Apple Music"))
_SITIOS = "|".join(re.escape(n) for n in sorted({n for _, n in _POR_URL}, key=len, reverse=True))
_AL_FINAL = re.compile(r"^(?:(.+?)\s*[-–—|·]\s*)?(%s)$" % _SITIOS, re.I)        # «Un video - YouTube», «Netflix»
_AL_INICIO = re.compile(r"^(%s)\s*[:|]\s*(.+)$" % _SITIOS, re.I)                # «Prime Video: Una serie»


def _procesos():
    out = set()
    for p in os.listdir("/proc"):
        if p.isdigit():
            try:
                with open(f"/proc/{p}/comm") as f:
                    out.add(f.read().strip().lower())
            except OSError:
                pass
    return out


_CUAL = [0.0, ""]


def nombre_app(player):
    """Nombre legible del reproductor MPRIS. Firefox y LibreWolf se anuncian igual: decide el que está abierto."""
    base = (player or "").strip().split(".")[0].lower()
    if base == "firefox":
        if not _CUAL[1] or time.monotonic() - _CUAL[0] > 60:
            abiertos = {n for n in _procesos() if n in ("firefox", "librewolf")}
            _CUAL[:] = [time.monotonic(), "Navegador" if len(abiertos) > 1 else _NOMBRES[(abiertos or {"firefox"}).pop()]]
        return _CUAL[1]
    return _NOMBRES.get(base, base.capitalize() or "Música")


def sitio(url, titulo=""):
    """(sitio, título sin el nombre del sitio) de lo que suena en un navegador: por la URL o, si no la da, por el título
    de la pestaña («Un video - YouTube»). ("", título) si no se sabe."""
    u, titulo = (url or "").lower(), (titulo or "").strip()
    nombre = next((n for clave, n in _POR_URL if clave in u), "")
    a, b = _AL_FINAL.match(titulo), _AL_INICIO.match(titulo)
    dicho, resto = (a.group(2), a.group(1)) if a else (b.group(1), b.group(2)) if b else ("", "")
    if dicho:
        dicho = next(n for _, n in _POR_URL if n.lower() == dicho.lower())
        if not nombre or nombre == dicho:
            return dicho, (resto or titulo).strip()
    return nombre, titulo


def _num(s, defecto=0.0):
    try:
        return float(str(s).strip())
    except ValueError:
        return defecto


def parsear_linea(linea, ahora=None):
    """Una línea del --follow -> dict de estado, o None si Spotify no está (línea vacía, sin campos, Stopped).
    length y position vienen en microsegundos; volume en 0..1."""
    if not linea or not linea.strip():
        return None
    p = linea.split(SEP)
    if len(p) < 5:
        return None
    status = p[0].strip()
    titulo = p[1].strip()
    if status not in ("Playing", "Paused") or not titulo:
        return None
    campo = lambda i: p[i].strip() if len(p) > i else ""
    # shuffle/loop: None si el reproductor no los da (entonces el menú esconde esos controles)
    mezcla = {"true": True, "false": False}.get(campo(10).lower())
    jugador = campo(7)
    web = jugador.split(".")[0].lower() in NAVEGADORES
    app = nombre_app(jugador)
    lugar, titulo = sitio(campo(8), titulo) if web else ("", titulo)
    return {
        "url": campo(8), "album": campo(9), "shuffle": mezcla, "loop": campo(11) if campo(11) in LOOPS else None,
        "presente": True, "estado": status, "sonando": status == "Playing",
        "titulo": titulo, "artista": p[2].strip(), "art": p[3].strip(),
        "dur": max(0.0, _num(p[4]) / 1e6),
        # los navegadores contestan un volumen fijo que no se puede mover: sin control de volumen
        "vol": int(round(max(0.0, min(1.0, _num(p[5], 1.0))) * 100)) if campo(5) and not web else None,
        "pos": max(0.0, _num(p[6]) / 1e6) if len(p) > 6 else 0.0,
        "t0": time.monotonic() if ahora is None else ahora,
        "player": jugador, "app": app, "fuente": lugar or app,          # fuente: el sitio (Netflix) o, si no se sabe, la app
    }


# ------------------------------------------------------------------ historial local ("Escuchado hace poco")
def ruta_historial(env=None):
    env = os.environ if env is None else env
    if env.get("LEXA_MUSICA_HISTORIAL"):
        return env["LEXA_MUSICA_HISTORIAL"]
    base = env.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    return os.path.join(base, "voz", "musica-historial.jsonl")


def id_pista(url):
    """Id de 22 caracteres de una pista de Spotify, o "": lo único que llega a `playerctl open`."""
    r = _ID_PISTA.search(str(url or ""))
    return r.group(1) if r else ""


_HIST = {}           # ruta -> ((mtime_ns, tamaño), entradas): el menú lo pide seguido y casi nunca cambia


def leer_historial(env=None):
    ruta = ruta_historial(env)
    try:
        st = os.stat(ruta)
        marca = (st.st_mtime_ns, st.st_size)
        if _HIST.get(ruta, (None,))[0] == marca:
            return list(_HIST[ruta][1])
        with open(ruta, encoding="utf-8", errors="replace") as f:
            lineas = f.read().splitlines()[-TOPE_HISTORIAL:]
    except OSError:
        return []
    out = []
    for ln in lineas:
        try:
            e = json.loads(ln)
            if isinstance(e, dict) and e.get("titulo") and isinstance(e.get("ts"), (int, float)):
                out.append(e)
        except ValueError:
            pass
    _HIST[ruta] = (marca, out)
    return list(out)


def anotar_historial(m, env=None, ts=None):
    """Una línea por tema nuevo de Spotify que suena (ni pausas, ni anuncios, ni videos del navegador). 0600, tope 200."""
    if not m.get("sonando") or m.get("fuente") != "Spotify" or "/ad/" in m.get("url", ""):
        return False
    h = leer_historial(env)
    if h and (h[-1].get("titulo"), h[-1].get("artista")) == (m.get("titulo"), m.get("artista")):
        return False
    h.append({"ts": int(time.time() if ts is None else ts), "titulo": m.get("titulo", ""), "artista": m.get("artista", ""),
              "album": m.get("album", ""), "url": m.get("url", ""), "arte": m.get("art", ""), "dur": int(m.get("dur") or 0)})
    ruta = ruta_historial(env)
    tmp = ruta + f".{os.getpid()}.tmp"
    try:
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            f.writelines(json.dumps(e, ensure_ascii=False) + "\n" for e in h[-TOPE_HISTORIAL:])
        os.replace(tmp, ruta)
    except OSError:
        return False
    return True


def recientes(actual=None, n=3, env=None):
    """Los últimos `n` temas distintos, del más nuevo al más viejo, sin el que está sonando."""
    vistos = {((actual or {}).get("titulo"), (actual or {}).get("artista"))}
    out = []
    for e in reversed(leer_historial(env)):
        k = (e.get("titulo"), e.get("artista"))
        if k in vistos:
            continue
        vistos.add(k)
        out.append({"titulo": e.get("titulo", ""), "artista": e.get("artista", ""), "album": e.get("album", ""), "url": e.get("url", ""),
                    "arte": e.get("arte", ""), "tapa": tapa_en_cache(e.get("arte", ""), env)})
        if len(out) >= n:
            break
    return out


def posicion(m, ahora=None):
    """Posición actual en segundos: la del último evento + el tiempo transcurrido si está sonando (tope: duración)."""
    p = float(m.get("pos") or 0.0)
    if m.get("sonando") and m.get("t0") is not None:
        p += (time.monotonic() if ahora is None else ahora) - m["t0"]
    d = float(m.get("dur") or 0.0)
    return max(0.0, min(p, d) if d > 0 else p)


def fmt_tiempo(seg):
    s = max(0, int(seg))
    h, r = divmod(s, 3600)
    return f"{h}:{r // 60:02d}:{r % 60:02d}" if h else f"{r // 60}:{r % 60:02d}"


def comando(sub, n=None, player=None):
    """Orden de playerctl para un subcomando de `voz-barra-ctl musica`. ValueError si no es válido.
    `player` = instancia MPRIS del que se muestra (si no, el que playerctl considere activo)."""
    jugador = player or PLAYER
    base = ["playerctl"] + (["-p", jugador] if jugador else [])
    if sub in ("play", "pause", "next"):
        if n is not None:
            raise ValueError(f"{sub} no lleva valor")
        return base + [sub]
    if sub == "prev":
        if n is not None:
            raise ValueError("prev no lleva valor")
        return base + ["previous"]
    if sub == "seek":
        if n is None or n < 0 or n > 86400:
            raise ValueError("seek <segundos 0..86400>")
        return base + ["position", f"{float(n):.2f}".rstrip("0").rstrip(".")]
    if sub == "vol":
        if n is None or not 0 <= n <= 100:
            raise ValueError("vol <0..100>")
        return base + ["volume", f"{n / 100:.2f}"]
    raise ValueError("musica <" + "|".join(SUBCOMANDOS) + ">")


# ------------------------------------------------------------------ carátulas
def dir_caratulas(env=None):
    env = os.environ if env is None else env
    base = env.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    return os.path.join(base, "lexa", "caratulas")


def ruta_tapa(url, env=None):
    return os.path.join(dir_caratulas(env), hashlib.sha1(url.encode("utf-8")).hexdigest() + ".jpg")


def url_valida(url):
    return urllib.parse.urlparse(url or "").scheme in ("http", "https", "file")


def podar(carpeta, tope=TOPE_CACHE):
    try:
        fs = sorted((os.path.join(carpeta, f) for f in os.listdir(carpeta)), key=os.path.getmtime)
        for f in fs[:-tope] if len(fs) > tope else []:
            os.unlink(f)
    except OSError:
        pass


def bajar_tapa(url, env=None, timeout=6):
    """Devuelve la ruta local de la carátula (la baja si no está en caché) o '' si falla. Nunca lanza excepción.
    file:// se copia (así el menú siempre lee de la caché). Tope de 3 MiB; escritura atómica."""
    if not url_valida(url):
        return ""
    dest = ruta_tapa(url, env)
    if os.path.isfile(dest) and os.path.getsize(dest) > 0:
        return dest
    try:
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))      # sin proxies: la url es de CDN o local
        with op.open(urllib.request.Request(url, headers={"User-Agent": "lexa-barra"}), timeout=timeout) as r:
            datos = r.read(MAX_TAPA + 1)
        if not datos or len(datos) > MAX_TAPA:
            return ""
        tmp = dest + f".{os.getpid()}.tmp"
        with open(tmp, "wb") as f:
            f.write(datos)
        os.replace(tmp, dest)
        podar(os.path.dirname(dest))
        return dest
    except (OSError, ValueError):
        return ""


def tapa_en_cache(url, env=None):
    if not url_valida(url):
        return ""
    r = ruta_tapa(url, env)
    return r if os.path.isfile(r) and os.path.getsize(r) > 0 else ""


# ------------------------------------------------------------------ lectura única (al abrir el menú)
def jugador_activo(correr_=correr):
    """Instancia MPRIS que está sonando (Playing); si ninguna suena, "" (que playerctl elija)."""
    try:
        lista = [x for x in (correr_(["playerctl", "-l"]) or "").split() if x]
        for j in lista:
            if (correr_(["playerctl", "-p", j, "status"]) or "").strip() == "Playing":
                return j
        return ""
    except Exception:
        return ""


def leer_una_vez(correr_=correr, player=PLAYER):
    """Una consulta: estado completo ahora (se usa al abrir el menú: es la única que no viene del --follow).
    Con `player`, solo ese; si no, el que suena, no el primero de la lista (una pestaña pausada del navegador)."""
    j = player or (jugador_activo(correr_) if correr_ is correr else "")
    return parsear_linea((correr_(cmd_leer(j)) or "").strip("\n"))


class Musica:
    """Escucha el --follow y avisa por emitir(clave, estado). `bajar(url)` y `reloj` son inyectables (pruebas).
    Hay dos: «musica», lo que suene (el botón de arriba), y «spotify», solo Spotify (la pestaña Música)."""

    def __init__(self, emitir, bajar=bajar_tapa, reloj=time.monotonic, hilo=True, player=PLAYER, clave="musica"):
        self.player, self.clave = player, clave
        self.emitir, self.bajar, self.reloj, self.hilo = emitir, bajar, reloj, hilo
        self.actual, self.proc, self._l, self._bajando = dict(AUSENTE), None, threading.Lock(), set()

    def iniciar(self):
        if not existe("playerctl"):
            self.emitir(self.clave, dict(AUSENTE))
            return
        self.proc = ProcesoVivo(cmd_leer(self.player, seguir=True), self.al_linea, "playerctl-" + self.clave)
        self.proc.start()
        if self.hilo:
            threading.Thread(target=self._vigilar, daemon=True, name="vigia-" + self.clave).start()

    def _vigilar(self, cada=20):
        """Si hay un reproductor MPRIS vivo pero la barra no lo ve (el --follow quedó pegado a una instancia que murió,
        por ejemplo tras un crash de Spotify), reinicia el --follow. Sin esto el chip de música no vuelve nunca."""
        while True:
            time.sleep(cada)
            try:
                hay = spotify_abierto(self.player)
                with self._l:
                    visto = bool(self.actual.get("presente"))
                if hay and not visto:
                    leida = leer_una_vez(player=self.player)
                    if leida:                           # playerctl SÍ ve metadatos y la barra no: reiniciar el seguidor
                        p = getattr(self.proc, "proc", None)
                        if p and p.poll() is None:
                            p.terminate()               # ProcesoVivo lo relanza solo
            except Exception:
                pass

    def parar(self):
        if self.proc:
            self.proc.parar()

    def _refrescar(self):
        """Relee la canción actual tras un cambio de tema (Spotify manda un instante metadatos vacíos) y la publica."""
        try:
            linea = (correr(cmd_leer(self.player or jugador_activo())) or "").strip("\n")
            if parsear_linea(linea) is not None:
                self.al_linea(linea)
        except Exception:
            pass

    def al_linea(self, linea):
        m = parsear_linea(linea, self.reloj())
        if m is None and self.hilo and linea and linea.split(SEP)[0].strip() in ("Playing", "Paused"):
            # Transitorio de cambio de tema (estado válido, título vacío): el chip NO desaparece; se relee en 1,5 s.
            if self.actual.get("presente"):
                t = threading.Timer(1.5, self._refrescar)
                t.daemon = True
                t.start()
                return
        with self._l:
            if (m is not None and not m.get("sonando") and self.actual.get("sonando")
                    and m.get("player") != self.actual.get("player")):
                return                                  # otro reproductor pausado (pestaña del navegador): no tapa al que suena
            if m is None:
                if self.actual.get("presente") and self.clave == "musica":         # diagnóstico: qué línea hizo desaparecer el chip
                    try: open(os.path.expanduser("~/.cache/lexa-musica.log"), "a").write(f"{time.strftime('%F %T')} AUSENTE por: {linea!r}\n")
                    except Exception: pass
                self.actual = dict(AUSENTE)
            else:
                m["tapa"] = ""
                if m["art"]:
                    m["tapa"] = tapa_en_cache(m["art"]) or (self.actual.get("tapa", "") if self.actual.get("art") == m["art"] else "")
                if m["vol"] is None and m["player"] == self.actual.get("player"):
                    m["vol"] = self.actual.get("vol")
                self.actual = m
            pub = dict(self.actual)
        if m is not None and self.clave == SPOTIFY:     # el historial lo lleva una sola de las dos; antes de emitir: el menú abierto ya lo lee al día
            anotar_historial(m)
        self.emitir(self.clave, pub)
        if m is not None and m["art"] and not m["tapa"]:
            self._pedir_tapa(m["art"])

    def _pedir_tapa(self, url):
        if url in self._bajando:
            return
        self._bajando.add(url)

        def tarea():
            ruta = self.bajar(url)
            if not ruta:
                return                              # queda en _bajando: no reintenta en cada evento
            self._bajando.discard(url)
            with self._l:
                if self.actual.get("art") != url:
                    return                          # ya cambió de tema: no pisa
                self.actual = dict(self.actual, tapa=ruta)
                pub = dict(self.actual)
            self.emitir(self.clave, pub)
        if self.hilo:
            threading.Thread(target=tarea, daemon=True, name="tapa").start()
        else:
            tarea()
