"""Datos de los menús: parsers puros + cargadores que llaman a los scripts locales por `correr` (se anota
en barra.log). Se cargan SOLO al abrir un menú (nada en segundo plano). Caché en archivo con TTL (Hoy/Calendario
5 min, Correo 15 min); si cambia algo en Lexa, `releer_lexa` lo trae sin esperar al TTL. Si una fuente falta o falla, el cargador devuelve None y el menú usa el fixture y lo dice.
Sin GTK."""
import calendar
import datetime
import json
import os
import re
import shutil
import threading
import time

from . import correr, existe
from .red import partir_terse
from .. import estado as E

BIN = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TTL = {"hoy": 300, "calendario": 300, "correo": 900}


def script(nombre):
    """Ruta de un script local: el de bin/ si existe, si no el del PATH, si no None."""
    p = os.path.join(BIN, nombre)
    if os.path.isfile(p) and os.access(p, os.X_OK):
        return p
    return shutil.which(nombre)


def ruta_cache(nombre, env=None):
    env = os.environ if env is None else env
    base = env.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    return os.path.join(base, "voz", f"barra-{nombre}.json")


class Cache:
    """Caché en archivo {ts, datos}. `reloj` inyectable para pruebas."""

    def __init__(self, nombre, ttl=None, reloj=time.time, ruta=None):
        self.ruta, self.ttl, self.reloj = ruta or ruta_cache(nombre), ttl if ttl is not None else TTL.get(nombre, 300), reloj

    def leer(self, ignorar_ttl=False):
        try:
            with open(self.ruta, encoding="utf-8") as f:
                d = json.load(f)
            if ignorar_ttl or self.reloj() - float(d["ts"]) < self.ttl:
                return d["datos"]
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return None

    def ts(self):
        try:
            with open(self.ruta, encoding="utf-8") as f:
                return float(json.load(f)["ts"])
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def guardar(self, datos, ts=None):
        """`ts`: fecha de los datos si no son de ahora (p. ej. se cambió solo una parte)."""
        try:
            os.makedirs(os.path.dirname(self.ruta), exist_ok=True)
            tmp = self.ruta + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"ts": self.reloj() if ts is None else ts, "datos": datos}, f, ensure_ascii=False)
            os.replace(tmp, self.ruta)
        except OSError:
            pass


# ------------------------------------------------------------------ fechas
def a_naive(iso):
    """ISO -> datetime sin zona en hora local (None si no se entiende)."""
    try:
        d = datetime.datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d.astimezone().replace(tzinfo=None) if d.tzinfo else d


def ahora_prueba():
    a, m, d, h, mi, _ = E.RELOJ_PRUEBA
    return datetime.datetime(a, m, d, h, mi)


def semanas(anio, mes):
    """Cuadrícula del mes, lunes primero: lista de semanas de 7 (día del mes o 0)."""
    return calendar.Calendar(0).monthdayscalendar(anio, mes)


def nombre_mes(mes):
    return ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
            "noviembre", "diciembre"][mes - 1]


def mes_mas(anio, mes, d):
    n = anio * 12 + (mes - 1) + d
    return n // 12, n % 12 + 1


