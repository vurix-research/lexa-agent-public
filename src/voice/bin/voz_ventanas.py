"""Elegir bien la ventana: "andá a Discord", "mové la ventana de Kate al workspace 3". Solo reglas, sin IA.

La búsqueda está adaptada de Freefall (https://github.com/walidboulanouar/freefall), clients/linux/src/target.rs,
commit 8fc22dd0255aebf05d1aa777dd2920ebdcdd472a: nombre exacto primero, todos los nombres de cada app, y con dos apps
distintas no se adivina. Copyright (c) 2026 Freefall contributors, licencia MIT (texto en THIRD_PARTY_NOTICES.md). La
lista de apps de mensajes viene de Opensky (https://github.com/saadkamal/opensky), app/controls/cost.js, commit
f4297133d033dbf7a9b4f78dccafbbd81d03b69b, Copyright (c) 2026 Saad Kamal and Opensky contributors, también MIT. Cambios
de Lexa: Hyprland, nombres de los .desktop, título de la ventana y, si son varias de la misma app, la última que
usaste.
"""
import json
import os
import re
import socket
import subprocess

import voz_apps

TERMINALES = ("kitty", "alacritty", "foot", "konsole", "ghostty", "wezterm", "terminal", "xterm")
_TERMINAL = {"terminal", "consola", "console"}
# Apps (o páginas, por el título) donde Enter manda el mensaje.
_MENSAJES = re.compile(r"whatsapp|telegram|signal|slack|discord|\bteams\b|messenger|wechat|\bviber\b|skype|\blark\b|feishu|"
                       r"dingtalk|element|vesktop|instagram", re.I)
EXACTO, PARECIDO = 95, 50


class Dudoso(Exception):
    """Hay más de una app que responde a ese nombre."""


RAPIDO = False  # lo prende el piloto de escritorio: pregunta por el socket de Hyprland y no lanzando hyprctl cada vez


def por_socket(args):
    """Lo mismo que `hyprctl ARGS -j`, pedido directo al socket de Hyprland: ~0,1 ms contra ~4 ms de lanzar el programa (el
    piloto pregunta unas 20 veces por mirada). None si no se puede o la respuesta no es JSON: ahí se usa hyprctl.
    VOZ_HYPR_SOCKET=0 lo apaga."""
    firma, base = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"), os.environ.get("XDG_RUNTIME_DIR")
    if not firma or not base or os.environ.get("VOZ_HYPR_SOCKET") == "0":
        return None
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(2)
            s.connect(os.path.join(base, "hypr", firma, ".socket.sock"))
            s.sendall(("j/" + " ".join(str(a) for a in args)).encode("utf-8"))
            datos = bytearray()
            while True:
                pedazo = s.recv(65536)
                if not pedazo:
                    break
                datos += pedazo
        return json.loads(datos.decode("utf-8"))
    except (OSError, ValueError):
        return None


