import os
import re
import shlex
import sys
import json
import time
import base64
import difflib
import unicodedata
import urllib.request
from urllib.parse import quote_plus, urlparse, parse_qs

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import voz_path  # noqa: F401
import voz_idioma
import voz_llm
import voz_oido
from voz_texto import VOCABULARIO, UMBRAL_VOCAB, corregir as _corregir, normalizar  # noqa: F401

LEXA = {
    "lexa", "lecsa", "leksa", "lekza", "lexxa", "lesa", "lex", "lexi", "lexia",
    "alexa", "alecsa", "aleksa", "alexia", "alex", "elexa",
    "lexah", "leixa", "laxa", "lexsa", "leska", "lexca", "lekse", "lexe",
    "alexia", "alexsa", "aleixa", "alaxa", "aleska", "alexca", "alexy",
    "lessa", "lecsha", "lexha", "elsa", "alesa", "alexis", "lexus", "lecture",
    "lecture", "lectura", "lexus", "lexie", "lesson", "alexis", "rexa", "exa",
}
NUMEROS = {
    "uno": 1, "un": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5,
    "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10,
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "won": 1, "to": 2, "too": 2, "tree": 3, "tri": 3, "free": 3,
    "for": 4, "fore": 4, "fife": 5,
}


def _numeros_volumen():
    """Texto ya normalizado -> número, de 0 a 100, en español e inglés ("setenta y cinco", "seventy five", "75")."""
    es_u = ["cero", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez", "once", "doce",
            "trece", "catorce", "quince", "dieciseis", "diecisiete", "dieciocho", "diecinueve", "veinte", "veintiuno",
            "veintidos", "veintitres", "veinticuatro", "veinticinco", "veintiseis", "veintisiete", "veintiocho",
            "veintinueve"]
    es_d = {30: "treinta", 40: "cuarenta", 50: "cincuenta", 60: "sesenta", 70: "setenta", 80: "ochenta", 90: "noventa"}
    en_u = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
            "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
    en_d = {20: "twenty", 30: "thirty", 40: "forty", 50: "fifty", 60: "sixty", 70: "seventy", 80: "eighty", 90: "ninety"}
    tabla = {str(n): n for n in range(101)}
    tabla.update({w: n for n, w in enumerate(es_u)})
    tabla.update({w: n for n, w in enumerate(en_u)})
    for d, w in es_d.items():
        tabla[w] = d
        for u in range(1, 10):
            tabla[f"{w} y {es_u[u]}"] = tabla[f"{w} {es_u[u]}"] = d + u
    for d, w in en_d.items():
        tabla[w] = d
        for u in range(1, 10):
            tabla[f"{w} {en_u[u]}"] = tabla[w + en_u[u]] = d + u  # "seventy-five" llega como "seventyfive"
    tabla.update({"cien": 100, "ciento": 100, "one hundred": 100, "a hundred": 100, "hundred": 100, "un": 1})
    tabla.update({"mitad": 50, "medio": 50, "half": 50, "maximo": 100, "max": 100})  # "volumen a la mitad en spotify"
    return tabla


NUMEROS_VOLUMEN = _numeros_volumen()
PALABRAS_VOLUMEN = {w for k in NUMEROS_VOLUMEN for w in k.split()} | {"ciento", "porciento", "percent"}
_RE_VOLUMEN_BORDES = re.compile(r"^(?:(?:al|a|en|el|la|de|del|to|at)\s+)+|\s+(?:por\s+ciento|porciento|percent)$")
# Una frase corta que habla del volumen se resuelve solo con el match local: nunca va a aprendidas ni a la IA.
_RE_VOLUMEN = re.compile(r"(?<!\w)volum\w*")
_RE_SUBIR_BAJAR = re.compile(r"voz-media (?:subir|bajar)(?: \w+)?")
_RE_VOLUMEN_DIRECCION = re.compile(r"(?<!\w)(?:sub|baj|mas|menos|up|down|louder|quieter|fuerte)")


def numero_volumen(texto):
    """Número de 0 a 100 dicho en {v} ("50", "al 50 por ciento", "setenta y cinco"), o None."""
    anterior = None
    while texto != anterior:
        anterior = texto
        texto = _RE_VOLUMEN_BORDES.sub("", texto).strip()
    return NUMEROS_VOLUMEN.get(texto)


RELLENO = [
    "go into", "go to", "into", "the", "a", "el", "la", "al", "to", "me",
    "andate", "anda", "vete", "ir",
]
MULETILLAS = [
    "por favor", "quiero que", "gracias", "porfa", "dale", "che", "podes", "podrias",
    "me podes", "me podrias", "puedes", "me puedes", "necesito que", "can you", "could you", "ehm", "emm", "em",
    "a ver", "bueno", "este", "ahora", "mmm", "hmm", "eh", "euu", "euuu", "euh",
]


def quitar_palabra_clave(texto):
    palabras = texto.split()
    if not palabras:
        return texto, None
    candidatos = []
    if len(palabras) >= 2:
        candidatos.append((2, "".join(palabras[-2:])))
    candidatos.append((1, palabras[-1]))
    for n, cand in candidatos:
        if cand in LEXA:
            return " ".join(palabras[:-n]), "lexa"
    return texto, None


# En el medio de la frase solo las formas seguras (no "lesson", "elsa", "alex"...).
LEXA_MEDIO = {"lexa", "alexa"}


def quitar_palabra_clave_todas(texto):
    """Saca la palabra clave al principio, en el medio o al final."""
    texto, palabra = quitar_palabra_clave(texto)
    palabras = texto.split()
    for n in (2, 1):
        if len(palabras) >= n and "".join(palabras[:n]) in LEXA:
            palabras, palabra = palabras[n:], "lexa"
            break
    resto = [w for w in palabras if w not in LEXA_MEDIO]
    if len(resto) != len(palabras):
        palabra = "lexa"
    return " ".join(resto), palabra


def quitar_muletillas(texto):
    cambio = True
    while cambio:
        cambio = False
        for m in MULETILLAS:
            if texto == m:
                return ""
            if texto.startswith(m + " "):
                texto, cambio = texto[len(m) + 1:], True
            if texto.endswith(" " + m):
                texto, cambio = texto[: -(len(m) + 1)], True
    return texto


def quitar_relleno(texto):
    cambio = True
    while cambio:
        cambio = False
        for r in RELLENO:
            if texto.startswith(r + " "):
                texto, cambio = texto[len(r) + 1:], True
    return texto


def limpiar_parte(texto):
    return quitar_relleno(quitar_muletillas(texto.strip()))


def _patron(plantilla, exactas=()):
    # Cada palabra fija acepta variaciones de terminación: busca/buscá/busques, abrí/abras.
    # Las que van con "!" en comandos.txt ("!clima en {q}") se piden exactas: "clima" no se confunde con "clic".
    partes = []
    for w in plantilla.split():
        if w == "{q}":
            partes.append(r"(?P<q>.+?)")
        elif w == "{n}":
            partes.append(r"(?P<n>\w+)")
        elif w == "{v}":
            partes.append(r"(?P<v>.+?)")
        elif w in exactas:
            partes.append(re.escape(w))
        elif len(w) >= 4:
            partes.append(re.escape(w[: max(3, len(w) - 2)]) + r"\w*")
        else:
            partes.append(re.escape(w))
    return re.compile("^" + r"\s+".join(partes) + "$")


# Campos de texto libre (mail, documento, escribir). Van en base64 url-safe: el shell nunca interpreta lo dictado.
CAMPOS_LIBRES = ("contacto", "asunto", "cuerpo", "texto")
_RE_CAMPO_LIBRE = re.compile(r"\{(?:" + "|".join(CAMPOS_LIBRES) + r")\}")
# Pedidos de mail o documento: van directo a la IA aunque el match local encuentre algo parecido.
_RE_SOLO_IA = re.compile(
    r"(?<!\w)(?:mand|envi|escrib|redact|arm|cre|hac|nuev|send|writ|draft|creat|new)\w*"
    r"(?:\s+\w+){0,4}?\s+(?:mail|mails|email|correo|documento|document|doc)(?!\w)")


def codificar(valor):
    return base64.urlsafe_b64encode(valor.encode("utf-8")).decode("ascii")


def _version(path):
    try:
        e = os.stat(path)
        return path, e.st_mtime_ns, e.st_size
    except OSError:
        return path, 0, 0


_comandos, _corregidos = {}, {}


def cargar_comandos(path):
    """(fijos, param). Queda en memoria mientras el archivo no cambie: se pide varias veces por frase y armarlo lleva 60 ms."""
    v = _version(path)
    if _comandos.get("v") != v:
        _comandos.update(r=_leer_comandos(path), v=v)
    fijos, param = _comandos["r"]
    return dict(fijos), list(param)


def corregir(texto, correcciones_path):
    """voz_texto.corregir, una sola vez por frase mientras los archivos no cambien."""
    import voz_dictado
    clave = (texto, *map(_version, voz_dictado.rutas_correccion(correcciones_path)))
    if clave not in _corregidos:
        if len(_corregidos) > 300:
            _corregidos.clear()
        _corregidos[clave] = _corregir(texto, correcciones_path)
    return _corregidos[clave]


def _leer_comandos(path):
    fijos, param = {}, []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or "=" not in line:
                continue
            frase, comando = line.split("=", 1)
            if _RE_CAMPO_LIBRE.search(comando):
                continue  # mail, documento y escribir: el texto libre lo arma solo la IA
            for fr in frase.split("|"):
                exactas = {normalizar(w) for w in re.findall(r"(?<!\S)!(\w+)", fr)}
                fr = re.sub(r"(?<!\S)!(?=\w)", "", fr)
                fr = normalizar(fr.replace("{q}", " QPARAM ").replace("{n}", " NPARAM ").replace("{v}", " VPARAM "))
                fr = fr.replace("qparam", "{q}").replace("nparam", "{n}").replace("vparam", "{v}")
                if "{q}" in fr or "{n}" in fr or "{v}" in fr:
                    param.append((_patron(fr, exactas), fr, comando))
                else:
                    fijos[quitar_muletillas(fr)] = comando
    return fijos, param


CONECTORES = [
    "y aparte", "y despues", "y tambien", "despues", "tambien", "luego", "aparte", "y",
    "and then", "and also", "and", "then", "also",
]
_RE_CONECTOR = re.compile(r"\s+(?:" + "|".join(re.escape(c) for c in CONECTORES) + r")\s+")


# El parecido por letras confunde "poné música de Spotify" con "pausá la música de Spotify": pausar o reanudar solo si lo dijo.
_MEDIOS_DICHO = {"voz-media pausa": ("pausa", "pausar", "pausame", "pause", "para", "parar", "pare", "frena", "frenar", "stop", "detene", "deten", "corta"),
                 "voz-media play": ("play", "dale", "reanuda", "reanudar", "segui", "sigue", "seguir", "resume", "continua", "reproduci", "reproducir",
                                    "pone", "poner", "pon"),
                 "voz-media adelantar": ("adelanta", "adelantar", "adelantame", "avanza", "avanzar", "forward", "skip"),
                 "voz-media retroceder": ("retrocede", "retroceder", "atras", "rewind", "back", "volve"),
                 "voz-media siguiente": ("siguiente", "proximo", "proxima", "next", "pasa", "pasar", "otra", "skip"),
                 "voz-media anterior": ("anterior", "atras", "previous", "volve", "back")}


def _contradice(texto, comando):
    for prefijo, dichas in _MEDIOS_DICHO.items():
        if comando.startswith(prefijo):
            return not any(difflib.get_close_matches(w, dichas, n=1, cutoff=0.8) for w in texto.split())
    return False


def _cambia_palabra(texto, frase):
    """El parecido por letras no puede cambiar una palabra de peso por otra: "mostrame las series" no es
    "mostrame las tareas". Cada palabra larga dicha tiene que estar (o parecerse mucho) en la frase."""
    de_frase = frase.split()
    if any(len(w) >= 5 and not difflib.get_close_matches(w, de_frase, n=1, cutoff=0.75) for w in texto.split()):
        return True
    # "abrí OBS" no es "abrí Docs": si las dos son verbo + una palabra corta, esa palabra tiene que ser la misma.
    a, b = texto.split(), de_frase
    return len(a) == len(b) == 2 and len(a[1]) in (3, 4) and a[1] != b[1] and difflib.SequenceMatcher(None, a[1], b[1]).ratio() < 0.75


def _falta_palabra(frase, palabras):
    """True si a lo dicho le falta una palabra de peso de la orden. Compartir solo "siguiente" cambiaba el fondo de
    pantalla cuando se pedía "pasá al siguiente episodio", y quedaba anotado como OK."""
    return any(w not in _STOP and w not in ("es", "son", "is") and w not in palabras
               and not difflib.get_close_matches(w, palabras, n=1, cutoff=0.75) for w in frase.split())


# "entrá" y "abrí" se transcriben seguido como "entró" y "abrió": al principio de un pedido son la orden.
_PASADO = {"entró": "entrá", "abrió": "abrí", "buscó": "buscá", "movió": "mové", "cerró": "cerrá", "subió": "subí", "bajó": "bajá",
           "pasó": "pasá", "mandó": "mandá", "llevó": "llevá", "anotó": "anotá", "agendó": "agendá", "pausó": "pausá", "leyó": "leé"}
_RE_PASADO = re.compile(r"^(\W*(?:(?:lexa|alexa|bueno|che|dale|eh|ok|a ver)\W+)*)(" + "|".join(_PASADO) + r")\b(?=\s+\w)", re.I)


# Cosas que el dictado oye mal de forma repetida (salen de log.txt). Solo con nombres conocidos: fuera de esa lista
# "creo que ahora es..." es charla.
_APPS_OIDAS = r"(?:youtube|spotify|netflix|gmail|proton ?mail|proto ?mail|plato ?mail|cloud ?code|claude ?code)"
_FIN_PEDIDO = r"(?=\s*(?:[.,;!?]|$)|\s+y\s)"
# "creo que ahora es YouTube", "quiero que me hablas Claude Code" = "quiero que me abras ...".
_RE_ME_ABRAS = re.compile(
    r"^\W*(?:(?:bueno|a ver|okay)\W+)*(?:creo|quiero) que (?:(?:ahora me|me ahora|ahora) (?:es|habla|hablas|habr[aá]s|abraza|abres|abras)"
    r"|me (?:habla|hablas|habr[aá]s|abraza|abres|abras))\s+(?:abraza\s+)?(?:mi\s+)?(?=" + _APPS_OIDAS + r"\b" + _FIN_PEDIDO + r")", re.I)
# La palabra clave mal oída en las puntas, separada por coma: "Loxa, retrocedé...", "... en Spotify, Texas."
_RE_CLAVE_ANTES = re.compile(r"^\W*(?:loxa|lesa|lexo|laqsa|lxa|qlex|pose)\s*,\s*(?=\w)", re.I)
_RE_CLAVE_DESPUES = re.compile(r"\s*,\s*(?:texas|alexo|athena|atena)(?=\s*[.!?]*$)", re.I)
_RE_PESTANA_DE = re.compile(r"\b(abr[ií]\w*|abre)\s+una\s+(?:nueva\s+)?pesta[ñn]a\s+(?:nueva\s+)?de\s+(?=" + _APPS_OIDAS + r"\b)", re.I)
# "poné el workspace número 6" = andá (nada más puede "ponerse" con un workspace solo).
_RE_PONE_WS = re.compile(r"\b(?:pon[eé]|poneme|pon)\s+(?:el\s+)?(?:workspace|escritorio)\s+(?:n[uú]mero\s+)?"
                         r"(10|[1-9]|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez)\b" + _FIN_PEDIDO, re.I)
# "abrí YouTube y busqué/buscad X": es "buscá".
_RE_BUSCAD = re.compile(r"(^\W*|\by\s+)buscad\b(?=\s+\w)", re.I)
_RE_Y_BUSQUE = re.compile(r"^(\W*(?:(?:lexa|alexa|bueno|che)\W+)*(?:abr[ií]|entr[aá]|and[aá])\b.*?\by\s+)busqu[eé]\b(?=\s+\w)", re.I)


def mal_oido(texto):
    """El mismo pedido con lo que el dictado suele oír mal ya arreglado. Idempotente."""
    t = _RE_CLAVE_ANTES.sub("", texto or "")
    t = _RE_CLAVE_DESPUES.sub("", t)
    if _RE_ME_ABRAS.match(t):
        t = re.sub(r"\bplato ?mail\b", "proton mail", _RE_ME_ABRAS.sub("abrí ", t), flags=re.I)
    t = _RE_PESTANA_DE.sub(r"\1 ", t)
    t = _RE_PONE_WS.sub(r"andá al workspace \1", t)
    t = _RE_BUSCAD.sub(r"\1buscá", t)
    return _RE_Y_BUSQUE.sub(r"\1buscá", t)


def imperativo(texto_raw):
    """El mismo texto sin las palabras mal oídas y con el verbo del principio como orden, si se transcribió en pasado."""
    t = mal_oido(voz_oido.arreglar(unicodedata.normalize("NFC", texto_raw or "")))
    return _RE_PASADO.sub(lambda m: m.group(1) + _PASADO[m.group(2).lower()], t)


def _resolver(texto, fijos, param, solo_param=False):
    """Devuelve (frase, comando) o None."""
    if not texto:
        return None
    if texto in fijos:  # una frase fija exacta ("google docs") gana a las plantillas ("google {q}")
        return texto, fijos[texto]
    for patron, plantilla, comando in param:
        m = patron.match(texto)
        if not m or comando.startswith(("voz-agenda mover", "voz-agenda hora", "voz-agenda borrar")) and nunca_evento(texto):
            continue
        if "n" in m.groupdict():
            w = m.group("n")
            n = int(w) if w.isdigit() else NUMEROS.get(w)
            if n is None or not 1 <= n <= 10:
                continue
            return plantilla.replace("{n}", str(n)), comando.replace("{n}", str(n))
        if "v" in m.groupdict():
            v = numero_volumen(m.group("v").strip())
            if v is None:
                continue
            return plantilla.replace("{v}", str(v)), comando.replace("{v}", str(v))
        q = m.group("q").strip()
        return plantilla.replace("{q}", q), comando.replace("{q}", quote_plus(q))
    if solo_param:
        return None
    # Antes del parecido: "abrí Google" no es "abrir google maps", ni "andá a Google" (queda "google") un documento nuevo.
    sitio = _abrir_sitio(texto) or texto in _SITIOS and _abrir_sitio("abri " + texto)
    if sitio:
        return sitio

    match = [f for f in difflib.get_close_matches(texto, fijos.keys(), n=4, cutoff=0.75)
             if not _contradice(texto, fijos[f]) and not _cambia_palabra(texto, f)]
    if match:
        return match[0], fijos[match[0]]

    palabras = texto.split()
    mejor_por_comando = {}
    for frase, comando in fijos.items():
        if not frase or frase.split()[-1] not in palabras:
            continue
        # "decile que es muy bueno" comparte "que" y "es" con "qué hora es", y nada más: no es esa orden.
        if not any(w in palabras for w in frase.split() if w not in _STOP and w not in ("es", "son", "is")):
            continue
        if comando.startswith("voz-media "):  # "youtube" suelto sigue siendo "abrir youtube", no "pausa youtube"
            continue
        if comando.startswith("voz-agenda "):  # "manana" suelto no es "qué tengo mañana"
            continue
        if comando.startswith("voz-flow "):  # "llamada" suelta no es "grabá la llamada"
            continue
        if "voz-modo-charla" in comando:  # "una charla con mi papá" o "hablemos mañana" no abren el modo charla
            continue
        score = len(set(frase.split()) & set(palabras))
        actual = mejor_por_comando.get(comando)
        if actual is None or score > actual[1]:
            mejor_por_comando[comando] = (frase, score)

    if mejor_por_comando:
        max_score = max(s for _, s in mejor_por_comando.values())
        ganadores = [c for c, (_, s) in mejor_por_comando.items() if s == max_score]
        # Se descarta recién acá, no al juntar candidatos: sacar uno rompería el empate y ganaría otro peor.
        if len(ganadores) == 1 and not _falta_palabra(mejor_por_comando[ganadores[0]][0], palabras):
            return mejor_por_comando[ganadores[0]][0], ganadores[0]
    return None


# Una parte abarca como mucho 6 tramos entre conectores ("busca pan y queso y jamon en google").
MAX_TRAMOS = 6


def _sin_busqueda(parte, r, param):
    """Si lo buscado en {q} tiene conectores, no cuenta como palabras usadas: así "youtube {q}" no se traga
    el resto de los pedidos ("youtube y tambien instagram y twitter")."""
    for patron, plantilla, _ in param:
        m = patron.match(parte)
        if m and "q" in m.groupdict():
            if _RE_CONECTOR.search(" " + m.group("q") + " "):
                return plantilla.replace("{q}", "")
            break
    return r[0]


def _mejor_division(texto, fijos, param):
    """Corta la frase en los conectores y elige la división que usa más palabras (a igual cobertura, la de menos
    partes). Cada parte tiene que resolver a un comando. Devuelve [(frase, comando), ...] o None."""
    cortes = list(_RE_CONECTOR.finditer(texto))
    inicios = [0] + [c.end() for c in cortes]
    fines = [c.start() for c in cortes] + [len(texto)]
    mejor = [None] * (len(inicios) + 1)  # mejor[j] = (palabras cubiertas, -partes, resueltos) de los tramos 0..j-1
    mejor[0] = (0, 0, [])
    cache = {}
    for j in range(1, len(inicios) + 1):
        for i in range(max(0, j - MAX_TRAMOS), j):
            if mejor[i] is None:
                continue
            parte = limpiar_bordes(texto[inicios[i]:fines[j - 1]])
            if parte not in cache:
                r = _resolver(parte, fijos, param)
                cache[parte] = (r, palabras_cubiertas(parte, [(_sin_busqueda(parte, r, param), "")])[0] if r else 0)
            r, cubiertas = cache[parte]
            if not r:
                continue
            cand = (mejor[i][0] + cubiertas, mejor[i][1] - 1, mejor[i][2] + [r])
            if mejor[j] is None or cand[:2] > mejor[j][:2]:
                mejor[j] = cand
    return mejor[-1][2] if mejor[-1] else None


# Comas y puntos entre palabras separan pedidos como un "y" ("abrí Spotify, el workspace tres, GitHub").
# La coma antes de "en/on/in" no corta ("buscá soda stereo, en Spotify").
_RE_PUNTUACION = re.compile(r"(?<=\w)\s*[,;:]\s+(?=\w)(?!(?:en|on|in)\s)|(?<=\w)[.!?]+\s+(?=\w)")
_RE_Y_BORDE = re.compile(r"^(?:y\s+)+|(?:\s+y)+$")


def puntuacion_a_conector(texto):
    return _RE_PUNTUACION.sub(" y ", texto)


def limpiar_bordes(texto):
    """limpiar_parte hasta que no cambie, sacando también los "y" sueltos de las puntas ("gracias y", "y abrime")."""
    anterior = None
    while texto != anterior:
        anterior = texto
        texto = limpiar_parte(_RE_Y_BORDE.sub("", texto))
    return texto


# "quiero que pongas pausa" = "poné pausa"
_IMPERATIVO = {"pongas": "pone", "ponga": "pone", "subas": "subi", "suba": "subi", "bajes": "baja", "baje": "baja", "vayas": "anda",
               "vaya": "anda", "pauses": "pausa", "pares": "para", "reproduzcas": "reproduci", "busques": "busca", "abras": "abri",
               "abra": "abri", "cierres": "cerra", "sigas": "segui", "silencies": "silencia", "apagues": "apaga", "prendas": "prende"}


# YouTube como lo pediría una persona: "buscá dentro de YouTube el último video de la cobra" iba a
# Google; "entrá al canal de fuzgo en YouTube en la ventana que ya está abierta" buscaba toda esa frase; "poné el último
# video de la cobra" buscaba "el último video de la cobra". Acá se saca la intención y lo que sobra; la ventana o pestaña
# de YouTube ya abierta la reusa voz-abrir. Si YouTube es la ventana activa, "buscá X" busca en YouTube.
_YT_META = re.compile(
    r"\b(?:(?:en|dentro de|desde) (?:la |esta |esa )?(?:misma )?(?:ventana|pestana|tab|pagina)(?: (?:que )?(?:ya )?(?:esta |tengo )?(?:abierta|de ahora|actual))?"
    r"|(?:y )?sin abrir (?:(?:otra|otras|una|nuevas?) )?(?:pestanas?|ventanas?|tabs?)(?: nuevas?)?"
    r"|(?:y )?no abras (?:(?:otra|otras|una|nuevas?) )?(?:pestanas?|ventanas?|tabs?)(?: nuevas?)?"
    r"|ahi mismo|aca mismo|ahi|aca|por favor|porfa|(?:y )?gracias(?: (?:(?:a)?lex\w*|rexa))?|(?:y )?(?:a)?lex(?:a|o|ia)$)\b")
# Lo que viene pegado al nombre del canal y no es parte de él: "la cobra, quiero ver si subió", "y apretame el último video".
_YT_COLA = re.compile(r"\s+(?:y\s+)?(?:quiero|apretarme|apretame|grabo|(?:el|su)\s+(?:ultimo|nuevo)\s+video|no\s+y|y\s+no|checa|tambien|aparte)\b.*$")
# Otro sitio nombrado antes de YouTube ("entrá a Proton Mail y aparte a YouTube"): son dos pedidos, no uno.
_YT_OTRO_ANTES = re.compile(r"\b(?:prot[on]+ ?mail|proto mail|gmail|spotify|twitter|instagram|netflix|whatsapp|github)\b.*\by\b.*\byoutube\b")
_YT_SITIO = re.compile(r"\b(?:(?:en|dentro de|desde|de) (?:el )?youtube|(?:entra|anda|ve|abri|abre|abrir) (?:a |al |en )?youtube y)\b")
_YT_VERBO = r"(?:busca|buscame|buscar|busques|pone|poneme|pon|poner|reproduci|mostrame|entra|entrame|anda|abri|abrime|abrir|quiero ver|ver)"


def _yt_q(t):
    t = re.sub(r"\s+", " ", _YT_META.sub(" ", t)).strip(" ,.")
    return re.sub(r"^(?:a |al |de |del |en )+", "", t).strip(" ,.")


def _yt_activo():
    if os.environ.get("VOZ_YT_ACTIVA") is not None or not os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        return os.environ.get("VOZ_YT_ACTIVA") == "1"
    try:
        import voz_ventanas
        return "youtube" in str((voz_ventanas.hypr("activewindow") or {}).get("title") or "").lower()
    except Exception:
        return False


def youtube_directo(texto):
    """Comando de YouTube para lo que quiso hacer, o None si no es un pedido de YouTube."""
    from urllib.parse import quote_plus
    # En inglés, como en español: "open a mukbang video on YouTube", "play a video about cats on YouTube"
    m = re.match(r"(?:please )?(?:open|play|put on|show me|watch|find)(?: me)? (?:(?:an?|some) )?(?:videos? (?:of|about|on|from) (.+)|(.+?) videos?) (?:on|in|from) youtube$", texto)
    if m and not re.search(r"\b(?:my|last|latest|newest|and|this|that)\b", texto):
        return f'setsid -f voz-youtube poner "{quote_plus(m.group(1) or m.group(2))}"'
    if _YT_OTRO_ANTES.search(texto):
        return None     # lo parte en dos _otro_y_youtube
    t = " " + texto + " "
    # "en/de/a YouTube" o "YouTube, …": no "la diferencia entre Spotify y YouTube"
    en_yt = bool(re.search(r"\b(?:en|dentro de|desde|de|a|al) (?:el )?youtube\b|^\s*youtube\b", t))
    meta = bool(_YT_META.search(t))
    sitio_y = re.search(r"\b(?:entra|anda|ve|abri|abre|abrir) (?:a |al |en )?youtube y\b", t)
    # "abrí YouTube y buscá el canal de X, el último video": va al video. Sin "último" queda la búsqueda de comandos.txt.
    en_yt = en_yt or bool(sitio_y and re.search(r"\b(?:ultimo|nuevo) video\b", t))
    if not re.match(r"\s*" + _YT_VERBO + r"\b", t) and not (en_yt and re.search(r"\b(?:ultimo|nuevo) video|\bcanal de\b", t)):
        return None
    # Sin decir "YouTube" solo vale buscar o poner algo con YouTube delante; "abrí Spotify" sigue siendo abrir Spotify.
    if not en_yt and not (re.match(r"\s*(?:busca|buscame|buscar|pone|poneme|pon|poner|reproduci|quiero ver|mostrame)\b", t)
                          and _yt_activo()):
        return None
    # "abrí un video de mukbang en YouTube": quiere verlo, no la lista de resultados
    if en_yt and re.match(r"\s*(?:abri|abre|abrir|abrime) (?:un|algun) video (?:de |del |sobre )", t):
        texto = "pone " + texto
    t = _YT_SITIO.sub(" ", t)
    # "abrí YouTube y volumen 50": lo que sigue no es de YouTube
    if sitio_y and not re.match(r"\s*(?:" + _YT_VERBO + r")\b", t) and not re.search(r"\b(?:video|canal)\b", t):
        return None
    # Varias órdenes encadenadas ("abrí YouTube y abrí Twitter y …"): las arma el encadenador de siempre.
    if re.search(r"\b(?:y|y despues|despues|luego) (?:abri|abre|abrir|abrime|entra|anda|cerra|subi|baja|move|manda|anota|apaga|prende)\b", t):
        return None
    if re.match(r"\s*(?:abri|abre|abrir|abrime)\b", t) and not re.search(r"\b(?:video|canal)\b", t):
        return None
    t = re.sub(r"\byoutube\b", " ", t)
    t = re.sub(r"^\s*(?:" + _YT_VERBO + r"\s+)+", "", t)
    t = re.sub(r"^\s*(?:y\s+)?(?:" + _YT_VERBO + r"\s+)+", "", _yt_q(t) + " ").strip()
    t = re.sub(r"^(?:algo|(?:un|algun) video|videos?) (?:de |del |sobre )", "", t)
    m = re.search(r"(?:el |los )?(?:ultimo|ultimos|nuevo|mas reciente) videos? (?:que (?:subio?|hizo) |subido (?:por )?|de |del |por )?(.+)", t)
    nombre = m and _YT_COLA.sub("", _yt_q(m.group(1)))
    if nombre:
        return f'setsid -f voz-youtube ultimo "{quote_plus(nombre)}"'
    m = re.search(r"(?:el )?canal (?:de |del )?(.+)", t)
    nombre = m and _YT_COLA.sub("", _yt_q(m.group(1)))
    if nombre:
        que = "ultimo" if re.search(r"\b(?:ultimo|nuevo) video\b", m.group(1)) else "canal"
        return f'setsid -f voz-youtube {que} "{quote_plus(nombre)}"'
    q = _yt_q(t)
    if not q or not en_yt and len(q.split()) > 8:
        return None
    if re.match(r"\s*(?:pone|poneme|pon|poner|reproduci|quiero ver|ver)\b", texto):
        return f'setsid -f voz-youtube poner "{quote_plus(q)}"'
    if en_yt and not meta:
        return None   # "buscá X en YouTube" limpio: como siempre (comandos.txt); voz-abrir ya reusa la ventana abierta
    return f'setsid -f voz-youtube buscar "{quote_plus(q)}"'


