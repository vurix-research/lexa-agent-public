"""Índice de aplicaciones (.desktop) para el buscador tipo Spotlight. Todo en memoria: se lee una sola vez (precarga) y
se vuelve a leer solo si cambió la fecha de las carpetas. Los iconos se cargan como superficies Cairo de 64 px una vez
(nunca durante el dibujo). Sin dependencias nuevas: Rsvg y Cairo ya están."""
import ast
import glob
import operator
import os
import re
import threading
import unicodedata
from urllib.parse import unquote

import cairo

HOME = os.path.expanduser("~")
CARPETAS = ["/usr/share/applications", "/usr/local/share/applications", os.path.join(HOME, ".local/share/applications"),
            "/var/lib/flatpak/exports/share/applications", os.path.join(HOME, ".local/share/flatpak/exports/share/applications")]
TEMAS = [os.path.join(HOME, ".local/share/icons/WhiteSur-dark"), "/usr/share/icons/WhiteSur-dark",
         os.path.join(HOME, ".local/share/icons/hicolor"),       # iconos de apps propias (Paddock, Lexa)
         "/usr/share/icons/hicolor", "/usr/share/icons/breeze", "/usr/share/icons/Adwaita"]
_lock = threading.Lock()
_indice, _mtimes = [], None


def _norm(s):
    s = unicodedata.normalize("NFD", (s or "").lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _firma():
    out = []
    for c in CARPETAS:
        try:
            out.append(os.stat(c).st_mtime_ns)
        except OSError:
            out.append(0)
    return tuple(out)


def _leer(path):
    d, en = {}, False
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for ln in f:
                ln = ln.strip()
                if ln.startswith("["):
                    if en:
                        break
                    en = ln == "[Desktop Entry]"
                    continue
                if en and "=" in ln and not ln.startswith("#"):
                    k, v = ln.split("=", 1)
                    d.setdefault(k.strip(), v.strip())
    except OSError:
        return None
    return d


def _construir():
    vistos, out = set(), []
    for c in CARPETAS:
        for path in sorted(glob.glob(os.path.join(c, "*.desktop"))):
            id_ = os.path.basename(path)[:-8]
            if id_ in vistos:
                continue
            d = _leer(path)
            if not d or d.get("Type", "Application") != "Application":
                continue
            if d.get("NoDisplay", "").lower() == "true" or d.get("Hidden", "").lower() == "true":
                continue
            nombre = d.get("Name[es]") or d.get("Name") or id_
            gen = d.get("GenericName[es]") or d.get("GenericName") or ""
            kw = (d.get("Keywords[es]") or "") + ";" + (d.get("Keywords") or "")
            cat = (d.get("Categories") or "").split(";")[0]
            vistos.add(id_)
            exe = os.path.basename((d.get("Exec") or "").split(" ")[0].strip('"')).lower()
            out.append(dict(id=id_, nombre=nombre, gen=gen, cat=cat, icono=d.get("Icon", ""), n=_norm(nombre),
                            g=_norm(gen), kw=_norm(kw.replace(";", " ")), wm=_norm(d.get("StartupWMClass", "")), exe=exe))
    out.sort(key=lambda a: a["n"])
    return out


def indice():
    """Lista de apps; se relee solo si cambió alguna carpeta (cuesta ~20 ms una vez)."""
    global _indice, _mtimes
    f = _firma()
    if _mtimes != f:
        with _lock:
            _indice, _mtimes = _construir(), f
    return _indice


def buscar_apps(q, n=7):
    q = _norm(q).strip()
    if not q:
        return []
    pts, uso = [], {i: k for k, i in enumerate(_habituales or habituales())}
    for a in indice():
        nombre = a["n"]
        if nombre.startswith(q) or _norm(nombre_corto(a["nombre"])).startswith(q):      # «lib» encuentra «Navegador web LibreWolf»
            p = 100
        elif a["g"].startswith(q) or any(w.startswith(q) for w in re.split(r"[\s\-_.]+", nombre)):
            p = 80
        elif q in nombre:
            p = 60
        elif q in a["g"]:
            p = 45
        elif q in a["kw"]:
            p = 30
        else:
            continue
        pts.append((-p, uso.get(a["id"], len(uso)), len(nombre), a))       # a igual coincidencia, primero la que más se usa
    pts.sort(key=lambda t: t[:3])
    return [t[3] for t in pts[:n]]


def nombre_corto(nombre):
    """«LibreWolf» y no «Navegador web LibreWolf»; «Spotify» y no «Spotify (Launcher)»."""
    c = re.sub(r"\s*\(.*?\)|^navegador web\s+|\s+media player$|\+\+$", "", nombre or "", flags=re.I).strip()
    return c[:1].upper() + c[1:] if c else nombre


# apps de siempre, por si Buscar todavía no tiene historia: de cada grupo, la primera que esté instalada
_DE_SIEMPRE = (("librewolf", "firefox"), ("google-chrome", "chromium"), ("com.anthropic.Claude", "claude-desktop"), ("discord",),
               ("spotify-launcher", "spotify"), ("org.kde.dolphin", "org.gnome.Nautilus", "thunar"), ("obsidian",), ("kitty", "Alacritty"),
               ("org.gnome.Calculator",), ("org.gnome.TextEditor",), ("libreoffice-startcenter",), ("mpv", "vlc"))


_habituales = []                           # ids de apps, de la más usada a la menos: se rehace cada vez que se abre Buscar


def habituales(registro=None):
    """Ids de las apps que más se abren desde Buscar (se cuentan en el registro de la barra) y después las de siempre."""
    if registro is None:
        from .fuentes import ruta_log
        registro = ruta_log()
    usos = {}
    for r in (registro + ".1", registro):
        try:
            with open(r, encoding="utf-8", errors="replace") as f:
                for i in re.findall(r" lanza gtk-launch (\S+)", f.read()):
                    usos[i] = usos.get(i, 0) + 1
        except OSError:
            continue
    ids = {a["id"]: a for a in indice()}
    orden = sorted((i for i in usos if i in ids), key=lambda i: -usos[i])
    for grupo in _DE_SIEMPRE:
        i = next((i for i in grupo if i in ids), None)
        if i and i not in orden:
            orden.append(i)
    _habituales[:] = orden
    return orden


def sugeridas(n=6, registro=None):
    """Las apps que muestra Buscar antes de escribir."""
    ids = {a["id"]: a for a in indice()}
    return [ids[i] for i in habituales(registro)[:n]]


# ---------------------------------------------------------------- iconos
def _ruta_icono(nombre, temas=None):
    if not nombre:
        return None
    if os.path.isabs(nombre):
        return nombre if os.path.exists(nombre) else None
    for t in (temas or TEMAS):
        for sub in ("apps/scalable", "apps/128", "apps/64", "apps/48", "apps/32", "apps/22", "apps/16", "apps"):
            for ext in (".svg", ".png"):
                p = os.path.join(t, sub, nombre + ext)
                if os.path.exists(p):
                    return p
        g = glob.glob(os.path.join(t, "*", "apps", nombre + ".*")) + glob.glob(os.path.join(t, "*", "*", "apps", nombre + ".*"))
        g = [x for x in g if x.endswith((".svg", ".png"))]
        if g:
            return sorted(g, key=lambda x: ("scalable" not in x, x))[0]
    for ext in (".png", ".svg", ".xpm"):
        if temas:
            break
        p = "/usr/share/pixmaps/" + nombre + ext
        if os.path.exists(p):
            return p
    return None


def _superficie(ruta, TAM):
    try:
        if ruta.endswith(".png"):
            src = cairo.ImageSurface.create_from_png(ruta)
            w, h = src.get_width(), src.get_height()
            sf = cairo.ImageSurface(cairo.FORMAT_ARGB32, TAM, TAM)
            cr = cairo.Context(sf)
            k = TAM / max(w, h)
            cr.translate((TAM - w * k) / 2, (TAM - h * k) / 2)
            cr.scale(k, k)
            cr.set_source_surface(src, 0, 0)
            cr.get_source().set_filter(cairo.FILTER_BEST)
            cr.paint()
            return sf
        if ruta.endswith(".svg"):
            import gi
            gi.require_version("Rsvg", "2.0")
            from gi.repository import Rsvg
            h = Rsvg.Handle.new_from_file(ruta)
            sf = cairo.ImageSurface(cairo.FORMAT_ARGB32, TAM, TAM)
            cr = cairo.Context(sf)
            try:
                r = Rsvg.Rectangle()
                r.x, r.y, r.width, r.height = 0, 0, TAM, TAM
                h.render_document(cr, r)
            except AttributeError:
                dim = h.get_dimensions()
                cr.scale(TAM / max(1, dim.width), TAM / max(1, dim.height))
                h.render_cairo(cr)
            return sf
    except Exception:
        return None
    return None


def precargar():
    """Índice e íconos de los avisos y de todas las apps, en un hilo: así ni Avisos ni Buscar esperan al disco."""
    precargar_avisos()
    precargar_apps()


# ---------------------------------------------------------------- archivos recientes y calculadora
def _xbel():
    """recently-used.xbel de GTK: $XDG_DATA_HOME (o ~/.local/share). Se resuelve en cada búsqueda (las pruebas usan uno temporal)."""
    return os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local/share"), "recently-used.xbel")


def recientes(q, n=3):
    q = _norm(q).strip()
    if len(q) < 2:
        return []
    try:
        txt = open(_xbel(), encoding="utf-8", errors="replace").read()
    except OSError:
        return []
    out = []
    for href in reversed(re.findall(r'<bookmark href="file://([^"]+)"', txt)):
        p = unquote(href)
        nom = os.path.basename(p)
        if q in _norm(nom) and os.path.exists(p):
            out.append(dict(ruta=p, nombre=nom, carpeta=os.path.basename(os.path.dirname(p))))
            if len(out) >= n:
                break
    return out


_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Mod: operator.mod, ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos}
TOPE_CUENTA = 1e60                         # más grande no se lee, y encadenando potencias la barra quedaba trabada


