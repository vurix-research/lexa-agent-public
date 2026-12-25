"""Arregla lo que la transcripción oyó mal antes de buscar la orden. Solo palabras que no existen en español o que, en esa
frase, no pueden ser otra cosa: "Wordspress número dos" es el workspace, pero "abrí WordPress" queda igual.
Se puede pasar dos veces por el mismo texto sin cambiar nada más."""
import re

_N = r"(?:\d{1,2}|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|one|two|three|four|five|six|seven|eight|nine|ten)"
_NUM = r"(?:(?:n[uú]mero|number|nro\.?|n[°º])\s+)?" + _N
# Nunca es una palabra de verdad.
_WS_SEGURO = (r"(?:wor[dk]spr[eé]i?s{1,2}|wor[dk]s?p[eé]i?[sz]{1,2}(?:e|es)?|w[ou]r?sp[eé]i?[sc]{0,2}e?s?|gu?[uü]?[ou]r?k?sp[eé]i?[sc]{1,2}e?|"
              r"hu[oó]sp[eé]s|workspeis|workspay?ce?|wor[ck]?[sx]p[aá]ce?s?|wor[dkl]+[ -]?(?:space|speis|spice|place)|work[ -]spaces?)")
_WS_DUDOSO = r"(?:word\s?press|workplace|war\s?space|what'?s?\s?pace|espacio)"
_VENTANA = r"(?:terminal(?:es)?|consola|ventanas?|sesi[oó]n|pesta[nñ]a|kitty|alacritty|app)"

_REGLAS = [(re.compile(a, re.I), b) for a, b in (
    # "Alexa,¿qué" pegado: sin el espacio la palabra clave no se reconoce. Los números (3.5, 10:30) no se tocan.
    (r"(?<=[^\W\d_])([,;:.!?…]+)(?=[¿¡]|[^\W\d_]{2})(?!\w+(?:\.\w+)*/)(?!(?:com|org|net|io|ai|ar|es|dev|app|edu|gov|py|js|txt|pdf|md|sh)\b)", r"\1 "),
    (r"([!?])(?=[¿¡])", r"\1 "),
    # La palabra clave pegada a lo de adelante.
    (r"\b(?:ch|y)e?[ -]?(a?lexa)\b", r"che \1"),
    (r"\b(h?ola|hey|ok|eh)(a?lexa)\b", r"\1 \2"),
    (r"\b" + _WS_SEGURO + r"(?!\w)(?!\.\w)", "workspace"),
    (r"\b" + _WS_DUDOSO + r"(?=\s+" + _NUM + r"\b)", "workspace"),
    (r"\b(?:wor|wors|guor|gors|works|hu[oó]s|gu[oó]s)(?=\s+" + _NUM + r"\b)", "workspace"),
    # Claude
    (r"\b(?:clot|clott|klot|klod|clod|clode|claud|cloude|klaud|clodt|claut|clawd)\b(?!\.\w)", "Claude"),
    (r"\b(" + _VENTANA + r"\s+(?:(?:de|del|con|of|with)\s+)?)(?:cloud|clout|cloth|claus|cloe|clo|clau|claudia|claudio|glod|glot)\b", r"\1Claude"),
    # Kitty
    (r"\b(" + _VENTANA + r"\s+(?:(?:de|del)\s+)?)(?:kity|kiti|kitti|quiti|kitie|kidi|kitten)\b", r"\1Kitty"),
    (r"\b(?:alacriti|alacrity|alacrit[ií]|alacridi|a la criti)\b", "Alacritty"),
    (r"\b(?:la|una|esta|mi)\s+termin[aá]\b(?=\s+(?:de|en|al|a|que|donde|kitty)\b)", "la terminal"),
)]


def arreglar(texto):
    t = texto or ""
    for rx, por in _REGLAS:
        t = rx.sub(por, t)
    return t
