"""La misma frase significa cosas distintas según la ventana que tenés delante: "siguiente" en Netflix es el episodio,
en un PDF es la hoja. Sin IA (0 tokens), salvo el clic en un botón de Netflix, que usa voz-ojos como cualquier clic.

pedido_contexto(texto) -> (frase, comando) o None. Va antes de comandos.txt; si no reconoce nada, todo sigue como siempre.
VOZ_CTX_VENTANA='clase|título' fija la ventana en las pruebas.
"""
import os
import re
from urllib.parse import quote_plus

import voz_instantaneas

NAVEGADORES = ("librewolf", "firefox", "chrome", "chromium", "brave")
ORDINALES = {"primer": "primero", "primero": "primero", "primera": "primero", "first": "primero", "segundo": "segundo", "segunda": "segundo", "second": "segundo",
             "tercer": "tercero", "tercero": "tercero", "tercera": "tercero", "third": "tercero", "cuarto": "cuarto", "cuarta": "cuarto",
             "quinto": "quinto", "quinta": "quinto", "ultimo": "ultimo", "ultima": "ultimo"}
LECTORES = ("okular", "evince", "zathura", "papers", "xreader", "atril", "mupdf")

_EP = r"(?:episodio|capitulo|episode|chapter)"
_SIG = r"(?:siguiente|proximo|next)"
_VERBO = r"(?:(?:pasa|pasame|pasar|anda|ve|ir|pone|poneme|poner|dale|salta|saltar|reproduci|mostrame|quiero(?:\s+ver)?|go|play|skip)\s+)?(?:(?:a|al|to|el|the|otro)\s+)*"
_EPISODIO = re.compile(rf"{_VERBO}(?:{_SIG}\s+{_EP}|{_EP}\s+(?:{_SIG}|que\s+sigue)|(?<=otro\s){_EP})$")
_SOLO_SIG = re.compile(rf"(?:(?:pasa|pasame|dale|pone|anda)\s+)?(?:(?:a|al|el|la|the)\s+)*{_SIG}(?:\s+one)?$")
_INTRO = re.compile(r"(?:salta|saltar|saltate|saltea|saltear|omiti|omitir|pasa|adelanta|skip|saca)\s+(?:(?:la|el|the)\s+)?(?:intro|introduccion|opening)$")
_SUBTITULOS = re.compile(r"(?:(?:pone|poneme|poner|pon|activa|activar|prende|saca|sacar|sacame|quita|quitar|desactiva|apaga|turn\s+(?:on|off)|show|hide)\s+)"
                         r"(?:(?:los|las|the)\s+)?(?:subtitulos?|captions|subtitles)$")
# "baja, baja, dejame ver las series": quiere bajar la página para mirar, no bajar el volumen.
_BAJAR = re.compile(r"(?P<v>baja|bajar|bajame|subi|sube|subir|subime)(?:\s+(?:y\s+)?(?:baja|bajar|bajame|subi|sube|subir|subime|mas|un\s+poco|un\s+toque))*\s+"
                    r"(?:(?:y|asi|para|que|a|quiero|dejame|deja|me|dejes|puedo|pueda|let|asi\s+puedo)\s+)+(?:ver|mirar|leer|veo|miro|leo|see)\b.*$")
_HOJA = r"(?:pagina|hoja|page|diapositiva|slide)"
_HOJA_SIG = re.compile(rf"{_VERBO}(?:(?:la|the)\s+)?(?:{_SIG}|proxima)\s+{_HOJA}$|(?:pasa|cambia|da\s+vuelta)\s+(?:(?:de|la)\s+)?{_HOJA}$")


_PAUSA = re.compile(r"(?:pone|poner|pon|poneme|dale)\s+pausa|(?:pausa|pausar|pausalo|pausala|paralo|parala|pause)(?:\s+(?:el|la|the)\s+(?:video|peli|pelicula|serie|capitulo))?|(?:para|frena)\s+(?:el|la)\s+(?:video|peli|pelicula|serie|capitulo)")
_PLAY = re.compile(r"(?:segui|seguir|segui\s+(?:con\s+)?(?:el|la)\s+(?:video|peli|pelicula|serie)|(?:pone|dale|pon)\s+play|play|continua|reanuda|reanudar|despausa|sacale\s+la\s+pausa|resume)")
_VEL = re.compile(r"(?:(?:pone|poner|pon)\s*(?:lo|la|le)?|dale|reproducilo|velocidad)?\s*(?:(?:el|la)\s+video\s+)?(?:mas\s+|a\s+velocidad\s+)?(?P<v>rapido|lento|normal|faster|slower)")
_VEL_PIDE = re.compile(r"\b(?:mas\s+(?:rapido|lento)|velocidad\s+(?:normal|mas)|faster|slower)\b")
_COMPLETA = re.compile(r"(?:(?:pone|poner|poneme|pon|dale)\s*(?:lo|la)?\s+)?(?:(?:en|a)\s+)?(?:pantalla\s+completa|full\s*screen)")
_MUDO = re.compile(r"(?:silencia|silenciar|mutea|mute|saca(?:le)?\s+(?:el\s+)?(?:sonido|audio)(?:\s+a)?|desmutea|unmute|devolvele\s+el\s+sonido(?:\s+a)?)\s*(?:(?:el|al|the)\s+)?(?:video|stream)")
_ORD = r"(?P<o>primer[oa]?|segund[oa]|tercer[oa]?|cuart[oa]|quint[oa]|ultim[oa]|first|second|third)"
_ELEGIR = re.compile(r"(?:pone|poneme|poner|pon|elegi|elegir|elegime|abri|abrime|abrir|entra\s+(?:a|al|en)|dale\s+a|toca|selecciona|mostrame|play|open|pick)\s+(?:(?:el|la|al|the)\s+)?" + _ORD
                     + r"(?:\s+(?:video|opcion|resultado|link|serie|peli|pelicula|de\s+la\s+lista|de\s+todos|one|que\s+(?:aparece|sale)))*")