def _otro_y_youtube(texto, fijos, param):
    """"entrá a Proton Mail y aparte a YouTube al canal de X": lo de antes por un lado y lo de YouTube por otro."""
    if not _YT_OTRO_ANTES.search(texto):
        return None
    m = re.search(r"\s+y\s+(?:(?:tambien|aparte|despues)\s+)*(?=(?:\w+\s+){0,3}?youtube\b)", texto)
    yt = m and youtube_directo(texto[m.end():])
    if not yt:
        return None
    antes = re.sub(r"^(?:(?:entres|entra|entrar)\s+(?:a\s+)?(?:mi\s+)?)", "abri ", limpiar_bordes(texto[:m.start()]))
    primero = _mejor_division(antes, fijos, param)
    return (primero or []) + [(texto[m.end():], yt)]


_RE_YT_EN_LW = re.compile(r"(\byoutube) (?:en|con) (?:el )?librewolf\b|(\byoutube\b.*?) (?:en|con) (?:el )?librewolf$")


def _sin_navegador_de_youtube(texto):
    """"abrí YouTube en LibreWolf" = "abrí YouTube" cuando LibreWolf ya es el navegador por defecto (ahí abre igual).
    Sin eso no se entendía, o "en librewolf" terminaba dentro de la búsqueda."""
    if not _RE_YT_EN_LW.search(texto):
        return texto
    try:
        import voz_apps
        if not voz_apps.navegador_exe().startswith("librewolf"):
            return texto
    except Exception:
        return texto
    return _RE_YT_EN_LW.sub(lambda m: m.group(1) or m.group(2), texto)


def interpretar(texto_raw, comandos_path):
    """Devuelve (status, [(frase, comando), ...], texto_limpio)."""
    texto = normalizar(texto_raw)
    texto = quitar_palabra_clave_todas(texto)[0]
    texto = limpiar_bordes(texto)
    texto = texto.replace("libre wolf", "librewolf")
    primera, _, resto = texto.partition(" ")
    if resto and primera in _IMPERATIVO:
        texto = f"{_IMPERATIVO[primera]} {resto}"
    texto = _sin_navegador_de_youtube(texto)

    fijos, param = cargar_comandos(comandos_path)

    dos = _otro_y_youtube(texto, fijos, param)
    if dos:
        return "MATCH", dos, texto

    yt = youtube_directo(texto)
    if yt:
        return "MATCH", [(texto, yt)], texto

    m = re.match(r"(?:entra|entrar|entres|entrame|metete) (?:a|al|en) (?:(?:el|la) )?(.+)$", texto)
    if m and "abrir " + m.group(1) in fijos:      # "entrá a YouTube" = "abrí YouTube"
        return "MATCH", [("abrir " + m.group(1), fijos["abrir " + m.group(1)])], "abrir " + m.group(1)

    # Si la frase entera encaja en una plantilla ("busca pan y queso en google"), la "y" no es conector.
    r = _resolver(texto, fijos, param, solo_param=True)
    if r and r[1].startswith("voz-buscar ") and _RE_CONECTOR.search(texto):
        # El "busca {q}" genérico no se traga "busca X en spotify y abrí Y": si la división empieza con una
        # búsqueda en un sitio, gana la división.
        d = _mejor_division(texto, fijos, param)
        if d and not d[0][1].startswith("voz-buscar "):
            return "MATCH", d, texto
    if r:
        return "MATCH", [r], texto

    resueltos = _mejor_division(texto, fijos, param)
    if resueltos:
        return "MATCH", resueltos, texto

    r = _resolver(texto, fijos, param)
    if r:
        return "MATCH", [r], texto
    return "NOMATCH", [], texto


IA_TIMEOUT = 4
MAX_COMANDOS = 8
# La IA nunca puede elegir comandos que borren, apaguen o cierren algo.
_RE_PELIGROSO = re.compile(
    r"(?<!\w)(?:rm|rmdir|dd|mkfs|kill|pkill|killall|shutdown|poweroff|reboot|halt|systemctl|trash|shred)(?!\w)"
    r"|(?<!\w)loginctl(?!\s+lock-session(?!\w))"  # bloquear la pantalla es inofensivo; el resto de loginctl, no
    r"|killactive|dispatch\s+exit|closewindow|window\.close|voz-ventana\s+cerrar|--delete|>\s*[~/]", re.I)

# --- Autorización de acciones, 3 niveles (ÚNICO lugar donde se decide qué es sensible) ---
#   libre      lo normal: se ejecuta directo.
#   confirmar  ACCIONES_SENSIBLES: no se ejecuta; Lexa pregunta ("¿Cierro la ventana? Decí «sí»") y espera "sí" en la
#              orden siguiente (AUTORIZACION_VENCE segundos). Cualquier otra cosa, o "no", lo descarta. Las frases que
#              enseña el usuario (frases.txt) y las reglas propias de comandos.txt heredan el nivel de su comando.
#   nunca      _RE_PELIGROSO: la IA, el modo charla y la burbuja jamás lo ejecutan (ni con "sí").
# Para sumar algo sensible: una línea acá (regex sobre el comando, qué dice Lexa en español y en inglés).
# `voz-accion mail` solo arma un borrador (nunca envía) y voz-agenda/voz-flow borrar ya preguntan solos: no entran.
AUTORIZACION_VENCE = 20
# Los regex miran SOLO el programa que corre el comando (su primera palabra, tras setsid -f / VAR=x / sudo) y, para
# hyprctl/systemctl/loginctl, sus subcomandos: nunca el texto dictado ni las URL ("anotame que mande el mail").
_INI = r"^(?:setsid\s+-f\s+)?(?:\w+=\S+\s+)*(?:sudo\s+)?"
ACCIONES_SENSIBLES = [
    (re.compile(_INI + r"hyprctl\s+dispatch\s+.*(?:window\.close|killactive|closewindow)", re.I),
     "cierro la ventana", "close the window"),
    (re.compile(r"(?:^|&&\s*)voz-ventana\s+cerrar(?!\w)"), "cierro la ventana", "close the window"),
    (re.compile(_INI + r"(?:(?:shutdown|poweroff|halt)(?!\w)|systemctl\s+(?:-\S+\s+)*(?:poweroff|halt)|loginctl\s+poweroff)", re.I),
     "apago la compu", "shut down the computer"),
    (re.compile(_INI + r"(?:reboot(?!\w)|systemctl\s+(?:-\S+\s+)*(?:reboot|kexec)|loginctl\s+reboot)", re.I),
     "reinicio la compu", "restart the computer"),
    (re.compile(_INI + r"(?:systemctl\s+(?:-\S+\s+)*(?:suspend|hibernate|hybrid-sleep)|loginctl\s+(?:suspend|hibernate))", re.I),
     "suspendo la compu", "suspend the computer"),
    (re.compile(_INI + r"(?:(?:rm|rmdir|trash|trash-put|shred)(?!\w)|gio\s+trash)", re.I),
     "borro eso", "delete that"),
    (re.compile(_INI + r"(?:sendmail|msmtp|mailx?|mutt)(?!\w)", re.I), "mando el mail", "send the email"),
]
# Palabras que no cuentan para decidir si el match local cubre la frase.
_STOP = {
    "y", "e", "de", "del", "en", "a", "al", "el", "la", "los", "las", "un", "una", "mi", "mis", "me",
    "que", "por", "favor", "para", "con", "ok", "dale", "che", "gracias", "quiero", "podes", "podrias",
    "despues", "tambien", "luego", "aparte", "pagina", "the", "a", "to", "and", "then", "also", "on",
    "please", "my", "of", "in",
    "abri", "abre", "abras", "abrime", "abrir", "entra", "entres", "entrar", "pone", "pon", "poner",
    "open", "go", "into", "busca", "busques", "buscar", "search",
}
ultima_fuente = "local"  # "local", "ia", "aprendida" o "autorizacion" (contestó "sí"/"no" a una pregunta): quién eligió los comandos
ultimo_ia = "-"  # qué pasó con la IA: "-" (no se llamó), ok, vacio, frenada, error, tope, +fonetico-ok/vacio
ia_tope = False  # la última pregunta a la IA no se hizo: presupuesto mensual (voz_llm/lexa_bot.gasto)


def cargar_lineas(path):
    """[(frases, comando)] en el orden de comandos.txt; el índice es el id para la IA."""
    lineas = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and "=" in line:
                frase, comando = line.split("=", 1)
                lineas.append((frase, comando))
    return lineas


def palabras_cubiertas(texto, resueltos):
    """(cubiertas, total): palabras de la frase (sin relleno) que aparecen en las frases resueltas."""
    usadas = [w for f, _ in resueltos for w in f.split()]
    palabras = [w for w in texto.split() if w not in _STOP]
    con_numero = any(ch.isdigit() for f, _ in resueltos for ch in f)
    cubiertas = sum(
        1 for w in palabras
        if ((w in NUMEROS or w in PALABRAS_VOLUMEN) and con_numero) or difflib.get_close_matches(w, usadas, n=1, cutoff=0.75))
    return cubiertas, len(palabras)


def cobertura(texto, resueltos):
    """Fracción de palabras de la frase (sin relleno) que aparecen en las frases resueltas."""
    cubiertas, total = palabras_cubiertas(texto, resueltos)
    return cubiertas / total if total else 1.0


def preguntar_ia(frase, comandos_path):
    """Devuelve [(frase, comando), ...] validados contra comandos.txt, [] si nada sirve, None si falló la API."""
    return _preguntar_ia(frase, comandos_path)


def preguntar_ia_fonetico(frase, comandos_path):
    """Segundo y último intento cuando el primero no eligió nada: le pide leer la frase por cómo suena en español."""
    return _preguntar_ia(frase, comandos_path, fonetico=True)


def _preguntar_ia(frase, comandos_path, fonetico=False):
    global ia_tope
    key = voz_llm.leer_key(avisar_falta=True)
    if not key:
        return None
    # Presupuesto mensual: no se llama a la API (voz_llm avisa) y la orden sigue como si no respondiera.
    ia_tope = not voz_llm.permitir("orden")
    if ia_tope:
        return None
    # Tampoco ve los comandos con {v} (volumen exacto): ese número solo lo resuelve el match local.
    lineas = [(f, c) if not _RE_PELIGROSO.search(c) and "{v}" not in c else (None, None)
              for f, c in cargar_lineas(comandos_path)]
    lista = "\n".join(f"{i}: {frases}" for i, (frases, _) in enumerate(lineas) if frases)
    id_buscar = next((i for i, (_, c) in enumerate(lineas) if c and c.startswith("voz-buscar ")), None)
    regla_buscar = "" if id_buscar is None else (
        f'Si es una pregunta o pide informacion (cuanto, donde, a que hora, cual, quien, how many, what, where...) y no corresponde a otro comando, '
        f'o sigue una busqueda anterior ("ese", "el primero", "y cuantas resenas tiene"), elegi el id {id_buscar} y pone en "q" la pregunta completa tal como la dijo.\n')
    id_leer = next((i for i, (_, c) in enumerate(lineas) if c and c.startswith("voz-leer seleccion")), None)
    regla_leer = "" if id_leer is None else (
        f'Si pide leer en voz alta o pregunta que dice un texto que tiene adelante ("leeme esto", "que dice aca", "read me this", '
        f'"what does it say here", aunque venga mal transcripto), elegi SIEMPRE el id {id_leer}, NUNCA el de buscar: leer nunca es buscar.\n')
    id_editar = next((i for i, (_, c) in enumerate(lineas) if c and c.startswith("voz-editar ")), None)
    regla_editar = "" if id_editar is None else (
        f'Si pide transformar el texto seleccionado (hacelo, cambialo, traducilo, resumilo, corregilo, mejoralo, '
        f'reescribilo, pasalo, ponelo, "hace que sea", "pone esto en ingles/formal"), elegi SIEMPRE el id {id_editar} '
        f'y pone en "q" la instruccion completa, NUNCA el de buscar. Formato visual (color, negrita, cursiva, subrayado) '
        f'tambien va a ese id, nunca a buscar.\n')
    regla_fonetica = "" if not fonetico else (
        'SEGUNDO INTENTO: antes no encontraste ninguna orden. Lee la frase en voz alta, foneticamente, en espanol rioplatense '
        '(como suena, aunque este escrita en ingles o con palabras inventadas) y elegi el id cuya frase suene mas parecida.\n')
    previas = leer_contexto()
    regla_contexto = "" if not previas else (
        "Ordenes anteriores de " + (os.environ.get("LEXA_USER_NAME") or "Usuario") + " (las mas recientes al final), para entender referencias como \"otro\", \"eso\", "
        "\"mas\", \"lo mismo en Spotify\" o \"el siguiente\" (no las repitas si no las vuelve a pedir):\n"
        + "\n".join(f'- dijo "{o.get("dijo", "")}" -> hizo: {", ".join(o.get("hizo") or [])}' for o in previas) + "\n")
    _quien = os.environ.get("LEXA_USER_NAME") or os.environ.get("VOZ_USER_NAME") or "Usuario"
    reglas = f"""Sos el interprete de Lexa, el asistente de voz de {_quien}. {_quien} habla espanol argentino (primero) e ingles (segundo), mezclados, con acento y sin modular; el dictado transcribe mal.
{_quien} SOLO habla espanol e ingles. Si la frase viene en otro alfabeto o idioma, es un error de transcripcion: interpretala por como suena en espanol.
Interpreta la frase primero en espanol y despues en ingles, tambien por como SUENA (por ejemplo: "Gulcrone" = Google Chrome, "Shmail" = Gmail, "Espero que..." al pedir algo = "Quiero que...", "Rein me dis" = "Read me this", "Deme esto" = "Leeme esto"), ignora muletillas y la palabra clave (Lexa, Alexa y parecidas), y elegi el id mas probable de la lista.
Elegi, en el orden en que la persona los pidio (pueden ser hasta 8), los comandos de esta lista que correspondan (id: frases de ejemplo separadas por |):
{lista}
Si el comando tiene {{q}}, pone en "q" el texto a buscar. Si tiene {{n}}, pone en "n" un numero del 1 al 10.
Si tiene {{contacto}}: en "contacto" el nombre de la persona tal como lo dijo, en "asunto" un asunto corto y en "cuerpo" el mensaje bien redactado, en el idioma en que lo dijo (sin traducir, respetando la mezcla), sin inventar contenido ni firma.
Si tiene {{texto}}: en "texto" el texto EXACTO, sin inventar. Documento nuevo: limpio (sin muletillas, con puntuacion y tildes), parrafos separados por una linea en blanco. Escribir en la ventana: tal cual hay que tipear.
Manos: pedido de varios pasos en un documento = en orden doc nuevo o abrir doc, despues teclas/escribir, y dictar al final si dice "empeza a escribir" o "dictation" sin un texto. "pone de titulo X" es escribir X (negrita antes y despues si lo pidio). No elijas teclas que no pidio. "pone X en youtube/spotify" no es escribir.
Ojos: si pregunta por lo que se ve en la pantalla ("que es este error en la pantalla", "mira la pantalla y decime...") elegi mirar la pantalla con "q" = la pregunta tal cual. "hace clic en X" / "toca el boton X" = clic con "q" = X (lo que hay que tocar, sin "el boton"). "leeme esto" / "que dice aca" sin "pantalla" es leer lo seleccionado.
{regla_contexto}{regla_buscar}{regla_leer}{regla_editar}{regla_fonetica}Usa solo ids de la lista. Devolve una lista vacia SOLO si ninguna orden se parece.
Respondé solo JSON: {{"comandos": [{{"id": 0, "q": "", "n": 0, "contacto": "", "asunto": "", "cuerpo": "", "texto": ""}}]}}"""
    try:
        resp = voz_llm.consultar_texto(
            reglas, frase, modelo=voz_llm.modelo_rapido(), max_tokens=2000,
            temperature=0, timeout=IA_TIMEOUT, nivel=1, key=key, sin_pensar=True)
        texto = resp.get("texto") or ""
        # A veces el modelo envuelve el JSON en ```…
        texto = texto.strip()
        if texto.startswith("```"):
            texto = re.sub(r"^```(?:json)?\s*|\s*```$", "", texto, flags=re.I | re.S).strip()
        pedidos = json.loads(texto)["comandos"]
    except Exception as e:
        print(f"[ia error] {type(e).__name__}: {e}", file=sys.stderr)
        return None

    resueltos = []
    for p in pedidos if isinstance(pedidos, list) else []:
        if not isinstance(p, dict):
            continue
        i = p.get("id")
        if not isinstance(i, int) or not 0 <= i < len(lineas):
            continue
        frases, comando = lineas[i]
        if not frases:
            continue
        plantilla = frases.split("|")[0]
        if "{q}" in comando:
            q = p.get("q")
            if not isinstance(q, str) or not q.strip():
                continue
            q = " ".join(q.split())
            # La IA a veces deja la palabra clave ("...de Denver Lexa"): se saca al principio o al final.
            q = re.sub(r"^\W*a?lexa\b\W*|\W*\ba?lexa\W*$", "", q, flags=re.I).strip() or q
            plantilla, comando = plantilla.replace("{q}", q), comando.replace("{q}", quote_plus(q))
        if "{n}" in comando:
            n = p.get("n")
            if isinstance(n, str) and n.isdigit():
                n = int(n)
            if not isinstance(n, int) or not 1 <= n <= 10:
                continue
            plantilla, comando = plantilla.replace("{n}", str(n)), comando.replace("{n}", str(n))
        campos = [c for c in CAMPOS_LIBRES if "{" + c + "}" in comando]
        if campos:
            valores = {c: p.get(c) for c in campos}
            if not all(isinstance(v, str) and v.strip() for v in valores.values()):
                continue
            for c, v in valores.items():
                comando = comando.replace("{" + c + "}", codificar(v.strip()))
                plantilla = plantilla.replace("{" + c + "}", " ".join(v.split()) if c == "contacto" else "")
            plantilla = " ".join(plantilla.split())
        resueltos.append((plantilla, comando))
    return resueltos[:MAX_COMANDOS]


# Frases que ya resolvió la IA, para no volver a preguntarle (0 tokens). Formato por línea:
#   frase => etiqueta = comando ;; etiqueta = comando
APRENDIDAS = os.path.expanduser("~/.config/voz/aprendidas.txt")
UMBRAL_APRENDIDA = 0.9


def comando_permitido(comando, comandos_path):
    """Solo comandos de comandos.txt ({q}/{n}/campos libres como comodín) y nunca los peligrosos."""
    if _RE_PELIGROSO.search(comando):
        return False
    for _, plantilla in cargar_lineas(comandos_path):
        patron = re.escape(plantilla).replace(r"\{q\}", r"[\w%+.~\-]+").replace(r"\{n\}", r"(?:10|[1-9])").replace(r"\{v\}", r"(?:100|[1-9]?\d)")
        for c in CAMPOS_LIBRES:
            patron = patron.replace(r"\{" + c + r"\}", r"[A-Za-z0-9_\-=]+")
        if re.fullmatch(patron, comando):
            return True
    return False


def cargar_aprendidas(path=APRENDIDAS):
    """[(frase, [(etiqueta, comando), ...])] en el orden del archivo (la última es la más nueva)."""
    aprendidas = []
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                if "=>" not in line:
                    continue
                frase, resto = line.split("=>", 1)
                partes = [p.split(" = ", 1) for p in resto.strip().split(" ;; ")]
                if all(len(p) == 2 for p in partes):
                    aprendidas.append((frase.strip(), [(e.strip(), c.strip()) for e, c in partes]))
    except FileNotFoundError:
        pass
    return aprendidas


def guardar_aprendidas(aprendidas, path=APRENDIDAS):
    texto = "".join(f"{frase} => " + " ;; ".join(f"{e} = {c}" for e, c in pares) + "\n" for frase, pares in aprendidas)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    lk = _lock()

    def hacer():
        if lk is not None:
            lk.escribir_unico(path, texto, 0o600)
        else:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(texto)

    if lk is None:
        hacer()
    else:
        with lk.bloqueo(path):
            hacer()


# --- Qué vale la pena aprender. El mismo filtro para F12 (aprender) y la charla (voz_charla_aprender.anotar). ---
MIN_PALABRAS_APRENDER, MAX_PALABRAS_APRENDER = 2, 14
# Verbos por familia: "muevas la pestaña al 3" no puede quedar aprendido como "andá al workspace 3".
_FAMILIAS = tuple((f, re.compile(p)) for f, p in (
    ("abrir", r"abr[aei]\w*|open"),
    ("cerrar", r"cerr\w*|cierr\w*|close"),
    ("mover", r"muev\w*|move|movas?|move[lr]\w*|moveme|llev\w*|mand(?:a|ar|ame|alo|ala|es|e|as)|pas(?:a|ar|ame|alo|ala|es|e)"),
    ("ir", r"anda|andate|ir|vaya|vayas|go"),
    ("buscar", r"busc\w*|busqu\w*|search|googlea\w*"),
    ("subir", r"subi|sube|suba|subas|subir|subile|subime|subilo"),
    ("bajar", r"baja|baje|bajes|bajar|bajale|bajame|bajalo"),
    ("poner", r"pone|poner|poneme|pon|ponme|ponga|pongas|ponele|reproduc\w*|play"),
    ("borrar", r"borr\w*|elimin\w*|delete")))
# "pasame al workspace 2", "llevame al 3": sin nada en el medio es ir, no mover una ventana.
_RE_LLEVAME = re.compile(r"\b(?:llev|mand|pas)(?:a|ar|ame|arme|es)? (?:(?:al|a|el) )+(?:workspace|escritorio)\b")
_FAMILIA_COMANDO = (("ir", "focus({ workspace"), ("mover", "voz-ventana mover"), ("mover", "window.move"),
                    ("cerrar", "voz-ventana cerrar"), ("subir", "voz-media subir"), ("bajar", "voz-media bajar"),
                    ("poner", "voz-media play"))
_VACIAS_APRENDER = set("""que con por para los las del una uno unos unas este esta esto ese esa eso aca ahi alla mas muy
algo todo nada porfa favor lexa dale bueno ahora quiero queria podes puedes necesito me te le lo la el en al de y o a""".split())
# Verbos y palabras de orden que la IA puede poner aunque no los dijiste ("entrame en el 2" -> "andá al workspace 2").
_DE_ORDEN = set("""anda abri abrir abrime entra entrar entrame busca buscar buscame mostra mostrame pone poner poneme cerra cerrar
move mover mova manda mandar lleva llevar llevame pasa pasar baja bajar subi subir hace clic click dale play pausa segui volve
cambia saca quita deja workspace escritorio ventana pagina pestana video""".split())


def _familias(texto):
    t = normalizar(texto)
    fam = set()
    if _RE_LLEVAME.search(t):
        fam, t = {"ir"}, _RE_LLEVAME.sub(" ", t)
    return fam | {f for w in t.split() for f, rx in _FAMILIAS if rx.fullmatch(w)}


def _numeros_dichos(texto):
    """Los números de la frase, en cifras: "workspace tres" y "volumen cincuenta" cuentan."""
    out = set()
    for w in normalizar(texto).replace("%", " ").split():
        if w.isdigit():
            out.add(int(w))
        elif w not in ("un", "una", "one", "a"):
            n = NUMEROS.get(w)
            n = numero_volumen(w) if n is None else n
            if n is not None:
                out.add(int(n))
    return out


def familias_chocan(frase, ordenes, comandos=()):
    """True si la frase pide una cosa (cerrar, mover, buscar…) y la orden hace otra."""
    pedidas = _familias(frase)
    hechas = _familias(" y ".join(ordenes)) | {f for c in comandos for f, trozo in _FAMILIA_COMANDO if trozo in c}
    return bool(pedidas and hechas - pedidas)


def motivo_no_aprender(frase, ordenes, comandos=()):
    """Por qué no conviene aprender frase -> órdenes (lo que se dice de cada comando), o None si sirve."""
    f = normalizar(frase.replace("{n}", "1"))
    n = len(f.split())
    if not MIN_PALABRAS_APRENDER <= n <= MAX_PALABRAS_APRENDER:
        return f"la frase tiene {n} palabras (van de {MIN_PALABRAS_APRENDER} a {MAX_PALABRAS_APRENDER})"
    orden = normalizar(" y ".join(ordenes))

    def peso(t):
        return {w for w in t.split() if len(w) >= 3 and w not in _VACIAS_APRENDER and not w.isdigit()}
    pf, po = peso(f), peso(orden)
    nf, no = _numeros_dichos(frase.replace("{n}", "")), _numeros_dichos(" ".join(ordenes).replace("{n}", ""))
    if not (nf & no or any(a[:5] == b[:5] for a in pf for b in po)):
        return "la orden no tiene nada que ver con la frase"
    de_mas = sorted(w for w in po if w not in _DE_ORDEN and w not in NUMEROS and not any(w[:5] == b[:5] for b in pf))
    if de_mas or no - nf:
        return "la orden agrega algo que no se dijo: " + " ".join(de_mas + [str(x) for x in sorted(no - nf)])
    if familias_chocan(frase, ordenes, comandos):
        return f"la frase pide {'/'.join(sorted(_familias(frase)))} y la orden hace otra cosa"
    return None


def aprendidas_path():
    return os.environ.get("VOZ_APRENDIDAS") or APRENDIDAS


def buscar_aprendida(texto, comandos_path, path=None):
    """(frase, [(etiqueta, comando), ...]) de la aprendida más parecida (similitud >= 0,9), o None. No vale una con
    otros números ("al workspace 2" no es "al 3") ni una cuya orden sea de otra familia que lo que pide."""
    mejor, puntaje = None, 0.0
    for frase, pares in cargar_aprendidas(path or aprendidas_path()):
        r = difflib.SequenceMatcher(None, texto, frase).ratio()
        if (r > puntaje and r >= UMBRAL_APRENDIDA and _numeros_dichos(texto) == _numeros_dichos(frase)
                and not familias_chocan(texto, [e for e, _ in pares], [c for _, c in pares])):
            mejor, puntaje = (frase, pares), r
    if mejor is None:
        return None
    if not all(comando_permitido(c, comandos_path) for _, c in mejor[1]):
        print(f"[aprendida bloqueada] {mejor[0]!r}", file=sys.stderr)
        return None
    return mejor


# A la primera no se aprende: queda de candidata y pasa a aprendidas.txt si vuelve a salir igual más tarde.
CANDIDATAS = os.path.expanduser("~/.cache/voz/aprendidas-candidatas.json")
MAX_CANDIDATAS = 200
ESPERA_CANDIDATA_S = 60


def _segunda_vez(texto, comandos, ahora):
    """True si `texto` ya había salido con estos mismos comandos hace más de 60 s. Si no, lo anota de candidata."""
    ruta = os.environ.get("VOZ_CANDIDATAS") or CANDIDATAS
    try:
        with open(ruta, encoding="utf-8") as f:
            d = json.load(f)
        d = {k: v for k, v in d.items() if isinstance(v, dict) and "c" in v and "t" in v}
    except (OSError, ValueError, AttributeError):
        d = {}
    previa = d.get(texto)
    if previa and previa["c"] == comandos:
        if ahora - previa["t"] <= ESPERA_CANDIDATA_S:
            return False
        del d[texto]
        lista = True
    else:
        d.pop(texto, None)
        d[texto] = {"c": comandos, "t": ahora}
        lista = False
    try:
        os.makedirs(os.path.dirname(os.path.abspath(ruta)), exist_ok=True)
        tmp = f"{ruta}.{os.getpid()}.tmp"
        with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            json.dump(dict(list(d.items())[-MAX_CANDIDATAS:]), f, ensure_ascii=False)
        os.replace(tmp, ruta)
    except OSError:
        pass
    return lista


def aprender(texto, resueltos, comandos_path, path=None, ahora=None):
    """Guarda lo que eligió la IA para `texto`, la segunda vez que sale igual. No guarda nada si algún comando es
    peligroso o ajeno a comandos.txt, si no pasa motivo_no_aprender, ni mails, documentos o búsquedas en internet
    (su texto cambia cada vez). True si quedó en aprendidas.txt."""
    texto = normalizar(texto)
    if not texto or not resueltos or any(c.startswith(("voz-accion ", "voz-buscar ", "voz-manos escribir ", "voz-editar ")) or "voz-ojos " in c for _, c in resueltos):
        return False
    if not all(comando_permitido(c, comandos_path) for _, c in resueltos):
        return False
    if motivo_no_aprender(texto, [e for e, _ in resueltos], [c for _, c in resueltos]):
        return False
    import time
    if not _segunda_vez(texto, [c for _, c in resueltos], time.time() if ahora is None else ahora):
        return False
    path = path or aprendidas_path()
    aprendidas = [a for a in cargar_aprendidas(path) if a[0] != texto]
    aprendidas.append((texto, [(normalizar(e), c) for e, c in resueltos]))
    guardar_aprendidas(aprendidas, path)
    return True


# Diccionario que aprende: cada frase que el match local no entendió y resolvió la IA (o una aprendida) queda acá,
# solo en esta compu. voz-aprender muestra los pares repetidos y, con confirmación, los suma a correcciones.txt.
APRENDER_LOG = os.path.expanduser("~/.cache/voz/aprender.log")

# Últimas órdenes (frase y lo que se hizo), para que la IA entienda "poné otro", "subilo más", "lo mismo en Spotify".
# Solo local; a la IA van las frases de las órdenes de los últimos CONTEXTO_S segundos, nunca los comandos.
CONTEXTO_S = 120
CONTEXTO_MAX = 3


def _contexto_path():
    return os.environ.get("VOZ_CONTEXTO") or os.path.expanduser("~/.cache/voz/ultimas-ordenes.json")


def recordar_orden(texto, resueltos, ahora=None):
    """Guarda la orden ejecutada (frase dicha y frases de los comandos) para la próxima."""
    import time
    ahora = time.time() if ahora is None else ahora
    previas = [o for o in leer_contexto(ahora)]
    previas.append({"t": ahora, "dijo": texto, "hizo": [f for f, _ in resueltos]})
    try:
        os.makedirs(os.path.dirname(_contexto_path()), exist_ok=True)
        with open(_contexto_path(), "w", encoding="utf-8") as f:
            json.dump(previas[-CONTEXTO_MAX:], f, ensure_ascii=False)
    except OSError:
        pass


def leer_contexto(ahora=None):
    import time
    ahora = time.time() if ahora is None else ahora
    try:
        with open(_contexto_path(), encoding="utf-8") as f:
            ordenes = json.load(f)
    except (OSError, ValueError):
        return []
    return [o for o in ordenes if isinstance(o, dict) and ahora - o.get("t", 0) <= CONTEXTO_S][-CONTEXTO_MAX:]