def calcular(s):
    """Resultado de una cuenta ('12*3+4', '2^8') o None. Solo números y operadores; nunca ejecuta nada."""
    s = (s or "").replace(",", ".").replace("^", "**").replace("x", "*").strip()
    if not s or not re.fullmatch(r"[0-9+\-*/(). %]+", s) or not re.search(r"\d\s*[+\-*/%]", s):
        return None

    def ev(n, prof=0):
        if prof > 20:
            raise ValueError
        if isinstance(n, ast.Expression):
            return ev(n.body, prof + 1)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            a, b = ev(n.left, prof + 1), ev(n.right, prof + 1)
            if isinstance(n.op, ast.Pow) and abs(b) > 100:
                raise ValueError
            r = _OPS[type(n.op)](a, b)
            if isinstance(r, complex) or not abs(r) <= TOPE_CUENTA:      # raíz de un negativo, infinito o demasiado grande
                raise ValueError
            return r
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.operand, prof + 1))
        raise ValueError
    try:
        v = ev(ast.parse(s, mode="eval"))
    except Exception:
        return None
    if isinstance(v, float):
        v = round(v, 10)
        if v == int(v) and abs(v) < 1e15:
            v = int(v)
    return str(v).replace(".", ",") if isinstance(v, float) else str(v)


