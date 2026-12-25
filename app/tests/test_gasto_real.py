"""Uso y gasto: cada servicio con lo que se usó de verdad, a su precio, sin contar dos veces."""
import json

from flow_lexa import gasto


def _g(ts, **k):
    return {"ts": ts, "servicio": "groq", "modelo": "whisper-large-v3-turbo", **k}


def test_nombre_de_cada_modelo():
    assert gasto.nombre_modelo("claude-haiku-5-5") == "Claude Haiku 5.5"
    assert gasto.nombre_modelo("claude-sonnet-4-5-20250929") == "Claude Sonnet 4.5"
    assert gasto.nombre_modelo("gemini-flash-latest") == "gemini-flash-latest" and gasto.nombre_modelo(None) == "Claude"


def test_groq_cobra_diez_segundos_como_minimo_y_cada_modelo_su_precio():
    assert abs(gasto._usd_groq(3, usd_hora=0.04) - 10 / 3600 * 0.04) < 1e-12
    assert abs(gasto._usd_groq(3600, "whisper-large-v3", 0.04) - 0.111) < 1e-12
    assert gasto._usd_groq(3600, "whisper-large-v3", 0) == 0        # cuenta gratis


def test_lo_anotado_reemplaza_al_calculo_y_no_se_suma_dos_veces(tmp_path):
    est = tmp_path / "e.jsonl"
    est.write_text("".join(json.dumps(x) + "\n" for x in (
        {"fecha": "2026-12-23T10:00:00", "palabras": 9, "segundos": 3600, "fuente": "ia"},
        {"fecha": "2026-12-24T10:00:05", "palabras": 9, "segundos": 3600, "fuente": "ia"})), encoding="utf-8")
    d = gasto.groq_por_dia(path=est, usd_hora=0.04, servicios=[_g("2026-12-24T10:00:00", segundos=3600), _g("2026-12-24T11:00:00")])
    assert abs(d["2026-12-23"] - 0.04) < 1e-9
    assert abs(d["2026-12-24"] - 0.04 - 10 / 3600 * 0.04) < 1e-9


def test_voz_de_xai_por_letra():
    assert abs(gasto.xai_por_dia([{"ts": "2026-12-24T10:00:00", "servicio": "xai", "letras": 2000}])["2026-12-24"] - 0.03) < 1e-12


def test_voz_de_elevenlabs_por_letra_y_mismos_precios_que_el_tope():
    assert abs(gasto.voz_por_dia("eleven", [{"ts": "2026-12-24T10:00:00", "servicio": "eleven", "letras": 2000}])["2026-12-24"] - 0.08) < 1e-12
    from pathlib import Path
    precios = json.loads((Path(__file__).resolve().parents[2] / "service/lexa_bot/precios.json").read_text())["servicios"]
    assert {k: precios[k] for k in gasto._PRECIOS_SERVICIOS_DEFECTO} == gasto._PRECIOS_SERVICIOS_DEFECTO
