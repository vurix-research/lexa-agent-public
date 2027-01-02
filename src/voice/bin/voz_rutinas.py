"""Rutinas de Lexa: varias órdenes que se piden siempre juntas, guardadas con un nombre para decirlas de una. Sin IA.

Una rutina guarda FRASES, nunca comandos: al ejecutarla cada frase se vuelve a resolver y a filtrar como si se dijera.
Salen de dos lados: "guardá lo último como rutina X" (origen "voz") o la detección sola sobre log.txt (origen "auto").
En ~/.config/voz/rutinas.json (VOZ_RUTINAS lo cambia, para pruebas); las borradas, al lado, para no volver a crearlas.
"""
import base64
import datetime
import difflib
import json
import os
import re
import time
import unicodedata

MAX_RUTINAS = 40
MAX_PASOS = 6
MAX_PISTAS = 3
SEGUIDAS_S = 60        # órdenes de una misma tanda: cada una a esto o menos de la anterior
RECIENTE_S = 180       # "guardá lo último": la última orden no puede ser más vieja
SEPARADAS_S = 30 * 60  # dos usos de una secuencia cuentan aparte si los separa esto
USO_DOBLE_S = 20       # la charla prueba una frase antes de hacerla: eso es un solo uso
MIN_PARECIDO = 0.85

_LINEA = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) \| (.*?) \| ([A-Z][A-Z-]*(?: \([a-z-]+\))?)(?::\s*(.*))?$")
_CON_IA = ("OK-IA", "OK-APR", "OK-CHARLA (ia)")   # pasó algo en el medio que no es un paso: corta la tanda

# Frases que nunca entran solas en una rutina (cierran, borran, mandan, pagan, dependen del momento o enseñan algo).
_FRASE_NO = re.compile(
    r"\b(?:cerr\w*|cierr\w*|borr\w*|elimin\w*|vaci\w*|envi\w*|mand\w* (?:el|un|este|ese)? ?(?:mail|mensaje|correo|whatsapp)|"
    r"mail|correo|pag(?:a|ar|ame|alo|ala|o)|compr\w*|apag\w*|reinici\w*|suspend\w*|deshac\w*|volve|olvid\w*|cuando digo|"
    r"rutina\w*|receta\w*|clic|click|piloto|encargate)\b|^(?:si|no|ok|dale|listo)$")
# Comandos que tampoco: lo que contesta, escribe, edita, agenda, manda o maneja otro piloto.
_COMANDO_NO = re.compile(
    r"voz-(?:rutinas|receta|piloto|escritorio|huella|aprender|luego|volver|hablar|gmail|mail|accion|carpetas|archivos|"
    r"olvidar|modo-charla|modo-clase|recuperar|ultimo-pdf)|(?<![\w-])(?:cerrar|cerrar-todas|borrar|vaciar\S*)(?![\w-])")


def ruta():
    return os.environ.get("VOZ_RUTINAS") or os.path.expanduser("~/.config/voz/rutinas.json")


def _ruta_borradas():
    return os.path.join(os.path.dirname(os.path.abspath(ruta())), "rutinas-borradas.json")


def _plano(t):
    t = unicodedata.normalize("NFKD", (t or "").casefold())
    return "".join(c for c in t if not unicodedata.combining(c))


_NUMEROS = {"uno": "1", "dos": "2", "tres": "3", "cuatro": "4", "cinco": "5", "seis": "6"}


def clave(nombre):
    """Para comparar: sin tildes, mayúsculas ni signos; "netflix dos" = "netflix 2"."""
    return " ".join(_NUMEROS.get(w, w) for w in re.sub(r"[^\w\s]|_", " ", _plano(nombre)).split())


def _leer(path, vacio):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return vacio
    return d if isinstance(d, type(vacio)) else vacio


