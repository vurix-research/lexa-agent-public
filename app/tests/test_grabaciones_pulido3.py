"""Pulido 3 de Grabaciones: estados que dicen qué pasa y ofrecen una acción, textos en inglés y
el marcador «fallo» que se guarda cuando no sale el resumen."""
import re

import pytest

from flow_lexa import grab_estados as ge
from flow_lexa import textos as tx


@pytest.fixture(autouse=True)
def _aislar_home(tmp_path, monkeypatch):
    casa = tmp_path / "home"
    casa.mkdir(exist_ok=True)
    monkeypatch.setenv("HOME", str(casa))
    for var, sub in (("XDG_DATA_HOME", ".local/share"), ("XDG_CONFIG_HOME", ".config"),
                     ("XDG_CACHE_HOME", ".cache"), ("XDG_STATE_HOME", ".local/state"),
                     ("XDG_RUNTIME_DIR", "run")):
        ruta = casa / sub
        ruta.mkdir(parents=True, exist_ok=True)
        monkeypatch.setenv(var, str(ruta))
    monkeypatch.setenv("FLOW_LEXA_TEST", "1")
    monkeypatch.setenv("FLOW_LEXA_DATA_DIR", str(tmp_path))


SEGS = [dict(t=0, marca="00:00", quien="Yo", texto="Hola")]


# --- Estado tras resumir --------------------------------------------------------------------

def test_fallo_del_resumen_con_transcripcion_queda_marcado():
    assert ge.estado_tras_resumen({"ok": False, "resumen": "x"}, SEGS) == ge.FALLO


def test_resumen_bien_no_marca_nada():
    assert ge.estado_tras_resumen({"ok": True, "resumen": "x"}, SEGS) == ""
    # Un resumen que viene del modelo sin el campo ok tampoco es un fallo.
    assert ge.estado_tras_resumen({"resumen": "x"}, SEGS) == ""


def test_sin_transcripcion_no_hay_fallo_de_resumen():
    # Sin voz detectada el aviso va en el resumen y no hay nada que reintentar.
    assert ge.estado_tras_resumen({"ok": False, "resumen": "No se detectó voz"}, []) == ""


# --- Qué es un fallo al mostrar -------------------------------------------------------------

def test_resumen_viejo_que_era_un_error_cuenta_como_fallo():
    assert ge.es_texto_fallo(tx.FALTA_KEY_TRANS)
    assert ge.es_texto_fallo("No pude resumir esta llamada.")
    assert not ge.es_texto_fallo("Reunión para cerrar el presupuesto.")


def test_fallo_por_estado_o_por_texto_viejo_pero_no_mientras_procesa():
    assert ge.es_fallo("fallo", "")
    assert ge.es_fallo("", tx.FALTA_KEY_TRANS)
    assert not ge.es_fallo("", "Resumen normal")
    assert not ge.es_fallo("fallo", "", en_proceso=True)


# --- Lista vacía ----------------------------------------------------------------------------

def test_lista_vacia_primera_vez_sin_grabaciones():
    assert ge.lista_vacia("", "todas", hay_alguna=False) == "primera_vez"


def test_lista_vacia_con_filtro_o_busqueda_no_es_primera_vez():
    assert ge.lista_vacia("", "pendientes", hay_alguna=True) == "filtro"
    assert ge.lista_vacia("  anticipo ", "todas", hay_alguna=True) == "busqueda"
    assert ge.lista_vacia("anticipo", "llamadas", hay_alguna=False) == "busqueda"


# --- Textos ---------------------------------------------------------------------------------

NUEVOS = ["GRAB_PRIMERA_VEZ", "GRAB_VACIO_FILTRO", "GRAB_VACIO_BUSCA", "GRAB_VER_TODAS",
          "GRAB_BORRAR_BUSCA", "GRAB_SIN_KEY", "GRAB_RESUMEN_FALLO", "GRAB_PROCESO_FALLO",
          "GRAB_REINTENTAR", "GRAB_SIN_MODELO", "GRAB_MIC_NO", "GRAB_REVISAR_MIC",
          "GRAB_MIC_OCUPADO", "NOTA_SIN_KEY"]


def test_textos_nuevos_existen_en_ingles_con_las_mismas_llaves():
    from flow_lexa import textos_en
    for k in NUEVOS:
        assert k in textos_en.EN, k
        es = getattr(tx, k)
        en = textos_en.EN[k]
        assert set(re.findall(r"\{(\w+)\}", es)) == set(re.findall(r"\{(\w+)\}", en)), k


def test_textos_nuevos_no_tienen_frases_en_espanol_en_ingles():
    from flow_lexa import textos_en
    for k in NUEVOS:
        en = textos_en.EN[k]
        assert not re.search(r"\b(el|la|los|las|de|para|tu|tus|hace)\b", en), (k, en)


# --- Lo que guarda la base ------------------------------------------------------------------

def _grabacion(ll, **kw):
    return ll.guardar(
        "Llamada de prueba", "2026-12-17T10:00:00", 60, "",
        transcripcion=list(SEGS), **kw)


def test_re_resumir_bien_quita_el_fallo(monkeypatch):
    from flow_lexa import llamadas, resumen
    lid = _grabacion(llamadas)
    llamadas.actualizar_resumen(lid, estado="fallo", resumen=tx.GRAB_RESUMEN_FALLO)
    monkeypatch.setattr(resumen, "resumir", lambda *a, **k: {
        "ok": True, "titulo": "Nueva", "resumen": "Ya salió.", "tareas": [], "decisiones": [],
        "plantilla": "llamada", "tipo": "llamada", "calidad": ""})
    r = llamadas.re_resumir(lid)
    assert r["ok"]
    assert llamadas.obtener(lid)["estado"] == ""
    assert llamadas.obtener(lid)["resumen"] == "Ya salió."


def test_re_resumir_que_falla_deja_el_fallo_y_el_texto_anterior(monkeypatch):
    from flow_lexa import llamadas, resumen
    lid = _grabacion(llamadas)
    llamadas.actualizar_resumen(lid, estado="fallo", resumen=tx.GRAB_RESUMEN_FALLO)
    monkeypatch.setattr(resumen, "resumir", lambda *a, **k: {"ok": False, "resumen": "No pude resumir esta llamada."})
    r = llamadas.re_resumir(lid)
    assert not r["ok"]
    assert llamadas.obtener(lid)["estado"] == "fallo"


def test_ordenar_nota_sin_clave_avisa_el_motivo(monkeypatch):
    from flow_lexa import cerebro, resumen
    monkeypatch.setattr(resumen, "generar_texto", lambda *a, **k: (None, "key"))
    r = cerebro.ordenar_ia("Comprar anticipo para la mudanza el viernes")
    assert r["ok"] is False
    assert r["motivo"] == "key"
