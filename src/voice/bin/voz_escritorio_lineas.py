"""Órdenes de una línea para el piloto de escritorio: la IA escribe una línea por paso y cada línea completa se valida al
llegar, mientras la IA sigue escribiendo. También: la validación de las coordenadas y el detector de cambio de pantalla
(en miniatura, así no cuesta casi nada). Las reglas de seguridad no están acá: están en voz_escritorio.py.

Adaptado de Freefall (https://github.com/walidboulanouar/freefall), commit 67d375713405aab12cea4bc5eadab121d822af71:
el analizador de líneas en streaming (src/freefall/commands.py, LineParser). Freefall usa una grilla de 0 a 1000; acá van
píxeles de la captura: con la grilla, el modelo rápido acertó 0 de 12 clics, y en píxeles 12 de 12. Licencia MIT, Copyright (c) 2026 Freefall contributors. Esta versión es modificada.
Textos en THIRD_PARTY_NOTICES.md (en la raíz de lexa-agent).
"""
import re

RIESGOS = ("ninguno", "enviar", "pagar", "borrar")
MIN_DIF_MUESTRA = 30     # suma de diferencias RGB que cuenta un píxel de la miniatura como cambiado
PASO_MINIATURA = 8       # un píxel de cada 8 en la miniatura
TOPE_MUESTRAS = 6        # cuántas muestras tienen que cambiar para decir que la pantalla cambió
_TROZO = 3 * 256         # muestras que se comparan de una vez (múltiplo de 3: nunca parte una muestra)

RE_ORDEN = re.compile(r"^(ABRIR|VENTANA|ESCRIBIR|TECLA|CLIC|DOBLE|ACERCAR|ESPERAR|LISTO|NECESITO)(?![\w])[ \t]*:?[ \t]*(.*)$", re.I)
RE_BORDES = re.compile(r"^[\s`*-]+|[\s`]+$")  # viñetas, comillas invertidas y espacios de los bordes
# Modo rápido: un renglón que quiso ser una orden y no lo es. Con número de lista («1. VENTANA: kwrite», «2) …») o que
# empieza con una palabra en mayúsculas seguida de dos puntos, de un número, de una barra o de nada («CLICK 100 100 200 120 |
# Panel», «TYPE: hola», «PASO 1: …»).
_VERBOS = r"(?i:abrir|ventana|escribir|tecla|clic|click|doble|acercar|esperar|listo|necesito)\b"
RE_PARECE_ORDEN = re.compile(r"^(?:\(?\d+\s*[°º.):\-]|\(?\d+\s+" + _VERBOS + r"|[A-Za-z]\s*[.)]\s+" + _VERBOS + r"|"
                             r"[A-ZÁÉÍÓÚÜÑ_]{3,}(?:\s*:|\s*\||\s+-?\d|\s*$))")
