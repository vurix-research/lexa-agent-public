"""Detecta que otra app abrió el micrófono (una llamada) y pregunta «¿La grabo?».

NUNCA graba sola: solo arranca si la persona toca «Grabar» en el aviso (aviso_llamada.py).
Sin respuesta, con «Ahora no» o si el aviso falla, no se graba.

Cómo mira: `pactl -f json list source-outputs` (anda con PipeWire y con PulseAudio, en cualquier
escritorio). Es una llamada cuando una app con nombre tiene un stream de entrada conectado a un
micrófono (no al monitor de un parlante) durante ARRANQUE_S segundos.

Navegadores: tomar el micrófono no alcanza (dictarle a Claude, ChatGPT o un audio de WhatsApp también
lo toman). Cuentan como llamada solo si hay una pestaña de reunión a la vista (Meet, Zoom, Teams...) o si
el navegador además está reproduciendo audio (la otra persona), la ventana enfocada no es un chat de IA y no
hay una serie o un video abierto (Netflix, YouTube...).
Ver reuniones_web().

No cuenta: el dictado (hyprwhspr, que se ve como un Python sin nombre), Lexa escuchando o charlando (parec / pw-record de los scripts
voz-*), el propio grabador (pw-record), los nodos de cancelación de eco (lexa_eco_*), medidores de
volumen ni grabadoras comunes. Lista en IGNORADAS y _es_interno().

Dónde vive: un hilo dentro del proceso de Lexa que esté abierto (la ventana, la residente o
`flow-lexa --background`). Un candado en disco deja uno solo mirando. Con Lexa cerrada del todo,
no hay aviso.
"""
import fcntl
import json
import os
import re
import subprocess
import sys
import threading
import time

from flow_lexa import ajustes
from flow_lexa.paths import es_test, runtime_dir

ARRANQUE_S = 4.0      # el micrófono tiene que seguir tomado este rato: descarta pruebas y permisos fugaces
FIN_S = 120.0         # sin micrófono este rato = la llamada terminó (silenciar o cambiar de dispositivo no llega)
INTERVALO_S = 3.0
AVISO_DURA_S = 30     # el aviso se va solo; sin respuesta no se graba

# Programas que abren el micrófono y no son una llamada. Se comparan en minúsculas con el binario y el nombre.
IGNORADAS = frozenset((
    # grabadoras y herramientas de audio (acá caen el grabador de Lexa y los scripts voz-*)
    "pw-record", "pw-cat", "pw-loopback", "parec", "pacat", "parecord", "arecord", "ffmpeg", "sox", "rec",
    "obs", "audacity", "ardour", "reaper", "gnome-sound-recorder", "simplescreenrecorder", "wf-recorder",
    "gpu-screen-recorder", "kooha",
    # dictado y reconocimiento de voz
    "hyprwhspr", "whisper", "nerd-dictation", "vosk", "speech-dispatcher",
    # mezcladores, medidores y el propio escritorio
    "pavucontrol", "pavucontrol-qt", "pwvucontrol", "easyeffects", "noisetorch", "cava", "helvum",
    "qpwgraph", "carla", "wireplumber", "pipewire", "gnome-shell", "gnome-control-center",
    "gnome-settings-daemon", "plasmashell", "kmix", "systemsettings", "kwin_wayland", "quickshell",
    "noctalia", "waybar", "xdg-desktop-portal",
    # Lexa y apps de escritorio de asistentes (dictarles no es una llamada)
    "lexa", "flow-lexa", "claude", "chatgpt",
))

# Claves de navegador: con ellos el micrófono solo no alcanza para decir «llamada» (ver reuniones_web).
NAVEGADORES = frozenset((
    "firefox", "firefox-bin", "librewolf", "zen", "zen-bin", "chrome", "google-chrome", "chromium",
    "brave", "brave-browser", "msedge", "vivaldi-bin", "opera", "epiphany",
))
# Título de pestaña (el de la ventana del navegador) que delata una reunión.
_REUNION = re.compile(r"(^|\s)meet\s*[-–—:]|google meet|\bzoom\b|microsoft teams|\bteams\b|jitsi|webex|"
                      r"whereby|goto ?meeting|\bhuddle\b|discord|slack|skype|facetime|bluejeans|ringcentral|dialpad|"
                      r"zoho meeting|streamyard|riverside|livestorm|gather\.town|vdo\.ninja|\bjami\b", re.I)
