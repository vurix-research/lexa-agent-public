"""Transcripción en vivo y preguntar en vivo: trozos, corte en la pausa, cuándo no transcribir, lo que
sale a la IA (solo texto, últimos 5 minutos) y el nivel de cada pista. Datos inventados; sin micrófono,
sin modelo y sin red (el motor y la IA se reemplazan)."""
import math
import sys
import wave
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from flow_lexa import vivo  # noqa: E402

np = pytest.importorskip("numpy")


def _wav(path, muestras, rate=16000):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(np.asarray(muestras, dtype="<i2").tobytes())
    return path


def test_agregar_y_leer_trozos(tmp_path):
    vivo.agregar(tmp_path, "Yo", 10.0, 22.5, "  hola   che ")
    vivo.agregar(tmp_path, "Otra persona", 0.0, 9.0, "buen día")
    vivo.agregar(tmp_path, "Yo", 30, 31, "   ")  # vacío: no se guarda
    segs = vivo.leer(tmp_path)
    assert [s["quien"] for s in segs] == ["Otra persona", "Yo"]
    assert segs[1]["texto"] == "hola che"


def test_leer_salta_lineas_rotas(tmp_path):
    p = vivo.ruta(tmp_path)
    p.write_text('{"quien":"Yo","t0":1,"t1":2,"texto":"ok"}\n{roto\n{"t0":"x"}\n', encoding="utf-8")
    assert [s["texto"] for s in vivo.leer(tmp_path)] == ["ok"]
    assert vivo.leer(tmp_path / "no-existe") == []


def test_ultimas_y_ventana_de_5_minutos():
    segs = [{"quien": "Yo", "t0": i * 60.0, "t1": i * 60.0 + 30, "texto": f"frase {i}"} for i in range(10)]
    assert [s["texto"] for s in vivo.ultimas(segs, 3)] == ["frase 7", "frase 8", "frase 9"]
    ahora = 9 * 60 + 40
    recientes = vivo.ventana(segs, ahora)
    assert recientes[0]["texto"] == "frase 5"      # 5 min antes de 9:40 es 4:40: el trozo 4 termina 4:30
    assert all(s["t1"] >= ahora - 300 for s in recientes)


def test_texto_para_ia_es_solo_texto_con_hora_y_quien():
    segs = [{"quien": "Yo", "t0": 65, "t1": 70, "texto": "ya lo mando"}]
    assert vivo.texto_para_ia(segs) == "[1:05] Yo: ya lo mando"


def test_texto_para_ia_recorta_por_el_tope():
    segs = [{"quien": "Yo", "t0": i, "t1": i + 1, "texto": "x" * 500} for i in range(60)]
    assert len(vivo.texto_para_ia(segs)) <= vivo.MAX_TEXTO_IA


def test_elegir_corte_busca_la_pausa_al_final():
    fps = 50.0
    e = [0.2] * 400 + [0.001] * 20 + [0.2] * 60  # pausa corta dentro de los últimos 4 s
    i = vivo.elegir_corte(e, fps=fps, buscar_s=4.0)
    assert 400 <= i <= 420
    assert vivo.elegir_corte([], fps=fps) == 0


def test_elegir_corte_sin_ventana_para_buscar():
    assert vivo.elegir_corte([0.5], fps=50.0, buscar_s=4.0) == 1


def test_hay_voz_umbral():
    assert vivo.hay_voz([0.0005, 0.02])
    assert not vivo.hay_voz([0.0001, 0.001])
    assert not vivo.hay_voz([])


def test_cpu_ocupada_por_carga_relativa():
    assert vivo.cpu_ocupada(12.0, 20) is False       # 60 % en el umbral: no pasa
    assert vivo.cpu_ocupada(13.0, 20) is True
    assert vivo.cpu_ocupada(None, 20) is False        # sin datos no bloquea
    assert vivo.cpu_ocupada(5, 0) is False