# Y las demás marcas de un paso mal escrito, que tampoco son un comentario: un verbo
# de orden en MAYÚSCULAS en cualquier lugar del renglón («• VENTANA: kwrite», «Paso 1: VENTANA: kwrite», «Primero VENTANA:
# kwrite», «[VENTANA: kwrite]»); una barra o cuatro números seguidos, que son una caja («Click 100 100 200 120 | Panel»);
# una etiqueta con dos puntos al empezar («Type: hola», «GO: kwrite», «Paso 2: …»); una primera palabra toda en mayúsculas
# («OPEN kwrite»); o un renglón que empieza con una viñeta o cualquier otro signo («→ …», «> …», «# …», «✅ …»).
RE_VERBO_SUELTO = re.compile(r"(?<![^\W_])(?:ABRIR|VENTANA|ESCRIBIR|TECLA|CLIC|DOBLE|ACERCAR|ESPERAR|LISTO|NECESITO)(?![^\W_])")
RE_CAJA_SUELTA = re.compile(r"\||(?:\d+(?:[.,]\d+)?[\s,;x]+){3}\d")
RE_ETIQUETA = re.compile(r"^(?:\w+\s*:|\w+\s+\d+\s*[:,.)\-])")
RE_GRITO = re.compile(r"^(?!OK\b)[A-ZÁÉÍÓÚÜÑ_]{2,}(?![a-záéíóúüñ\w])")
RE_SIGNO = re.compile(r"^[^\w\s¿¡]")
# Más formas de un paso mal escrito que se seguían perdiendo calladas: el número o la
# letra de una lista delante de una orden («1 abrir kwrite», «1° abrir kwrite», «a. abrir kwrite»: arriba, en
# RE_PARECE_ORDEN; un comentario que empieza con un número, «3 pasos y listo:», sigue siendo un comentario); el
# verbo pegado con un guion bajo («VENTANA_kwrite»: arriba, en RE_VERBO_SUELTO); «Paso 1 - …» y «Paso 1, …» (arriba, en
# RE_ETIQUETA); el nombre de una orden con dos puntos en cualquier lugar («La ventana: kwrite», «Luego el paso: abrir
# kwrite»); y un renglón que es solo una tecla («Enter», «Tab», «ctrl+a», «Press enter», «Presiono ctrl+f»).
_ORDENES = r"(?:abrir|ventana|escribir|tecla|clic|click|doble|acercar|esperar)"
RE_ORDEN_DENTRO = re.compile(rf"\b{_ORDENES}\s*:|:\s*{_ORDENES}\b", re.I)
_MOD = r"(?:ctrl|control|alt|shift|may[uú]s(?:culas)?|super|win|cmd|meta)\s*[+\-]\s*"
_TECLA = r"(?:enter|intro|return|tab|tabulador|esc|escape|espacio|space|supr|suprimir|delete|del|backspace|retroceso|f\d{1,2})"
RE_SOLO_TECLA = re.compile(rf"^(?:(?:press|hit|presiono|presionar|presion[aá]|aprieto|apretar|apret[aá]|pulso|pulsar|puls[aá]|"
                           rf"tecla|key)\s+)?(?:(?:{_MOD})+\w+|{_TECLA})[\s.!]*$", re.I)
# Lo que no es nada: la apertura o el cierre de un bloque de código («```», «```text») o una etiqueta de envoltorio sola
# («<thinking>», «</respuesta>»). Lista cerrada: cualquier otra cosa entre «<» y «>» puede ser un paso mal escrito
# («<VENTANA:kwrite>», «<enter>») y eso corta, no se pierde callado.
RE_ADORNO = re.compile(r"^(?:```(?:text|txt|plaintext|plain|bash|sh|shell|console|markdown|md|yaml|json|xml|none|output|salida)?|"
                       r"</?(?:thinking|think|thought|thoughts|reasoning|razonamiento|pensamiento|scratchpad|plan|answer|respuesta|"
                       r"response|output|salida|result|resultado|commands|comandos|ordenes|steps|pasos|actions|acciones)>)$", re.I)
# Un comentario que anuncia ir a otro lado o un clic («Abro kwrite», «Switch to kwrite», «click en Panel», «Voy a la
# ventana kwrite»). No tiene la forma de una orden y solo no corta nada; pero si lo PRIMERO que llega después es
# ESCRIBIR o TECLA, ese paso anunciado no llegó como orden y el texto caería en la ventana de antes: ahí corta (Lineas).
_ANUNCIA = (r"(?:abro|abrir|abriendo|abrir[eé]|lanzo|lanzar|enfoco|enfocar|cambi(?:o|ar) a|(?:voy|ir) a la ventana|"
            r"clic|click|clicks|clickear|clickeo|cliquear|cliqueo|toco)")
