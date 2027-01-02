"""Números a palabras en español, para decirlos en voz alta. La voz de xAI lee "1896" o "250 dólares" en inglés aunque se
le pida español (medido el 17/12/2026); con el número escrito en palabras lo dice bien. 0 tokens."""
import re
import unicodedata

_U = ("cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciséis diecisiete dieciocho "
      "diecinueve veinte veintiuno veintidós veintitrés veinticuatro veinticinco veintiséis veintisiete veintiocho veintinueve").split()
_D = " . . treinta cuarenta cincuenta sesenta setenta ochenta noventa".split(" ")[1:]
_D = {i + 1: d for i, d in enumerate(_D) if d != "."}
_C = (" ciento doscientos trescientos cuatrocientos quinientos seiscientos setecientos ochocientos novecientos").split(" ")
_MESES = " enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split(" ")
_ORD = " primer segund tercer cuart quint sext séptim octav noven décim".split(" ")
_MONEDAS = {"US$": "dólar", "U$S": "dólar", "USD": "dólar", "$": "dólar", "€": "euro", "EUR": "euro", "£": "libra", "ARS": "peso"}
_UNIDADES = {"km/h": "kilómetros por hora", "mph": "millas por hora", "km": "kilómetros", "kg": "kilos", "cm": "centímetros",
             "mm": "milímetros", "m": "metros", "g": "gramos", "ml": "mililitros", "gb": "gigas", "mb": "megas", "tb": "teras",
             "°c": "grados", "ºc": "grados", "°f": "grados Fahrenheit", "ºf": "grados Fahrenheit", "min": "minutos", "hs": "horas", "h": "horas"}
# Terminan en -a y son masculinas, o no terminan en -a y son femeninas.
_MASC = set("dia dias mapa mapas problema problemas programa programas sistema sistemas tema temas idioma idiomas planeta planetas "
            "clima climas a para hasta era ya ahora".split())
_FEM = set("vez veces noche noches tarde tardes mujer mujeres canciones cancion reuniones reunion opciones opcion clases clase "
           "calles calle partes parte series serie ciudades ciudad veces redes red luces imagenes imagen paginas sesiones sesion "
           "versiones version habitaciones ediciones llaves nubes claves clave".split())


def _menor_mil(n):
    if n == 100:
        return "cien"
    c, r = divmod(n, 100)
    partes = [_C[c]] if c else []
    if r and r < 30:
        partes.append(_U[r])
    elif r:
        d, u = divmod(r, 10)
        partes.append(_D[d] + (f" y {_U[u]}" if u else ""))
    return " ".join(partes)


def _apocope(t):
    """veintiuno -> veintiún, uno -> un: delante de un sustantivo masculino o de mil."""
    return re.sub(r"uno$", "un", re.sub(r"veintiuno$", "veintiún", t))


def _femenino(t):
    return re.sub(r"cientos\b", "cientas", re.sub(r"quinientos\b", "quinientas", re.sub(r"uno$", "una", t)))


def cardinal(n):
    if n < 0:
        return "menos " + cardinal(-n)
    if n == 0:
        return "cero"
    if n >= 10 ** 12:
        return " ".join(_U[int(c)] for c in str(n))
    partes = []
    millones, resto = divmod(n, 10 ** 6)
    if millones:
        partes.append("un millón" if millones == 1 else _apocope(cardinal(millones)) + " millones")
    miles, resto = divmod(resto, 1000)
    if miles:
        partes.append("mil" if miles == 1 else _apocope(_menor_mil(miles)) + " mil")
    if resto:
        partes.append(_menor_mil(resto))
    return " ".join(partes)


def _cifras(s):
    return " ".join(_U[int(c)] for c in s)


def _numero(s):
    """'1.250', '1,250', '3,5', '3.14', '007' -> palabras."""
    if re.fullmatch(r"\d{1,3}(?:([.,])\d{3})(?:\1\d{3})*", s):
        return cardinal(int(re.sub(r"[.,]", "", s)))
    m = re.fullmatch(r"(\d{1,3}(?:\.\d{3})+|\d{1,3}(?:,\d{3})+|\d+)(?:[.,](\d+))?", s)
    if not m:
        return _cifras(re.sub(r"\D", "", s))
    entero, dec = re.sub(r"[.,]", "", m.group(1)), m.group(2)
    if not dec and (len(entero) > 9 or len(entero) > 1 and entero[0] == "0"):
        return _cifras(entero)
    t = cardinal(int(entero))
    if dec:
        t += " coma " + (_cifras(dec) if dec[0] == "0" or len(dec) > 2 else cardinal(int(dec)))
    return t


def _plano(w):
    return "".join(c for c in unicodedata.normalize("NFD", w.lower()) if not unicodedata.combining(c))


def _concordar(t, sigue):
    """El número según la palabra que sigue: "veintiún años", "doscientas personas", "una hora"."""
    w = _plano(sigue or "")
    if not w:
        return t
    if w in _FEM or (re.search(r"as?$", w) and w not in _MASC and len(w) > 3):
        return _femenino(t)
    if w in _MASC or re.search(r"(?:s|o|on|mil)$", w):
        return _apocope(t)
    return t