def test_procesar_pista_transcribe_trozos_con_voz(tmp_path, monkeypatch):
    """20 s de voz inventada (tonos) y luego silencio: sale un trozo con texto del motor falso."""
    monkeypatch.setattr(vivo, "ocupada", lambda: False)
    rate = 16000
    t = np.arange(int(25 * rate)) / rate
    x = np.where(t < 20, 6000 * np.sin(2 * np.pi * 200 * t), 0.0)
    wav = _wav(tmp_path / "yo.wav", x.astype(np.int16))

    class Motor:
        llamadas = 0

        def recognize(self, audio, sample_rate):
            Motor.llamadas += 1
            assert sample_rate == rate
            assert audio.dtype == np.float32
            return "texto de prueba"

    p = vivo._Pista("Yo", wav)
    assert vivo._procesar_pista(p, Motor(), np, tmp_path) is True
    segs = vivo.leer(tmp_path)
    assert len(segs) == 1 and segs[0]["texto"] == "texto de prueba"
    assert segs[0]["t0"] == 0.0 and 15 <= segs[0]["t1"] <= 24
    assert p.desde > 0


def test_procesar_pista_espera_20_segundos(tmp_path, monkeypatch):
    monkeypatch.setattr(vivo, "ocupada", lambda: False)
    wav = _wav(tmp_path / "yo.wav", np.full(8000 * 10, 3000, dtype=np.int16))  # 10 s
    p = vivo._Pista("Yo", wav)
    assert vivo._procesar_pista(p, object(), np, tmp_path) is False
    assert vivo.leer(tmp_path) == []


def test_procesar_pista_no_trabaja_con_cpu_ocupada(tmp_path, monkeypatch):
    monkeypatch.setattr(vivo, "ocupada", lambda: True)
    wav = _wav(tmp_path / "yo.wav", np.full(16000 * 25, 3000, dtype=np.int16))
    p = vivo._Pista("Yo", wav)
    assert vivo._procesar_pista(p, object(), np, tmp_path) is False
    assert p.desde == 0  # no avanza: la próxima vuelta lo intenta de nuevo


def test_procesar_pista_con_archivo_que_no_existe(tmp_path):
    assert vivo._procesar_pista(vivo._Pista("Yo", tmp_path / "nada.wav"), object(), np, tmp_path) is False


def test_offset_datos_con_cabecera_incompleta(tmp_path):
    p = tmp_path / "yo.wav"
    p.write_bytes(b"RIFF" + b"\xff\xff\xff\xff" + b"WAVEfmt " + (16).to_bytes(4, "little")
                  + b"\x01\x00\x01\x00" + (16000).to_bytes(4, "little") + (32000).to_bytes(4, "little")
                  + b"\x02\x00\x10\x00" + b"data" + b"\xff\xff\xff\xff" + b"\x00\x00" * 10)
    assert vivo._offset_datos(p) == 44


def test_preguntar_sin_texto_no_llama_a_la_ia(monkeypatch):
    from flow_lexa import resumen
    monkeypatch.setattr(resumen, "generar_texto", lambda *a, **k: pytest.fail("no debía llamar"))
    r = vivo.preguntar("¿qué dijo?", [], 100.0, preset=vivo.PRESET_RECAP)
    assert r["ok"] is False and r["aviso"]


def test_preguntar_manda_solo_texto_de_los_ultimos_minutos(monkeypatch):
    from flow_lexa import resumen
    enviado = {}

    def falso(sistema, usuario, fake="", json_mode=False, max_tokens=800):
        enviado["usuario"] = usuario
        enviado["sistema"] = sistema
        return "Dijeron que el viernes entregan.", None

    monkeypatch.setattr(resumen, "generar_texto", falso)
    segs = [
        {"quien": "Yo", "t0": 0, "t1": 10, "texto": "esto es viejo"},
        {"quien": "Otra persona", "t0": 900, "t1": 910, "texto": "el viernes entregamos"},
    ]
    r = vivo.preguntar("", segs, 920.0, preset=vivo.PRESET_RECAP)
    assert r == {"ok": True, "respuesta": "Dijeron que el viernes entregan.", "aviso": ""}
    assert "viejo" not in enviado["usuario"]
    assert "el viernes entregamos" in enviado["usuario"]