# Chats de IA: dictarles o hablarles en modo voz no es una reunión.
_IA = re.compile(r"\bclaude\b|chatgpt|\bgemini\b|perplexity|\bgrok\b|copilot|notebooklm", re.I)

# Series, películas y videos: lo que suena es el video, no otra persona.
_VIDEO = re.compile(r"\bnetflix\b|youtube|prime video|disney\s?\+|\b(hbo )?max\b|\bhulu\b|\btwitch\b|crunchyroll|"
                    r"paramount\+|peacock|apple tv|\bplex\b|jellyfin|\bvimeo\b|\bmubi\b|\bflow tv\b", re.I)

# Rastros en la línea de comandos del proceso dueño del stream: dictado, voz de Lexa, grabador.
_INTERNOS = ("hyprwhspr", "voz-", "voz_", "flow-lexa", "flow_lexa", "voz-lexa")

NOMBRES = {
    "zoom": "Zoom", "zoom.real": "Zoom", "discord": "Discord", "vesktop": "Discord", "webcord": "Discord",
    "legcord": "Discord", "armcord": "Discord", "teams": "Teams", "teams-for-linux": "Teams",
    "slack": "Slack", "skypeforlinux": "Skype", "telegram-desktop": "Telegram", "telegram": "Telegram",
    "signal-desktop": "Signal", "whatsapp": "WhatsApp", "element-desktop": "Element", "jitsi-meet": "Jitsi",
    "webex": "Webex", "linphone": "Linphone", "mumble": "Mumble", "teamspeak": "TeamSpeak",
    "firefox": "Firefox", "firefox-bin": "Firefox", "librewolf": "LibreWolf", "zen": "Zen", "zen-bin": "Zen",
    "chrome": "Google Chrome", "google-chrome": "Google Chrome", "chromium": "Chromium",
    "brave": "Brave", "brave-browser": "Brave", "msedge": "Microsoft Edge", "vivaldi-bin": "Vivaldi",
    "opera": "Opera", "epiphany": "Web",
}

# Nombres que pone la biblioteca de audio y no dicen qué app es: ahí vale el binario.
_GENERICOS = re.compile(r"^(chromium( input)?|webrtc voiceengine|electron|pipewire alsa.*|alsa plug-in.*|"
                        r"python[\d.]*|node|java|wine.*|.*\.exe)$", re.I)
_INTERPRETE = re.compile(r"python[\d.]*|perl|ruby|bash|sh|node")
_ALSA = re.compile(r"^(?:pipewire alsa|alsa plug-in) \[(.+)\]$", re.I)


def activo(path=None):
    """Interruptor general. Prendido por defecto; apagado no se mira el micrófono."""
    env = os.environ.get("FLOW_LEXA_AVISO_LLAMADA")
    v = env if env is not None else (ajustes.leer("aviso_llamada", "1", path=path) or "1")
    return str(v).strip().lower() not in ("0", "false", "no", "off")


def silenciadas(path=None):
    """Apps para las que no se pregunta más: lista de {clave, nombre}."""
    try:
        d = json.loads(ajustes.leer("aviso_llamada_silenciadas", "[]", path=path) or "[]")
    except (ValueError, TypeError):
        return []
    out, vistas = [], set()
    for x in d if isinstance(d, list) else []:
        if isinstance(x, dict) and x.get("clave") and x["clave"] not in vistas:
            vistas.add(str(x["clave"]))
            out.append({"clave": str(x["clave"]), "nombre": str(x.get("nombre") or x["clave"])})
    return out


def silenciar(clave, nombre="", path=None):
    clave = str(clave or "").strip().lower()
    if not clave:
        return silenciadas(path=path)
    lista = [x for x in silenciadas(path=path) if x["clave"] != clave]
    lista.append({"clave": clave, "nombre": str(nombre or clave)})
    ajustes.guardar("aviso_llamada_silenciadas", json.dumps(lista, ensure_ascii=False), path=path)
    return lista


def volver_a_preguntar(clave, path=None):
    clave = str(clave or "").strip().lower()
    lista = [x for x in silenciadas(path=path) if x["clave"] != clave]
    ajustes.guardar("aviso_llamada_silenciadas", json.dumps(lista, ensure_ascii=False), path=path)
    return lista


def _cmdline(pid):
    try:
        with open(f"/proc/{int(pid)}/cmdline", "rb") as f:
            return f.read().replace(b"\x00", b" ").decode("utf-8", "replace")
    except (OSError, ValueError, TypeError):
        return ""


def _base(v):
    return os.path.basename(str(v or "").strip()).lower()