def _plata(m):
    moneda = _MONEDAS[(m.group("a") or m.group("b")).upper()]
    s, escala = m.group("n") or m.group("n2"), m.group("esc") or ""
    fem = moneda == "libra"
    plural = moneda + ("es" if moneda[-1] == "r" else "s")
    plural = "dólares" if moneda == "dólar" else plural
    if escala:
        return f"{_apocope(_numero(s))} {escala} {'' if escala == 'mil' else 'de '}{plural}"
    c = re.fullmatch(r"(.+)[.,](\d{2})", s)
    entero = c.group(1) if c else s
    v = int(re.sub(r"[.,]", "", entero))
    t = cardinal(v)
    t = (_femenino(t) if fem else _apocope(t)) + (" de" if v and v % 10 ** 6 == 0 else "") + " " + (moneda if v == 1 else plural)
    if c and int(c.group(2)):
        t += " con " + _apocope(cardinal(int(c.group(2))))
    return t


def _hora(m):
    h, mi = int(m.group(1)), int(m.group(2))
    if h > 23 or mi > 59:
        return m.group(0)
    hh = _femenino(cardinal(h))
    t = hh if mi == 0 else f"{hh} y {'cuarto' if mi == 15 and h <= 12 else 'media' if mi == 30 and h <= 12 else cardinal(mi)}"
    suf = (m.group(3) or "").lower().replace(".", "").replace(" ", "")
    return t + (" de la mañana" if suf == "am" else (" de la tarde" if h == 12 or h < 8 else " de la noche") if suf == "pm" else "")


def _fecha(m):
    d, mes, a = int(m.group(1)), int(m.group(2)), m.group(3)
    if not (1 <= d <= 31 and 1 <= mes <= 12):
        return m.group(0)
    return f"{'primero' if d == 1 else cardinal(d)} de {_MESES[mes]} de {cardinal(int(a))}"


_N = r"\d+(?:[.,]\d+)*"
_MON = r"US\$|U\$S|\$|€|£"


def en_palabras(texto):
    """El texto con todos los números escritos en palabras. Sin números, queda igual."""
    if not re.search(r"\d", texto or ""):
        return texto
    t = re.sub(r"\(?\b\d{3}\)?[-. ]\d{3}[-. ]\d{4}\b", lambda m: ", ".join(map(_cifras, re.findall(r"\d+", m.group(0)))), texto)  # teléfono
    t = re.sub(r"\b([13])er\b", lambda m: _ORD[int(m.group(1))], t)
    t = re.sub(r"\b(\d{4})-(\d{2})-(\d{2})\b", lambda m: f"{m.group(3)}/{m.group(2)}/{m.group(1)}", t)
    t = re.sub(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", _fecha, t)
    t = re.sub(r"\b(\d{1,2}):(\d{2})(?::\d{2})?(?:\s*([ap]\.?\s?m\b\.?))?(?:\s*hs?\b)?", _hora, t, flags=re.I)
    t = re.sub(r"\b(\d{1,2})\s*([ap])\.?\s?m\b(?:\.(?=\s+[a-zñ]))?", lambda m: _hora(re.match(r"(\d+):(\d+)(.*)", f"{m.group(1)}:00{m.group(2)}m")), t, flags=re.I)
    t = re.sub(rf"(?:(?P<a>{_MON})\s?(?P<n>{_N})|(?P<n2>{_N})\s?(?P<b>{_MON}|USD\b|EUR\b|ARS\b))(?:\s+(?P<esc>mil(?:lones|lón)?)\b)?"
               r"(?:\s+(?:de\s+)?(?:d[oó]lares|euros|pesos|libras)\b)?", _plata, t)
    t = re.sub(rf"({_N})\s?%", lambda m: _numero(m.group(1)) + " por ciento", t)
    t = re.sub(r"\b(\d{1,2})(?:(?:°|º)(?!\s?[CF]\b)|(?:er|ro|do|to|mo|vo|no)\b)", lambda m: _ordinal(int(m.group(1)), "o"), t)
    t = re.sub(r"\b(\d{1,2})(?:ª|(?:ra|da|ta|ma|va|na)\b)", lambda m: _ordinal(int(m.group(1)), "a"), t)
    t = re.sub(rf"({_N})\s?(km/h|mph|km|kg|cm|mm|ml|gb|mb|tb|[°º][cf]|min|hs|[mgh])\b", lambda m: (
        _concordar(_numero(m.group(1)), _UNIDADES[m.group(2).lower()].split()[0]) + " " + _UNIDADES[m.group(2).lower()]), t, flags=re.I)
    t = re.sub(r"(\d)\s?[-–]\s?(?=\d)", r"\1 a ", t)
    t = re.sub(r"(?<![\w.,])-(?=\d)", "menos ", t)
    t = re.sub(r"(?<=[^\W\d_])-?(?=\d)", " ", t)          # "M4", "GPT-5"
    t = re.sub(r"(?<=\d)(?=[^\W\d_])", " ", t)            # "4K"
    t = re.sub(rf"({_N})(?=(?:\s+([^\W\d_]+))?)", lambda m: _concordar(_numero(m.group(1)), m.group(2)), t)
    return t


def _ordinal(n, genero):
    if not 1 <= n <= 10:
        return cardinal(n)
    return _ORD[n] + genero
