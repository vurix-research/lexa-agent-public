"""En qué idioma contesta Lexa: en el que le hablan, español o inglés. Sin IA (0 tokens).

de(frase)        "es" o "en"; "" si la frase no lo deja claro ("Spotify", "play").
ui()             el idioma de la app: FLOW_LEXA_IDIOMA > ajuste 'idioma' > el del sistema > español.
actual()         el de esta orden: VOZ_IDIOMA, que pone quien recibe la frase; si no está, el de la app.
t(es, en)        el texto en el idioma actual.
traducir(texto)  lo que Lexa iba a decir en español, en el idioma actual (la tabla está en voz_frases_en.py).

En español no cambia nada: traducir() devuelve lo mismo que recibe.
Uso desde bash:  VOZ_IDIOMA=$(python3 voz_idioma.py de "FRASE")
"""
import os
import re
import sys
import time
import unicodedata

# Palabras que solo existen en un idioma. Las que se usan igual en los dos ("play", "mail", "timer", "stop") no cuentan.
_EN = frozenset("""the my your his their our this these those what whats when where who whos why how hows which is are was were be been do does
did dont doesnt can could would should will wont i im ive id ill it its you youre we they them she her and or but with without of from for to at
on into about than then there here any some every all more less too also not if while
open close turn set put show tell give make take get find search look read write draw click press tap go send save delete remove add
create cancel schedule reschedule book remind reminder undo redo lock hide minimize maximize resize rename copy paste translate summarize fix
switch bring start skip louder quieter raise lower increase decrease dim brighter darker check mark finish finished call text reply answer
remember forget learn say speak talk type launch run quit exit download wake let lets need want have has had got know think keep
up down off left right side please thanks thank hello hi hey bye goodbye good morning afternoon evening night great
today tomorrow yesterday tonight week weekend month year day days hour hours minute minutes second seconds half past quarter noon midnight
monday tuesday wednesday thursday friday saturday sunday january february march april june july august september october november december
one two three four five six seven eight nine ten eleven twelve fifteen twenty thirty forty fifty hundred percent
weather rain raining cold hot temperature song music sound volume brightness screen window windows folder file document picture photo
computer calendar event meeting appointment task tasks list shopping grocery note notes time date battery page sentence paragraph formal
shorter longer first last new old big small house tree""".split())
_ES = frozenset("""el la los las un una unos unas de del al que qué y en por para con sin mi mis tu tus su sus se lo le les nos es son soy
esta este esto estas estos esa ese eso esas esos aca ahi alla hay tengo tenes tiene tenemos queda quedan cual cuales como cuando donde quien
cuanto cuanta cuantos cuantas porque pero mas menos muy ya tambien asi otra otro otras otros todo toda todos todas nada algo
abri abre abrir abrime cerra cierra cerrar pone poneme ponele poner pon ponga subi sube subile subir bajale bajar busca buscame buscar deci decime dime
decile mostra mostrame muestra manda mandale mandame mandar escribi escribe escribime recorda recordame agenda agendame anota anotame
borra borrame elimina cancela mueve pasa pasame pasala anda andate hace haceme hacer hacelo crea creame lee leeme traduci resumi
resumime guarda guardalo copia pega saca sacame apaga prende encende para parar pausa segui seguir volve cambia cambiame juga dibuja contesta
responde llama llamame encargate fijate mira quiero necesito podes puedes podrias gracias chau hola buenas buenos dale che bueno
hoy manana ayer noche tarde semana mes dia dias hora horas minuto minutos segundos media
lunes martes miercoles jueves viernes sabado domingo enero febrero abril mayo junio julio agosto septiembre octubre noviembre diciembre
uno dos tres cuatro cinco seis siete ocho nueve diez quince veinte treinta ciento
modo clase siguiente anterior molestar silencio negrita cursiva deshace rehace vos
clima lluvia llueve llover frio calor cancion tema musica volumen brillo pantalla ventana ventanas carpeta archivo documento foto
compu computadora calendario evento reunion turno tarea tareas lista compras nota notas bateria pagina hoja""".split())
_CLAVE = re.compile(r"^\W*(?:(?:hey|hi|ok|okay|hola|che)\W+)?(?:lexa|alexa|lexia|lexi|leksa)\b\W*", re.I)
_ACENTO = re.compile(r"[áéíóúñ¿¡]", re.I)
# Verbos que en español también se usan sueltos ("dale play"): adelante de todo cuentan para inglés si la app está en inglés.
_PRIMERAS = frozenset("play stop pause mute unmute next previous email mail move cancel undo resume record repeat translate".split())


