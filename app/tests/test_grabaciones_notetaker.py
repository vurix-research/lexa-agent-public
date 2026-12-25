"""Grabaciones: diccionario personal, título vs calidad, notas rápidas, filtros y tareas."""
import datetime
import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests.test_fase2 import _entorno  # noqa: E402


# ---- diccionario (mismo diccionario.txt que el dictado) ----

def test_aplicar_palabra_completa_sin_mayusculas():
    from flow_lexa import diccionario
    p = [("cobia", "Kovia")]
    assert diccionario.aplicar("hablamos de Cobia y COBIA", p) == "hablamos de Kovia y Kovia"
    # no toca palabras que contienen el mal
    assert diccionario.aplicar("cobias", p) == "cobias"


def test_aplicar_frase_larga_gana_sobre_la_corta():
    from flow_lexa import diccionario
    p = [("kovia", "Kovia"), ("kovia jr", "Kovia Jr")]
    assert diccionario.aplicar("kovia jr y kovia", p) == "Kovia Jr y Kovia"


def test_aplicar_segmentos_no_muta_y_mantiene_forma():
    from flow_lexa import diccionario
    segs = [{"t": 0.0, "quien": "Yo", "texto": "llamé a cobia"}, {"t": 3.0, "quien": "Otra", "texto": ""}]
    out = diccionario.aplicar_segmentos(segs, [("cobia", "Kovia")])
    assert out[0] == {"t": 0.0, "quien": "Yo", "texto": "llamé a Kovia"}
    assert segs[0]["texto"] == "llamé a cobia"
    assert out[1]["texto"] == ""


def test_vocabulario_sin_repetir_y_con_limite():
    from flow_lexa import diccionario
    p = [("a", "Kovia"), ("b", "kovia"), ("c", "Lexa")]
    assert diccionario.vocabulario(p) == ["Kovia", "Lexa"]
    assert len(diccionario.vocabulario([(str(i), f"w{i}") for i in range(100)], limite=5)) == 5


def test_agregar_conserva_comentarios_y_entradas(tmp_path):
    from flow_lexa import diccionario
    txt = tmp_path / "diccionario.txt"
    txt.write_text("# mi diccionario\nhola=Hola\n", encoding="utf-8")
    assert diccionario.agregar("cobia", "Kovia", path=txt) is True
    texto = txt.read_text(encoding="utf-8")
    assert "# mi diccionario" in texto and "hola=Hola" in texto
    assert ("cobia", "Kovia") in diccionario.leer_txt(txt)
    # repetir lo mismo no cambia el archivo
    assert diccionario.agregar("cobia", "Kovia", path=txt) is False


def test_agregar_rechaza_entradas_vacias_o_iguales(tmp_path):
    from flow_lexa import diccionario
    txt = tmp_path / "d.txt"
    with pytest.raises(ValueError):
        diccionario.agregar("", "Kovia", path=txt)
    with pytest.raises(ValueError):
        diccionario.agregar("Kovia", "Kovia", path=txt)


# ---- título vs calidad ----

def test_limpiar_titulo_saca_la_nota_de_calidad():
    from flow_lexa import resumen
    assert resumen.limpiar_titulo("Seguimiento Kovia (transcripción confusa)") == ("Seguimiento Kovia", "confusa")
    assert resumen.limpiar_titulo("Reunión con Juan") == ("Reunión con Juan", "")
    # un paréntesis que no es de calidad se queda
    assert resumen.limpiar_titulo("Reunión (duración 20 min)")[0] == "Reunión (duración 20 min)"


def test_parsear_devuelve_calidad_separada_del_titulo():
    from flow_lexa import resumen
    d = resumen._parsear('{"titulo": "Kovia (audio cortado)", "resumen": "x", "calidad": "buena"}')
    assert d["titulo"] == "Kovia"
    assert d["calidad"] == "buena"          # la marca del JSON manda
    d2 = resumen._parsear('{"titulo": "Kovia (transcripción confusa)", "resumen": "x"}')
    assert d2["titulo"] == "Kovia" and d2["calidad"] == "confusa"
    d3 = resumen._parsear('{"titulo": "Kovia", "resumen": "x", "calidad": "confusa"}')
    assert d3["titulo"] == "Kovia" and d3["calidad"] == "confusa"