RE_MENCION = re.compile(rf"\b{_ANUNCIA}\b|^\W*(?:open|launch|switch|focus|go to|double.?click|tap)\b", re.I)
# Esas mismas palabras cuando no anuncian nada: negadas («no hace falta abrir nada», «sin hacer clic») o ya hechas («ya
# hice clic en el campo», «acabo de abrir el editor»). La negación tiene que estar pegada al verbo, con nada en el medio o
# solo palabras de una lista cerrada: «No veo el editor, lo abro» y «Como no está abierto abro kwrite» sí anuncian.
_ENTRE_NO = (r"(?:(?:hace falta|es necesario|necesito|preciso|tengo que|hay que|voy a|vamos a|debo|quiero|puedo|conviene|"
             r"hacer|hago|har[eé]|haga|doy|dar|le|lo|la|me|se|un|una|el|otro|otra|ning[uú]n|m[aá]s|que|a|de)\s+){0,4}")
RE_NO_ANUNCIA = re.compile(rf"\b(?:no|sin|nunca|tampoco)\s+{_ENTRE_NO}{_ANUNCIA}\b|"
                           r"\b(?:hice|hizo|hecho|di|dio|dado)\s+(?:(?:un|el|doble)\s+){0,2}(?:clic|click)\b|"
                           rf"\bacab(?:o|[eé]|a|amos)\s+de\s+(?:hacer\s+)?{_ANUNCIA}\b", re.I)
# Y una tecla que hace justo lo anunciado es ese paso, no falta nada: «Abro una pestaña nueva.» + TECLA: nueva-pestana.
CUMPLE_ANUNCIO = {"nueva-pestana": re.compile(r"pesta[ñn]a|\btabs?\b", re.I), "buscar": re.compile(r"busc|search|\bfind\b", re.I),
                  "direccion": re.compile(r"direcci|\burl\b|\bbarra\b|address", re.I)}
LARGO_ESCRIBIR = 2000    # letras de un ESCRIBIR; lo que pase de ahí no se escribe y se avisa


# En modo rápido, una orden que trae más de lo que el lector guarda no se hace a medias.
# Un ESCRIBIR con un verbo de orden y dos puntos dentro («ESCRIBIR: hola TECLA: enter») es una orden pegada, no un texto.
RE_VERBO_EN_TEXTO = re.compile(r"\b(?:ABRIR|VENTANA|ESCRIBIR|TECLA|CLIC|CLICK|DOBLE|ACERCAR|ESPERAR|LISTO|NECESITO)\s*:")


def pierde_resto(linea, a):
    """True si la orden trae más de lo que `parse` puede guardar: TECLA con dos teclas («TECLA: tab tab tab», «TECLA: direccion
    ESCRIBIR: x»), ESPERAR con algo detrás («ESPERAR a que cargue TECLA: enter»; puntos y números sí: «ESPERAR: 2») o
    ESCRIBIR, ABRIR o VENTANA con una orden dentro."""
    m = RE_ORDEN.match(RE_BORDES.sub("", linea))
    if not m:
        return False
    verbo, resto = m.group(1).upper(), m.group(2).strip()
    if verbo == "ESPERAR":
        return not re.fullmatch(r"[\d.\s]*", resto)
    if a["tipo"] == "tecla":
        return len(resto.split()) > 1  # una tecla por orden: «ctrl+a» sí, «ctrl + a» no (ahí parse se quedaría con «ctrl»)
    if a["tipo"] in ("escribir", "abrir", "ventana"):
        return bool(RE_VERBO_EN_TEXTO.search(resto))
    return False


def anuncia(linea):
    """True si ese comentario anuncia ir a otro lado o un clic (y no lo niega ni lo da por hecho)."""
    return bool(RE_MENCION.search(RE_NO_ANUNCIA.sub(" ", linea)))


def parece_orden(linea):
    """True si un renglón que no se pudo leer como orden igual tiene la forma de un paso (modo rápido): no es el
    comentario de la IA, y lo que sigue contaba con él."""
    cruda, limpia = linea.strip(), RE_BORDES.sub("", linea)
    return bool(RE_PARECE_ORDEN.match(limpia) or RE_VERBO_SUELTO.search(cruda) or RE_CAJA_SUELTA.search(cruda)
                or RE_ETIQUETA.match(limpia) or RE_GRITO.match(limpia) or RE_SIGNO.match(cruda)
                or RE_ORDEN_DENTRO.search(cruda) or RE_SOLO_TECLA.match(limpia))


