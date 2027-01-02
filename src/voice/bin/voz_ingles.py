"""Órdenes en inglés que las reglas de siempre no entienden, o entienden al revés ("turn the volume down"). Sin IA (0 USD).

pedidos(texto, resto) -> [(frase, comando), ...] o None. Los comandos son los mismos que usan las órdenes en español. Lo que
esta tabla no conoce sigue por comandos.txt y después por la IA. resto(parte) resuelve la parte de una frase con dos órdenes
que no está acá ("open Spotify and turn the volume down").

cuando(texto, ahora) -> qué día y a qué hora dice una frase en inglés, y el título sin eso. Lo usan voz-agenda y voz-flow.
Solo se usa si hablaron en inglés (voz_idioma): en español no interviene.
"""
import base64
import datetime
import os
import re
import shlex
import unicodedata
from urllib.parse import quote_plus

MAX_ORDENES = 5

# ------------------------------------------------------------------ números y duraciones

_NUM = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
                                   "sixteen seventeen eighteen nineteen".split())}
_NUM.update({w: n for n, w in zip(range(20, 100, 10), "twenty thirty forty fifty sixty seventy eighty ninety".split())})
_PAL = "(?:" + "|".join(sorted(_NUM, key=len, reverse=True)) + ")"
_N = rf"(?:\d[\d,]*(?:\.\d+)?|(?:a\s+)?(?:{_PAL}|hundred|thousand)(?:[\s-]+(?:and\s+)?(?:{_PAL}|hundred|thousand))*\b)"
_U = r"(?:hours?|hrs?|minutes?|mins?|seconds?|secs?)\b"
_DUR = (rf"(?:half\s+(?:an?\s+)?(?:hour|minute)|(?:a\s+)?quarter\s+of\s+an\s+hour|three\s+quarters\s+of\s+an\s+hour|"
        rf"(?:{_N}|an?)\s+and\s+a\s+half\s+{_U}|(?:{_N}|an?)[\s-]*{_U}(?:\s+and\s+a\s+half\b|\s+(?:and\s+)?{_N}[\s-]*{_U})?)")


def numero(dicho):
    """"twenty five", "a hundred and fifty", "1,500" o "2.5" -> número; None si no es uno."""
    s = (dicho or "").lower().replace(",", "").strip()
    if re.fullmatch(r"\d+(?:\.\d+)?", s):
        return float(s) if "." in s else int(s)
    total = parcial = 0
    visto = False
    palabras = re.split(r"[\s-]+", s)
    if palabras in (["a"], ["an"]):
        return 1
    for i, w in enumerate(palabras):
        if w == "and" and visto and i + 1 < len(palabras):
            continue
        if w == "a" and palabras[i + 1:i + 2] in (["hundred"], ["thousand"]):
            continue
        if w == "hundred":
            parcial = (parcial or 1) * 100
        elif w == "thousand":
            total, parcial = total + (parcial or 1) * 1000, 0
        elif w in _NUM or w.isdigit():
            parcial += _NUM[w] if w in _NUM else int(w)
        else:
            return None
        visto = True
    return total + parcial if visto else None


def _paso(unidad):
    return {"h": 3600, "m": 60, "s": 1}[unidad[0].lower()]


def segundos(dicho):
    """"an hour and a half", "10-minute", "1 hour and 20 minutes" -> segundos; None si no es una duración."""
    t = " ".join(re.sub(r"(?<=\w)-(?=\w)", " ", (dicho or "").lower()).split())
    fijas = {"half hour": 1800, "half an hour": 1800, "half a hour": 1800, "half minute": 30, "half a minute": 30,
             "quarter of an hour": 900, "a quarter of an hour": 900, "three quarters of an hour": 2700}
    if t in fijas:
        return fijas[t]
    m = re.fullmatch(rf"({_N}|an?)\s+and\s+a\s+half\s+({_U})", t)
    if m and numero(m[1]) is not None:
        return int((numero(m[1]) + 0.5) * _paso(m[2]))
    m = re.fullmatch(rf"({_N}|an?)\s*({_U})(?:(\s+and\s+a\s+half)|\s+(?:and\s+)?({_N})\s*({_U}))?", t)
    if not m or numero(m[1]) is None:
        return None
    s = numero(m[1]) * _paso(m[2]) + (_paso(m[2]) / 2 if m[3] else 0)
    return int(s + (numero(m[4]) * _paso(m[5]) if m[4] else 0))


# ------------------------------------------------------------------ día y hora

DIAS = "monday tuesday wednesday thursday friday saturday sunday".split()
MESES = "january february march april may june july august september october november december".split()
_DIAS_ES = "lunes martes miércoles jueves viernes sábado domingo".split()
_MESES_ES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
_DOW = "(?:" + "|".join(DIAS) + ")"
_MES = "(?:" + "|".join(MESES) + r"|(?:jan|feb|mar|apr|jun|jul|aug|sept?|oct|nov|dec)\b\.?)"
_ORD = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10,
        "eleventh": 11, "twelfth": 12, "thirteenth": 13, "fourteenth": 14, "fifteenth": 15, "sixteenth": 16, "seventeenth": 17,
        "eighteenth": 18, "nineteenth": 19, "twentieth": 20, "thirtieth": 30, "thirty first": 31, "thirty-first": 31}
_ORD.update({f"twenty{s}{w}": 20 + n for w, n in list(_ORD.items())[:9] for s in (" ", "-")})
_OD = "(?:" + "|".join(sorted(_ORD, key=len, reverse=True)) + r"|\d{1,2}(?:st|nd|rd|th))"
_HP = "(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
_AP = r"(?:[ap]\.?\s?m\b\.?)"
_MIN = r"(?:oh[\s-](?:one|two|three|four|five|six|seven|eight|nine)|(?:twenty|thirty|forty|fifty)[\s-](?:one|two|three|four|five|six|seven|eight|nine)|ten|fifteen|twenty|thirty|forty|fifty)"


def _hora_re(s=""):
    """Una hora dicha. Un número suelto ("5") no alcanza: hace falta "at", am/pm, minutos u o'clock (lo mira _hora)."""
    return (rf"(?:(?P<fr{s}>half|(?:a\s+)?quarter|{_N}(?:\s+minutes?)?)\s+(?P<pt{s}>past|after|to|till|before)\s+)?"
            rf"(?P<h{s}>\d{{1,2}}|{_HP})(?:\s?[:.]\s?(?P<m{s}>[0-5]\d)(?!\d)|[\s-](?P<mp{s}>{_MIN})(?![\s-]*{_U})\b)?(?P<oc{s}>\s*o['’]?\s?clock\b)?"
            rf"(?:\s*(?P<ap{s}>{_AP}))?")


_DOCE = r"(?:noon|midday|midnight)"
_RE_RANGO = re.compile(rf"\b(?:(?:from|between)\s+)?{_hora_re('1')}\s*(?:-|–|to|until|till|and)\s*{_hora_re('2')}(?!\w)", re.I)
_RE_HORA = re.compile(rf"(?:\b(?P<at>at|by|around|about|before|after|until|till|for|to|@)\s+)?(?<![\w:./$#-])(?:(?P<doce>{_DOCE})\b|{_hora_re()}(?!\w))", re.I)
_RE_MOMENTO = re.compile(r"\b(?:in\s+the\s+(morning|afternoon|evening)|at\s+(night)|this\s+(morning|afternoon|evening)|(tonight)|"
                         rf"(?:(?<=tomorrow\s)|(?<=today\s)|(?<=day\s))(morning|afternoon|evening|night))\b", re.I)
_MOMENTO_HORA = {"morning": 9, "afternoon": 15, "evening": 20, "night": 20}
_RE_CADA = re.compile(rf"\b(?:every|each)\s+(?P<c>(?:other\s+)?(?:day|morning|evening|night|weekday|week|month|year|{_DOW}))\b|\b(?:on\s+)?(?P<l>{_DOW})s\b", re.I)


def _a24(h, momento):
    """Hora de 24 h. Sin aclarar, de 1 a 7 es la tarde: la misma regla que en español."""
    if momento in ("a", "morning"):
        return 0 if h == 12 else h
    if momento in ("p", "afternoon"):
        return h + 12 if h < 12 else h
    if momento in ("evening", "night"):
        return 0 if h == 12 else h + 12 if 4 <= h < 12 else h
    return h + 12 if 1 <= h <= 7 else h


def _hora(m, s="", suelta=False):
    """(hora, minuto, "a"/"p"/"") de lo que encontró _hora_re, o None si es un número cualquiera."""
    g = m.groupdict()
    h = int(g["h" + s]) if g["h" + s].isdigit() else _NUM[g["h" + s].lower()]
    mi = int(g["m" + s] or 0)
    if g["mp" + s]:
        mi = numero(re.sub(r"^oh[\s-]", "", g["mp" + s].lower()))
    ap = (g["ap" + s] or "")[:1].lower()
    if g["fr" + s]:
        f = re.sub(r"\s+minutes?$", "", g["fr" + s].lower())
        f = 30 if f == "half" else 15 if "quarter" in f else numero(f)
        if f is None or not 0 < f < 60:
            return None
        mi = f
        if g["pt" + s].lower() in ("to", "till", "before"):
            h, mi = (h - 1 or 12), 60 - f
    if h > 23 or mi > 59 or ap and not 1 <= h <= 12:
        return None
    if not (suelta or ap or g["m" + s] or g["fr" + s] or g["oc" + s]):
        return None
    return h, mi, ap


def _tapar(t, m):
    return t[:m.start()] + " " * (m.end() - m.start()) + t[m.end():]