def _escribir(path, dato):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(dato, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def listar():
    """{nombre: {"pasos", "creada", "origen", "usos", "pistas"}}."""
    return {n: r for n, r in _leer(ruta(), {}).items() if isinstance(r, dict) and isinstance(r.get("pasos"), list)}


def buscar(nombre):
    """(nombre guardado, rutina) o None. Perdona lo mal oído (parecido >= 0,85), pero nunca cambia un número."""
    d, k = listar(), clave(nombre)
    if not k:
        return None
    for n, r in d.items():
        if clave(n) == k:
            return n, r
    cerca = [(difflib.SequenceMatcher(None, k, clave(n)).ratio(), n) for n in d
             if re.findall(r"\d+", clave(n)) == re.findall(r"\d+", k)]
    if cerca and max(cerca)[0] >= MIN_PARECIDO:
        n = max(cerca)[1]
        return n, d[n]
    return None


def guardar(nombre, pasos, origen="voz", ahora=None):
    """Guarda (o reemplaza) la rutina. (ok, mensaje)."""
    nombre = " ".join((nombre or "").split()).strip(" .,;:!?¿¡\"'«»")
    k = clave(nombre)
    pasos = [" ".join(p.split()) for p in pasos or [] if p and p.strip()]
    if (len(k) < 2 or len(k.split()) > 4 or k in ("eso", "esto", "rutina", "rutinas", "todo")
            or not nombre_decible(k)):
        return False, "Ese nombre no sirve: de una a cuatro palabras, sin «calendario», «agenda», «tarea» ni «lista»."
    if not 1 <= len(pasos) <= MAX_PASOS:
        return False, f"Una rutina tiene de 1 a {MAX_PASOS} pasos."
    d = listar()
    for n in [n for n in d if clave(n) == k]:
        del d[n]
    if len(d) >= MAX_RUTINAS:
        return False, f"Ya hay {MAX_RUTINAS} rutinas: borrá alguna."
    d[nombre] = {"pasos": pasos, "creada": (ahora or datetime.datetime.now()).strftime("%Y-%m-%d"), "origen": origen,
                 "usos": 0, "pistas": 0}
    _escribir(ruta(), d)
    if origen == "voz":   # si la había borrado y ahora la pide de nuevo, deja de estar vetada
        veto = _leer(_ruta_borradas(), [])
        nuevo = [v for v in veto if [clave(p) for p in v] != [clave(p) for p in pasos]]
        if nuevo != veto:
            _escribir(_ruta_borradas(), nuevo)
    return True, ""


def borrar(nombre):
    """Borra la rutina y anota sus pasos para que la detección no la vuelva a crear. Devuelve su nombre o None."""
    hallada = buscar(nombre)
    if not hallada:
        return None
    d = listar()
    del d[hallada[0]]
    _escribir(ruta(), d)
    _escribir(_ruta_borradas(), (_leer(_ruta_borradas(), []) + [hallada[1]["pasos"]])[-200:])
    return hallada[0]


def registrar_uso(nombre, ahora=None):
    d = listar()
    t = time.time() if ahora is None else ahora
    if nombre in d and t - float(d[nombre].get("ultimo_uso") or 0) > USO_DOBLE_S:
        d[nombre]["usos"] = int(d[nombre].get("usos") or 0) + 1
        d[nombre]["ultimo_uso"] = t
        _escribir(ruta(), d)


# ------------------------------------------------------------------ lo que se dice

_ANTES = re.compile(r"^(?:(?:lexa|alexa|bueno|che|dale|eh|ok|por favor|ahora)\s+)+")
_DESPUES = re.compile(r"(?:\s+(?:lexa|alexa|por favor|porfa|dale|gracias|che))+$")
_VERBO = r"(?:hace|haceme|haz|hacer|corre|correme|correr|ejecuta|ejecutame|ejecutar|lanza|lanzame|arranca|activa|pone|poneme)"
_RE_EJECUTAR = re.compile(r"^(?:(?P<v>" + _VERBO + r")\s+(?:(?:la|mi)\s+)?)?rutina\s+(?:(?:llamada|de nombre)\s+)?(?P<n>.+)$")
_RE_GUARDAR = re.compile(
    r"^(?:guarda|guardame|guardar|anota|anotame|arma|armame|crea|creame|graba|grabame|memoriza)\s+"
    r"(?:eso|esto|lo ultimo|lo que hice|lo que acabo de hacer|lo que hicimos)\s+como\s+(?:(?:la|una)\s+)?rutina\s+"
    r"(?:(?:llamada|de nombre)\s+)?(?P<n>.+)$")
_RE_BORRAR = re.compile(r"^(?:olvida|olvidate de|olvidar|borra|borrame|borrar|elimina|eliminame|eliminar|saca|quita)\s+"
                        r"(?:(?:la|mi)\s+)?rutina\s+(?:(?:llamada|de nombre|de)\s+)?(?P<n>.+)$")
_RE_LISTAR = re.compile(r"^(?:que rutinas (?:tenes|hay|tengo|tenemos)(?: guardadas)?|cuales son (?:las|mis|tus) rutinas|"
                        r"(?:decime|mostrame|lista|listame) (?:las|mis|tus) rutinas)$")
# "la rutina de la mañana es larga", "rutina de ejercicios": charla, no un nombre.
_NO_NOMBRE_INICIO = {"de", "del", "para", "es", "que", "como", "no", "y", "o", "en", "con", "me", "te", "se", "al", "mas",
                     "muy", "era", "esta", "esa", "diaria", "semanal", "a", "por"}
_NO_NOMBRE = {"calendario", "agenda", "tarea", "tareas", "lista"}
_EN_SITIO = re.compile(r"\ben (?:youtube|spotify|netflix|google)$")   # "poneme rutina de piernas en YouTube": un video


def nombre_decible(k):
    """¿Con ese nombre (ya en limpio) «rutina X» se entiende como una rutina? Lo mismo que exige pedido()."""
    palabras = k.split()
    return bool(palabras) and not (len(palabras) > 4 or palabras[0] in _NO_NOMBRE_INICIO or _NO_NOMBRE & set(palabras)
                                   or "y" in palabras or _EN_SITIO.search(k))


def pedido(texto):
    """None, ("EJECUTAR", nombre), ("GUARDAR", nombre), ("BORRAR", nombre) o ("LISTAR",)."""
    crudos, planos = [], []
    for w in unicodedata.normalize("NFC", texto or "").split():
        p = re.sub(r"[^\w]", "", _plano(w))
        if p:
            crudos.append(w.strip(" .,;:!?¿¡\"'«»()").lower())
            planos.append(p)
    t = " ".join(planos)
    m = _ANTES.match(t)
    saltar = len(m.group(0).split()) if m else 0
    t = _DESPUES.sub("", _ANTES.sub("", t))
    if not t:
        return None
    if _RE_LISTAR.match(t):
        return ("LISTAR",)
    for accion, rx in (("GUARDAR", _RE_GUARDAR), ("BORRAR", _RE_BORRAR), ("EJECUTAR", _RE_EJECUTAR)):
        m = rx.match(t)
        if not m:
            continue
        palabras = m.group("n").split()
        if not nombre_decible(m.group("n")):
            return None
        i = saltar + len(t[:m.start("n")].split())
        return accion, " ".join(crudos[i:i + len(palabras)])
    return None


def _decible(nombre):
    return re.sub(r"[\"'`$\\]", "", nombre)


def enganche(texto, paso):
    """Lo que hace voz_clave con una frase: ([(frase, comando), ...], texto) o None si no es de rutinas.
    paso(frase) resuelve una orden por el camino local, sin IA: [(frase, comando)] o None."""
    p = pedido(texto)
    if not p:
        return None
    if p[0] == "LISTAR":
        return [("qué rutinas hay", "voz-rutinas listar")], "qué rutinas hay"
    nombre = p[1]
    if p[0] in ("GUARDAR", "BORRAR"):
        frase = ("guardá lo último como rutina " if p[0] == "GUARDAR" else "olvidá la rutina ") + nombre
        b64 = base64.urlsafe_b64encode(nombre.encode("utf-8")).decode("ascii")
        return [(frase, f"voz-rutinas {p[0].lower()} b64:{b64}")], frase
    frase = "rutina " + nombre

    def decir(mensaje):
        return [(frase, "voz-hablar '" + _decible(mensaje) + "'")], frase

    hallada = buscar(nombre)
    if not hallada:
        # "rutina X" a secas sin ninguna así sigue de largo (puede ser charla); con "hacé/corré" se contesta.
        return None if re.match(r"(?:(?:lexa|alexa)\W+)?rutina\b", _plano(texto).strip(" ¿¡")) else decir(f"No tengo la rutina {nombre}.")
    nombre, r = hallada
    todo = []
    for f in r["pasos"][:MAX_PASOS]:
        res = None if pedido(f) else paso(f)
        if not res:
            return decir(f"La rutina {nombre} tiene un paso que ya no entiendo: {f}.")
        todo += res
    if not todo:
        return decir(f"La rutina {nombre} está vacía.")
    registrar_uso(nombre)
    return todo, " ".join(f for f, _ in todo)


def pista(etiqueta):
    """Tras una orden que es el primer paso de una rutina automática sin estrenar: una línea para avisarlo (3 veces)."""
    d, e = listar(), clave(etiqueta)
    for n, r in d.items():
        pasos = r["pasos"]
        if (r.get("origen") == "auto" and not r.get("usos") and int(r.get("pistas") or 0) < MAX_PISTAS
                and len(pasos) >= 2 and e and clave(pasos[0]) == e):
            r["pistas"] = int(r.get("pistas") or 0) + 1
            _escribir(ruta(), d)
            return f"Decí \"rutina {n}\" y hago los {len(pasos)} pasos juntos."
    return ""


# ------------------------------------------------------------------ detección sobre el registro

def _comandos_path():
    for p in (os.environ.get("VOZ_COMANDOS"), os.environ.get("VOZ_CHARLA_COMANDOS"),
              os.path.expanduser("~/.config/voz/comandos.txt")):
        if p and os.path.exists(p):
            return p
    return os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "config", "comandos.txt.ejemplo")


