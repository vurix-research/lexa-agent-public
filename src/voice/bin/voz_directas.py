"""Órdenes de todos los días que se resuelven en la compu, sin IA (0 USD): batería, wifi, bluetooth, hora en otra ciudad,
temporizador, cuentas, qué canción suena, minimizar, dos ventanas lado a lado, grabar la pantalla, poner música.

pedido_directo(texto) -> (frase, comando) o None. Va antes de comandos.txt, después de voz_contexto.
"""
import base64
import os
import re
import shlex
from urllib.parse import quote_plus

import voz_contexto

_ON = r"(?:prende|prender|prendeme|prendas|encende|enciende|activa|activar|conecta|turn\s+on|enable)"
_OFF = r"(?:apaga|apagar|apagame|apagues|desactiva|desactivar|desconecta|corta|turn\s+off|disable)"
_WIFI = r"(?:(?:el|la|the)\s+)?(?:wi\s?fi|internet)"
_BT = r"(?:(?:el|the)\s+)?(?:blue\s?tooth|blutu|blutuz)"
_FIJAS = [(re.compile(p + "$"), c) for p, c in (
    (r"(?:(?:cuanta|cuanto|como\s+(?:esta|va|anda)|que)\s+)(?:(?:la|de|me\s+queda\s+de|porcentaje\s+de)\s+)*bateria(?:\s+(?:me\s+)?(?:queda|hay|tengo|tiene|le\s+queda)(?:\s+(?:la|a\s+la|mi)\s+compu(?:tadora)?)?)?|"
     r"(?:how\s+much\s+battery.*|battery(?:\s+level)?|bateria)", "voz-sistema bateria"),
    (rf"{_ON}\s+{_WIFI}", "voz-sistema wifi on"), (rf"{_OFF}\s+{_WIFI}", "voz-sistema wifi off"),
    (rf"{_ON}\s+{_BT}", "voz-sistema bluetooth on"), (rf"{_OFF}\s+{_BT}", "voz-sistema bluetooth off"),
    (r"(?:que|cual)\s+(?:(?:es\s+)?(?:la\s+|esta\s+|el\s+)?(?:cancion|tema|musica)(?:\s+(?:es(?:\s+est[ae])?|suena|esta\s+sonando|que\s+suena))?|(?:esta\s+)?(?:suena|sonando))(?:\s+ahora)?|"
     r"(?:como\s+se\s+llama|de\s+quien\s+es)\s+(?:esta?|la|el)\s+(?:cancion|tema)|what\s+song\s+is\s+this", "voz-sistema cancion"),
    (r"(?:saca|sacar|sacame|hace|haz)\s+(?:una\s+)?captura\s+(?:de|a)\s+(?:(?:esta|la)\s+ventana|la\s+ventana\s+activa)", "voz-sistema captura ventana"),
    (r"(?:subi|sube|pone|poner|pon)\s+(?:el\s+)?brillo\s+(?:al|a|en)\s+(?:(?:el\s+)?maximo|tope|cien|100)(?:\s+por\s+ciento)?", "voz-sistema brillo 100"),
    (r"(?:baja|pone|poner|pon)\s+(?:el\s+)?brillo\s+(?:al|a|en)\s+(?:el\s+)?minimo", "voz-sistema brillo 5"),
    (r"(?:minimiza|minimizar|minimizame|esconde|escondeme|oculta|ocultar|minimize|hide)\s+(?:(?:esta|la|this|the)\s+)?(?:ventana|esto|eso|window|this)", "voz-sistema minimizar"),
    (r"(?:mostra|mostrame|trae|traeme|volve\s+a\s+(?:mostrar|traer|abrir)|recupera|restaura|desminimiza|saca)\s+(?:la\s+ventana\s+|lo\s+)?(?:que\s+)?(?:minimizad[ao]|minimizaste|minimice|escondid[ao]|escondiste|escondi|ocult[ao])",
     "voz-sistema restaurar"),
    (r"(?:cerra|cierra|cerrar|close)\s+(?:todas\s+las\s+(?:otras\s+)?ventanas\s+|todas\s+|todo\s+|all\s+(?:the\s+)?(?:windows\s+)?)(?:menos|excepto|salvo|except|but)\s+(?:esta|esto|this)(?:\s+(?:ventana|one))?|"
     r"(?:cerra|cierra|cerrar)\s+(?:todas\s+)?las\s+(?:otras|demas)(?:\s+ventanas)?", "voz-ventana cerrar-otras"),
    (r"(?:graba|grabar|grabame|empeza\s+a\s+grabar|record)\s+(?:(?:un\s+)?video\s+de\s+)?(?:la|mi|the|my)\s+(?:pantalla|screen)", "voz-sistema grabar"),
    (r"(?:para|parar|deja|dejar|termina|terminar|corta|stop)\s+(?:de\s+)?(?:grabar|grabacion|la\s+grabacion|recording)(?:\s+(?:(?:de\s+)?la\s+)?pantalla)?", "voz-sistema grabar parar"),
    (r"(?:pone|poner|poneme|pon|deja|acomoda|put)\s+(?:(?:las|estas|the)\s+)?(?:dos\s+|two\s+)?(?:ventanas|windows)\s+(?:una\s+al\s+lado\s+de\s+la\s+otra|lado\s+a\s+lado|side\s+by\s+side)", "voz-sistema lado-a-lado"),
    (r"termino\s+el\s+temporizador", "voz-sistema temporizador-fin"),
    (r"(?:cancela|cancelar|para|frena|apaga|saca|stop|cancel)\s+(?:el|the)\s+(?:temporizador|timer)", "voz-luego cancelar"),
    (r"(?:resumi|resumime|resumir|resumeme|resume|summarize)\s+(?:(?:lo\s+que\s+dice\s+)?(?:esta|la|this|the)\s+(?:pagina|pantalla|nota|articulo|web|page|screen)|lo\s+que\s+(?:veo|se\s+ve|estoy\s+viendo))",
     'setsid -f voz-ojos mirar "Resumime+en+pocas+frases+lo+que+dice+la+pagina+que+se+ve."'),
    # Preguntar por la pantalla con rodeos ("¿me podés decir qué es lo que estoy viendo?") es la misma orden que "qué estoy viendo".
    (r"(?:(?:me\s+)?(?:puedes|podes|puede)\s+)?(?:(?:me\s+)?(?:puedes|podes|puede)\s+)?(?:decime|decirme|me\s+decis|me\s+decir|decir)\s+(?:que\s+es\s+)?lo\s+que\s+estoy\s+viendo(?:\s+en\s+(?:esta|la)\s+pantalla)?",
     "setsid -f voz-ojos mirar"),
    (r"(?:(?:pasa|pasame|pone|dale)\s+(?:a\s+)?(?:la\s+)?)?(?:(?:siguiente|proxima)\s+(?:cancion|tema)|(?:cancion|tema)\s+siguiente)\s+(?:en|de)\s+spotify", "voz-media siguiente spotify"),
    (r"(?:(?:pasa|pasame|pone|dale)\s+(?:a\s+)?(?:la\s+)?)?(?:anterior\s+(?:cancion|tema)|(?:cancion|tema)\s+anterior)\s+(?:en|de)\s+spotify", "voz-media anterior spotify"),
    (r"(?:retrocede|retroceder|atrasa)\s+(?:(?:10|diez)\s+segundos\s+)?(?:(?:para\s+)?atras\s+)?(?:(?:el|al)\s+)?video(?:\s+(?:de|en)\s+youtube)?", "voz-media retroceder youtube"),
    (r"(?:adelanta|adelantar|avanza)\s+(?:(?:10|diez)\s+segundos\s+)?(?:(?:para\s+)?adelante\s+)?(?:(?:el|al)\s+)?video(?:\s+(?:de|en)\s+youtube)?", "voz-media adelantar youtube"),
)]
# "abrí YouTube y buscá el último video de la cobra" (un pedido muy común): va al video, no a una lista de resultados.
_ULTIMO_YT = re.compile(r"(?:(?:abri|abrir|abrime|entra|entrar|anda|open)\s+(?:a\s+|en\s+)?youtube\s+(?:y|and)\s+)(?:me\s+)?(?:busca|buscar|buscame|buscarme|pone|poner|poneme|mostrame|abri|play|search)\s+(?:me\s+)?(?:el\s+)?(?:ultimo|latest|last)\s+video\s+(?:de|del|by|from)\s+(?P<q>.{2,60})$")
_BAJE = re.compile(r"(?:necesito|quiero)\s+que\s+(?P<v>baje|bajes|suba|subas)\s+(?:(?:el|ese|un\s+poco\s+el)\s+)?(?:volumen|musica|la\s+musica)(?:\s+de\s+la\s+musica)?$")
_HORA_EN = re.compile(r"(?:(?:decime|sabes)\s+)?(?:que|what)\s+(?:hora|time)\s+(?:es|son|is\s+it|hay|tienen)\s+(?:ahora\s+)?(?:en|in)\s+(?P<x>[a-z][a-z ]{2,30})$")
_NUM = r"(?P<n>\d{1,3}|\w+(?:\s+y\s+\w+)?)"
_TIMER = re.compile(rf"(?:(?:pone|poner|poneme|pon|arma|armame|crea|hace|haceme|set|start)\s+)?(?:(?:un|una|el|a)\s+)?(?:temporizador|cronometro|timer|cuenta\s+regresiva|alarma)\s+"
                    rf"(?:de|para|por|en|dentro\s+de|for)\s+{_NUM}\s+(?P<u>segundos?|minutos?|horas?|seconds?|minutes?|hours?)(?P<medio>\s+y\s+medi[oa])?$")