def cuando(texto, ahora=None):
    """Lo que dice de fecha una frase en inglés:
    titulo (la frase sin la fecha, con sus mayúsculas), dia (date), hora ((h, min) en 24 h), aclaro (dijo am/pm o momento del
    día), dicha (la hora sin pasar a 24 h, "9:30"), en_seg ("in 10 minutes"), dur (minutos), antes (minutos de aviso),
    todo_el_dia, cada (texto en español de lo que se repite), momento, nexo ("to" en "remind me to call…")."""
    ahora = ahora or datetime.datetime.now().astimezone()
    hoy = ahora.date()
    t = " " + " ".join((texto or "").replace("’", "'").split()) + " "
    r = {"dia": None, "hora": None, "aclaro": False, "dicha": "", "en_seg": None, "dur": None, "antes": None, "todo_el_dia": False,
         "cada": "", "momento": "", "nexo": ""}

    m = re.search(rf"[\s,]*\b(?:and\s+)?(?:remind|alert|notify|warn)\s+me\s+(?P<d>{_DUR})\s+(?:before(?:hand)?|early|earlier|ahead|in\s+advance)\b", t, re.I)
    if m and segundos(m["d"]):
        r["antes"], t = segundos(m["d"]) // 60, _tapar(t, m)
    m = re.search(r"\ball[\s-]day\b", t, re.I)
    if m:
        r["todo_el_dia"], t = True, _tapar(t, m)
    m = _RE_CADA.search(t)
    if m:
        c = (m["c"] or m["l"]).lower()
        otro = c.startswith("other ")
        c = c.replace("other ", "")
        if not otro:
            r["cada"] = (f"todos los {_DIAS_ES[DIAS.index(c)]}" if c in DIAS else "todos los dias" if c in ("day", "morning", "evening", "night")
                         else {"weekday": "de lunes a viernes", "week": "todas las semanas", "month": "todos los meses", "year": "todos los años"}[c])
            r["momento"] = c if c in _MOMENTO_HORA else ""
            t = _tapar(t, m)

    # En cuánto: "in 10 minutes", "in two days", "a week from now"
    m = re.search(rf"\b(?:in|within)\s+(?P<d>{_DUR})(?:\s+from\s+now)?(?!\w)|\b(?P<d2>{_DUR})\s+from\s+now\b", t, re.I)
    if m and segundos(m["d"] or m["d2"]):
        r["en_seg"], t = segundos(m["d"] or m["d2"]), _tapar(t, m)
    m = re.search(rf"\b(?:in\s+(?P<n>{_N}|an?|a\s+couple\s+of)\s+(?P<u>days?|weeks?|months?)|(?P<n2>{_N}|a)\s+(?P<u2>days?|weeks?)\s+from\s+(?:now|today))\b", t, re.I)
    if m:
        n = 2 if "couple" in (m["n"] or "") else int(numero(m["n"] or m["n2"]) or 0)
        u = (m["u"] or m["u2"]).lower()[0]
        if n and n < 400:
            r["dia"] = hoy + datetime.timedelta(days=n * {"d": 1, "w": 7, "m": 30}[u])
            t = _tapar(t, m)

    # Cuánto dura: "for an hour"
    m = re.search(rf"\bfor\s+(?P<d>{_DUR})(?!\w)", t, re.I)
    if m and segundos(m["d"]):
        r["dur"], t = max(1, segundos(m["d"]) // 60), _tapar(t, m)

    momento = ""
    m = _RE_MOMENTO.search(t)
    if m:
        momento = next(g for g in m.groups() if g).lower()
        if m.group(3) or m.group(4):
            r["dia"] = hoy
        momento = "night" if momento == "tonight" else momento
        t = _tapar(t, m)
    else:
        m = re.search(rf"(?P<d>\b{_DOW})\s+(?P<m>morning|afternoon|evening|night)\b", t, re.I)
        if m:
            momento, t = m["m"].lower(), t[:m.end("d")] + " " * (m.end() - m.end("d")) + t[m.end():]
    momento = momento or r["momento"]

    # La fecha con número va antes que la hora: en "January 5 at 3" el 5 no es una hora.
    def _fecha(mes, dia, anio=None):
        try:
            d = datetime.date(anio or hoy.year, mes, dia)
            return d if anio or d >= hoy else datetime.date(hoy.year + 1, mes, dia)
        except ValueError:
            return None

    m = re.search(rf"\b(?:on\s+)?(?:{_DOW},?\s+)?(?:the\s+)?(?:(?P<mes>{_MES})\s+(?:the\s+)?(?P<n>{_OD}|\d{{1,2}})(?![\d:]|\s*{_AP})(?:,?\s+(?P<a>20\d\d))?|"
                  rf"(?P<n2>{_OD}|\d{{1,2}})\s+(?:of\s+)?(?P<mes2>{_MES}))(?!\w)", t, re.I)
    if m:
        pal, n = (m["mes"] or m["mes2"]).lower().strip("."), (m["n"] or m["n2"]).lower()
        d = _fecha(next(i for i, x in enumerate(MESES, 1) if x.startswith(pal[:3])), _ORD.get(n) or int(re.sub(r"\D", "", n)), int(m["a"]) if m["a"] else None)
        if d:
            r["dia"], t = d, _tapar(t, m)
    if not m:
        m = re.search(r"\b(?:on\s+)?(?P<m>1[0-2]|0?[1-9])/(?P<d>3[01]|[12]\d|0?[1-9])(?:/(?P<a>20\d\d))?\b", t)
        d = m and _fecha(int(m["m"]), int(m["d"]), int(m["a"]) if m["a"] else None)
        if d:
            r["dia"], t = d, _tapar(t, m)
    if r["dia"] is None:
        m = re.search(rf"\b(?:on\s+)?(?:{_DOW}\s+)?the\s+(?P<n>\d{{1,2}}(?:st|nd|rd|th)|{_OD})\b(?!\s+(?:one|of|time|half|quarter|floor|page|chapter|part|draft|version|week|day|month|call|meeting|round))", t, re.I)
        if m:
            n = _ORD.get(m["n"].lower()) or int(re.sub(r"\D", "", m["n"]) or 0)
            a, me = hoy.year, hoy.month
            for _ in range(13):
                try:
                    d = datetime.date(a, me, n)
                    if d >= hoy:
                        r["dia"], t = d, _tapar(t, m)
                        break
                except ValueError:
                    pass
                a, me = (a + 1, 1) if me == 12 else (a, me + 1)

    # La hora
    m = _RE_RANGO.search(t)
    if m and (m["ap1"] or m["ap2"] or m["m1"] or m["m2"] or re.match(r"(?:from|between)\b", m.group(0), re.I)):
        a, b = _hora(m, "1", True), _hora(m, "2", True)
        if a and b:
            h2 = _a24(b[0], b[2] or momento)
            # "from 3 to 4 pm": el pm vale para las dos; "from 11 to 1 pm", no.
            h1 = _a24(a[0], a[2] or momento or (b[2] if b[2] and a[0] % 12 <= b[0] % 12 else ""))
            r["hora"], r["aclaro"] = (h1, a[1]), bool(a[2] or b[2] or momento)
            r["dicha"] = f"{h1}:{a[1]:02d}"
            r["dur"] = ((h2 * 60 + b[1]) - (h1 * 60 + a[1])) % 1440 or 60
            t = _tapar(t, m)
    if r["hora"] is None:
        for m in _RE_HORA.finditer(t):
            at = (m["at"] or "").lower()
            if m["doce"]:
                r["hora"], r["aclaro"], r["dicha"] = ((0, 0) if m["doce"].lower() == "midnight" else (12, 0)), True, "12:00"
                t = _tapar(t, m)
                break
            x = _hora(m, suelta=at in ("at", "by", "around", "@"))
            if x:
                h, mi, ap = x
                r["hora"], r["aclaro"] = (_a24(h, ap or momento), mi), bool(ap or momento or h > 12 or h == 0)
                r["dicha"] = f"{h}:{mi:02d}"
                t = _tapar(t, m)
                break
    r["momento"] = momento

    # El día
    m = re.search(r"\b(?:the\s+)?day\s+after\s+tomorrow\b", t, re.I)
    if m:
        r["dia"], t = hoy + datetime.timedelta(days=2), _tapar(t, m)
    for palabra, n in (("tomorrow", 1), ("today", 0)):
        m = re.search(rf"\b(?:later\s+|first\s+thing\s+)?{palabra}\b(?!'s)", t, re.I)
        if m and r["dia"] is None:
            r["dia"], t = hoy + datetime.timedelta(days=n), _tapar(t, m)
    m = re.search(rf"\b(?:(?:on|by|this|next|this\s+coming|the\s+following)\s+)*(?P<d>{_DOW})\b(?!'s)", t, re.I)
    if m and r["dia"] is None and not r["cada"]:
        n = (DIAS.index(m["d"].lower()) - hoy.weekday()) % 7
        pasada = r["hora"] and r["hora"] <= (ahora.hour, ahora.minute)
        r["dia"] = hoy + datetime.timedelta(days=7 if n == 0 and (pasada or re.search(r"\bnext\b", m.group(0), re.I)) else n)
        t = _tapar(t, m)
    m = re.search(r"\b(?:(?:on|by|this|over\s+the)\s+)*(?:the\s+)?weekend\b", t, re.I)
    if m and r["dia"] is None and re.search(r"\b(?:this|the)\b", m.group(0), re.I):
        r["dia"], t = hoy + datetime.timedelta(days=(5 - hoy.weekday()) % 7), _tapar(t, m)
    m = re.search(r"\bnext\s+week\b", t, re.I)
    if m and r["dia"] is None:
        r["dia"], t = hoy + datetime.timedelta(days=7 - hoy.weekday()), _tapar(t, m)

    # "dinner at 8" es a la noche.
    if r["hora"] and not r["aclaro"] and 8 <= r["hora"][0] <= 11 and re.search(r"\b(?:dinner|drinks|party|concert|movie|show)\b", t, re.I):
        r["hora"] = (r["hora"][0] + 12, r["hora"][1])
    titulo = " ".join(t.split()).lstrip(" ,;:")
    m = re.match(r"(?:to|about|that)\b", titulo, re.I)
    r["nexo"] = m.group(0).lower() if m else ""
    antes = None
    while antes != titulo:
        antes = titulo
        titulo = re.sub(r"[\s,;:.!?-]+$|\s+(?:on|at|by|for|to|in|from|until|till|this|and|around|starting|scheduled)$", "", titulo, flags=re.I)
        titulo = re.sub(r"^[\s,;:.!?-]+|^(?:on|at|by|for|and|to|that|about)\s+(?=\S)", "", titulo, flags=re.I)
    r["titulo"] = "" if re.fullmatch(r"(?:on|at|by|for|to|in|from|until|till|and|this|the)?", titulo, re.I) else titulo
    return r


def como_fecha(dicho, ahora=None):
    """"Friday at 10", "10" o "5 pm" con la preposición que le falta ("at 10"); "" si hay algo más que un día o una hora."""
    s = re.sub(r"^(?:(?:to|until|till|for|on|at)\s+)+", "", (dicho or "").strip(" .,?!"), flags=re.I)
    for t in (f"on {s}", f"at {s}"):
        c = cuando(t, ahora)
        if s and not c["titulo"] and (c["dia"] or c["hora"] or c["en_seg"] or c["momento"]):
            return t
    return ""


def partir_mover(texto, ahora=None):
    """"Dentist on Monday to Friday at 10" -> ("Dentist on Monday", "on Friday at 10"). Sin destino, ("...", "")."""
    t = " ".join((texto or "").replace("’", "'").split())
    for m in re.finditer(r"\s+(?:to|until|till|for)\s+", t, re.I):
        c = como_fecha(t[m.end():], ahora)
        if c:
            return t[:m.start()], c
    return t, ""


def cual_evento(texto, ahora=None):
    """De qué evento habla: (título para buscar, día o None, hora o None). "Monday's meeting" -> ("meeting", lunes, None)."""
    t = re.sub(rf"\b(today|tomorrow|{_DOW})'s\s+(.+)", r"\2 on \1", _sin_articulo(texto or ""), flags=re.I)
    t = re.sub(r"\bon\s+(?=today|tomorrow)", "", re.sub(r"\bfrom\s+", "on ", t, flags=re.I), flags=re.I)
    c = cuando(t, ahora)
    return _sin_articulo(c["titulo"]), c["dia"], c["hora"]


def a_vos(texto):
    """"call my mom" -> "call your mom": lo que dijo la persona, dicho por Lexa."""
    cambio = {"my": "your", "mine": "yours", "me": "you", "i": "you", "myself": "yourself", "i'm": "you're", "i've": "you've", "i'll": "you'll", "our": "your", "we": "you"}
    return re.sub(r"\b(?:my|mine|me|myself|i'm|i've|i'll|i|our|we)\b", lambda m: cambio[m.group(0).lower()], texto or "", flags=re.I)


def en_espaniol(c):
    """El "cuándo" de cuando() como lo entienden los analizadores en español: "el 8 de enero a las 17:30"."""
    p = []
    if c["cada"]:
        p.append(c["cada"])
    elif c["dia"]:
        p.append(f"el {c['dia'].day} de {_MESES_ES[c['dia'].month - 1]}")
    if c["hora"]:
        h, mi = c["hora"]
        minutos = f":{mi:02d}" if mi else ""
        p.append(f"a las {h}{minutos} de la mañana" if 1 <= h <= 7 else f"a las 12{minutos} de la noche" if h == 0 else f"a las {h}{minutos}")
    if c["en_seg"]:
        m = max(1, round(c["en_seg"] / 60))
        p.append(f"en {m} minutos" if m % 60 or m < 60 else f"en {m // 60} horas" if m >= 120 else "en una hora")
    return " ".join(p)


def proxima(hora, aclaro, ahora):
    """La próxima vez que va a ser esa hora: "at 9" dicho a las 2 de la tarde es a las 9 de la noche, no mañana a la mañana."""
    d = ahora.replace(hour=hora[0], minute=hora[1], second=0, microsecond=0)
    if d > ahora:
        return d
    if not aclaro and hora[0] < 12 and d + datetime.timedelta(hours=12) > ahora:
        return d + datetime.timedelta(hours=12)
    return d + datetime.timedelta(days=1)


# ------------------------------------------------------------------ hablar de fechas

def di_hora(d):
    """"3 PM", "9:30 AM", "noon"."""
    if (d.hour, d.minute) in ((0, 0), (12, 0)):
        return "noon" if d.hour else "midnight"
    return f"{d.hour % 12 or 12}{f':{d.minute:02d}' if d.minute else ''} {'AM' if d.hour < 12 else 'PM'}"


def di_dia(d, hoy):
    """"today", "tomorrow", "Friday" (esta semana) o "Friday, January 8"."""
    d, hoy = (x.date() if isinstance(x, datetime.datetime) else x for x in (d, hoy))
    n = (d - hoy).days
    if n in (0, 1):
        return ("today", "tomorrow")[n]
    nombre = DIAS[d.weekday()].capitalize()
    return nombre if 0 < n < 7 else f"{nombre}, {MESES[d.month - 1].capitalize()} {d.day}"


def con_on(dia):
    """"Friday" -> "on Friday"; "tomorrow" queda igual."""
    return dia if dia in ("today", "tomorrow", "") else "on " + dia


def lista(cosas):
    cosas = [c for c in cosas if c]
    return cosas[0] if len(cosas) == 1 else ", ".join(cosas[:-1]) + " and " + cosas[-1] if cosas else ""


# ------------------------------------------------------------------ las órdenes

def _q(s):
    return '"' + quote_plus(" ".join(s.split())) + '"'


def _b64(s):
    return "b64:" + base64.urlsafe_b64encode(s.encode()).decode()


def _sin_articulo(s):
    return re.sub(r"^(?:(?:the|my|a|an|our|that|this)\s+)+", "", s.strip(), flags=re.I)


_ANTES = re.compile(r"^\W*(?:(?:hey|hi|ok|okay|so|um+|uh+|er+|well|alright|and|then|please|lexa|alexa|lexi|leksa|just|now|kindly|"
                    r"(?:can|could|would|will)\s+you(?:\s+please)?|i(?:'d|\s+would)\s+like\s+(?:you\s+)?to|i\s+want\s+(?:you\s+)?to|i\s+need\s+you\s+to|"
                    r"go\s+ahead\s+and|do\s+me\s+a\s+favor\s+and)\b[\s,.:;!-]*)+", re.I)
_DESPUES = re.compile(r"(?:[\s,.]+(?:please|thanks|thank\s+you|lexa|alexa|right\s+now|for\s+me|real\s+quick|if\s+you\s+can))+\W*$", re.I)


def limpiar(texto):
    """La frase sin "Lexa", "can you", "please" ni el punto final, con sus mayúsculas."""
    t = " ".join(unicodedata.normalize("NFC", texto or "").replace("’", "'").replace("‘", "'").split())
    fuera = _ANTES.match(t)
    if fuera and t[fuera.end():].strip(" .,!?"):
        t = t[fuera.end():]
    return _DESPUES.sub("", t).strip(" .,;:!?\"")


_REGLAS = []


def regla(*patrones, titulo=False):
    """Registra una orden. titulo=True: lo que sigue es texto libre ("remind me to …") y puede traer "and" adentro."""
    def poner(f):
        for p in patrones:
            _REGLAS.append((re.compile(p, re.I), f, titulo))
        return f
    return poner


def fija(comando, *patrones):
    regla(*patrones)(lambda m: comando)


# --- Volumen
_SON = r"(?:(?:the|my|this)\s+)?(?:(?P<app>spotify|youtube)(?:'s)?\s+)?(?:(?:computer|system|speaker|laptop|pc)(?:'s)?\s+)?(?:volume|sound|audio|music|song|speakers?)"
_ESO = rf"(?:{_SON}|it|this|that|(?P<app2>spotify|youtube))"
_EN_APP = r"(?:\s+(?:on|of|in|for)\s+(?:the\s+)?(?P<app3>spotify|youtube))?"
_UN_POCO = r"(?:\s+(?:a\s+(?:little|bit|lot|notch|touch|tad)(?:\s+bit)?|some|slightly|more|way|even\s+more))*"


def _app(m):
    g = m.groupdict()
    a = (g.get("app") or g.get("app2") or g.get("app3") or "").lower()
    return " " + a if a else ""


def _volumen(sentido):
    return lambda m: f"voz-media {sentido}{_app(m)}"


for _s, _dir, _verbos, _adj, _demas in (("subir", "up", r"raise|increase|boost|crank\s+up|pump\s+up|bump\s+up", "louder|higher", "quiet|low|soft"),
                                        ("bajar", "down", r"lower|reduce|decrease|bring\s+down", "quieter|softer|lower", "loud|high")):
    regla(rf"(?:turn|bring|crank|put|move)\s+{_ESO}{_UN_POCO}\s+(?:back\s+)?{_dir}{_UN_POCO}{_EN_APP}",
          rf"(?:turn|bring|crank)\s+(?:back\s+)?{_dir}\s+{_ESO}{_UN_POCO}{_EN_APP}",
          rf"(?:{_verbos})\s+{_SON}{_UN_POCO}{_EN_APP}",
          rf"(?:(?:make\s+)?{_ESO}\s+)?(?:(?:a\s+(?:little|bit|lot)(?:\s+bit)?|much|even|way)\s+)?(?:{_adj}){_UN_POCO}{_EN_APP}",
          rf"(?:{_SON}|volume)\s+{_dir}{_UN_POCO}{_EN_APP}",
          rf"(?:{_SON}|it|that)(?:\s+is|'s)\s+(?:way\s+|a\s+(?:bit|little)\s+)?too\s+(?:{_demas})")(_volumen(_s))


def _volumen_n(m):
    dicho = re.sub(r"\s*(?:percent|%)$", "", m["n"].strip().lower())
    n = {"max": 100, "maximum": 100, "the max": 100, "the maximum": 100, "full": 100, "half": 50, "fifty fifty": 50, "minimum": 10, "the minimum": 10}.get(dicho)
    n = numero(dicho) if n is None else n
    return f"voz-media volumen {int(n)}{_app(m)}" if n is not None and 0 <= n <= 100 else None


_CUANTO = rf"(?P<n>{_N}(?:\s*(?:%|percent\b))?|(?:the\s+)?(?:max(?:imum)?|minimum)|full|half)"
regla(rf"(?:set|put|turn|change|bring|make|get|keep|lower|raise|increase|decrease|reduce)\s+(?:{_SON}|it)(?:\s+(?:up|down|back))?(?:\s+(?:to|at))?\s+{_CUANTO}{_EN_APP}",
      rf"(?:turn|bring)\s+(?:up|down)\s+{_SON}\s+to\s+{_CUANTO}{_EN_APP}",
      rf"{_SON}{_EN_APP}\s+(?:(?:to|at)\s+)?{_CUANTO}")(_volumen_n)
regla(rf"(?:turn|crank|put|bring)\s+{_ESO}\s+(?:all\s+the\s+way|to\s+the\s+max)(?:\s+up)?{_EN_APP}", rf"(?:full|max(?:imum)?)\s+volume{_EN_APP}")(
    lambda m: f"voz-media volumen 100{_app(m)}")
fija("voz-media silencio", rf"(?:mute|silence)\s+(?:{_SON}|everything|the\s+(?:computer|speakers?)|my\s+(?:computer|laptop|pc)|all\s+(?:the\s+)?(?:sound|audio)s?)",
     r"turn\s+(?:off\s+the\s+(?:sound|audio|volume)|the\s+(?:sound|audio|volume)\s+off)", rf"turn\s+{_SON}\s+all\s+the\s+way\s+down")
fija("voz-media sonido", rf"unmute\s+(?:{_SON}|everything|the\s+computer|my\s+(?:computer|laptop|pc))",
     r"turn\s+(?:(?:back\s+)?on\s+the\s+(?:sound|audio|volume)|the\s+(?:sound|audio|volume)\s+(?:back\s+)?on)")
fija("voz-media pausa spotify", r"turn\s+(?:off\s+(?:the\s+)?music|(?:the\s+)?music\s+off)", r"(?:stop|pause)\s+(?:the\s+|this\s+|my\s+)?(?:music|song|spotify|playback)")
fija("voz-media play spotify", r"(?:resume|unpause|continue|restart)\s+(?:the\s+|my\s+)?(?:music|song|spotify|playback)", r"turn\s+(?:the\s+)?music\s+back\s+on")
fija("voz-media siguiente spotify", r"(?:skip|next)(?:\s+(?:this|the|that))?\s+(?:song|track)", r"(?:play|go\s+to)\s+the\s+next\s+(?:song|track)", r"change\s+(?:the|this)\s+song", r"skip\s+(?:it|this(?:\s+one)?|that)")
fija("voz-media anterior spotify", r"(?:play|go\s+(?:back\s+)?to)\s+the\s+(?:previous|last)\s+(?:song|track)", r"go\s+back\s+(?:a|one)\s+song")

# --- Brillo
_PANT = r"(?:(?:the|my|this)\s+)?(?:(?:screen|display|monitor)(?:'s)?\s+)?(?:brightness|screen|display|monitor|laptop\s+screen)"
fija("voz-sistema brillo subir", rf"turn\s+(?:up\s+{_PANT}|{_PANT}\s+up){_UN_POCO}", rf"(?:raise|increase|boost)\s+{_PANT}{_UN_POCO}", rf"(?:make\s+(?:{_PANT}|it)\s+)?(?:(?:a\s+(?:little|bit|lot)(?:\s+bit)?|much|even|way)\s+)?brighter{_UN_POCO}",
     rf"brighten(?:\s+up)?\s+{_PANT}{_UN_POCO}", r"(?:more\s+brightness|brightness\s+up)", rf"(?:{_PANT}|it)(?:\s+is|'s)\s+too\s+(?:dark|dim)")
fija("voz-sistema brillo bajar", rf"turn\s+(?:down\s+{_PANT}|{_PANT}\s+down){_UN_POCO}", rf"(?:lower|decrease|reduce|dim)\s+(?:{_PANT}|it){_UN_POCO}", rf"(?:make\s+(?:{_PANT}|it)\s+)?(?:(?:a\s+(?:little|bit|lot)(?:\s+bit)?|much|even|way)\s+)?(?:darker|dimmer){_UN_POCO}",
     r"(?:less\s+brightness|brightness\s+down)", rf"(?:{_PANT}|it)(?:\s+is|'s)\s+too\s+bright")


@regla(rf"(?:set|put|turn|change|bring|make|lower|raise|dim)\s+{_PANT}(?:\s+(?:up|down))?(?:\s+(?:to|at))?\s+{_CUANTO}", rf"{_PANT}\s+(?:(?:to|at)\s+)?{_CUANTO}")
def _brillo_n(m):
    dicho = re.sub(r"\s*(?:percent|%)$", "", m["n"].strip().lower())
    n = 100 if "max" in dicho or dicho == "full" else 50 if dicho == "half" else 5 if "min" in dicho else numero(dicho)
    return f"voz-sistema brillo {max(1, int(n))}" if n is not None and 0 <= n <= 100 else None


# --- Hora, fecha, batería, wifi
fija("voz-hora", r"(?:what(?:'s|\s+is)\s+the\s+time|(?:do\s+you\s+(?:know|have)\s+|tell\s+me\s+)?(?:what\s+time\s+(?:is\s+it|it\s+is)|the\s+time)|what\s+time(?:'s|\s+is)\s+it)(?:\s+now)?")
fija("voz-sistema fecha", r"what(?:'s|\s+is)\s+(?:the\s+(?:date|day)(?:\s+today)?|today(?:'s\s+(?:date|day))?)", r"what\s+(?:day|date)\s+(?:is\s+(?:it|today|it\s+today|this)|of\s+the\s+(?:week|month)\s+is\s+(?:it|today))(?:\s+today)?",
     r"(?:tell\s+me\s+)?(?:the|today's)\s+date(?:\s+today)?", r"which\s+day\s+is\s+(?:it|today)")
fija("voz-sistema bateria", r"what(?:'s|\s+is)\s+(?:my|the)\s+battery(?:\s+(?:at|level|percentage|life|status))?", r"how(?:'s|\s+is)\s+(?:my|the)\s+battery(?:\s+doing)?", r"(?:my\s+)?battery(?:\s+(?:level|status|percentage|life))?",
     r"how\s+much\s+(?:battery|charge|power)\s+(?:do\s+i\s+have|is|have\s+i\s+got|does\s+(?:my|the)\s+(?:laptop|computer)\s+have)(?:\s+left)?", r"how\s+much\s+battery(?:\s+left)?")
for _r, _p in (("wifi", r"(?:the\s+)?(?:wi-?\s?fi|internet)"), ("bluetooth", r"(?:the\s+)?blue\s?tooth")):
    for _o in ("on", "off"):
        fija(f"voz-sistema {_r} {_o}", rf"(?:turn|switch)\s+(?:{_o}\s+{_p}|{_p}\s+(?:back\s+)?{_o})", rf"{'enable' if _o == 'on' else 'disable'}\s+{_p}")

_LUGARES = {
    "japan": "Asia/Tokyo", "spain": "Europe/Madrid", "italy": "Europe/Rome", "france": "Europe/Paris", "germany": "Europe/Berlin", "england": "Europe/London",
    "the uk": "Europe/London", "uk": "Europe/London", "the united kingdom": "Europe/London", "scotland": "Europe/London", "ireland": "Europe/Dublin",
    "portugal": "Europe/Lisbon", "rome": "Europe/Rome", "milan": "Europe/Rome", "barcelona": "Europe/Madrid", "moscow": "Europe/Moscow", "greece": "Europe/Athens",
    "the netherlands": "Europe/Amsterdam", "switzerland": "Europe/Zurich", "sweden": "Europe/Stockholm", "norway": "Europe/Oslo", "poland": "Europe/Warsaw", "turkey": "Europe/Istanbul",
    "china": "Asia/Shanghai", "beijing": "Asia/Shanghai", "south korea": "Asia/Seoul", "korea": "Asia/Seoul", "india": "Asia/Kolkata", "mumbai": "Asia/Kolkata",
    "new delhi": "Asia/Kolkata", "delhi": "Asia/Kolkata", "bangalore": "Asia/Kolkata", "thailand": "Asia/Bangkok", "vietnam": "Asia/Ho_Chi_Minh", "the philippines": "Asia/Manila",
    "israel": "Asia/Jerusalem", "tel aviv": "Asia/Jerusalem", "dubai": "Asia/Dubai", "egypt": "Africa/Cairo", "south africa": "Africa/Johannesburg", "nigeria": "Africa/Lagos", "kenya": "Africa/Nairobi",
    "new york": "America/New_York", "new york city": "America/New_York", "nyc": "America/New_York", "miami": "America/New_York", "boston": "America/New_York",
    "washington": "America/New_York", "washington dc": "America/New_York", "atlanta": "America/New_York", "philadelphia": "America/New_York", "orlando": "America/New_York",
    "florida": "America/New_York", "texas": "America/Chicago", "dallas": "America/Chicago", "houston": "America/Chicago", "austin": "America/Chicago", "chicago": "America/Chicago",
    "nashville": "America/Chicago", "colorado": "America/Denver", "utah": "America/Denver", "arizona": "America/Phoenix", "california": "America/Los_Angeles", "la": "America/Los_Angeles",
    "los angeles": "America/Los_Angeles", "san francisco": "America/Los_Angeles", "san diego": "America/Los_Angeles", "las vegas": "America/Los_Angeles", "seattle": "America/Los_Angeles",
    "portland": "America/Los_Angeles", "hawaii": "Pacific/Honolulu", "alaska": "America/Anchorage", "mexico": "America/Mexico_City", "brazil": "America/Sao_Paulo",
    "rio": "America/Sao_Paulo", "rio de janeiro": "America/Sao_Paulo", "argentina": "America/Argentina/Buenos_Aires", "buenos aires": "America/Argentina/Buenos_Aires",
    "colombia": "America/Bogota", "chile": "America/Santiago", "peru": "America/Lima", "uruguay": "America/Montevideo", "new zealand": "Pacific/Auckland", "canada": "America/Toronto"}


@regla(r"(?:what(?:'s|\s+is)\s+the\s+(?:current\s+|local\s+)?time|(?:do\s+you\s+know\s+|tell\s+me\s+)?what\s+time\s+(?:is\s+it|it\s+is)|(?:tell\s+me\s+)?(?:the\s+)?(?:current\s+)?time)\s+(?:right\s+now\s+)?(?:over\s+)?in\s+(?P<x>[a-z][a-z .']{1,30}?)(?:\s+now)?")
def _hora_en(m):
    import voz_directas
    lugar = " ".join(m["x"].lower().replace(".", "").split())
    z = _LUGARES.get(lugar) or voz_directas.zona(lugar)
    nombre = lugar.upper() if lugar in ("la", "nyc", "uk") else m["x"].strip()
    return f"voz-sistema hora {z} {quote_plus(nombre)}" if z else None


# --- Clima: la frase va en español, que es lo que lee clima.py; la respuesta sale en inglés.
_DIA_C = r"(?:\s+(?:for\s+|like\s+)?(?:today|outside|right\s+now|now|tonight|this\s+(?:morning|afternoon|evening)|(?P<m%s>tomorrow)(?:\s+(?:morning|afternoon|evening|night))?))?"
_LUG_C = r"(?:\s+(?:in|for|at)\s+(?P<c>(?!the\s+(?:morning|afternoon|evening))[a-z][\w .,'-]{1,40}?))?"
_CLIMA_FIN = _DIA_C.replace("%s", "1") + _LUG_C + _DIA_C.replace("%s", "2")


def _clima(base):
    def f(m):
        manana = m.groupdict().get("m1") or m.groupdict().get("m2")
        c = re.sub(r"\s*,.*$", "", (m.groupdict().get("c") or "").strip(" ."))
        return "voz-clima " + _q(f"{base}{' mañana' if manana else ''}{' en ' + c if c else ''}")
    return f


regla(rf"(?:will|is)\s+it\s+(?:going\s+to\s+)?(?:be\s+)?(?:rain|raining|rainy|snow|snowing|pour){_CLIMA_FIN}", rf"(?:do|will|should)\s+i\s+(?:need|bring|take|get)\s+(?:an?\s+)?(?:umbrella|raincoat){_CLIMA_FIN}",
      rf"(?:is\s+there|what(?:'s|\s+is)\s+the|any)\s+(?:a\s+)?(?:chance\s+of\s+)?rain(?:\s+forecast)?{_CLIMA_FIN}")(_clima("va a llover"))
regla(rf"(?:what(?:'s|\s+is|\s+will)|how(?:'s|\s+is|\s+will))\s+(?:the\s+)?weather(?:\s+(?:forecast|like|looking|look|be|be\s+like|going\s+to\s+be(?:\s+like)?))*{_CLIMA_FIN}",
      rf"(?:(?:tell|give|show)\s+me\s+)?(?:the\s+)?(?:weather|forecast)(?:\s+(?:forecast|report))?{_CLIMA_FIN}", rf"what(?:'s|\s+is)\s+(?:the\s+)?(?:forecast|temperature)(?:\s+(?:like|going\s+to\s+be))?{_CLIMA_FIN}",
      rf"how\s+(?:hot|cold|warm|cool)\s+(?:is|will)\s+it(?:\s+be)?{_CLIMA_FIN}", rf"(?:is|will)\s+it\s+(?:be\s+)?(?:hot|cold|warm|sunny|nice|windy|cloudy){_CLIMA_FIN}", rf"what(?:'s|\s+is)\s+it\s+like\s+outside{_CLIMA_FIN}",
      rf"(?:do|will|should)\s+i\s+(?:need|bring|take|wear)\s+(?:a\s+)?(?:jacket|coat|sweater){_CLIMA_FIN}")(_clima("clima"))


# --- Cuentas
def cuenta(dicho):
    """"15 percent of 230" -> "34.5"; None si no es una cuenta clara."""
    import voz_directas
    t = " " + re.sub(r"(?<=\d),(?=\d{3}\b)", "", dicho.lower()) + " "
    t = re.sub(r"\bhalf\s+of\b", "50 percent of", t)
    t = re.sub(rf"(?<![\w.]){_N}(?![\w.]*\d)", lambda m: f" {numero(m.group(0))} " if numero(m.group(0)) is not None else m.group(0), t)
    for patron, op in ((r"%|\bper\s?cent\b", " percent "), (r"\bmultiplied\s+by\b|\btimes\b|×", " * "), (r"(?<=\d)\s+x\s+(?=\d)", " * "), (r"\bdivided\s+by\b|\bover\b|÷", " / "),
                       (r"\bplus\b|\band\b|\badded\s+to\b", " + "), (r"\bminus\b|\bless\b|\btake\s+away\b", " - ")):
        t = re.sub(patron, op, t)
    t = " ".join(t.split())
    if not re.fullmatch(r"\d+(?:\.\d+)?(?: percent of \d+(?:\.\d+)?|(?: [-+*/] \d+(?:\.\d+)?)+)", t):
        return None
    r = voz_directas.cuenta(t.replace("percent of", "por ciento de").replace(".", ","))
    if r is None:
        return None
    entero, _, resto = r.partition(",")
    return f"{int(entero):,}" + (f".{resto}" if resto else "")


@regla(r"(?:what(?:'s|\s+is|\s+are|\s+does)|how\s+much(?:'s|\s+is|\s+are)|calculate|compute|how\s+many\s+is)\s+(?P<c>.+?)(?:\s+(?:equals?|make|come\s+to))?", rf"(?P<c>{_N}\s*(?:%|[-+*/x×÷]|plus|minus|times|divided|percent)\s*.+)")
def _cuenta(m):
    r = cuenta(m["c"])
    return "voz-hablar " + shlex.quote(f"That's {r}.") if r else None


# --- Temporizador
_VERBO_T = r"(?:(?:set|start|create|make|put|begin|run|give\s+me|add|do)\s+)?"


@regla(rf"{_VERBO_T}(?:me\s+)?(?:an?\s+|the\s+|another\s+)?(?:timer|countdown|alarm)(?:\s+(?:for|of|to|on))?\s+(?P<d>{_DUR})(?:\s+from\s+now)?", rf"{_VERBO_T}(?:me\s+)?(?:an?\s+|the\s+|another\s+)?(?P<d>{_DUR})[\s-]+(?:timer|countdown|alarm)")
def _timer(m):
    s = segundos(m["d"])
    return f"setsid -f voz-luego poner {s} {_b64('Terminó el temporizador')}" if s and s <= 6 * 3600 else None


@regla(r"(?:cancel|stop|clear|turn\s+off|delete|remove|end|kill|dismiss)\s+(?:(?:the|my|that|this|all|every)\s+)*timers?")
def _timer_cancelar(m):
    from voz_clave import _hay_luego
    if os.environ.get("VOZ_DIRECTAS_PRUEBA") == "1" or _hay_luego():
        return "voz-luego cancelar"
    return "voz-hablar " + shlex.quote("There's no timer running.")


# --- Recordatorios y tareas
_TAREA = r"(?:tasks?|to-?\s?dos?(?:\s+items?)?)"
_LISTA_T = r"(?:(?:my|the|our)\s+)?(?:task\s+list|tasks?|to-?\s?do(?:\s+list|s)?|list\s+of\s+tasks|things\s+to\s+do)"


def _sin_verbo(q):
    return re.sub(r"^(?:to|that|about|of|for|saying|called|named)\s+", "", q.strip(" ,.:;-"), flags=re.I)


@regla(r"(?:remind\s+me|(?:set|add|create|make|put)(?:\s+up)?\s+(?:me\s+)?(?:a\s+|an\s+|the\s+)?(?:new\s+)?reminder|(?:don't|do\s+not)\s+let\s+me\s+forget|make\s+sure\s+(?:that\s+)?i\s+(?:don't\s+forget|remember))\b[\s,:]*(?P<q>.+)", titulo=True)
def _recordar(m):
    q = m["q"].strip()
    if re.match(r"(?:what|who|when|where|how|why|which|if|whether|later|again)\b", q, re.I) or re.search(r"\bbefore\s+(?:the|my|that|it|our)\b", q, re.I) and not re.search(r"\bto\b", q, re.I):
        return None
    c = cuando(q)
    return "voz-flow recordar " + _q(q.strip(" ,:-")) if c["titulo"] and _sin_verbo(c["titulo"]) else None


@regla(rf"(?P<pre>(?:in\s+{_DUR}|(?:tomorrow|today|tonight|on\s+{_DOW}|at\s+[\w: .]+?)(?:\s+(?:morning|afternoon|evening|night|at\s+[\w: .]+?))?)),?\s+remind\s+me\s+(?P<q>.+)", titulo=True)
def _recordar_antes(m):
    return "voz-flow recordar " + _q(m["q"] + " " + m["pre"])


@regla(rf"(?:add|create|make|write\s+down|note\s+down|jot\s+down|put)\s+(?:down\s+)?(?:me\s+)?(?P<n>{_PAL}|\d+)\s+(?:new\s+)?tasks\b[\s:,-]*(?P<q>.+)", titulo=True)
def _varias_tareas(m):
    partes = [p for p in re.split(r"\s*,\s*(?:and\s+)?|\s+and\s+", m["q"]) if p.strip()]
    if len(partes) != numero(m["n"]) or len(partes) > MAX_ORDENES:
        return None
    return [f"VOZ_FLOW_CADENA={len(partes)} voz-flow tarea {_q(_sin_verbo(p))}" for p in partes]


@regla(rf"(?:(?:add|create|make|write\s+down|note\s+down|jot\s+down|put|i\s+have)\s+(?:down\s+)?(?:me\s+)?(?:an?\s+|the\s+|another\s+)?(?:new\s+)?|new\s+){_TAREA}\b(?!\s+(?:list|to\s+(?:my|the)\s+(?:calendar|list)))[\s:,-]*(?P<q>.+)",
       rf"(?:add|put|include|write)\s+(?P<q>.+?)\s+(?:to|on|in|onto|into)\s+{_LISTA_T}(?P<c>\s+(?:for|on|by|at|tomorrow|today)\b.*)?", titulo=True)
def _tarea(m):
    q = _sin_verbo(m["q"]) + (m.groupdict().get("c") or "")
    return "voz-flow tarea " + _q(q) if q and cuando(q)["titulo"] else None


# "buy coffee", "call the accountant": empieza con algo para hacer, así que es una tarea aunque no diga "task".
_HACER = (r"(?:buy|call|phone|e-?mail|text|pay|pick\s+up|drop\s+off|renew|return|finish|submit|book|order|visit|clean|wash|water|fix|print|sign|mail|ship|"
          r"study|feed|walk|take\s+out|bring|get|send|write|prepare|review|schedule|cancel)")


@regla(rf"(?:note|jot\s+down|write\s+down|note\s+down)(?:\s+to)?[\s:,-]+(?P<q>{_HACER}\s+.+)", rf"(?:add|put)\s+(?P<q>{_HACER}\s+.+?)\s+(?:to|on|in)\s+(?:the|my)\s+list", titulo=True)
def _tarea_suelta(m):
    return "voz-flow tarea " + _q(m["q"])


@regla(r"(?P<q>(?:call|phone|e-?mail|text|pay|pick\s+up|drop\s+off|renew|return|submit|visit|buy)\s+.+)", titulo=True)
def _tarea_con_dia(m):
    """"Call the accountant tomorrow at 10": solo si dice cuándo; "call Ana" a secas no es una tarea."""
    c = cuando(m["q"])
    return "voz-flow tarea " + _q(m["q"]) if c["titulo"] and len(c["titulo"].split()) > 1 and (c["dia"] or c["hora"] or c["en_seg"] or c["cada"]) else None


_CUANDO_T = r"(?:\s+(?:do\s+i\s+have\s+)?(?:for\s+|due\s+)?(?P<c>today|tonight|tomorrow|this\s+week|next(?:\s+week)?|now))?"
regla(rf"(?:what(?:'s|\s+is|\s+are)|show(?:\s+me)?|read(?:\s+me)?|list|tell\s+me|give\s+me|check|see)\s+(?:on\s+|all\s+)?{_LISTA_T}{_CUANDO_T}", rf"(?:my\s+)?{_TAREA[:-1]}|to-?\s?do\s+list|task\s+list){_CUANDO_T}",
      rf"(?:what|which)\s+(?:{_TAREA}|things)\s+(?:do\s+i\s+have|are\s+(?:there|left|pending)){_CUANDO_T}", rf"what\s+(?:do\s+i\s+(?:have|need|got)\s+to\s+do|should\s+i\s+do|(?:is|'s)\s+left\s+to\s+do|am\s+i\s+supposed\s+to\s+do){_CUANDO_T}",
      rf"do\s+i\s+have\s+(?:any\s+{_TAREA}|anything\s+to\s+do|any\s+{_TAREA}\s+left){_CUANDO_T}", rf"how\s+many\s+tasks\s+do\s+i\s+have(?:\s+left)?{_CUANDO_T}")(
    lambda m: "voz-flow tareas " + _q("proximas" if re.match(r"(?:tomorrow|this\s+week|next)", m["c"] or "", re.I) else "hoy"))


def _cual_tarea(q):
    return re.sub(r"^(?:(?:the|my)\s+)?(?:(?:task|reminder|to-?do)\s+)?(?:to\s+|called\s+|about\s+)?(?:the\s+)?", "", q.strip(" ,.\"'"), flags=re.I)


regla(r"(?:mark|set|check)\s+(?P<q>.+?)\s+(?:as\s+)?(?:done|completed?|finished)", r"(?:check|cross|tick)\s+off\s+(?P<q>.+)", rf"(?:check|cross|tick)\s+(?P<q>.+?)\s+off(?:\s+{_LISTA_T}|\s+(?:my|the)\s+list)?",
      r"(?:complete|finish)\s+(?:the\s+|my\s+)?task\s+(?P<q>.+)", r"i(?:'ve|\s+have)?\s+(?:already\s+)?(?:finished|completed)\s+(?:the\s+task\s+)?(?P<q>.+)", titulo=True)(lambda m: "voz-flow hecha " + _q(_cual_tarea(m["q"])))
regla(rf"(?:delete|remove|erase|drop|clear|cancel|get\s+rid\s+of)\s+(?:the\s+|my\s+)?(?:{_TAREA}|reminder)\s+(?P<q>.+)", rf"(?:delete|remove|erase|take)\s+(?P<q>.+?)\s+(?:from|off)\s+{_LISTA_T}", titulo=True)(
    lambda m: "voz-flow borrar " + _q(_cual_tarea(m["q"])))


def _hasta(c):
    """El día de "to tomorrow" como lo entiende la app, o "" si no es una fecha."""
    f = como_fecha(c)
    return en_espaniol(cuando(f)) if f else ""


@regla(rf"(?:move|push|postpone|reschedule|snooze|delay|bump)\s+(?:back\s+)?(?:the\s+|my\s+)?(?:{_TAREA}|reminder)\s+(?P<q>.+?)\s+(?:to|until|till|for)\s+(?P<c>.+)", r"(?:postpone|snooze|put\s+off)\s+(?P<q>.+?)\s+(?:to|until|till|for)\s+(?P<c>.+)", titulo=True)
def _posponer(m):
    h = _hasta(m["c"])
    if h and re.search(rf"\b{_EVENTO}\b", m["q"], re.I) and not re.search(r"\b(?:task|reminder|to-?do)\b", m.group(0), re.I):
        return _mover(m)
    return f"voz-flow posponer {_q(_cual_tarea(m['q']))} {_q(h)}" if h else None


# --- Listas
regla(r"(?:add|put)\s+(?P<q>.+?)\s+(?:to|on)\s+(?:the|my)\s+list", titulo=True)(lambda m: f"voz-flow agregar-lista {_q(_items(m['q']))} {_q('shopping')}")
_NOM = r"(?P<l>[\w][\w' -]{0,30}?)"
regla(rf"(?:add|put|include|write)\s+(?P<q>.+?)\s+(?:to|on|in|onto)\s+(?:the|my|our|a)\s+{_NOM}\s+list", titulo=True)(
    lambda m: None if re.fullmatch(r"(?:to-?\s?do|task)s?", m["l"], re.I) else f"voz-flow agregar-lista {_q(_items(m['q']))} {_q(m['l'])}")
regla(rf"(?:make|create|start|write|begin|give)\s+(?:me\s+)?(?:an?\s+|the\s+|my\s+)?(?:new\s+)?{_NOM}\s+list(?:\s+(?:with|of|including|that\s+has)|\s*[:,])\s+(?P<q>.+)",
      rf"(?:make|create|start|write|begin)\s+(?:me\s+)?(?:an?\s+)?(?:new\s+)?list\s+(?:called|named|for)\s+{_NOM}(?:\s+(?:with|including)|\s*[:,])\s+(?P<q>.+)", titulo=True)(
    lambda m: "voz-flow lista " + _q(f"{m['l']}: {_items(m['q'])}"))
regla(rf"(?:make|create|start|begin)\s+(?:me\s+)?(?:an?\s+|the\s+|my\s+)?(?:new\s+)?(?!(?:to-?\s?do|task)\b){_NOM}\s+list", rf"(?:make|create|start)\s+(?:me\s+)?(?:an?\s+)?(?:new\s+)?list\s+(?:called|named|for)\s+{_NOM}")(
    lambda m: "voz-flow lista " + _q(m["l"]))
regla(rf"(?:what(?:'s|\s+is)\s+on|read(?:\s+me)?|show(?:\s+me)?|tell\s+me|open|check|what\s+do\s+i\s+have\s+on)\s+(?:the|my|our)\s+(?!(?:to-?\s?do|task)\b){_NOM}\s+list")(lambda m: "voz-flow leer-lista " + _q(m["l"]))


def _items(q):
    """"milk, eggs and bread" -> "milk, eggs y bread": la app corta por comas y por "y"."""
    return re.sub(r"\s*,?\s+and\s+(?=\S+(?:\s+\S+){0,4}$)", " y ", q.strip(" ,."), flags=re.I)


# --- Calendario
_EVENTO = (r"(?:meetings?|appointments?|events?|calls?|lunch|dinner|breakfast|brunch|coffee|dentist|doctor|interview|class|lesson|session|party|birthday|flight|"
           r"gym|workout|haircut|reservation|date|stand-?up|sync|check-?in|review|demo|webinar|conference|exam|therapy|training|practice|rehearsal|wedding|concert|"
           r"one[\s-]on[\s-]one|1:1|1-on-1)")
_CAL = r"(?:(?:the|my|our)\s+)?(?:google\s+)?(?:calendar|agenda|schedule)"
_MI_DIA = r"(?:day|week|schedule|calendar|agenda)"


def _ver(c):
    """El comando para "¿qué tengo …?" de ese día, o None si no se entiende qué día es."""
    c = " ".join((c or "").lower().strip(" ,.").split())
    c = re.sub(r"^(?:(?:for|on|in|planned|scheduled|coming\s+up|going\s+on|happening)\s+)+", "", c)
    if re.fullmatch(r"(?:today|tonight|now|later(?:\s+today)?|(?:(?:this|the\s+rest\s+of\s+the|rest\s+of\s+the)\s+)(?:morning|afternoon|evening|day))?", c):
        return "voz-agenda hoy"
    if re.fullmatch(r"tomorrow(?:\s+(?:morning|afternoon|evening|night))?", c):
        return "voz-agenda manana"
    if re.fullmatch(r"(?:(?:this|the|the\s+rest\s+of\s+the)\s+)?week", c):
        return "voz-agenda semana"
    hoy = datetime.date.today()
    if re.fullmatch(r"(?:the\s+)?next\s+week", c):
        lunes = hoy + datetime.timedelta(days=7 - hoy.weekday())
        return f"voz-agenda dia {lunes} {lunes + datetime.timedelta(days=6)}"
    if re.fullmatch(r"(?:(?:this|the)\s+)?weekend", c):
        sabado = hoy + datetime.timedelta(days=(5 - hoy.weekday()) if hoy.weekday() < 6 else 0)
        return f"voz-agenda dia {sabado} {hoy + datetime.timedelta(days=6 - hoy.weekday())}"
    x = cuando("on " + c)
    return f"voz-agenda dia {x['dia']}" if x["dia"] and not x["titulo"] else None


regla(rf"what(?:'s|\s+is)\s+(?:happening\s+|planned\s+|scheduled\s+|coming\s+up\s+)?(?:on|in)\s+{_CAL}(?:\s+(?P<c>.+))?",
      rf"what(?:\s+(?:else\s+)?do\s+i\s+have|\s+have\s+i\s+got|\s+am\s+i\s+doing|\s+is\s+there|'s\s+(?:happening|going\s+on|planned|scheduled|up))(?:\s+(?:planned|scheduled|coming\s+up|going\s+on))?(?:\s+(?:on|in)\s+{_CAL})?(?:\s+(?P<c>(?!to\b|on\s+my\b).+?))?(?:\s+(?:on|in)\s+{_CAL})?",
      rf"what(?:'s|\s+does|\s+is)\s+(?:my|the)\s+{_MI_DIA}(?:\s+(?:look(?:ing)?\s+like|like|look))?(?:\s+(?P<c>.+))?", rf"how(?:'s|\s+is|\s+does)\s+my\s+{_MI_DIA}(?:\s+(?:look(?:ing)?(?:\s+like)?))?(?:\s+(?P<c>.+))?",
      r"what\s+does\s+(?P<c>today|tomorrow|my\s+day|this\s+week|next\s+week|" + _DOW + r")\s+look\s+like", rf"what\s+(?:meetings?|events?|appointments?|calls|plans)\s+do\s+i\s+have(?:\s+(?P<c>.+))?",
      rf"do\s+i\s+have\s+(?:anything|something|any\s+(?:meetings?|events?|appointments?|plans|calls))(?:\s+(?:planned|scheduled|coming\s+up|going\s+on|else))?(?:\s+(?:on|in)\s+{_CAL})?(?:\s+(?P<c>(?!to\b).+))?",
      r"am\s+i\s+(?:free|busy|available|booked)(?:\s+(?P<c>.+))?", rf"(?:show|read|tell|give|check|open)\s+(?:me\s+)?(?:my|the)\s+(?:day|week|schedule|agenda|meetings|events|appointments|plans)(?:\s+(?P<c>.+))?",
      rf"(?:any|anything)\s*(?:meetings?|events?|appointments?|plans|calls)?(?:\s+on\s+{_CAL})?\s+(?P<c>today|tomorrow|this\s+week|next\s+week|on\s+{_DOW})", rf"my\s+(?:schedule|agenda|calendar|day)(?:\s+(?P<c>.+))?",
      )(lambda m: "voz-agenda semana" if not m["c"] and re.search(r"\bmy\s+week\b", m.group(0), re.I) else _ver(re.sub(r"^my\s+day$", "", m["c"] or "", flags=re.I)))
_PROX = r"(?:meeting|event|appointment|thing|call|class|one)"
fija("voz-agenda proximo", rf"(?:what(?:'s|\s+is)|when(?:'s|\s+is)|who(?:'s|\s+is))\s+(?:my\s+|the\s+)?next(?:\s+{_PROX})?(?:\s+(?:with|on|in)?\s*{_CAL})?(?:\s+today)?", rf"what\s+do\s+i\s+have\s+next(?:\s+on\s+{_CAL})?", rf"(?:my\s+)?next\s+(?:meeting|event|appointment)",
     r"what\s+time\s+is\s+my\s+next\s+(?:meeting|event|appointment|call)", r"what(?:'s|\s+is)\s+coming\s+up(?:\s+next)?")
fija("voz-agenda noticias", r"(?:what\s+are|what(?:'s|\s+is)|read(?:\s+me)?|tell\s+me|give\s+me|show\s+me)\s+(?:(?:the|today's)\s+)?(?:latest\s+)?(?:news|headlines)(?:\s+today)?", r"what(?:'s|\s+is)\s+(?:in|on)\s+the\s+news(?:\s+today)?", r"(?:today's\s+)?(?:news\s+)?headlines")
fija("voz-agenda resumen", r"(?:read|give|tell)\s+me\s+(?:my|the)\s+(?:daily\s+)?(?:briefing|summary|rundown)(?:\s+(?:for|of)\s+(?:today|the\s+day))?", r"(?:what(?:'s|\s+is)\s+my\s+)?(?:daily|morning)\s+(?:briefing|summary)", r"catch\s+me\s+up(?:\s+on\s+(?:my|the)\s+day)?")
regla(rf"(?:when|what\s+(?:time|day))(?:'s|\s+is|\s+are)\s+(?:my|our)\s+(?P<q>.+?)(?:\s+(?:starting|scheduled|happening|on\s+{_CAL}))?", rf"(?:when|what\s+(?:time|day))(?:'s|\s+is|\s+are)\s+the\s+(?P<q>(?:[\w']+\s+){{0,2}}{_EVENTO}(?:\s+with\s+.+)?)(?:\s+(?:starting|scheduled|happening))?",
      r"(?:when|what\s+(?:time|day))\s+do\s+i\s+(?:have|see|meet(?:\s+with)?)\s+(?P<q>.+)", rf"(?:when|what\s+time)\s+does\s+(?:my|the)\s+(?P<q>.*?\b{_EVENTO})\s+(?:start|begin)", titulo=True)(lambda m: "voz-agenda buscar " + _q(_sin_articulo(m["q"])))


def _agregar(m):
    q = re.sub(r"^(?:(?:a|an|the|my)\s+)?(?:new\s+)?(?:calendar\s+)?event\s*(?:called|named|for|titled|:)?\s+", "", m["q"].strip() + (m.groupdict().get("c") or ""), flags=re.I)
    q = re.sub(r"^(?:(?:for|to)\s+me\s+)?(?:(?:a|an|the|my)\s+)?(?:new\s+)?", "", q, flags=re.I)
    q = re.sub(rf"\s+(?:to|on|in|onto)\s+{_CAL}(?=\s|$)", "", q, flags=re.I)
    return "voz-agenda agregar " + _q(q) if cuando(q)["titulo"] else None


regla(rf"(?:add|put|create|make|insert|set|save|schedule|book|pencil\s+in)\s+(?P<q>.+?)\s+(?:to|on|in|onto|into)\s+{_CAL}(?P<c>\s+.+)?", rf"schedule\s+(?P<q>.+)", titulo=True)(_agregar)


@regla(rf"(?:book|plan|arrange|set\s+up|organize|pencil\s+in|add|create|make|put(?:\s+in)?|new|set)\s+(?P<q>(?:(?:an?|the|my|another)\s+)?(?:new\s+)?(?:[\w'-]+\s+){{0,3}}{_EVENTO}\b.*)", titulo=True)
def _agendar_evento(m):
    # "book a flight" o "make coffee" no son un evento: hace falta el día, la hora o decir "event/meeting/appointment/call".
    c = cuando(m["q"])
    if not (c["dia"] or c["hora"] or c["en_seg"]) and not re.search(r"\b(?:event|meeting|appointment)\b", m["q"], re.I):
        return None
    return _agregar(m)


_NO_EVENTO = re.compile(r"\b(?:windows?|workspace|desktop|tabs?|terminal|files?|folders?|app|apps|browser|cursor|mouse|volume|brightness|song|music|video|timer|alarm|this|that|it|everything|task|reminder|line|text|paragraph)\b", re.I)


@regla(r"(?:move|reschedule|push|shift|bring|change|switch|postpone|delay|bump)\s+(?:back\s+|forward\s+|up\s+)?(?P<q>.+?)\s+(?:back\s+|forward\s+|up\s+)?(?:to|until|till|for)\s+(?P<c>.+)", titulo=True)
def _mover(m):
    # El destino es lo que sigue al "to" y es solo una fecha: "move my talk to investors to Friday".
    q, c = partir_mover(f"{m['q']} to {m['c']}")
    if not c:
        return None
    if _NO_EVENTO.search(re.sub(r"\b(?:this|that)\s+(?=meeting|call|appointment|event)", "", q, flags=re.I)):
        return None
    if re.fullmatch(rf"at\s+(?:\d{{1,2}}|{_HP})", c, re.I) and not re.search(rf"\b{_EVENTO}\b", q, re.I):
        return None     # "move Firefox to 2" es un escritorio
    return "voz-agenda mover " + _q(f"{_sin_articulo(q)} to {re.sub(r'^(?:on|at) ', '', c)}")


regla(rf"(?:cancel|delete|remove|erase|clear|take)\s+(?P<q>.+?)\s+(?:from|off|on|in)\s+{_CAL}", rf"(?:delete|remove|erase)\s+(?P<q>(?:(?:the|my)\s+)?(?:[\w'-]+\s+){{0,4}}(?:event|meeting|appointment)\b.*)", titulo=True)(
    lambda m: "voz-agenda borrar " + _q(_sin_articulo(re.sub(r"^(?:(?:the|my)\s+)?event\s+(?:called\s+|named\s+)?(?=\S)", "", m["q"], flags=re.I))))


@regla(r"(?:cancel|call\s+off)\s+(?P<q>.+)", titulo=True)
def _cancelar(m):
    q = m["q"]
    if _NO_EVENTO.search(q) or re.search(r"\b(?:subscription|order|download|upload|recording|payment|membership|print|update|last)\b", q, re.I):
        return None
    c = cuando(q)
    if not (re.search(rf"\b{_EVENTO}\b|\bwith\b", q, re.I) or c["titulo"] and (c["dia"] or c["hora"])):
        return None
    return "voz-agenda borrar " + _q(_sin_articulo(q))


fija("voz-volver --o-tecla", r"undo\s+(?:that|it|this|the\s+last\s+(?:thing|change|move|one)|what\s+you\s+(?:just\s+)?did|that\s+(?:change|move))", r"(?:revert|reverse)\s+(?:that|it|this)", r"take\s+(?:that|it)\s+back",
     r"(?:change|move)\s+(?:it|that)\s+back", r"put\s+(?:it|that|everything|things)\s+back(?:\s+(?:how|the\s+way|where)\s+(?:it|they)\s+(?:was|were))?")

# --- Archivos
_ARCHIVO = (r"(?:pdfs?|files?|documents?|docs?|spreadsheets?|presentations?|slides|deck|reports?|contracts?|invoices?|receipts?|resume|résumé|cv|budget|proposal|essay|thesis|"
            r"homework|assignment|photos?|pictures?|images?|screenshots?|zip|scan|agreement|statement|certificate|manual|notes|excel|paper|letter|form|lease|syllabus)")
_TIPO_ARCH = {"pdf": "pdf", "spreadsheet": "spreadsheet", "excel": "spreadsheet", "presentation": "powerpoint", "slides": "powerpoint", "deck": "powerpoint", "photo": "photo", "picture": "photo",
              "image": "photo", "screenshot": "photo", "zip": "zip", "document": "document", "doc": "document", "file": "file"}


@regla(rf"(?P<v>find|look\s+for|search\s+for|locate|get|get\s+me|pull\s+up|bring\s+up|show\s+me|open(?:\s+up)?|where(?:'s|\s+is|\s+are|\s+did\s+i\s+(?:put|save|leave)))\s+(?:me\s+)?(?P<a>(?:(?:the|my|a|an|that|our)\s+)*)(?P<q>.*\b{_ARCHIVO}\b.*)", titulo=True)
def _archivo(m):
    import voz_archivos
    q, art = m["q"].strip(), m["a"].lower()
    if re.search(r"\b(?:on|from|in)\s+(?:youtube|google|the\s+(?:web|internet)|netflix|instagram|github)\b|\bfolder\b|\bonline\b", q, re.I) or re.fullmatch(r"(?:documents|files|photos|pictures|images|pdfs|screenshots|videos|notes)", q, re.I):
        return None
    if re.search(r"\b(?:photo|picture|image)s?\s+of\b", q, re.I) and not re.search(r"\b(?:the|my)\b", art):
        return None     # "find a picture of a cat" se busca en internet
    if voz_archivos.entender(m.group(0)):
        return None     # las reglas de siempre ya lo entienden
    palabras = q.split()
    tipo = next((t for w in palabras for t in [_TIPO_ARCH.get(re.sub(r"\W|s$", "", w.lower()))] if t), None)
    resto = [w for w in palabras if not tipo or _TIPO_ARCH.get(re.sub(r"\W|s$", "", w.lower())) != tipo] if tipo else palabras
    r = " ".join(resto)
    for i, mes in enumerate(MESES):
        r = re.sub(rf"\b(?:from|of|in)\s+{mes}\b(?:\s+(?=20\d\d))?", f"de {_MESES_ES[i]} ", r, flags=re.I)
    r = re.sub(r"\bfrom\s+(?=yesterday|today|last|this)", "", r, flags=re.I)
    r = re.sub(r"\b(?:the|my|a|an|i|sent|wrote|made|that|for|from)\b", " ", r, flags=re.I)
    if not r.strip():
        return None
    verbo = "where is" if m["v"].lower().startswith("where") else "open" if re.match(r"open|pull|bring|show", m["v"], re.I) else "find"
    pedido = " ".join(f"{verbo} the {tipo or 'file'} {r}".split()).lower()
    return "setsid -f voz-archivos voz " + shlex.quote(pedido) if voz_archivos.entender(pedido) else None


@regla(r"rename\s+(?:(?:the|my)\s+)?(?:folder|directory)\s+(?:called\s+|named\s+)?(?P<a>.+?)\s+(?:to|as)\s+(?P<b>.+)", r"rename\s+(?:(?:the|my)\s+)?(?P<a>.+?)\s+(?:folder|directory)\s+(?:to|as)\s+(?P<b>.+)", titulo=True)
def _renombrar(m):
    return f"voz-carpetas renombrar {shlex.quote(m['a'].strip(' .'))} {shlex.quote(m['b'].strip(' .'))}"


_WEB = r"(?:the\s+(?:web|internet)|google|online|the\s+net)"
regla(rf"(?:search|check|look)\s+(?:on\s+|in\s+)?{_WEB}\s+(?:for|about)\s+(?P<q>.+)", rf"(?:search|look)\s+(?:up|for)\s+(?P<q>.+?)\s+(?:on\s+|in\s+)?{_WEB}", r"google\s+(?!(?:maps|docs|drive|calendar|chrome|meet|photos|translate|sheets)\b)(?P<q>.+)", titulo=True)(
    lambda m: "voz-buscar " + _q(m["q"]))


# --- Ventanas
fija("voz-sistema lado-a-lado", r"(?:(?:put|place|arrange|show|set|line\s+up|tile|split|move)\s+)?(?:(?:the|these|those|my|both|two|all)\s+)*(?:windows?|apps?|them)?\s*side[\s-]by[\s-]side", r"split\s+(?:the\s+)?screen(?:\s+in\s+(?:half|two))?", r"tile\s+(?:the\s+|my\s+)?windows")


@regla(r"(?:put|place|arrange|show|open|set|tile)\s+(?P<a>[\w.]+(?:\s[\w.]+)?)\s+and\s+(?P<b>[\w.]+(?:\s[\w.]+)?)\s+side[\s-]by[\s-]side")
def _lado_a_lado(m):
    a, b = _b64(_sin_articulo(m["a"])), _b64(_sin_articulo(m["b"]))
    return f"voz-ventana traer {a} && voz-ventana traer {b} && voz-ventana lado {a} izquierda"


_ESTA_V = r"(?:(?:this|the|that|my|the\s+current|the\s+active)\s+(?:window|app|one)|this|it|that)"
regla(rf"(?:move|put|send|snap|push|shift)\s+{_ESTA_V}\s+(?:over\s+)?(?:to|on|onto)\s+(?:the\s+)?(?P<l>left|right)(?:\s+(?:side|half))?(?:\s+of\s+(?:the|my)\s+screen)?", rf"(?:snap|move)\s+{_ESTA_V}\s+(?P<l>left|right)")(
    lambda m: "voz-ventana lado - " + ("izquierda" if m["l"].lower() == "left" else "derecha"))
fija("voz-ventana cerrar-otras", r"close\s+(?:all\s+)?(?:(?:the|my)\s+)?other\s+(?:windows?|apps?|ones)", r"close\s+(?:everything|all(?:\s+(?:the\s+|my\s+)?(?:windows|apps))?)\s+(?:else|(?:except|but|besides)(?:\s+for)?\s+(?:this|the\s+current)(?:\s+(?:one|window|app))?)",
     r"close\s+(?:every(?:thing)?)\s+(?:other\s+)?(?:window|app)?\s*else")
fija("voz-ventana cerrar-otras todas", r"close\s+(?:all|every)(?:\s+of)?(?:\s+(?:the|my))?(?:\s+open)?\s+(?:windows?|apps?)", r"close\s+everything(?:\s+(?:on\s+(?:the|my)\s+screen|down))?")
fija("voz-sistema minimizar", rf"(?:minimi[sz]e|hide)(?:\s+{_ESTA_V})?")
fija("voz-sistema restaurar", r"(?:bring|get)\s+(?:back\s+(?:the\s+|that\s+)?(?:minimized\s+|hidden\s+)?window|(?:the\s+|that\s+)?window\s+back)", r"(?:restore|unminimi[sz]e|unhide|show)\s+(?:the\s+|that\s+)?(?:minimized\s+|hidden\s+)(?:window|one)", r"(?:restore|unminimi[sz]e|unhide)\s+(?:the\s+|that\s+)?window")
fija("voz-ventana completa -", rf"(?:(?:make|put|take|turn)\s+{_ESTA_V}\s+)?(?:(?:go|in|into|to)\s+)?(?:a\s+)?full[\s-]?screen")
fija("voz-ventana normal -", rf"(?:exit|leave|get\s+out\s+of|close|turn\s+off)\s+(?:the\s+)?full[\s-]?screen", rf"(?:unmaximi[sz]e|restore)\s+(?:this\s+|it\b|the\s+current\s+)(?:window)?")
fija("voz-ventana maximizar -", rf"(?:maximi[sz]e|enlarge)(?:\s+{_ESTA_V})?", rf"make\s+{_ESTA_V}\s+(?:bigger|larger)")


@regla(rf"(?:switch|go|change|jump|move|take\s+me)\s+to\s+(?:the\s+)?(?:tab\s+(?:number\s+)?(?P<n>\d|{_HP})|(?P<o>first|second|third|fourth|fifth|sixth|seventh|eighth|last)\s+tab)", rf"(?:open\s+)?tab\s+(?:number\s+)?(?P<n>\d|{_HP})")
def _pestana(m):
    g = m.groupdict()
    n = 9 if (g.get("o") or "").lower() == "last" else _ORD[g["o"].lower()] if g.get("o") else numero(g["n"])
    return f"voz-manos tecla pestana-{n}" if n and 1 <= n <= 9 else None


@regla(r"(?:switch|go|change|jump|take\s+me|bring\s+me|focus|show\s+me|bring\s+up|bring|get)\s+(?:back\s+)?(?:(?:over\s+)?to\s+|on\s+)?(?P<q>(?:the\s+)?[\w.]+(?:\s[\w.]+){0,2}?)(?:\s+(?:window|app|here|to\s+the\s+front|up))?")
def _ir_a(m):
    """A una app abierta; si está cerrada, sigue por el camino de siempre."""
    from voz_clave import _Ventanas
    q = _sin_articulo(m["q"])
    if not q or re.search(r"\b(?:window|workspace|desktop|tab|sleep|screen|page|next|previous|last|back|bed|home)\b", q, re.I):
        return None
    try:
        return f"voz-ventana enfocar {_b64(q)}" if _Ventanas().abierta(q) else None
    except Exception:
        return None


# --- Música
def _musica(q, genero=False):
    import voz_directas
    q = " ".join(q.split())
    if voz_directas._hay_spotify() and not genero:
        return f"setsid -f voz-musica {_q(re.sub(r'^(?:the\s+)?(?:song|album|playlist|artist|band)\s+', '', re.sub(r'\s+by\s+', ' ', q, flags=re.I), flags=re.I))}"
    return f"setsid -f voz-youtube poner {_q(q if re.search(r'\b(?:music|songs?|beats|playlist|mix)\b', q, re.I) else q + ' music')}"


_ANIMO = (r"(?:relaxing|relaxed|calm(?:ing)?|chill|peaceful|soft|quiet|mellow|happy|upbeat|energetic|sad|romantic|focus|ambient|motivational|fun|uplifting|instrumental|classical|acoustic|"
          r"good|nice|cool|new|old|slow|fast|dance|party|study|sleep|workout)")
fija("voz-sistema cancion", r"what(?:'s|\s+is)\s+(?:(?:currently\s+)?playing|this\s+(?:song|track|music|tune)(?:\s+called)?|(?:the\s+)?(?:name\s+of\s+)?(?:this|that|the)\s+(?:song|track))(?:\s+(?:right\s+)?now)?", r"(?:what|which)\s+(?:song|track|music)\s+is\s+(?:this|that|playing|on)(?:\s+(?:right\s+)?now)?",
     r"who(?:'s|\s+is)\s+(?:this|singing(?:\s+this(?:\s+song)?)?|the\s+(?:artist|singer))", r"who\s+(?:sings|made|plays)\s+(?:this|that)(?:\s+(?:song|track))?", r"name\s+(?:this|that)\s+(?:song|tune)")


@regla(rf"play\s+(?:me\s+)?(?:something|(?:some|any)\s+(?:music|songs?)|music|songs)\s+(?:(?:that(?:'s|\s+is)|more|really|very|a\s+bit|kind\s+of)\s+)*(?P<q>{_ANIMO}(?:\s+and\s+{_ANIMO})?|(?:to|for|that\s+helps\s+me)\s+.{{3,40}})",
       rf"play\s+(?:me\s+)?(?:(?:some|a|any|more|really|very)\s+)*(?P<q>{_ANIMO}(?:\s+and\s+{_ANIMO})?)\s+(?:music|songs?|tunes|beats|playlist|stuff)")
def _con_animo(m):
    q = re.sub(r"^that\s+helps\s+me\s+", "to ", m["q"], flags=re.I)
    return _musica(f"music {q}" if re.match(r"(?:to|for)\b", q, re.I) else f"{q} music")


@regla(r"(?:open|go\s+to|launch)\s+(?P<app>youtube|spotify)\s*,?\s+(?:and\s+)?(?:then\s+)?(?:play|put\s+on|search\s+(?:for\s+)?|look\s+(?:up|for))\s+(?:me\s+)?(?:some\s+)?(?P<q>.{2,70})")
def _abrir_y_poner(m):
    if re.search(r"\b(?:and|then)\s+(?:turn|open|set|close|lower|raise|mute|lock|remind|go|make|put)\b", m["q"], re.I) or re.match(r"(?:it|this|that|music|something)\b", m["q"], re.I):
        return None
    return f"setsid -f voz-youtube poner {_q(m['q'])}" if m["app"].lower() == "youtube" else f"setsid -f voz-musica {_q(m['q'])}"


@regla(r"(?:play|put\s+on)\s+(?:me\s+)?(?P<q>.{2,70}?)(?:\s+on\s+spotify)?")
def _poner(m):
    import voz_directas
    q = re.sub(r"^(?:(?:some|a\s+bit\s+of|a\s+little|any)\s+)", "", m["q"], flags=re.I).strip()
    if len(q.split()) > 9 or re.search(r"\b(?:youtube|netflix|games?|videos?|movies?|films?|episodes?|series|chess|trivia|quiz|podcast|audiobook|next|previous|voicemail|recording|message|a\s+trick|dead)\b", q, re.I) \
            or re.match(r"(?:it|this|that|them|again|pause|music|the\s+(?:music|song))\b", q, re.I):
        return None
    return _musica(q, genero=bool(voz_directas._GENERO.fullmatch(voz_directas.voz_contexto.sin_tildes(re.sub(r"\s+music$", "", q)))))


# --- Modo clase (no molestar)
_MODO = r"(?:class\s+mode|do\s+not\s+disturb(?:\s+mode)?|don't\s+disturb|dnd|focus\s+mode|quiet\s+mode|silent\s+mode)"
fija("voz-modo-clase off", rf"(?:turn\s+off|disable|exit|leave|end|stop|deactivate|get\s+out\s+of|switch\s+off)\s+{_MODO}", rf"(?:turn\s+)?{_MODO}\s+off", r"(?:i'm\s+(?:out\s+of|done\s+with)|i\s+left)\s+class", r"class\s+is\s+over", r"you\s+can\s+(?:talk|speak)(?:\s+(?:again|now))?")
fija("voz-modo-clase on", rf"(?:(?:turn\s+on|enable|start|activate|set|switch\s+(?:to|on)|go\s+into|enter)\s+)?{_MODO}(?:\s+on)?", rf"turn\s+{_MODO}\s+on", r"(?:do\s+not|don't)\s+disturb\s+me", r"i'm\s+in\s+(?:class|a\s+meeting)")

# --- La pantalla
_PANTALLA = r"(?:(?:my|the|this)\s+)?screen"
fija("setsid -f voz-ojos mirar", rf"what(?:'s|\s+is)\s+(?:on\s+)?{_PANTALLA}", rf"(?:look\s+at|describe|read|check)\s+{_PANTALLA}", rf"what\s+do\s+you\s+see(?:\s+on\s+{_PANTALLA})?", r"what\s+am\s+i\s+(?:looking\s+at|seeing)(?:\s+here)?",
     rf"(?:explain|tell\s+me)\s+(?:to\s+me\s+)?what(?:'s|\s+is)\s+on\s+{_PANTALLA}")
regla(r"explain\s+(?:this|that|it)(?:\s+to\s+me)?")(lambda m: "setsid -f voz-ojos mirar " + _q("Explain what's on the screen."))
regla(r"(?:summari[sz]e|sum\s+up|give\s+me\s+(?:a|the)\s+summary\s+of|tl;?dr)\s+(?:this|the|what's\s+on\s+(?:the|my)|my)\s+(?P<x>page|article|website|site|screen|e-?mail|document|doc|pdf|video|conversation|chat|thread|post|tab)", rf"(?:what\s+does\s+this\s+(?P<x>page|article|email|document)\s+say)")(
    lambda m: "setsid -f voz-ojos mirar " + _q(f"Summarize what this {m['x'].lower()} says in a few sentences."))
_COSA = r"(?:error|message|warning|pop-?up|dialog|chart|graph|page|email|mail|text|code|notification|image|picture|photo|document|article|website|sign|button|form|table|word|sentence)"
regla(rf"what\s+(?:does|do|is|are)\s+(?:this|that|these|the|my)\s+{_COSA}s?\b.{{0,60}}", rf"what(?:'s|\s+is)\s+(?:this|that|the)\s+{_COSA}\b.{{0,60}}", rf"(?:explain|describe)\s+(?:to\s+me\s+)?(?:this|that|the)\s+{_COSA}\b.{{0,60}}",
      r"(?:explain|describe|tell\s+me)\s+(?:to\s+me\s+)?what\s+(?:i'm|i\s+am)\s+(?:looking\s+at|seeing)",
      r"how\s+(?:do|can)\s+i\s+fix\s+(?:this|that)(?:\s+(?:error|problem|issue|code))?", r"what(?:'s|\s+is|\s+went)\s+wrong(?:\s+(?:here|with\s+(?:this|that)(?:\s+\w+)?))?", r"why\s+(?:am\s+i\s+getting|do\s+i\s+get)\s+this\s+(?:error|message|warning)",
      r"what\s+should\s+i\s+(?:answer|reply|click|do\s+here)(?:\s+here)?")(lambda m: "setsid -f voz-ojos mirar " + _q(m.group(0)[0].upper() + m.group(0)[1:] + ("?" if re.match(r"(?:what|how|why)", m.group(0), re.I) else ".")))

# --- Editar el texto seleccionado
_SEL = r"(?:it|this|that|(?:this|that|the|my)\s+(?:selected\s+)?(?:text|selection|paragraph|sentence|e-?mail|message|reply|draft|note))"
_COMO = (r"(?:short(?:er)?|long(?:er)?|formal|informal|casual|friendly|friendlier|professional|polite|politer|nicer|concise|simpler?|clearer?|funny|funnier|persuasive|confident|enthusiastic|direct|"
         r"neutral|warm(?:er)?|serious|better|detailed|personal|natural|easier\s+to\s+(?:read|understand)|sound\s+.{3,40}|(?:in)?to\s+.{3,40}|(?:a|an)\s+(?:list|bullet\s+list|table|poem|tweet))")
regla(rf"make\s+{_SEL}\s+(?:(?:more|less|much|way|a\s+(?:bit|little|lot)|even|sound)\s+)*{_COMO}(?:\s+(?:and|but)\s+(?:(?:more|less)\s+)*{_COMO})*", r"(?:fix|correct|check|clean\s+up)\s+(?:the\s+|my\s+|this\s+)?(?:grammar|spelling|typos?|punctuation|mistakes|writing)(?:\s+(?:and|here|in\s+this|of\s+this)\b.*)?",
      rf"(?:rewrite|rephrase|reword|shorten|simplify|proofread|polish|improve|expand|lengthen|correct|clean\s+up)\s+{_SEL}(?:\s+.{{2,80}})?", rf"translate\s+(?:{_SEL}\s+)?(?:in)?to\s+[a-z]+(?:\s+[a-z]+)?", rf"(?:turn|convert|change)\s+{_SEL}\s+into\s+.{{3,60}}",
      titulo=True)(lambda m: "voz-editar " + _q(m.group(0)))


# ------------------------------------------------------------------ una frase, una o varias órdenes

_CORTE = re.compile(r"\s*[,;]\s*(?:(?:and\s+then|and|then|also)\s+)?|\s*\.\s+(?:(?:and\s+then|and|then|also)\s+)?|\s+(?:and\s+then|and\s+also|and|then|after\s+that)\s+", re.I)
# Lo que, después de un "and", seguro es otra orden y no parte de un recordatorio o un evento.
_OTRA = re.compile(rf"(?:remind\s+me\b|(?:set|start)\s+(?:an?\s+)?(?:[\w-]+\s+){{0,4}}timer\b|add\s+(?:a\s+)?task\b|schedule\s+an?\b|turn\s+(?:the\s+(?:volume|music)|it)\s+(?:up|down)\b|open\s+(?:spotify|youtube|gmail)\b|what(?:'s|\s+is|\s+do)\b)", re.I)


def _una(t):
    """[comando, ...] de una sola orden, o None. Devuelve también si era de texto libre."""
    for patron, f, titulo in _REGLAS:
        m = patron.fullmatch(t)
        c = m and f(m)
        if c:
            return (c if isinstance(c, list) else [c]), titulo
    return None, False


def pedidos(texto, resto=None):
    t = limpiar(texto)
    if not t or len(t.split()) > 40:
        return None
    if re.match(r"(?:when(?:ever)?|if|every\s+time)\s+i\s+say\b|(?:in|after|within)\s+" + _DUR + r"[\s,]+(?!remind)", t, re.I):
        return None     # enseñar una frase, y "in 10 minutes close Spotify": ya andan en inglés
    from voz_clave import normalizar
    cmds, titulo = _una(t)
    cortes = list(_CORTE.finditer(t))
    if cmds and not (titulo and any(_OTRA.match(t[c.end():]) for c in cortes)):
        return [(normalizar(t), c) for c in cmds][:MAX_ORDENES]
    for c in cortes:
        izq, der = t[:c.start()], t[c.end():]
        if len(izq) < 3 or len(der) < 3 or titulo and not _OTRA.match(der):
            continue
        a = _una(limpiar(izq))[0]
        a = [(normalizar(izq), x) for x in a] if a else resto and resto(izq)
        b = a and (pedidos(der, resto) or resto and resto(der))
        if b:
            return (a + b)[:MAX_ORDENES]
    return [(normalizar(t), c) for c in cmds][:MAX_ORDENES] if cmds else None