def llave_de(frase):
    """El comando (sin IA) de una frase que puede ir sola en una rutina, o None. Dos formas de decir lo mismo dan igual."""
    if _FRASE_NO.search(clave(frase)):
        return None
    try:
        import voz_clave as v
        import voz_charla_clasificar as c
        comandos = _comandos_path()
        correcciones = os.environ.get("VOZ_CORRECCIONES") or os.path.expanduser("~/.config/voz/correcciones.txt")
        _, _, st, res, texto = v.procesar(frase, comandos, correcciones, usar_ia=False, sin_peligro=True, consumir=False)
        if st != "MATCH" or not res or (v.ultima_fuente == "local" and v.cobertura(texto, res) <= 0.5):
            return None
        fijos, param = v.cargar_comandos(comandos)
        dicho = v.normalizar(frase)
        # Solo si el comando salió de esa plantilla: "move {q}" (agenda) también encaja en "mové esta ventana al 3".
        if dicho not in fijos and any((m := pat.match(dicho)) and "q" in m.groupdict()
                                      and any(cmd.startswith(plantilla.split("{q}")[0]) for _, cmd in res)
                                      for pat, _, plantilla in param):
            return None   # lleva un nombre o una búsqueda que cambia
        for _, cmd in res:
            if c._ORDEN_LIBRE.search(cmd) or _COMANDO_NO.search(cmd) or v._RE_PELIGROSO.search(cmd) or v._sensibles(cmd):
                return None
    except Exception:
        return None
    return " && ".join(cmd for _, cmd in res)