_MUSICA = re.compile(r"(?:pone|poneme|poner|pon|ponga|pongas|quiero\s+(?:escuchar|oir)|play)\s+(?:(?:algo|un\s+poco)\s+de\s+(?:musica\s+(?:de\s+)?)?|(?:alguna\s+)?musica\s+(?:de\s+)?|(?:some|music)\s+)(?P<q>[a-z0-9].{1,50})$")
_ANIMO = (r"(?:triste|para\s+llorar|tranquil[oa]|relajad[oa]|alegre|feliz|movid[oa]|romantic[oa]|suave|chill|para\s+(?:estudiar|entrenar|dormir|trabajar|concentrarme|relajarme|correr|el\s+gimnasio|el\s+gym)|"
          r"piano|latin[oa]|lo\s?fi|de\s+moda|del\s+momento|sad|happy)")
_PONE = r"(?:pone|poneme|poner|pon|ponga|quiero\s+(?:escuchar|oir)|reproduci|play)"
_CON_ANIMO = re.compile(rf"(?:(?:estoy|me\s+siento|ando)\s+\w+(?:\s+y)?\s+)?{_PONE}\s+(?:me\s+)?(?P<q>(?:algo|un\s+poco|una\s+cancion|un\s+tema|canciones|temas|musica|something|a|some)\s+(?:(?:de\s+)?musica\s+)?(?:mas\s+|muy\s+|bien\s+)?{_ANIMO}(?:\s+(?:de|by)\s+.{{2,40}})?)$")
_ESTOY = re.compile(rf"(?:estoy|me\s+siento|ando)\s+(?P<q>triste|feliz|contento|contenta|enamorad[oa]|depre)\s+(?:y\s+)?{_PONE}\s+(?:algo\s+de\s+)?musica$")
_TEMA = re.compile(rf"{_PONE}\s+(?:la\s+cancion|el\s+tema)\s+(?P<q>(?!anterior|siguiente|que\b).{{2,70}})$")
_EN_SPOTIFY = re.compile(rf"{_PONE}\s+(?P<q>(?!play\b|pausa|el\s+volumen|volumen|musica\s+en|el\s+ultimo|la\s+musica).{{2,70}}?)\s+(?:en|on)\s+spotify$")
_OTRA = re.compile(r"(?:(?:pone|poneme|pon)\s+)?otra\s+(?:cancion|musica)|(?:cambia|cambiame|saca|sacame)\s+(?:la|el|esta|este|de)\s+(?:cancion|tema)|(?:esta\s+cancion|este\s+tema|esta\s+musica)\s+no\s+me\s+gusta|no\s+me\s+gusta\s+(?:esta\s+cancion|este\s+tema)|skip\s+(?:this|the)\s+song")
# Géneros sin lista propia: van a YouTube, que arranca solo (en Spotify "cumbia" podría ser un artista con ese nombre).
_GENERO = re.compile(r"(?:jazz|rock|cumbia|tango|salsa|bachata|folklore|cuarteto|trap|metal|pop|rap|hip\s?hop|electronica|techno|house|clasica|blues|country|merengue|disco|punk|indie|k\s?pop)(?:\s.*)?")
_TRIVIA = re.compile(r"(?:juga|jugame|jugar|responde|respondeme|contesta|contestame|resolve|resolveme|gana|ganame|play|answer)\s+(?:a\s+|en\s+)?(?:(?:esta|la|el|este|al|this|the)\s+)?(?:preguntas?\s+de\s+(?:la|esta)\s+)?(?:trivia|quiz|krill?ion)(?:\s+por\s+mi|\s+for\s+me)?")
_DIBUJO = re.compile(r"(?:dibuja|dibujame|dibujar|haceme\s+un\s+dibujo\s+de|hace\s+un\s+dibujo\s+de|pintame|draw(?:\s+me)?)\s+(?P<q>.{3,120}?)(?:\s+(?:en|on)\s+(?:el\s+)?paint)?$")
_SPOTIFY_Y = re.compile(r"(?:abri|abrir|abrime|entra\s+a|anda\s+a|open)\s+spotify\s+(?:y|and)\s+(?:pone|poneme|poner|busca|buscame|play)\s+(?P<q>.{2,60})$")
_LADO = re.compile(r"(?:pone|poneme|poner|pon|deja|acomoda|put)\s+(?:a\s+)?(?P<a>\w+(?:\s\w+)?)\s+(?:a|en|on)\s+(?:la|the)\s+(?P<la>izquierda|derecha|left|right)\s+(?:y|and)\s+(?:a\s+)?(?P<b>\w+(?:\s\w+)?)\s+(?:a|en|on)\s+(?:la|the)\s+(?:izquierda|derecha|left|right)$")
_ARCHIVO_Y = re.compile(r"(?:busca|buscame|buscar|encontra|encontrame)\s+(?P<q>(?:(?:el|la|mi)\s+)?(?:.{0,30}\b)?(?:contrato|archivo|documento|pdf|planilla|excel|word|factura|recibo|presentacion|apunte)\b.{0,40}?)\s+y\s+(?:abri|abrir|abrime|abre|abri\s*lo|abri\s*la|abre\s*lo|abrel[oa])$")