_GUSTA = re.compile(r"(?:dale|pone(?:le)?|ponele)\s+(?:un\s+)?(?:me\s+gusta|like)(?:\s+al\s+video)?|like\s+(?:this|the)\s+video")
_BUSCAR = re.compile(r"(?:busca|buscame|buscar|search(?:\s+for)?)\s+(?P<q>.{2,60})")
_CON_VIDEO = (_PAUSA, _PLAY, _VEL_PIDE, _COMPLETA, _MUDO, _ELEGIR, _GUSTA, _BUSCAR)


def _ventana():
    """(clase, título) en minúsculas; ("", "") si no se sabe."""
    fija = os.environ.get("VOZ_CTX_VENTANA")
    if fija is not None:
        clase, _, titulo = fija.partition("|")
        return clase.lower(), titulo.lower()
    if not os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        return "", ""
    try:
        import voz_ventanas
        v = voz_ventanas.hypr("activewindow") or {}
        return str(v.get("class") or "").lower(), str(v.get("title") or "").lower()
    except Exception:
        return "", ""


def donde():
    """"netflix", "youtube", "lector", "navegador" u "" según la ventana activa."""
    clase, titulo = _ventana()
    if any(n in clase for n in NAVEGADORES):
        return "netflix" if "netflix" in titulo else "youtube" if "youtube" in titulo else "navegador"
    return "lector" if any(n in clase for n in LECTORES) else ""


def sin_tildes(texto):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", (texto or "").lower()) if not unicodedata.combining(c))


def _limpio(texto):
    t = voz_instantaneas._plano(texto)
    anterior = None
    while t != anterior:
        anterior = t
        t = re.sub(r"^(?:lexa|alexa|bueno|che|dale(?=\s+(?:pone|pasa|salta|baja))|ok|okay|eh|a ver|por favor|please|(?:me\s+)?(?:podes|puedes|podrias)|"
                   r"quiero que|can you)\s+", "", t)
        t = re.sub(r"\s+(?:lexa|alexa|por favor|please|gracias|ahora|ya)$", "", t)
    return t


def pedido_contexto(texto):
    t = _limpio(texto)
    if not t or len(t.split()) > 14:
        return None
    m = _BAJAR.match(t)
    if m:       # vale en cualquier ventana: voz-manos decide si esa ventana acepta la tecla
        return t, "voz-manos tecla " + ("abajo" if m.group("v").startswith("baja") else "arriba")
    if not any(r.match(t) for r in (_EPISODIO, _SOLO_SIG, _INTRO, _SUBTITULOS, _HOJA_SIG)) and not any(
            r.search(t) if r is _VEL_PIDE else r.fullmatch(t) for r in _CON_VIDEO):
        return None     # recién acá se le pregunta a Hyprland qué ventana hay: las demás frases no esperan
    lugar = donde()
    if lugar in ("netflix", "youtube"):
        if _PAUSA.fullmatch(t):
            return t, "voz-media pausa"
        if _PLAY.fullmatch(t):
            return t, "voz-media play youtube"      # sin YouTube, voz-media reanuda el video del navegador (Netflix)
        if _COMPLETA.fullmatch(t):
            return t, "voz-manos tecla pantalla-completa"
        if _MUDO.fullmatch(t):
            return t, "voz-manos tecla silenciar-video"
    if lugar in ("netflix", "youtube", "navegador"):
        m = _ELEGIR.fullmatch(t)
        if m:
            return t, f'setsid -f voz-ojos clic "{ORDINALES[m.group("o")]}+de+la+lista"'
    if lugar == "youtube" and _GUSTA.fullmatch(t):
        return t, 'setsid -f voz-ojos clic "me+gusta"'
    if lugar == "youtube" and _VEL_PIDE.search(t):
        m = _VEL.fullmatch(t)
        if m:
            v = m.group("v")
            return t, "voz-manos tecla video-" + ("normal" if v == "normal" else "rapido" if v in ("rapido", "faster") else "lento")
    if lugar == "netflix" and "youtube" not in t and not re.search(r"\b(?:en|on)\s+(?:google|internet|spotify|mis?|la\s+compu)\b", t):
        m = _BUSCAR.fullmatch(t)
        if m and not re.match(r"(?:el\s+|la\s+|mi\s+)?(?:archivo|documento|pdf|contrato|carpeta|mail)\b", m.group("q")):
            return t, "voz-netflix https://www.netflix.com/search?q=" + quote_plus(re.sub(r"\s+en\s+netflix$", "", m.group("q")))
    if lugar == "netflix":
        if _EPISODIO.match(t) or _SOLO_SIG.match(t):
            return t, 'voz-manos controles && setsid -f voz-ojos clic "siguiente+episodio"'
        if _INTRO.match(t):
            return t, "voz-manos tecla saltar-intro"
        if _SUBTITULOS.match(t):
            return t, 'voz-manos controles && setsid -f voz-ojos clic "audio+y+subtitulos"'
    elif lugar == "youtube":
        if _EPISODIO.match(t):
            return t, "voz-media siguiente youtube"
        if _SUBTITULOS.match(t):
            return t, "voz-manos tecla subtitulos"
    elif lugar == "lector" and (_HOJA_SIG.match(t) or _SOLO_SIG.match(t)):
        return t, "voz-manos tecla abajo"
    return None