def test_preguntar_libre_incluye_la_pregunta(monkeypatch):
    from flow_lexa import resumen
    enviado = {}
    monkeypatch.setattr(resumen, "generar_texto",
                        lambda s, u, **k: (enviado.setdefault("u", u) and "ok", None))
    segs = [{"quien": "Otra persona", "t0": 0, "t1": 5, "texto": "cuánto sale"}]
    vivo.preguntar("¿cuánto sale?", segs, 6.0)
    assert enviado["u"].startswith("Pregunta: ¿cuánto sale?")


@pytest.mark.parametrize("err,clave", [("tope", "PREG_ERR_TOPE"), ("key", "PREG_ERR_KEY"),
                                       ("red", "PREG_ERR_RED")])
def test_preguntar_muestra_el_aviso_del_error(monkeypatch, err, clave):
    from flow_lexa import resumen, textos as tx
    monkeypatch.setattr(resumen, "generar_texto", lambda *a, **k: (None, err))
    segs = [{"quien": "Yo", "t0": 0, "t1": 5, "texto": "hola"}]
    r = vivo.preguntar("", segs, 6.0, preset=vivo.PRESET_CONTESTO)
    assert r["ok"] is False and r["aviso"] == getattr(tx, clave)


def test_privacidad_vista_se_guarda_una_vez(tmp_path):
    from flow_lexa import ajustes
    db = tmp_path / "ajustes.db"
    assert vivo.privacidad_vista(path=db) is False
    vivo.marcar_privacidad_vista(path=db)
    assert vivo.privacidad_vista(path=db) is True


def test_transcripcion_viva_apagada_por_defecto(tmp_path, monkeypatch):
    from flow_lexa import ajustes
    monkeypatch.delenv("FLOW_LEXA_TRANSCRIPCION_VIVA", raising=False)
    db = tmp_path / "ajustes.db"
    assert ajustes.transcripcion_viva(path=db) is False  # apagado por defecto (RAM y CPU)
    ajustes.guardar("transcripcion_viva", "1", path=db)
    assert ajustes.transcripcion_viva(path=db) is True
    ajustes.guardar("transcripcion_viva", "0", path=db)
    assert ajustes.transcripcion_viva(path=db) is False


def test_arrancar_transcripcion_apagada_no_lanza_nada(monkeypatch, tmp_path):
    from flow_lexa import ajustes, transcribir
    monkeypatch.delenv("FLOW_LEXA_SIN_VIVO", raising=False)
    monkeypatch.setattr(ajustes, "transcripcion_viva", lambda *a, **k: False)
    monkeypatch.setattr(transcribir, "modelo_local_listo", lambda: True)
    assert vivo.arrancar_transcripcion(tmp_path) is None


def test_arrancar_transcripcion_sin_modelo_no_lanza_nada(monkeypatch, tmp_path):
    from flow_lexa import ajustes, transcribir
    monkeypatch.delenv("FLOW_LEXA_SIN_VIVO", raising=False)
    monkeypatch.setattr(ajustes, "transcripcion_viva", lambda *a, **k: True)
    monkeypatch.setattr(transcribir, "modelo_local_listo", lambda: False)
    assert vivo.arrancar_transcripcion(tmp_path) is None


def test_nivel_pista_viva_silencio_y_voz(tmp_path):
    from flow_lexa import grabador
    quieto = _wav(tmp_path / "otra.wav", np.zeros(16000, dtype=np.int16))
    fuerte = _wav(tmp_path / "yo.wav", np.full(16000, 3000, dtype=np.int16))
    assert grabador.nivel_pista_viva(quieto) == 0.0
    assert grabador.nivel_pista_viva(fuerte) == pytest.approx(1.0)
    assert grabador.nivel_pista_viva(tmp_path / "no.wav") is None