def _es_interno(props, cmdline):
    """Dictado, voz de Lexa o el grabador, por el proceso que abrió el stream."""
    cmd = (cmdline or "").lower()
    return any(r in cmd for r in _INTERNOS)


def identificar(props):
    """(clave, nombre) de la app dueña del stream, o None si no tiene nombre con el que preguntar."""
    nombre = str(props.get("application.name") or "").strip()
    binario = _base(props.get("application.process.binary"))
    m = _ALSA.match(nombre)
    if m and not binario:
        binario = _base(m.group(1))
    if binario and re.fullmatch(r"python[\d.]*|electron\d*|node|java|wine.*-preloader", binario) and nombre \
            and not _GENERICOS.match(nombre):
        binario = ""
    if nombre.lower().endswith(" input"):       # Chromium y derivados: «Google Chrome input»
        nombre = nombre[:-6].strip()
    if binario and (not nombre or _GENERICOS.match(nombre) or binario in NOMBRES):
        clave = binario
    elif nombre:
        clave = nombre.lower()
    else:
        return None
    if clave in NOMBRES:
        return clave, NOMBRES[clave]
    visible = nombre if nombre and not _GENERICOS.match(nombre) else clave
    return clave, (visible if visible != visible.lower() else visible.capitalize())


def _es_monitor(fuente):
    """La «fuente» es lo que suena por un parlante, no un micrófono."""
    if not isinstance(fuente, dict):
        return False
    p = fuente.get("properties") or {}
    return (str(fuente.get("name") or "").endswith(".monitor")
            or str(p.get("device.class") or "") == "monitor")


def _si(v):
    return str(v or "").strip().lower() in ("true", "1", "yes")


def apps_con_microfono(salidas, fuentes=None, cmdline=_cmdline):
    """De la salida de pactl, las apps que están en una llamada: [{clave, nombre, activa}].

    salidas: `pactl -f json list source-outputs`. fuentes: `pactl -f json list sources` (para saber
    cuáles son monitores). `activa` es False si el stream está en pausa (cuenta como presente, no como inicio).
    """
    por_id = {}
    for f in fuentes or []:
        if isinstance(f, dict) and "index" in f:
            por_id[f["index"]] = f
    apps = {}
    for s in salidas or []:
        if not isinstance(s, dict):
            continue
        p = s.get("properties") or {}
        if not isinstance(p, dict):
            continue
        # Enchufes del propio sistema de audio: cancelación de eco, filtros, loopbacks, medidores.
        if p.get("node.link-group") or _si(p.get("node.virtual")) or _si(p.get("stream.monitor")) \
                or _si(p.get("stream.capture.sink")) or _si(p.get("resample.peaks")):
            continue
        if str(p.get("node.name") or "").startswith("lexa_"):
            continue
        if str(p.get("media.name") or "").lower() in ("peak detect", "peak-detect"):
            continue
        if _es_monitor(por_id.get(s.get("source"))):
            continue
        quien = identificar(p)
        if quien is None:
            continue
        clave, nombre = quien
        nombres = {clave, _base(p.get("application.process.binary")),
                   str(p.get("application.name") or "").strip().lower()}
        if nombres & IGNORADAS:
            continue
        # Visto en vivo: el dictado (hyprwhspr) aparece como «PipeWire ALSA [python3.14]», sin binario ni
        # proceso. Un intérprete pelado no dice qué app es, así que no se pregunta por él.
        if _INTERPRETE.fullmatch(clave):
            continue
        pid = p.get("application.process.id")
        if pid and _es_interno(p, cmdline(pid)):
            continue
        a = apps.setdefault(clave, {"clave": clave, "nombre": nombre, "activa": False})
        if not s.get("corked"):
            a["activa"] = True
    return list(apps.values())


def apps_reproduciendo(entradas):
    """De `pactl -f json list sink-inputs`, las claves de apps que están sonando (no en pausa)."""
    out = set()
    for s in entradas or []:
        if not isinstance(s, dict) or s.get("corked"):
            continue
        p = s.get("properties") or {}
        quien = identificar(p) if isinstance(p, dict) else None
        if quien:
            out.add(quien[0])
    return out


def _es_ventana_navegador(clase, titulo):
    c = (clase or "").lower()
    t = (titulo or "").lower()
    return any(n in c for n in NAVEGADORES) or any(
        t.endswith(n.lower()) for n in ("Google Chrome", "Chromium", "Brave", "Mozilla Firefox", "LibreWolf",
                                        "Zen Browser", "Microsoft Edge", "Vivaldi", "Opera"))