def registrar_par(texto, resueltos, comandos_path, path=None):
    """Anota fecha, frase transcripta, frase del comando y comando (separados por tab). Solo un comando fijo de
    comandos.txt: nada de búsquedas, mails, documentos ni comandos con número (su texto cambia cada vez)."""
    import time
    texto = normalizar(texto)
    if not texto or len(resueltos) != 1:
        return False
    frase, comando = normalizar(resueltos[0][0]), resueltos[0][1]
    fijos, _ = cargar_comandos(comandos_path)
    if not frase or frase == texto or fijos.get(frase) != comando or not comando_permitido(comando, comandos_path):
        return False
    path = path or os.environ.get("VOZ_APRENDER_LOG") or APRENDER_LOG
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%F %T')}\t{texto}\t{frase}\t{comando}\n")
    return True


# Edición del texto seleccionado (F12 → voz-comando, sin grabar de nuevo). Local, antes de la IA/búsqueda.
MSG_SIN_SELECCION = "No hay texto seleccionado"
MSG_FORMATO = "Todavía no sé cambiar el formato (color, negrita…), solo el texto"
MSG_NO_ENTENDI = "No entendí qué querías hacer"
# hacelo/cambialo/traducilo… (clítico pegado o suelto), "hace que sea…", "pone esto en…" (no youtube/spotify).
_RE_EDICION = re.compile(
    r"^(?:"
    r"hace(?:lo|la|los|las|me|le)\b|"
    r"hace\s+(?:lo|la|los|las|me|le|este|esto|esta)\b|"
    r"hace\s+que\s+sea\b|"
    r"cambia(?:lo|la|los|las)\b|"
    r"cambia\s+(?:lo|la|los|las|este|esto|esta)\b|"
    r"pasa(?:lo|la|los|las)\b|"
    r"pasa\s+(?:lo|la|los|las|este|esto|esta)\b|"
    r"pone(?:lo|la|los|las)\b|"
    r"pone\s+(?:lo|la|los|las)\b|"
    r"pone\s+esto\s+en\b|"
    r"traduci(?:lo|la|los|las)\b|"
    r"traduci\s+(?:lo|la|los|las|este|esto|esta)\b|"
    r"resumi(?:lo|la|los|las)\b|"
    r"resumi\s+(?:lo|la|los|las|este|esto|esta)\b|"
    r"corregi(?:lo|la|los|las)\b|"
    r"corregi\s+(?:lo|la|los|las|este|esto|esta)\b|"
    r"mejora(?:lo|la|los|las)\b|"
    r"mejora\s+(?:lo|la|los|las|este|esto|esta)\b|"
    r"reescribi(?:lo|la|los|las)\b|"
    r"reescribi\s+(?:lo|la|los|las|este|esto|esta)\b|"
    r"acorta(?:lo|la|los|las)\b|"
    r"acorta\s+(?:lo|la|los|las|este|esto|esta)\b|"
    r"alarga(?:lo|la|los|las)\b|"
    r"alarga\s+(?:lo|la|los|las|este|esto|esta)\b"
    r")"
)
_RE_EDICION_NO = re.compile(
    r"\b(?:clic|click|boton)\b|\b(?:silencio|mute)\b|"
    r"^hace(?:me|nos)\s+(?:\w+\s+){0,2}preguntas?\b|"
    r"\b(?:youtube|spotify|github|twitter|netflix|terminal)\b|"
    r"\b(?:calendario|calendar|agenda|evento|cita|reunion)\b"
)
_RE_FORMATO = re.compile(
    r"\b(?:"
    r"color(?:es)?|rojo|roja|azul|verde|amarillo|negro|blanco|naranja|violeta|rosa|gris|marron|"
    r"negrita|bold|cursiva|italica|italic|subrayad\w*|underline|"
    r"tamano|fuente|font|tipografia|"
    r"letra\s+(?:mas\s+)?(?:grande|chica|pequena)|"
    r"resaltar|resaltad\w*|highlight|marcador|"
    r"alinear|alinead\w*|centrar|centrad\w*|justificar|"
    r"titulo|heading"
    r")\b"
)
_CMD_PRIORIDAD_EDICION = (
    "voz-media ", "voz-ojos ", "voz-youtube ", "voz-spotify ", "voz-leer ",
    "voz-agenda ", "voz-flow ",
    "setsid -f voz-youtube ", "setsid -f voz-spotify ", "setsid -f voz-ojos ",
)


def es_pedido_edicion(texto):
    """True si la frase (ya limpia, sin Lexa) pide transformar el texto seleccionado."""
    if not texto or _RE_EDICION_NO.search(texto):
        return False
    return bool(_RE_EDICION.match(texto))


def es_formato_visual(texto):
    """True si pide formato visual (color, negrita, cursiva…): voz-comando solo pega texto plano."""
    return bool(texto and _RE_FORMATO.search(texto))


def comando_editar(texto):
    return f'voz-editar "{quote_plus(texto)}"'


def _comando_prioriza_sobre_edicion(resueltos):
    if not resueltos:
        return False
    c = resueltos[0][1]
    return c.startswith(_CMD_PRIORIDAD_EDICION)


# Freno local: lo que no matchea solo puede terminar en búsqueda (voz-buscar) si tiene 5 palabras o más
# o es claramente una pregunta. Así una frase corta mal escuchada no gasta una búsqueda ni se lee en voz alta.
MIN_PALABRAS_BUSQUEDA = 5
_RE_PREGUNTA_RAW = re.compile(
    r"[¿?]|^\W*(?:\w*lex\w*\W+)?(?:qué|cuál(?:es)?|cómo|cuándo|dónde|quién(?:es)?|cuánt[oa]s?|por\s+qué)\b", re.I)
_RE_PREGUNTA_LIMPIA = re.compile(r"^(?:cual(?:es)?|como|cuando|donde|quien(?:es)?|cuant[oa]s?|por que)\b")


def puede_buscar(texto_raw, texto):
    """True si la frase (texto = ya limpia, sin Lexa ni muletillas) puede ir a búsqueda sin haberla pedido con "buscame"."""
    if es_pedido_edicion(texto):
        return False
    return (len(texto.split()) >= MIN_PALABRAS_BUSQUEDA or bool(_RE_PREGUNTA_RAW.search(texto_raw))
            or bool(_RE_PREGUNTA_LIMPIA.match(texto)))


def frenar_busquedas(resueltos, texto_raw, texto):
    if puede_buscar(texto_raw, texto):
        return resueltos
    return [(f, c) for f, c in resueltos if not c.startswith("voz-buscar ")]


# Órdenes de una sola palabra que se disparan fácil por error: solas valen únicamente con la palabra clave
# ("Play, Lexa"). La forma larga ("dale play", "poné silencio") vale siempre.
SOLO_CON_LEXA = {"play", "silencio", "mute"}


# Orden corta: con hasta 7 palabras que ya son un comando de medios completo (voz-media: pausa, play, siguiente,
# anterior, adelantar, retroceder, volumen (también "volumen cincuenta"), silencio), voz corta la grabación con un silencio breve y ejecuta directo.
# Cualquier otra orden ("abrir youtube") espera el silencio normal, para poder seguir con "y buscá...".
MAX_PALABRAS_CORTA = 7
# Desde estas palabras la frase va directo a la IA (con la lista de comandos): las órdenes largas y encadenadas
# las entiende mejor que el match local, que puede agarrar un pedazo. Si la IA falla, queda el match local.
MIN_PALABRAS_IA = 8
MAX_PALABRAS_VOLUMEN = 10  # "poné el volumen al setenta y cinco por ciento" = 9
COMANDOS_CORTOS = ("voz-media ",)


def orden_corta_comando(texto_raw, comandos_path, correcciones_path):
    """(frase, comando) si la frase (sin Lexa ni muletillas) tiene hasta 7 palabras y el match local, sin IA, la
    resuelve entera a un solo comando de medios (COMANDOS_CORTOS); si no, None."""
    _, _, status, resueltos, texto = procesar(texto_raw, comandos_path, correcciones_path, usar_ia=False)
    if (status == "MATCH" and len(resueltos) == 1 and resueltos[0][1].startswith(COMANDOS_CORTOS)
            and 1 <= len(texto.split()) <= MAX_PALABRAS_CORTA and cobertura(texto, resueltos) > 0.5):
        return resueltos[0]
    return None


def orden_corta(texto_raw, comandos_path, correcciones_path):
    return orden_corta_comando(texto_raw, comandos_path, correcciones_path) is not None


_RE_SOLO_RUIDO = re.compile(r"(?:\[[^\[\]]{1,60}\]|\([^()]{1,60}\))\s*\.?")


def es_error_dictado(texto_raw):
    """El dictado devolvió un mensaje de error ("Error: The daemon is already processing audio"), no una frase."""
    t = texto_raw.strip()
    # "[Música]", "[SILENCIO]", "(Puerto de la mano)": el dictado anotando ruido, no alguien hablando ("[Música]" abría Spotify).
    return t.lower().startswith("error:") or bool(_RE_SOLO_RUIDO.fullmatch(t))


# Entrada al modo charla tolerante al dictado: "modo" (o "modos", "mudo") seguido de algo parecido a "charla"
# ("modo charlas", "mudo chala", "modo char la", "modo charla axa"). Siempre local, nunca la IA. "modo avión",
# "modo oscuro", "modo clase" o una "charla" suelta no entran. "modo Lexa" (con la palabra clave) también entra.
MODO_CHARLA = "modo charla"
_MODOS = {"modo", "modos", "mudo", "mudos"}
UMBRAL_CHARLA = 0.75
MAX_PALABRAS_MODO_CHARLA = 6


def es_modo_charla(texto):
    """True si la frase (normalizada, hasta 6 palabras) pide el modo charla."""
    palabras = texto.split()
    if len(palabras) > MAX_PALABRAS_MODO_CHARLA:
        return False
    for i, w in enumerate(palabras[:-1]):
        if w in _MODOS and any(difflib.SequenceMatcher(None, c, "charla").ratio() >= UMBRAL_CHARLA
                               for c in (palabras[i + 1], "".join(palabras[i + 1:i + 3]))):
            return True
    # Frase corta donde "modo" salió mal pero "charla" se entiende ("¿Qué es el chagla?", "mudo chala"): solo si el
    # resto son palabritas que Whisper pone en lugar de "modo".
    if 2 <= len(palabras) <= 4 and difflib.SequenceMatcher(None, palabras[-1], "charla").ratio() >= UMBRAL_CHARLA:
        if all(w in _MODOS or w in _EN_LUGAR_DE_MODO for w in palabras[:-1]):
            return True
    return False


_EN_LUGAR_DE_MODO = {"que", "es", "el", "la", "en", "a", "al", "como", "todo", "mudo", "moda", "modos", "un", "una"}

# --- Calendario por voz (voz-agenda / flow-lexa cal). Local, 0 tokens, nunca la IA. ---
# Se resuelve ANTES del match flojo y de la IA, y ANTES de "deshacer"/"cancelar"/"abrir calendario",
# para que "borrá la cita" no se confunda con borrar archivos ni con Escape.
_RE_ABRIR_CALENDARIO = re.compile(
    r"^(?:abri\w*|open)\s+(?:el\s+|google\s+|mi\s+)?(?:calendario|calendar)\b")
# "abrí el calendario" a secas abre la Agenda de Lexa (antes se parecía demasiado a "ordená el calendario").
_RE_VER_AGENDA = re.compile(r"(?:abri\w*|abre\w*|mostra\w*|muestra\w*|open|show(?: me)?)\s+(?:(?:el|la|mi|the|my)\s+)?(?:calendario|calendar|agenda)(?:\s+(?:de|in|en)(?:\s+lexa)?)?")
_RE_NOTICIAS = re.compile(r"(?:(?:lee\w*|deci\w*|conta\w*|dame|mostra\w*|que)\s+)?(?:(?:las|los|hay de)\s+)?(?:ultim[ao]s\s+)?(?:noticias|titulares)(?:\s+(?:de\s+hoy|del\s+dia|hoy|hay))?")
_RE_CTX_CAL = re.compile(
    r"\b(?:calendario|calendar|agenda|evento|eventos|reunion|reuniones|cita|citas)\b")
_RE_ARCHIVO = re.compile(
    r"\b(?:archivo|archivos|carpeta|carpetas|documento|documentos|pdf|foto|fotos)\b")
_RE_AGENDAR_FIN = re.compile(
    r"(?:\s+y)?\s+(?:agendalo|agendala|agendame|anotalo|anotala|agregalo|agregala)$")
_RE_AGENDAR_VERBO = re.compile(
    r"\b(?:agend\w+|anot\w+|agreg\w+)\b")
_RE_PONE_CAL = re.compile(
    r"\b(?:pone|pon|poner|poneme|ponme)\b.*\b(?:calendario|agenda)\b|"
    r"\b(?:calendario|agenda)\b.*\b(?:pone|pon|poner|poneme)\b")
_RE_HOY = re.compile(
    r"\b(?:que|cual(?:es)?)\s+(?:tengo|hay|tienes|tenes|viene)\b.*\bhoy\b|"
    r"\b(?:agenda|calendario)\s+de\s+hoy\b|"
    r"\bwhat do i have today\b|\bwhat have i got today\b")
_RE_MANANA = re.compile(
    r"\b(?:que|cual(?:es)?)\s+(?:tengo|hay|tienes|tenes|viene)\b.*\bmanana\b|"
    r"\b(?:agenda|calendario)\s+de\s+manana\b|"
    r"\bwhat do i have tomorrow\b")
_RE_SEMANA = re.compile(
    r"\b(?:que|cual(?:es)?)\s+(?:tengo|hay|tienes|tenes|viene)\b.*\b(?:esta|la)\s+semana\b|"
    r"\b(?:agenda|calendario)\s+de\s+(?:esta\s+|la\s+)?semana\b|"
    r"\bwhat do i have this week\b")
_RE_PROXIMO = re.compile(
    r"\bproximo\s+(?:evento|cita|reunion)\b|"
    r"\b(?:evento|cita|reunion)\s+proximo\b|"
    r"\bcual(?: es)?(?: mi)?(?: el)? proximo\b|"
    r"\bwhats? my next event\b|\bwhat is my next event\b")
_RE_CONSULTA = re.compile(
    r"\b(?:a que hora|que hora|que dia|cuando)\s+(?:tengo|me toca|voy(?:\s+a|\s+al)?)\s+"
    r"(?:(?:el|la|los|las|mi|mis|al|a la)\s+)?(.+)$")
_RE_CONSULTA_FIN = re.compile(r"\s+(?:a que hora|que hora|que dia|cuando)\b.*$")
# "lo agendaste" o "no quiero que agendes" hablan de agendar, no lo piden.
_RE_NO_AGENDAR = re.compile(
    r"\b(?:agendaste|anotaste|agregaste|agendes|anotes|agregues)\b|\bno\b.{0,25}\b(?:agend|anot|agreg)"
    # "¿dónde las anotás?", "las charlas que tenés anotadas": pregunta por lo anotado, no pide anotar.
    r"|^(?:y )?donde\b.*\b(?:anot|agend)|\b(?:tenes|tienes|tengo|estan?|quedan?) (?:\w+ )?(?:anotad|agendad)[oa]s?\b")
MAX_PALABRAS_AGENDAR = 35  # más largo y sin empezar por el verbo es alguien hablando, no un evento
_RE_MOVER = re.compile(
    r"\b(?:move|mover|moveme|pasa|pasar|pasame|reprograma|reprogramar|reprogramame|reschedule)\b|^(?:cambia|cambiame|cambiar|corre|correme|correr)\b")
# "al viernes", "to friday", "a mañana": a dónde va un evento, aunque no diga "evento" ni "para".
_RE_A_UN_DIA = re.compile(r"\b(?:(?:para|al?|to) (?:el )?(?:proximo |next )?(?:lunes|martes|miercoles|jueves|viernes|sabado|domingo|hoy|manana|pasado manana|"
                          r"monday|tuesday|wednesday|thursday|friday|saturday|sunday|today|tomorrow)|a las? (?:\d{1,2}|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce)"
                          r"|(?:to|at) \d{1,2}(?: ?[ap] ?m)?)\b")
# Cosas que se corren o se cambian y no son del calendario ("cambiá la canción a las 5" no mueve un evento).
_RE_MOVER_OTRA = re.compile(r"\b(?:cancion|musica|tema|volumen|brillo|fondo|idioma|alarma|temporizador|timer|tarea|recordatorio|video|voz|modo)\b")
_RE_HORA_CAL = re.compile(
    r"\bcambia\w*\s+(?:la\s+)?hora\b")
_RE_BORRAR_CAL = re.compile(
    r"\b(?:borra|borrar|borrame|cancela|cancelar|cancelalo|cancelala)\b")
_RE_DESHACER_CAL = re.compile(
    r"\b(?:deshace|deshacer|deshacelo|undo)\b")
_RE_ORDENAR_CAL = re.compile(
    r"\b(?:ordena|ordenar|ordename)\b")
_RE_NO_BORRAR = re.compile(r"\b(?:eso|esto|esta|aquel|lo ultimo|la ultima)\b")
_SI_AGENDA = {"si", "yes", "ok", "dale", "confirmo"}
_NO_AGENDA = {"no", "nop", "nope"}
_RE_HORA_SUELTA = re.compile(
    r"^(?:a\s+las?|a\s+la)?\s*\d{1,2}(?:[:h]\d{2})?\s*(?:hs|horas?)?$|"
    r"^(?:una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|mediodia)$")
_RE_CUAL = re.compile(
    r"^(?:el\s+)?(?:primero|segundo|tercero|uno|dos|tres|\d+)$")


def comando_agenda(accion, q=""):
    if q:
        return f'voz-agenda {accion} "{quote_plus(q)}"'
    return f"voz-agenda {accion}"


def _pendiente_agenda_path():
    env = os.environ.get("VOZ_AGENDA_PENDIENTE")
    if env:
        return env
    run = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return os.path.join(run, "voz", "agenda-pendiente.json")


def _pendiente_tarea_path():
    env = os.environ.get("VOZ_TAREA_PENDIENTE")
    if env:
        return env
    run = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return os.path.join(run, "voz", "tarea-pendiente.json")


# --- App Flow Lexa por voz (voz-flow): grabación, panel, tareas, listas. Local, 0 tokens. ---
# Se resuelve ANTES del match flojo y de la IA. No pisa dictado, corte de texto ni el modo charla.
_RE_DICTADO_AUDIO = re.compile(
    r"\b(?:dictar|dictado|escribir|transcribi|start dictation|start writing)\b")
_RE_CTX_GRAB = re.compile(
    r"\b(?:llamada|llamadas|reunion|reuniones|call|meeting|grabacion|grabaciones|recording)\b")
_RE_INICIAR_GRAB = re.compile(
    r"\b(?:graba|grabar|grabame|grabemos|record)\b|"
    r"\b(?:empeza|empezar|start)\s+(?:a\s+)?(?:grabar|recording|la\s+grabacion)\b|"
    r"\bpone(?:te)?\s+a\s+grabar\b")
_RE_DETENER_GRAB = re.compile(
    r"^(?:para|parar|parame)\s+(?:la\s+|de\s+|el\s+)?(?:grabacion|grabar|recording)\b|"
    r"^(?:corta|cortar|cortame)\s+(?:la\s+|el\s+)?(?:grabacion|recording)\b|"
    r"^(?:termina|terminar)\s+(?:la\s+|esta\s+|el\s+)?(?:llamada|grabacion|reunion|call|recording|meeting)\b|"
    r"^(?:deja de grabar|stop recording|stop the (?:call|recording)|hang up)\b|"
    r"^(?:para de grabar)\b")
_RE_ABRIR_APP = re.compile(
    r"^(?:abri|abrir|abrime|open)\s+(?:(?:el|la|mi|the|a)\s+)?(?:lexa|panel|dashboard|app|aplicacion)(?:\s+de\s+lexa)?\b|"
    r"^(?:abri|abrir|abrime|open)\s+flow(?:\s+lexa)?\b|"
    r"^(?:mostra|mostrame|muestrame|show(?:\s+me)?)\s+(?:el\s+|la\s+|mi\s+|the\s+)?(?:dashboard|panel|lexa|app)(?:\s+de\s+lexa)?\b")
_RE_LISTAR_TAREAS = re.compile(
    r"^(?:(?:mis|las)\s+)?tareas(?:\s+(?:de\s+)?(?P<c1>hoy|manana|proximas?))?$|"
    r"^(?:que|cuales)\s+tareas\s+(?:tengo|hay|tenes)(?:\s+(?:para\s+|de\s+)?(?P<c2>hoy|manana|proximas?))?$|"
    r"^(?:mostra|mostrame|muestrame|lista|listame|decime|lee|leeme|leer)\s+"
    r"(?:las\s+|mis\s+|de\s+)?tareas(?:\s+(?:de\s+|para\s+)?(?P<c3>hoy|manana|proximas?))?$|"
    r"^lista de tareas$|"
    r"^(?:que|cuales)\s+(?:tengo|hay)\s+para\s+(?P<c4>hoy|manana)$|"
    r"^(?:what(?:s| is| are)?(?: my)? tasks|my tasks|show(?: me)? my tasks)$")
_RE_VERBO_ALTA = (
    r"(?:agrega\w*|anota\w*|suma\w*|pone\w*|ponme|pon|crea\w*|apunta\w*|arma\w*|hace\w*)")
_RE_TAREA_VARIAS = re.compile(
    r"^(?:" + _RE_VERBO_ALTA + r")\s+(?:(?:me|le)\s+)?"
    r"(?P<n>\d+|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez)\s+"
    r"tareas\b[\s:,]*(?P<resto>.+)$")
_RE_TAREA = re.compile(
    r"^(?:" + _RE_VERBO_ALTA + r")\s+(?:(?:me|le)\s+)?"
    r"(?:una\s+|la\s+|nueva\s+)*tarea\b[\s:,]*(?:(?:de|para|que)\s+)?(.*)$|"
    r"^nueva\s+tarea\b[\s:,]*(.*)$|"
    r"^(?:(?:hare|hago|voy a(?:cer)?|quiero)\s+)?(?:una\s+|la\s+|nueva\s+)?tarea\s+"
    r"(?:de\s+|para\s+|que\s+)(?P<de>.+)$")
_RE_RECORDAME = re.compile(
    r"^(?:recordame|recuerdame|acordame|remind me)\s+(.+)$|"
    r"^(?:anota|anotame|agrega|crea|pone)\s+(?:un\s+|una\s+)?recordatorio\s+(?:de\s+|para\s+)?(.+)$")
_RE_TAREA_A_CAL = re.compile(
    r"\b(?:al|en el|en la|en mi)\s+(?:calendario|agenda|calendar)\b")
_RE_CTX_CAL_TAREA = re.compile(
    r"\b(?:calendario|calendar|agenda|evento|eventos|cita|citas|reunion|reuniones)\b")
_RE_CREAR_LISTA = re.compile(
    r"^(?:" + _RE_VERBO_ALTA + r"|nueva)\s+"
    r"(?:me\s+)?(?:una\s+|la\s+|nueva\s+)?lista\s+(?:de\s+)?(?P<q>.+)$|"
    r"^lista\s+(?:de\s+)?(?P<q2>\S+[,:]\s*.+)$")
_RE_AGREGAR_LISTA = re.compile(
    r"^(?:" + _RE_VERBO_ALTA + r")\s+"
    r"(?P<item>.+?)\s+(?:a|en)\s+(?:la\s+)?lista\s+(?:de\s+)?(?P<nombre>.+)$")
_RE_EN_TAREAS = re.compile(
    r"\b(?:en|a)\s+(?:las\s+|mis\s+|la\s+)?tareas\b")
_RE_TENGO_QUE = re.compile(
    r"(?:que\s+)?tengo que\s+(?P<q>.+)$")
_RE_HARE_TAREA = re.compile(
    r"^(?:hare|hago|voy a(?:cer)?|quiero)\s+")
_RE_PARTIR_FLOW = re.compile(
    r"\s+(?:y\s+)?(?:despues|luego)(?!\s+de\b)\s+")
_RE_RELLENO_FLOW = re.compile(
    r"^(?:eh+|eu+|euh+|este|bueno|dale|che|mmm+|hmm+|mm+|a ver|ahora|"
    r"ok|okay|mira|pues|entonces|bien|y bueno|"
    r"(?:y\s+)?(?:despues|luego)(?!\s+de\b))(?:\s*,)?\s+")
# Verbos de alta (tarea/lista) y errores típicos del dictado. No incluye agendar/posponer/grabar.
_VERBOS_ALTA = (
    "agrega", "agregame", "agregar", "agrego",
    "anota", "anotame", "anotar",
    "apunta", "apuntame", "apuntar",
    "pone", "poneme", "ponme", "pon", "poner",
    "arma", "armame", "armar",
    "crea", "creame", "crear",
    "suma", "sumame", "sumar",
    "hace", "haceme", "hacer",
)
_VERBOS_ALTA_ERR = {
    "aguame", "agredame", "agreame", "agreme", "agueame", "agregame",
    "agueme", "agrege", "agregue", "agremeh",
}
_NO_VERBO_ALTA = (
    "agend", "pospon", "record", "recuerd", "grab", "marc", "tach", "borr",
    "mostr", "lee", "busc", "abr", "paus", "cancel", "orden", "deshac",
    "complet", "pasa", "muev", "mov",
)
_RE_LEER_LISTA = re.compile(
    r"^(?:lee|leeme|leer|mostra|mostrame|decime)\s+(?:la\s+)?lista\s+(?:de\s+)?(?P<nom>.+)$|"
    r"^(?:la\s+)?lista\s+(?:de\s+)?(?P<nom2>(?!tareas\b)[^:]+)$")
_RE_HECHA = re.compile(
    r"^(?:marca\w*|tacha\w*|completa\w*)\s+(?:como\s+)?(?:hecha|hecho|listo)\s+(?P<q>.+)$|"
    r"^(?:marca\w*|tacha\w*)\s+(?:la\s+)?(?:tarea\s+)?(?P<q2>.+?)\s+(?:como\s+)?(?:hecha|hecho|listo)$|"
    r"^(?:ya\s+(?:hice|termine|esta)\s+)(?:la\s+)?(?:tarea\s+)?(?:de\s+|del\s+)?(?P<q3>.+)$|"
    r"^(?:tacha\w*)\s+(?P<q4>.+)$")
_RE_BORRAR_TAREA = re.compile(
    r"^(?:borra\w*|elimina\w*|saca\w*)\s+(?:la\s+)?tarea\s+(?P<q>.+)$")
_RE_POSPONER = re.compile(
    r"^(?:pospone\w*)\s+(?P<q>.+)$|"
    r"^(?:pasa\w*|pasame)\s+(?:la\s+)?tarea\s+(?P<q2>.+)$|"
    r"^(?:pasa\w*|pasame)\s+(?P<q3>.+?)\s+para\s+(?P<cuando>.+)$")
_RE_POSPONER_NO = re.compile(
    r"\b(?:terminal|siguiente|video|cancion|tema|pantalla)\b")
_RE_HORA_POSP = re.compile(r"^(?:las?\s+)?\d{1,2}(?:[:h]\d{2})?\s*(?:hs|horas?)?$")
_RE_PANTALLA = re.compile(r"\b(?:pantalla|screen|esto|eso|aca|aqui|selected|seleccion)\b")


def comando_flow(accion, q="", extra=""):
    bits = [f"voz-flow {accion}"]
    if q:
        bits.append(f'"{quote_plus(q)}"')
    if extra:
        bits.append(f'"{quote_plus(extra)}"')
    return " ".join(bits)


def frase_para_flow(texto_raw):
    """Match de tareas/listas: sin tildes, con coma y dos puntos (el parser de flow-lexa los usa)."""
    s = unicodedata.normalize("NFKD", texto_raw or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r"[^\w\s:,]", " ", s)
    s = re.sub(r"\s*:\s*", ": ", s)
    s = re.sub(r"\s*,\s*", ", ", s)
    s = " ".join(s.split())
    s = re.sub(r"([:,])", r" \1 ", s)
    s = " ".join(s.split())
    s = quitar_palabra_clave_todas(s)[0]
    s = re.sub(r"\s*,\s*", ", ", s)
    s = re.sub(r"\s*:\s*", ": ", s)
    s = _RE_Y_BORDE.sub("", s).strip()
    return " ".join(s.split())


def _strip_relleno_flow(texto):
    """Saca muletillas al principio de una orden (eh, euu, este, bueno, a ver…)."""
    t = (texto or "").strip()
    t = t.lstrip(", ").strip()
    anterior = None
    while t and t != anterior:
        anterior = t
        t = _RE_RELLENO_FLOW.sub("", t).strip()
        t = t.lstrip(", ").strip()
    return t


def _es_verbo_alta(palabra):
    w = (palabra or "").lower().rstrip(",")
    if not w or any(w.startswith(p) for p in _NO_VERBO_ALTA):
        return False
    if w in _VERBOS_ALTA or w in _VERBOS_ALTA_ERR:
        return True
    if len(w) < 5:
        return False
    mejor, ratio = "", 0.0
    for v in _VERBOS_ALTA:
        r = difflib.SequenceMatcher(None, w, v).ratio()
        if r > ratio:
            mejor, ratio = v, r
    return ratio >= 0.70 and abs(len(w) - len(mejor)) <= 3


def _canon_verbo_alta(texto):
    """Si el primer verbo suena a agregame/anotá/poneme (con error de dictado), lo deja canónico."""
    pal = (texto or "").split()
    if not pal:
        return texto
    w = pal[0].rstrip(",")
    if not _es_verbo_alta(w):
        return texto
    if w in _VERBOS_ALTA_ERR or w not in _VERBOS_ALTA:
        pal[0] = "agregame"
    return " ".join(pal)


def _normalizar_q_lista(q):
    """'compras, leche, pan y huevos' (sin dos puntos: así sale del dictado) → 'compras: leche…'."""
    q = (q or "").strip().strip(",").strip()
    if not q or ":" in q:
        return q
    m = re.match(r"^(\S+?),?\s+(.+)$", q)
    if m and re.search(r",|\sy\s", m.group(2)):
        return f"{m.group(1).rstrip(',')}: {m.group(2).strip()}"
    return q


def _extraer_tengo_que(texto):
    m = _RE_TENGO_QUE.search(texto or "")
    if not m:
        return ""
    q = (m.group("q") or "").strip()
    q = re.sub(r"^(?:que\s+)+", "", q).strip()
    return q


def _parece_tarea_lista(texto):
    """True si suena a alta de tarea/lista (para preguntar en vez de mandar a la IA)."""
    t = (texto or "").strip()
    if not t or _RE_ARCHIVO.search(t) or _RE_DICTADO_AUDIO.search(t) or _RE_TAREA_A_CAL.search(t):
        return False
    if _RE_CTX_CAL_TAREA.search(t) and not re.search(r"\btareas?\b", t):
        return False
    pal = t.split()
    verbo = bool(pal) and _es_verbo_alta(pal[0].rstrip(","))
    hay_tarea = bool(re.search(r"\btareas?\b", t))
    hay_lista = bool(re.search(r"\blista\b", t))
    hay_tengo = bool(_RE_TENGO_QUE.search(t))
    hay_en = bool(_RE_EN_TAREAS.search(t))
    if hay_lista and "reproduccion" not in t:
        return True
    if hay_en or (verbo and (hay_tarea or hay_tengo)):
        return True
    if hay_tarea and (verbo or hay_tengo or _RE_HARE_TAREA.match(t)):
        return True
    return False


