"""Órdenes que se entienden al instante, sin IA: frenar a Lexa, sacarle su propia voz a lo oído y manejar la página.

Adaptado de localdive (https://github.com/EschatiaLabs/localdive), src/localdive/voice/commands.py y
src/localdive/agent/phrases.py, commit 9e6217feba50e05bdad009c0b4962cd95613381b, licencia Apache-2.0 (texto en
THIRD_PARTY_NOTICES.md). Archivo modificado por Lexa: solo español e inglés, con voseo; las
acciones son las teclas de voz-manos.
"""
import re
import time
import os
import unicodedata
from difflib import SequenceMatcher

_FRENO = set("para|parala|pare|parate|para ahi|basta|callate|calla|callate la boca|silencio lexa|olvidalo|olvidate|dejalo|deja|deja nomas|"
             "detente|alto|ya esta|suficiente|stop|stop it|stop talking|shut up|be quiet|enough|never mind|cancel that".split("|"))
# "dejame hablar": se calla y sigue escuchando; no cierra la charla como "pará".
_CEDER = set("dejame hablar|dejame terminar|dejame hablar a mi|deja que hable|deja de hablar|no hables|no hables mas|no hables tanto|no me interrumpas|"
             "escuchame|escucha|espera|espera un poco|espera un segundo|para que hablo|para que estoy hablando|estoy hablando|estoy hablando yo|aguanta|"
             "let me talk|let me speak|let me finish|stop interrupting|hold on|wait|listen".split("|"))
_RELLENO = set("boludo|loco|ah|uy|ey|me|pero|no|ok|okay|bueno|ya|lexa|alexa|por favor|please|che|dale|listo|eh|ay|uh|hey|gracias".split("|"))
# Comentarios sueltos: no piden nada, así que no se contestan. "sí", "no" y "dale" solos pueden ser una respuesta.
_COMENTARIO = set("interesante|interessante|es interesante|esta interesante|es genial|esta genial|es increible|es buenisimo|esta buenisimo|es muy interesante|que interesante|muy interesante|genial|que genial|buenisimo|que bueno|que bien|muy bien|muy bueno|esta bien|esta bueno|perfecto|"
                  "barbaro|excelente|increible|que loco|mira vos|claro|claro que si|entiendo|entendido|ya veo|ya entendi|aja|tal cual|de una|"
                  "que lindo|copado|que copado|joya|impecable|espectacular|wow|guau|uf|mmm|ajam|obvio|cierto|es verdad|tenes razon|me parece bien|"
                  "me gusta|que locura|no sabia|no lo sabia|bien|bueno|ok|okay|ah|ah ok|interesting|cool|nice|great|awesome|i see|got it|wow nice|sounds good".split("|"))
_GRACIAS = set("gracias|muchas gracias|mil gracias|te agradezco|thanks|thank you|thank you so much".split("|"))
_RELLENO_COMENTARIO = set("eh|e|em|ehm|mm|mmm|hmm|ah|oh|uh|uy|ay|y|bueno|ok|okay|dale|listo|che|lexa|alexa|pero|si|la verdad|boludo|loco|entonces|muy|todo".split("|"))
_LARGA = max(len(f.split()) for f in _FRENO | _RELLENO | _CEDER | _COMENTARIO | _GRACIAS | _RELLENO_COMENTARIO)
PARTE_ECO = 0.6      # cuánto del principio tiene que ser la voz de Lexa para sacarlo

