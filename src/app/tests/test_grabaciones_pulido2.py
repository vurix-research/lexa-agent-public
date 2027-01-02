"""Pulido 2 de Grabaciones: horas del menú «Recordarme» y textos nuevos en los dos idiomas."""
import datetime
import re

import pytest

from flow_lexa import tareas_grab as tg

AHORA = datetime.datetime(2026, 12, 20, 15, 42, 30)


def test_en_una_hora_redondea_al_minuto():
    assert tg.en_una_hora(AHORA) == "2026-12-20T16:42:00"


def test_manana_9_es_el_dia_siguiente():
    assert tg.manana_9(AHORA) == "2026-12-21T09:00:00"


def test_desde_eleccion_arma_la_fecha():
    assert tg.desde_eleccion(2026, 12, 22, 14, 30, ahora=AHORA) == "2026-12-22T14:30:00"


def test_desde_eleccion_rechaza_hora_pasada():
    with pytest.raises(ValueError):
        tg.desde_eleccion(2026, 12, 20, 15, 0, ahora=AHORA)


def test_desde_eleccion_rechaza_dia_inexistente():
    with pytest.raises(ValueError):
        tg.desde_eleccion(2026, 2, 30, 10, 0, ahora=AHORA)


def test_cuando_texto_hoy_manana_y_fecha():
    assert tg.cuando_texto("2026-12-20T18:00:00", AHORA) == "hoy a las 18:00"
    assert tg.cuando_texto("2026-12-21T09:00:00", AHORA) == "mañana a las 09:00"
    assert tg.cuando_texto("2026-12-22T14:30:00", AHORA) == "el 22/12 a las 14:30"


def test_cuando_texto_usa_las_frases_del_idioma():
    frases = dict(hoy="today at {h}", manana="tomorrow at {h}", fecha="on {m}/{d} at {h}")
    assert tg.cuando_texto("2026-12-22T14:30:00", AHORA, **frases) == "on 12/22 at 14:30"


def test_textos_nuevos_existen_en_ingles():
    from flow_lexa import textos_en
    nuevas = ["TAREA_OP_MANANA", "TAREA_OP_HORA", "TAREA_OP_ELEGIR", "TAREA_OP_TAREAS", "TAREA_OP_VOLVER",
              "TAREA_ELEGIR_HORA", "TAREA_ELEGIR_OK", "TAREA_CUANDO_HOY", "TAREA_CUANDO_MANANA",
              "TAREA_CUANDO_FECHA", "TAREA_RECORDADA", "TAREA_AGENDADA", "TAREA_PASADA",
              "TRANS_PLEGAR_TIP", "TRANS_MENU_TIP", "VIVO_MEMORIA", "PILDORA_AVISO", "PILDORA_TIP"]
    for k in nuevas:
        assert k in textos_en.EN, k


def test_textos_nuevos_con_llaves_coinciden_en_ingles():
    from flow_lexa import textos, textos_en
    for k in ("TAREA_RECORDADA", "TAREA_CUANDO_FECHA"):
        es = getattr(textos, k)
        en = textos_en.EN[k]
        assert set(re.findall(r"\{(\w+)\}", es)) == set(re.findall(r"\{(\w+)\}", en)), k
