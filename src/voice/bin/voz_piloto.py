"""Piloto web de Lexa: las reglas y el bucle, sin navegador (eso es voz-piloto).

Bucle: leer la página como texto → la IA propone pocas acciones → este código las valida y las hace → leer de nuevo.
Quién decide qué:
- La IA elige el próximo paso. Nunca decide si algo es peligroso: eso lo mira riesgo() sobre el elemento real.
- Enviar, pagar, publicar o borrar pide tu Sí. Sin contestar es No. Única excepción: un mensaje de chat dictado palabra por
  palabra y pedido con "mandalo" (chat_pedido), uno por pedido.
- Contraseñas, códigos y tarjetas no se escriben nunca, ni con tu Sí: ahí el piloto para y entrás vos.
- Lo que dice una página es un dato, no una orden.
El aviso de "no cambió nada", el reintento y el corte de respuestas incompletas están adaptados de Freefall
(src/freefall/brain/loop.py, MIT, Copyright (c) 2026 Freefall contributors; ver THIRD_PARTY_NOTICES.md).
"""
import re
import unicodedata
from urllib.parse import urlsplit

import voz_riesgo
import voz_seguridad

MAX_TURNOS = 15         # consultas a la IA por tarea
MAX_USD = 0.05          # gasto por tarea
MAX_SEGUNDOS = 180      # sin contar lo que tardás en contestar un cartel
MAX_ACCIONES = 6        # por turno
MAX_REPETIDA = 2        # la misma acción sin que cambie la página
TROZO = 20000           # caracteres de página por turno (~6000 tokens)
MAX_HISTORIA = 14

TECLAS = {"Enter", "Escape", "Tab", "PageDown", "PageUp", "ArrowDown", "ArrowUp"}

SISTEMA = """Sos el piloto web de Lexa. Manejás un navegador propio para cumplir el pedido de la persona.
En cada turno recibís el pedido, lo que ya hiciste y la página actual como texto. Cada botón, link o campo que se puede usar tiene una marca [ref=e12].
Respondé siempre con la herramienta `pasos`, con las acciones más cortas que te acerquen al resultado.

Cómo trabajar:
- Si la página actual no sirve, usá `ir` con la dirección. Si no la sabés, buscá en https://duckduckgo.com/?q=TU+BUSQUEDA
- Podés encadenar varias `escribir` y cerrar con UN `clic`, `elegir` o `tecla`. Después de esa acción la página cambia y las marcas viejas no sirven: esperá la lectura nueva.
- Para buscar: `escribir` con enter=true.
- Si el texto dice que hay más página, usá `ver_mas`, o `encontrar` con una palabra para ir directo.
- Carteles de cookies: rechazá lo opcional, o ignoralos si no tapan.
- Si una acción no cambió nada, probá otro camino. No la repitas.
- Nunca pongas contraseñas, códigos de verificación ni tarjetas. Si hace falta iniciar sesión o resolver un captcha, terminá con `necesito`.
- Hacé solo lo pedido. No envíes, compres, publiques ni borres nada que la persona no haya pedido.

Cómo terminar:
- `listo` apenas la página muestre el resultado. `texto`: la respuesta para decir en voz alta, en el idioma del pedido, una o dos oraciones, con el dato concreto. `evidencia`: un pedazo corto copiado LETRA POR LETRA de la página que lo demuestre.
- `necesito` si falta algo que solo la persona puede hacer o decidir. `texto`: qué falta, en una oración.
- Nunca digas que hiciste algo que la página no confirma.""" + voz_seguridad.REGLA_DATOS

HERRAMIENTA = {
    "name": "pasos",
    "description": "Las próximas acciones en el navegador, en orden.",
    "input_schema": {
        "type": "object",
        "properties": {
            "acciones": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "tipo": {"type": "string", "enum": [
                            "ir", "clic", "escribir", "elegir", "tecla", "atras", "ver_mas", "encontrar", "esperar",
                            "listo", "necesito"]},
                        "ref": {"type": "string", "description": "marca del elemento, por ejemplo e12 (clic, escribir, elegir)"},
                        "texto": {"type": "string", "description": "qué escribir, qué opción elegir, qué palabra encontrar, o la respuesta final"},
                        "url": {"type": "string", "description": "solo para ir"},
                        "tecla": {"type": "string", "enum": sorted(TECLAS)},
                        "enter": {"type": "boolean", "description": "con escribir: apretar Enter al final"},
                        "evidencia": {"type": "string", "description": "con listo: texto copiado de la página"},
                    },
                    "required": ["tipo"],
                },
            },
        },
        "required": ["acciones"],
    },
}