def caja_valida(nums, ancho, alto):
    """[x0, y0, x1, y1] en píxeles de la captura, o None si no tiene sentido (fuera de la imagen o vacía)."""
    if len(nums) != 4:
        return None
    x0, y0, x1, y1 = nums
    return [x0, y0, x1, y1] if 0 <= x0 < x1 <= ancho and 0 <= y0 < y1 <= alto else None


def _campo(partes, i):
    """Un campo opcional de CLIC: "" si falta o es un guion."""
    if len(partes) <= i:
        return ""
    v = partes[i].strip()
    return "" if v in ("", "-") else v


def parse(linea, ancho, alto):
    """Una línea de comando -> acción para voz_escritorio.correr; None si no es un comando (un comentario de la IA), y
    {"tipo": "invalido"} si empieza como una orden pero no se puede leer.

    Formas (la IA escribe una por línea):
      ABRIR: app | VENTANA: nombre | ESCRIBIR: texto | TECLA: nombre | ESPERAR
      CLIC x0 y0 x1 y1 | etiqueta | cartel | riesgo      (DOBLE, igual; coordenadas en píxeles de la captura)
      LISTO: lo que quedó | evidencia                     NECESITO: qué falta
      ACERCAR x0 y0 x1 y1                                 mirar de cerca esa zona
    """
    s = RE_BORDES.sub("", linea)
    m = RE_ORDEN.match(s)
    if not m:
        return None
    verbo, resto = m.group(1).upper(), m.group(2).strip()
    # Empieza como una orden pero no se puede leer (una caja fuera de la imagen, un verbo sin nada): se avisa, no se pierde
    # en silencio. Si no, un `LISTO` que venía después podía darse por bueno con un paso sin hacer.
    invalida = {"tipo": "invalido", "texto": " ".join(s.split())[:80]}
    if verbo == "ABRIR" and resto:
        return {"tipo": "abrir", "texto": resto[:80]}
    if verbo == "VENTANA" and resto:
        return {"tipo": "ventana", "texto": resto[:80]}
    if verbo == "ESCRIBIR" and resto:
        # cortado: el texto era más largo que el tope; se avisa en la historia en vez de perder el final callado
        return {"tipo": "escribir", "texto": resto[:LARGO_ESCRIBIR], **({"cortado": True} if len(resto) > LARGO_ESCRIBIR else {})}
    if verbo == "TECLA" and resto:
        return {"tipo": "tecla", "tecla": resto.split()[0].lower()}
    if verbo == "ESPERAR":
        return {"tipo": "esperar"}
    if verbo == "NECESITO" and resto:
        return {"tipo": "necesito", "texto": resto[:300]}
    if verbo == "LISTO":
        texto, _, evidencia = resto.partition(" | ")
        return {"tipo": "listo", "texto": texto.strip()[:600], "evidencia": evidencia.strip()[:300]}
    if verbo in ("CLIC", "DOBLE", "ACERCAR"):
        partes = resto.split("|")
        nums = partes[0].replace(",", " ").split()
        try:
            numeros = [float(n) for n in nums]
        except ValueError:
            return invalida
        caja = caja_valida(numeros, ancho, alto)
        if caja is None:
            return invalida
        if verbo == "ACERCAR":
            return {"tipo": "acercar", "caja": caja}
        # Solo vacío, guion o «ninguno» son «sin riesgo». Cualquier otra cosa se pasa tal cual (ej. «pagar.» con punto):
        # riesgo_clic la trata como riesgo y pregunta. Antes se descartaba y el clic salía sin preguntar.
        riesgo = _campo(partes, 3).lower()
        while len(partes) > 4 and not partes[-1].strip():
            partes.pop()
        if len(partes) > 4:
            # Una barra dentro de la etiqueta corre los campos: el riesgo es el último («Plan A | B | - | pagar»). Si el cuarto
            # ya era un riesgo y el último no dice nada, queda el cuarto. En modo rápido esto ni llega (ver Lineas).
            ultimo = _campo(partes, len(partes) - 1).lower()
            if ultimo not in ("", "ninguno") or riesgo.rstrip(". ") not in RIESGOS[1:]:
                riesgo = ultimo
            # La etiqueta es todo menos los dos últimos campos (cartel y riesgo): así «Comprar» queda en la etiqueta y pregunta.
            # Con 5 campos no se sabe cuál sobra (etiqueta o cartel) y sigue como antes: etiqueta = primer campo.
            etiqueta = " | ".join(p.strip() for p in partes[1:-2]).strip()[:80] if len(partes) > 5 else _campo(partes, 1)[:80]
        else:
            etiqueta = _campo(partes, 1)[:80]
        return {"tipo": "doble_clic" if verbo == "DOBLE" else "clic", "caja": caja,
                "etiqueta": etiqueta, "cartel": _campo(partes, 2)[:160],
                "riesgo": riesgo[:40]}
    return invalida


