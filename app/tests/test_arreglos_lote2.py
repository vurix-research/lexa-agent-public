"""Arreglos lote 2: papelera, presupuesto, recurrencia doble, recordatorios, parada vieja, JSONL, zona DST.
Todo en un tmp con HOME/XDG_* aislados (entorno_falso); nunca toca datos reales."""
import datetime
import json
import os
import sys
import tempfile
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.test_fase1 import entorno_falso  # noqa: E402
from tests.test_fase2 import _entorno  # noqa: E402

T0 = datetime.datetime(2026, 10, 24, 12, 0, 0, tzinfo=datetime.timezone.utc)


def test_restaurar_llamada_conserva_mis_notas_y_hecha_en():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import llamadas, papelera
        from flow_lexa.store import conectar
        lid = llamadas.guardar(titulo="Con notas", fecha="2026-10-24T17:30:00-04:00", duracion=5,
                               tareas=[{"texto": "Enviar", "hecha": 1, "responsable": "Yo"}])
        llamadas.guardar_mis_notas(lid, "mis apuntes privados")
        with conectar() as c:
            c.execute("UPDATE tareas_llamada SET hecha_en = '2026-10-24T18:00:00' WHERE llamada_id = ?", (lid,))
            c.commit()
        pid = papelera.tirar_llamada(lid, ahora=T0)
        assert llamadas.obtener(lid) is None
        assert papelera.restaurar(pid)
        assert llamadas.obtener(lid)["mis_notas"] == "mis apuntes privados"
        with conectar() as c:
            assert c.execute("SELECT hecha_en FROM tareas_llamada WHERE llamada_id = ?", (lid,)).fetchone()[0] \
                == "2026-10-24T18:00:00"


def test_restaurar_tarea_conserva_hecha_en():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import papelera, tareas
        tid = tareas.crear("Pagar luz", recordar=False)
        tareas.marcar(f"t:{tid}", True)
        antes = tareas.obtener(tid)["hecha_en"]
        assert antes
        pid = papelera.tirar_tarea(tid)
        assert papelera.restaurar(pid)
        assert tareas.obtener(tid)["hecha_en"] == antes


def test_presupuesto_sin_service_usa_env_de_voz_y_gasto_propio(monkeypatch):
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        entorno_falso(tmp)
        monkeypatch.delenv("LEXA_BOT_BUDGET_USD", raising=False)
        from flow_lexa import gasto, presupuesto
        from flow_lexa.paths import voz_env_path
        voz_env_path().parent.mkdir(parents=True, exist_ok=True)
        voz_env_path().write_text("LEXA_BOT_BUDGET_USD=17.5\n", encoding="utf-8")
        monkeypatch.setattr(presupuesto, "_lexa_bot", lambda: (_ for _ in ()).throw(ImportError("sin service")))
        monkeypatch.setattr(gasto, "leer_gasto_mes", lambda *a, **k: {"usd_mes": 4.25})
        assert presupuesto.leer() == {"gastado": 4.25, "presupuesto": 17.5}
        voz_env_path().write_text("", encoding="utf-8")
        assert presupuesto.leer()["presupuesto"] == presupuesto.DEFECTO_USD


def test_marcar_hecha_dos_veces_clona_una_sola_vez():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import tareas
        from flow_lexa.store import conectar
        tid = tareas.crear("Regar", vencimiento="2026-10-24", rrule="FREQ=DAILY", recordar=False)
        assert tareas.marcar(f"t:{tid}", True, ahora=T0)
        assert tareas.marcar(f"t:{tid}", True, ahora=T0)
        with conectar() as c:
            n = c.execute("SELECT COUNT(*) FROM tareas WHERE texto = 'Regar'").fetchone()[0]
        assert n == 2   # original + una siguiente


def test_tick_reclama_cada_recordatorio_justo_antes_de_mostrarlo():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import recordatorios as r
        from flow_lexa.store import conectar
        r1 = r.crear("uno", T0 - datetime.timedelta(minutes=2), ahora_dt=T0)
        r2 = r.crear("dos", T0 - datetime.timedelta(minutes=1), ahora_dt=T0)
        estados = []

        def avisar(texto, rid):
            with conectar() as c:
                estados.append((texto, {x["id"]: x["estado"] for x in c.execute("SELECT id, estado FROM recordatorios")}))
            if texto == "uno":
                raise KeyboardInterrupt   # la sesión se apaga mientras se muestra el primero
            return "ok"

        r.set_avisar(avisar)
        try:
            with pytest.raises(KeyboardInterrupt):
                r.tick(ahora_dt=T0)
        finally:
            r.set_avisar(None)
        assert estados[0][1][r1] == "disparado"
        assert estados[0][1][r2] == "pendiente"      # el segundo no se perdió
        with conectar() as c:
            assert c.execute("SELECT estado FROM recordatorios WHERE id = ?", (r2,)).fetchone()[0] == "pendiente"


def test_grabar_borra_archivo_de_parada_viejo(monkeypatch):
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import grabador, modo_audio

        class Disco:
            def __call__(self, *a, **k):
                return type("U", (), {"f_frsize": 4096, "f_bavail": (50 * 1024 ** 3) // 4096})()
        grabador.set_disco(Disco())
        monkeypatch.setattr(modo_audio, "tomar", lambda *a, **k: (_ for _ in ()).throw(ValueError("corta aquí")))
        try:
            grabador.stop_path().parent.mkdir(parents=True, exist_ok=True)
            grabador.stop_path().write_text("1\n", encoding="utf-8")
            assert grabador.grabar() == 1
            assert not grabador.stop_path().exists()
        finally:
            grabador.set_disco(None)


def test_historial_con_separador_unicode_no_parte_la_entrada():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        entorno_falso(tmp)
        from flow_lexa import historial
        ruta = Path(tmp) / "h.jsonl"
        e1 = {"fecha": "2026-10-24T10:00:00", "texto": "linea dos\u0085tres fin", "app": "x"}
        e2 = {"fecha": "2026-10-24T11:00:00", "texto": "otra", "app": "x"}
        ruta.write_text(
            json.dumps(e1, ensure_ascii=False) + "\n\n" + json.dumps(e2, ensure_ascii=False) + "\n", encoding="utf-8")
        got = historial.leer(ruta)
        assert [d["texto"] for d in got] == ["otra", e1["texto"]]
        assert historial.borrar(e1, path=ruta)
        assert [d["texto"] for d in historial.leer(ruta)] == ["otra"]


@pytest.fixture
def ny(monkeypatch):
    monkeypatch.setenv("TZ", "America/New_York")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


def test_recordatorios_hora_sin_zona_usa_offset_de_su_fecha(ny):
    from flow_lexa import recordatorios as r
    ahora = datetime.datetime.now().astimezone()   # offset de HOY, congelado en un tz fijo
    h = lambda dt: dt.utcoffset() / datetime.timedelta(hours=1)  # noqa: E731
    # Nueva York 2026: el horario de verano termina el 1 de noviembre a las 2:00.
    assert h(r.parsear_el("2026-10-31 09:00", ahora_dt=ahora)) == -4
    assert h(r.parsear_el("2026-11-02 09:00", ahora_dt=ahora)) == -5
    assert h(r.parsear_el("2026-11-02T09:00", ahora_dt=ahora)) == -5
    assert h(r.crear.__globals__["con_zona"](datetime.datetime(2026, 11, 2, 9), ahora.tzinfo)) == -5