# ---------------------------------------------------------------- icono por origen de un aviso
# Cadena: 1) mapeo del usuario (~/.config/lexa/iconos-avisos.json: "nombre de app" -> nombre de icono o ruta),
# 2) campo icono del aviso (nombre, ruta o file://; el demonio guarda ahí también los hints desktop-entry/image-path),
# 3) .desktop por id / Name / StartupWMClass / Exec, 4) tema (WhiteSur-dark, hicolor...) con el nombre de la app,
# 5) placa de color con un dibujo. Todo se normaliza UNA vez a squircle tipo macOS y queda en memoria (TAM_AV px).
TAM_AV = 96
MAPEO = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config"), "lexa", "iconos-avisos.json")
_ICONO_LEXA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "arte", "lexa-nudo.png")
MAPEO_INICIAL = {
    "_ayuda": "nombre de app (como llega en el aviso, sin importar mayúsculas) -> nombre de icono del tema o ruta a .png/.svg",
    "fish": "fish",
    "lexa": _ICONO_LEXA,
    "lexa agent": _ICONO_LEXA,
    "voz": _ICONO_LEXA,
    "lex": _ICONO_LEXA,
    "claude": "claude-desktop",          # el logo de ahora; el del tema WhiteSur es el viejo
    "calendario": "calendar",
    "hyprpicker": "color-picker",
    "cachyos update": "system-software-update",
    "notify-send": "preferences-system-notifications",
    "musica": "multimedia-audio-player",
}
_BASE = {_norm(k): v for k, v in MAPEO_INICIAL.items() if not k.startswith("_")}   # lo del usuario pisa esto
_por_app = {}                              # (app, icono) -> superficie
_por_ruta = {}                             # ruta -> superficie: la misma imagen no se lee ni se guarda dos veces
_mapeo = [None, None]          # [mtime, dict]
_nombres = {}                  # nombre técnico -> nombre en pantalla ("_nombres" del mapeo)