def test_vocabulario_llega_al_prompt(monkeypatch):
    from flow_lexa import resumen
    capturado = {}

    def falso(texto, key, plantilla="auto"):
        capturado["texto"] = texto
        return {"texto": "", "uso": None, "raw": {}}

    monkeypatch.setattr(resumen, "_pedir", falso)
    monkeypatch.setattr(resumen, "_fake", lambda: False)
    monkeypatch.setattr(resumen, "_leer_key", lambda: "k")
    monkeypatch.setattr(resumen, "permitir", lambda: True)
    monkeypatch.setattr(resumen, "sumar", lambda r=None: None)
    resumen.resumir("hola", vocabulario=["Kovia", "Lexa"])
    assert "Kovia, Lexa" in capturado["texto"]
    assert "hola" in capturado["texto"]


# ---- notas rápidas ----

def test_limpiar_dictado_quita_muletillas_y_puntua():
    from flow_lexa import nota_rapida as n
    assert n.limpiar_dictado("eh, mañana llamo a Kovia um  pasame el mail") == "Mañana llamo a Kovia pasame el mail."
    assert n.limpiar_dictado("ehm") == ""
    assert n.limpiar_dictado("ya lo hice!") == "Ya lo hice!"
    assert n.limpiar_dictado("  hola ,  che ") == "Hola, che."


def test_titulo_de_corta_sin_cortar_palabras():
    from flow_lexa import nota_rapida as n
    t = n.titulo_de("Mañana llamo a Kovia para cerrar el presupuesto de la semana que viene.", largo=30)
    assert t.endswith("…") and " " not in t[-2:-1] and len(t) <= 31


def test_interpretar_respuesta_ia():
    from flow_lexa import nota_rapida as n
    r = n.interpretar_respuesta('```json\n{"tipo": "Pendiente", "titulo": "Llamar a Kovia", "texto": "Llamar a Kovia."}\n```')
    assert r == {"tipo": "pendiente", "titulo": "Llamar a Kovia", "texto": "Llamar a Kovia."}
    assert n.interpretar_respuesta("no es json") is None
    assert n.interpretar_respuesta('{"tipo": "x", "texto": ""}') is None
    assert n.interpretar_respuesta('{"texto": "algo"}')["tipo"] == "idea"


def test_ordenar_con_ia_sin_clave_no_sale_a_la_red(monkeypatch):
    from flow_lexa import nota_rapida as n, resumen
    monkeypatch.setattr(resumen, "_fake", lambda: False)
    monkeypatch.setattr(resumen, "_leer_key", lambda: None)
    llamado = []
    monkeypatch.setattr(resumen, "generar_texto", lambda *a, **k: llamado.append(1) or (None, "key"))
    assert n.ordenar_con_ia("llamar a Kovia") is None
    assert llamado == []


def test_grabar_mic_para_cuando_le_dicen_y_limpia_el_proceso():
    from flow_lexa import nota_rapida as n
    estado = {"llamadas": 0, "cerrado": False}

    def parar():
        estado["llamadas"] += 1
        return estado["llamadas"] > 3

    def quitar(proc):
        estado["cerrado"] = True

    dur = n.grabar_mic(Path("/nunca/usado.wav"), parar, arrancar=lambda p: object(), quitar=quitar)
    assert dur >= 0 and estado["cerrado"] is True


def test_grabar_mic_respeta_el_tope_de_tiempo():
    from flow_lexa import nota_rapida as n
    dur = n.grabar_mic(Path("/x.wav"), lambda: False, max_seg=0, arrancar=lambda p: None, quitar=lambda p: None)
    assert dur < 2


