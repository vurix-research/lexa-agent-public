"""Marcas de momento: segundo guardado, sin duplicar, pasan al resumen y quedan con la llamada.
Datos inventados; todo en carpetas temporales."""
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from flow_lexa import marcas  # noqa: E402


def test_fmt_tiempo_mm_ss_y_horas():
    assert marcas.fmt_tiempo(0) == "0:00"
    assert marcas.fmt_tiempo(75.9) == "1:15"
    assert marcas.fmt_tiempo(3725) == "1:02:05"
    assert marcas.fmt_tiempo(None) == "0:00"
    assert marcas.fmt_tiempo("basura") == "0:00"


def test_agregar_y_leer_ordenado(tmp_path):
    marcas.agregar(tmp_path, 95.0, nota="precio")
    marcas.agregar(tmp_path, 12.4)
    lista = marcas.leer(tmp_path)
    assert [m["t"] for m in lista] == [12.4, 95.0]
    assert lista[1]["nota"] == "precio"


def test_dos_toques_en_el_mismo_segundo_cuentan_una_vez(tmp_path):
    marcas.agregar(tmp_path, 30.2)
    marcas.agregar(tmp_path, 30.7)
    assert len(marcas.leer(tmp_path)) == 1


def test_segundo_invalido_no_se_guarda(tmp_path):
    with pytest.raises(ValueError):
        marcas.agregar(tmp_path, float("nan"))
    with pytest.raises(ValueError):
        marcas.agregar(tmp_path, -3)
    assert marcas.leer(tmp_path) == []


def test_archivo_roto_o_a_mano_no_rompe(tmp_path):
    (tmp_path / marcas.ARCHIVO).write_text("{no es json", encoding="utf-8")
    assert marcas.leer(tmp_path) == []
    (tmp_path / marcas.ARCHIVO).write_text(json.dumps([
        {"t": "x"}, "suelta", {"t": 5, "nota": "  ok   bien  "}, {"t": -1},
    ]), encoding="utf-8")
    assert marcas.leer(tmp_path) == [{"t": 5.0, "nota": "ok bien"}]


def test_nota_se_recorta(tmp_path):
    m = marcas.agregar(tmp_path, 4, nota="x" * 500)
    assert len(m["nota"]) == marcas.MAX_NOTA


def test_texto_para_resumen():
    assert marcas.texto_para_resumen([]) == ""
    texto = marcas.texto_para_resumen([{"t": 65, "nota": "acordaron fecha"}, {"t": 200, "nota": ""}])
    assert "1:05: acordaron fecha" in texto
    assert "- 3:20" in texto
    assert "destacalos" in texto


def test_inicio_y_segundos_desde_inicio(tmp_path):
    marcas.escribir_inicio(tmp_path, epoch=1000.0)
    assert marcas.segundos_desde_inicio(tmp_path, ahora=1042.5) == pytest.approx(42.5)
    assert marcas.segundos_desde_inicio(tmp_path / "no", ahora=5) is None


def test_marcar_en_curso_sin_grabacion_no_hace_nada(tmp_path, monkeypatch):
    from flow_lexa import grabador
    monkeypatch.setattr(grabador, "leer_sesion", lambda: None)
    assert marcas.marcar_en_curso() == (False, "")


def test_marcar_en_curso_guarda_el_segundo(tmp_path, monkeypatch):
    from flow_lexa import grabador
    monkeypatch.setattr(grabador, "leer_sesion", lambda: tmp_path)
    marcas.escribir_inicio(tmp_path, epoch=1000.0)
    ok, texto = marcas.marcar_en_curso(nota="cliente", ahora=1000.0 + 83)
    assert ok and texto == "1:23"
    assert marcas.leer(tmp_path)[0]["nota"] == "cliente"


def test_llamada_guarda_y_devuelve_marcas(tmp_path):
    from flow_lexa import llamadas
    db = tmp_path / "llamadas.db"
    lid = llamadas.guardar("Llamada de prueba", "2026-01-02T10:00:00", 120, path=db)
    llamadas.guardar_marcas(lid, [{"t": 40, "nota": "dato"}, {"t": "mal"}], path=db)
    d = llamadas.obtener(lid, path=db)
    assert d["marcas"] == [{"t": 40.0, "nota": "dato"}]
    lid2 = llamadas.guardar("Sin marcas", "2026-01-02T11:00:00", 60, path=db)
    assert llamadas.obtener(lid2, path=db)["marcas"] == []


def test_resumir_recibe_marcas_en_el_material(monkeypatch):
    from flow_lexa import resumen
    vistos = []

    def falso(texto, plantilla="auto"):
        vistos.append(texto)
        return resumen._vacio("")

    monkeypatch.setattr(resumen, "_resumir_ia", falso)
    resumen.resumir("Yo: hola", marcas=[{"t": 61, "nota": "fecha"}])
    assert "1:01: fecha" in vistos[0]
    resumen.resumir("Yo: hola")
    assert "Momentos" not in vistos[1]