_COPIA_EN = re.compile(r"(?:copia|copiar|copiame)\s+(?:esto|eso|lo\s+(?:seleccionado|resaltado))\s+y\s+(?:pega|pegar|pega\s*lo|pegame\s*lo)\s+en\s+(?:(?:el|la)\s+)?(?P<a>\w+(?:\s\w+)?)$")
# Un mensaje en una app de chat: lo hace el piloto web, que ya decide cuándo pregunta antes de mandar.
_MENSAJE = re.compile(r"(?:(?:abri|abrime|entra|anda)\s+(?:a\s+|en\s+)?(?:whatsapp|telegram|messenger)\s+y\s+(?:manda|escribi|deci|avisa)(?:le|les)|(?:manda|escribi|deci)(?:le|les)\s+(?:.{1,40}\s+)?(?:por|en)\s+(?:whatsapp|telegram|messenger))\s+.{3,}$")

_CIUDADES = {
    "madrid": "Europe/Madrid", "barcelona": "Europe/Madrid", "espana": "Europe/Madrid", "buenos aires": "America/Argentina/Buenos_Aires",
    "argentina": "America/Argentina/Buenos_Aires", "cordoba": "America/Argentina/Cordoba", "rosario": "America/Argentina/Buenos_Aires",
    "miami": "America/New_York", "nueva york": "America/New_York", "new york": "America/New_York", "florida": "America/New_York",
    "los angeles": "America/Los_Angeles", "california": "America/Los_Angeles", "san francisco": "America/Los_Angeles", "las vegas": "America/Los_Angeles",
    "texas": "America/Chicago", "houston": "America/Chicago", "chicago": "America/Chicago", "londres": "Europe/London", "inglaterra": "Europe/London",
    "paris": "Europe/Paris", "francia": "Europe/Paris", "roma": "Europe/Rome", "italia": "Europe/Rome", "milan": "Europe/Rome", "berlin": "Europe/Berlin",
    "alemania": "Europe/Berlin", "lisboa": "Europe/Lisbon", "portugal": "Europe/Lisbon", "tokio": "Asia/Tokyo", "japon": "Asia/Tokyo",
    "china": "Asia/Shanghai", "pekin": "Asia/Shanghai", "shanghai": "Asia/Shanghai", "corea": "Asia/Seoul", "seul": "Asia/Seoul", "moscu": "Europe/Moscow",
    "israel": "Asia/Jerusalem", "dubai": "Asia/Dubai", "sidney": "Australia/Sydney", "colombia": "America/Bogota", "bogota": "America/Bogota",
    "venezuela": "America/Caracas", "caracas": "America/Caracas", "chile": "America/Santiago", "santiago": "America/Santiago",
    "uruguay": "America/Montevideo", "montevideo": "America/Montevideo", "peru": "America/Lima", "lima": "America/Lima",
    "mexico": "America/Mexico_City", "ciudad de mexico": "America/Mexico_City", "brasil": "America/Sao_Paulo", "san pablo": "America/Sao_Paulo",
    "rio de janeiro": "America/Sao_Paulo", "cuba": "America/Havana", "la habana": "America/Havana", "paraguay": "America/Asuncion",
    "bolivia": "America/La_Paz", "ecuador": "America/Guayaquil"}


