#!/usr/bin/env python3
"""Espera entre dos pasos de una orden por lo que pasa en las ventanas, no un segundo fijo.

  voz_espera.py ventana [--max S] [--siguiente COMANDO]

Vuelve 0,25 s después de que aparece una ventana nueva o cambia la ventana activa (o su título), no antes de 0,15 s y no
después de S (1 s, lo que se esperaba siempre). Con --siguiente, si ese comando no depende de ninguna ventana no espera nada.
Sale con 1 si no puede mirar las ventanas: quien llama espera como antes.
"""
import os
import re
import shlex
import sys
import time

BIN = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, BIN)
sys.dont_write_bytecode = True
import voz_ventanas  # noqa: E402

MINIMO, MAXIMO, PASO = 0.15, 1.0, 0.04
ASENTAR = 0.25          # la ventana que recién apareció todavía se está acomodando (foco, workspace, tamaño)
_SIN_VENTANA = {"voz-hablar", "voz-hora", "voz-clima", "voz-luego"}         # hablan, miran el reloj o internet, o dejan un reloj puesto
_VOLUMEN = {"volumen", "subir", "bajar", "silencio", "sonido"}              # de voz-media: el volumen general, con wpctl


def independiente(comando):
    """¿El comando da lo mismo esté o no la ventana que abrió el paso anterior? Ante la duda, no."""
    try:
        lex = shlex.shlex(comando, posix=True, punctuation_chars=True)
        lex.whitespace_split = True
        t = list(lex)
    except ValueError:
        return False
    if any(x and set(x) <= set(";&|<>()") for x in t):       # dos comandos en uno: no se sabe
        return False
    if t[:2] == ["setsid", "-f"]:
        t = t[2:]
    if not t:
        return False
    programa = os.path.basename(t[0])
    if programa in _SIN_VENTANA:
        return True
    # "abrí Spotify y poné play" o "…y subí el volumen de Spotify" necesitan que la app ya esté.
    return programa == "voz-media" and len(t) > 1 and t[1] in _VOLUMEN and "spotify" not in t[2:]


def _pedir(que):
    r = voz_ventanas.por_socket((que,))     # ~0,1 ms; hyprctl solo si el socket no contesta
    return voz_ventanas.hypr(que) if r is None else r


def leer():
    """(direcciones de las ventanas, dirección de la activa, su título), o None si no se pueden mirar."""
    ventanas = _pedir("clients")
    if not isinstance(ventanas, list):
        return None
    activa = _pedir("activewindow")
    activa = activa if isinstance(activa, dict) else {}
    # Las terminales cambian su título solas (el circulito de Claude Code gira varias veces por segundo): ese no cuenta.
    titulo = "" if voz_ventanas.es_terminal(activa) else re.sub(r"^\W+", "", str(activa.get("title") or ""))
    return (frozenset(v.get("address") for v in ventanas if isinstance(v, dict)), activa.get("address"), titulo)


def cambio(antes, ahora):
    return bool(ahora[0] - antes[0]) or ahora[1:] != antes[1:]


def esperar(antes, lector=leer, reloj=time.monotonic, dormir=time.sleep, minimo=MINIMO, maximo=MAXIMO, paso=PASO,
            asentar=ASENTAR):
    """Espera a que las ventanas dejen de estar como en `antes` (de leer(), sacado antes de abrir). True si cambiaron; False
    si se llegó al máximo. Sin `antes` (no se pudo mirar) espera el máximo, como siempre. Cuando cambian, deja `asentar`
    segundos más para que la ventana nueva termine de acomodarse, sin pasarse nunca del máximo."""
    inicio = reloj()
    while True:
        pasado = reloj() - inicio
        if pasado >= maximo:
            return False
        if antes is not None and pasado >= minimo:
            ahora = lector()
            if ahora is not None and cambio(antes, ahora):
                resto = min(asentar, maximo - pasado)
                if resto > 0:
                    dormir(resto)
                return True
        hasta = minimo if pasado < minimo else maximo
        dormir(min(paso, hasta - pasado, maximo - pasado))


def main(args):
    if not args or args[0] != "ventana":
        print(__doc__, file=sys.stderr)
        return 2
    opciones = dict(zip(args[1::2], args[2::2]))
    try:
        maximo = float(opciones.get("--max", MAXIMO))
    except ValueError:
        return 2
    if "--siguiente" in opciones and independiente(opciones["--siguiente"]):
        return 0
    antes = leer()
    if antes is None:
        return 1
    esperar(antes, maximo=maximo)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