class Lineas:
    """Pedazos de texto de la IA -> órdenes completas, en cuanto termina cada línea. Lo que no es un comando se cuenta y no se hace.

    estricto (modo rápido): lo que se pierde se avisa con un paso {"tipo": "invalido"}, y el lazo corta ahí el turno: si se
    pierde en silencio, lo que sigue se hace sobre una pantalla que no es la que la IA esperaba. Vale para:
    - una orden que no se puede leer (una caja fuera de la imagen);
    - una orden que no está en mayúsculas («Abrir kwrite», «Listo.»): así escrita puede ser una frase y no una orden;
    - cualquier renglón que no es una orden DESPUÉS de la primera (una lista escrita en varios renglones, «2. TECLA: enter»);
    - ANTES de la primera, los que quisieron ser una orden y no lo son (parece_orden: «1. VENTANA: kwrite», «CLICK 100
      100 200 120 | Panel», «• VENTANA: kwrite», «Type: hola», «Enter»). Antes se perdían callados y lo que seguía se hacía
      igual, en otra ventana o sin el clic. El resto de lo que viene antes de la primera orden
      (una frase común, sin ninguna de esas marcas) es el comentario de la IA y no cuenta, como siempre;
    - y la primera orden misma, si es ESCRIBIR o TECLA y ese comentario anunciaba ir a otro lado o un clic (RE_MENCION:
      «Abro kwrite», «Switch to kwrite»): el paso anunciado no llegó como orden.
    Sin estricto (modo clásico) todo eso se descarta sin avisar, como siempre."""

    def __init__(self, ancho, alto, estricto=False):
        self.ancho, self.alto, self.estricto = ancho, alto, estricto
        self.resto = ""
        self.descartadas = 0
        self.hubo_orden = False
        self.mencion = ""    # estricto: el comentario de antes de la primera orden que anunciaba ir a otro lado o un clic
        self.prosa_antes = None  # estricto: el primer comentario (prosa) antes de la primera orden, si lo hubo

    def alimentar(self, pedazo):
        self.resto += pedazo
        salida = []
        while "\n" in self.resto:
            linea, self.resto = self.resto.split("\n", 1)
            salida += self._linea(linea)
        return salida

    def cerrar(self):
        """Al terminar la IA: la última línea, aunque no tenga salto."""
        linea, self.resto = self.resto, ""
        return self._linea(linea)

    def _linea(self, linea):
        if not linea.strip():
            return []
        a = parse(linea, self.ancho, self.alto)
        # Una orden con más de lo que se puede guardar corta el turno (no se hace a medias)
        if self.estricto and a is not None and a["tipo"] not in ("clic", "doble_clic", "invalido") and pierde_resto(linea, a):
            a = {"tipo": "invalido", "texto": " ".join(linea.split())[:80]}
        # Un CLIC con más de 4 campos (una barra dentro de la etiqueta, «Plan A | B | - | pagar») no
        # se sabe qué campo es el riesgo: en modo rápido no se toca a ciegas
        # Una barra suelta al final no es un campo más.
        if self.estricto and a is not None and a["tipo"] in ("clic", "doble_clic"):
            if re.sub(r"\|\s*$", "", RE_BORDES.sub("", linea)).count("|") > 3:
                a = {"tipo": "invalido", "texto": " ".join(linea.split())[:80]}
            elif a["riesgo"].strip(" .-—–_") in ("", "ninguno"):  # «ninguno.» o «—»: sin riesgo
                a["riesgo"] = ""
        limpia = RE_BORDES.sub("", linea)
        if self.estricto and a is not None and a["tipo"] != "invalido" and not RE_ORDEN.match(limpia).group(1).isupper():
            a = {"tipo": "invalido", "texto": " ".join(limpia.split())[:80]}
        if a is not None and a["tipo"] != "invalido":
            primera, self.hubo_orden = not self.hubo_orden, True
            if self.estricto and primera and self.prosa_antes and a["tipo"] in ("escribir", "tecla"):
                return [{"tipo": "invalido", "texto": self.prosa_antes}]
            if self.estricto and primera and self.mencion and a["tipo"] in ("escribir", "tecla"):
                hace = CUMPLE_ANUNCIO.get(a.get("tecla")) if a["tipo"] == "tecla" else None
                if not (hace and hace.search(self.mencion)):
                    return [{"tipo": "invalido", "texto": self.mencion}]  # el paso anunciado no llegó: lo que se escribe iría a otro lado
            return [a]
        self.descartadas += 1
        if not self.estricto:
            return []
        if a is None:
            if (not re.search(r"\w", linea) or RE_ADORNO.match(linea.strip())
                    or not self.hubo_orden and not parece_orden(linea)):
                if not self.hubo_orden and re.search(r"\w", linea) and not RE_ADORNO.match(linea.strip()) and self.prosa_antes is None:
                    # Un comentario antes de la primera orden; si esa orden es ESCRIBIR o TECLA, el
                    # comentario puede haber anunciado otra ventana («Entro en Kate y escribo.»): ahí corta el turno
                    self.prosa_antes = " ".join(linea.split())[:80]
                if not self.hubo_orden and not self.mencion and anuncia(linea):
                    self.mencion = " ".join(linea.split())[:80]
                return []  # una raya suelta, un adorno, o el comentario de antes de la primera orden
            a = {"tipo": "invalido", "texto": " ".join(linea.split())[:80]}
        return [a]