def zona(lugar):
    lugar = re.sub(r"\s+(?:ahora|en este momento)$", "", " ".join(lugar.split()))
    if lugar in _CIUDADES:
        return _CIUDADES[lugar]
    import zoneinfo
    fin = "/" + lugar.replace(" ", "_")
    return next((z for z in sorted(zoneinfo.available_timezones()) if z.lower().endswith(fin)), None)


# ------------------------------------------------------------------ cuentas

_CUENTA = re.compile(r"(?:cuanto\s+(?:es|son|da|seria)|calcula(?:me)?|cuanto\s+me\s+da|what\s+is|how\s+much\s+is)\s+(?P<c>.+)$")
_OPS = (("dividido", "/"), ("sobre", "/"), ("entre", "/"), ("multiplicado", "*"), ("por", "*"), ("x", "*"), ("times", "*"), ("mas", "+"), ("plus", "+"),
        ("menos", "-"), ("minus", "-"))


def _numeros(t):
    """Los números dichos con letras pasan a cifras; None si queda alguna palabra que no es de una cuenta."""
    from voz_clave import numero_volumen
    out, junta = [], []

    def soltar():
        if junta:
            n = numero_volumen(" ".join(junta))
            junta.clear()
            if n is None:
                raise ValueError
            out.append(str(n))
    for w in t.split():
        if re.fullmatch(r"\d+(?:\.\d+)?|[-+*/%]|DE", w):
            soltar()
            out.append(w)
        else:
            junta.append(w)
    soltar()
    return out