def _leer_mapeo():
    import json
    try:
        mt = os.stat(MAPEO).st_mtime_ns
    except OSError:
        try:
            os.makedirs(os.path.dirname(MAPEO), exist_ok=True)
            with open(MAPEO, "w", encoding="utf-8") as f:
                json.dump(MAPEO_INICIAL, f, ensure_ascii=False, indent=2)
            mt = os.stat(MAPEO).st_mtime_ns
        except OSError:
            return {_norm(k): v for k, v in MAPEO_INICIAL.items()}
    if _mapeo[0] != mt:
        _nombres.clear()
        try:
            with open(MAPEO, encoding="utf-8") as f:
                d = json.load(f)
            _nombres.update({_norm(k): str(v) for k, v in (d.get("_nombres") or {}).items() if v})
            _mapeo[1] = dict(_BASE, **{_norm(k): str(v) for k, v in d.items() if not k.startswith("_") and v})
        except (OSError, ValueError):
            _mapeo[1] = dict(_BASE)
        _mapeo[0] = mt
        _por_app.clear()        # el usuario editó el mapeo: se vuelve a resolver
        _por_ruta.clear()
    return _mapeo[1]


_CATS = ("apps", "status", "devices", "places", "preferences", "categories", "mimes")


def _ruta_tema(nombre, temas=None):
    """Como _ruta_icono pero también busca fuera de apps/ (status, devices...) y acepta file:// y rutas."""
    if not nombre:
        return None
    if nombre.startswith("file://"):
        nombre = unquote(nombre[7:])
    r = _ruta_icono(nombre, temas)
    if r or os.path.isabs(nombre):
        return r
    for t in (temas or TEMAS):
        for c in _CATS[1:]:
            for sub in ("scalable", "128", "64", "48", "32"):
                for ext in (".svg", ".png"):
                    p = os.path.join(t, c, sub, nombre + ext)
                    if os.path.exists(p):
                        return p
    return None


def trazar_squircle(cr, x, y, s, n=5.0, pasos=96):
    """Superelipse |x|^n + |y|^n = 1 (la forma de los iconos de macOS)."""
    import math
    a = s / 2
    cx, cy = x + a, y + a
    cr.new_path()
    for i in range(pasos):
        t = 2 * math.pi * i / pasos
        c, sn = math.cos(t), math.sin(t)
        px = cx + a * math.copysign(abs(c) ** (2 / n), c)
        py = cy + a * math.copysign(abs(sn) ** (2 / n), sn)
        (cr.move_to if i == 0 else cr.line_to)(px, py)
    cr.close_path()