def reuniones_web(apps, sonando, ventanas):
    """Deja de `apps` los navegadores que no están en una reunión; las apps nativas pasan igual.

    sonando: claves con audio saliendo (apps_reproduciendo). ventanas: [{clase, titulo, enfocada}] de las
    ventanas abiertas; vacía si el escritorio no lo dice (entonces decide solo el audio).
    """
    webs = [v for v in ventanas or [] if _es_ventana_navegador(v.get("clase"), v.get("titulo"))]
    hay_reunion = any(_REUNION.search(v.get("titulo") or "") for v in webs)
    hay_video = any(_VIDEO.search(v.get("titulo") or "") for v in webs)
    enfocada_ia = any(v.get("enfocada") and _IA.search(v.get("titulo") or "") for v in webs)
    out = []
    for a in apps or []:
        if a["clave"] not in NAVEGADORES:
            out.append(a)
        elif hay_reunion or (a["clave"] in sonando and not enfocada_ia and not hay_video):
            out.append(a)
    return out


def _ventanas():
    """Ventanas abiertas según Hyprland. Otro escritorio o falla: lista vacía."""
    cmd = [os.environ.get("FLOW_LEXA_HYPRCTL") or "hyprctl", "clients", "-j"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=2, check=False)
        d = json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else []
    except (OSError, subprocess.SubprocessError, ValueError):
        return []
    return [{"clase": str(c.get("class") or ""), "titulo": str(c.get("title") or ""),
             "enfocada": c.get("focusHistoryID") == 0} for c in d if isinstance(c, dict)]


def _pactl(*args):
    cmd = [os.environ.get("FLOW_LEXA_PACTL") or "pactl", "-f", "json", *args]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=3, check=False)
        return json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def leer_apps():
    """Apps en llamada ahora. None si no se pudo preguntar al sistema de audio."""
    salidas = _pactl("list", "source-outputs")
    if salidas is None:
        return None
    if not salidas:
        return []
    if not apps_con_microfono(salidas):       # nada parece una llamada: no hace falta mirar las fuentes
        return []
    apps = apps_con_microfono(salidas, _pactl("list", "sources") or [])
    if not any(a["clave"] in NAVEGADORES for a in apps):
        return apps
    return reuniones_web(apps, apps_reproduciendo(_pactl("list", "sink-inputs") or []), _ventanas())


class Vigia:
    """Decide cuándo preguntar. Sin efectos: recibe lo que se ve y devuelve a quién preguntar (o None).

    Una pregunta por llamada y por app: no insiste mientras la app siga con el micrófono ni si lo suelta
    menos de `fin_s` segundos. Si ya se está grabando, o hay un aviso en pantalla, no pregunta.
    """

    def __init__(self, reloj=time.monotonic, arranque_s=ARRANQUE_S, fin_s=FIN_S):
        self._reloj = reloj
        self.arranque_s = float(arranque_s)
        self.fin_s = float(fin_s)
        self.llamadas = {}          # clave -> {nombre, desde, visto, preguntada}

    def paso(self, apps, grabando=False, mudas=(), aviso_abierto=False):
        ahora = self._reloj()
        for a in apps or []:
            k = a["clave"]
            ll = self.llamadas.get(k)
            if ll is None:
                if not a.get("activa", True):
                    continue
                ll = self.llamadas[k] = {"nombre": a["nombre"], "desde": ahora, "visto": ahora,
                                         "preguntada": False}
            ll["visto"] = ahora
        for k in [k for k, ll in self.llamadas.items() if ahora - ll["visto"] > self.fin_s]:
            del self.llamadas[k]
        mudas = set(mudas or ())
        elegida = None
        for k, ll in self.llamadas.items():
            if ll["preguntada"] or k in mudas:
                continue
            if ll["visto"] != ahora or ahora - ll["desde"] < self.arranque_s:
                continue
            ll["preguntada"] = True     # ya grabando o con un aviso a la vista: esta llamada queda cubierta
            if elegida is None and not grabando and not aviso_abierto:
                elegida = {"clave": k, "nombre": ll["nombre"]}
        return elegida

    def en_llamada(self, clave):
        ll = self.llamadas.get(clave)
        return bool(ll) and self._reloj() - ll["visto"] < INTERVALO_S * 3


RESPUESTAS = ("grabar", "no", "silenciar")


def interpretar(salida, codigo):
    """Respuesta del proceso del aviso. Solo «grabar» textual y con salida limpia cuenta como sí."""
    r = (salida or "").strip().splitlines()
    r = r[-1].strip().lower() if r else ""
    if codigo != 0 or r not in RESPUESTAS:
        return "no"
    return r


