"""Lo que acompaña a cada frase de la charla para que la IA deduzca qué quiso decir la persona aunque la
transcripción salga torcida: que es voz y puede tener errores, qué hizo Lexa recién, qué ventana tiene delante
y cuánto puede hablar. Son textos y los topes de largo: los usan voz-modo-charla-vivo, voz-charla, voz_herramientas y
voz-medir-entender (misma prueba, mismo texto)."""
import os
import re

# Lo que se le PIDE al modelo (config.txt: CHARLA_PALABRAS y CHARLA_PALABRAS_DETALLE, entre 5 y 80) y el tope duro que
# se CORTA por código (de fábrica 22 y 40: lo pedido más 10, para no perder una segunda oración que avisa algo).
PEDIR_PALABRAS = 12
PEDIR_PALABRAS_DETALLE = 30       # si pidió que le expliquen, cuenten o lean algo
MAX_PALABRAS = 22
MAX_PALABRAS_DETALLE = 40
_DETALLE = re.compile(r"\b(?:explic\w*|cont[aá]me|detall\w*|resum\w*|desarroll\w*|describ\w*|explain|tell me about|summar\w*|"
                      r"qu[eé]\s+(?:ves|estoy\s+viendo|hay\s+en|dice)|l[eé][eé]me\w*|por\s+qu[eé])\b", re.I)
ORDEN = ('Orden al hablar: primero la respuesta o el resultado. Si hay más de una cosa, decilas en el orden en que pasaron '
         'o de más a menos importante, con "primero", "después" y "por último", tres como máximo y sin pasarte del largo. '
         'No empieces con relleno ("claro", "perfecto", "bueno", "dale", "por supuesto", "entiendo").')
NAVEGADORES = ("chrome", "chromium", "firefox", "librewolf", "brave", "zen")


def largo(detalle=False):
    """(palabras que se piden, tope duro). Un valor roto o fuera de 5..80 en config.txt deja los de fábrica."""
    clave, pedir, tope = (("CHARLA_PALABRAS_DETALLE", PEDIR_PALABRAS_DETALLE, MAX_PALABRAS_DETALLE) if detalle
                          else ("CHARLA_PALABRAS", PEDIR_PALABRAS, MAX_PALABRAS))
    try:
        with open(os.environ.get("VOZ_CONFIG") or os.path.expanduser("~/.config/voz/config.txt"), encoding="utf-8") as f:
            n = int(next((v.strip() for k, _, v in (l.partition("=") for l in f) if k.strip() == clave), ""))
    except (OSError, ValueError):
        return pedir, tope
    return (n, n + 10) if 5 <= n <= 80 else (pedir, tope)


def frase_largo(palabras, detalle):
    """La regla del largo para las instrucciones generales."""
    return (f"Por defecto UNA sola oración corta, de {palabras} palabras como máximo; si te piden explicar, contar, "
            f"describir o resumir algo, DOS oraciones cortas y {detalle} palabras como máximo.")


def tope_palabras(pedido):
    return largo(bool(_DETALLE.search(pedido or "")))[1]


def limite(pedido):
    """Va al final del mensaje: ahí el modelo lo respeta más que en las reglas generales."""
    if _DETALLE.search(pedido or ""):
        return (f"\n(Se dice en voz alta: dos oraciones cortas, {largo(True)[0]} palabras como máximo. "
                "Primero la respuesta, después el detalle.)")
    return f"\n(Se dice en voz alta: UNA sola oración corta, {largo()[0]} palabras como máximo. Primero el dato.)"


def nota_voz(alternativa=""):
    """Cómo leer lo transcripto. Deducir y actuar si se puede deshacer; si no hay forma, una sola pregunta corta."""
    otra = f' Otra lectura del mismo audio: "{alternativa}".' if alternativa else ""
    return ("\n(Lo de arriba es voz transcripta y puede traer palabras mal oídas, cortadas o en otro idioma." + otra +
            " Deducí qué quiso decir por cómo suena, por la charla, por la ventana que tiene delante y por su vocabulario."
            " Si lo que entendés es una acción que se puede deshacer (abrir, mover, buscar, volumen, scroll), hacela ya sin"
            " preguntar. Si no se puede deshacer (mandar, borrar, pagar, publicar) o no hay ninguna lectura razonable, hacé"
            " UNA sola pregunta de pocas palabras. Nunca contestes literal una frase sin sentido.)")


def registro(hechos):
    """Lo que Lexa hizo de verdad en esta charla, para que no niegue ni invente."""
    lineas = [f'{h["hora"]} pidió "{h["pidio"]}" -> orden "{h["orden"]}": {h["como"]}' for h in hechos]
    return ("\n(Registro real de Lexa en esta charla, no lo leas en voz alta: "
            + ("; ".join(lineas) if lineas else "ninguna orden ejecutada") + ".)")


def frente(titulo, clase):
    """La ventana que tiene delante: sin esto "bajá" en Netflix terminaba en subir el volumen."""
    titulo, clase = " ".join(str(titulo or "").split())[:80], str(clase or "")
    if not titulo and not clase:
        return ""
    nav = any(n in clase.lower() for n in NAVEGADORES)
    pista = (" Con un navegador al frente: «bajá», «subí», «más abajo» o «que baje» sin decir volumen es mover la página "
             "(ejecutar_orden «bajá la página»), nunca el volumen; «pantalla» suele oírse mal («fantasma», «silla», «pantana»). "
             "«esto», «esa», «acá» o «el video» hablan de esta ventana.") if nav else \
        " «esto», «esta» o «acá» hablan de esta ventana."
    return f'\n(Ventana al frente: "{titulo}" ({clase}).{pista})'