_PAGINA = r"(?:(?:la|esta|the|this)\s+)?(?:pagina|pantalla|fantasma|pantana|page|web|sitio)"   # "pantalla" mal oída
_TAB = r"(?:pestan(?:a|ia)|tab|solapa)"
_TECLAS = [(t, re.compile(x + "$")) for t, x in (
    ("nueva-pestana", rf"(?:(?:abri|abre|abrir|abrime|abras|open)\s+)?(?:(?:una|otra|a|another)\s+)?(?:nueva\s+{_TAB}|{_TAB}\s+nueva|new\s+tab|otra\s+{_TAB})"),
    ("cerrar-pestana", rf"(?:cerra|cierra|cerrar|cerrame|cierres|close)\s+(?:(?:la|esta|the|this)\s+)?{_TAB}"),
    ("reabrir-pestana", rf"(?:reabri|reabrir|reopen|volve\s+a\s+abrir|recupera)\s+(?:(?:la|the)\s+)?(?:ultima\s+|last\s+)?{_TAB}(?:\s+que\s+cerre)?"),
    ("pestana-siguiente", rf"(?:(?:anda|ve|pasa|cambia|ir|go|switch)\s+(?:a|to)\s+)?(?:(?:la|the)\s+)?(?:{_TAB}\s+siguiente|(?:siguiente|proxima|next)\s+{_TAB})|cambia\s+de\s+{_TAB}"),
    ("pestana-anterior", rf"(?:(?:anda|ve|pasa|cambia|volve|vuelve|ir|go|switch)\s+(?:a|to)\s+)?(?:(?:la|the)\s+)?(?:{_TAB}\s+anterior|(?:previous|last)\s+{_TAB})"),
    ("recargar", rf"(?:recarga|recargar|recargues|recargame|actualiza|actualizar|refresca|refrescar|refresh|reload)\s+{_PAGINA}"),
    ("atras", r"(?:anda|ve|ir|volve|volver|vuelve|vuelvas|regresa|go)\s+(?:(?:para|hacia)\s+)?(?:atras|back)|"
              r"(?:volve|volver|vuelve|vuelvas|regresa|anda|ve|go\s+back)\s+(?:a|to)\s+(?:la|the)\s+(?:pagina\s+anterior|previous\s+page)"),
    ("adelante", r"(?:anda|ve|ir|go)\s+(?:(?:para|hacia)\s+)?(?:adelante|forward)"),
    # "bajá", "bajá un poco", "más abajo", "bajá, bajá": la página. El volumen solo con "bajale" o "el volumen".
    ("abajo", rf"(?:(?:(?:que\s+|se\s+puede\s+|podes\s+|puedes\s+)?(?:baja|bajar|bajame|bajes|baje))(?:\s+(?:y\s+)?(?:baja|bajar|bajame|baje))*(?:\s+(?:un\s+poco|mas|un\s+poco\s+mas))?|"
              rf"(?:(?:anda|ve|ir|anda\s+un\s+poco)\s+)?mas\s+abajo|segui\s+bajando|(?:para\s+)?abajo)$|"
              rf"(?:(?:que\s+)?(?:baja|bajar|bajes|bajame|baje)|desliza)\s+{_PAGINA}(?:\s+(?:un\s+poco|mas))?|(?:scroll|scrollea|page)(?:\s+(?:para\s+|hacia\s+)?(?:abajo|down))?"),
    ("arriba", rf"(?:(?:subi|sube|subir|subime)(?:\s+(?:un\s+poco|mas|un\s+poco\s+mas))?|(?:(?:anda|ve|ir)\s+)?mas\s+arriba|segui\s+subiendo|(?:para\s+)?arriba)$|"
               rf"(?:subi|sube|subir|subas|subime)\s+{_PAGINA}(?:\s+(?:un\s+poco|mas))?|(?:scroll|scrollea|page)\s+(?:para\s+|hacia\s+)?(?:arriba|up)"),
    # "poné el video en pantalla completa": la tecla f de YouTube y Netflix (no "fijate en la pantalla").
    ("pantalla-completa", r"(?:(?:pone|poner|pon|poneme|ponme|deja|dejar)\s+)?(?:el|la|este|esta)\s+(?:video|peli|pelicula|serie|capitulo)\s+(?:en\s+|a\s+)?(?:pantalla\s+completa|full\s*screen)|"
                          r"(?:ponelo|ponela|dejalo|dejala)\s+(?:en\s+|a\s+)?(?:pantalla\s+completa|full\s*screen)"),
    ("final", rf"(?:anda|ve|ir|baja|bajar|go|scroll)\s+(?:(?:hasta|a|al|to)\s+)*(?:(?:el|the)\s+)?(?:final|fondo|abajo\s+de\s+todo|bottom|end)(?:\s+(?:de|of)\s+{_PAGINA})?"),
    ("principio", rf"(?:anda|ve|ir|subi|sube|volve|go|scroll)\s+(?:(?:hasta|a|al|to)\s+)*(?:(?:el|the)\s+)?(?:principio|inicio|comienzo|arriba\s+de\s+todo|top|beginning)(?:\s+(?:de|of)\s+{_PAGINA})?"))]