def _bin_flow():
    from flow_lexa.grabador import _bin_flow as b
    return b()


def cmd_aviso(app):
    return [sys.executable, str(_bin_flow()), "aviso-llamada", "--app", app["nombre"], "--clave", app["clave"]]


def lanzar_grabacion():
    """Arranca el grabador igual que el botón Grabar. Solo se llama tras el clic en «Grabar» del aviso."""
    from flow_lexa import grabador
    if grabador.esta_grabando():
        return False
    return grabador.lanzar_grabar() == 0


class Detector:
    """El lazo: mira, decide con Vigia, muestra el aviso y actúa según la respuesta."""

    def __init__(self, leer=leer_apps, lanzar_aviso=None, grabar=lanzar_grabacion, grabando=None,
                 reloj=time.monotonic, vigia=None):
        self._leer = leer
        self._lanzar_aviso = lanzar_aviso or self._popen_aviso
        self._grabar = grabar
        self._grabando = grabando or self._esta_grabando
        self.vigia = vigia or Vigia(reloj=reloj)
        self._proc = None
        self._app = None
        self.grabaciones = 0

    @staticmethod
    def _esta_grabando():
        from flow_lexa import grabador
        return grabador.esta_grabando()

    @staticmethod
    def _popen_aviso(app):
        return subprocess.Popen(cmd_aviso(app), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                stdin=subprocess.DEVNULL, text=True, start_new_session=True)

    def _cerrar_aviso(self):
        p, self._proc, self._app = self._proc, None, None
        if p is not None and p.poll() is None:
            try:
                p.terminate()
            except OSError:
                pass

    def _atender(self):
        """Si el aviso terminó, aplica la respuesta."""
        p = self._proc
        if p is None or p.poll() is None:
            return
        try:
            salida = p.stdout.read() if p.stdout else ""
        except (OSError, ValueError):
            salida = ""
        app, self._proc, self._app = self._app, None, None
        r = interpretar(salida, p.returncode)
        if r == "grabar":
            self.grabaciones += 1
            self._grabar()
        elif r == "silenciar" and app:
            try:
                silenciar(app["clave"], app["nombre"])
            except Exception:
                pass

    def tick(self):
        self._atender()
        if not activo():
            self._cerrar_aviso()
            self.vigia.llamadas.clear()
            return None
        apps = self._leer()
        if apps is None:
            return None
        try:
            mudas = {x["clave"] for x in silenciadas()}
        except Exception:
            mudas = set()
        app = self.vigia.paso(apps, grabando=self._grabando(), mudas=mudas,
                              aviso_abierto=self._proc is not None)
        if self._proc is not None and self._app and not self.vigia.en_llamada(self._app["clave"]):
            self._cerrar_aviso()        # cortó antes de contestar: el aviso ya no tiene sentido
        if app is not None:
            try:
                self._proc, self._app = self._lanzar_aviso(app), app
            except OSError:
                self._proc = self._app = None
        return app


def _candado():
    """Un solo proceso de Lexa mira el micrófono. Devuelve el descriptor o None si ya hay otro."""
    try:
        d = runtime_dir()
        d.mkdir(parents=True, exist_ok=True)
        fd = os.open(str(d / "detector-llamadas.lock"), os.O_RDWR | os.O_CREAT, 0o600)
    except OSError:
        return None
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return fd
    except OSError:
        os.close(fd)
        return None


_hilo = None


def _lazo(parar):
    fd = None
    det = Detector()
    while not parar.is_set():
        if fd is None:
            fd = _candado()             # si el otro proceso se cierra, este toma la posta
        if fd is not None:
            try:
                det.tick()
            except Exception:
                pass
        parar.wait(1.0 if det._proc is not None else INTERVALO_S)


def arrancar():
    """Empieza a mirar en un hilo de fondo. Lo llaman la app y `flow-lexa --background`. En tests no arranca."""
    global _hilo
    if _hilo is not None and _hilo.is_alive():
        return _hilo
    if es_test() and os.environ.get("FLOW_LEXA_DETECTOR") != "1":
        return None
    if os.environ.get("FLOW_LEXA_DETECTOR") == "0":
        return None
    parar = threading.Event()
    _hilo = threading.Thread(target=_lazo, args=(parar,), daemon=True, name="detector-llamadas")
    _hilo.parar = parar
    _hilo.start()
    return _hilo