def cuenta(texto):
    """"15 por ciento de 230" -> 34.5; None si no es una cuenta clara. texto: en minúsculas, con sus puntos y comas."""
    t = re.sub(r"(?<=\d)\.(?=\d{3}\b)", "", texto)      # 1.500 = mil quinientos
    t = re.sub(r"(?<=\d),(?=\d)", ".", t)
    t = re.sub(r"(?:%|\bpor\s?ciento\b|\bpercent\b)\s*(?:de|of)\b", " % DE ", t)
    t = re.sub(r"\b(dividido|multiplicado)\s+(?:por|en|entre)\b", r"\1", t)
    for palabra, op in _OPS:
        t = re.sub(rf"\b{palabra}\b", f" {op} ", t)
    t = re.sub(r"([-+*/])", r" \1 ", t)
    try:
        p = _numeros(t)
    except ValueError:
        return None
    if len(p) == 4 and p[1:3] == ["%", "DE"]:
        r = float(p[0]) * float(p[3]) / 100
    else:
        if len(p) < 3 or len(p) % 2 == 0 or len(p) > 15 or any((w in "+-*/") != bool(i % 2) for i, w in enumerate(p)):
            return None
        # primero por y dividido, después más y menos; sin eval
        suma, signo, term = 0.0, 1, float(p[0])
        for op, n in zip(p[1::2], map(float, p[2::2])):
            if op == "*":
                term *= n
            elif op == "/":
                if not n:
                    return None
                term /= n
            else:
                suma, signo, term = suma + signo * term, 1 if op == "+" else -1, n
        r = suma + signo * term
    r = round(r, 2)
    return str(int(r)) if r == int(r) else str(r).replace(".", ",")