def _forma(sf):
    """(cobertura, esquinas_opacas) de una superficie ARGB32 cuadrada."""
    sf.flush()
    d, w, st = sf.get_data(), sf.get_width(), sf.get_stride()
    paso = max(1, w // 48)
    tot = lleno = 0
    for y in range(0, w, paso):
        fila = y * st
        for x in range(0, w, paso):
            tot += 1
            if d[fila + x * 4 + 3] > 128:
                lleno += 1
    k = max(1, w // 32)
    esq = sum(d[yy * st + xx * 4 + 3] for xx, yy in ((k, k), (w - 1 - k, k), (k, w - 1 - k), (w - 1 - k, w - 1 - k))) / 4
    return lleno / max(1, tot), esq > 128


def _grafito(o, lado):
    g = cairo.LinearGradient(0, o, 0, o + lado)
    g.add_color_stop_rgb(0, .25, .25, .27)
    g.add_color_stop_rgb(1, .13, .13, .14)
    return g


def _borde_negro(sf):
    """¿El ícono llega al borde con un fondo casi negro?"""
    sf.flush()
    d, w, st = sf.get_data(), sf.get_width(), sf.get_stride()
    m = max(1, w // 14)
    pts = [(w // 2, m), (w // 2, w - 1 - m), (m, w // 2), (w - 1 - m, w // 2)]
    return all(d[y * st + x * 4 + 3] > 200 and max(d[y * st + x * 4:y * st + x * 4 + 3]) < 26 for x, y in pts)


def _a_squircle(src):
    """Normaliza un icono al lenguaje macOS (una sola vez, al cachear):
    - cuadrado lleno o redondeado borde a borde -> recorte squircle al 86 % (mismo tamaño óptico que WhiteSur);
    - ya con forma de icono del tema (cubre 62-85 %) -> tal cual;
    - forma libre (logo suelto) -> sobre una placa squircle oscura de vidrio."""
    cob, esq = _forma(src)
    T = TAM_AV
    if 0.62 <= cob < 0.85 and not esq:
        return src
    sf = cairo.ImageSurface(cairo.FORMAT_ARGB32, T, T)
    cr = cairo.Context(sf)
    lado = T * .86
    o = (T - lado) / 2
    if cob >= 0.85 or esq:
        trazar_squircle(cr, o, o, lado)
        cr.clip()
        oscuro = _borde_negro(src)
        if oscuro:                                       # fondo negro (el de Lexa): sobre las tarjetas se perdía; ahora es grafito
            cr.set_source(_grafito(o, lado))
            cr.paint()
        k = lado / src.get_width()
        cr.translate(o, o)
        cr.scale(k, k)
        cr.set_source_surface(src, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_BEST)
        cr.set_operator(cairo.OPERATOR_SCREEN if oscuro else cairo.OPERATOR_OVER)
        cr.paint()
        return sf
    trazar_squircle(cr, o, o, lado)
    cr.set_source(_grafito(o, lado))
    cr.fill_preserve()
    cr.set_source_rgba(1, 1, 1, .14)
    cr.set_line_width(1)
    cr.stroke()
    li = lado * .66
    k = li / src.get_width()
    cr.translate((T - li) / 2, (T - li) / 2)
    cr.scale(k, k)
    cr.set_source_surface(src, 0, 0)
    cr.get_source().set_filter(cairo.FILTER_BEST)
    cr.paint()
    return sf


# quien no tiene ícono propio lleva una placa de color con un dibujo blanco, como los de Ajustes de Apple (nunca una letra)
_TONOS = {"gris": ((.60, .60, .63), (.40, .40, .43)), "azul": ((.42, .66, .98), (.18, .43, .88)), "verde": ((.46, .80, .55), (.22, .60, .36)),
          "rojo": ((.97, .50, .47), (.84, .28, .27)), "naranja": ((.99, .72, .38), (.91, .50, .17)), "violeta": ((.76, .67, .98), (.53, .42, .87)),
          "celeste": ((.36, .84, .90), (.10, .58, .80))}
_PLACAS = {"hyprland": ("gota", "celeste"), "hyprwhspr": ("mic", "naranja"), "dictado": ("mic", "naranja"), "equipo": ("personas", "violeta"),
           "respaldo": ("disco", "gris"), "cerrar": ("ventana", "gris"), "sistema": ("engranaje", "gris"), "correo": ("sobre", "azul")}
_PISTAS = (("bater|power|energ", "rayo", "verde"), ("wi-?fi|network|red |vpn", "wifi", "azul"), ("bluetooth|bluez", "bt", "azul"),
           ("volum|audio|sonido|sound", "parlante", "rojo"), ("mail|correo", "sobre", "azul"), ("calend|agenda|evento|event", "calendario", "rojo"),
           ("updat|actualiz|descarg|download", "descarga", "azul"), ("mic|dict|voz|voice", "mic", "naranja"), ("music|player", "nota", "rojo"),
           ("captur|screenshot|pantalla|display|brillo", "pantalla", "azul"), ("backup|disco|disk", "disco", "gris"),
           ("error|warning|critical|falla", "alerta", "naranja"), ("term|shell|consol", "terminal", "gris"), ("clave|lock|segur", "candado", "gris"),
           ("window|ventana", "ventana", "gris"), ("setting|ajuste|config", "engranaje", "gris"), ("web|browser|naveg", "mundo", "azul"))


def _placa(app, icono_campo=""):
    """Ícono de respaldo: el dibujo sale de quién es o de lo que dice su nombre; si no se sabe, una campana."""
    n = _norm(app)
    dib, tono = _PLACAS.get(n) or next(((g, t) for pat, g, t in _PISTAS if re.search(pat, f"{n} {_norm(os.path.basename(icono_campo or ''))}")),
                                       ("campana", "gris"))
    return placa(dib, tono)


_hechas = {}


def placa(dib, tono="gris"):
    """Cuadrado de color con un dibujo blanco, como los íconos de Ajustes de Apple."""
    if (dib, tono) in _hechas:
        return _hechas[dib, tono]
    from . import iconos
    T = TAM_AV
    sf = cairo.ImageSurface(cairo.FORMAT_ARGB32, T, T)
    cr = cairo.Context(sf)
    lado = T * .86
    o = (T - lado) / 2
    trazar_squircle(cr, o, o, lado)
    g = cairo.LinearGradient(0, o, 0, o + lado)
    g.add_color_stop_rgb(0, *_TONOS[tono][0])
    g.add_color_stop_rgb(1, *_TONOS[tono][1])
    cr.set_source(g)
    cr.fill()
    d = lado * .58
    iconos.glifo(cr, dib, (T - d) / 2, (T - d) / 2, d, (1, 1, 1, 1))
    _hechas[dib, tono] = sf
    return sf


def _cargar_av(ruta):
    if not ruta:
        return None
    try:
        src = _superficie_t(ruta, TAM_AV)
        return _a_squircle(src) if src is not None else None
    except Exception:
        return None


def _superficie_t(ruta, tam):
    return _superficie(ruta, tam)


def _desktop_de(app):
    n = _norm(app)
    if not n:
        return None
    guion = n.replace(" ", "-")
    exactos, aprox = [], []
    for a in indice_completo():
        ids = {a["id"].lower(), a["id"].lower().split(".")[-1]}
        if n in (a["n"], a["wm"], a["exe"]) or n in ids or guion in ids:
            exactos.append(a)
        elif len(n) > 3 and (a["n"].startswith(n) or n.startswith(a["n"])):
            aprox.append(a)
    for a in exactos + aprox:
        if a["icono"]:
            return a["icono"]
    return None


_completo, _firma_c = [], None


def indice_completo():
    """Como indice() pero sin descartar NoDisplay (apps que solo mandan avisos: helpers, demonios)."""
    global _completo, _firma_c
    f = _firma()
    if _firma_c != f:
        vis = {a["id"] for a in indice()}
        extra = []
        for c in CARPETAS:
            for path in glob.glob(os.path.join(c, "*.desktop")):
                id_ = os.path.basename(path)[:-8]
                if id_ in vis:
                    continue
                d = _leer(path)
                if not d or not d.get("Icon"):
                    continue
                vis.add(id_)
                extra.append(dict(id=id_, nombre=d.get("Name") or id_, icono=d.get("Icon", ""), n=_norm(d.get("Name") or id_),
                                  wm=_norm(d.get("StartupWMClass", "")),
                                  exe=os.path.basename((d.get("Exec") or "").split(" ")[0].strip('"')).lower()))
        _completo, _firma_c = indice() + extra, f
    return _completo


_GENERICOS = {"electron", "application-x-executable", "image-missing", "dialog-information", "dialog-warning", "dialog-error",
              "utilities-terminal", "preferences-desktop-notification"}      # no dicen de quién es: si la app tiene su ícono, gana ese


def nombre_de_app(app):
    """Cómo se muestra quien mandó el aviso: «Paddock» y no «paddock-terminal-dashboard». Lo que diga `_nombres` del archivo de
    mapeo, el nombre de su .desktop o el mismo texto con mayúscula."""
    _leer_mapeo()
    n = _norm(app)
    if not n:
        return "Aviso"
    if n in _nombres:
        return _nombres[n]
    propio = next((a["nombre"] for a in indice_completo() if n in (a["n"], a["wm"], a["id"].lower(), a["id"].lower().split(".")[-1])), None)
    if propio:
        return nombre_corto(propio)
    return app if app != app.lower() else app.replace("-", " ").replace("_", " ").capitalize()


def resolver(app, icono_campo=""):
    """Ruta del icono para (app, icono) o None, siguiendo la cadena de arriba (sin cargar imágenes)."""
    mapa = _leer_mapeo()
    n = _norm(app)
    if n in mapa:
        r = _ruta_tema(os.path.expanduser(mapa[n]))
        if r:
            return r
    nom = _desktop_de(app) if app else None
    if icono_campo and not (nom and _norm(icono_campo) in _GENERICOS):
        r = _ruta_tema(icono_campo)
        if r:
            return r
    cands = [c for c in (nom, n, n.replace(" ", "-"), n.replace(" ", "")) if c]
    for temas in (TEMAS[:2], None):            # primero el estilo macOS (WhiteSur), después hicolor/breeze/pixmaps
        for cand in cands:
            r = _ruta_tema(cand, temas)
            if r:
                return r
    return None


def icono_de_app(app, icono_campo=""):
    """Superficie TAM_AV x TAM_AV (squircle macOS) de quien mandó el aviso. Nunca None: sin icono, una placa con dibujo.
    Primera vez por app: lee disco (precargar_avisos lo hace en un hilo); después, memoria."""
    k = (_norm(app), icono_campo or "")
    sf = _por_app.get(k)
    if sf is not None:
        return sf
    _leer_mapeo()
    r = resolver(app, icono_campo)
    if r not in _por_ruta:
        _por_ruta[r] = _cargar_av(r)
    sf = _por_ruta.get(r) or _placa(app, icono_campo)
    _por_app[k] = sf
    return sf


def precargar_avisos():
    """Iconos de todas las apps que aparecen en el historial (en el hilo de cargas, al arrancar y cada 45 s)."""
    try:
        from .avisos import historial as H
        _leer_mapeo()                     # si el usuario editó el JSON, esto vacía la caché y se vuelve a resolver acá
        vistos = set()
        for k in (("Spotify", ""), ("Música", ""), ("Lexa", "")):        # música y la propia Lexa, aunque no haya avisos
            icono_de_app(*k)
        for e in H.Historial(H.ruta_historial()).copia():
            k = (e.get("app") or "", e.get("icono") or "")
            if k not in vistos:
                vistos.add(k)
                icono_de_app(*k)
    except Exception:
        pass


def precargar_apps():
    """Los íconos de todas las apps (los que ya están en memoria no se vuelven a leer)."""
    for a in indice():
        try:
            icono_de_app(a["nombre"], a["icono"])
        except Exception:
            continue


def limpiar_markdown(s):
    """Texto de un aviso sin marcas de markdown crudo ('**', '`', '#', enlaces) y en un solo renglón."""
    s = s or ""
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"(?m)^\s{0,3}#{1,6}\s*", "", s)
    s = re.sub(r"(\*\*|__|`)", "", s)
    s = re.sub(r"(?m)^\s*[-*]\s+", "· ", s)
    s = re.sub(r"[-=]{4,}", " ", s)
    return re.sub(r"\s+", " ", s).strip()