def _plano(texto):
    t = "".join(c for c in unicodedata.normalize("NFD", (texto or "").lower()) if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w\s]", " ", t).split())


def _solo(texto, buscadas, relleno=_RELLENO):
    """True si todo lo dicho son frases de `buscadas` y relleno, con al menos una de `buscadas`."""
    palabras, hubo = _plano(texto).split(), False
    while palabras:
        for n in range(min(_LARGA, len(palabras)), 0, -1):
            frase = " ".join(palabras[:n])
            if frase in buscadas or frase in relleno:
                hubo, palabras = hubo or frase in buscadas, palabras[n:]
                break
        else:
            return False
    return hubo


def es_freno(texto):
    """True si todo lo dicho es "pará", "no, basta", "ya está, callate". "pará la música" no: eso es una orden."""
    return _solo(texto, _FRENO)


def es_ceder(texto):
    """True si todo lo dicho es "dejame hablar", "boludo, dejá de hablar": que se calle y siga escuchando."""
    return _solo(texto, _CEDER)


def es_agradecimiento(texto):
    """True si todo lo dicho es "okay, genial, bueno, muchas gracias"."""
    return "?" not in (texto or "") and _solo(texto, _GRACIAS, _RELLENO_COMENTARIO | _COMENTARIO)


def es_comentario(texto):
    """True si todo lo dicho es "eh, interesante", "ah, mirá vos": no pide nada y no hace falta contestar."""
    return "?" not in (texto or "") and _solo(texto, _COMENTARIO, _RELLENO_COMENTARIO)


_OFRECE = re.compile(r"^\W*(?:y\s+|pero\s+)?(?:(?:queres|quieres|te gustaria|te interesa(?:ria)?|te sirve|necesitas|preferis|hay)\s+(?:que\s+(?:te\s+)?(?:cuente|explique|siga|sigamos|amplie|profundice|de|"
                     r"ayude|busque|detalle|diga|hable)\w*|saber|profundizar|seguir|algo\s+(?:mas|en particular)|mas\s+(?:info|detalles?|ejemplos?)|un ejemplo|ayuda|alguna otra)|"
                     r"(?:algo|alguna cosa|alguna otra cosa|otra cosa)\s+mas\b|en que (?:mas )?(?:te|puedo)|si (?:queres|quieres|necesitas|te interesa)\b.{0,60}\b(?:decime|avisame|preguntame|te (?:cuento|explico|amplio|ayudo|busco|doy))|"
                     r"(?:avisame|decime|contame|preguntame) (?:si|cualquier|que mas|en que)|(?:estoy|aca estoy) (?:aca|para)|"
                     r"(?:do you want|would you like|let me know|anything else|want me to))")


def es_ofrecimiento(frase):
    """True si la oración es relleno de asistente: "¿Querés que te cuente más?", "Avisame si necesitás algo"."""
    return bool(_OFRECE.match(_plano(frase)))


_COLGADA = set("y e o u que de del a al en el la los las lo un una unos unas con para por mi tu su mis tus esta este esa ese estas estos pero porque como cuando "
               "donde si no me te se muy mas sobre entre hasta desde numero workspace the a an to of in on and or my this that with for".split())