def hypr(*args):
    """Respuesta JSON de hyprctl, o None."""
    if RAPIDO:
        r = por_socket(args)
        if r is not None:
            return r
    try:
        r = subprocess.run(["hyprctl", *args, "-j"], capture_output=True, text=True, timeout=2)
        return json.loads(r.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def clientes():
    """Las ventanas abiertas, de la última que usaste a la más vieja."""
    v = hypr("clients")
    v = [c for c in v if isinstance(c, dict) and c.get("address") and c.get("mapped", True)] if isinstance(v, list) else []
    return sorted(v, key=lambda c: c.get("focusHistoryID", 99) if c.get("focusHistoryID", 99) >= 0 else 99)


def es_lexa(c):
    return str(c.get("class") or "").lower().startswith("ar.lexa")


def es_terminal(c):
    return any(t in str(c.get("class") or "").lower() for t in TERMINALES)


def es_mensajes(c):
    """True si Enter en esa ventana puede mandar un mensaje."""
    return bool(_MENSAJES.search(f"{c.get('class') or ''} {c.get('title') or ''}"))


def _app(c, apps):
    """Los nombres de la app dueña de la ventana: el .desktop si lo encuentra y siempre la clase."""
    clases = {str(c.get(k) or "").lower() for k in ("class", "initialClass")} - {""}
    cola = {voz_apps.norm(x.split(".")[-1]) for x in clases}
    for a in apps:
        if a["id"].lower() in clases or str(a.get("wm") or "").lower() in clases:
            return {**a, "nombres": [*a["nombres"], *sorted(cola)]}
    nombre = sorted(cola)[0] if cola else ""
    return {"nombres": sorted(cola) or [""], "exe": "", "idn": nombre, "idc": nombre, "gen": [], "kw": []}


def nombre(c, apps=()):
    n = _app(c, apps)
    return n.get("nombre") or n["nombres"][0] or "esa ventana"


# "la terminal de Claude", "la terminal donde estaba trabajando", "la Kitty de paddock": qué terminal, entre varias.
_TERM_NOMBRES = {"kitty", "alacritty", "foot", "konsole", "ghostty", "wezterm", "xterm"}
_NOMBRA_TERMINAL = _TERMINAL | _TERM_NOMBRES | {"terminales", "consolas"}
_TRABAJANDO = re.compile(r"\b(?:(?:en\s+)?(?:la\s+|lo\s+)?(?:que|donde|cual)\s+(?:yo\s+)?(?:estaba|estoy|estuve|venia|tenia|usaba|trabajaba|use)\b.*|"
                         r"(?:where|that)\s+i\s+was\b.*|i\s+was\s+(?:working|using)\b.*|de\s+(?:antes|recien|trabajo|siempre)\b|"
                         r"anterior|ultima|last|previous)")
_IAS = {"claude": "claude", "code": "claude", "codex": "codex", "opencode": "opencode", "gemini": "gemini"}
_PALABRAS_SUELTAS = set("la el las los lo de del en con que yo mi mis esta esa este ese donde una un the a my of with ventana window app "
                        "abierta abierto corriendo sesion session y".split())
_MARCA_CLAUDE = re.compile(r"^\s*[\u2800-\u28ff\u2700-\u27bf\u25cb-\u25d7*·]\s+\S")   # el símbolo que Claude Code pone en el título


def _hijos():
    """{pid: [hijos]} de todos los procesos, leído una vez."""
    h = {}
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                with open(f"/proc/{d}/stat", encoding="utf-8", errors="replace") as f:
                    h.setdefault(int(f.read().rsplit(")", 1)[1].split()[1]), []).append(int(d))
            except (OSError, ValueError, IndexError):
                pass
    return h


def procesos(pid, hijos):
    """(comandos, carpetas) de lo que corre adentro de una ventana."""
    comandos, carpetas, cola = [], set(), list(hijos.get(pid, []))
    while cola and len(comandos) < 60:
        p = cola.pop(0)
        cola += hijos.get(p, [])
        try:
            with open(f"/proc/{p}/cmdline", "rb") as f:
                partes = f.read().decode("utf-8", "replace").split("\0")
            comandos.append(" ".join(os.path.basename(x) for x in partes[:2]).lower())
            carpetas.add(os.path.basename(os.readlink(f"/proc/{p}/cwd")))
        except OSError:
            pass
    return comandos, carpetas


def nombra_terminal(q):
    return bool(_NOMBRA_TERMINAL & set(voz_apps.norm(q).split()))


def elegir_terminal(q, ventanas):
    """La terminal que describe q, o None. ventanas: de la última usada a la más vieja. Con varias iguales, la última usada."""
    plano = voz_apps.norm(q)
    term = [c for c in ventanas if es_terminal(c)]
    if not term:
        return None
    marca = _TERM_NOMBRES & set(plano.split())
    term = [c for c in term if any(m in str(c.get("class") or "").lower() for m in marca)] or term   # dice "Kitty" por costumbre
    resto = _TRABAJANDO.sub(" ", plano)
    pide = [w for w in resto.split() if w not in _NOMBRA_TERMINAL | _PALABRAS_SUELTAS]
    ia = next((_IAS[w] for w in pide if w in _IAS), None)
    pide = [w for w in pide if w not in _IAS]
    if not ia and not pide:
        return term[0]
    hijos, pids = _hijos(), [c.get("pid") for c in term]
    dentro = {c["address"]: procesos(c["pid"], hijos) if c.get("pid") and pids.count(c["pid"]) == 1 else ([], set()) for c in term}

    def corre(c):
        titulo = str(c.get("title") or "")
        return (any(re.search(rf"(?:^|[ /]){ia}(?:$|[ .-])", x) for x in dentro[c["address"]][0]) or ia in titulo.lower()
                or ia == "claude" and bool(_MARCA_CLAUDE.match(titulo)))
    if ia:
        term = [c for c in term if corre(c)]
    if pide and term:
        def puntos(c):
            palabras = set(voz_apps.norm(c.get("title")).split())
            for x in dentro[c["address"]][1]:
                palabras |= set(voz_apps.norm(re.sub(r"[-_.]", " ", x)).split())
            return sum(w in palabras for w in pide)
        mejor = max(map(puntos, term))
        term = [c for c in term if puntos(c) == mejor] if mejor * 2 >= len(pide) and mejor else []
    return term[0] if term else None


def elegir(q, ventanas, apps, por_titulo=True, activa=None, minimo=PARECIDO):
    """La ventana que responde a q, o None. por_titulo=False: solo el nombre exacto de la app ("andá a Discord").
    Con dos apps distintas igual de buenas, Dudoso. activa: si ya estás en esa app, va a la otra ventana de la misma.
    minimo: cuánto se tiene que parecer el nombre (para cerrar se pide más que para ir)."""
    pedido = voz_apps._consulta(q)
    plano = voz_apps.norm(q)
    if por_titulo and nombra_terminal(q) and pedido not in _TERMINAL:
        return elegir_terminal(q, ventanas)
    if por_titulo and _TRABAJANDO.search(plano) and not [w for w in _TRABAJANDO.sub(" ", plano).split() if w not in _PALABRAS_SUELTAS]:
        return next((c for c in ventanas if not es_lexa(c)), None)      # "la ventana que estaba usando"
    if not pedido:
        return None
    if pedido in _TERMINAL:
        hits = [c for c in ventanas if es_terminal(c)]
        clave = lambda c: "terminal"
    else:
        navegador = voz_apps.navegador_exe() if voz_apps.es_navegador(q) else ""
        puntos = []
        for c in ventanas:
            a = _app(c, apps)
            p = 100 if navegador and navegador in (str(c.get("class") or "").lower(), a["exe"]) else voz_apps._puntaje(a, pedido)
            titulo = set(voz_apps.norm(c.get("title")).split())
            if por_titulo and p < EXACTO:  # "la ventana de YouTube", "la de LibreWolf con el mail"
                palabras, propias = set(pedido.split()), set(" ".join(a["nombres"]).split())
                if palabras <= titulo | propias:
                    p = max(p, 90 if palabras & propias else 80)
            puntos.append((p, c))
        mejor = max((p for p, _ in puntos), default=0)
        if mejor < (minimo if por_titulo else EXACTO):
            return None
        hits = [c for p, c in puntos if p == mejor]
        clave = lambda c: str(c.get("class") or "").lower()
        if mejor >= EXACTO and len({clave(c) for c in hits}) > 1:
            raise Dudoso(", ".join(dict.fromkeys(nombre(c, apps) for c in hits)))
    if activa and len(hits) > 1:
        hits = [c for c in hits if c["address"] != activa]
    return hits[0] if hits else None


# Editores que marcan lo que no guardaste en el título: "* nota.txt", "nota.txt * — Kate", "● app.py", "[modificado]".
_SIN_GUARDAR = re.compile(r"^\s*[*●•]\s?\S|\s[*●•]\s*[—–-]\s|\s[*●]$|\[(?:modified|modificado|\+)\]|\((?:modified|modificado)\)", re.I)


def sin_guardar(c):
    return bool(_SIN_GUARDAR.search(str((c or {}).get("title") or "")))


_EXPLORADOR = {"biblioteca", "bibliotecas", "explorador", "exploradores", "archivos", "carpeta", "carpetas", "dolphin",
               "dolphins", "documentos", "file manager"}


def alias_cerrar(q):
    """"la biblioteca" o "las carpetas" es el explorador de archivos (Dolphin): así lo dice el usuario."""
    plano = " ".join(w for w in voz_apps_norm(q).split() if w not in ("la", "el", "las", "los", "mi", "mis", "de", "del"))
    return "dolphin" if plano in _EXPLORADOR else q


def voz_apps_norm(q):
    import voz_apps
    return voz_apps.norm(q)


def a_cerrar(q, ventanas=None, apps=None, activa=None):
    """La ventana que cerraría `voz-ventana cerrar Q` (Q ya decodificado; "-" es la actual), o None si no hay una clara."""
    ventanas = clientes() if ventanas is None else ventanas
    if not ventanas:
        return None
    if q == "-":
        return next((c for c in ventanas if c["address"] == activa and not es_lexa(c)), None) \
            or next((c for c in ventanas if not es_lexa(c)), None)
    import voz_apps
    try:
        return elegir(q, ventanas, voz_apps.indice() if apps is None else apps, minimo=80)
    except Dudoso:
        return None