# ------------------------------------------------------------------ cambio de pantalla

def miniatura(pix, ancho, alto, paso=PASO_MINIATURA, zona=None):
    """Una muestra chica de una captura RGB cruda (grim -t ppm): un píxel cada `paso`. Son bytes RGB, 3 por muestra.
    zona (x0, y0, x1, y1 en píxeles): solo esa parte, p. ej. la ventana en la que se trabaja (una terminal que escribe al
    lado no cuenta como "la pantalla todavía cambia")."""
    x0, y0, x1, y1 = zona or (0, 0, ancho, alto)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(ancho, x1), min(alto, y1)
    if x0 >= x1 or y0 >= y1:
        return b""
    # Por renglón, tres cortes con salto (rojo, verde y azul de cada muestra) en vez de un corte por muestra: da los mismos
    # bytes y una pantalla de 2880x1800 pasa de ~20 ms a ~1 ms (se saca dos veces por mirada y dos por paso de teclado).
    salto, n, largo = paso * 3, (x1 - x0 + paso - 1) // paso, (x1 - x0) * 3
    trozos = []
    for y in range(y0, y1, paso):
        fila = bytes(pix[(y * ancho + x0) * 3:(y * ancho + x1) * 3])
        if len(fila) != largo:  # captura más corta de lo que dice: lo que falta cuenta como negro
            fila = fila.ljust(largo, b"\0")
        t = bytearray(n * 3)
        t[0::3], t[1::3], t[2::3] = fila[0::salto], fila[1::salto], fila[2::salto]
        trozos.append(t)
    return b"".join(trozos)


