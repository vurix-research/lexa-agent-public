"""Los números de Hoy, Semana y Mes salen de los registros: nada estimado ni contado de más."""
import datetime

from flow_lexa import estadisticas, lexa, periodos

MOMENTO = datetime.datetime(2026, 12, 23, 15, 0)      # miércoles


def _f(dia, hora="10:00:00", **k):
    return {"fecha": f"2026-12-{dia:02d}T{hora}", "palabras": 10, "app": "Notas", "fuente": "ia", **k}


def test_el_anterior_se_corta_a_la_misma_altura():
    assert periodos.desde("semana", MOMENTO) == datetime.datetime(2026, 12, 21)
    assert periodos.anterior("hoy", MOMENTO) == (datetime.datetime(2026, 12, 22), datetime.datetime(2026, 12, 22, 15))
    assert periodos.anterior("semana", MOMENTO) == (datetime.datetime(2026, 12, 14), datetime.datetime(2026, 12, 16, 15))
    assert periodos.anterior("mes", MOMENTO) == (datetime.datetime(2026, 11, 1), datetime.datetime(2026, 11, 23, 15))
    fin = datetime.datetime(2026, 3, 31, 9)           # febrero no tiene 31: va entero
    assert periodos.anterior("mes", fin) == (datetime.datetime(2026, 2, 1), datetime.datetime(2026, 3, 1))


def test_dictado_por_periodo_y_ahorro_solo_con_lo_medido():
    filas = [_f(23, palabras=80, segundos=30.0), _f(23, "11:00:00", palabras=20), _f(22, "09:00:00", palabras=40),
             _f(22, "18:00:00", palabras=500), _f(21, palabras=5), _f(3, palabras=7), _f(23, palabras=999, fuente="edicion")]
    hoy = estadisticas.del_periodo("hoy", MOMENTO, filas)
    assert (hoy["palabras"], hoy["palabras_antes"], hoy["dictados"], hoy["medidos"]) == (100, 40, 2, 1)
    assert hoy["minutos_ahorrados"] == 1.5            # 80 palabras a 40 por minuto = 120 s, menos 30 s hablando
    assert len(hoy["serie"]) == 16 and hoy["serie"][10:12] == [80, 20]
    assert estadisticas.del_periodo("semana", MOMENTO, filas)["palabras"] == 645
    assert estadisticas.del_periodo("mes", MOMENTO, filas)["palabras"] == 652
    sin = estadisticas.del_periodo("hoy", MOMENTO, [_f(23)])
    assert sin["minutos_ahorrados"] is None           # sin nada medido no hay número


def test_lo_no_medido_va_al_ritmo_propio_y_las_pruebas_no_cuentan(tmp_path):
    import json
    medidos = [_f(3, palabras=60, segundos=30.0)] * 10                     # 120 palabras por minuto
    assert estadisticas.ritmo(medidos) == 120 and estadisticas.ritmo(medidos[:9]) is None
    d = estadisticas.del_periodo("hoy", MOMENTO, medidos + [_f(23, palabras=240)])
    assert d["medidos"] == 0 and d["minutos_ahorrados"] == 4               # 6 min escribiendo, 2 hablando
    f = tmp_path / "e.jsonl"
    f.write_text("\n".join(json.dumps(x) for x in (_f(23), _f(23, prueba=True))) + "\n", encoding="utf-8")
    assert len(estadisticas.leer_dictados(f)) == 1


def test_ordenes_sin_ruido_ni_reintentos(tmp_path):
    log = tmp_path / "log.txt"
    log.write_text("\n".join((
        "2026-12-23 09:00:00 | abri spotify | OK: spotify",
        "2026-12-23 14:00:00 | pon musica | WHISPER-ES (en): poné música",      # reintento: la orden es la de abajo
        "2026-12-23 14:00:01 | poné música | OK-IA: musica",
        "2026-12-23 14:10:00 | cerrá todo | NOMATCH",
        "2026-12-23 13:00:00 | (vacio) | NOESCUCHE", "2026-12-23 13:01:00 | (vacio) | NOESCUCHE",
        "2026-12-23 13:02:00 | (vacio) | NOESCUCHE", "2026-12-23 13:03:00 | gracias | CORTESIA",
        "2026-12-22 09:00:00 | abrí gmail | OK: gmail", "2026-12-22 20:00:00 | abrí gmail | OK: gmail",
    )) + "\n", encoding="utf-8")
    o = lexa.del_periodo("hoy", MOMENTO, path=log)
    assert (o["pedidas"], o["hechas"], o["hechas_antes"]) == (3, 2, 1)
    assert (o["medibles"], o["bien"], o["locales"], o["horas"][14], o["horas"][13]) == (3, 2, 1, 2, 0)
    vacio = lexa.del_periodo("hoy", datetime.datetime(2026, 12, 25, 9), path=log)
    assert vacio["medibles"] == 0 and not any(vacio["horas"])


def test_la_charla_cuenta_como_orden_pero_no_infla_el_acierto(tmp_path):
    log = tmp_path / "log.txt"
    log.write_text("2026-12-23 09:00:00 | abrí gmail | NOMATCH\n" + "".join(
        f"2026-12-23 10:00:0{i} | abrí gmail | OK-CHARLA: gmail\n" for i in range(5)), encoding="utf-8")
    o = lexa.del_periodo("hoy", MOMENTO, path=log)
    assert (o["hechas"], o["charla"], o["medibles"], o["bien"]) == (5, 5, 1, 0)


def test_selector_cambia_los_numeros_en_la_pantalla():
    from tests.test_conexiones import _con_ventana

    def prueba(win, girar):
        from flow_lexa import ajustes, textos as tx
        vistos = []
        caja = win._bloque_numeros(lambda p: vistos.append(p) or ((tx.PERIODO_LARGO[p], 1, str, "", None, ""),) * 4)
        assert vistos == ["semana"]
        seg = caja.get_first_child().get_last_child()
        seg.get_last_child().emit("clicked")
        assert vistos == ["semana", "mes"] and ajustes.leer("periodo_numeros") == "mes"
        for p in periodos.PERIODOS:                    # las tres páginas se arman en cada período
            ajustes.guardar("periodo_numeros", p)
            win._numeros_lexa(), win._franja_dictado(), win._numeros_inicio({})
    _con_ventana(prueba)


def test_en_ingles_salen_en_ingles():
    import os, subprocess, sys
    r = subprocess.run([sys.executable, "-c", "from flow_lexa import textos as t; print(t.PERIODO['mes'], t.TUS_NUMEROS, t.de_ordenes(2))"],
                       env={**os.environ, "FLOW_LEXA_IDIOMA": "en"}, capture_output=True, text=True)
    assert r.stdout.strip() == "Month Your numbers of 2 commands"