_MUEVE_SIN_DESTINO = re.compile(r"^(?:lexa\s+)?(?:(?:podes|puedes|quiero que|me)\s+)*(?:mov\w+|muev\w+|pas(?:a|ame|ar)|mand(?:a|ame|ar)|llev(?:a|ame|ar))\s+(?:a\s+)?(?:(?:la|el|esta|este|mi)\s+)?"
                                r"(?:ventana|terminal|consola|kitty|app|navegador|pestana)\b(?!.*\b(?:a|al|en|aca|aqui|izquierda|derecha|arriba|abajo)\b)")


def quedo_colgada(texto):
    """True si la frase no puede terminar ahí: "che Lexa, vos podés poner esta…", "mové la terminal de Claude…"."""
    p = _plano(texto).split()
    if not p or es_freno(texto) or es_ceder(texto) or es_comentario(texto):
        return False
    if len(p) == 1:
        return p[0] in _COLGADA - {"si", "no", "que", "como", "cuando", "donde"}
    return p[-1] in _COLGADA - {"si", "no", "mas", "esta", "como", "este"} or p[-1] in ("esta", "este") and p[-2] in ("poner", "pone", "move", "mover", "pasa", "manda", "cerra", "abri") \
        or (texto or "").rstrip().endswith((",", "...", "…", ":")) or bool(_MUEVE_SIN_DESTINO.match(" ".join(p)))


def sin_eco(oido, dicho):
    """Lo que dijo la persona en un audio que puede empezar con la voz de Lexa; "" si era todo de ella."""
    trozos = [(m.start(), _plano(m.group())) for m in re.finditer(r"[^\W_]+", oido or "")]
    palabras = [p for _, p in trozos]
    coinciden = fin = 0
    for _, i, n in SequenceMatcher(None, _plano(dicho).split(), palabras, autojunk=False).get_matching_blocks():
        coinciden += n
        if n >= 2 and coinciden >= PARTE_ECO * (i + n):
            fin = i + n
    if fin and fin == len(trozos):
        return ""
    return oido[trozos[fin][0]:].strip() if fin else (oido or "").strip()


ECO_MIN = 4          # palabras seguidas iguales a lo que dijo Lexa para sacarlas en cualquier lugar de la frase


def quitar_eco(oido, dicho, previo=""):
    """Saca de lo oído los tramos de ECO_MIN palabras o más que son la voz de Lexa (al principio, en el medio o al
    final: con parlantes se cuela después de tu pregunta) y, al principio, lo que ya dijiste en el turno anterior
    (la lectura por adelantado a veces trae otra vez tu pregunta). Caso real 2026-12-18: oyó "¿Qué es lo que estoy
    viendo ahora? Dale, miro tu pantalla. Estás en una terminal…" y contestó "Perdón, no miré tu pantalla"."""
    trozos = [(m.start(), m.end(), _plano(m.group())) for m in re.finditer(r"[^\W_]+", oido or "")]
    if not trozos:
        return (oido or "").strip()
    palabras = [p for _, _, p in trozos]
    fuera = [False] * len(trozos)
    for ref, solo_inicio in ((dicho, False), (previo, True)):
        ref_p = _plano(ref).split()
        if len(ref_p) < ECO_MIN:
            continue
        for _, i, n in SequenceMatcher(None, ref_p, palabras, autojunk=False).get_matching_blocks():
            if n >= ECO_MIN and (not solo_inicio or i == 0):
                fuera[i:i + n] = [True] * n
    if not any(fuera):
        return (oido or "").strip()
    partes, ini = [], None
    for k, (a, b, _) in enumerate(trozos):
        if fuera[k]:
            if ini is not None:
                partes.append(oido[ini:trozos[k - 1][1]])
                ini = None
        elif ini is None:
            ini = a
    if ini is not None:
        partes.append(oido[ini:])
    return " ".join(p.strip(" ,;") for p in partes if p.strip(" ,;.")).strip()


