"""El vocabulario de la persona: apps, proyectos, contactos y palabras que la transcripción escribe mal.
Sale de ~/.config/voz/vocabulario.txt (una por línea, se edita a mano), de contactos.txt y del diccionario del dictado
(word_overrides de hyprwhspr). Sirve para tres cosas:
  apunte()    frase corta para el motor de transcripción que acepta una pista (Whisper)
  corregir()  arregla una palabra casi igual a una del vocabulario ("Bersel" -> "Vercel"), para el motor que no la acepta
  para_ia()   una línea para que la IA sepa cómo se escriben y a qué suenan
Nada de esto sale de la compu salvo como texto, junto con lo que ya se manda."""
import difflib
import json
import os
import re
import unicodedata

ARCHIVO = os.environ.get("VOZ_VOCABULARIO") or os.path.expanduser("~/.config/voz/vocabulario.txt")
CONTACTOS = os.path.expanduser("~/.config/voz/contactos.txt")
HYPRWHSPR = os.path.expanduser("~/.config/hyprwhspr/config.json")
BASE = ("Lexa", "YouTube", "Netflix", "Spotify", "Gmail", "WhatsApp", "Google Chrome", "workspace")
PARECIDO = 0.88         # medido con el registro real (550 frases): más bajo cambiaba "la Corea" por "la Cobra"
MIN_LETRAS = 5          # las cortas se parecen a cualquier cosa
MIN_PARECIDO = 7        # con menos letras solo vale sonar igual ("Bersel" = "Vercel"), no parecerse
# Palabras de relleno: nunca forman un término con la de al lado ("de YouTube" no es "YouTube").
RELLENO = set("de del en a al el la los las lo y e o u es mi tu su un una que se me te le por para con sin the to of in on and my i".split())
# Palabras comunes que suenan casi igual a un término: nunca se tocan.
COMUNES = set("""quiero quiere quieto quito vivo nuevo huevo cobro cobre cobrar cubra sobra obra martes marte martin lesa
    letra lexo clave claro cloud clase gente verse verso vencer versen perder pasado padre patio kilo kiwi quizo quiso
    hermoso hermano termes notion nación acción video vídeo viernes working works place space spot notas nota
    alexa alexia corea correa""".split())

_cache = {"mtime": None, "terminos": None}


def _plano(t):
    t = unicodedata.normalize("NFKD", str(t or "").lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def _suena(t):
    """Cómo suena, a grandes rasgos, para un oído en español: "Bersel" y "Vercel" dan lo mismo."""
    t = re.sub(r"[^a-zñ0-9 ]", "", _plano(t))
    for a, b in (("qu", "k"), ("ce", "se"), ("ci", "si"), ("ck", "k"), ("c", "k"), ("v", "b"), ("z", "s"), ("ll", "y"),
                 ("h", ""), ("x", "ks"), ("w", "gu"), ("ph", "f"), ("y", "i")):
        t = t.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", t)


def _leer():
    try:
        mtime = os.path.getmtime(ARCHIVO)
    except OSError:
        mtime = 0
    if _cache["terminos"] is not None and _cache["mtime"] == mtime:
        return _cache["terminos"]
    vistos, lista = set(), []

    def sumar(t):
        t = " ".join(str(t).split())
        if t and not t.startswith(("#", "_")) and _plano(t) not in vistos and len(t) <= 40:
            vistos.add(_plano(t))
            lista.append(t)
    try:
        with open(ARCHIVO, encoding="utf-8") as f:
            for linea in f:
                sumar(linea.split("#")[0])
    except OSError:
        pass
    for t in BASE:
        sumar(t)
    try:
        with open(CONTACTOS, encoding="utf-8") as f:
            for linea in f:
                if not linea.startswith("#"):
                    sumar(re.split(r"[|=<]", linea)[0])
    except OSError:
        pass
    try:
        with open(HYPRWHSPR, encoding="utf-8") as f:
            for t in (json.load(f).get("word_overrides") or {}).values():
                sumar(t)
    except (OSError, ValueError, AttributeError):
        pass
    _cache.update(mtime=mtime, terminos=lista)
    return lista


def terminos():
    return list(_leer())


def apunte(maximo=600):
    """Pista para Whisper: los términos, hasta `maximo` caracteres."""
    salida = ""
    for t in _leer():
        if len(salida) + len(t) + 2 > maximo:
            break
        salida += (", " if salida else "") + t
    return salida


def para_ia(maximo=700):
    lista = apunte(maximo)
    return (f"\nVocabulario de la persona (apps, proyectos, nombres). Si en lo transcripto hay una palabra rara que suena "
            f"parecido a una de estas, es esta: {lista}.") if lista else ""


def corregir(texto):
    """Cambia la palabra (o el par de palabras) que suena casi igual a un término y no es una palabra común."""
    lista = _leer()
    if not texto or not lista:
        return texto
    claves = {}
    for t in lista:
        if len(_suena(t).replace(" ", "")) >= MIN_LETRAS:
            claves.setdefault(_suena(t).replace(" ", ""), t)
    exactos = {_plano(t) for t in lista}
    partes = re.findall(r"\w+|\W+", texto)
    idx = [i for i, p in enumerate(partes) if re.match(r"\w", p)]
    salida, k = list(partes), 0
    while k < len(idx):
        hecho = False
        for n in (2, 1):
            if k + n > len(idx):
                continue
            grupo = [partes[i] for i in idx[k:k + n]]
            junto = _plano(" ".join(grupo))
            # entre las palabras del par solo puede haber un espacio: "Vercel. Lexa" no es un término
            if n == 2 and (salida[idx[k] + 1:idx[k + 1]] != [" "] or any(_plano(g) in RELLENO | exactos for g in grupo)):
                continue
            if junto in exactos or any(_plano(g) in COMUNES for g in grupo) and n == 1:
                continue
            clave = _suena(junto).replace(" ", "")
            if len(clave) < MIN_LETRAS:
                continue
            mejor = max(claves, key=lambda c: difflib.SequenceMatcher(None, clave, c).ratio(), default=None)
            if mejor is None or clave != mejor and (
                    len(clave) < MIN_PARECIDO or difflib.SequenceMatcher(None, clave, mejor).ratio() < PARECIDO):
                continue
            if n == 1 and _plano(claves[mejor]) == junto:
                continue
            salida[idx[k]] = claves[mejor]
            for i in range(idx[k] + 1, idx[k + n - 1] + 1):
                salida[i] = ""
            k += n
            hecho = True
            break
        if not hecho:
            k += 1
    return "".join(salida)
