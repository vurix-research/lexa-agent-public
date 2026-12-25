"""Tope mensual real: IA + Groq + xAI cuentan para el corte; prueba no cuenta; presupuesto bien leído."""
from __future__ import annotations

import json
import os

import pytest

from lexa_bot import config, gasto


def _fila(path, **d):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(d) + "\n")


@pytest.fixture
def datos(tmp_path, monkeypatch, precios_ok):
    monkeypatch.setenv("LEXA_BOT_DATA", str(tmp_path))
    monkeypatch.setenv("LEXA_BOT_HOY", "2026-10-15")
    monkeypatch.delenv("LEXA_BOT_BUDGET_USD", raising=False)
    monkeypatch.delenv("FLOW_LEXA_GROQ_USD_HORA", raising=False)
    return tmp_path


def test_elevenlabs_cuenta_para_el_corte(datos):
    antes = gasto.gasto_mes()
    _fila(datos / "servicios.jsonl", ts="2026-10-10T10:00:00", servicio="eleven", modelo="eleven_flash_v2_5", letras=100_000)   # 4 USD
    assert abs(gasto.gasto_mes() - antes - 4.0) < 1e-9
    assert gasto.cabe_llamada(gasto.usd_voz("eleven", 1000), presupuesto=antes + 4.03) is False
    assert gasto.cabe_llamada(gasto.usd_voz("eleven", 1000), presupuesto=antes + 4.05) is True


def test_groq_y_xai_cuentan_para_el_corte(datos):
    uso = datos / "uso.jsonl"
    srv = datos / "servicios.jsonl"
    _fila(uso, ts="2026-10-10T10:00:00", usd=9.0)                       # IA: 9
    _fila(srv, ts="2026-10-10T10:00:00", servicio="groq", modelo="whisper-large-v3-turbo", segundos=3600.0)
    _fila(srv, ts="2026-10-10T10:00:00", servicio="xai", modelo="tts", letras=50_000)  # 0,75 USD
    g = gasto.gasto_mes(dia=None)
    assert g == pytest.approx(9.0 + 0.04 + 0.75, rel=1e-6)
    assert gasto.llm_permitido(presupuesto=10.0) is True


def test_prueba_no_cuenta(datos):
    srv = datos / "servicios.jsonl"
    _fila(srv, ts="2026-10-10T10:00:00", servicio="groq", modelo="whisper-large-v3", segundos=3600.0, prueba=True)
    assert gasto.gasto_servicios_mes() == 0.0


def test_siguiente_llamada_de_cada_tipo_no_sale(datos):
    _fila(datos / "uso.jsonl", ts="2026-10-10T10:00:00", usd=9.99)
    # Quedan 0,01 USD: una dictada larga a Groq (30 min, 0,02 USD) ya no cabe
    assert gasto.cabe_llamada(gasto.usd_groq(1800.0, "whisper-large-v3-turbo"), presupuesto=10.0) is False
    # xAI: un texto de 1000 letras (0,015 USD) no cabe
    assert gasto.cabe_llamada(gasto.usd_xai(1000), presupuesto=10.0) is False
    # IA: peor caso de una llamada Sonnet (10k de entrada, 4096 de salida: ~0,06 USD)
    costo = gasto.costo_max_ia("claude-sonnet-5-5", 10_000, 4096)
    assert gasto.cabe_llamada(costo, presupuesto=10.0) is False


def test_llamada_chica_cabe_si_queda_margen(datos):
    _fila(datos / "uso.jsonl", ts="2026-10-10T10:00:00", usd=5.0)
    assert gasto.cabe_llamada(gasto.usd_xai(40), presupuesto=10.0) is True


def test_presupuesto_coma_e_inf(monkeypatch):
    monkeypatch.setenv("LEXA_BOT_BUDGET_USD", "10,5")
    assert config.presupuesto_usd() == 10.5
    monkeypatch.setenv("LEXA_BOT_BUDGET_USD", "inf")
    assert config.presupuesto_usd() == config.PRESUPUESTO_DEFAULT_USD


def test_voz_env_path_respeta_variables(monkeypatch, tmp_path):
    monkeypatch.delenv("LEXA_ENV", raising=False)
    monkeypatch.delenv("VOZ_ENV", raising=False)
    monkeypatch.delenv("FLOW_LEXA_VOZ_ENV", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert config.voz_env_path() == tmp_path / "voz" / ".env"
    monkeypatch.setenv("VOZ_ENV", str(tmp_path / "x.env"))
    assert config.voz_env_path() == tmp_path / "x.env"