def _ordenes(lineas_log, ahora):
    """(momento, frase) de cada orden hecha sin IA, hasta `ahora`; (momento, None) donde algo corta la tanda."""
    for linea in lineas_log:
        m = _LINEA.match(linea.rstrip("\n"))
        if not m:
            continue
        try:
            t = datetime.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
        if t > ahora:
            continue
        marca = m.group(3)
        if marca in ("OK", "OK-CHARLA"):
            for f in (m.group(4) or "").split(" · "):
                if f.strip() and not pedido(f):   # las órdenes sobre rutinas no son un paso
                    yield t, f.strip()
        elif marca in _CON_IA:
            yield t, None


def _tandas(lineas_log, ahora, llave):
    """[[(momento, llave, frase)]]: órdenes seguidas. Sin paso repetido enseguida."""
    tandas, actual, ultima = [], [], None

    def cerrar():
        if actual:
            tandas.append(list(actual))
        actual.clear()

    for t, frase in _ordenes(lineas_log, ahora):
        k = llave(frase) if frase else None
        if ultima is not None and (t - ultima).total_seconds() > SEGUIDAS_S:
            cerrar()
        ultima = t
        if k is None:
            cerrar()
        elif actual and actual[-1][1] == k:
            actual[-1] = (t, k, actual[-1][2])   # repitió porque no salió: cuenta una vez
        else:
            actual.append((t, k, frase))
    cerrar()
    return tandas


def _contiene(largo, corto):
    n = len(corto)
    return any(tuple(largo[i:i + n]) == tuple(corto) for i in range(len(largo) - n + 1))


def _con_cache(llave):
    cache = {}

    def f(frase):
        if frase not in cache:
            cache[frase] = (llave or llave_de)(frase)
        return cache[frase]
    return f