def hubo_cambio(a, b, tope=TOPE_MUESTRAS):
    """True si entre dos miniaturas cambiaron más de `tope` muestras. Si no se puede comparar (None o tamaños distintos), True:
    no se da por quieta una pantalla que no se pudo mirar."""
    if not a or not b or len(a) != len(b):
        return True
    if a == b:  # lo más común cuando la pantalla está quieta: ni un byte distinto
        return False
    n = 0
    for j in range(0, len(a), _TROZO):  # de a pedazos: los que son iguales (casi todos) no se recorren muestra por muestra
        ta, tb = a[j:j + _TROZO], b[j:j + _TROZO]
        if ta == tb:
            continue
        for i in range(0, len(ta) - 2, 3):
            if abs(ta[i] - tb[i]) + abs(ta[i + 1] - tb[i + 1]) + abs(ta[i + 2] - tb[i + 2]) > MIN_DIF_MUESTRA:
                n += 1
                if n > tope:
                    return True
    return False



ANIMACION = 0.01         # hasta esta parte de la pantalla moviéndose es un cursor, un reloj o un ícono que gira


def solo_animacion(a, b):
    """True si lo que cambió entre dos miniaturas es tan poco que la pantalla ya está cargada."""
    if not a or not b or len(a) != len(b):
        return False
    return not hubo_cambio(a, b, tope=max(TOPE_MUESTRAS, int(len(a) / 3 * ANIMACION)))


# ------------------------------------------------------------------ ¿el scroll movió la página?
# Idea de Opensky (https://github.com/saadkamal/opensky, app/controls/outcome.js, commit 20b21ac1b82d2a05b92a70ff3d1d26b76f81ac3a,
# MIT, Copyright (c) 2026 Saad Kamal and Opensky contributors):
# votar cuánto se corrió cada renglón, así un video o un reloj no pasan por scroll. Reescrito para capturas crudas.
BANDAS = 8               # columnas en que se parte la ventana: un costado fijo o un video no tapan al resto
MIN_VOTOS = 12           # renglones que tienen que haberse corrido lo mismo
QUIETO = 0.7             # con esta parte igual y nada corrido, la página no se movió


def se_movio(antes, despues, zona, hacia):
    """¿La página se corrió entre dos capturas crudas (ancho, alto, píxeles)? hacia: 1 = bajó, -1 = subió.
    True si se corrió para ese lado, False si quedó en el lugar (aunque algo adentro se mueva), None si no se sabe."""
    if not antes or not despues or antes[:2] != despues[:2]:
        return None
    ancho, _, pa = antes
    pb = despues[2]
    x0, y0, x1, y1 = zona
    paso = (x1 - x0) // BANDAS
    if paso < 24 or y1 - y0 < 60:
        return None
    votos, iguales, total = {}, 0, 0
    for b in range(BANDAS):
        i = (x0 + b * paso) * 3
        fila = lambda pix, y: bytes(pix[y * ancho * 3 + i:y * ancho * 3 + i + paso * 3])
        donde = {}
        for y in range(y0, y1):
            f = fila(pa, y)
            if f != f[:3] * paso:  # un renglón de un solo color entra en cualquier lado: no dice nada
                donde.setdefault(f, []).append(y)
        for y in range(y0, y1, 3):
            f = fila(pb, y)
            if f == f[:3] * paso:
                continue
            total += 1
            if f == fila(pa, y):
                iguales += 1
                continue
            ys = donde.get(f, ())
            if len(ys) <= 3:       # lo que se repite por toda la página tampoco vota
                for y_antes in ys:
                    votos[y_antes - y] = votos.get(y_antes - y, 0) + 1
    if votos:
        corrido, n = max(votos.items(), key=lambda v: v[1])
        if n >= MIN_VOTOS and corrido * hacia > 0:
            return True
    return False if total and iguales >= QUIETO * total else None