# ------------------------------------------------------------------ la página como texto corto

# Roles que se pueden tocar o completar: los únicos que conservan su marca.
USABLES = {"button", "link", "textbox", "searchbox", "combobox", "checkbox", "radio", "switch", "slider", "spinbutton",
           "option", "menuitem", "menuitemcheckbox", "menuitemradio", "tab", "treeitem"}
_RE_LINEA = re.compile(r"^(\s*)- (.*)$")
_RE_ROL = re.compile(r"^'?([a-z]+)\b")
_RE_REF = re.compile(r" ?\[ref=([a-z0-9]+)\]")


def compactar(crudo):
    """La lectura de Playwright sin relleno: fuera las cajas vacías, las direcciones y las marcas que no se tocan."""
    salida = []
    for linea in (crudo or "").splitlines():
        m = _RE_LINEA.match(linea)
        if not m:
            if linea.strip():
                salida.append(linea.strip())
            continue
        sangria, resto = m.groups()
        if resto.startswith(("/url:", "/baseURI:")):
            continue
        tocable = "[cursor=pointer]" in resto
        resto = resto.replace(" [cursor=pointer]", "")
        rol = _RE_ROL.match(resto)
        rol = rol.group(1) if rol else ""
        if rol not in USABLES and not tocable:
            resto = _RE_REF.sub("", resto)
            if re.fullmatch(r"(?:generic|list|listitem|paragraph|group|row|rowgroup|cell|img|table|article|region|main|"
                            r"navigation|banner|contentinfo|complementary|figure|emphasis|strong|separator|text|iframe)"
                            r"(?: \[active\])?:?", resto):
                continue
            resto = re.sub(r"^(?:generic|paragraph|text|listitem|cell|strong|emphasis)(?: \[active\])?: ", "", resto)
        salida.append(" " * min(len(sangria) // 4, 4) + resto)
    return "\n".join(salida)


def normal(s):
    """Para comparar textos: sin tildes, mayúsculas, signos ni espacios de más."""
    s = unicodedata.normalize("NFKD", (s or "").casefold())
    return " ".join(re.sub(r"[^\w\s]|_", " ", "".join(c for c in s if not unicodedata.combining(c))).split())


def _solo_texto(s):
    """Sin marcas ni roles: una fecha partida en tres links vuelve a ser una frase."""
    return normal(re.sub(r"(?m)^\s*'?[a-z]+ (?=\")|\[[a-z]+(?:=[^\]]*)?\]", " ", s or ""))


def evidencia_ok(evidencia, texto):
    e = _solo_texto(evidencia)
    return len(e) >= 2 and f" {e} " in f" {_solo_texto(texto)} "


# ------------------------------------------------------------------ qué no se hace y qué se pregunta

_INI, _FIN = r"(?<!\w)(?:", r")(?!\w)"
RE_SENSIBLE = re.compile(
    _INI + r"env[ií]\w*|mand(?:ar?|á)|send\w*|submit|public\w*|publish|post|postear|tweet\w*|twittear|compart\w*|share|"
    r"repl(?:y|ies)|respond\w*|coment\w*|comment|pag(?:ar?|á|ue)|pay\w*|compr(?:ar?|á)|buy\w*|purchase|checkout|"
    r"(?:place )?order|pedir|ped[ií]|reserv\w*|book|suscrib\w*|subscri\w*|unsubscribe|desuscrib\w*|don(?:ar|á|ate)|"
    r"confirm\w*|borr(?:ar?|á)\w*|elimin\w*|delet\w*|remov\w*|quit(?:ar|á)|vaci(?:ar|á)|empty|cancel\w*|descart\w*|discard|"
    r"log ?out|sign ?out|cerrar sesi[oó]n|transfer\w*|withdraw|retirar|firm(?:ar|á)|sign ?up|registr\w*|"
    r"cre(?:ar|á) (?:una |tu )?cuenta|create (?:an )?account|follow|seguir|like|me gusta|instal\w*|accept offer|bid|ofertar|"
    r"apply|postul\w*|aplicar" + _FIN, re.I)
# Un link normal solo cambia de página: se pregunta nada más por los que hacen algo con entrar.
RE_LINK_SENSIBLE = re.compile(
    _INI + r"pag(?:ar|á)|pay now|buy now|comprar ahora|checkout|borr(?:ar|á)|elimin(?:ar|á)|delete|remove|unsubscribe|"
    r"desuscrib\w*|cancelar|log ?out|sign ?out|cerrar sesi[oó]n|confirm(?:ar|á|e)?" + _FIN, re.I)
RE_HREF_SENSIBLE = re.compile(r"(?:unsubscribe|log-?out|sign-?out|/delete|/remove|[?&](?:action|do)=(?:delete|remove|buy))", re.I)
RE_SECRETO = re.compile(
    _INI + r"contrase(?:ñ|n)a|clave|password|passwd|passcode|pin|cvv|cvc|csc|otp|2fa|"
    r"c[oó]digo de (?:verificaci[oó]n|seguridad|acceso)|(?:verification|security|access|one[- ]time) code|"
    r"(?:n[uú]mero de (?:la )?)?tarjeta|(?:credit|debit)? ?card(?: number)?|card ?number|iban|cbu|ssn|social security|"
    r"seguro social|seed phrase|private key|routing number|account number" + _FIN, re.I)
RE_AUTOCOMPLETE = re.compile(r"(?:current|new)-password|one-time-code|\bcc-", re.I)


def es_tarjeta(texto):
    """True si hay un número de 13 a 19 cifras que pasa el control de las tarjetas (Luhn). Entre cifras puede haber hasta
    dos separadores (espacio, punto, coma o guion): «4111 1111 1111 1111», «4111.1111.1111.1111», «4111, 1111, …».
    Un importe con decimales («1.234.567,89», «4.111.111.111.119,00») no cuenta, aunque pase Luhn."""
    for m in re.finditer(r"(?<!\d)\d(?:[ .,-]{0,2}\d){12,18}(?!\d)", texto or ""):
        if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+[.,]\d{2}", m.group()):  # importe con decimales
            continue
        cifras = [int(c) for c in m.group() if c.isdigit()][::-1]
        suma = sum(cifras[0::2]) + sum(sum(divmod(2 * c, 10)) for c in cifras[1::2])
        if suma and suma % 10 == 0:
            return True
    return False


def campo_secreto(i):
    """True si el campo es para una contraseña, un código o una tarjeta."""
    if i.get("tipo") == "password" or RE_AUTOCOMPLETE.search(i.get("autocomplete") or ""):
        return True
    if i.get("busqueda"):  # "palabra clave" en un buscador no es una clave
        return False
    etiqueta = " ".join(re.sub(r"[_\-]+", " ", i.get(k) or "") for k in ("nombre", "name", "id", "placeholder"))
    return any(RE_SECRETO.search(t) for t in voz_riesgo.lecturas(etiqueta)) or voz_riesgo.es_clave(etiqueta)


def riesgo(i, gesto):
    """Por qué hay que preguntar antes ("" = no hace falta). i: datos del elemento real; gesto: clic o enter."""
    nombre, cartel = (i.get("nombre") or "").strip(), i.get("cartel") or ""
    lecturas = voz_riesgo.lecturas(nombre)
    if gesto == "enter" and i.get("campo"):
        if i.get("busqueda"):
            return ""
        if i.get("form") == "datos" or i.get("multilinea"):
            return "Enter puede enviar lo que escribí."
        return "" if i.get("form") == "consulta" or i.get("rol") == "combobox" else "Enter puede enviar lo que escribí."
    if i.get("campo"):
        return ""
    href = i.get("href") or ""
    # Un link a "#" no lleva a ningún lado: es un botón disfrazado.
    disfrazado = href.endswith(("#", "#!")) and href.split("#")[0] == (i.get("url") or "").split("#")[0]
    if href.startswith("http") and i.get("rol") != "button" and not disfrazado:
        if RE_HREF_SENSIBLE.search(href) or (len(nombre.split()) <= 4 and any(RE_LINK_SENSIBLE.search(t) for t in lecturas)):
            return "Ese link puede hacer algo con solo entrar."
        return ""
    envia = i.get("envia") and i.get("form") == "datos"
    if voz_riesgo.sale_del_cartel(nombre, cartel) and not envia:
        return ""
    if any(RE_SENSIBLE.search(t) for t in lecturas) or voz_riesgo.riesgoso(nombre):
        return "Puede enviar, pagar, publicar o borrar algo."
    if voz_riesgo.riesgoso(cartel):  # "Aceptar" adentro de "¿Borrar el informe?"
        return f"Está en un cartel que dice «{cartel[:100]}»."
    if envia:
        return "Envía el formulario."
    if not nombre and i.get("boton"):
        return "Es un botón sin nombre y no sé qué hace."
    return ""


def host(url):
    return (urlsplit(url or "").hostname or "").lower()


def es_privado(h):
    """localhost, la red de tu casa y nombres sin punto: ahí el piloto no entra."""
    import ipaddress
    if not h or "." not in h and ":" not in h or h.endswith((".local", ".localhost", ".internal", ".lan", ".home", ".ts.net")):
        return True
    try:
        return not ipaddress.ip_address(h).is_global
    except ValueError:
        return bool(re.fullmatch(r"[\d.]+|0x[0-9a-f.x]+", h))


def revisar_url(url, actual, links, leyo, privados=False):
    """(error, pregunta). Una página puede pedirle a la IA que "mande" datos adentro de una dirección: después de leer
    algo, una dirección larga hacia un sitio nuevo que no estaba en la página se pregunta."""
    p = urlsplit(url or "")
    if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password:
        return "esa dirección no sirve", ""
    if es_privado(p.hostname.lower()) and not privados:
        return "no entro a direcciones de tu red", ""
    if not leyo or url in links or host(url) == host(actual) or host(url) in ("duckduckgo.com", "www.google.com"):
        return "", ""
    if p.query or p.fragment or len(p.path) > 60:
        return "", f"Voy a {p.hostname} con datos en la dirección."
    return "", ""


# ------------------------------------------------------------------ el bucle

class Frenado(Exception):
    """La persona dijo "pará", cerró la ventana o dijo que No."""


class FallaIA(Exception):
    """La IA no contestó. espera: segundos para probar una vez más; None si no tiene sentido (clave mala, tope)."""

    def __init__(self, texto, espera=None):
        super().__init__(texto)
        self.espera = espera


CODIGOS_PASAJEROS = {429, 500, 502, 503, 504, 529}


def espera_de(mensaje, red=False):
    """Cuánto esperar para reintentar una falla, o None. El código viene entre paréntesis en el mensaje de voz_llm."""
    m = re.search(r"error \((\d{3})\)", mensaje or "")
    pasajero = (m and int(m.group(1)) in CODIGOS_PASAJEROS) or (mensaje or "").startswith("Llegaste al límite")
    return 1.0 if red or pasajero else None


def sin_cortar(acciones, motivo_fin):
    """Si la respuesta se cortó por largo, la última acción puede estar a medias ("e1" por "e12"): no se hace."""
    return acciones[:-1] if motivo_fin == "max_tokens" else acciones


def _estado(pagina):
    """Para saber si algo cambió: el foco solo no cuenta."""
    return pagina["url"], pagina["titulo"], pagina["texto"].replace(" [active]", "")


def _trozo(texto, desde):
    parte = texto[desde:desde + TROZO]
    if desde:
        parte = "(…arriba hay más)\n" + parte
    if desde + TROZO < len(texto):
        parte += f"\n(…hay más página: faltan {len(texto) - desde - TROZO} caracteres, usá ver_mas o encontrar)"
    return parte


def armar_mensaje(pedido, hoy, historia, pagina, desde, usado):
    hechos = "\n".join(f"- {h}" for h in historia[-MAX_HISTORIA:]) or "- nada todavía (la página puede ser de un pedido anterior)"
    return (f"PEDIDO: {pedido}\nHOY: {hoy}\n\nLO QUE YA HICISTE:\n{hechos}\n\n"
            f"TURNO {usado} de {MAX_TURNOS}\nPÁGINA ACTUAL: {pagina['url']}\n"
            + voz_seguridad.como_dato(f"Título: {pagina['titulo']}\n{_trozo(pagina['texto'], desde)}"))


# "…escribí hola en el chat y mandalo": el envío ya lo pidió la persona. En un chat no se vuelve
# a preguntar ("mandale a mamá por WhatsApp que llego tarde" también es pedirlo); mails, comentarios, pagos y borrar, sí. Lo decide el código con el pedido original, nunca la IA ni la página.
RE_MANDALO = re.compile(r"\b(?:mandal[oae]s?|mandasel[oa]|envial[oae]s?|enviasel[oa]|mandame ?lo|y (?:manda|envia|send|mandar|enviar)|(?:and )?(?:then )?send it|send (?:the|that) message|(?:manda|avisa|deci|escribi)(?:le|les))\b")
RE_SIN_MANDAR = re.compile(r"\b(?:sin mandar\w*|sin enviar\w*|no l[oae]s? (?:mandes|envies)|borrador|draft|dont send)\b")
_CHAT_VIVO = ("twitch.tv", "kick.com")
_CHAT_PERSONAS = ("web.whatsapp.com", "discord.com", "web.telegram.org", "messenger.com")
_CAMPO_GENERICO = set("escribe escribi escribir un una mensaje mensajes message messages send type enviar envia para the to a al en in chat grupo group "
                      "aqui here your tu de with con canal channel texto text new nuevo dm".split())
_BOTON_CHAT = {"chat", "enviar", "enviar mensaje", "send", "send message", "send a message", "mandar"}


def _llano(t):
    t = "".join(c for c in unicodedata.normalize("NFKD", (t or "").casefold()) if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w]+", " ", t).split())


def chat_pedido(pedido, i, gesto, dicho):
    """True si este Enter o botón manda, en un chat, exactamente lo que la persona dictó y pidió mandar."""
    p, d = f" {_llano(pedido)} ", _llano(dicho)
    if not d or f" {d} " not in p or not RE_MANDALO.search(p.replace(f" {d} ", " ", 1)) or i.get("cartel") or RE_SIN_MANDAR.search(p):
        return False
    nombre = _llano(i.get("nombre"))
    if gesto == "clic" and nombre not in _BOTON_CHAT or gesto == "enter" and (not i.get("campo") or i.get("busqueda")):
        return False
    sitio, ruta = host(i.get("url")), [x for x in urlsplit(i.get("url") or "").path.split("/") if x]
    es = lambda sitios: any(sitio == s or sitio.endswith("." + s) for s in sitios)
    resto = p.replace(f" {d} ", " ", 1)
    if es(_CHAT_VIVO):   # el canal tiene que ser el que nombró
        canal = _llano(ruta[-2] if len(ruta) > 1 and ruta[-1] == "chat" else ruta[0]) if ruta else ""
        return bool(canal) and canal.replace(" ", "") in resto.replace(" ", "")
    if es(_CHAT_PERSONAS) and gesto == "enter":   # el campo dice para quién es: tiene que ser esa persona
        quien = [w for w in nombre.split() if w not in _CAMPO_GENERICO]
        return bool(quien) and all(f" {w} " in resto for w in quien)
    return False


def correr(pedido, nav, ia, confirmar, hoy="", frenado=lambda: False, reloj=None, privados=False):
    """Cumple el pedido. Devuelve {estado, texto, usd, turnos, pasos}; estado: listo, sin_comprobar, necesito, frenado,
    tope o error.
    nav: leer, info, info_foco, clic, escribir, elegir, tecla, ir, atras, esperar, links.
    ia(mensaje) -> (acciones | None, usd). confirmar(pregunta, detalle) -> bool."""
    import time
    reloj = reloj or time.monotonic
    inicio, espera = reloj(), 0.0
    historia, pasos, escrito, visto = [], [], [], []
    usd, desde, leyo, vacias, sin_prueba, repetidas = 0.0, 0, False, 0, 0, {}
    antes = None  # la página justo antes del último clic o Enter

    extra = {}   # evidencia final y página de partida: sirven para guardar la tarea como receta

    def fin(estado, texto, turnos):
        return {"estado": estado, "texto": texto, "usd": round(usd, 6), "turnos": turnos, "pasos": pasos, **extra}

    def seguir():
        if frenado():
            raise Frenado("Listo, frené.")

    def permiso(pregunta, detalle):
        nonlocal espera
        t = reloj()
        si = confirmar(pregunta, detalle)
        espera += reloj() - t
        seguir()
        if not si:
            raise Frenado("No lo hice, porque no me diste el Sí.")

    mandado = False   # un solo mensaje por pedido va sin preguntar

    def tocar(i, gesto, hacer, repetir_info, dicho=None):
        """Pregunta si hace falta y, con el Sí, comprueba que el elemento siga siendo el mismo antes de tocarlo."""
        nonlocal mandado
        por = riesgo(i, gesto)
        if por and not mandado and chat_pedido(pedido, i, gesto, dicho or (escrito[-1] if escrito else "")):
            mandado, por = True, ""
        if por:
            que = (i.get("nombre") or "ese botón").strip()[:80]
            pregunta = f"¿Aprieto Enter en «{que}»?" if gesto == "enter" else f"¿Toco «{que}»?"
            detalle = f"{por} Sitio: {host(i.get('url')) or host(pagina['url'])}."
            if escrito:
                detalle += " Escribí: " + " · ".join(e[:120] for e in escrito[-3:])
            permiso(pregunta, detalle)
            if repetir_info() != i:
                return "la página cambió mientras preguntaba; no toqué nada"
        seguir()
        hacer()
        return ""

    def pensar(mensaje):
        """Una falla pasajera se reintenta una sola vez: todavía no se hizo ninguna acción de este turno."""
        try:
            return ia(mensaje)
        except FallaIA as e:
            if e.espera is None:
                raise
            nav.esperar(e.espera)
            seguir()
            return ia(mensaje)

    turno = 0
    try:
        for turno in range(1, MAX_TURNOS + 1):
            seguir()
            if reloj() - inicio - espera > MAX_SEGUNDOS:
                return fin("tope", "Me pasé del tiempo y frené antes de terminar.", turno - 1)
            pagina = nav.leer()
            pagina["texto"] = compactar(pagina["texto"])
            if turno == 1 and pagina["url"].startswith("http"):
                extra["inicio"] = pagina["url"]
            if len(visto) < 40 and (not visto or visto[-1] != pagina["texto"]):
                visto.append(pagina["texto"])
            desde = desde if desde < len(pagina["texto"]) else 0
            if antes is not None and antes == _estado(pagina):
                historia.append("después de eso no cambió nada en la página: no lo des por hecho, probá otra cosa")
            antes = None
            acciones, costo = pensar(armar_mensaje(pedido, hoy, historia, pagina, desde, turno))
            usd += costo
            leyo = leyo or pagina["url"].startswith("http")
            seguir()
            if not acciones:
                vacias += 1
                if vacias >= 2:
                    return fin("error", "No supe cómo seguir.", turno)
                historia.append("no usaste la herramienta `pasos`: usala siempre")
                continue
            vacias = 0
            for n, a in enumerate(acciones[:MAX_ACCIONES], 1):
                seguir()
                tipo = a.get("tipo")
                texto = a.get("texto") if isinstance(a.get("texto"), str) else ""
                ref = a.get("ref") if isinstance(a.get("ref"), str) else ""
                if tipo == "listo":
                    if evidencia_ok(a.get("evidencia"), "\n".join([pagina["titulo"], *visto])):
                        extra["evidencia"] = str(a.get("evidencia"))[:300]
                        return fin("listo", texto.strip() or "Listo.", turno)
                    sin_prueba += 1
                    if sin_prueba >= 2:
                        return fin("sin_comprobar", (texto.strip() or "Creo que está.") + " Ojo: no pude comprobarlo en la página.", turno)
                    historia.append("`listo` rechazado: la evidencia no está en la página. Copiala letra por letra, o seguí")
                    break
                if tipo == "necesito":
                    return fin("necesito", texto.strip() or "Necesito que sigas vos.", turno)
                if tipo == "ver_mas":
                    if desde + TROZO < len(pagina["texto"]):
                        desde += TROZO
                        historia.append("bajaste en la página")
                    else:
                        historia.append("ver_mas: no hay más página")
                    break
                if tipo == "encontrar":
                    n = pagina["texto"].casefold().find(texto.strip().casefold()) if texto.strip() else -1
                    if n >= 0:
                        desde = max(0, n - 1500)
                    historia.append(f"encontrar «{texto[:60]}»: " + ("ahí está" if n >= 0 else "no aparece"))
                    break

                firma = (tipo, ref, texto, a.get("url"), a.get("tecla"), hash(pagina["texto"]))
                repetidas[firma] = repetidas.get(firma, 0) + 1
                if tipo != "esperar" and repetidas[firma] > MAX_REPETIDA:
                    return fin("tope", "Repetí lo mismo sin que cambie nada, así que frené.", turno)
                try:
                    hecho, sigue, motivo = _hacer(a, tipo, ref, texto, nav, pagina, tocar, permiso, seguir, leyo, privados)
                except Frenado:
                    raise
                except Secreto as e:
                    return fin("necesito", str(e), turno)
                except Exception as e:  # un elemento que ya no está o tapado: se le cuenta a la IA y sigue
                    hecho, sigue, motivo = f"{tipo} {ref}".strip(), False, "falló: " + _error(e)
                if tipo == "escribir" and not motivo:
                    escrito.append(texto)
                if not motivo and (tipo == "clic" or hecho.endswith("Enter")):
                    antes = _estado(pagina)
                if not motivo:
                    pasos.append({k: v for k, v in (("tipo", tipo), ("sitio", host(pagina["url"])), ("que", hecho),
                                                    *_para_repetir(a, tipo, ref, texto, pagina, turno).items()) if v not in (None, "")})
                historia.append(hecho + (f" → {motivo}" if motivo else ""))
                for nota in nav.novedades():
                    historia.append(nota)
                if not sigue or motivo:
                    if not motivo:
                        desde = 0
                    if n < len(acciones):
                        historia.append(f"no se hicieron las {len(acciones) - n} acciones que seguían")
                    break
            if usd >= MAX_USD:
                return fin("tope", "Llegué al tope de gasto de esta tarea y frené antes de terminar.", turno)
        return fin("tope", f"Hice {MAX_TURNOS} pasos y no terminé, así que frené.", MAX_TURNOS)
    except Frenado as e:
        return fin("frenado", str(e) or "Listo, frené.", turno)
    except FallaIA as e:
        return fin("error", str(e), turno)


# ------------------------------------------------------------------ recetas: repetir una tarea sin IA

_RE_MARCAS = re.compile(r"\[(?!ref=)[^\]]*\]| ?\[ref=[a-z0-9]+\]")
_RE_ROL_NOMBRE = re.compile(r'^(\S+(?: "(?:[^"\\]|\\.)*")?)')


def clave_linea(linea):
    """De una línea de la página: el rol y el nombre, sin la marca, el foco ni lo que tenga escrito adentro. Así la misma
    cosa se reconoce en otra visita aunque las marcas sean distintas."""
    limpia = _RE_MARCAS.sub("", (linea or "").strip().removeprefix("- ")).strip()
    m = _RE_ROL_NOMBRE.match(limpia)
    return normal(m.group(1) if m else limpia)


def _para_repetir(a, tipo, ref, texto, pagina, turno):
    """Lo que hace falta para volver a hacer este paso: qué elemento era (por su línea, no por su marca) y qué se escribió."""
    d = {"t": turno}
    if tipo == "ir":
        url = (a.get("url") or texto or "").strip()
        d["url"] = url if "://" in url else "https://" + url
    elif tipo in ("clic", "escribir", "elegir"):
        lineas = [l for l in pagina["texto"].splitlines() if "[ref=" in l]
        mias = [i for i, l in enumerate(lineas) if f"[ref={ref}]" in l]
        if mias:
            clave = clave_linea(lineas[mias[0]])
            d["linea"] = clave
            d["n"] = [clave_linea(l) for l in lineas[:mias[0]]].count(clave)
        if tipo in ("escribir", "elegir"):
            d["texto"] = texto
        if tipo == "escribir" and a.get("enter"):
            d["enter"] = True
    elif tipo == "tecla":
        d["tecla"] = a.get("tecla")
    return d


ROTA = "La receta no salió"   # con esto empieza el mensaje de RecetaRota


class RecetaRota(FallaIA):
    """Un paso de la receta no salió (la página cambió): hay que seguir con la IA."""

    def __init__(self, texto):
        super().__init__(texto, None)


_RE_FALLO = re.compile(r" → |no cambió nada|no se hicieron|rechazado")


def repetidor(receta, texto_final="Listo."):
    """Hace de "IA": en vez de pensar, devuelve los pasos guardados, un turno a la vez, buscando cada elemento en la página
    de ahora por su línea. Todo lo demás lo hace correr() igual que con la IA real: avisa si algo es peligroso, pregunta,
    comprueba que la página cambió y exige la prueba final. Si algo no sale, levanta RecetaRota.
    ia(mensaje) -> (acciones, 0.0)"""
    turnos = {}
    for p in receta.get("pasos") or []:
        turnos.setdefault(p.get("t", 0), []).append(p)
    cola = [turnos[t] for t in sorted(turnos)]
    inicio = receta.get("inicio") or ""
    if inicio and cola and cola[0][0].get("tipo") != "ir":   # la receta arrancaba en una página y no iba a ninguna
        cola.insert(0, [{"tipo": "ir", "url": inicio}])
    estado = {"hechas": 0, "listo": False}   # acciones del último turno: sus líneas están al final de la historia

    def ia(mensaje):
        lineas = mensaje.split("LO QUE YA HICISTE:\n", 1)[-1].split("\n\n", 1)[0].splitlines()
        nuevas = lineas[-(estado["hechas"] + 2):] if estado["hechas"] else []
        if any(_RE_FALLO.search(l) for l in nuevas):
            raise RecetaRota(ROTA + ": " + (nuevas[-1].lstrip("- ")[:100]))
        if estado["listo"]:
            raise RecetaRota(ROTA + ": no encontré la prueba en la página.")
        if not cola:
            estado["listo"] = True
            return [{"tipo": "listo", "texto": texto_final, "evidencia": receta.get("evidencia") or ""}], 0.0
        grupo = cola.pop(0)
        estado["hechas"] = len(grupo)
        pagina = [l for l in mensaje.split("PÁGINA ACTUAL:", 1)[-1].splitlines() if "[ref=" in l]
        claves = [clave_linea(l) for l in pagina]
        acciones = []
        for p in grupo:
            a = {"tipo": p.get("tipo")}
            for k in ("url", "texto", "tecla", "enter"):
                if k in p:
                    a[k] = p[k]
            if p.get("tipo") in ("clic", "escribir", "elegir"):
                idx = [i for i, c in enumerate(claves) if c == p.get("linea")]
                n = p.get("n", 0)
                if len(idx) <= n:
                    raise RecetaRota(ROTA + ": no encuentro «" + str(p.get("linea"))[:60] + "» en la página.")
                a["ref"] = re.search(r"\[ref=([a-z0-9]+)\]", pagina[idx[n]]).group(1)
            acciones.append(a)
        return acciones, 0.0
    return ia


class Secreto(Exception):
    """Contraseña, código o tarjeta: sigue la persona."""


def _error(e):
    return " ".join(str(e).split("Call log")[0].split())[:160] or type(e).__name__


def _hacer(a, tipo, ref, texto, nav, pagina, tocar, permiso, seguir, leyo, privados):
    """Una acción. Devuelve (qué hizo, si se puede encadenar otra, motivo si no salió)."""
    if tipo == "ir":
        url = (a.get("url") or texto or "").strip()
        if url and "://" not in url:
            url = "https://" + url
        error, pregunta = revisar_url(url, pagina["url"], nav.links(), leyo, privados)
        if error:
            return f"ir a {url[:100]}", False, error
        if pregunta:
            permiso(f"¿Abro {host(url)}?", f"{pregunta} {url[:160]}")
        nav.ir(url)
        return f"fuiste a {url[:120]}", False, ""
    if tipo == "atras":
        nav.atras()
        return "volviste atrás", False, ""
    if tipo == "esperar":
        nav.esperar(1.5)
        return "esperaste", False, ""
    if tipo == "tecla":
        tecla = a.get("tecla")
        if tecla not in TECLAS:
            return f"tecla {tecla}", False, "esa tecla no se usa"
        if tecla != "Enter":
            nav.tecla(tecla)
            return f"tecla {tecla}", False, ""
        i = nav.info_foco()
        motivo = tocar(i, "enter" if i.get("campo") else "clic", lambda: nav.tecla("Enter"), nav.info_foco)
        return "tecla Enter", False, motivo
    if tipo not in ("clic", "escribir", "elegir"):
        return f"{tipo}", False, "esa acción no existe"
    if not re.fullmatch(r"[a-z0-9]{2,12}", ref):
        return f"{tipo} {ref[:12]}", False, "falta la marca del elemento"
    i = nav.info(ref)
    nombre = f"«{(i.get('nombre') or ref).strip()[:60]}»"
    if tipo == "elegir":
        if campo_secreto(i):
            raise Secreto("Ahí hay datos de una tarjeta o una clave. Eso lo completás vos.")
        nav.elegir(ref, texto)
        return f"elegiste «{texto[:60]}» en {nombre}", False, ""
    if tipo == "escribir":
        if campo_secreto(i):
            raise Secreto("Acá hay que poner una contraseña, un código o una tarjeta. Hacelo vos en la ventana y decime «Lexa, seguí».")
        if es_tarjeta(texto):
            raise Secreto("Eso parece un número de tarjeta y no lo escribo. Ponelo vos.")
        nav.escribir(ref, texto)
        hecho = f"escribiste «{texto[:80]}» en {nombre}"
        if not a.get("enter"):
            return hecho, True, ""
        motivo = tocar(nav.info(ref), "enter", lambda: nav.tecla("Enter"), lambda: nav.info(ref), texto)
        return hecho + " y Enter", False, motivo
    if i.get("archivo"):
        return f"clic en {nombre}", False, "no subo archivos"
    href = i.get("href") or ""
    if href.startswith("http") and es_privado(host(href)) and not privados:
        return f"clic en {nombre}", False, "no entro a direcciones de tu red"
    motivo = tocar(i, "clic", lambda: nav.clic(ref), lambda: nav.info(ref))
    return f"clic en {nombre}", False, motivo