def en_cuanto(inicio, ahora):
    """'en 36 min' / 'en 2 h 5 min' / 'ahora' / None si ya pasó."""
    mins = int((inicio - ahora).total_seconds() // 60)
    if mins < -1:
        return None
    if mins < 1:
        return "ahora"
    if mins < 60:
        return f"en {mins} min"
    h, r = divmod(mins, 60)
    return f"en {h} h" + (f" {r} min" if r else "") if h < 24 else f"en {h // 24} d"


def duracion_larga(horas):
    """3.2 -> '3 h 12 min'."""
    m = int(round(horas * 60))
    h, r = divmod(m, 60)
    return (f"{h} h" if h else "") + (" " if h and r else "") + (f"{r} min" if r or not h else "")


# ------------------------------------------------------------------ agenda / correo / clima / tareas
import re as _re
_EMOJI = _re.compile("[\U0001F000-\U0001FFFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D]")


def sin_emoji(t):
    """Sin emojis en la barra: se sacan de títulos de eventos, mails y textos."""
    return _re.sub(r"\s{2,}", " ", _EMOJI.sub("", str(t or ""))).strip()


def normalizar_eventos(data):
    """Lista o {'eventos': [...]} de `voz-agenda ... --json` -> [{titulo, ini (datetime), fin, hora, lugar, link}] por hora."""
    lst = data.get("eventos") if isinstance(data, dict) else data
    out = []
    for e in lst or []:
        if not isinstance(e, dict):
            continue
        ini = a_naive(e.get("inicio") or e.get("start") or "")
        fin = a_naive(e.get("fin") or e.get("end") or "")
        todo = bool(ini and ini.hour == 0 and ini.minute == 0 and (not fin or fin.hour == 0 and fin.minute == 0))
        out.append({"titulo": sin_emoji(e.get("titulo") or e.get("summary") or "evento"), "ini": ini, "fin": fin,
                    "hora": "" if (ini is None or todo) else f"{ini.hour:02d}:{ini.minute:02d}",
                    "lugar": e.get("lugar") or "", "link": e.get("link") or ""})
    out.sort(key=lambda e: e["ini"] or datetime.datetime.max)
    return out


def _json(salida):
    try:
        return json.loads(salida)
    except (ValueError, TypeError):
        return None


def _armar_hoy(partes=("clima", "agenda", "tareas")):
    """Clima, agenda y tareas EN PARALELO (antes uno tras otro: ~4 s). Cada pieza es None si su script falta o falla."""
    from concurrent.futures import ThreadPoolExecutor
    r = {"clima": None, "agenda": None, "tareas": None}
    pedidos = [x for x in (("clima", "voz-clima", ["--json"]), ("agenda", "voz-agenda", ["hoy", "--json"]),
                           ("tareas", "voz-tarea", ["lista", "--json"])) if x[0] in partes]

    def uno(x):
        clave, nombre, args = x
        p = script(nombre)
        d = _json(correr([p] + args, timeout=40)) if p else None
        return clave, (d if isinstance(d, dict) and not d.get("error") else None)
    with ThreadPoolExecutor(max_workers=3) as ex:
        for clave, d in ex.map(uno, pedidos):
            r[clave] = d
    return r


_CANDADO = threading.Lock()
_CAMBIOS = [0]                            # sube con cada `releer_lexa`: una lectura empezada antes ya no pisa lo nuevo
AL_LEER_HOY = []                          # se llaman (en el hilo de lectura) cuando Hoy terminó de refrescarse por detrás


def _guardar_hoy(c, r, cambio):
    """Guarda una lectura completa de Hoy. Si mientras tanto cambió algo en Lexa, de esta lectura solo sirve el clima."""
    with _CANDADO:
        if cambio != _CAMBIOS[0]:
            nuevo = c.leer(ignorar_ttl=True) or {}
            r = dict(r, **{k: nuevo[k] for k in ("agenda", "tareas") if nuevo.get(k)})
        if any(r.values()):
            c.guardar(r)
    return r


def cargar_hoy(cache=None, ahora=None):
    """Hoy: clima + agenda + tareas. Con caché vencida se muestra lo último al instante y se refresca en segundo plano;
    al terminar se avisa a AL_LEER_HOY."""
    c = cache or Cache("hoy")
    hit = c.leer()
    if hit is not None:
        return hit
    viejo, cambio = c.leer(ignorar_ttl=True), _CAMBIOS[0]
    if viejo is not None and any(viejo.values()):
        def refrescar():
            if any(_guardar_hoy(c, _armar_hoy(), cambio).values()):
                for f in list(AL_LEER_HOY):
                    f()
        threading.Thread(target=refrescar, daemon=True, name="hoy-refresco").start()
        return viejo
    return _guardar_hoy(c, _armar_hoy(), cambio)


def releer_lexa(ahora=None):
    """Vuelve a leer ya las tareas, los recordatorios y los eventos (Hoy, el mes en curso y la semana), sin mirar el TTL. Lo
    que no se pudo leer queda como estaba. Hoy conserva su fecha: el clima sigue venciendo cuando le toca."""
    from concurrent.futures import ThreadPoolExecutor
    ahora = ahora or datetime.datetime.now()
    with _CANDADO:
        _CAMBIOS[0] += 1
        cambio = _CAMBIOS[0]
    p = script("voz-agenda")

    def agenda(*args):
        d = _json(correr([p, *args, "--json"], timeout=40)) if p else None
        return d if isinstance(d, dict) and not d.get("error") else None
    with ThreadPoolExecutor(max_workers=3) as ex:
        hoy = ex.submit(_armar_hoy, ("agenda", "tareas"))
        mes, tira = ex.submit(agenda, "mes", f"{ahora.year}-{ahora.month:02d}"), ex.submit(agenda, "tira")
        hoy, mes, tira = hoy.result(), mes.result(), tira.result()
    with _CANDADO:
        if cambio != _CAMBIOS[0]:
            return False                  # hubo otro cambio después: vale esa lectura, no esta
        c = Cache("hoy")
        viejo = c.leer(ignorar_ttl=True)
        if viejo and any(hoy.values()):
            c.guardar(dict(viejo, **{k: v for k, v in hoy.items() if v}), ts=c.ts())
        if mes:
            Cache(f"calendario-{ahora.year}-{ahora.month:02d}").guardar(mes)
        if tira:
            Cache("semana").guardar(tira)
    return True


def cargar_mes(anio, mes, cache=None):
    c = cache or Cache(f"calendario-{anio}-{mes:02d}", TTL["calendario"])
    hit = c.leer()
    if hit is not None:
        return hit
    p = script("voz-agenda")
    d = _json(correr([p, "mes", f"{anio}-{mes:02d}", "--json"], timeout=40)) if p else None
    if isinstance(d, dict) and not d.get("error"):
        c.guardar(d)
        return d
    return None


_PIDIENDO_MES = set()                     # meses que se están leyendo por detrás: no se piden dos veces
AL_LEER_MES = []                          # se llaman (en el hilo de lectura) con (año, mes, datos o None) al terminar de leer uno


def _mes_por_detras(anio, mes):
    if (anio, mes) in _PIDIENDO_MES:
        return
    _PIDIENDO_MES.add((anio, mes))

    def leer():
        d = None
        try:
            d = cargar_mes(anio, mes)
        finally:
            _PIDIENDO_MES.discard((anio, mes))
            for f in list(AL_LEER_MES):
                f(anio, mes, d)
    threading.Thread(target=leer, daemon=True, name="mes-refresco").start()


def cargar_mes_ya(anio, mes):
    """Lo último conocido de ese mes, sin esperar a la red (None si nunca se leyó). Vencido o sin leer, se pide por detrás y
    al llegar se avisa a AL_LEER_MES."""
    c = Cache(f"calendario-{anio}-{mes:02d}", TTL["calendario"])
    d = c.leer()
    if d is None:
        _mes_por_detras(anio, mes)
        d = c.leer(ignorar_ttl=True)
    return d


def precargar_meses(anio, mes):
    """Deja en caché el mes anterior y el siguiente si nunca se leyeron."""
    for z in (-1, 1):
        a, m = mes_mas(anio, mes, z)
        if Cache(f"calendario-{a}-{m:02d}").leer(ignorar_ttl=True) is None:
            _mes_por_detras(a, m)


def hay_correo():
    """Hay fuente de correo solo si la extensión local la aporta (voz_extension); sin ella el menú no consulta nada."""
    import voz_extension
    return voz_extension.gancho("consultar_lectura_externa") is not None


_GRATIS = [float("-inf"), False]           # cuándo se preguntó y qué contestó


def correo_gratis():
    """¿Los mails se leen directo de Google, sin gastar plan? (extensión local conectada). Se pregunta cada 15 min como mucho y
    en otro proceso: voz_correo cambia el permiso del login de Google, que acá usa el calendario."""
    if time.monotonic() - _GRATIS[0] >= TTL["correo"]:
        p = script("voz_correo.py")
        _GRATIS[:] = [time.monotonic(), bool(p) and (correr([p, "estado"], timeout=10) or "").startswith("Conectado")]
    return _GRATIS[1]


_LEYENDO_CORREO = threading.Lock()
_FALLOS = {}                              # ruta de la caché -> cuándo falló la última consulta


def correo_fallo(c):
    """¿Falló hace menos del TTL de quien pregunta? Entonces no se insiste: cada consulta gasta plan."""
    t = _FALLOS.get(c.ruta)
    return t is not None and 0 <= c.reloj() - t < c.ttl


_EMAIL_MAIL = re.compile(r"[a-z0-9._%+-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+")
_ID_HILO = re.compile(r"[0-9a-f]{8,20}")
_LARGOS = (("de", 40), ("asunto", 100), ("hora", 8), ("resumen", 220), ("etiqueta", 18))
_FECHA_MAIL = re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:?\d{2})?")