def _plano(texto):
    t = unicodedata.normalize("NFD", (texto or "").lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"['’`´]", "", t)


def de(frase, base=None):
    """"es" o "en" según las palabras de la frase; "" si no alcanza para saber. La primera palabra (el verbo) vale triple:
    "poné Eye of the Tiger" es español."""
    crudo = _CLAVE.sub("", frase or "")
    palabras = re.findall(r"[a-z]+", _plano(crudo))
    if not palabras:
        return ""
    es = sum(p in _ES for p in palabras) + (2 if _ACENTO.search(crudo) else 0)
    en = sum(p in _EN for p in palabras)
    primera = palabras[0]
    if primera in _ES or _ACENTO.search(re.split(r"\s", crudo.strip(), maxsplit=1)[0]):
        es += 2
    elif primera in _EN or (primera in _PRIMERAS and len(palabras) > 1 and (base or ui()) == "en"):
        en += 2
    if es == en:
        return ""
    return "es" if es > en else "en"


_CACHE = [0.0, ""]


def ui():
    """Idioma de la app. Se relee cada 10 s: los servicios (tarjetas, voz) siguen vivos cuando se cambia en Ajustes."""
    fijo = (os.environ.get("FLOW_LEXA_IDIOMA") or "").strip().lower()[:2]
    if fijo in ("es", "en"):
        return fijo
    ahora = time.monotonic()
    if _CACHE[1] and ahora - _CACHE[0] < 10:
        return _CACHE[1]
    idioma = ""
    try:
        datos = os.environ.get("FLOW_LEXA_DATA_DIR") or os.path.join(
            os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "flow-lexa")
        ruta = os.path.join(datos, "flow-lexa.db")
        if os.path.exists(ruta):
            import sqlite3
            con = sqlite3.connect("file:" + ruta + "?mode=ro", uri=True, timeout=0.2)
            try:
                fila = con.execute("SELECT valor FROM ajustes WHERE clave = 'idioma'").fetchone()
            finally:
                con.close()
            v = str(fila[0] if fila else "").strip().lower()[:2]
            idioma = v if v in ("es", "en") else ""
    except Exception:
        idioma = ""
    if not idioma:
        for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
            v = os.environ.get(var, "").strip()
            if v and v not in ("C", "POSIX"):
                idioma = "es" if v.lower().startswith("es") else "en"
                break
    _CACHE[:] = [ahora, idioma or "es"]
    return _CACHE[1]


def actual():
    """Idioma de la orden que se está atendiendo."""
    v = (os.environ.get("VOZ_IDIOMA") or "").strip().lower()[:2]
    return v if v in ("es", "en") else ui()


def en():
    return actual() == "en"


def t(es, ingles):
    return ingles if en() else es


def fijar(frase):
    """Deja en VOZ_IDIOMA el idioma de la frase (lo heredan los comandos que se lanzan) y lo devuelve."""
    v = de(frase) or actual()
    os.environ["VOZ_IDIOMA"] = v
    return v


_MOLDES = []        # [(regex, inglés)] de las frases con huecos; se arma la primera vez que hace falta


def _moldes():
    if not _MOLDES:
        import voz_frases_en
        for es, ing in voz_frases_en.FRASES.items():
            if "{}" in es:
                _MOLDES.append((re.compile(r"(.+?)".join(re.escape(p) for p in es.split("{}")) + r"\Z", re.S), ing))
    return _MOLDES


def en_ingles(texto):
    """La frase de Lexa en inglés, o None si no está en la tabla."""
    import voz_frases_en
    s = (texto or "").strip()
    if s in voz_frases_en.FRASES:
        return voz_frases_en.FRASES[s]
    for patron, ing in _moldes():
        m = patron.match(s)
        if m:
            huecos = [en_ingles(g) or g for g in m.groups()]
            return ing.format(*huecos)
    return None


def traducir(texto):
    if not texto or not en():
        return texto
    s = en_ingles(texto)
    if s is not None:
        return s
    # Dos frases juntas ("No lo agendé. Se cruza con otro evento."): cada una por su lado.
    partes = re.split(r"(?<=[.!?])\s+", texto.strip())
    if len(partes) > 1:
        hechas = [en_ingles(p) for p in partes]
        if any(hechas):
            return " ".join(h or p for h, p in zip(hechas, partes))
    return texto


if __name__ == "__main__":
    if sys.argv[1:2] == ["de"] and len(sys.argv) > 2:
        print(de(sys.argv[2]) or actual())
    elif sys.argv[1:] == ["ui"]:
        print(ui())
    elif sys.argv[1:2] == ["traducir"] and len(sys.argv) > 2:
        print(traducir(sys.argv[2]))
    else:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
