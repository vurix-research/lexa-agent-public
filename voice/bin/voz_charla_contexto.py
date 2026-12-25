"""Lo que acompaña a cada frase de la charla para que la IA deduzca qué quiso decir la persona aunque la
transcripción salga torcida: que es voz y puede tener errores, qué hizo Lexa recién, qué ventana tiene delante
y cuánto puede hablar. Son solo textos: los usan voz-modo-charla-vivo y voz-medir-entender (misma prueba, mismo texto)."""
import re

MAX_PALABRAS = 25                 # unos 9 segundos; si pidió que le expliquen, MAX_PALABRAS_DETALLE
MAX_PALABRAS_DETALLE = 45
_DETALLE = re.compile(r"\b(?:explic\w*|cont[aá]me|detall\w*|resum\w*|desarroll\w*|describ\w*|explain|tell me about|summar\w*)\b", re.I)
NAVEGADORES = ("chrome", "chromium", "firefox", "librewolf", "brave", "zen")


def tope_palabras(pedido):
    return MAX_PALABRAS_DETALLE if _DETALLE.search(pedido or "") else MAX_PALABRAS


def limite(pedido):
    """Va al final del mensaje: ahí el modelo lo respeta más que en las reglas generales."""
    n = tope_palabras(pedido)
    return f"\n(Se dice en voz alta: contestá en {n - 5} palabras como máximo, una oración o dos muy cortas.)"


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
    """La ventana que tiene delante: sin esto "bajá" en Netflix terminaba en subir el volumen (2026-12-21)."""
    titulo, clase = " ".join(str(titulo or "").split())[:80], str(clase or "")
    if not titulo and not clase:
        return ""
    nav = any(n in clase.lower() for n in NAVEGADORES)
    pista = (" Con un navegador al frente: «bajá», «subí», «más abajo» o «que baje» sin decir volumen es mover la página "
             "(ejecutar_orden «bajá la página»), nunca el volumen; «pantalla» suele oírse mal («fantasma», «silla», «pantana»). "
             "«esto», «esa», «acá» o «el video» hablan de esta ventana.") if nav else \
        " «esto», «esta» o «acá» hablan de esta ventana."
    return f'\n(Ventana al frente: "{titulo}" ({clase}).{pista})'