def limpiar_correo(d):
    """Lo que viene del modelo, antes de dibujarlo o armar con eso una URL o un nombre de archivo: textos recortados y sin
    emojis; `email` e `id` solo si tienen la forma exacta (si no, se descartan)."""
    mails = []
    for m in d.get("mails") if isinstance(d.get("mails"), list) else []:
        if not isinstance(m, dict):
            continue
        r = {k: sin_emoji(m[k])[:n] for k, n in _LARGOS if m.get(k) is not None}
        f = str(m.get("fecha") or "").strip()
        if _FECHA_MAIL.fullmatch(f):            # llegada real (ISO): con ella se ordenan los mails del más nuevo al más viejo
            r["fecha"] = f
        for k, patron in (("email", _EMAIL_MAIL), ("id", _ID_HILO)):
            v = str(m.get(k) or "").strip().lower()
            if len(v) <= 120 and patron.fullmatch(v):
                r[k] = v
        r["importante"] = m.get("importante") is True
        r["no_leido"] = m.get("no_leido") is True
        mails.append(r)
    return dict(d, mails=mails)


def ts_correo(c):
    """Cuándo se leyó lo que hay en la caché (para el «hace 3 min»), o None."""
    try:
        with open(c.ruta, encoding="utf-8") as f:
            return float(json.load(f)["ts"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _pedir_logos(d):
    """Al llegar los mails se piden los logos que falten (otro hilo; el dibujo nunca toca la red)."""
    if isinstance(d, dict) and d.get("mails"):
        from .. import remitente
        remitente.pedir(d["mails"])
    return d


def cargar_correo(cache=None):
    """Correo: lanza voz-mails-dia solo si la caché está vencida (el TTL lo pone quien llama) o no hay. De a una consulta por vez
    (la que llega mientras otra lee usa ese resultado) y, si falló, no insiste hasta que pase el TTL."""
    if not hay_correo():
        return None
    return _pedir_logos(_leer_correo(cache or Cache("correo")))


def _leer_correo(c):
    hit = c.leer()
    if hit is not None:
        return hit
    with _LEYENDO_CORREO:
        hit = c.leer()
        if hit is not None:
            return hit
        viejo = c.leer(ignorar_ttl=True)
        if correo_fallo(c):
            return viejo
        p = script("voz-mails-dia")
        d = _json(correr([p, "--json"], timeout=150)) if p else None
        if isinstance(d, dict) and d.get("texto") is not None:
            d = limpiar_correo(d)
            if str(d["texto"]).lstrip().lower().startswith("no pude"):
                _FALLOS[c.ruta] = c.reloj()
                return d                         # es un error en prosa (ej. Gmail vencido): se muestra pero no se guarda en caché
            if d.get("mails") or d.get("vacio") or not (isinstance(viejo, dict) and viejo.get("mails")):
                _FALLOS.pop(c.ruta, None)
                c.guardar(d)
                return d
        _FALLOS[c.ruta] = c.reloj()              # sin red, cupo agotado o prosa sin la lista: queda lo último que había
        return viejo


# ------------------------------------------------------------------ red
def parsear_wifi(salida):
    """`nmcli -t -f IN-USE,SSID,SIGNAL,SECURITY dev wifi list` -> redes únicas (en uso primero, luego por señal)."""
    redes = {}
    for linea in (salida or "").splitlines():
        c = partir_terse(linea)
        if len(c) < 4 or not c[1].strip():
            continue
        try:
            sen = int(c[2])
        except ValueError:
            sen = 0
        r = {"ssid": c[1], "senal": sen, "seguridad": c[3].strip() not in ("", "--"), "en_uso": c[0].strip() == "*"}
        o = redes.get(c[1])
        if o is None or r["en_uso"] or (not o["en_uso"] and sen > o["senal"]):
            redes[c[1]] = r
    return sorted(redes.values(), key=lambda r: (not r["en_uso"], -r["senal"], r["ssid"].lower()))


def parsear_vpns(salida):
    """`nmcli -t -f NAME,TYPE,ACTIVE c show` -> [{nombre, activa}] solo de tipo vpn/wireguard."""
    out = []
    for linea in (salida or "").splitlines():
        c = partir_terse(linea)
        if len(c) >= 3 and c[1] in ("vpn", "wireguard"):
            out.append({"nombre": c[0], "activa": c[2] in ("yes", "sí", "si")})
    return out


def parsear_radio(salida):
    return (salida or "").strip() == "enabled"


def cargar_red():
    if not existe("nmcli"):
        return None
    from concurrent.futures import ThreadPoolExecutor
    cmds = (["nmcli", "radio", "wifi"],
            ["nmcli", "-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "dev", "wifi", "list", "--rescan", "no"],   # lista en caché: al instante
            ["nmcli", "-t", "-f", "NAME,TYPE,ACTIVE", "c", "show"])
    with ThreadPoolExecutor(max_workers=3) as ex:
        radio, redes, vpns = ex.map(lambda c: correr(c, timeout=12), cmds)
    return {"wifi_on": parsear_radio(radio), "redes": parsear_wifi(redes), "vpns": parsear_vpns(vpns)}


# ------------------------------------------------------------------ audio
_DISP = re.compile(r"^[\s│├└─]*(\*)?\s*(\d+)\.\s+(.+?)\s+\[vol:\s*([0-9.]+)(\s+MUTED)?\]\s*$")


def parsear_wpctl_status(salida):
    """`wpctl status` -> {'salidas': [...], 'entradas': [...]}, cada una {id, nombre, defecto, pct, mute}."""
    r, sec = {"salidas": [], "entradas": []}, None
    for linea in (salida or "").splitlines():
        t = linea.strip(" │├└─\t")
        if t in ("Sinks:", "Sources:"):
            sec = "salidas" if t == "Sinks:" else "entradas"
            continue
        if re.match(r"^[├└]─", linea.strip(" │\t")) and sec:
            sec = None
            continue
        m = _DISP.match(linea) if sec else None
        if m:
            r[sec].append({"id": int(m.group(2)), "nombre": m.group(3), "defecto": bool(m.group(1)),
                           "pct": int(round(float(m.group(4)) * 100)), "mute": bool(m.group(5))})
    return r


def parsear_pactl(texto):
    """`pactl -f json list sinks|sources` -> {id: {nombre, desc, bt, conectado, virtual, pct, mute}} (sin los monitores)."""
    out = {}
    try:
        lista = json.loads(texto or "[]")
    except ValueError:
        return out
    for s in lista if isinstance(lista, list) else []:
        pr = s.get("properties") or {}
        if str(s.get("name", "")).endswith(".monitor") or pr.get("device.class") == "monitor" or not str(pr.get("object.id", "")).isdigit():
            continue
        pct = next((int(v["value_percent"].strip().rstrip("%")) for v in (s.get("volume") or {}).values() if v.get("value_percent")), 0)
        puertos = [p.get("availability") for p in s.get("ports") or []]
        out[int(pr["object.id"])] = {"nombre": s.get("name", ""), "desc": s.get("description") or s.get("name", ""),
                                     "bt": pr.get("device.api") == "bluez5", "virtual": not pr.get("device.api"),
                                     "conectado": not puertos or any(p != "not available" for p in puertos), "pct": pct, "mute": bool(s.get("mute"))}
    return out


def afinar_dispositivos(lista, info, elegido):
    """Lo que lista wpctl, corregido con lo que sabe pactl: sin lo desenchufado y con el aparato real marcado aunque el
    predeterminado sea un filtro (el ecualizador de unos auriculares, el micrófono sin eco). Tocar ese aparato elige su
    filtro, así el ecualizador no se pierde. `elegido`: nombre de nodo del predeterminado."""
    todos = [dict(x, bt=info.get(x["id"], {}).get("bt", False)) for x in lista]
    out = [x for x in todos if x["defecto"] or info.get(x["id"], {"conectado": True})["conectado"]] or todos      # todo desenchufado: mejor eso que nada
    for id_, v in info.items():
        if not v["virtual"] or any(x["id"] == id_ for x in out):
            continue
        es = v["nombre"] == elegido
        real = next((x for x in out if v["desc"].lower().startswith(x["nombre"].lower())), None) or (out[0] if es and len(out) == 1 else None)
        if real is None:
            if es:                              # filtro sin aparato conocido: se muestra tal cual, es lo que está sonando
                out.insert(0, {"id": id_, "nombre": v["desc"], "defecto": True, "pct": v["pct"], "mute": v["mute"], "bt": False})
            continue
        real["id"] = id_
        if es:
            real.update(defecto=True, pct=v["pct"], mute=v["mute"])
    if any(v["nombre"] == elegido for v in info.values()):
        for x in out:
            x["defecto"] = info.get(x["id"], {}).get("nombre") == elegido
    return out


def cargar_audio():
    if not existe("wpctl"):
        return None
    d = parsear_wpctl_status(correr(["wpctl", "status"]))
    if existe("pactl"):
        try:
            pre = json.loads(correr(["pactl", "-f", "json", "info"]) or "{}")
        except ValueError:
            pre = {}
        for clave, que, cual in (("salidas", "sinks", "default_sink_name"), ("entradas", "sources", "default_source_name")):
            d[clave] = afinar_dispositivos(d[clave], parsear_pactl(correr(["pactl", "-f", "json", "list", que])), pre.get(cual))
        from .auriculares import leer
        bat = leer()
        jbl = next((x for x in d["salidas"] if "jbl" in x["nombre"].lower()), None)      # quien escribe ese dato es el panel de los JBL
        if bat["presente"] and jbl:
            jbl["bateria"] = bat["pct"]
    return d if d["salidas"] or d["entradas"] else None


# ------------------------------------------------------------------ batería
def parsear_upower(salida):
    """`upower -i .../DisplayDevice` -> {pct, estado, restante (texto), vatios}."""
    d = {}
    for linea in (salida or "").splitlines():
        if ":" in linea:
            k, v = linea.split(":", 1)
            d[k.strip()] = v.strip()
    try:
        pct = int(round(float(d.get("percentage", "").rstrip("%"))))
    except ValueError:
        return None
    est = d.get("state", "unknown")
    rest = ""
    for clave in ("time to empty", "time to full"):
        m = re.match(r"([0-9.,]+)\s*(hours?|minutes?|seconds?)", d.get(clave, ""))
        if m:
            n = float(m.group(1).replace(",", "."))
            rest = duracion_larga(n if m.group(2).startswith("hour") else n / 60 if m.group(2).startswith("min") else n / 3600)
    try:
        w = float(d.get("energy-rate", "0").split()[0].replace(",", "."))
    except (ValueError, IndexError):
        w = 0.0
    return {"pct": pct, "estado": est, "restante": rest, "vatios": w}


def ruta_hist_bateria(env=None):
    env = os.environ if env is None else env
    base = env.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
    return os.path.join(base, "lexa", "bateria.jsonl")


def anotar_bateria(pct, cargando, ruta=None, ahora=None, tope=3000):
    """Historial propio: una línea {ts,pct,cargando} solo si cambió el porcentaje o el estado. Devuelve True si anotó."""
    ruta = ruta or ruta_hist_bateria()
    ahora = time.time() if ahora is None else ahora
    try:
        ult = leer_hist_bateria(ruta, 0, ahora=ahora + 1, solo_ultima=True)
        if ult and ult["pct"] == int(pct) and ult["cargando"] == bool(cargando):
            return False
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta, "a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": int(ahora), "pct": int(pct), "cargando": bool(cargando)}) + "\n")
        os.chmod(ruta, 0o600)
        with open(ruta, encoding="utf-8") as f:
            lineas = f.readlines()
        if len(lineas) > tope:
            with open(ruta, "w", encoding="utf-8") as f:
                f.writelines(lineas[-tope // 2:])
        return True
    except OSError:
        return False


def leer_hist_bateria(ruta=None, horas=24, ahora=None, solo_ultima=False):
    ruta = ruta or ruta_hist_bateria()
    ahora = time.time() if ahora is None else ahora
    out = []
    try:
        with open(ruta, encoding="utf-8") as f:
            for linea in f:
                try:
                    d = json.loads(linea)
                    out.append({"ts": float(d["ts"]), "pct": int(d["pct"]), "cargando": bool(d.get("cargando"))})
                except (ValueError, KeyError, TypeError):
                    continue
    except OSError:
        return None if solo_ultima else []
    if solo_ultima:
        return out[-1] if out else None
    return [p for p in out if ahora - 3600 * horas <= p["ts"] <= ahora]


def parsear_hist_upower(salida):
    """`busctl ... GetHistory` -> [{ts, pct, cargando}] (estado 1 = cargando)."""
    t = (salida or "").split()
    if len(t) < 2 or not t[0].startswith("a("):
        return []
    out, v = [], t[2:]
    for i in range(0, len(v) - 2, 3):
        try:
            out.append({"ts": float(v[i]), "pct": int(round(float(v[i + 1]))), "cargando": v[i + 2] == "1"})
        except ValueError:
            continue
    return sorted(out, key=lambda p: p["ts"])


def leer_hist_upower(horas=24):
    """Historial de carga que UPower ya guarda (D-Bus, sin root): sirve desde el primer día, sin esperar al registro propio."""
    if not existe("busctl"):
        return []
    s = correr(["busctl", "--system", "call", "org.freedesktop.UPower", "/org/freedesktop/UPower/devices/battery_BAT0",
                "org.freedesktop.UPower.Device", "GetHistory", "suu", "charge", str(3600 * horas), "400"], timeout=4)
    return parsear_hist_upower(s)


NOMBRES_APP = (("claude", "Claude"), ("zen", "Zen"), ("librewolf", "LibreWolf"), ("firefox", "Firefox"), ("chromium", "Chromium"),
               ("chrome", "Chrome"), ("spotify", "Spotify"), ("discord", "Discord"), ("obsidian", "Obsidian"), ("hyprland", "Hyprland"),
               ("noctalia", "Noctalia"), ("cursor", "Cursor"), ("code", "VS Code"), ("kitty", "Terminal"), ("foot", "Terminal"),
               ("alacritty", "Terminal"), ("steam", "Steam"), ("vlc", "VLC"), ("mpv", "mpv"))
_NAVEGADOR = ("web content", "webextension", "isolated web", "isolated servi", "privileged cont", "rdd process", "utility process", "gpu process")


def top_apps(salida, n=3):
    """`ps -eo comm=,pcpu=` -> las n apps que más CPU usan, agrupadas por nombre legible: [{nombre, pct}] (pct = parte del
    total de las n mayores). Los scripts de Lexa se agrupan en 'Lexa'; los procesos hijos de Firefox, en su navegador."""
    tot, hijos = {}, 0.0
    for linea in (salida or "").splitlines():
        p = linea.rsplit(None, 1)
        if len(p) != 2:
            continue
        try:
            cpu = float(p[1].replace(",", "."))
        except ValueError:
            continue
        c = p[0].strip().lower()
        if c.startswith(_NAVEGADOR):
            hijos += cpu
            continue
        nombre = next((n_ for k, n_ in NOMBRES_APP if k in c), None)
        if nombre is None:
            nombre = "Lexa" if c.startswith(("voz", "python", "flow-lexa", "playerctl")) else None
        if nombre is None:
            continue
        tot[nombre] = tot.get(nombre, 0.0) + cpu
    nav = next((x for x in ("Zen", "LibreWolf", "Firefox") if x in tot), None)
    if nav:
        tot[nav] += hijos
    mayores = sorted(tot.items(), key=lambda kv: -kv[1])[:n]
    suma = sum(v for _, v in mayores) or 1.0
    return [{"nombre": k, "pct": max(1, int(round(100 * v / suma)))} for k, v in mayores if v > 0]


PERFILES = ("power-saver", "balanced", "performance")


def parsear_perfiles(salida):
    return [p for p in PERFILES if re.search(rf"^\s*\*?\s*{p}:", salida or "", re.M)]


def cargar_bateria():
    if not existe("upower"):
        return None
    d = parsear_upower(correr(["upower", "-i", "/org/freedesktop/UPower/devices/DisplayDevice"]))
    if not d:
        return None
    d["perfiles"] = parsear_perfiles(correr(["powerprofilesctl", "list"])) if existe("powerprofilesctl") else []
    d["perfil"] = correr(["powerprofilesctl", "get"]).strip() if d["perfiles"] else ""
    propio = leer_hist_bateria()
    d["historial"] = propio if len(propio) >= 12 else (leer_hist_upower() or propio)
    d["apps"] = top_apps(correr(["ps", "-eo", "comm=,pcpu=", "--sort=-pcpu"], timeout=3)) if existe("ps") else []
    return d


# ------------------------------------------------------------------ centro de control
def parsear_brillo(salida):
    """`brightnessctl -m` ('intel_backlight,backlight,12000,50%,24000') -> 50; None si no hay."""
    m = re.search(r",(\d+)%", salida or "")
    return int(m.group(1)) if m else None


def parsear_bt(salida):
    m = re.search(r"Powered:\s*(\w+)", salida or "")
    return None if not m else m.group(1) == "yes"


def parsear_ssid(salida):
    """`nmcli -t -f ACTIVE,SSID dev wifi` -> SSID de la red activa ('' si no hay)."""
    for linea in (salida or "").splitlines():
        c = partir_terse(linea)
        if len(c) >= 2 and c[0] in ("yes", "sí", "si") and c[1].strip():
            return c[1]
    return ""


def parsear_bt_conectado(salida):
    """`bluetoothctl devices Connected` ('Device AA:BB:CC:DD:EE:FF WH-1000XM4') -> nombre del primero ('' si ninguno)."""
    for linea in (salida or "").splitlines():
        m = re.match(r"^\s*Device\s+[0-9A-Fa-f:]{17}\s+(.+?)\s*$", linea)
        if m:
            return m.group(1)
    return ""


def parsear_ram_total(texto):
    """/proc/meminfo -> (usada, total) en GiB, o None."""
    v = {}
    for linea in (texto or "").splitlines():
        k, _, resto = linea.partition(":")
        if k in ("MemTotal", "MemAvailable"):
            try:
                v[k] = int(resto.split()[0])
            except (ValueError, IndexError):
                return None
    if len(v) < 2:
        return None
    return round((v["MemTotal"] - v["MemAvailable"]) / 1048576.0, 1), round(v["MemTotal"] / 1048576.0, 1)


def parsear_stat(texto):
    """Primera línea 'cpu ...' de /proc/stat -> (ocupado, total) en jiffies, o None."""
    for linea in (texto or "").splitlines():
        if linea.startswith("cpu "):
            n = [int(x) for x in linea.split()[1:] if x.isdigit()]
            if len(n) >= 4:
                ocioso = n[3] + (n[4] if len(n) > 4 else 0)
                return sum(n) - ocioso, sum(n)
    return None


def cpu_pct(a, b):
    """Dos lecturas de parsear_stat -> % de uso entre ambas (0..100) o None."""
    if not a or not b or b[1] <= a[1]:
        return None
    return int(round(100.0 * (b[0] - a[0]) / (b[1] - a[1])))


ZONAS_PREFERIDAS = ("x86_pkg_temp", "coretemp", "k10temp", "cpu", "soc", "acpitz")


def leer_temp(base="/sys/class/thermal"):
    """Temperatura de la CPU en °C (zona térmica preferida; si no, la más alta) o None. Solo lee archivos."""
    zonas = []
    try:
        nombres = sorted(os.listdir(base))
    except OSError:
        return None
    for z in nombres:
        if not z.startswith("thermal_zone"):
            continue
        try:
            with open(os.path.join(base, z, "type"), encoding="utf-8") as f:
                tipo = f.read().strip()
            with open(os.path.join(base, z, "temp"), encoding="utf-8") as f:
                t = int(f.read().strip()) / 1000.0
        except (OSError, ValueError):
            continue
        if 0 < t < 130:
            zonas.append((tipo, t))
    if not zonas:
        return None
    for pref in ZONAS_PREFERIDAS:
        for tipo, t in zonas:
            if tipo.lower().startswith(pref):
                return int(round(t))
    return int(round(max(t for _, t in zonas)))


def nombre_sistema(env=None, os_release="/etc/os-release"):
    """'Arch · Hyprland' (primera palabra de NAME + compositor)."""
    env = os.environ if env is None else env
    so = ""
    try:
        with open(os_release, encoding="utf-8") as f:
            for linea in f:
                if linea.startswith("NAME="):
                    so = linea.split("=", 1)[1].strip().strip('"').split()[0]
    except (OSError, IndexError):
        pass
    wm = "Hyprland" if env.get("HYPRLAND_INSTANCE_SIGNATURE") else (env.get("XDG_CURRENT_DESKTOP") or "").split(":")[0]
    return " · ".join(x for x in (so, wm) if x)


def leer_sistema(espera=0.25, dormir=time.sleep):
    """RAM usada/total, % de CPU (dos lecturas de /proc/stat) y temperatura. Sin subprocesos."""
    def leer(r):
        try:
            with open(r, encoding="utf-8") as f:
                return f.read()
        except OSError:
            return ""
    ram = parsear_ram_total(leer("/proc/meminfo"))
    a = parsear_stat(leer("/proc/stat"))
    dormir(espera)
    b = parsear_stat(leer("/proc/stat"))
    return {"ram_usada": ram[0] if ram else None, "ram_total": ram[1] if ram else None, "cpu": cpu_pct(a, b),
            "temp": leer_temp(), "nombre": nombre_sistema()}


def cargar_control(dnd=False):
    from .audio import leer as leer_vol
    br = parsear_brillo(correr(["brightnessctl", "-m"])) if existe("brightnessctl") else None
    bt = parsear_bt(correr(["bluetoothctl", "show"])) if existe("bluetoothctl") else None
    bt_disp = parsear_bt_conectado(correr(["bluetoothctl", "devices", "Connected"])) if bt else ""
    mc = script("voz-modo-clase")
    clase = (correr([mc, "estado"]).strip() == "on") if mc else None
    luz = (correr(["pgrep", "-x", "hyprsunset"]).strip() != "") if existe("hyprsunset") else None
    vol = leer_vol() or {"pct": 0, "mute": False}
    wifi = parsear_radio(correr(["nmcli", "radio", "wifi"])) if existe("nmcli") else None
    red = parsear_ssid(correr(["nmcli", "-t", "-f", "ACTIVE,SSID", "dev", "wifi"])) if wifi else ""
    salida = next((s["nombre"] for s in (cargar_audio() or {"salidas": []})["salidas"] if s["defecto"]), "")
    return {"brillo": br, "bt": bt, "clase": clase, "luz": luz, "vol": vol, "wifi": wifi, "dnd": bool(dnd),
            "red": red, "bt_disp": bt_disp, "salida": salida, "sistema": leer_sistema()}


def anotar_fixture(menu, faltan):
    """Deja constancia en barra.log (línea 'fixture', NO 'lanza') de que un menú usó datos de ejemplo."""
    from . import ruta_log
    try:
        ruta = ruta_log()
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%F %T')} fixture {menu} {','.join(faltan) if not isinstance(faltan, str) else faltan}\n")
    except OSError:
        pass