_INGLES = set("the is are was i i'll it's that's this that user they he she it we you what which so to of for with about can should need "
              "let probably question means asking asks wants want screen take and not".split())
_ESPANOL = set("el la los las un una de del que y o en es son esta por para con sin no si se lo le te me mi tu al como pero muy ya mas hay".split())


def piensa_en_ingles(frase, pedido):
    """True si a un pedido en español le sigue una frase en inglés: es el modelo razonando en voz alta, no la respuesta."""
    def cuenta(t):
        p = re.findall(r"[a-z']+", re.sub(r"[^\w\s']", " ", "".join(c for c in unicodedata.normalize("NFD", t.lower()) if not unicodedata.combining(c))))
        return sum(w in _INGLES for w in p), sum(w in _ESPANOL for w in p)
    en, es = cuenta(re.sub(r"[\"“”«»][^\"“”«»]*[\"“”«»]?", " ", frase))   # lo citado no cuenta
    en_pedido, es_pedido = cuenta(pedido)
    if en_pedido > es_pedido or re.search(r"ingl[eé]s|english|tradu", pedido, re.I):
        return False
    return en >= 2 and en > 2 * es


# "otra vez", "un poco más", "otra página": repetir el último desplazamiento sin modelo (adaptado de Freefall
# src/freefall/instant.py, MIT, commit 67d375713405: dentro de 15 s del último scroll; "otra página" sin scroll previo
# baja una página).
_REPETIR = re.compile(r"(?:(?:y\s+)?(?:otra\s+vez|de\s+nuevo|una\s+vez\s+mas|mas|un\s+poco\s+mas|segui(?:\s+(?:bajando|subiendo))?|"
                      r"again|once\s+more|more|keep\s+going)(?:\s+(?:por\s+favor|please))?)$")
_OTRA_PAGINA = re.compile(r"(?:otra\s+pagina|una\s+pagina\s+mas|pagina\s+siguiente|siguiente\s+pagina|another\s+page|one\s+more\s+page)$")
REPETIR_SEG = 15


def _ultimo_scroll_path():
    run = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return os.path.join(run, "voz", "ultimo-scroll")


def _ultimo_scroll():
    try:
        p = _ultimo_scroll_path()
        if time.time() - os.path.getmtime(p) < REPETIR_SEG:
            with open(p, encoding="utf-8") as f:
                t = f.read().strip()
            return t if t in ("abajo", "arriba") else None
    except OSError:
        pass
    return None


def _anotar_scroll(t):
    try:
        p = _ultimo_scroll_path()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(t)
    except OSError:
        pass


def tecla(plano):
    plano = " ".join((plano or "").split()).strip(" .,!?")
    t = _tecla(plano)
    if t is None:
        ultimo = _ultimo_scroll()
        if ultimo and (_REPETIR.match(plano) or _OTRA_PAGINA.match(plano)):
            t = ultimo
        elif _OTRA_PAGINA.match(plano):
            t = "abajo"
    if t in ("abajo", "arriba"):
        _anotar_scroll(t)
    return f"voz-manos tecla {t}" if t else None


# Cola de "para qué" después de bajar/subir: "así puedo ver las series", "para ver qué hay", "a ver si está".
_PARA_VER = re.compile(r",?\s+(?:asi|para|a\s+ver|que\s+asi|y\s+asi)\s+(?:(?:puedo|pueda|podamos|podes|puedas)\s+)?"
                       r"(?:ver|veo|vea|mirar|miro|leer|encontrar|elegir|si)\b.*$")


def _tecla(plano):
    """voz-manos tecla X para "recargá la página", "pestaña siguiente"…, o None. plano: sin tildes y en minúsculas."""
    plano = " ".join(plano.split()).strip(" .,!?")
    plano = _PARA_VER.sub("", plano)   # "bajá así puedo ver las series": la tecla es "bajá"
    return next((t for t, rx in _TECLAS if rx.match(plano)), None)