def _hay_spotify():
    import shutil
    return os.environ.get("VOZ_DIRECTAS_PRUEBA") == "1" or bool(shutil.which("spotify-launcher") and shutil.which("playerctl"))


def _musica(q):
    """Suena en Spotify (voz-musica), o en YouTube si no está instalado o es un género."""
    if _hay_spotify() and not _GENERO.fullmatch(q):
        return f'setsid -f voz-musica "{quote_plus(q)}"'
    return f'setsid -f voz-youtube poner "{quote_plus("musica " + q)}"'


def _b64(t):
    return "b64:" + base64.urlsafe_b64encode(t.encode()).decode()


def _grabando_pantalla():
    try:
        with open(os.path.join(os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache/voz/run"), "voz", "pantalla.pid")) as f:
            pid = int(f.read())
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            return b"wf-recorder" in f.read()
    except (OSError, ValueError):
        return False


def pedido_directo(texto):
    t = voz_contexto._limpio(texto)
    if not t or len(t.split()) > 16:
        return None
    for patron, comando in _FIJAS:
        if patron.match(t):
            if comando == "voz-luego cancelar" and os.environ.get("VOZ_DIRECTAS_PRUEBA") != "1":
                from voz_clave import _hay_luego
                if not _hay_luego():
                    return t, "voz-hablar " + shlex.quote("No hay ningún temporizador andando.")
            if comando == "voz-sistema grabar parar" and not re.search(r"pantalla|screen", t) and not _grabando_pantalla():
                return None     # "pará la grabación" es la de la llamada (voz-flow detener)
            return t, comando
    m = _ULTIMO_YT.match(t)
    if m:
        return t, f'setsid -f voz-youtube ultimo "{quote_plus(m.group("q"))}"'
    m = _BAJE.match(t)
    if m:
        return t, "voz-media " + ("bajar" if m.group("v").startswith("baj") else "subir")
    m = _HORA_EN.match(t)
    if m:
        z = zona(m.group("x"))
        return t, f"voz-sistema hora {z} {quote_plus(m.group('x').strip())}" if z else f'voz-buscar "{quote_plus(t)}"'
    m = _TIMER.match(t)
    if m:
        from voz_clave import numero_volumen
        d = m.group("n")
        n = int(d) if d.isdigit() else 1 if d in ("un", "una", "a", "an") else numero_volumen(d)
        paso = {"s": 1, "m": 60, "h": 3600}[m.group("u")[0]]
        s = n and int(n * paso + (paso / 2 if m.group("medio") else 0))
        return (t, f"setsid -f voz-luego poner {s} {_b64('Terminó el temporizador')}") if s and s <= 6 * 3600 else None
    crudo = re.sub(r"[¿?¡!]", " ", voz_contexto.sin_tildes(texto))
    m = _CUENTA.search(" ".join(crudo.split()).strip(" ."))
    r = m and cuenta(re.sub(r"[\s,.]+(?:lexa|alexa|por favor|gracias)[\s.]*$", "", m.group("c")))
    if r:
        return t, "voz-hablar " + shlex.quote(f"Da {r}.")
    m = _SPOTIFY_Y.match(t)
    if m:
        q = re.sub(r"^(?:(?:algo|un\s+poco)\s+de\s+|musica\s+de\s+|(?:un|una|el|la)\s+(?:tema|cancion)\s+de\s+)", "", m.group("q"))
        if re.fullmatch(r"(?:play|pausa|musica)", q):
            return None
        return t, f'setsid -f voz-musica "{quote_plus(q)}"' if _hay_spotify() else f'setsid -f voz-spotify "https://open.spotify.com/search/{quote_plus(q)}"'
    if _OTRA.fullmatch(t):
        return t, "voz-media siguiente spotify"
    for patron in (_CON_ANIMO, _ESTOY, _TEMA):
        m = patron.match(t)
        if m and m.group("q").strip() != "spotify":      # "música de Spotify" no es un artista: que siga lo que había
            return t, _musica(m.group("q"))
    m = _EN_SPOTIFY.match(t)
    if m and _hay_spotify():
        return t, f'setsid -f voz-musica "{quote_plus(m.group("q"))}"'
    if _TRIVIA.fullmatch(t):
        return t, "setsid -f voz-escritorio hacer " + _b64("Jugá la trivia que se ve en pantalla: leé la pregunta, escribí o elegí la mejor respuesta y mandala; "
                                                           "seguí con la próxima hasta que termine. Si el juego premia respuestas raras, elegí la correcta menos obvia.")
    m = _DIBUJO.match(t)
    if m:
        return t, f'setsid -f voz-dibujo "{quote_plus(m.group("q"))}"'
    m = _MUSICA.match(t)
    if m and m.group("q").strip() != "spotify" and not re.search(r"\b(?:en|on)\s+(?:spotify|youtube)\b|\b(?:volumen|fuerte|baj[ao]|alt[ao])\b", t):
        return t, _musica(m.group("q"))
    m = _LADO.match(t)
    if m:
        a, b = _b64(m.group("a")), _b64(m.group("b"))
        lado = "izquierda" if m.group("la") in ("izquierda", "left") else "derecha"
        return t, f"voz-ventana traer {a} && voz-ventana traer {b} && voz-ventana lado {a} {lado}"
    m = _COPIA_EN.match(t)
    if m:
        return t, f"voz-manos tecla copiar && voz-ventana enfocar {_b64(m.group('a'))} && voz-manos tecla pegar"
    if _MENSAJE.match(t):
        from voz_clave import _sin_lexa
        piloto = os.environ.get("VOZ_PILOTO_DIR") or os.path.expanduser("~/.local/share/lexa-piloto")
        if os.path.exists(os.path.join(piloto, "prendido")):
            return t, "setsid -f voz-piloto web " + _b64(_sin_lexa(texto)[0])
    m = _ARCHIVO_Y.match(t)
    if m:
        return t, "setsid -f voz-archivos voz " + shlex.quote("abri " + m.group("q").strip())
    return None
