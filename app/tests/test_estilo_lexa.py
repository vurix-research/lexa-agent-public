"""Inicio, Agenda, Conversaciones y Dictado siguen el orden de Lexa: cabecera, números y bloques."""
import inspect
import os
import re
import unicodedata
from pathlib import Path

os.environ.setdefault("FLOW_LEXA_TEST", "1")

COMANDOS = Path(__file__).resolve().parents[2] / "voice/config/comandos.txt.ejemplo"


def _llano(t):
    t = unicodedata.normalize("NFD", t.lower())
    return re.sub(r"[^a-z0-9 ]", "", "".join(c for c in t if unicodedata.category(c) != "Mn"))


def test_los_ejemplos_son_ordenes_que_lexa_entiende():
    """Nada de sugerir una frase que después no hace nada."""
    from flow_lexa import textos as tx, textos_en
    en = {k: v for d in vars(textos_en).values() if isinstance(d, dict) for k, v in d.items()}
    frases = [f.strip() for linea in COMANDOS.read_text(encoding="utf-8").splitlines()
              if "=" in linea and not linea.startswith("#") for f in linea.split("=")[0].split("|")]
    patrones = [re.compile(re.escape(_llano(f.replace("{q}", "qqq"))).replace("qqq", ".+")) for f in frases if f]
    for clave in ("EJEMPLOS_INICIO", "EJEMPLOS_AGENDA", "EJEMPLOS_GRABAR"):
        for frase in getattr(tx, clave) + en[clave]:
            assert any(p.fullmatch(_llano(frase)) for p in patrones), frase


def test_uno_y_varios():
    from flow_lexa import textos as tx
    assert tx.vencidas_n(1) == "1 vencida" and tx.vencidas_n(3) == "3 vencidas"
    assert tx.quedan_n(0) == tx.QUEDAN_0 and tx.quedan_n(1) == "queda 1" and tx.quedan_n(2) == "quedan 2"
    assert tx.grab_hechas(1) == "1 ya hecha" and tx.grab_hechas(4) == "4 ya hechas"


def test_comparar_con_el_periodo_anterior():
    from flow_lexa.ventana import Ventana as V
    assert V._contra_antes("hoy", 12, 10, "hoy") == ("+20 % vs ayer a esta hora", "delta-sube")
    assert V._contra_antes("semana", 5, 10, "x") == ("−50 % vs semana pasada", "delta-baja")
    assert V._contra_antes("mes", 11, 1, "x")[0] == "+10 vs mes pasado"      # +1000 % no le dice nada a nadie
    assert V._contra_antes("mes", 11, 0, "este mes") == ("este mes", "") == V._contra_antes("mes", 0, 0, "este mes")


def test_recargar_no_cambia_de_pestana():
    """Tildar una tarea en Agenda › Tareas te devolvía a Calendario."""
    from flow_lexa.ventana import Ventana as V
    assert "pestana=pest.get(visible)" in inspect.getsource(V._recargar)