def _inicio_orden_flow(texto):
    t = (texto or "").strip()
    if not t:
        return False
    pal = t.split()
    if _es_verbo_alta(pal[0].rstrip(",")):
        return True
    if re.match(r"^(?:(?:hare|hago|voy a(?:cer)?|quiero)\s+)?(?:una\s+|la\s+|nueva\s+)?(?:tarea|lista)\b", t):
        return True
    if _RE_EN_TAREAS.search(t) or _RE_TENGO_QUE.search(t):
        return True
    return False


def _filtro_tareas_voz(m):
    gd = m.groupdict() if m else {}
    for k in ("c1", "c2", "c3", "c4"):
        v = (gd.get(k) or "").strip()
        if v:
            if v.startswith("prox") or v == "manana":
                return "proximas"
            return ""
    return ""


def _g(m, *nombres):
    gd = m.groupdict()
    for n in nombres:
        v = (gd.get(n) or "").strip()
        if v:
            return v
    for v in m.groups():
        if v:
            return str(v).strip()
    return ""


def _clasificar_flow_uno(t):
    """Un intento sobre texto ya limpio (sin muletillas, verbo canónico o original)."""
    if not t or _RE_ARCHIVO.search(t) or _RE_DICTADO_AUDIO.search(t):
        return None
    if _RE_INICIAR_GRAB.search(t) and _RE_CTX_GRAB.search(t):
        return "grabacion", "", ""
    if _RE_DETENER_GRAB.match(t):
        return "detener", "", ""
    if _RE_ABRIR_APP.match(t):
        return "abrir", "", ""
    m = _RE_CREAR_LISTA.match(t)
    if m:
        q = _normalizar_q_lista(_g(m, "q", "q2"))
        if q and not re.match(r"tareas?\b", q):
            return "lista", q, ""
        if re.search(r"\blista\b", t) and not re.search(r"\btareas?\b", t):
            return "lista", "", ""
    m = _RE_AGREGAR_LISTA.match(t)
    if m and "tarea" not in t.split("lista")[0]:
        item = (m.group("item") or "").strip()
        nombre = (m.group("nombre") or "").strip()
        nombre = re.sub(r"^(la\s+)?lista\s+(de\s+)?", "", nombre).strip()
        if item and nombre and "tarea" not in item.split():
            return "agregar-lista", item, nombre
    m = _RE_LEER_LISTA.match(t)
    if m:
        nom = _g(m, "nom", "nom2")
        nom = re.sub(r"^(la\s+)?lista\s+(de\s+)?", "", nom).strip()
        if nom and nom not in ("tareas", "tarea") and not _RE_PANTALLA.search(nom):
            return "leer-lista", nom, ""
    m = _RE_HECHA.match(t)
    if m:
        q = _g(m, "q", "q2", "q3", "q4")
        if q:
            return "hecha", q, ""
    m = _RE_BORRAR_TAREA.match(t)
    if m and not _RE_CTX_CAL_TAREA.search(t):
        q = (m.group("q") or "").strip()
        if q:
            return "borrar", q, ""
    m = _RE_POSPONER.match(t)
    if m and not _RE_CTX_CAL_TAREA.search(t) and not _RE_POSPONER_NO.search(t):
        cuando = (m.groupdict().get("cuando") or "").strip()
        if cuando and _RE_HORA_POSP.match(cuando):
            pass
        else:
            q = _g(m, "q", "q2")
            q3 = (m.groupdict().get("q3") or "").strip()
            if q3 and cuando:
                q = f"{q3} para {cuando}"
            if q:
                return "posponer", q, ""
    m = _RE_LISTAR_TAREAS.match(t)
    if m:
        filtro = _filtro_tareas_voz(m)
        return "tareas", filtro, ""
    if not _RE_TAREA_A_CAL.search(t) and "lista" not in t.split():
        m = _RE_TAREA_VARIAS.match(t)
        if m:
            n = (m.group("n") or "").strip()
            resto = (m.group("resto") or "").strip()
            if resto:
                return "tarea", f"{n} tareas: {resto}", ""
        m = _RE_TAREA.match(t)
        if m:
            q = _g(m, "de") or (m.group(1) or m.group(2) or "").strip()
            return "tarea", q, ""
        ctx_tareas = bool(_RE_EN_TAREAS.search(t) or re.search(r"\btareas?\b", t))
        pal0 = t.split()[0].rstrip(",") if t.split() else ""
        if ctx_tareas or _es_verbo_alta(pal0):
            q = _extraer_tengo_que(t)
            if q:
                return "tarea", q, ""
        t2 = _RE_HARE_TAREA.sub("", t).strip()
        if t2 != t:
            m = _RE_TAREA.match(t2) or _RE_TAREA.match("agregame " + t2)
            if m:
                q = _g(m, "de") or (m.group(1) or m.group(2) or "").strip()
                if q:
                    return "tarea", q, ""
    m = _RE_RECORDAME.match(t)
    if m:
        q = (m.group(1) or m.group(2) or "").strip()
        if q:
            return "recordar", q, ""
    return None


def _clasificar_flow(texto):
    """(accion, q, extra) o None. texto puede traer comas/dos puntos (frase_para_flow)."""
    t = _strip_relleno_flow(texto)
    if not t:
        return None
    for cand in (t, _canon_verbo_alta(t)):
        acc = _clasificar_flow_uno(cand)
        if acc:
            return acc
    return None


def _partir_flow(texto):
    """Corta 'después/luego haré una tarea de X' en órdenes; no corta 'después de las 10'."""
    t = _strip_relleno_flow(texto)
    if not t:
        return []
    bits = _RE_PARTIR_FLOW.split(t)
    if len(bits) == 1:
        return [t]
    partes, acc = [], bits[0]
    for b in bits[1:]:
        b = _strip_relleno_flow(b)
        b = _RE_HARE_TAREA.sub("", b).strip()
        b = _strip_relleno_flow(b)
        if acc.strip() and (_inicio_orden_flow(b) or _clasificar_flow(b) or _parece_tarea_lista(b)):
            partes.append(_strip_relleno_flow(acc))
            acc = b
        else:
            acc = (acc + " despues " + b).strip()
    if acc.strip():
        partes.append(_strip_relleno_flow(acc))
    return [p for p in partes if p]


def _preguntar_flow(texto):
    """Si suena a tarea/lista pero no se entiende el contenido: preguntar, no la IA."""
    t = _strip_relleno_flow(texto)
    if not _parece_tarea_lista(t):
        return None
    if re.search(r"\blista\b", t) and not re.search(r"\btareas?\b", t):
        return "lista", "", ""
    return "tarea", "", ""


def pedidos_flow(texto):
    """[(frase, comando voz-flow), ...] si hay una o más órdenes de la app; si no, None."""
    t = _strip_relleno_flow(texto)
    if not t:
        return None
    partes = _partir_flow(t)
    if not partes:
        return None
    out = []
    for p in partes:
        acc = _clasificar_flow(p)
        if acc is None:
            acc = _preguntar_flow(p)
        if acc is None:
            if out:
                return None
            return None
        out.append((p, comando_flow(acc[0], acc[1], acc[2])))
    if not out:
        acc = _preguntar_flow(t)
        if not acc:
            return None
        out = [(t, comando_flow(acc[0], acc[1], acc[2]))]
    if len(out) >= 2:
        n = len(out)
        out = [(f, f"VOZ_FLOW_CADENA={n} {c}") for f, c in out]
    return out


def es_pedido_flow(texto):
    return pedidos_flow(texto) is not None