def test_guardar_nota_queda_en_grabaciones_como_nota(monkeypatch):
    with tempfile.TemporaryDirectory(prefix="nota-test.") as tmp:
        _entorno(tmp)
        from flow_lexa import llamadas, nota_rapida as n
        lid = n.guardar("Mañana llamo a Kovia.", duracion=4, orden=None)
        d = llamadas.obtener(lid)
        assert d["tipo"] == "nota"
        assert d["resumen"] == "Mañana llamo a Kovia."
        assert d["titulo"].startswith("Mañana llamo a Kovia")
        assert [x["id"] for x in llamadas.listar(tipo="notas")] == [lid]
        assert llamadas.listar(tipo="llamadas") == []


def test_nota_pendiente_aparece_en_con_pendientes_y_en_notas():
    with tempfile.TemporaryDirectory(prefix="nota-test.") as tmp:
        _entorno(tmp)
        from flow_lexa import llamadas, nota_rapida as n
        idea = n.guardar("Una idea para el logo.", orden={"tipo": "idea", "titulo": "Idea logo", "texto": "Idea para el logo."})
        pend = n.guardar("Pagar la luz.", orden={"tipo": "pendiente", "titulo": "Pagar luz", "texto": "Pagar la luz."})
        assert [x["id"] for x in llamadas.listar(tipo="pendientes")] == [pend]
        assert {x["id"] for x in llamadas.listar(tipo="notas")} == {idea, pend}


def test_listar_muestra_titulos_viejos_sin_la_nota_de_calidad():
    with tempfile.TemporaryDirectory(prefix="nota-test.") as tmp:
        _entorno(tmp)
        from flow_lexa import llamadas
        lid = llamadas.guardar(titulo="Seguimiento Kovia (transcripción confusa)", fecha="2026-12-01T10:00:00",
                               duracion=60, resumen="x")
        d = llamadas.obtener(lid)
        assert d["titulo"] == "Seguimiento Kovia"
        assert d["calidad"] == "confusa"


def test_calidad_se_guarda_y_se_lee():
    with tempfile.TemporaryDirectory(prefix="nota-test.") as tmp:
        _entorno(tmp)
        from flow_lexa import llamadas
        lid = llamadas.guardar(titulo="Reunión", fecha="2026-12-01T10:00:00", duracion=60, resumen="x")
        assert llamadas.obtener(lid)["calidad"] == ""
        llamadas.actualizar_resumen(lid, calidad="confusa")
        assert llamadas.obtener(lid)["calidad"] == "confusa"


# ---- tareas desde la grabación ----

def test_manana_9_es_el_dia_siguiente_a_las_nueve():
    from flow_lexa import tareas_grab
    ahora = datetime.datetime(2026, 12, 31, 23, 30)
    assert tareas_grab.manana_9(ahora) == "2027-01-01T09:00:00"


def test_texto_tarea_agrega_responsable_solo_si_no_es_yo():
    from flow_lexa import tareas_grab as t
    assert t.texto_tarea("Mandar propuesta", "Yo") == "Mandar propuesta"
    assert t.texto_tarea("Mandar propuesta", "Juan") == "Mandar propuesta (Juan)"
    assert t.texto_tarea("Mandar propuesta", "Otra persona") == "Mandar propuesta (Otra persona)"


def test_recordarme_y_agendar_crean_items_locales():
    with tempfile.TemporaryDirectory(prefix="nota-test.") as tmp:
        _entorno(tmp)
        from flow_lexa import recordatorios, tareas, tareas_grab
        rid = tareas_grab.recordarme("Mandar propuesta", "Juan")
        assert rid
        assert recordatorios.obtener(rid)["texto"] == "Mandar propuesta (Juan)"
        tid = tareas_grab.agendar("Pagar la luz")
        assert tid
        with pytest.raises(ValueError):
            tareas_grab.agendar("   ")
