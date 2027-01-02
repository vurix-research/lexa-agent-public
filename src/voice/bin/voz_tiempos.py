#!/usr/bin/env python3
"""Anota una línea en ~/.cache/voz/tiempos.jsonl (VOZ_TIEMPOS la cambia). Nunca rompe: si no puede, no dice nada.

  voz_tiempos.py orden --via f12|boton --frase TEXTO --lanzar S --total S --pasos N --ok 0|1 [--desde-texto S]

S es un número en segundos, o "-" si no se sabe (queda null). Pasado el tope quedan las últimas líneas.
"""
import argparse
import json
import os
import sys
import time

TIEMPOS_TOPE, TIEMPOS_QUEDAN = 3000, 2000


def ruta_por_defecto():
    return os.environ.get("VOZ_TIEMPOS") or os.path.expanduser("~/.cache/voz/tiempos.jsonl")


def anotar(tipo, datos, ruta=None):
    """Una línea JSON con la hora y el tipo; pasado el tope quedan las últimas. Devuelve None o el error como texto."""
    ruta = ruta or ruta_por_defecto()
    try:
        os.makedirs(os.path.dirname(ruta) or ".", exist_ok=True)
        linea = json.dumps({"hora": time.strftime("%Y-%m-%dT%H:%M:%S"), "tipo": tipo, **datos}, ensure_ascii=False)
        with open(ruta, "a", encoding="utf-8") as f:
            f.write(linea + "\n")
            tam = f.tell()
        if tam <= TIEMPOS_TOPE * 60:      # ninguna línea baja de 60 bytes: con menos no puede haber pasado el tope
            return None
        with open(ruta, "rb") as f:
            lineas = f.readlines()
        if len(lineas) > TIEMPOS_TOPE:
            with open(ruta + ".tmp", "wb") as f:
                f.writelines(lineas[-TIEMPOS_QUEDAN:])
            os.replace(ruta + ".tmp", ruta)
        return None
    except Exception as e:
        return str(e)


def _numero(v):
    """'0.5' -> 0.5 con 3 decimales; '-', vacío o basura -> None."""
    try:
        return round(float(v), 3)
    except (TypeError, ValueError):
        return None


def main(args):
    p = argparse.ArgumentParser(prog="voz_tiempos.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    o = sub.add_parser("orden")
    o.add_argument("--via", required=True, choices=["f12", "boton"])
    o.add_argument("--frase", default="")
    o.add_argument("--lanzar", default="-")
    o.add_argument("--total", default="-")
    o.add_argument("--desde-texto", dest="desde_texto", default="-")
    o.add_argument("--pasos", type=int, default=0)
    o.add_argument("--ok", choices=["0", "1"], default="0")
    try:
        a = p.parse_args(args)
    except SystemExit:
        return 0                  # un argumento malo no rompe a quien llama
    datos = {"via": a.via, "frase": a.frase, "lanzar_s": _numero(a.lanzar), "total_s": _numero(a.total),
             "desde_texto_s": _numero(a.desde_texto), "pasos": a.pasos, "ok": a.ok == "1"}
    anotar("ORDEN", datos)
    return 0


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.exit(main(sys.argv[1:]))