def hay_pendiente_agenda():
    """True si hay un Sí/No, hora o 'cuál' de calendario pendiente (menos de 2 min)."""
    try:
        with open(_pendiente_agenda_path(), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return False
    if not isinstance(d, dict) or not d.get("tipo"):
        return False
    try:
        return time.time() - float(d.get("t") or 0) <= 120
    except (TypeError, ValueError):
        return False


def hay_pendiente_tarea():
    """True si Lexa está esperando día/hora de una tarea (menos de 2 min)."""
    try:
        with open(_pendiente_tarea_path(), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return False
    if not isinstance(d, dict) or not d.get("tipo"):
        return False
    try:
        return time.time() - float(d.get("t") or 0) <= 120
    except (TypeError, ValueError):
        return False


_RE_DIA_TAREA = re.compile(
    r"\b(?:pasado\s+manana|(?:el\s+)?(?:lunes|martes|miercoles|jueves|"
    r"viernes|sabado|domingo)|hoy|manana)\b")
_RE_HORA_TAREA = re.compile(
    r"\b(?:a\s+las?\s+(?:\d{1,2}(?::\d{2})?|una|dos|tres|cuatro|cinco|seis|"
    r"siete|ocho|nueve|diez|once|doce)(?:\s+de\s+la\s+(?:manana|tarde|noche))?|"
    r"a\s+la\s+(?:manana|tarde|noche)|"
    r"\d{1,2}(?::\d{2})?\s*(?:hs|horas?|am|pm)\b|"
    r"al\s+mediodia|mediodia|esta\s+(?:manana|tarde|noche))\b")
_RE_CANCEL_TAREA = re.compile(
    r"^(?:deja(?:lo|me|melo)?|cancel[ae]\w*|olvidalo|olvidate|olvid[ae]|basta)$")
_RE_SKIP_TAREA = re.compile(
    r"^(?:sin\s+fecha|sin\s+hora|no\s+hace\s+falta|cualquier\s+dia|"
    r"da\s+igual|cuando\s+pueda|algun\s+dia)$")
# Relleno típico al contestar "¿Para qué día?": "para mañana", "para a las 11".
_RE_RESTO_CUANDO = re.compile(
    r"\b(?:para|que|dia|hora|el|la|los|las|a|al|de|del|en|y|un|una|"
    r"cuando|por|con|me|te|lo|se|le|mi|tu|su|este|esta|eso|asi|"
    r"entonces|bueno|che|eh|pues|nomas|dale|ahi|aca|aqui)\b")


def es_respuesta_cuando(texto):
    """True si la frase entera es día, hora, saltear o cancelar (no un sí/no ni una orden nueva)."""
    t = (texto or "").strip()
    if not t or t in _SI_AGENDA or t in _NO_AGENDA:
        return False
    if _RE_CANCEL_TAREA.match(t) or _RE_SKIP_TAREA.match(t):
        return True
    resto = _RE_DIA_TAREA.sub(" ", t)
    resto = _RE_HORA_TAREA.sub(" ", resto)
    resto = _RE_RESTO_CUANDO.sub(" ", resto)
    resto = " ".join(resto.split())
    return resto == "" and bool(_RE_DIA_TAREA.search(t) or _RE_HORA_TAREA.search(t))


def resolver_pendiente_tarea(texto):
    """Día/hora/saltear/cancelar si hay una tarea a medias. Nunca consume sí/no.
    Se resuelve ANTES del pendiente de agenda, del match de agenda y de la IA."""
    if not hay_pendiente_tarea():
        return None
    t = (texto or "").strip()
    if not t or t in _SI_AGENDA or t in _NO_AGENDA:
        return None
    if es_respuesta_cuando(t):
        return t, comando_flow("responder", t)
    # Frase corta con día/hora y sin orden nueva: es la respuesta a ¿para qué día?
    if (len(t.split()) <= 8
            and (_RE_DIA_TAREA.search(t) or _RE_HORA_TAREA.search(t))
            and not es_pedido_flow(t)
            and _clasificar_agenda(t) is None):
        return t, comando_flow("responder", t)
    return None


def _texto_agenda(texto):
    """Saca relleno típico del dictado ('mira', 'agendalo' al final, 'y' de las comas)."""
    t = texto.strip()
    t = re.sub(r"^(?:(?:mira|bueno|ok|okay|este|entonces|a ver)(?:\s+y)?\s+)+", "", t)
    t = _RE_AGENDAR_FIN.sub("", t)
    t = re.sub(r"^(?:y\s+)+|(?:\s+y)+$", "", t)
    return t.strip()


# Una ventana, una terminal, una app o un workspace nunca es un evento, se diga lo que se diga alrededor.
_RE_NO_ES_EVENTO = re.compile(r"\b(?:ventanas?|windows?|terminal(?:es)?|consolas?|workspaces?|escritorio|desktop|pestanas?|tabs?|kitty|alacritty|navegador|browser|"
                              r"librewolf|firefox|chrome|carpetas?|archivos?|folders?|files?|papelera)\b|\bno (?:es|era) (?:un|ningun) evento\b")
_RE_ES_APP = re.compile(r"\b(?:app|apps|aplicacion|aplicaciones|programa|programas)\b")
_RE_DICE_EVENTO = re.compile(r"\b(?:evento|eventos|reunion|reuniones|cita|citas|calendario|agenda)\b")


def nunca_evento(texto):
    t = normalizar(texto or "")
    return bool(_RE_NO_ES_EVENTO.search(t) or _RE_ES_APP.search(t) and not _RE_DICE_EVENTO.search(t))


def _clasificar_agenda(texto):
    """(accion, q) o None. texto ya normalizado, sin Lexa."""
    acc = _clasificar_agenda_(texto)
    return None if acc and acc[0] in ("mover", "hora", "borrar") and nunca_evento(texto) else acc


def _clasificar_agenda_(texto):
    """_clasificar_agenda antes de descartar lo que nombra una ventana, una app o un workspace."""
    t = (texto or "").strip()
    if not t or _RE_ABRIR_CALENDARIO.match(t) or _RE_ARCHIVO.search(t):
        return None
    ctx = bool(_RE_CTX_CAL.search(t))
    # Preguntas de lectura primero (patrones estrictos). "mañana tengo X, agendalo" no entra acá.
    if _RE_PROXIMO.search(t):
        return "proximo", ""
    if _RE_HOY.search(t) and not _RE_MANANA.search(t) and not _RE_SEMANA.search(t):
        return "hoy", ""
    if _RE_MANANA.search(t) and "semana" not in t:
        return "manana", ""
    if _RE_SEMANA.search(t):
        return "semana", ""
    if _RE_ORDENAR_CAL.search(t) and ctx:
        return "ordenar", ""
    if _RE_DESHACER_CAL.search(t) and ctx:
        return "deshacer", ""
    m = _RE_CONSULTA.search(t)
    if m:
        q = _RE_CONSULTA_FIN.sub("", m.group(1)).strip()
        q = re.sub(r"\s+en\s+(?:(?:la|mi|el)\s+)?(?:agenda|calendario)$", "", q)
        if q and q not in ("hoy", "manana", "ahora"):
            return "buscar", q
    if _RE_NO_AGENDAR.search(t):
        return None
    cuerpo = _texto_agenda(t)
    if len(t.split()) > MAX_PALABRAS_AGENDAR and not re.match(r"(?:agend|anot|agreg)", cuerpo):
        return None
    if (_RE_AGENDAR_VERBO.search(t) or _RE_PONE_CAL.search(t) or _RE_AGENDAR_FIN.search(t)):
        q = re.sub(
            r"^(?:agend\w+|anot\w+|agreg\w+|pone(?:me|le)?|pon)\s+",
            "", cuerpo)
        q = re.sub(
            r"^(?:(?:en|al|a)\s+(?:(?:el|mi|la)\s+)?)?(?:calendario|agenda)\s+",
            "", q)
        q = _texto_agenda(q).strip() or cuerpo or t
        return "agregar", q
    if _RE_HORA_CAL.search(t) and (ctx or "hora" in t):
        q = re.sub(r"^cambia\w*\s+(?:la\s+)?hora\s+(?:de\s+)?", "", t).strip() or t
        return "hora", q
    if _RE_MOVER.search(t) and (ctx or _RE_A_UN_DIA.search(t) or re.search(r"^(?:move|mover|moveme|pasa|pasar|pasame)\b.*\bpara\b", t)) \
            and (ctx or not _RE_MOVER_OTRA.search(t)):
        q = re.sub(r"^(?:move|mover|moveme|pasa|pasar|pasame|reprograma|reprogramar|reprogramame|reschedule|cambia|cambiame|cambiar|corre|correme|correr)\s+", "", t).strip() or t
        return "mover", q
    if _RE_BORRAR_CAL.search(t) and (ctx or (not _RE_NO_BORRAR.search(t) and len(t.split()) >= 3)):
        q = re.sub(r"^(?:borra|borrar|borrame|cancela|cancelar|cancelalo|cancelala)\s+", "", t)
        q = re.sub(r"\s+(?:del|de el|en el)\s+(?:calendario|agenda)$", "", q).strip() or t
        return "borrar", q
    return None


def pedido_agenda(texto):
    """(frase, comando voz-agenda) si la frase pide el calendario; si no, None."""
    acc = _clasificar_agenda(texto)
    if not acc:
        return None
    return texto, comando_agenda(acc[0], acc[1])


def es_pedido_agenda(texto):
    return _clasificar_agenda(texto) is not None


def resolver_pendiente_agenda(texto):
    """Sí/No, hora o 'cuál' si hay un pedido de calendario a medias."""
    if not hay_pendiente_agenda():
        return None
    t = (texto or "").strip()
    if t in _SI_AGENDA:
        return t, comando_agenda("confirmar", "si")
    if t in _NO_AGENDA:
        return t, comando_agenda("confirmar", "no")
    if _RE_HORA_SUELTA.match(t) or _RE_CUAL.match(t):
        return t, comando_agenda("responder", t)
    try:
        with open(_pendiente_agenda_path(), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    if (d.get("tipo") == "hora" and len(t.split()) <= 6) or d.get("tipo") == "ambiguo":
        return t, comando_agenda("responder", t)
    return None


_RE_CONTESTAR = re.compile(
    r"\b(?:(?:contest|respond|respont)(?:a|e|ar|er|as|es)(?:\s+a)?\s+(?:esto|eso|(?:este|ese|el|al)\s+(?:mail|email|gmail|correo|mensaje|chat|comentario))"
    r"|(?P<le>contestale|respondele)|reply to this)\b")
_RE_EXPLICAR = re.compile(r"\b(?:que es (?:esto|eso|lo que)|explic\w*|de que (?:se )?trata|que dice|que significa|que me llego|what is this|explain)\b")
_RE_NO_CONTESTAR = re.compile(r"\b(?:busc\w*|como|record\w*|acorda\w*|anota\w*|agenda\w*|tengo que|no)\b.*\b(?:contest|respond)")


def pedido_contestar(texto):
    """(frase, comando) si pide contestar lo que tiene en pantalla, dicho como sea; si además pide que le expliquen, --explicar."""
    m = _RE_CONTESTAR.search(texto or "")
    if not m or _RE_NO_CONTESTAR.search(texto):
        return None
    cola = re.sub(r"^(?:por mi|por favor)\b", "", texto[m.end():].strip()).strip()
    if cola.startswith("y ") or _RE_EXPLICAR.search(cola):
        cola = ""
    if cola and m.group("le") and cola.startswith("que "):
        cola = "Decile " + cola
    comando = "setsid -f voz-ojos contestar" + (" --explicar" if _RE_EXPLICAR.search(texto) else "")
    return texto, comando + (f' "{quote_plus(cola)}"' if cola else "")


_RE_RESALTADO = re.compile(r"\b(?:resaltad[oa]|resaltando|subrayad[oa]|subrayando|highlight(?:ed|ing))\b")
_RE_RESALTADO_VER = re.compile(r"\b(?:pantalla|screen|mouse|raton|estoy|esto|i am|im)\b")   # "esto": correcciones.txt cambia "estoy"
_RE_RESALTADO_PREGUNTA = re.compile(r"\b(?:que|cual|cuanto|mira\w*|resultado|what|look)\b")
_RE_RESALTADO_NO = re.compile(r"\b(?:borr\w*|copi\w*|pega\w*|traduc\w*|cambi\w*|hace\w*|pone\w*|escrib\w*|negrita|lee\w*|read)\b")


def pedido_resaltado(texto):
    """(frase, comando) si pregunta por lo que tiene resaltado: la frase ENTERA va a voz-ojos mirar (partida en
    ordenes, "y decime el resultado de esa suma" terminaba en una busqueda web)."""
    t = texto or ""
    plano = "".join(c for c in unicodedata.normalize("NFD", t.lower()) if not unicodedata.combining(c))
    if not (_RE_RESALTADO.search(plano) and _RE_RESALTADO_VER.search(plano) and _RE_RESALTADO_PREGUNTA.search(plano)):
        return None
    if _RE_RESALTADO_NO.search(plano):
        return None
    return t, f'setsid -f voz-ojos mirar "{quote_plus(t)}"'


# --- Piloto web (voz-piloto): "entrá a Wikipedia y decime...", "en la web, ...", "piloto, ..." ---
# Viene apagado (voz-piloto prender). Frenarlo anda siempre. El pedido va en base64: nunca lo interpreta el shell.
_RE_WEB = re.compile(
    r"^\W*(?:(?P<lexa>\w+)\W+)?(?:(?:por favor|please)\W+)?(?:"
    r"(?:modo )?(?:piloto|pilot)\W+(?P<a>\w.+)"
    r"|(?:en|usa|usando|con|in|on|use|using)\s+(?:la\s+|el\s+|mi\s+|the\s+|my\s+)?(?:pagina\s+)?(?:web|navegador|browser|"
    r"(?:(?P<w2>work|personal)\s+)?(?:google\s+)?chrome(?:\s+(?:de\s+|del\s+)?(?P<w1>trabajo|personal))?)\W+(?:(?:para|y|to|and)\s+)?(?P<c>\w.+)"
    r"|(?:(?:podes|podrias|quiero que|necesito que|can you)\s+)?(?P<b>(?:entra|entrame|entrar|entres|anda|metete|navega|go|navigate)\s+(?:a|al|en|por|to|into)\s+"
    r"(?!(?:(?:el|la|mi|the|my)\s+)?(?:workspace|escritorio|ventana|terminal|spotify|calendario|agenda|tareas?|lista|lexa|desktop|window)\b)"
    r"(?!\w+(?:ar|er|ir)\b)"      # "entró a trabajar y..." no es una página
    r".+?\W(?:y|and)\s+\w.+))$", re.I | re.S)
_RE_EN_CHROME = re.compile(r"[\s,]+(?:en|desde|con|in|on|using)\s+(?:el\s+|mi\s+|the\s+|my\s+)?(?:(?P<w2>work|personal)\s+)?(?:google\s+)?chrome(?:\s+(?:de\s+|del\s+)?(?P<w1>trabajo|personal))?$", re.I)
_RE_WEB_PARAR = re.compile(r"(?:para|parate|para todo|frena|frenate|frena todo|detenete|basta|stop|wait|espera)(?: (?:el |the )?(?:piloto|navegador|pilot|browser)| (?:la )?web)?")
_RE_WEB_SEGUIR = re.compile(r"(?:listo |ya esta |ya entre |dale )?(?:segui|continua|seguir|continue|go on|keep going)(?: (?:vos|con eso|con la web|el piloto))?")


# Piloto de escritorio (voz-escritorio): "encargate de...", "en la compu, ...", "manejá la compu y ...". También viene apagado.
_RE_PC = re.compile(
    r"^\W*(?:(?P<lexa>\w+)\W+)?(?:(?:por favor|please)\W+)?(?:"
    r"(?:encargate|ocupate|take care)(?:\s+(?:vos|tu))?(?:\s+(?:de|of))?\W+"
    r"|(?:hacelo|hazlo)\s+(?:vos|tu)\W+"
    r"|(?:(?:en|usa|usando|maneja|con|on|use|using)\s+)(?:la\s+|mi\s+|el\s+|the\s+|my\s+)?(?:compu|computadora|pc|escritorio|computer)\W+(?:(?:para|y|to|and)\s+)?"
    r")(?P<p>\w.+)$", re.I | re.S)


def pedido_escritorio(texto_raw):
    """(frase, comando) si pide una tarea de varios pasos en la compu y el piloto de escritorio por voz está prendido."""
    if not os.path.exists(os.path.join(os.environ.get("VOZ_ESCRITORIO_DIR") or os.path.expanduser("~/.local/share/lexa-escritorio"), "prendido")):
        return None
    crudo = unicodedata.normalize("NFC", texto_raw or "").strip()
    m = _RE_PC.match("".join(unicodedata.normalize("NFD", c)[0] for c in crudo))
    if not m or (m.group("lexa") and normalizar(m.group("lexa")) not in LEXA):
        return None
    pedido = crudo[m.start("p"):m.end("p")].strip(" .,")
    return (pedido, "setsid -f voz-escritorio hacer b64:" + codificar(pedido)) if len(pedido.split()) >= 2 else None


# --- Carpetas y archivos ("abrí mi carpeta de imágenes", "mostrame mis descargas", "abrí la última captura") y pedidos a
# Claude Code ("pedile a Claude en lexa-agent que revise las pruebas"). 0 tokens de Lexa: Claude Code usa tu plan. ---
_F_VER = (r"^(?:(?:abri(?:r|me|rme)?|abre(?:me)?|mostra(?:r|me|rme)|muestra(?:me)?|(?:anda|ir|ve|entra|entrar)\s+a|open(?:\s+up)?|"
          r"show(?:\s+me)?|go\s+to)\s+)(?:(?:a|el|la|las|los|mi|mis|the|my)\s+)*")
_F_CUALES = (r"(?P<q>imagenes|fotos|capturas(?:\s+de\s+pantalla)?|descargas|documentos|videos|musica|pictures|photos|images|"
             r"screenshots|downloads|documents|music)")
_RE_F_CARPETA = re.compile(_F_VER + r"(?:(?:carpeta|folder|directorio)\s+(?:(?:de|del|of|mi|mis|la|las|los|el)\s+)*(?P<n>\w[\w .-]*?)|(?P<en>\w[\w .-]*?)\s+folder|" + _F_CUALES + ")$")
_RE_F_ULTIMO = re.compile(_F_VER + r"(?:ultim[oa]|latest|last|newest)\s+(?P<q>imagen|foto|captura(?:\s+de\s+pantalla)?|descarga|documento|video|image|photo|picture|screenshot|download|document)$")
_RE_CLAUDE_PEDIR = re.compile(
    r"^\W*(?:(?P<lexa>\w+)\W+)?(?:(?:por favor|please)\W+)?(?:pedile|pedi|pidele|decile|dile|mandale|ask|tell)\s+(?:a\s+|to\s+)?(?:claude|cloud|clod)(?:\s+code)?"
    r"(?:\s+(?:en|in)\s+(?:(?:la|el|mi|mis|the|my)\s+)*(?:(?:carpeta|proyecto|repo|folder|project)\s+(?:de\s+)?)?(?P<q>[^,:]{2,40}?))?"
    r"(?:\s*[,:]\s*(?:que\s+)?|\s+(?:que|to)\s+)(?P<t>\w.+)$", re.I | re.S)


# Borrar y mover carpetas o archivos: todo a la Papelera con voz-carpetas; la Papelera nunca se vacía.
_RE_BORRAR_COSA = re.compile(r"^(?:(?:por favor|podes|puedes|podrias)\s+)?(?:borra|borrar|borrame|elimina|eliminar|eliminame|"
                             r"elimines|borres|manda\s+a\s+la\s+papelera|tira|tirar|delete)\s+(?:(?:el|la|las|los|mi|mis|the)\s+)*"
                             r"(?P<tipo>carpeta|archivo|folder|file)\s+(?:(?:de|del|que\s+(?:dice|se\s+llama))\s+)?(?P<q>.+?)$")
_RE_VACIAR_PAPELERA = re.compile(r"\b(?:vacia|vaciar|vaciame|limpia|limpiar|borra|borrar|elimina|eliminar|empty)\s+(?:la\s+|the\s+)?"
                                 r"(?:papelera|trash|basura)")
_RE_MOVER_COSA = re.compile(r"^(?:(?:por favor|podes|puedes|podrias)\s+)?(?:move|mover|moveme|mueve|movela|pasa|pasar|mete|meter|"
                            r"mande|manda|lleva)\s+(?:(?:el|la|las|los|mi|mis)\s+)*(?P<tipo>carpeta|archivo)\s+(?:(?:de|del)\s+)?"
                            r"(?P<q>.+?)\s+(?:a|al|adentro\s+de|dentro\s+de|en)\s+(?:(?:la|el|mi|mis)\s+)*(?:carpeta\s+(?:de\s+)?)?(?P<d>.+?)$")

_CREAR = (r"^(?:(?:por favor|podes|puedes|podrias|me)\s+)*(?:crea|crear|creame|crees|hace|haceme|hacer|arma|armame|"
          r"agrega|agregame|create|make|nueva)\s+(?:(?:una|un|a|nueva|new)\s+)*(?:carpeta|folder)\s+(?:nueva\s+|new\s+)?")
_NOMBRE = r"(?:(?:que\s+se\s+llame|llamada|con\s+el\s+nombre(?:\s+de)?|de\s+nombre|called|named)\s+)?(?P<n>.+?)"
_DONDE = r"(?:en|adentro\s+de|dentro\s+de|in|inside)\s+(?:(?:la|el|mi|mis|my|the)\s+)*(?:carpeta\s+(?:de\s+)?)?(?P<d>.+?)"
_RE_CREAR_CARPETA = re.compile(_CREAR + _NOMBRE + r"(?:\s+" + _DONDE + r")?$")
_RE_CREAR_CARPETA_ANTES = re.compile(_CREAR + _DONDE + r"\s+(?:que\s+se\s+llame|llamada|con\s+el\s+nombre(?:\s+de)?|called|named)\s+(?P<n>.+?)$")


_DE_LA = r"(?:(?:el|la|las|los|mi|mis)\s+)*"
_RE_RENOMBRAR = (
    re.compile(r"^(?:(?:por favor|podes|puedes|podrias)\s+)?(?:renombra|renombrar|renombrame|renombres|rename)\s+" + _DE_LA +
               r"(?:(?:carpeta|archivo|folder|file)\s+)?(?:(?:de|del)\s+)?(?P<q>.+?)\s+(?:a|por|como|to)\s+(?:(?:que\s+se\s+llame|llamada|con\s+el\s+nombre(?:\s+de)?|called)\s+)?(?P<n>.+?)$"),
    re.compile(r"^(?:(?:por favor|podes|puedes|podrias)\s+)?(?:cambia|cambiale|cambiar|cambiame|cambies)\s+(?:el\s+)?nombre\s+(?:a|de|del)\s+" + _DE_LA +
               r"(?:(?:carpeta|archivo|folder|file)\s+)?(?:(?:de|del)\s+)?(?P<q>.+?)\s+(?:a|por)\s+(?P<n>.+?)$"),
    re.compile(r"^(?:(?:por favor|podes|puedes|podrias)\s+)?(?:pone|ponele|poner|poneme|pongas)\s+(?:de\s+)?nombre\s+(?P<n>.+?)\s+(?:a|para)\s+" + _DE_LA +
               r"(?:(?:carpeta|archivo|folder|file)\s+)?(?:(?:de|del)\s+)?(?P<q>.+?)$"),
)
_RE_COPIAR = re.compile(r"^(?:(?:por favor|podes|puedes|podrias)\s+)?(?:copia|copiar|copiame|copies|duplica|copy)\s+" + _DE_LA +
                        r"(?P<tipo>carpeta|archivo|folder|file)\s+(?:(?:de|del)\s+)?(?P<q>.+?)\s+(?:a|al|en|adentro\s+de|dentro\s+de|to)\s+(?:(?:la|el|mi|mis)\s+)*"
                        r"(?:carpeta\s+(?:de\s+)?)?(?P<d>.+?)$")
_RE_COMPRIMIR = (
    re.compile(r"^(?:(?:por favor|podes|puedes|podrias)\s+)?(?:comprime|comprimi|comprimir|comprimeme|comprimas|zipea|zipear|compress)\s+" + _DE_LA +
               r"(?:(?:carpeta|archivo|folder|file)\s+)(?:(?:de|del)\s+)?(?P<q>.+?)$"),
    re.compile(r"^(?:(?:por favor|podes|puedes|podrias)\s+)?(?:hace|haceme|hacer|hagas|arma|armame|crea|creame|make)\s+(?:un\s+|a\s+)?(?:zip|archivo\s+zip|zip\s+file)\s+(?:de|del|of)\s+" +
               _DE_LA + r"(?:(?:carpeta|archivo|folder|file)\s+)?(?:(?:de|del)\s+)?(?P<q>.+?)$"),
)


def _nombre_crudo(texto_raw, nombre):
    """El nombre tal cual se dictó (tildes, ñ, mayúsculas, guiones) para el nombre ya normalizado; el mismo nombre si no se
    puede alinear. Normaliza la frase cruda palabra por palabra y busca ahí la secuencia del nombre."""
    if not texto_raw or not nombre:
        return nombre
    try:
        crudas, fichas = unicodedata.normalize("NFC", texto_raw).split(), []
        for i, w in enumerate(crudas):
            fichas += [(tok, i) for tok in normalizar(w).split()]
        buscado = nombre.split()
        tokens = [f[0] for f in fichas]
        for ini in range(len(tokens) - len(buscado), -1, -1):  # la última vez: el nombre va casi al final de la frase
            if tokens[ini:ini + len(buscado)] == buscado:
                idx = sorted({fichas[j][1] for j in range(ini, ini + len(buscado))})
                crudo = " ".join(crudas[i] for i in idx).strip(" .,;:!?¿¡\"'«»()[]")
                return crudo if crudo and normalizar(crudo) == " ".join(buscado) else nombre
    except Exception:
        pass
    return nombre


def pedido_crear_carpeta(texto, texto_raw=None):
    """(frase, comando) para "creá una carpeta que se llame X en Descargas"; si no, None. 0 tokens. texto_raw: la frase como se
    dijo, para que el nombre conserve tildes, ñ y mayúsculas."""
    t = (texto or "").strip(" .,!?")
    m = _RE_CREAR_CARPETA_ANTES.match(t) or _RE_CREAR_CARPETA.match(t)
    if not m:
        return None
    d = m.group("d")
    n = _nombre_crudo(texto_raw, m.group("n"))
    return t, "voz-carpetas crear " + shlex.quote(n) + (f" {shlex.quote(d)}" if d else "")


def pedido_borrar_mover(texto, texto_raw=None):
    """(frase, comando) para "eliminá la carpeta plan 2233", "mové la carpeta X a Documentos", "renombrá la carpeta X a Y",
    "copiá la carpeta X a Documentos", "comprimí la carpeta X" o "vaciá la papelera"; si no, None. texto: normalizado y sin
    "Lexa". texto_raw: la frase como se dijo (para los nombres nuevos)."""
    t = (texto or "").strip(" .,!?")
    crear = pedido_crear_carpeta(t, texto_raw)
    if crear:
        return crear
    if _RE_VACIAR_PAPELERA.search(t):
        return t, "voz-carpetas vaciar-papelera"
    m = _RE_BORRAR_COSA.match(t)
    if m:
        return t, f"voz-carpetas borrar {shlex.quote(m.group('q'))}"
    for r in _RE_RENOMBRAR:
        m = r.match(t)
        if m:
            return t, f"voz-carpetas renombrar {shlex.quote(m.group('q'))} {shlex.quote(_nombre_crudo(texto_raw, m.group('n')))}"
    m = _RE_COPIAR.match(t)
    if m:
        return t, f"voz-carpetas copiar {shlex.quote(m.group('q'))} {shlex.quote(m.group('d'))}"
    for r in _RE_COMPRIMIR:
        m = r.match(t)
        if m:
            return t, f"voz-carpetas comprimir {shlex.quote(m.group('q'))}"
    m = _RE_MOVER_COSA.match(t)
    if m and not re.fullmatch(r"(?:workspace|escritorio)\s*\d*|\d+", m.group("d")):
        return t, f"voz-carpetas mover {shlex.quote(m.group('q'))} {shlex.quote(m.group('d'))}"
    return None


def pedido_carpeta(texto):
    """(frase, comando) si pide abrir una carpeta tuya o el archivo más nuevo, o None. texto: normalizado."""
    texto = _RE_ABRIR_REMATE.sub("", (texto or "").strip())
    en = " --en" if re.match(r"(?:open|show|go)\b", texto) else ""
    m = _RE_F_ULTIMO.match(texto)
    if m:
        return texto, f"setsid -f voz-app ultimo{en} {shlex.quote(m.group('q'))}"
    m = _RE_F_CARPETA.match(texto)
    if not m or re.search(r"\s(?:y|and)\s", texto):  # con otra orden atrás lo resuelve el que encadena
        return None
    return texto, f"setsid -f voz-app carpeta{en} {shlex.quote(m.group('n') or m.group('en') or m.group('q'))}"


def pedido_archivo(texto):
    """(frase, comando) para buscar un archivo tuyo ("buscame el pdf del contrato", "dónde está el archivo de la factura")
    o contestar a la última lista ("la segunda", "abrí la carpeta"). Todo local: voz-archivos y voz_archivos.py."""
    import voz_archivos
    t = _RE_ABRIR_REMATE.sub("", (texto or "").strip())
    e = voz_archivos.eleccion(t)
    if e:
        return t, f"setsid -f voz-archivos {e[0]}" + (f" {e[1]}" if e[0] == "elegir" else "")
    if not voz_archivos.entender(t):
        return None
    return t, f"setsid -f voz-archivos voz {shlex.quote(t)}"


def pedido_claude(texto_raw):
    """(frase, comando) para "pedile a Claude [en CARPETA] que ...", con el texto tal cual se dijo."""
    crudo = unicodedata.normalize("NFC", texto_raw or "").strip()
    m = _RE_CLAUDE_PEDIR.match("".join(unicodedata.normalize("NFD", c)[0] for c in crudo))
    if not m or (m.group("lexa") and normalizar(m.group("lexa")) not in LEXA):
        return None
    q = crudo[m.start("q"):m.end("q")] if m.group("q") else ""
    return crudo, f"voz-manos claude-pedir {codificar(q) if q else '-'} {codificar('Te pido que ' + crudo[m.start('t'):])}"


def _piloto(nombre):
    """Archivo del piloto en la carpeta de la sesión, como dict o número; None si no está."""
    run = os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache/voz/run")
    try:
        with open(os.path.join(run, "voz", nombre), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def pedido_piloto(texto):
    """"pará" mientras el piloto trabaja, o "seguí" cuando quedó esperando que inicies sesión."""
    if _RE_WEB_PARAR.fullmatch(texto or ""):
        pid = _piloto("piloto-ocupado")
        if isinstance(pid, int) and os.path.exists(f"/proc/{pid}"):
            return texto, "voz-piloto parar"
        pid = _piloto("escritorio-ocupado")
        if isinstance(pid, int) and os.path.exists(f"/proc/{pid}"):
            return texto, "voz-escritorio parar"
    if _RE_WEB_SEGUIR.fullmatch(texto or ""):
        u = _piloto("piloto-ultimo.json")
        if isinstance(u, dict) and u.get("espera") and time.time() - float(u.get("t") or 0) < 900:
            return texto, "setsid -f voz-piloto seguir"
        u = _piloto("escritorio-ultimo.json")
        if isinstance(u, dict) and u.get("espera") and time.time() - float(u.get("t") or 0) < 900:
            return texto, "setsid -f voz-escritorio seguir"
    return None


# --- Aprender sin terminal: la voz del usuario, las correcciones del diccionario y las recetas del piloto. Todo local. ---
_PRE_APRENDER = r"^(?:(?:por favor|please|ahora|bueno|dale|ok)\s+)*(?:(?:quiero|necesito|quisiera|queria|podes|puedes|me gustaria)\s+(?:que\s+)?(?:te\s+)?)?"
_FIN_APRENDER = r"(?:\s+(?:por favor|ahora|nomas|ya|please|now))*$"
_RE_APRENDER_VOZ = re.compile(
    _PRE_APRENDER + r"(?:(?:aprende|aprendete|aprender|aprendas|ensenarte|ensenate|conoce|conocete|conocer|conozcas|reconoce|reconocer|"
    r"reconozcas|memoriza|memorizate|registra|registrate|graba|grabate|entrena|entrenate|entrenar)(?:\s+(?:te|me))?\s+(?:de\s+)?mi\s+voz|"
    r"(?:reconoceme|reconocerme|conoceme|conocerme|que\s+me\s+reconozcas|que\s+me\s+conozcas)|"
    r"(?:learn|recognize|recognise|know|train\s+on)\s+my\s+voice)" + _FIN_APRENDER)
_RE_APRENDER_TODO = re.compile(
    _PRE_APRENDER + r"(?:(?:aprende|aprendete|aprender|aprendas|mejora|mejorate|actualiza|actualizate|corregite|corrigete)"
    r"(?:\s+(?:de\s+)?(?:tus|los|mis|todos\s+tus|todos\s+los)\s+(?:errores|fallas|equivocaciones)|\s+de\s+lo\s+que\s+(?:te\s+)?(?:corregi|dije)|"
    r"\s+(?:lo\s+nuevo|todo|las\s+correcciones|tus\s+correcciones)|\s+(?:el|tu)\s+diccionario|\s+(?:de\s+)?tus\s+correcciones)?"
    r"|learn(?:\s+from\s+(?:your|the)\s+mistakes)?)" + _FIN_APRENDER)
_RE_RECETA_GUARDAR = re.compile(
    r"^\W*(?:(?P<lexa>\w+)\W+)?(?:(?:por favor|please)\W+)?(?:guarda|guardame|aprende|aprendete|memoriza|memorizate|anota|"
    r"recorda|grabame|graba|armame|arma)(?:\s+(?:me|te))?\s+(?:todo\s+)?(?:eso|esto|esa tarea|esta tarea|la tarea|lo que hiciste|"
    r"lo ultimo|lo que acabas de hacer|la receta|una receta)\s+(?:como\s+(?:receta\s+)?(?:llamada\s+)?|con\s+(?:el\s+)?nombre\s+|bajo\s+el\s+nombre\s+)"
    r"(?P<n>\w.{1,60}?)\W*$", re.I)
_RE_RECETA_OLVIDAR = re.compile(
    r"^\W*(?:(?P<lexa>\w+)\W+)?(?:(?:por favor|please)\W+)?(?:olvida|olvidate|borra|elimina|saca|quita|forget|delete)(?:\s+(?:de|of))?\s+(?:la\s+|the\s+)?"
    r"receta\s+(?:de\s+|llamada\s+|called\s+)?(?P<n>\w.{1,60}?)\W*$", re.I)
_RE_RECETA_HACER = re.compile(
    r"^(?:(?:por favor|please)\s+)?(?:(?P<v>hace|haz|hacer|ejecuta|corre|repeti|repite|lanza|usa|activa|pone|ponele|do|run)\s+)?(?:(?P<r>la\s+receta|receta|the\s+recipe)\s+)?(?P<n>\w.{0,60})$")


def _sin_tildes(texto):
    return "".join(unicodedata.normalize("NFD", c)[0] for c in texto)


def pedido_receta(texto_raw, sin_clave, clave):
    """(frase, comando) para guardar la última tarea del piloto como receta ("guardá eso como X"), repetirla ("hacé X" o "Lexa, X")
    o borrarla ("olvidá la receta X"). Los nombres van tal cual se dijeron. sin_clave: la frase normalizada sin "Lexa"."""
    crudo = unicodedata.normalize("NFC", texto_raw or "").strip()
    plano = _sin_tildes(crudo).lower()
    for rx, accion in ((_RE_RECETA_GUARDAR, "guardar"), (_RE_RECETA_OLVIDAR, "olvidar")):
        m = rx.match(plano)
        if m and not (m.group("lexa") and normalizar(m.group("lexa")) not in LEXA):
            nombre = crudo[m.start("n"):m.end("n")].strip(" .,!?¡¿")
            if nombre:
                return crudo, f"setsid -f voz-receta {accion} b64:{codificar(nombre)}"
    import voz_recetas
    if not voz_recetas.nombres():
        return None
    m = _RE_RECETA_HACER.match(sin_clave or "")
    if not m:
        return None
    receta = voz_recetas.buscar(m.group("n"))
    # El nombre solo, sin verbo, exige decir "Lexa": si no, una conversación de fondo podría disparar una tarea.
    if not receta or not (m.group("v") or m.group("r") or clave):
        return None
    return crudo, f"setsid -f voz-receta hacer b64:{codificar(receta['nombre'])}"


def pedido_aprender(sin_clave, clave=None):
    """(frase, comando) para "aprendé mi voz" (huella, sin terminal) y "aprendé / aprendé de tus errores" (diccionario)."""
    t = (sin_clave or "").strip()
    if _RE_APRENDER_VOZ.match(t):
        return t, "setsid -f voz-huella aprender --voz"
    if clave and _RE_APRENDER_TODO.match(t):   # "aprendé" a secas: solo si dijo "Lexa"
        return t, "setsid -f voz-aprender todo --voz"
    return None


def pedido_web(texto_raw, explicito=False):
    """(frase, comando) si pide hacer algo en una página y el piloto por voz está prendido. explicito: solo si lo nombra
    ("piloto, ..." o "en la web, ..."), que le gana a cualquier otra orden; "entrá a X y..." va después. Guarda la frase tal cual
    (tildes, nombres, direcciones): se busca sobre una copia sin tildes del mismo largo."""
    if not os.path.exists(os.path.join(os.environ.get("VOZ_PILOTO_DIR") or os.path.expanduser("~/.local/share/lexa-piloto"), "prendido")):
        return None
    crudo = unicodedata.normalize("NFC", texto_raw or "").strip()
    m = _RE_WEB.match("".join(unicodedata.normalize("NFD", c)[0] for c in crudo))
    if not m or (m.group("lexa") and normalizar(m.group("lexa")) not in LEXA):
        return None
    i = next(g for g in ("a", "b", "c") if m.group(g))
    if explicito and i == "b":
        return None
    pedido, cual = crudo[m.start(i):m.end(i)].strip(" .,"), m.group("w1") or m.group("w2") or ""
    fin = _RE_EN_CHROME.search("".join(unicodedata.normalize("NFD", c)[0] for c in pedido))
    if fin and not cual:  # "entrá a Gmail y fijate si contestaron, en el Chrome de trabajo"
        pedido, cual = pedido[:fin.start()].strip(" .,"), fin.group("w1") or fin.group("w2") or ""
    en = {"trabajo": " --trabajo", "work": " --trabajo", "personal": " --personal"}.get(cual.lower(), "")
    return (pedido, f"setsid -f voz-piloto web{en} b64:" + codificar(pedido)) if len(pedido.split()) >= 2 else None


# --- Ventanas (voz-ventana): "andá a Discord", "mové esta ventana al workspace 3", "escribí hola en Kate". 0 tokens ---
# Solo toma frases que dicen "ventana" o que nombran una app ABIERTA; el resto sigue como siempre ("andá a Discord" con
# Discord cerrado lo abre). Se busca sobre una copia sin tildes del mismo largo, para escribir el texto tal cual se dijo.
_V_ESTA = r"(?:(?:(?:la|esta|this|the)\s+)?(?:ventana|window)(?:\s+(?:actual|activa))?|esto|eso|this|that)"
# Para mover, mucha gente dice "esta pestaña" o "esta terminal" por la ventana. Cerrar una pestaña sigue siendo otra cosa.
_V_ESTA_MOVER = (r"(?:" + _V_ESTA + r"|(?:(?:la|esta|this|the)\s+)?(?:pestana|tab)(?:\s+(?:actual|activa))?|"
                 r"(?:esta|este|this)\s+(?:terminal|consola|console|app|aplicacion|programa|navegador|browser|pantalla|screen))")
_V_DE = r"(?:(?:la|the)\s+)?(?:ventana|window)\s+(?:de\s+la|de\s+el|del|de|of|with)\s+(?P<q>.+?)"
# "workspace" mal oído: "work space", "worspace", "workplace", "walkspace", "wars piece". "al 3" solo también vale, pero con un número de verdad.
_V_WS = (r"\s+(?:(?:al|a|en|to|on|into|in|hasta)\s+)?(?:(?:el|la|the)\s+)?(?:(?:wor|wal)\w*(?:\s+(?:space|spa\w*|place|peis))?|wars?\s+pie\w*|escritorio|desktop|espacio(?:\s+de\s+trabajo)?|"
         r"area\s+de\s+trabajo)\s+(?:numero\s+|number\s+|nro\W+)?(?P<n>\w+)")
_V_AL_N = r"\s+(?:al|to)\s+(?:(?:numero|number)\s+)?(?P<n>\d+|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|one|two|three|four|five|six|seven|eight|nine|ten)"
_V_LADO = r"\s+(?:a|hacia|para|to)\s+(?:(?:la|the)\s+)?(?P<lado>izquierda|derecha|arriba|abajo|left|right|up|down)"
# Una terminal o ventana con su descripción: "la terminal de Claude", "la Kitty", "la terminal en la que estaba trabajando".
_V_DESC = (r"(?P<t>(?:(?:la|el|esta|esa|mi|the|my|this)\s+)?(?:(?:otra|ultima|other|last|claude|codex)\s+)?(?:(?:ventana|window)\s+(?:de\s+)?(?:(?:la|el)\s+)?)?"
           r"(?:terminal|consola|console|kitty|alacritty|ventana|window)(?:\s+.+?)??)")
_V_MOVER = (r"(?:mov(?:e|er|as|eme|iera)|arrastr(?:a|ar|es|ame)|traslad(?:a|ar|es|ame)|tir(?:a|ar|es|ame)|mud(?:a|ar|es|ame)|muev(?:e|a|as|eme)|pas(?:a|ar|es|e|ame)|mand(?:a|ar|es|e|ame)|llev(?:a|ar|es|e|ame)|pon(?:e|er|eme|me|ga|gas)?|"
            r"cambi(?:a|ar|es|e|ame)|dej(?:a|ar|es|ame)|sac(?:a|ar|ame)|saques|corre|correr|send|put|shift)\s+(?:a\s+)?")
_V_IR = (r"(?:(?:anda|andate|ve|vete|vaya|vayas|vamos|pas(?:a|ar|ame|ate|es)|volv(?:e|er|amos)|vuelv(?:e|a|as)|cambi(?:a|ar|ame|ate|es)|"
         r"llev(?:a|ar|ame|es)|ir|go|go\s+back|switch|take\s+me)"
         r"\s+(?:a|al|para|to)|enfo(?:ca|came|car|ques)|focus(?:\s+on)?|mostrame|muestrame|show(?:\s+me)?)\s+")
_LADOS = {"left": "izquierda", "right": "derecha", "up": "arriba", "down": "abajo"}
_RE_V_CUAL = [re.compile(x + "$", re.I | re.S) for x in (_V_ESTA, _V_DE)]
_RE_V_MOVER = [re.compile(_V_MOVER + q + fin + "$", re.I | re.S)
               for fin in (_V_WS, _V_AL_N, _V_LADO) for q in (_V_DE, _V_ESTA_MOVER, r"(?:(?:el|la|the)\s+)?(?P<app>.+?)")]
_RE_V_MOVER += [re.compile(r"(?:move|mueve|manda|pasa|lleva|pone|pon|mover|pasar|mandar|llevar|poner)(?:me)?(?:la|lo)" + fin + "$", re.I | re.S)
                  for fin in (_V_WS, _V_AL_N, _V_LADO)]  # "... y mandala al 2"
# El dictado a veces se come el verbo: "Esta ventana en workspace 3".
_RE_V_MOVER.append(re.compile(_V_ESTA_MOVER + _V_WS + "$", re.I | re.S))
_V_ACA = (r"(?:(?:para\s+)?(?:aca|aqui|here)(?:\s+(?:(?:en|a|al)\s+)?(?:(?:el|este|mi|this)\s+)?(?:workspace|escritorio|desktop))?|"
          r"(?:(?:a|en|al|to)\s+)?(?:este|this)\s+(?:workspace|escritorio|desktop)|conmigo)")
_V_WS_0 = _V_WS[len(r"\s+"):]      # el workspace adelante de todo
# Con descripción: verbo + cuál + workspace, el workspace adelante, o sin verbo.
_RE_V_DESC = [re.compile(x + "$", re.I | re.S) for x in (
    _V_MOVER + _V_DESC + _V_WS, _V_MOVER + _V_DESC + _V_AL_N, _V_DESC + _V_WS,
    _V_MOVER + _V_WS_0 + r"\s*,?\s+(?:a\s+)?" + _V_DESC, _V_WS_0 + r"\s*,?\s+" + _V_MOVER + _V_DESC)]
_RE_V_DESC_ACA = [re.compile(x + "$", re.I | re.S) for x in (
    _V_MOVER + _V_ACA + r"\s*,?\s+(?:a\s+)?" + _V_DESC, _V_MOVER + _V_DESC + r"\s+" + _V_ACA,
    r"(?:trae|traeme|traer|traigas|traiga|bring(?:\s+me)?)\s+(?:" + _V_ACA + r"\s+)?(?:a\s+)?" + _V_DESC + r"(?:\s+" + _V_ACA + ")?",
    r"(?:(?:pero|y)\s+)?(?:me\s+)?(?:falta|falto|faltaba|olvidaste)\s+(?:(?:traer|mover|pasar|mandar)(?:me)?\s+)?" + _V_DESC)]
_RE_V_DESC_IR = re.compile(_V_IR + _V_DESC + "$", re.I | re.S)
# "me mandaste al workspace 2, pero me falta la terminal": la ventana va a ese workspace.
_RE_V_FALTA = re.compile(r"(?:ya\s+)?(?:me\s+)?(?:mandaste|llevaste|pasaste|moviste)" + _V_WS + r"\s*[,.;]?\s+(?:pero\s+)?(?:(?:no\s+(?:me\s+)?"
                         r"(?:mandaste|llevaste|pasaste|moviste|trajiste)|(?:me\s+)?(?:falta|falto|faltaba))\s+)(?:lo\s+de\s+)?(?P<t>.+?)$", re.I | re.S)
# La terminal en la que se trabaja: la persona va con ella.
_RE_V_SIGO = re.compile(r"\b(?:claude|codex|trabajando|usando|escribiendo|working|using)\b", re.I)
_RE_V_IR = [re.compile(_V_IR + q + "$", re.I | re.S) for q in (_V_DE, r"(?:(?:el|la|the)\s+)?(?P<app>.+?)")]
_V_YO = r"(?:\s+(?:a\s+mi|tambien|yo))*"      # "mandame a mí también al workspace 3": va la persona, no una ventana
_RE_V_IR_WS = re.compile(r"(?:mandame|mandarme|llevarme|entr(?:a|ame|ar|emos)|meteme|movete|muevete|mandes|lleves|mueveme|moveme|movame|poneme|ponme|send\s+me|anda|andate|ve|vete|vayas?|vamos|pas(?:a|ar|ame|ate|es)|cambi(?:a|ar|ame|ate|es)|llev(?:a|ar|ame|es)|ir|volv(?:e|er)|"
                         r"mostrame|go|go\s+back|switch|take\s+me)(?:\s+de\s+(?:workspace|escritorio))?" + _V_YO + _V_WS + "$", re.I | re.S)
# "mandá Chrome al 2 pero dejame acá": la ventana se va y la persona se queda (por defecto, voz-ventana mover la lleva).
_RE_V_QUIETO = re.compile(r"[\s,]+(?:(?:pero|y|e|and|but)\s+)?(?:(?:a\s+mi|yo)\s+)?(?:dejame(?:\s+(?:aca|aqui|aca\s+donde\s+estoy|donde\s+estoy))?|"
                          r"sin\s+(?:moverme|llevarme|que\s+me\s+(?:muevas|lleves))|(?:yo\s+)?me\s+quedo(?:\s+(?:aca|aqui|donde\s+estoy))?|"
                          r"no\s+me\s+(?:lleves|muevas|mandes)(?:\s+(?:a\s+mi|con\s+ella))?|quedate\s+aca|"
                          r"(?:but\s+)?(?:keep|leave)\s+me\s+here|don'?t\s+(?:take|move)\s+me)$", re.I)
# "mové Chrome y Discord al 2": dos apps nombradas, al mismo lugar.
_RE_V_MOVER_DOS = [re.compile(_V_MOVER + r"(?:(?:el|la|the)\s+)?(?P<a>[^,]+?)\s*(?:,|\by\b|\be\b|\band\b)\s*(?:(?:el|la|the)\s+)?(?P<b>[^,]+?)"
                              + fin + "$", re.I | re.S) for fin in (_V_WS, _V_AL_N)]
# "llevame al 2" sin decir workspace: solo con verbos que llevan a la persona ("pasá al 2" puede ser una canción).
_RE_V_IR_AL_N = re.compile(r"(?:llevame|mandame|llevarme|mandarme|movete|muevete|metete|meteme|entrame|anda|andate|volve|vamos|take\s+me|go)" + _V_YO + _V_AL_N + "$", re.I | re.S)
# "mové esta terminal al 3 y llevame a mí también": la ventana y la persona.
_RE_V_CONMIGO = re.compile(r"[\s,]+(?:(?:(?:y|e|and)\s+)?(?:tambien\s+)?(?:que\s+)?(?:(?:me\s+)?(?:mandame|mandarme|llevarme|llevame|pasame|moveme|mueveme|lleves|mandes|anda|andate|vamos|take\s+me)|a\s+mi)"
                           r"(?:\s+(?:a\s+mi|tambien|ahi|alla|con\s+(?:ella|eso)|there|too))*(?:\s+(?:al|a|en|to)\s+(?:(?:el|ese|mismo|la|the)\s+)*(?:workspace|escritorio|desktop)(?:\s+(?:numero\s+)?(?P<n2>\w+))?)?|conmigo)$", re.I)
_RE_V_TRAER = re.compile(r"(?:trae|traeme|traer|traigas|traiga|mandame|pasame|bring(?:\s+me)?)\s+(?:a\s+)?(?:" + _V_DE + r"|(?:(?:el|la|the)\s+)?(?P<app>.+?))"
                         r"(?:\s+(?:para\s+)?(?:aca|aqui|here|(?:a|to)\s+(?:este|this)\s+(?:workspace|escritorio|desktop)))?$", re.I | re.S)
_V_CUAL = r"(?:" + _V_DE + "|" + _V_ESTA + ")"
_V_APP = r"(?:(?:el|la|the)\s+)?(?P<app>.+?)"
_RE_V_TAMANO = [(accion, re.compile(x + "$", re.I | re.S)) for accion, x in (
    ("normal", r"(?:saca|sacar|sali|salir|quita|exit|leave)\s+(?:(?:de|la|el|the)\s+)*(?:pantalla\s+completa|full\s*screen)"),
    ("normal", r"(?:restaura|restaurar|restore|unmaximize)\s+" + _V_CUAL),
    ("normal", r"(?:desmaximiza|desmaximizar)(?:\s+" + _V_CUAL + ")?"),
    ("completa", r"(?:(?:pone|poner|deja|put|make)\s+)?(?:" + _V_CUAL + r"\s+)?(?:(?:en|a|in|to)\s+)?(?:pantalla\s+completa|full\s*screen)"),
    ("maximizar", r"(?:maximiza|maximizar|maximices|maximice|maximizame|maximize|agranda|agrandar|agrandes|agrandame)\s+" + _V_CUAL),
    ("flotar", r"(?:hace|hacer|pone|poner|deja|make)\s+(?:que\s+flote\s+)?" + _V_CUAL + r"(?:\s+(?:flotante|flotando|float|floating))"),
    ("fijar", r"(?:saca|sacar)\s+(?:lo\s+)?flotante(?:\s+a?\s*" + _V_CUAL + ")?"),
    ("completa", r"(?:pone|poner|deja|put|make)\s+" + _V_APP + r"\s+(?:en|a|in|to)\s+(?:pantalla\s+completa|full\s*screen)"),
    ("maximizar", r"(?:maximiza|maximizar|maximices|maximize)\s+" + _V_APP),
    ("cerrar", r"(?:cerra|cierra|cerrar|cerrame|cierres|cierre|cierrame|close)\s+" + _V_CUAL),
    ("cerrar", r"(?:cerra|cierra|cerrar|cerrame|cierres|cierre|cierrame|close)\s+" + _V_APP))]
_RE_V_ESCRIBIR = re.compile(r"(?:escribi|escribe|escribir|tipea|type|write)\W+(?P<t>.+)$", re.I | re.S)
_RE_V_ESCRIBIR_EN = re.compile(r"(?:escribi|escribe|escribir|tipea|type|write)\W+(?P<t>.+)\s+(?:en|in|on)\s+(?:" + _V_DE + r"|(?:(?:el|la|the)\s+)?(?P<app>.+?))$", re.I | re.S)
_RE_V_ENTER = re.compile(r"\W+(?:y|and)\s+(?:apreta|apretar|toca|dale|press|hit)\s+(?:(?:a|el|the)\s+)*enter$", re.I)
_RE_V_ESCRIBIR_EN2 = re.compile(r"(?:escribi|escribe|escribir|tipea|type|write)\s+(?:en|in|on)\s+(?:(?:el|la|the)\s+)?(?P<app>\w+)\W+(?P<t>.+)$", re.I | re.S)
# "escribí un poema sobre..." pide redactar, no copiar: eso sigue yendo a la IA.
_RE_V_REDACTAR = re.compile(r"(?:un|una|a|an)\s+(?:\w+\s+)?(?:poema|resumen|carta|texto|parrafo|ensayo|cuento|mail|correo|email|mensaje|respuesta|"
                            r"documento|nota|lista|poem|summary|letter|paragraph|essay|story|message|reply|document|note|list)\b", re.I)
_RE_V_CORTE = re.compile(r"\s*(?:[,;]|\.(?=\s))\s*(?:(?:y|and)\s+)?(?:(?:despues|luego|then)\s+)?|\s+(?:y|e|and|then|despues|luego)\s+(?:(?:despues|luego|then)\s+)?", re.I)


# Lo que la gente dice antes de pedir algo: "¿puedes…?", "quiero que…", "ehm…", "no, te dije que…".
# "no" va solo con coma: "no muevas la ventana" es lo contrario de una orden.
_RE_V_ANTES = re.compile(
    r"(?:(?:(?:no|si)\s*[,.]\s*)+|(?:pero\s+)?(?:(?:eso|esto)\s+)?no\s+(?:es|era|hablo\s+de)\s+(?:un|el|ningun)\s+(?:evento|calendario)"
    r"(?:\s*,?\s*(?:es|era)\s+una\s+(?:orden|ventana|terminal))?(?:\W+|$)|(?:por\s+favor|please|dale|che|ahora|hola|ok|okay|bueno|listo|este|a\s+ver|e+h*m*|m+h*m*|h+m+|lexa|alexa|vos|"
    r"podes|podrias|puedes|podras|puede|podria|me|nos|quiero|queria|quisiera|necesito|te\s+(?:dije|pedi|digo|pido)|tenes|tienes|que|"
    r"can\s+you|could\s+you|would\s+you|i\s+want\s+(?:you\s+)?to|i\s+need\s+(?:you\s+)?to)(?:\W+|$))", re.I)
_RE_V_DESPUES = re.compile(r"(?:\W+(?:por\s+favor|please|gracias|thanks|lexa|alexa|ok|okay|dale|ahora|now|si|no|che))+\W*$", re.I)

# "mandame al workspace 3, ahí está la terminal": la explicación no es otra orden.
_RE_V_MOTIVO = re.compile(r"\s*[,.;]\s*(?:que\s+|porque\s+)?(?:ahi|alla)\s+(?:esta|estan|tengo|deje|quedo|hay)\b[^,.;]*(?:[,.;]\W*(?:no|si)\W*)?$", re.I)


_PALABRAS_DE_APP = set("app gtk desktop web the de la el org com client cliente google".split())    # solas no nombran ninguna
_RE_V_WS_REL = re.compile(r"(?:(?:anda|andate|ve|vete|vamos|pasa|pasame|cambia|llevame|ir|volve|vuelve|mandame|go|switch|take\s+me)\s+(?:(?:a|al|to)\s+)?)?(?:(?:el|the)\s+)?"
                          r"(?:(?:workspace|escritorio|desktop)\s+(?P<a>siguiente|proximo|que\s+sigue|next|anterior|previo|de\s+antes|previous)|"
                          r"(?P<b>siguiente|proximo|next|anterior|previous)\s+(?:workspace|escritorio|desktop))$")


class _Ventanas:
    """Las ventanas abiertas, leídas una sola vez y solo si la frase parece de ventanas."""
    def __init__(self):
        self.v = self.apps = None

    def abierta(self, q):
        """True si hay una ventana de la app que se llama exactamente así."""
        import voz_apps
        import voz_ventanas
        if self.v is None:
            self.v, self.apps = voz_ventanas.clientes(), voz_apps.indice()
        try:
            if voz_ventanas.elegir(q, self.v, self.apps, por_titulo=False):
                return True
        except voz_ventanas.Dudoso:
            return True
        # "Chrome" por "Google Chrome", "Proton" por "Proton VPN": parte del nombre de una app abierta (no del título).
        pide = set(voz_apps.norm(q).split())
        for c in self.v:
            a = voz_ventanas._app(c, self.apps)
            propias = set(voz_apps.norm(" ".join(a["nombres"]) + " " + re.sub(r"[-_.]", " ", str(c.get("class") or ""))).split())
            if pide and pide <= propias and not pide <= _PALABRAS_DE_APP:
                return True
        return False


def _cual(m, crudo, vs):
    """Argumento Q de voz-ventana: la ventana nombrada, "-" para la actual, None si nombra algo que no está abierto."""
    g = m.groupdict()
    for k in ("q", "app"):
        if g.get(k):
            q = crudo[m.start(k):m.end(k)].strip(" .,")
            return "b64:" + codificar(q) if k == "q" or vs.abierta(q) else None
    return "-"


def _app_instalada(q):
    try:
        import voz_apps
        return voz_apps.buscar(q) is not None
    except Exception:
        return False


def _ws_dicho(n):
    n = int(n) if n and n.isdigit() else NUMEROS.get(n or "")
    return n if n and 1 <= n <= 10 else None


def _orden_descrita(crudo, plano):
    """"la terminal de Claude al 2", "poneme acá la terminal donde estaba trabajando": voz-ventana elige cuál es. None si la
    frase no describe una ventana ("mové esta terminal" es la actual y sigue por el camino de siempre)."""
    import voz_ventanas

    def cual(m):
        q, p = (x[m.start("t"):m.end("t")].strip(" .,;") for x in (crudo, plano))
        if _RE_V_CORTE.search(p) or re.fullmatch(_V_ESTA_MOVER, p) or re.search(r"\b(?:workspace|escritorio)\b", p) \
                or not (voz_ventanas.nombra_terminal(p) or voz_ventanas._TRABAJANDO.search(p)):
            return None
        return "b64:" + codificar(re.sub(r"^(?:la|el|the)\s+", "", q, flags=re.I)), bool(_RE_V_SIGO.search(p))
    for rx in [_RE_V_FALTA] + _RE_V_DESC:
        m = rx.match(plano)
        n = m and _ws_dicho(m.group("n"))
        q = n and cual(m)
        if q:
            ir = f" && hyprctl dispatch 'hl.dsp.focus({{ workspace = {n} }})'" if q[1] or rx is _RE_V_FALTA else ""
            return f"voz-ventana mover {q[0]} {n}{ir}"
    for rx in _RE_V_DESC_ACA:
        m = rx.match(plano)
        q = m and cual(m)
        if q:
            return f"voz-ventana traer {q[0]}"
    m = _RE_V_DESC_IR.match(plano)
    q = m and cual(m)
    return f"voz-ventana enfocar {q[0]}" if q else None


# Como los atajos de Hyprland: Super+flechas, Alt+Tab, Super+Ctrl+abajo (workspace vacío), Super+J (togglesplit).
# El verbo va con "a": "pasá a la ventana de la derecha" es ir; "pasá la ventana a la derecha" es moverla (_RE_V_MOVER).
_V_VERBO_IR = r"(?:(?:anda|andate|ve|vete|vamos|pasa|pasate|pasame|cambia|cambiate|llevame|ir|volve|vuelve|go|switch)\s+(?:a|al|to)\s+)?"
_RE_V_FOCO_LADO = re.compile(_V_VERBO_IR + r"(?:(?:la|the)\s+)?(?:(?:ventana|window)\s+(?:de|on)\s+(?:(?:la|the)\s+)?|de\s+(?:la\s+)?)"
                             r"(?P<lado>izquierda|derecha|arriba|abajo|left|right)$")
_RE_V_FOCO_LADO_EN = re.compile(r"(?:focus|go\s+to)\s+(?:the\s+)?(?:(?P<lado>left|right|up|down)\s+window|window\s+(?:on\s+the\s+)?(?P<lado2>left|right))$")
_FOCO_LADO = {"izquierda": "left", "derecha": "right", "arriba": "up", "abajo": "down"}
_RE_V_SIGUIENTE = re.compile(_V_VERBO_IR + r"(?:(?:la|the)\s+)?(?:(?:ventana|window)\s+(?:siguiente|que\s+sigue)|(?:siguiente|proxima|next)\s+(?:ventana|window))$"
                             r"|cambia\s+de\s+ventana|alt\s*tab$")
_RE_V_ANTERIOR = re.compile(_V_VERBO_IR + r"(?:(?:la|the)\s+)?(?:(?:ventana|window)\s+(?:anterior|de\s+antes|que\s+(?:estaba|tenia|usaba))|"
                            r"(?:otra|previous|last|other)\s+(?:ventana|window))$")
_RE_V_WS_VACIO = re.compile(_V_VERBO_IR + r"(?:(?:un|una|el|la|an?|the)\s+)?(?:workspace|escritorio|desktop)\s+(?:vacio|libre|nuevo|empty|free|new)$"
                            r"|" + _V_VERBO_IR + r"(?:(?:un|el|an?)\s+)?(?:otro\s+(?:workspace|escritorio)|(?:workspace|escritorio)\s+(?:distinto|diferente)|another\s+(?:workspace|desktop))$"
                            r"|(?:an?\s+)?(?:empty|new)\s+(?:workspace|desktop)$")
_RE_V_DIVISION = re.compile(r"(?:cambia|cambiar|gira|girar|rota|rotar|invertir|inverti|alterna|alternar|da\s+vuelta|toggle)\s+(?:la\s+|el\s+|the\s+)?"
                            r"(?:division|split|orientacion|layout)(?:\s+de\s+(?:las\s+)?ventanas)?$"
                            r"|(?:pone|poner|acomoda|acomodar)\s+las\s+ventanas\s+(?:una\s+)?(?:arriba\s+de\s+la\s+otra|al\s+lado\s+de\s+la\s+otra|en\s+vertical|en\s+horizontal)$")
# "cerrá la pestaña del LibreWolf", "recargá la página de YouTube": primero esa ventana, después la tecla.
_RE_V_EN_APP = re.compile(r"\s+(?:de|del|en|in|on|of)\s+(?:(?:la|el|the)\s+)?(?:(?:ventana|window)\s+(?:de\s+(?:la\s+|el\s+)?)?)?")
_TECLAS_EN_APP = {"cerrar-pestana", "reabrir-pestana", "pestana-siguiente", "pestana-anterior", "nueva-pestana", "recargar",
                  "atras", "adelante"}
# "cerrá las dos bibliotecas", "cerrá todas las ventanas de Dolphin", "cerrá los dos LibreWolf".
_RE_CERRAR_TODAS = re.compile(r"(?:cerra|cierra|cerrar|cerrame|cierre|cierres|close)\s+(?:todas\s+)?(?:las|los|all(?:\s+the)?)\s+"
                              r"(?:dos|tres|cuatro|\d+|two|three)?\s*(?:ventanas\s+(?:de\s+|del\s+)?(?:la\s+|el\s+|las\s+|los\s+)?|windows\s+(?:of\s+)?)?"
                              r"(?P<app>\w+(?:\s+\w+)?)$")
_RE_CERRAR_APP = re.compile(r"(?:cerra|cierra|cerrar|cerrame|cierres|cierre|cierrame|close)\s+(?:(?:el|la|the)\s+)?"
                            r"(?!(?:las?|los|el|the)\s|(?:notificacion|panel|lanzador|menu|centro|portapapeles|selector|ajustes|pestan|tab|"
                            r"todo|todas|eso|esto|esa|esta|sesion|all|everything)\w*(?:\s|$))(?P<app>\w+(?:\s+\w+){0,2})$")


def _tecla_en_app(crudo, plano):
    """"voz-ventana enfocar Q && voz-manos tecla X" para "cerrá la pestaña del LibreWolf"; None si no es eso."""
    import voz_instantaneas
    for m in _RE_V_EN_APP.finditer(plano):
        tecla = voz_instantaneas.tecla(plano[:m.start()])
        q = crudo[m.end():].strip(" .,")
        if tecla and tecla.split()[-1] in _TECLAS_EN_APP and q and len(q.split()) <= 4 and not _RE_V_CORTE.search(plano[m.end():]):
            return f"voz-ventana enfocar b64:{codificar(q)} && {tecla}"
    return None


def _orden_ventana(crudo, plano, vs):
    """Una orden de ventana (comando) o None."""
    import voz_instantaneas
    tecla = voz_instantaneas.tecla(plano)
    if tecla:
        return tecla
    tecla = _tecla_en_app(crudo, plano)
    if tecla:
        return tecla
    m = _RE_V_FOCO_LADO.match(plano) or _RE_V_FOCO_LADO_EN.match(plano)
    if m:
        lado = m.group("lado") or m.groupdict().get("lado2")
        return f"hyprctl dispatch 'hl.dsp.focus({{ direction = \"{_FOCO_LADO.get(lado, lado)}\" }})'"
    if _RE_V_SIGUIENTE.match(plano):
        return "hyprctl dispatch 'hl.dsp.window.cycle_next()'"
    if _RE_V_ANTERIOR.match(plano):
        return "voz-ventana anterior"
    if _RE_V_WS_VACIO.match(plano):
        return "hyprctl dispatch 'hl.dsp.focus({ workspace = \"emptym\" })'"
    if _RE_V_DIVISION.match(plano):
        return "hyprctl dispatch 'hl.dsp.layout(\"togglesplit\")'"
    m = _RE_V_IR_WS.match(plano) or _RE_V_IR_AL_N.match(plano)
    n = m and (int(m.group("n")) if m.group("n").isdigit() else NUMEROS.get(m.group("n")))
    if n and 1 <= n <= 10:
        return f"hyprctl dispatch 'hl.dsp.focus({{ workspace = {n} }})'"
    m = _RE_V_WS_REL.match(plano)
    if m:       # "andá al workspace siguiente": el de al lado, contado desde donde estás ahora
        import voz_ventanas
        aca = (voz_ventanas.hypr("activeworkspace") or {}).get("id")
        if isinstance(aca, int):
            n = aca + (1 if re.match(r"sig|prox|que|next", m.group("a") or m.group("b")) else -1)
            if 1 <= n <= 10:
                return f"hyprctl dispatch 'hl.dsp.focus({{ workspace = {n} }})'"
        return None
    quieto = _RE_V_QUIETO.search(plano)
    if quieto:
        mover = _orden_ventana(crudo[:quieto.start()].rstrip(" .,;"), plano[:quieto.start()].rstrip(" .,;"), vs)
        return mover + " quieto" if mover and re.fullmatch(r"voz-ventana mover \S+ \d+", mover) else None
    yo = _RE_V_CONMIGO.search(plano)
    if yo:
        mover = _orden_ventana(crudo[:yo.start()].rstrip(" .,;"), plano[:yo.start()].rstrip(" .,;"), vs)
        destino = mover and re.match(r"voz-ventana mover \S+ (\d+)", mover)
        otro = yo.group("n2") and _ws_dicho(yo.group("n2"))
        if destino and otro and otro != int(destino.group(1)):
            return None         # la ventana a un lado y la persona a otro: son dos órdenes
        if destino and " && " in mover:
            return mover        # ya va con ella
        return f"{mover} && hyprctl dispatch 'hl.dsp.focus({{ workspace = {destino.group(1)} }})'" if destino else None
    descrita = _orden_descrita(crudo, plano)
    if descrita:
        return descrita
    m = _RE_V_MOVER_DOS[0].match(plano) or _RE_V_MOVER_DOS[1].match(plano)
    if m:
        n = _ws_dicho(m.group("n"))
        qs = [crudo[m.start(k):m.end(k)].strip(" .,") for k in ("a", "b")]
        if n and all(vs.abierta(q) for q in qs):
            return f"voz-ventana mover b64:{codificar(qs[0])} {n} quieto && voz-ventana mover b64:{codificar(qs[1])} {n}"
    for rx in _RE_V_MOVER:
        m = rx.match(plano)
        if not m:
            continue
        g = m.groupdict()
        n = g.get("n") and (int(g["n"]) if g["n"].isdigit() else NUMEROS.get(g["n"]))
        if g.get("n") and not (n and 1 <= n <= 10):
            return None
        q = _cual(m, crudo, vs)
        if q:
            return f"voz-ventana mover {q} {n}" if n else f"voz-ventana lado {q} {_LADOS.get(g['lado'], g['lado'])}"
        if (rx is _RE_V_MOVER[2] or rx is _RE_V_MOVER[5] and _app_instalada(g["app"])) and n and re.match(r"(?:mov|muev|pas|mand|llev|arrastr|send|shift)", plano) \
                and not _RE_V_CORTE.search(g["app"]) and len(g["app"].split()) <= 4:
            return f"voz-ventana mover b64:{codificar(crudo[m.start('app'):m.end('app')].strip(' .,'))} {n}"   # dirá que no la ve
    for accion, rx in _RE_V_TAMANO:
        m = rx.match(plano)
        q = m and _cual(m, crudo, vs)
        if q:
            return f"voz-ventana {accion} {q}"
    # "cerrá Discord" con Discord cerrado no es "abrí Discord" (antes lo abría el parecido de frases): dice que no la ve.
    m = _RE_CERRAR_TODAS.match(plano)
    if m:
        return f"voz-ventana cerrar-todas b64:{codificar(m.group('app').strip(' .,'))}"
    m = _RE_CERRAR_APP.match(plano)
    if m:
        return f"voz-ventana cerrar b64:{codificar(crudo[m.start('app'):m.end('app')].strip(' .,'))}"
    for accion, rx in [("traer", _RE_V_TRAER)] + [("enfocar", r) for r in _RE_V_IR]:
        m = rx.match(plano)
        q = m and _cual(m, crudo, vs)
        if q and q != "-":
            return f"voz-ventana {accion} {q}"
    return None


def _orden_escribir(crudo, plano):
    """voz-manos para "escribí TEXTO [y apretá enter]", con el texto tal cual; None si pide redactar algo."""
    m = _RE_V_ESCRIBIR.match(plano)
    if not m or _RE_V_REDACTAR.match(m.group("t")):
        return None
    fin = _RE_V_ENTER.search(plano)
    texto = crudo[m.start("t"):fin.start() if fin else len(crudo)].strip()
    return f"voz-manos escribir {codificar(texto)}" + (" && voz-manos tecla enter" if fin else "") if texto else None


def pedido_ventana(texto_raw, comandos_path):
    """[(frase, comando)] si la frase maneja ventanas, sola o seguida de otra orden; si no, None. Lo que sigue va con &&:
    si la ventana no aparece, no se escribe ni se toca nada en otra."""
    crudo = unicodedata.normalize("NFC", texto_raw or "").strip(" .!?¡¿\n")
    quitar = lambda s: "".join(unicodedata.normalize("NFD", c)[0] for c in s).lower()
    if len(quitar(crudo)) != len(crudo):
        return None
    m = re.match(r"(?:(\w+)\W+)?", crudo)
    if m.group(1) and normalizar(m.group(1)) in LEXA:
        crudo = crudo[m.end():]
    while (m := _RE_V_ANTES.match(quitar(crudo))):
        crudo = crudo[m.end():].lstrip(" ¿¡")
    fin = _RE_V_DESPUES.search(quitar(crudo))
    if fin and not _RE_V_ESCRIBIR.search(quitar(crudo)):  # en "escribí dale gracias" eso es el texto
        crudo = crudo[:fin.start()]
    motivo = _RE_V_MOTIVO.search(quitar(crudo))
    if motivo and not _RE_V_ESCRIBIR.search(quitar(crudo)):
        res = pedido_ventana(crudo[:motivo.start()], comandos_path)
        if res:     # la frase vuelve entera: así se sabe que se entendió todo
            return res[:-1] + [(crudo.strip(" .,!?¡¿") if len(res) == 1 else res[-1][0], res[-1][1])]
    crudo = crudo.strip(" .,!?¡¿")
    vs = _Ventanas()

    def partir(crudo):
        plano = quitar(crudo)
        uno = _orden_ventana(crudo, plano, vs)
        if uno:
            # "la ventana de YouTube y mandala al 2" son dos órdenes, aunque entera también se entienda como un nombre largo
            if _RE_V_CONMIGO.search(plano):      # "... y llevame a mí también" ya está adentro
                return [(crudo, uno)]
            return (_RE_V_CORTE.search(plano) and cortar(crudo, plano)) or [(crudo, uno)]
        for rx in (_RE_V_ESCRIBIR_EN, _RE_V_ESCRIBIR_EN2):
            m = rx.match(plano)
            if not m or _RE_V_REDACTAR.match(m.group("t")):
                continue
            q = _cual(m, crudo, vs)
            if q:
                texto = crudo[m.start("t"):m.end("t")].strip()
                return [(crudo, f"voz-ventana enfocar {q} && voz-manos escribir {codificar(texto)}")]
        return cortar(crudo, plano)

    def cortar(crudo, plano):
        for corte in _RE_V_CORTE.finditer(plano):
            izq, der = crudo[:corte.start()], crudo[corte.end():]
            escribir = _orden_escribir(der, quitar(der))
            cmd = _orden_ventana(izq, quitar(izq), vs)
            if not cmd:
                abrir = _abrir_una(quitar(izq)) if escribir else None
                if abrir:  # planificar hace que voz-manos espere la ventana nueva
                    return [abrir, (der, escribir)]
                segunda = _orden_ventana(der, quitar(der), vs)  # "poné pausa y andá a Discord"
                if segunda:
                    st, res, tx = interpretar(izq, comandos_path)
                    if st == "MATCH" and cobertura(tx, res) > 0.5:
                        return res + [(der, segunda)]
                continue
            if escribir:
                return [(crudo, f"{cmd} && {escribir}")]
            resto = partir(der)
            if resto:
                return [(izq, cmd)] + resto
            st, res, tx = interpretar(der, comandos_path)
            if st == "MATCH" and cobertura(tx, res) > 0.5:
                if res[0][1].startswith(("voz-manos ", "setsid -f voz-ojos ")):
                    return [(crudo, f"{cmd} && {res[0][1]}")] + res[1:]
                return [(izq, cmd)] + res
            return None
        return None
    return partir(crudo)


def _de_la_charla(texto_raw, comandos_path, correcciones_path):
    """[(frase, comando)] de lo que Lexa aprendió charlando (Lexa/Aprendido.md) para esta frase, o None."""
    global ultima_fuente, ultimo_ia
    try:
        import voz_charla_aprender
        orden = voz_charla_aprender.buscar(texto_raw)
    except Exception:
        return None
    if not orden:
        return None
    _, _, status, res, texto = procesar(orden, comandos_path, correcciones_path, usar_ia=False, sin_peligro=True,
                                        consumir=False)
    if (status != "MATCH" or not res or any(_RE_PELIGROSO.search(c) for _, c in res)
            or ultima_fuente == "local" and cobertura(texto, res) <= 0.5):
        return None
    return res


def _procesar(texto_raw, comandos_path, correcciones_path, usar_ia=None, aprendidas=False):
    """Devuelve (antes, despues, status, [(frase, comando), ...], texto_limpio).
    status: MATCH o NOMATCH; ultima_fuente dice si eligió el match local, una frase aprendida o la IA.
    Aprendidas y la IA solo con usar_ia o VOZ_IA=1, cuando el match local falla o cubre la mitad o menos de la frase.
    Pedidos de mail o documento van siempre a la IA (arma destinatario, asunto y texto)."""
    global ultima_fuente, ultimo_ia
    ultima_fuente, ultimo_ia = "local", "-"
    if usar_ia is None:
        usar_ia = os.environ.get("VOZ_IA") == "1"
    texto_raw = imperativo(texto_raw)
    antes = normalizar(puntuacion_a_conector(texto_raw))
    despues = corregir(antes, correcciones_path)
    if es_error_dictado(texto_raw):
        # Un error del dictado nunca se interpreta ni va a la IA: voz reintenta con Whisper.
        return antes, despues, "NOMATCH", [], ""
    sin_clave, clave = quitar_palabra_clave_todas(despues)
    sin_clave = _RE_Y_BORDE.sub("", sin_clave).strip()
    enseniada = frases_enseniadas(texto_raw, sin_clave, comandos_path, correcciones_path)
    if enseniada:
        ultima_fuente = "local"
        return antes, despues, enseniada[0], enseniada[1], enseniada[2]
    if es_modo_charla(sin_clave) or (clave and sin_clave in _MODOS):  # "modo Lexa" también entra
        comando = cargar_comandos(comandos_path)[0].get(MODO_CHARLA)
        if comando:
            return antes, despues, "MATCH", [(MODO_CHARLA, comando)], MODO_CHARLA
    if _RE_VER_AGENDA.fullmatch(sin_clave) and sin_clave not in cargar_comandos(comandos_path)[0]:     # un comando propio manda
        return antes, despues, "MATCH", [(sin_clave, "voz-flow abrir agenda")], sin_clave
    if _RE_NOTICIAS.fullmatch(sin_clave) and sin_clave not in cargar_comandos(comandos_path)[0]:
        return antes, despues, "MATCH", [(sin_clave, "voz-agenda noticias")], sin_clave
    if sin_clave in SOLO_CON_LEXA and not clave and os.environ.get("VOZ_PEDIDO") != "1":   # VOZ_PEDIDO: F12 o escrita en la app
        return antes, despues, "NOMATCH", [], sin_clave
    # Rutinas (voz_rutinas.py): varias órdenes con un nombre. Va antes que las recetas ("guardá eso como rutina X").
    try:
        import voz_rutinas

        def _paso(p):
            _, _, st, res, tx = procesar(p, comandos_path, correcciones_path, usar_ia=False, sin_peligro=True, consumir=False)
            return res if st == "MATCH" and res and (ultima_fuente != "local" or cobertura(tx, res) > 0.5) else None
        rutina = voz_rutinas.enganche(texto_raw, _paso)
    except Exception:
        rutina = None
    ultima_fuente, ultimo_ia = "local", "-"   # resolver los pasos las pisa
    if rutina:
        return antes, despues, "MATCH", rutina[0], rutina[1]
    piloto = pedido_aprender(sin_clave, clave) or pedido_receta(texto_raw, sin_clave, clave) or pedido_piloto(sin_clave) or pedido_web(texto_raw, explicito=True) or pedido_escritorio(texto_raw) or pedido_claude(texto_raw) or pedido_borrar_mover(re.sub(r'^\W*(?:(?:lexa|alexa)\W+)?', '', normalizar(texto_raw)), texto_raw) or pedido_carpeta(re.sub(r'^\W*(?:(?:lexa|alexa)\W+)?', '', normalizar(texto_raw))) or pedido_archivo(re.sub(r'^\W*(?:(?:lexa|alexa)\W+)?', '', normalizar(texto_raw)))
    if piloto:
        return antes, despues, "MATCH", [piloto], sin_clave
    ventana = pedido_ventana(texto_raw, comandos_path)
    if ventana:
        return antes, despues, "MATCH", ventana[:MAX_COMANDOS], sin_clave
    # App / grabación / tareas / listas / calendario: local, antes de interpretar/IA.
    # texto_norm conserva "abri lexa" (la palabra clave, acá es el nombre de la app).
    # texto_flow conserva comas y dos puntos para el parser de flow-lexa (varias tareas, listas).
    texto_norm = limpiar_bordes(corregir(normalizar(texto_raw), correcciones_path))
    texto_cal = limpiar_bordes(quitar_palabra_clave_todas(texto_norm)[0])
    texto_flow = frase_para_flow(texto_raw)
    # Tarea a medias PRIMERO: "mañana a las 11" / "para mañana a las 11" no puede
    # caer en el match de agenda ni en la IA (creaba "Agendo Para a…").
    # El sí/no sigue yendo a la agenda (resolver_pendiente_tarea no lo consume).
    for candidato in (texto_cal, sin_clave, texto_norm, antes):
        if not candidato:
            continue
        pend_t = resolver_pendiente_tarea(candidato)
        if pend_t:
            ultima_fuente = "local"
            return antes, despues, "MATCH", [pend_t], candidato
        pend = resolver_pendiente_agenda(candidato)
        if pend:
            ultima_fuente = "local"
            return antes, despues, "MATCH", [pend], candidato
    # Tareas/listas: primero el texto con coma y dos puntos (varias tareas, listas).
    for candidato in (texto_flow, texto_cal, sin_clave, texto_norm):
        if not candidato:
            continue
        pedidos = pedidos_flow(candidato)
        if pedidos:
            ultima_fuente = "local"
            return antes, despues, "MATCH", pedidos, candidato
    for candidato in (texto_cal, sin_clave, texto_norm):
        if not candidato:
            continue
        pedido = pedido_agenda(candidato)
        if pedido:
            ultima_fuente = "local"
            return antes, despues, "MATCH", [pedido], candidato
    for candidato in (texto_cal, sin_clave):
        pedido = pedido_resaltado(candidato)
        if pedido:
            ultima_fuente = "local"
            return antes, despues, "MATCH", [pedido], candidato
    for candidato in (sin_clave, texto_norm):
        pedido = pedido_ciudad(candidato)
        if pedido:
            ultima_fuente = "local"
            return antes, despues, "MATCH", [pedido], candidato
    status, resueltos, texto = interpretar(despues, comandos_path)
    if not (status == "MATCH" and cobertura(texto, resueltos) > 0.5):  # las reglas del usuario ganan siempre
        web = pedido_web(texto_raw)
        if web:
            return antes, despues, "MATCH", [web], web[0]
        for candidato in (texto_cal, sin_clave, texto_norm):
            pedido = pedido_abrir_app(candidato, comandos_path)
            if pedido:
                ultima_fuente = "local"
                return antes, despues, "MATCH", pedido, candidato
    if status != "MATCH" or all("voz-ojos " in c for _, c in resueltos):  # con otras órdenes en la frase, sigue como siempre
        for candidato in (texto_cal, sin_clave, texto_norm):
            pedido = pedido_contestar(candidato)
            if pedido:
                ultima_fuente = "local"
                return antes, despues, "MATCH", [pedido], candidato
    solo_ia = bool(_RE_SOLO_IA.search(despues))
    if _RE_VOLUMEN.search(texto) and len(texto.split()) <= MAX_PALABRAS_VOLUMEN:
        # Volumen: orden de medios, solo local. Si no se entiende entera, no se ejecuta nada.
        # "volumen" a secas no es una orden (si no, el match aproximado la tomaba como "bajá volumen").
        # Subir/bajar solo si la frase lo dice: "volumen spotify" o "volumen 150 spotify" no son "subí el volumen".
        sin_direccion = (any(_RE_SUBIR_BAJAR.fullmatch(c) for _, c in resueltos)
                         and not _RE_VOLUMEN_DIRECCION.search(texto))
        if (not (status == "MATCH" and cobertura(texto, resueltos) > 0.5) or texto in ("volumen", "volume")
                or sin_direccion):
            status, resueltos = "NOMATCH", []
        return antes, despues, status, resueltos[:MAX_COMANDOS], texto
    # Edición del texto seleccionado: local, ANTES de la IA y de la búsqueda (caso tipico:
    # "Hacelo de color rojo…" no puede ir a voz-buscar). No pisa mute, youtube, clic, leer.
    if es_pedido_edicion(texto) and not solo_ia:
        ok_local = status == "MATCH" and cobertura(texto, resueltos) > 0.5
        if not (ok_local and _comando_prioriza_sobre_edicion(resueltos)):
            ultima_fuente = "local"
            return antes, despues, "MATCH", [(texto, comando_editar(texto))], texto
    larga = len(texto.split()) >= MIN_PALABRAS_IA and not (status == "MATCH" and cobertura(texto, resueltos) >= 0.99)
    local = (status, resueltos) if status == "MATCH" and cobertura(texto, resueltos) > 0.5 else None
    flojo = status == "NOMATCH" or cobertura(texto, resueltos) <= 0.5
    if aprendidas and not usar_ia and texto and flojo and not solo_ia:     # la charla: sin IA, pero con lo aprendido
        aprendida = buscar_aprendida(texto, comandos_path)
        # Acá lo que no se entiende lo contesta Claude, así que una aprendida solo vale si es la misma frase, palabra por
        # palabra («¿qué día es?» se parece a «qué di eso» y no es eso), y nunca para agendar, anotar ni teclear.
        if aprendida and aprendida[0] == texto and not any(
                re.sub(r"^setsid -f\s+", "", c.strip()).startswith(("voz-agenda agregar ", "voz-flow ", "voz-manos "))
                for _, c in aprendida[1]):
            ultima_fuente = "aprendida"
            return antes, despues, "MATCH", aprendida[1], texto
    if usar_ia and texto and (solo_ia or larga or flojo):
        aprendida = None if solo_ia else buscar_aprendida(texto, comandos_path)
        charla = None if solo_ia or aprendida else _de_la_charla(texto_raw, comandos_path, correcciones_path)
        ultima_fuente, ultimo_ia = "local", "-"
        if aprendida or charla:
            status, resueltos, ultima_fuente = "MATCH", aprendida[1] if aprendida else charla, "aprendida"
            return antes, despues, status, resueltos, texto
        primera = preguntar_ia(texto_raw, comandos_path)
        # Al modo charla se entra solo por el match local: la IA no lo puede elegir.
        primera = primera if primera is None else [r for r in primera if "voz-modo-charla" not in r[1]]
        ia = frenar_busquedas(primera or [], texto_raw, texto)
        ultimo_ia = "tope" if ia_tope else "error" if primera is None else "ok" if ia else "vacio" if not primera else "frenada"
        if not ia and primera is not None and not local:
            # la IA contestó pero no quedó nada: un único reintento leyendo la frase por cómo suena en español.
            ia = frenar_busquedas([r for r in preguntar_ia_fonetico(texto_raw, comandos_path) or []
                                   if "voz-modo-charla" not in r[1]], texto_raw, texto)
            ultimo_ia += "+fonetico-ok" if ia else "+fonetico-vacio"
        if ia:
            status, resueltos, ultima_fuente = "MATCH", ia, "ia"
        elif local and not solo_ia:
            # Frase larga que el match local ya cubría: si la IA no sirvió, se hace lo que entendió el local.
            status, resueltos = local
        else:
            # Nada válido (o la IA no respondió): no ejecutar un match local parcial.
            status, resueltos = "NOMATCH", []
    return antes, despues, status, resueltos[:MAX_COMANDOS], texto


# --- "mi ciudad es Córdoba" / "my city is Austin": la guarda voz-clima (LEXA_CIUDAD en config.txt), 0 tokens ---
_RE_MI_CIUDAD = re.compile(r"^(?P<pre>mi ciudad es|vivo en|my city is|i live in)\s+(?P<c>[a-z][a-z .'-]{1,40})$")
_NO_CIUDAD = {"un", "una", "a", "an", "mi", "my", "casa", "house", "otra", "otro"}


def pedido_ciudad(texto):
    """(frase, voz-clima 'mi ciudad es X') si la frase es solo eso, o None."""
    m = _RE_MI_CIUDAD.match((texto or "").strip().rstrip("."))
    if not m:
        return None
    c = m.group("c").strip()
    if len(c.split()) > 4 or c.split()[0] in _NO_CIUDAD:
        return None
    c = " ".join(w if w in ("de", "del", "la", "las", "los", "el") and i else w.capitalize() for i, w in enumerate(c.split()))
    return texto.strip(), "voz-clima " + shlex.quote(f"{m.group('pre')} {c}")


# --- Abrir cualquier app instalada: "abrí Firefox", "abrime el navegador", "open Obsidian" ---
# Va después de comandos.txt: una regla del usuario que cubra la frase siempre gana. voz-app busca en los .desktop.
_RE_ABRIR_PROG = re.compile(
    r"^(?:(?:abri|abre|abrime|abrir|abrirme|abrilo|lanza|lanzame|lanzar|inicia|iniciar|ejecuta|ejecutar|arranca|"
    r"open|launch|start|run)\s+)(?P<x>[a-z0-9][a-z0-9 .+_-]*)$")
_RE_ABRIR_INGLES = re.compile(r"^(?:open|launch|start|run)\b")
_RE_ABRIR_REMATE = re.compile(r"\s+(?:por favor|please|ahora|now|nomas|ya)$")
_RE_PARTIR_PEDIDOS = re.compile(r"\s*,\s*|\s+(?:y|e|and|then|despues|luego)\s+")
MAX_PALABRAS_APP = 5


def _abrir_una(parte):
    """(frase, comando) si la parte es "abrí X" (X una app), o None."""
    t = _RE_ABRIR_REMATE.sub("", parte.strip())
    m = _RE_ABRIR_PROG.match(t)
    if not m:
        return None
    x = re.sub(r"^(?:(?:el|la|los|las|un|una|mi|the|my|a|an)\s+)+", "", m.group("x").strip())
    if not x or len(x.split()) > MAX_PALABRAS_APP:
        return None
    if not _app_instalada(x):
        return None  # no es una app de esta compu: "abrí la ventana que hace calor" va a la IA/charla
    en = " --en" if _RE_ABRIR_INGLES.match(t) else ""
    return parte.strip(), f"setsid -f voz-app abrir{en} {shlex.quote(x)}"


# Páginas conocidas que no hace falta enseñarle. Una regla de comandos.txt o una app instalada con ese nombre ganan.
_SITIOS = {
    "audible": "www.audible.com", "biblioteca de audible": "www.audible.com/library/titles", "libreria de audible": "www.audible.com/library/titles",
    "mi biblioteca de audible": "www.audible.com/library/titles", "audible library": "www.audible.com/library/titles",
    "amazon": "www.amazon.com", "kindle": "read.amazon.com", "prime video": "www.primevideo.com", "disney plus": "www.disneyplus.com", "disney": "www.disneyplus.com",
    "max": "www.max.com", "hbo": "www.max.com", "twitch": "www.twitch.tv", "reddit": "www.reddit.com", "linkedin": "www.linkedin.com", "facebook": "www.facebook.com",
    "tiktok": "www.tiktok.com", "tik tok": "www.tiktok.com", "pinterest": "www.pinterest.com", "telegram": "web.telegram.org", "wordpress": "wordpress.com",
    "chatgpt": "chatgpt.com", "chat gpt": "chatgpt.com", "gemini": "gemini.google.com", "perplexity": "www.perplexity.ai", "google": "www.google.com",
    "google fotos": "photos.google.com", "google photos": "photos.google.com", "traductor": "translate.google.com", "google translate": "translate.google.com",
    "ebay": "www.ebay.com", "mercado libre": "www.mercadolibre.com.ar", "canva": "www.canva.com", "figma": "www.figma.com", "notion": "www.notion.so",
    "canvas": "www.instructure.com/canvas/login", "stack overflow": "stackoverflow.com", "tradingview": "www.tradingview.com", "hugging face": "huggingface.co"}
_RE_ENTRAR = re.compile(r"^(?:abri|abre|abrime|abrir|open|entra|entrar|entrame|anda|ir|go|llevame|quiero\s+(?:ir|entrar))\s+(?:(?:a|al|en|to)\s+)?"
                        r"(?:(?:el|la|los|las|mi|the|my|pagina\s+de|web\s+de|sitio\s+de)\s+)*(?P<x>.+)$")


_RE_DOMINIO = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+(?P<tld>[a-z]{2,24})(?P<resto>/\S*)?")
_LOCALES = (".app", ".exe", ".txt", ".md", ".pdf", ".docx", ".xlsx", ".csv", ".py", ".sh", ".json", ".zip")


def dominio_dicho(x):
    """"github punto com" o "github.com" -> "github.com" si el final es un dominio real (IANA); "budget.csv", no.
    Adaptado de Freefall src/freefall/open_links.py instant_link (MIT, commit 67d375713405)."""
    t = re.sub(r"\s+(?:punto|dot)\s+", ".", (x or "").strip().lower()).replace(" ", "")
    m = _RE_DOMINIO.fullmatch(t)
    if not m or t.endswith(_LOCALES):
        return None
    import voz_tlds
    return t if m.group("tld") in voz_tlds.TLDS else None


def _abrir_sitio(parte):
    """(frase, comando) si la parte es "abrí X" o "entrá a X" con X una página conocida, o None."""
    m = _RE_ENTRAR.match(_RE_ABRIR_REMATE.sub("", parte.strip()))
    url = m and (_SITIOS.get(m.group("x").strip()) or dominio_dicho(m.group("x")))
    if not url:
        return None
    import voz_apps
    return parte.strip(), f"setsid -f {shlex.quote(voz_apps.navegador_exe() or 'xdg-open')} https://{url}"


_TERMINAL = {"terminal", "una terminal", "la terminal", "consola", "una consola"}
_indice_apps = None


def _app_instalada(x):
    """True si voz-app podría abrir x: el navegador, una terminal o un .desktop instalado (índice leído una vez)."""
    global _indice_apps
    try:
        import voz_apps
    except ImportError:
        return False
    if x in _TERMINAL or voz_apps.es_navegador(x):
        return True
    if _indice_apps is None:
        _indice_apps = voz_apps.indice()
    return voz_apps.buscar(x, _indice_apps) is not None


def pedido_abrir_app(texto, comandos_path):
    """[(frase, comando)] si TODA la frase son pedidos de abrir apps (o reglas de comandos.txt); si no, None."""
    t = (texto or "").strip()
    if not t:
        return None
    primera = _RE_PARTIR_PEDIDOS.split(t)[0]
    if not _RE_ABRIR_PROG.match(primera) and not _abrir_sitio(primera):
        return None
    out = []
    partes = [p for p in _RE_PARTIR_PEDIDOS.split(t) if p.strip()]
    for k, parte in enumerate(partes):
        u = _abrir_una(parte) or _abrir_sitio(parte) or k and _abrir_sitio("abri " + parte)   # "abrí Audible y Twitch"
        if u:
            out.append(u)
            continue
        st, res, tx = interpretar(parte, comandos_path)
        if k and (st != "MATCH" or cobertura(tx, res) <= 0.5):     # "abrí Audible y la biblioteca"
            st, res, tx = interpretar("abri " + re.sub(r"^(?:el|la|los|las|mi)\s+", "", parte), comandos_path)
        if st != "MATCH" or cobertura(tx, res) <= 0.5:
            return None
        out += res
    return out[:MAX_COMANDOS] or None


# --- Autorización: el nivel "confirmar" (ver ACCIONES_SENSIBLES) ---
_SI_CONFIRMAR = {"si", "yes", "yep", "yeah", "ok", "okay", "dale", "confirmo", "confirmado", "hacelo", "do it",
                 "go ahead", "claro", "obvio", "si dale", "si hacelo", "yes do it", "yes please", "si por favor",
                 "cerrala", "cerralo", "si cerrala", "si cerralo", "dale cerrala", "dale cerralo", "si close it", "close it"}
_NO_CONFIRMAR = {"no", "nop", "nope", "cancela", "cancelalo", "cancelar", "deja", "dejalo", "no gracias",
                 "mejor no", "cancel", "never mind", "no thanks", "dont", "stop", "olvidalo"}
_RE_FRASE_EN = re.compile(r"^(?:close|shut|power|turn|restart|reboot|suspend|sleep|delete|remove|send|trash|kill)\b")


def _sensibles(comando):
    """[(es, en)] de lo sensible que hace un comando (vacío si es libre)."""
    return [(es, en) for rx, es, en in ACCIONES_SENSIBLES if rx.search(comando.strip())]


def _autorizacion_path():
    env = os.environ.get("VOZ_AUTORIZACION_PENDIENTE")
    if env:
        return env
    run = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return os.path.join(run, "voz", "autorizacion-pendiente.json")


def _leer_autorizacion(borrar=True):
    """Pendiente vigente ({'resueltos': [[frase, comando]...]}) o None; lo borra salvo borrar=False."""
    path = _autorizacion_path()
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    if borrar:
        try:
            os.remove(path)
        except OSError:
            pass
    try:
        vigente = isinstance(d, dict) and time.time() - float(d.get("t") or 0) <= AUTORIZACION_VENCE
    except (TypeError, ValueError):
        vigente = False
    return d if vigente and d.get("resueltos") else None


def hay_autorizacion_pendiente():
    return _leer_autorizacion(borrar=False) is not None


def _guardar_autorizacion(resueltos):
    path = _autorizacion_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"t": time.time(), "resueltos": [list(r) for r in resueltos]}, f)
        os.replace(tmp, path)
        return True
    except OSError:
        return False


def pedir_autorizacion(resueltos):
    """Si algo de resueltos es sensible: guarda todo como pendiente y devuelve [(frase, voz-hablar pregunta)]; si no, None."""
    sens, en = [], False
    for frase, comando in resueltos:
        for es_, en_ in _sensibles(comando):
            if es_ == "cierro la ventana" and _cerrar_sin_preguntar(comando):
                continue
            es_, en_ = _cierro_cual(comando, es_, en_)
            sens.append((es_, en_))
            en = en or bool(_RE_FRASE_EN.match(normalizar(frase))) or voz_idioma.de(frase) == "en"
    if not sens:
        return None
    if not _guardar_autorizacion(resueltos):
        return [("no se pudo pedir confirmación", "voz-hablar " + shlex.quote("No pude pedir confirmación, no lo hago."))]
    notas = [x.split("\x00")[1] for x in (y[1 if en else 0] for y in sens) if "\x00" in x]
    sens = [(a.split("\x00")[0], b.split("\x00")[0]) for a, b in sens]
    nota = (" " + " ".join(dict.fromkeys(notas))) if notas else ""
    if en:
        q = "Should I " + _unir_en([x[1] for x in sens]) + "?" + nota + " Say «yes»"
    else:
        j = _unir([x[0] for x in sens])
        q = "¿" + j[:1].upper() + j[1:] + "?" + nota + " Decí «sí»"
    return [(resueltos[0][0], "voz-hablar " + shlex.quote(q))]


def _cerrar_sin_preguntar(comando):
    """Cerrar una ventana clara, sin nada sin guardar y que no sea una terminal: directo, sin "¿Cierro X?" (preguntar
    todo da más trabajo que hacerlo a mano). cerrar-todas ya saltea solo lo que no conviene cerrar."""
    m = re.search(r"(?:^|&&\s*)voz-ventana\s+(cerrar|cerrar-todas)\s+(\S+)", comando)
    if not m:
        return False
    if m.group(1) == "cerrar-todas":
        return True
    try:
        import voz_ventanas
        q = m.group(2)
        q = base64.urlsafe_b64decode(q[4:].encode("ascii")).decode("utf-8") if q.startswith("b64:") else q
        activa = (voz_ventanas.hypr("activewindow") or {}).get("address") if q == "-" else None
        c = voz_ventanas.a_cerrar(voz_ventanas.alias_cerrar(q), activa=activa)
        return bool(c) and not voz_ventanas.sin_guardar(c) and not voz_ventanas.es_terminal(c)
    except Exception:
        return False


def _cierro_cual(comando, es_, en_):
    """"cierro Discord" en vez de "cierro la ventana" cuando se sabe cuál, y si tiene algo sin guardar lo dice."""
    if "voz-ventana cerrar-otras" in comando:
        return es_, "close all your windows" if "cerrar-otras todas" in comando else "close all the other windows"
    m = re.search(r"(?:^|&&\s*)voz-ventana\s+cerrar\s+(\S+)", comando)
    if not m or es_ != "cierro la ventana":
        return es_, en_
    try:
        import voz_apps
        import voz_ventanas
        q = m.group(1)
        q = base64.urlsafe_b64decode(q[4:].encode("ascii")).decode("utf-8") if q.startswith("b64:") else q
        activa = (voz_ventanas.hypr("activewindow") or {}).get("address") if q == "-" else None
        c = voz_ventanas.a_cerrar(q, activa=activa)
        if not c:       # no la ve (o hay dos): pregunta con el nombre dicho y, con el sí, voz-ventana dice qué pasó
            q = q[:1].upper() + q[1:]
            return (f"cierro {q}", f"close {q}") if q != "-" and len(q) <= 40 else (es_, en_)
        nombre = voz_ventanas.nombre(c, voz_apps.indice())
        if voz_ventanas.sin_guardar(c):
            return f"cierro {nombre}\x00Tiene algo sin guardar.", f"close {nombre}\x00It has unsaved changes."
        return f"cierro {nombre}", f"close {nombre}"
    except Exception:
        return es_, en_


def _unir_en(items):
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _si_no(t):
    """"si y cerrala" (de "Sí, cerrala.") -> "si cerrala": la coma se vuelve "y" al normalizar."""
    return " ".join(w for w in _RE_Y_BORDE.sub("", t).split() if w not in ("y", "and"))


def respuesta_si_no(texto_raw, correcciones_path):
    """"si" o "no" si la frase entera contesta una pregunta de confirmación ("Lexa, sí, cerrala"); si no, None."""
    t = _si_no(quitar_palabra_clave_todas(corregir(normalizar(puntuacion_a_conector(texto_raw or "")), correcciones_path))[0])
    return "si" if t in _SI_CONFIRMAR else "no" if t in _NO_CONFIRMAR else None


def resolver_autorizacion(texto_raw, comandos_path, correcciones_path, consumir=True):
    """(antes, despues, status, resueltos, texto) si hay una confirmación esperando y la frase la contesta; si no, None.
    "sí" ejecuta lo pendiente; "no" lo descarta; cualquier otra orden lo descarta y sigue normal.
    consumir=False: solo mira (la burbuja prueba frases antes de hacerlas y eso no puede gastar la pregunta)."""
    if not hay_autorizacion_pendiente():
        return None
    pend = _leer_autorizacion(borrar=consumir)  # se consume: una sola oportunidad
    antes = normalizar(puntuacion_a_conector(texto_raw))
    despues = corregir(antes, correcciones_path)
    t = _si_no(quitar_palabra_clave_todas(despues)[0])
    if pend and t in _SI_CONFIRMAR:
        return antes, despues, "MATCH", [tuple(r) for r in pend["resueltos"]], t
    if pend and t in _NO_CONFIRMAR:
        en = t in ("cancel", "never mind", "no thanks", "dont", "stop")
        m = "Okay, I won't." if en else "Listo, no lo hago."
        return antes, despues, "MATCH", [(t, "voz-hablar " + shlex.quote(m))], t
    return None


_NUM_WS = {"uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10}
_RE_ABRIR_EN_WS = re.compile(
    r"^(?P<orden>.*\b(?:abr[ií]\w*|pon[eé]\w*|entr[aá]\w*|busc[aá]\w*)\b.*?)\s+en\s+(?:el\s+)?"
    r"(?:workspace|escritorio|espacio)\s+(?:n[uú]mero\s+)?(?P<n>\d{1,2}|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez)"
    r"[\s.!?¡¿]*$", re.I)


def _poner_abierta(orden):
    """"poné Chrome" con Chrome ya abierto: "poné Chrome en el workspace 2" es moverlo, no abrir otro."""
    m = re.fullmatch(r"(?:.*\s)?pon[eé](?:me)?\s+(?:(?:el|la|los|las)\s+)?(?P<app>[^,]+?)", orden.strip(" ,.¡¿"), re.I)
    if not m or len(m.group("app").split()) > 3:
        return False
    try:
        return _Ventanas().abierta(m.group("app"))
    except Exception:
        return False


# "abrí Netflix en el 2" sin decir workspace: solo abrir o entrar ("buscá vuelos en el 2" o "poné el capítulo en el 2" son otra cosa).
_RE_ABRIR_EN_N = re.compile(
    r"^(?P<orden>.*\b(?:abr[ií]\w*|entr[aá]\w*)\b.*?)\s+en\s+el\s+(?:n[uú]mero\s+)?(?P<n>\d{1,2}|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez)"
    r"[\s.!?¡¿]*$", re.I)


def abrir_en_workspace(texto_raw):
    """"abrí YouTube en el workspace 2" -> "andá al workspace 2 y abrí YouTube": así se abre ahí (voz-abrir --ws 2)."""
    m = _RE_ABRIR_EN_WS.match((texto_raw or "").strip()) or _RE_ABRIR_EN_N.match((texto_raw or "").strip())
    if m and _poner_abierta(m.group("orden")):
        return texto_raw
    if not m or re.search(r"\b(?:mov[eé]\w*|mud[aá]\w*|pas[aá]\w*|mand[aá]\w*|tra[eé]\w*|cerr[aá]\w*)\b", m.group("orden"), re.I):
        return texto_raw
    n = m.group("n").lower()
    n = _NUM_WS.get(n, n)
    if not 1 <= int(n) <= 10:
        return texto_raw
    # "entrame en el workspace 2" no abre nada: es ir ahí (quedaba "... y entrame" y no se hacía).
    if re.fullmatch(r"(?:(?:ahora|bueno|dale|che|y)\s+)*(?:entr[aá]\w*|met[eé]me)", m.group("orden").strip(" ,.¡¿"), re.I):
        return f"andá al workspace {n}"
    return f"andá al workspace {n} y {m.group('orden').strip()}"


# Gmail tiene dos cuentas: "abrí Gmail" pregunta cuál; "el de trabajo" o "el personal" contesta. El nombre de tu trabajo
# también vale si está en config.txt: GMAIL_TRABAJO_NOMBRES=acme,acme sa
_RE_GMAIL = re.compile(r"^(?:(?:por favor|podes|puedes)\s+)?(?:abri(?:r|me)?|abre(?:me)?|entra(?:r)?\s+a(?:l)?|anda\s+a(?:l)?|mostra(?:me)?|"
                       r"open|ir\s+a(?:l)?|pone(?:me)?)?\s*(?:el\s+|mi\s+)?(?:gmail|g\s*mail|correo\s+de\s+google|mail\s+de\s+google)"
                       r"(?:\s+(?P<cual>.+))?$")
_RE_GMAIL_TRABAJO = re.compile(r"\b(?:trabajo|laburo|work|oficina)\b")
_RE_GMAIL_PERSONAL = re.compile(r"\b(?:personal|mio|mia|privado|mi\s+cuenta)\b")


def _nombra_mi_trabajo(t):
    """¿Dijo el nombre de su trabajo, el que puso en config.txt?"""
    try:
        with open(os.environ.get("VOZ_CONFIG") or os.path.expanduser("~/.config/voz/config.txt"), encoding="utf-8") as f:
            valor = next((l.partition("=")[2] for l in f if l.partition("=")[0].strip() == "GMAIL_TRABAJO_NOMBRES"), "")
    except OSError:
        return False
    return any(re.search(rf"\b{re.escape(n)}\b", t) for n in (normalizar(x).strip() for x in valor.split(",")) if n)


def pedido_gmail(texto_raw):
    """(frase, comando) para Gmail: con cuenta dicha la abre; sin cuenta pregunta; la respuesta corta la contesta."""
    t = re.sub(r"^\W*(?:(?:lexa|alexa|el exa)\W+)?", "", normalizar(texto_raw or "")).strip(" .,!?¿¡")
    if not t:
        return None
    try:
        import importlib.machinery, importlib.util
        ld = importlib.machinery.SourceFileLoader("voz_gmail", os.path.join(os.path.dirname(os.path.abspath(__file__)), "voz-gmail"))
        sp = importlib.util.spec_from_loader("voz_gmail", ld)
        vg = importlib.util.module_from_spec(sp)
        ld.exec_module(vg)
        esperando = vg.pendiente()
    except Exception:
        esperando = False
    m = _RE_GMAIL.match(t)
    resto = (m.group("cual") or "") if m else (t if esperando and len(t.split()) <= 5 else None)
    if resto is None:
        return None
    if _RE_GMAIL_TRABAJO.search(resto) or _nombra_mi_trabajo(resto):
        return t, "voz-gmail trabajo"
    if _RE_GMAIL_PERSONAL.search(resto):
        return t, "voz-gmail personal"
    return (t, "voz-gmail preguntar") if m else None


# --- Órdenes con tiempo ("en 20 segundos abrí Spotify"), volver atrás y mandar a un chat. Todo local. ---
_LAPSO = (r"(?:(?P<medio>medio\s+minuto|media\s+hora|half\s+a\s+minute|half\s+an\s+hour)|(?P<n>una?|an?|\d{1,3}|[a-z]+(?:[\s-]+(?:y\s+)?[a-z]+)?)\s+"
          r"(?P<u>segundos?|segs?|minutos?|mins?|horas?|seconds?|secs?|minutes?|hours?)(?P<y>\s+y\s+medi[ao])?)")
_LUEGO_VERBO = (r"(?:(?:quiero\s+que|necesito\s+que|podes|podrias|que|i\s+want\s+you\s+to)\s+)?(?P<o>(?:me\s+)?(?:abr|cambi|pon|baj|sub|cerr|cierr|paus|para\b|seg[ui]|sigue|"
                r"reprodu|anda|llev|mostr|muestr|mand|mov|muev|apag|prend|bloque|silenci|entr|lee|volv|vuelv|sac|quit|hac|haz|busc|maximiz|minimiz|"
                r"activ|desactiv|pas[ae]|dej|escrib|reinici|suspend|trae|open|close|switch|play|pause|stop|go\b|turn|mute|unmute|lock|show|move|put|set\b|search|"
                r"type|send|make|start|restart)\w*(?:\W.*)?)")
_RE_LUEGO = [re.compile(r"(?:en|dentro\s+de|in)\s+" + _LAPSO + r"\W+" + _LUEGO_VERBO + "$", re.I | re.S),
             re.compile(_LUEGO_VERBO + r"\W+(?:en|dentro\s+de|in)\s+" + _LAPSO + r"\W*$", re.I | re.S)]
# Eso ya tiene su lugar: recordatorios, calendario, adelantar un video.
_RE_LUEGO_NO = re.compile(r"\b(?:recorda\w*|recuerd\w*|avisa\w*|acorda\w*|remind\w*|alarm\w*|temporizador|timer|evento|reunion|cita|calendario|agenda\w*|"
                          r"tareas?|recordatorios?|adelant\w*|retroced\w*)\b", re.I)
_RE_LUEGO_CANCELAR = re.compile(r"(?:no\s+)?(?:cancela|cancelar|cancelalo|cancelala|cancel|cancel\s+(?:it|that)|olvidate|olvidalo|no\s+lo\s+hagas|dejalo)"
                                r"(?:\s+(?:eso|esa|la|orden|lo\s+que\s+estaba\s+esperando|cuenta|regresiva|todo))*")
_RE_VOLVER = re.compile(
    r"(?:(?:volve|vuelve|volver|volvelo|ponelo|pone|deja|dejalo|dejala|dejame)\s+(?:todo\s+|eso\s+|la\s+ventana\s+|las\s+ventanas\s+)?(?:a\s+)?como\s+(?:estaban?|antes)(?:\s+antes)?"
    r"|(?:deshace|deshacer|reverti|revertir)\s+(?:lo\s+(?:ultimo\s+)?que\s+(?:hiciste|acabas\s+de\s+hacer)|tu\s+ultima\s+orden)"
    r"|revertilo|reverti\s+eso|(?:put|set)\s+it\s+back|(?:go|change\s+it)\s+back\s+to\s+how\s+it\s+was|reverse\s+(?:it|that)|undo\s+what\s+you\s+did)")
_RE_CHAT = re.compile(
    r"(?:(?:podes|quiero\s+que|can\s+you)\s+)?(?:abri|abrime|abre|abras|entra|entres|anda|open(?:\s+up)?|go)\s+(?:a\s+|al\s+|en\s+|to\s+)?(?:el\s+(?:canal|stream)\s+de\s+)?"
    r"(?=[^\s,]*\w\.[a-z]{2,}(?:[/\s,]|$)|.{0,60}\b(?:twitch|kick)\b).+?\W(?:y|and)(?:\s+(?:despues|luego|then))?\s+"
    r"(?:escrib|pone|manda|deci|type|write|send|say)\w*\W.+$", re.I | re.S)


def _sin_lexa(texto_raw):
    """(crudo, plano): lo dicho sin "Lexa" adelante, y la misma cadena sin tildes, letra por letra."""
    crudo = unicodedata.normalize("NFC", texto_raw or "").strip()
    crudo = re.sub(r"^\W*(?:(?:lexa|alexa)\W+)?(?:(?:por\s+favor|please)\W+)?", "", crudo, flags=re.I)
    crudo = re.sub(r"\W*(?:por\s+favor|please|gracias)?\W*$", "", crudo, flags=re.I)
    return crudo, "".join(unicodedata.normalize("NFD", c)[0] for c in crudo)


def _segundos(m):
    if m.group("medio"):
        return 1800 if re.search(r"hora|hour", m.group("medio"), re.I) else 30
    dicho = " ".join(m.group("n").lower().replace("-", " ").split())
    n = int(dicho) if dicho.isdigit() else 1 if dicho in ("un", "una", "a", "an") else numero_volumen(dicho)
    if not n:
        return None
    paso = {"s": 1, "m": 60, "h": 3600}[m.group("u")[0].lower()]
    return int(n * paso + (paso / 2 if m.group("y") else 0))


def _hay_luego():
    d = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache/voz/run"), "voz", "luego")
    try:
        return any(os.path.exists("/proc/" + n.split(".")[0]) for n in os.listdir(d))
    except OSError:
        return False


def pedido_luego(texto_raw):
    """(frase, comando) para una orden con tiempo, para cancelarla o para volver atrás; None si no es eso."""
    crudo, plano = _sin_lexa(texto_raw)
    if _RE_VOLVER.fullmatch(plano.lower()):
        return plano.lower(), "voz-volver"
    if _RE_LUEGO_CANCELAR.fullmatch(plano.lower()) and _hay_luego():
        return plano.lower(), "voz-luego cancelar"
    if _RE_LUEGO_NO.search(plano):
        return None
    for patron in _RE_LUEGO:
        m = patron.match(plano)
        s = m and _segundos(m)
        if s and s <= 6 * 3600:
            orden = crudo[m.start("o"):m.end("o")].strip(" ,.;")
            if patron is _RE_LUEGO[1] and re.match(r"(?:pon|busc|mostr|abr|play|search)\w* .*\bvideos?\b", plano, re.I):
                return None   # "poné un video de yoga en 10 minutos": capaz es lo que dura
            return normalizar(crudo), f"setsid -f voz-luego poner {s} b64:" + codificar(orden)
    return None


def pedido_chat(texto_raw):
    """(frase, comando) para "abrí twitch.tv/clix y escribí en el chat hola y mandalo": va al piloto web, si está prendido."""
    if not os.path.exists(os.path.join(os.environ.get("VOZ_PILOTO_DIR") or os.path.expanduser("~/.local/share/lexa-piloto"), "prendido")):
        return None
    crudo, plano = _sin_lexa(texto_raw)
    return (normalizar(crudo), "setsid -f voz-piloto web b64:" + codificar(crudo)) if _RE_CHAT.match(plano) else None


def sin_lo_que_es(texto):
    """"hacé clic en lo que es Julia" -> "hacé clic en Julia": es una muletilla. Las preguntas ("¿qué es lo que es…?") no se tocan."""
    if re.match(r"\W*(?:(?:lexa|alexa)\W+)?(?:qu[eé]|cu[aá]l|explic\w+|decime|contame)\b", texto or "", re.I):
        return texto
    return re.sub(r"(?<=\w)\s+lo\s+que\s+(?:es|son)\s+(?=\w)", " ", texto or "", flags=re.I)


def _contesta_pendiente(texto_raw):
    """True si hay un pedido de agenda o de tareas a medias y esto parece la respuesta ("at 5", "the second one", "yes")."""
    if not (hay_pendiente_agenda() or hay_pendiente_tarea()):
        return False
    import voz_ingles
    t = voz_ingles.limpiar(texto_raw)
    return len(t.split()) <= 6 and (normalizar(t) in _SI_CONFIRMAR | _NO_CONFIRMAR or re.fullmatch(r"(?:the\s+)?(?:first|second|third|last|one|two|three|\d+)(?:\s+one)?", t, re.I) is not None
                                    or not voz_ingles.cuando("at " + t)["titulo"])


def _en_ingles(texto_raw, comandos_path, correcciones_path):
    """[(frase, comando), ...] si hablaron en inglés y voz_ingles conoce la orden; si no, None y sigue todo como siempre.
    Ganan las reglas exactas de comandos.txt, las frases que enseñó la persona y la respuesta a un pedido a medias."""
    if (voz_idioma.de(texto_raw) or voz_idioma.actual()) != "en" or _contesta_pendiente(texto_raw):
        return None
    import voz_ingles
    t = normalizar(voz_ingles.limpiar(texto_raw))
    if t in cargar_comandos(comandos_path)[0] or not _sin_frases and _buscar_frase(t, cargar_frases()):
        return None

    def resto(parte):
        _, _, st, res, tx = procesar(parte, comandos_path, correcciones_path, usar_ia=False, sin_peligro=True, consumir=False)
        return res if st == "MATCH" and res and (ultima_fuente != "local" or cobertura(tx, res) > 0.5) else None
    return voz_ingles.pedidos(texto_raw, resto)


def procesar(texto_raw, comandos_path, correcciones_path, usar_ia=None, sin_peligro=False, consumir=True, aprendidas=False):
    """Como _procesar, más la autorización: contesta una confirmación pendiente y frena lo sensible (confirmar).
    sin_peligro=True (modo charla, burbuja): lo de _RE_PELIGROSO no se pregunta, vuelve tal cual para que el que
    llama lo bloquee y lo anuncie ("nunca" gana sobre "confirmar")."""
    global ultima_fuente, ultimo_ia
    texto_raw = sin_lo_que_es(texto_raw)
    original = texto_raw
    texto_raw = mal_oido(texto_raw)
    texto_raw = abrir_en_workspace(texto_raw)
    r = resolver_autorizacion(texto_raw, comandos_path, correcciones_path, consumir)
    if r:
        ultima_fuente, ultimo_ia = "autorizacion", "-"   # la respuesta a "¿Cierro X?": no es un match flojo
        return r
    ingles = _en_ingles(texto_raw, comandos_path, correcciones_path)
    if ingles:
        ultima_fuente, ultimo_ia = "local", "-"
        pregunta = None if sin_peligro and any(_RE_PELIGROSO.search(c) for _, c in ingles) else pedir_autorizacion(ingles)
        return "", "", "MATCH", pregunta or ingles, normalizar(_sin_lexa(texto_raw)[0])
    luego = pedido_luego(original) or pedido_chat(original)
    if luego:
        ultima_fuente, ultimo_ia = "local", "-"
        return "", "", "MATCH", [luego], luego[0]
    import voz_contexto
    import voz_directas
    ctx = voz_contexto.pedido_contexto(texto_raw) or voz_directas.pedido_directo(texto_raw)   # "siguiente" con Netflix delante es el episodio
    if ctx:
        ultima_fuente, ultimo_ia = "local", "-"
        return "", "", "MATCH", [ctx], ctx[0]
    g = pedido_gmail(texto_raw)
    if not g:   # "entrá a acme punto site": antes de las correcciones, que lo vuelven "suite"
        crudo = re.sub(r"^\W*(?:(?:lexa|alexa)\W+)?", "", normalizar(texto_raw or "")).strip(" ,!?¿¡")
        m = _RE_ENTRAR.match(crudo)
        dom = m and not _SITIOS.get(m.group("x").strip()) and dominio_dicho(m.group("x"))
        if dom:
            import voz_apps
            g = crudo, f"setsid -f {shlex.quote(voz_apps.navegador_exe() or 'xdg-open')} https://{dom}"
    if g:
        ultima_fuente, ultimo_ia = "local", "-"
        return "", "", "MATCH", [g], g[0]
    antes, despues, status, resueltos, texto = _procesar(texto_raw, comandos_path, correcciones_path, usar_ia, aprendidas)
    if status == "MATCH":
        if sin_peligro and any(_RE_PELIGROSO.search(c) for _, c in resueltos):
            return antes, despues, status, resueltos, texto
        pregunta = pedir_autorizacion(resueltos)
        if pregunta:
            return antes, despues, status, pregunta, texto
    return antes, despues, status, resueltos, texto


# --- Frases que enseña el usuario: "cuando digo café, abrí Spotify" (0 tokens, sin IA) ---
# Quedan en ~/.config/voz/frases.txt, una por línea:  x=y  (x lo que se dice, y otra orden que Lexa ya entiende).
# Es un archivo legible y editable; se escribe con lock y de forma atómica (voz_lock). "olvidá café" la borra.
MAX_FRASES = 200
UMBRAL_FRASE = 0.9
_sin_frases = False  # True mientras se valida/resuelve la Y: una frase enseñada no se apoya en otra


def frases_path():
    return os.environ.get("VOZ_FRASES") or os.path.join(os.path.expanduser("~"), ".config", "voz", "frases.txt")


def _lock():
    for d in (None, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "dictation", "bin"),
              os.path.expanduser("~/.local/bin")):
        if d and os.path.isfile(os.path.join(d, "voz_lock.py")):
            sys.path.append(d)
        try:
            import voz_lock
            return voz_lock
        except ImportError:
            continue
    return None


def cargar_frases(path=None):
    """[(x, y)] de frases.txt (ya normalizadas). Las líneas con # o sin = se ignoran."""
    frases = []
    try:
        with open(path or frases_path(), encoding="utf-8") as f:
            for line in f:
                if "=" not in line or line.lstrip().startswith("#"):
                    continue
                x, y = line.split("=", 1)
                x, y = normalizar(x), normalizar(y)
                if x and y:
                    frases.append((x, y))
    except FileNotFoundError:
        pass
    return frases


def _modificar_frases(cambiar, path=None):
    """Lee, aplica cambiar(lineas) -> lineas y escribe de forma atómica, todo bajo el lock del archivo."""
    path = path or frases_path()
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    lk = _lock()

    def hacer():
        try:
            with open(path, encoding="utf-8") as f:
                lineas = f.read().splitlines()
            modo = os.stat(path).st_mode & 0o777
        except FileNotFoundError:
            lineas, modo = ["# Frases que le enseñaste a Lexa: lo que decís=lo que hace. Una por línea; podés editarlo."], 0o600
        texto = "\n".join(cambiar(lineas)) + "\n"
        if lk is None:
            with open(path, "w", encoding="utf-8") as f:
                f.write(texto)
        else:
            lk.escribir_unico(path, texto, modo)

    if lk is None:
        hacer()
    else:
        with lk.bloqueo(path):
            hacer()


def _es_regla_de(linea, x):
    return "=" in linea and not linea.lstrip().startswith("#") and normalizar(linea.split("=", 1)[0]) == x


def guardar_frase(x, y, path=None):
    """Guarda (o reemplaza) x=y. False si ya hay MAX_FRASES."""
    x, y = normalizar(x), normalizar(y)
    actuales = [a for a, _ in cargar_frases(path)]
    if not x or not y or (len(actuales) >= MAX_FRASES and x not in actuales):
        return False
    _modificar_frases(lambda ls: [l for l in ls if not _es_regla_de(l, x)] + [f"{x}={y}"], path)
    return True


def _buscar_frase(texto, frases):
    """(x, y) de la frase enseñada que coincide con `texto` (exacta, o parecida >= 0,9 si tiene 4+ letras), o None."""
    texto = normalizar(texto)
    mejor, puntaje = None, 0.0
    for x, y in frases:
        r = 1.0 if x == texto else (difflib.SequenceMatcher(None, texto, x).ratio() if len(x) >= 4 else 0.0)
        if r > puntaje:
            mejor, puntaje = (x, y), r
    return mejor if puntaje >= UMBRAL_FRASE else None


def olvidar_frase(texto, path=None):
    """Borra la frase enseñada que coincide con `texto`; devuelve su x, o None si no había."""
    hallada = _buscar_frase(texto, cargar_frases(path))
    if not hallada:
        return None
    _modificar_frases(lambda ls: [l for l in ls if not _es_regla_de(l, hallada[0])], path)
    return hallada[0]


_RE_ENSENAR_ES = re.compile(r"(?:cuando|si|cada vez que)(?: yo)? (?:digo|diga|dije|dijera|te digo)")
_RE_ENSENAR_EN = re.compile(r"(?:when|whenever|if)(?: i)? (?:say|said)")
_RE_OLVIDAR = re.compile(r"(?:olvida|olvidate|olvidar|olvide|borra|borrar|elimina|forget|delete|remove)"
                         r"(?: (?:la|esa|the))?(?: (?:frase|regla|phrase|rule))?(?: (?:cuando digo|when i say))?")
_RELLENO_Y = ("entonces", "then", "hace", "haz", "hacer", "do", "please", "por favor", "quiero que", "que", "to")
_PRESENTE = {"abri": "abro", "busque": "busco", "prepare": "preparo", "fui": "voy"}


def _tokens(texto_raw):
    """[(palabra normalizada, palabra original, termina_en_coma)] sin la palabra clave."""
    out = []
    for crudo in texto_raw.split():
        n = normalizar(crudo)
        coma = crudo.endswith((",", ";"))
        if not n:
            if coma and out:
                out[-1] = (*out[-1][:2], True)
            continue
        if n in LEXA_MEDIO or n in LEXA:
            continue
        out.append((n, crudo.strip(".,;:!?¿¡\"'«»()"), coma))
    return out


def _y_resuelve(y, comandos_path, correcciones_path):
    """Resolución local (sin IA ni frases enseñadas) de y: [(frase, comando)] o None."""
    global _sin_frases, ultima_fuente, ultimo_ia
    previo, _sin_frases = _sin_frases, True
    fuente = (ultima_fuente, ultimo_ia)
    try:
        _, _, status, res, texto = _procesar(y, comandos_path, correcciones_path, usar_ia=False)
    finally:
        _sin_frases = previo
        ultima_fuente, ultimo_ia = fuente
    if status != "MATCH" or not res or cobertura(texto, res) <= 0.5:
        return None
    # Lo sensible (confirmar) se puede enseñar: pregunta igual que la orden original. Lo "nunca", no.
    if any((_RE_PELIGROSO.search(c) and not _sensibles(c)) or "voz-modo-charla" in c for _, c in res):
        return None
    return res


def _presente(res, y_crudo):
    """Lo que hace la orden, en primera persona ("abro Spotify"), con las mayúsculas que dijo el usuario."""
    h = frase_hablada(res)
    if not h:
        return f"hago «{y_crudo}»"
    crudas = {normalizar(w): w.strip(".,;:!?¿¡\"'«»()") for w in y_crudo.split()}
    return " ".join(_PRESENTE.get(normalizar(w)) or crudas.get(normalizar(w), w) for w in h[len("Listo, "):].rstrip(".").split())


def _ensenar(texto_raw, comandos_path, correcciones_path):
    """(mensaje, guardada) si texto_raw enseña una frase ("cuando digo X, Y"); None si no es de este tipo."""
    toks = _tokens(texto_raw)
    palabras = " ".join(t[0] for t in toks)
    en = False
    m = _RE_ENSENAR_ES.match(palabras)
    if not m:
        m, en = _RE_ENSENAR_EN.match(palabras), True
    if not m:
        return None
    resto = toks[len(m.group(0).split()):]
    if len(resto) < 2:
        return None
    coma = next((i for i, t in enumerate(resto[:-1]) if t[2]), None)
    cortes = [coma + 1] if coma is not None else range(1, len(resto))
    primera = None
    for k in cortes:
        y_toks = resto[k:]
        sacado = True
        while sacado:  # saca "hacé", "entonces", "then"... del principio de Y
            sacado = False
            for r in sorted(_RELLENO_Y, key=len, reverse=True):
                n = len(r.split())
                if [t[0] for t in y_toks[:n]] == r.split() and len(y_toks) > n:
                    y_toks, sacado = y_toks[n:], True
                    break
        x, y = (" ".join(t[0] for t in ts) for ts in (resto[:k], y_toks))
        x_crudo, y_crudo = (" ".join(t[1] for t in ts) for ts in (resto[:k], y_toks))
        primera = primera or y_crudo
        res = _y_resuelve(y, comandos_path, correcciones_path)
        if res and x != y:
            if not guardar_frase(x, y):
                return (f"I can't keep more than {MAX_FRASES} phrases." if en
                        else f"No puedo guardar más de {MAX_FRASES} frases."), False
            if en:
                return f"Done, when you say «{x_crudo}» I'll do «{y_crudo}».", True
            return f"Listo, cuando digas «{x_crudo}» {_presente(res, y_crudo)}.", True
    if en:
        return f"I don't know how to do «{primera}» yet, so I didn't save it.", False
    return f"No sé hacer «{primera}» todavía, así que no la guardé.", False


def _olvidar(texto_raw):
    """(mensaje, borrada) si texto_raw pide olvidar una frase enseñada; None si no es de este tipo o no hay tal frase."""
    toks = _tokens(texto_raw)
    palabras = " ".join(t[0] for t in toks)
    m = _RE_OLVIDAR.match(palabras)
    n = len(m.group(0).split()) if m else 0
    if not m or len(toks) <= n:
        return None
    x_crudo = " ".join(t[1] for t in toks[n:])
    en = bool(re.match(r"(?:forget|delete|remove)", palabras))
    explicita = bool(re.search(r"\b(?:frase|regla|phrase|rule)\b", m.group(0)))
    if olvidar_frase(" ".join(t[0] for t in toks[n:])):
        return (f"Done, I forgot «{x_crudo}»." if en else f"Listo, me olvidé de «{x_crudo}»."), True
    if explicita:
        return (f"I don't have «{x_crudo}» saved." if en else f"No tengo guardada «{x_crudo}»."), False
    return None


def frases_enseniadas(texto_raw, sin_clave, comandos_path, correcciones_path):
    """Local, antes de todo lo demás: enseñar, olvidar o usar una frase enseñada.
    Devuelve (status, resueltos, texto) o None si la frase no tiene que ver."""
    if _sin_frases:
        return None
    r = _ensenar(texto_raw, comandos_path, correcciones_path) or _olvidar(texto_raw)
    if r:
        return "MATCH", [(r[0], "voz-hablar " + shlex.quote(r[0]))], r[0]
    hallada = _buscar_frase(sin_clave, cargar_frases())
    if hallada:
        res = _y_resuelve(hallada[1], comandos_path, correcciones_path)
        if res:
            return "MATCH", res, hallada[1]
    return None


# --- Lo que Lexa dice en voz alta después de ejecutar (voz-hablar) ---
NO_ENTENDI = "No entendí."
_VERBOS_ABRIR = ("abrir ", "abri ", "abre ", "abra ", "open ", "entra a ", "entrar a ", "anda a ", "ir a ", "go to ")
_RE_WS_NUM = re.compile(r"workspace = (\d+)")


def _accion(frase, comando):
    """(verbo, objeto) de una orden ya resuelta, o None si no se confirma (la búsqueda en internet habla sola)."""
    if comando.startswith(("voz-hora", "voz-clima", "loginctl ", "voz-hablar ", "voz-rutinas ", "voz-buscar ", "voz-modo-clase ", "voz-leer ", "voz-media ", "voz-editar ", "voz-agenda ", "voz-flow ", "voz-piloto ", "setsid -f voz-piloto ", "setsid -f voz-receta ", "setsid -f voz-huella ", "setsid -f voz-aprender ", "voz-escritorio ", "setsid -f voz-escritorio ", "voz-ventana ", "voz-manos escribir ", "voz-carpetas ", "voz-gmail ", "voz-sistema ", "voz-manos ", "voz-luego ", "setsid -f voz-luego ", "setsid -f voz-ojos ", "setsid -f voz-musica ", "voz-volver")):
        return None
    if comando.startswith("voz-accion mail "):
        return "preparé", "el borrador del mail"
    if comando.startswith("voz-accion documento"):
        return "abrí", "un documento nuevo"
    if _RE_FOCO_WS.search(comando):
        m = _RE_WS_NUM.search(comando)
        return ("fui", "al escritorio " + m.group(1)) if m else ("fui", "a un escritorio vacío")
    for url in re.findall(r"https?://[^\s\"']+", comando):
        q = parse_qs(urlparse(url).query)
        consulta = (q.get("search_query") or q.get("q") or [""])[0]
        if consulta:
            sitio = "youtube" if "youtube" in url else "google"
            return "busqué", f"{consulta} en {sitio}"
    objeto = frase
    for v in _VERBOS_ABRIR:
        if objeto.startswith(v):
            objeto = objeto[len(v):]
            break
    return "abrí", objeto.strip()


def _unir(items):
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " y " + items[-1]


def frase_hablada(resueltos):
    """Una sola oración para todas las órdenes ("Listo, abrí gmail y youtube."); "" si no hay nada que confirmar."""
    grupos = []  # [(verbo, [objetos])], juntando verbos seguidos iguales
    for frase, comando in resueltos:
        a = _accion(frase, comando)
        if not a or not a[1]:
            continue
        if grupos and grupos[-1][0] == a[0]:
            grupos[-1][1].append(a[1])
        else:
            grupos.append((a[0], [a[1]]))
    if not grupos:
        return ""
    return "Listo, " + _unir([f"{v} {_unir(objs)}" for v, objs in grupos]) + "."


# --- Varias ventanas en una frase: workspace vacío y pestañas juntas ---
# Workspaces libres para "abrí varias cosas": 1-5 y 8-10 tienen aplicación fija (Super+número, APPS_WS en
# ~/.config/hypr/config/variables.lua), así que se busca el primer vacío entre 6 y 7.
WS_VACIO = (6, 7)
NAVEGADORES = ("librewolf", "google-chrome-stable")
_RE_FOCO_WS = re.compile(r"hyprctl dispatch .*focus\(\{ workspace")


def abre_ventana(comando):
    # voz-manos doc-nuevo/abrir-doc cuentan para el 2+ (workspace), pero no se envuelven: no empiezan con setsid -f.
    if comando.startswith(("setsid -f voz-ojos ", "setsid -f voz-piloto ", "setsid -f voz-escritorio ", "setsid -f voz-musica ")):  # mira lo que hay en pantalla: no abre nada ni cambia de workspace
        return False
    return (comando.startswith(("setsid -f ", "voz-accion "))
            or comando.startswith(("voz-manos doc-nuevo", "voz-manos abrir-doc")))


# Pegar en una terminal ejecuta lo copiado: si la cadena abrió kitty (u otra) antes, hay que confirmar
# aunque el foco todavía no haya cambiado. El portapapeles no se lee ni va a la IA.
_RE_ABRE_TERMINAL = re.compile(
    r"(?<!\w)(?:kitty|alacritty|foot|konsole|ghostty|wezterm|xterm)(?!\w)|voz-app\s+terminal", re.I)
_CMD_PEGAR = "voz-manos tecla pegar"


def abre_terminal(comando):
    """True si el comando abre una terminal (pegar ahí podría ejecutar lo copiado)."""
    if _CMD_PEGAR in comando:
        return False
    return bool(_RE_ABRE_TERMINAL.search(comando))


def marcar_pegar_en_terminal(comandos):
    """Si pegar viene después de abrir una terminal, marca el pegado para que pida confirmación."""
    visto = False
    out = []
    for c in comandos:
        if abre_terminal(c):
            visto = True
        if c == _CMD_PEGAR or c.endswith(" " + _CMD_PEGAR):
            if visto and "VOZ_MANOS_EN_TERMINAL=" not in c:
                c = "VOZ_MANOS_EN_TERMINAL=1 " + c
        out.append(c)
    return out


def _navegador(comando):
    """(navegador, perfil, [urls]) si el comando solo abre URLs en un navegador; si no, None."""
    import shlex
    try:
        t = shlex.split(comando)
    except ValueError:
        return None
    if t[:2] != ["setsid", "-f"] or len(t) < 3 or t[2] not in NAVEGADORES:
        return None
    perfil, urls = "", []
    for x in t[3:]:
        if x.startswith("--profile-directory="):
            perfil = x
        elif x.startswith(("http://", "https://")):
            urls.append(x)
        else:
            return None
    return t[2], perfil, urls


def _juntar(nav, perfil, urls, ws, librewolf_abierto):
    """Comandos que abren todas las URLs de un navegador y perfil como pestañas de una sola ventana."""
    import shlex
    q = [shlex.quote(u) for u in dict.fromkeys(urls)]
    if nav == "google-chrome-stable":
        base = ["setsid -f google-chrome-stable"] + ([perfil.replace("=", '="', 1) + '"'] if perfil else [])
        return [" ".join(base + (["--new-window"] if ws and q else []) + q)]
    if ws and librewolf_abierto and q:
        # Ya abierto: la 1.ª en ventana nueva (acá) y el resto como pestañas de esa ventana.
        return ["setsid -f librewolf --new-window " + q[0]] + (["sleep 1; setsid -f librewolf " + " ".join(q[1:])] if q[1:] else [])
    return [" ".join(["setsid -f librewolf"] + q)]  # cerrado: arranca con una ventana y todas las pestañas


_CLASE_NAV = {"librewolf": ("librewolf",), "google-chrome-stable": ("google-chrome", "google-chrome-stable")}


_NOMBRE_NAV = {"google-chrome-stable": {"chrome", "google chrome", "el chrome"}, "librewolf": {"librewolf", "libre wolf", "el librewolf"}}


def _mueve_navegador(comandos, nav):
    """True si la misma orden manda el navegador a otro workspace y te lleva: lo que se abre va de pestaña en él."""
    import base64
    import voz_apps
    for c in comandos:
        m = re.search(r"(?:^|&&\s*)voz-ventana mover b64:([\w=-]+) \d+$", c)
        if m:
            try:
                q = base64.urlsafe_b64decode(m.group(1)).decode()
                if voz_apps.norm(q) in _NOMBRE_NAV.get(nav, set()) or voz_apps.es_navegador(q) and nav == voz_apps.navegador_exe():
                    return True
            except Exception:
                pass
    return False


def _navegador_al_frente(nav):
    """True si la ventana activa es de ese navegador (fuera de Hyprland, False)."""
    if not os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        return False
    try:
        import voz_ventanas
        return str((voz_ventanas.hypr("activewindow") or {}).get("class") or "").lower() in _CLASE_NAV.get(nav, (nav,))
    except Exception:
        return False


def para_usar_ya(comando, comandos=()):
    """Una página sola ("abrí YouTube"): ventana nueva en un workspace libre (o el que pidió), te lleva y la maximiza.
    Si es para usarla ya, no va de pestaña chiquita en la ventana que tenías. La mueve voz-abrir."""
    import shlex
    p = _navegador(comando)
    if not p or not p[2]:
        return comando
    nav, perfil, urls = p
    pedidos = [n for c in comandos for n in re.findall(r"focus\(\{ workspace = (\d+) \}\)", c)]
    # "mandá Chrome al 2 y entrá a Netflix": voz-ventana te lleva al 2, así que Netflix va ahí y no a uno libre.
    pedidos += [m.group(1) for c in comandos for m in [re.search(r"(?:^|&&\s*)voz-ventana mover \S+ (\d+)$", c)] if m]
    ws = f"--ws {pedidos[-1]} " if pedidos else ""
    if _mueve_navegador(comandos, nav) or not pedidos and _navegador_al_frente(nav):
        # Ya estás en ese navegador (Chrome en el 2 y "entrá a Netflix" abría otro workspace):
        # va de pestaña ahí mismo, sin ventana ni workspace nuevo.
        return f"setsid -f {nav} " + " ".join(shlex.quote(x) for x in ([perfil] if perfil else []) + list(dict.fromkeys(urls)))
    args = ([perfil] if perfil else []) + ["--new-window"] + list(dict.fromkeys(urls))
    return f"setsid -f voz-abrir {ws}-- {nav} " + " ".join(shlex.quote(x) for x in args)


def _en_workspace(comando, ws):
    """setsid -f X -> hyprctl exec con regla [workspace N], así la ventana cae ahí aunque cambies de escritorio."""
    if comando.startswith("voz-manos "):
        return comando
    import shlex
    pre, sep, resto = comando.partition("setsid -f ")
    if not sep or "]==]" in resto:
        return comando
    # Hyprland no busca en ~/.local/bin: los scripts voz-* van con la ruta entera.
    prog, esp, args = resto.partition(" ")
    if prog.startswith("voz-"):
        for carpeta in (os.environ.get("VOZ_DIR"), os.path.dirname(os.path.abspath(__file__))):
            if carpeta and os.access(os.path.join(carpeta, prog), os.X_OK):
                resto = os.path.join(carpeta, prog) + esp + args
                break
    return pre + "hyprctl dispatch " + shlex.quote(f"hl.dsp.exec_cmd([==[{resto}]==], {{ workspace = {ws} }})")


_RE_YT_DIRECTO = re.compile(r"voz-youtube (poner|ultimo|canal) (.+)$")


def sin_redundantes(comandos):
    """Con YouTube directo (voz-youtube) sobran "abrir YouTube" y el canal si además pidió un video de ese canal.
    La misma página pedida dos veces ("modo trabajo, activá modo trabajo") se abre una sola."""
    comandos = [c for i, c in enumerate(comandos) if "https://" not in c or c not in comandos[:i]]
    directos = [m.groups() for m in (_RE_YT_DIRECTO.search(c) for c in comandos) if m]
    if not directos:
        return list(comandos)
    con_video = {q for accion, q in directos if accion in ("poner", "ultimo")}
    fuera = []
    for c in comandos:
        m = _RE_YT_DIRECTO.search(c)
        if m and m.group(1) == "canal" and m.group(2) in con_video:
            fuera.append(c)
        elif not m and c.rstrip().endswith("librewolf https://www.youtube.com"):
            fuera.append(c)
    return [c for c in comandos if c not in fuera]


def unir_ojos(comandos):
    """"Explicame y contestá": mirar + contestar en la misma frase son un solo pedido (un panel, una voz)."""
    mirar, resp = "setsid -f voz-ojos mirar", "setsid -f voz-ojos contestar"
    if not (any(c.startswith(mirar) for c in comandos) and any(c.startswith(resp) for c in comandos)):
        return list(comandos)
    pregunta = next(c for c in comandos if c.startswith(mirar))[len(mirar):]
    out = []
    for c in comandos:
        if c.startswith(resp):
            cola = c[len(resp):].replace(" --explicar", "", 1)
            c = resp + " --explicar" + (cola or pregunta)
        if not c.startswith(mirar):
            out.append(c)
    return out


_RE_APP_ABRIR = re.compile(r"setsid -f voz-app abrir (?:--en )?(?P<x>.+)$")


def marcar_espera(comandos):
    """Si se escribe o se aprieta algo después de abrir una ventana, voz-manos espera a que aparezca: antes tipeaba al
    segundo, en la que estuviera adelante. VOZ_MANOS_ESPERA lleva el nombre de la app en base64, o 1 si no se sabe."""
    espera, out = "", []
    for c in comandos:
        if c.startswith("setsid -f ") and abre_ventana(c):
            m = _RE_APP_ABRIR.match(c)
            espera = codificar(" ".join(shlex.split(m.group("x")))) if m else "1"
        elif espera and re.match(r"(?:VOZ_MANOS_EN_TERMINAL=1 )?voz-manos (?:escribir|tecla) ", c):
            c, espera = f"VOZ_MANOS_ESPERA={espera} {c}", ""
        else:
            espera = ""
        out.append(c)
    return out


def planificar(comandos, workspaces, librewolf_abierto=True):
    """Devuelve (comandos, ws, aviso). Con 2+ comandos que abren ventanas: junta las URLs del mismo navegador y
    perfil en una ventana y, si hay un workspace vacío entre 6 y 7, va ahí y abre todo en él. Con uno solo, igual que antes."""
    comandos = marcar_espera(marcar_pegar_en_terminal(unir_ojos(sin_redundantes(comandos))))
    if not os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        return list(comandos), None, None  # fuera de Hyprland no hay workspaces ni hyprctl dispatch
    if sum(abre_ventana(c) for c in comandos) < 2:
        # "abrí YouTube y llevalo al workspace 2": la ventana todavía no existe, así que la lleva voz-abrir.
        mover = [c for c in comandos if re.fullmatch(r"voz-ventana mover - \d+", c)]
        if mover and any(_navegador(c) for c in comandos):
            n = mover[-1].rsplit(" ", 1)[1]
            comandos = [c for c in comandos if c not in mover] + [f"hyprctl dispatch 'hl.dsp.focus({{ workspace = {n} }})'"]
            return [para_usar_ya(c, comandos) for c in comandos if not c.startswith("hyprctl dispatch 'hl.dsp.focus")], None, None
        return [para_usar_ya(c, comandos) for c in comandos], None, None
    ws = aviso = None
    if not any(_RE_FOCO_WS.search(c) for c in comandos):  # si pidió un workspace, se respeta
        ocupados = {w.get("id") for w in workspaces if w.get("windows", 0) > 0}
        ws = next((n for n in WS_VACIO if n not in ocupados), None)
        if ws is None:
            aviso = "No hay workspace vacío (6-7): abro todo en el actual"

    grupos = {}
    for c in comandos:
        p = _navegador(c)
        if p:
            grupos.setdefault(p[:2], []).append(p[2])
    plan, hechos = [], set()
    for c in comandos:
        p = _navegador(c)
        if p and (len(grupos[p[:2]]) > 1 or ws is not None):  # en workspace nuevo: ventana nueva, no pestaña en la vieja
            if p[:2] not in hechos:
                hechos.add(p[:2])
                plan += _juntar(*p[:2], [u for us in grupos[p[:2]] for u in us], ws, librewolf_abierto)
        else:
            plan.append(c)

    if ws is not None:
        plan = [_en_workspace(c, ws) for c in plan]
        plan[0] = f"hyprctl dispatch 'hl.dsp.focus({{ workspace = {ws} }})' && " + plan[0]
    return plan, ws, aviso