def detectar(lineas_log, ahora=None, llave=None, todas=False):
    """Secuencias de 2 a 6 órdenes que se repiten: [{"pasos", "llaves", "veces", "dias", "ultima", "cumple"}].
    Cumple si salió en 2 días distintos o 3 veces separadas por más de 30 minutos. todas=True suma las que van camino."""
    ahora = ahora or datetime.datetime.now()
    vistas = {}
    for tanda in _tandas(lineas_log, ahora, _con_cache(llave)):
        for i in range(len(tanda)):
            for j in range(i + 2, min(i + MAX_PASOS, len(tanda)) + 1):
                tramo = tanda[i:j]
                llaves = tuple(x[1] for x in tramo)
                # Un paso repetido (ida y vuelta) o todo lo mismo con otro número (workspace 2, workspace 4) no es rutina.
                if len(set(llaves)) < len(llaves) or len({re.sub(r"\d+", "N", k) for k in llaves}) < 2:
                    continue
                v = vistas.setdefault(llaves, {"momentos": []})
                v["momentos"].append(tramo[0][0])
                v["pasos"] = [x[2] for x in tramo]
    out = []
    for llaves, v in vistas.items():
        separadas = []
        for t in sorted(v["momentos"]):
            if not separadas or (t - separadas[-1]).total_seconds() > SEPARADAS_S:
                separadas.append(t)
        dias = len({t.date() for t in separadas})
        cumple = dias >= 2 or len(separadas) >= 3
        if cumple or (todas and len(separadas) >= 1):
            out.append({"pasos": v["pasos"], "llaves": llaves, "veces": len(separadas), "dias": dias,
                        "ultima": max(v["momentos"]).strftime("%Y-%m-%d %H:%M"), "cumple": cumple})
    # Si la secuencia larga aparece tanto como su pedazo, queda solo la larga.
    out = [c for c in out if not any(len(o["llaves"]) > len(c["llaves"]) and o["cumple"] >= c["cumple"]
                                     and o["veces"] >= c["veces"] and _contiene(o["llaves"], c["llaves"]) for o in out)]
    return sorted(out, key=lambda c: (-c["cumple"], -c["veces"], -c["dias"], -len(c["llaves"])))


_RELLENO = set("abrir abri abre abrime entra entrar anda andate ir a al el la los las un una de del en mi me por pone poneme "
               "activa activar modo subi baja volumen mira mirame mostrame open que y con hace move pasa este esta".split())
_GENERICO = set("workspace escritorio ventana terminal chrome google librewolf navegador carpeta pantalla siguiente".split())


def nombre_para(pasos, existentes=()):
    """Un nombre corto y decible: el modo, la app o el sitio más específico de los pasos."""
    listas = [clave(p).split() for p in pasos]
    nombre = next((" ".join(w[w.index("modo") + 1:][:2]) for w in listas if "modo" in w[:-1]), "")
    for genericas in (_GENERICO, set()):
        for solo_abrir in (True, False):
            if nombre:
                break
            for w in listas:
                if solo_abrir and not (w and w[0] in ("abrir", "abri", "abre", "abrime", "entra")):
                    continue
                utiles = [x for x in w if x not in _RELLENO and x not in genericas and not x.isdigit() and x not in _NO_NOMBRE]
                if utiles and nombre_decible(" ".join(utiles[:2])):
                    nombre = " ".join(utiles[:2])
                    break
    if not nombre or not nombre_decible(clave(nombre)):    # «calendario» no sirve: «rutina calendario» abre el calendario
        nombre = "varios"
    usados = {clave(e) for e in existentes}
    final, n = nombre, 2
    while clave(final) in usados:
        final, n = f"{nombre} {n}", n + 1
    return final


def ultimas(lineas_log, ahora=None):
    """Las frases de la última tanda (2 a 6 órdenes sin IA, la más reciente a 3 minutos o menos) o []."""
    ahora = ahora or datetime.datetime.now()
    # Acá la persona la pide a mano: entra cualquier orden sin IA (al ejecutar se filtra igual), menos un sí o un no.
    tandas = _tandas(lineas_log, ahora, lambda f: None if clave(f) in ("si", "no", "ok", "dale") else clave(f))
    if not tandas or (ahora - tandas[-1][-1][0]).total_seconds() > RECIENTE_S:
        return []
    pasos = [x[2] for x in tandas[-1][-MAX_PASOS:]]
    return pasos if len(pasos) >= 2 else []


def nuevas(candidatas, llave=None):
    """De las candidatas, las que cumplen y no existen ya (ni como parte de otra) ni fueron borradas."""
    llave = _con_cache(llave)
    hechas = [tuple(llave(p) or clave(p) for p in r["pasos"]) for r in listar().values()]
    vetadas = [tuple(llave(p) or clave(p) for p in v) for v in _leer(_ruta_borradas(), [])]
    out = []
    for c in sorted((c for c in candidatas if c["cumple"]), key=lambda c: (-c["veces"], -len(c["llaves"]))):
        k = c["llaves"]
        if k in vetadas or any(_contiene(h, k) for h in hechas):
            continue
        out.append(c)
        hechas.append(k)
    return out


def crear_automaticas(lineas_log, ahora=None, llave=None):
    """Guarda (origen "auto") las que cumplen y faltan. Devuelve [(nombre, pasos)]."""
    llave = _con_cache(llave)
    creadas = []
    for c in nuevas(detectar(lineas_log, ahora, llave), llave):
        nombre = nombre_para(c["pasos"], listar())
        if guardar(nombre, c["pasos"], "auto", ahora)[0]:
            creadas.append((nombre, c["pasos"]))
    return creadas
