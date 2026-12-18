"""Mensaje de seguimiento: se arma con lo ya guardado (sin IA), se copia o se abre en el mail; nunca se envía."""
import inspect
from urllib.parse import parse_qs, urlparse

import pytest


@pytest.fixture(autouse=True)
def _aislar_home(tmp_path, monkeypatch):
    """Nunca tocar el HOME real, aunque la suite corra fuera del sandbox."""
    casa = tmp_path / "home"
    casa.mkdir(exist_ok=True)
    monkeypatch.setenv("HOME", str(casa))
    for var, sub in (("XDG_DATA_HOME", ".local/share"), ("XDG_CONFIG_HOME", ".config"),
                     ("XDG_CACHE_HOME", ".cache"), ("XDG_STATE_HOME", ".local/state"),
                     ("XDG_RUNTIME_DIR", "run")):
        ruta = casa / sub
        ruta.mkdir(parents=True, exist_ok=True)
        monkeypatch.setenv(var, str(ruta))

from flow_lexa import textos as tx


@pytest.fixture
def datos(tmp_path, monkeypatch):
    monkeypatch.setenv("FLOW_LEXA_TEST", "1")
    monkeypatch.setenv("FLOW_LEXA_DATA_DIR", str(tmp_path))
    from flow_lexa import llamadas
    return llamadas


def _reunion(ll):
    return ll.guardar(
        "Reunión por la mudanza", "2026-12-17T10:00:00", 172,
        "## Resumen\nReunión para cerrar el **presupuesto** de la mudanza.\n\n## Puntos clave\n- Anticipo del 30 %.\n",
        tareas=[dict(texto="Coordinar la mudanza con Julián", responsable="Yo"),
                dict(texto="Pasar las medidas del depósito", responsable="Otra persona 2"),
                dict(texto="Revisar el contrato", responsable="Carla Méndez"),
                dict(texto="Confirmar la factura", responsable="Otra persona", hecha=True)],
        decisiones=["Próxima reunión el martes", "El anticipo se factura a la sociedad"],
        transcripcion=[dict(t=0, marca="00:00", quien="Yo", texto="Hola")], plantilla="reunion")


def test_mensaje_con_lo_acordado_y_las_tareas_pendientes(datos):
    m = datos.mensaje_seguimiento(_reunion(datos))
    assert m["asunto"] == "Seguimiento: Reunión por la mudanza"
    c = m["cuerpo"]
    assert c.startswith(tx.SEGUIMIENTO_SALUDO) and c.rstrip().endswith(tx.SEGUIMIENTO_FIRMA)
    assert "Reunión para cerrar el presupuesto de la mudanza." in c and "**" not in c and "##" not in c
    assert tx.SEGUIMIENTO_ACORDADO in c and "- Próxima reunión el martes" in c
    assert "- Coordinar la mudanza con Julián (Yo)" in c
    assert "- Revisar el contrato (Carla Méndez)" in c
    assert "- Pasar las medidas del depósito\n" in c            # «Otra persona 2» no dice nada a quien lo lee
    assert "Confirmar la factura" not in c                      # ya hecha
    assert c.index(tx.SEGUIMIENTO_ACORDADO) < c.index(tx.SEGUIMIENTO_TAREAS)


def test_sin_resumen_ni_tareas_no_hay_mensaje_armado(datos):
    lid = datos.guardar("Charla", "2026-12-17T10:00:00", 60, "",
                        transcripcion=[dict(t=0, marca="00:00", quien="Yo", texto="Hola")])
    assert datos.mensaje_seguimiento(lid) is None
    assert datos.mensaje_seguimiento(99999) is None
    # Grabación que no se pudo transcribir: lo guardado como resumen es un aviso, no va al mensaje.
    rota = datos.guardar("Llamada", "2026-12-17T10:00:00", 17, "Falta el modelo para transcribir en tu compu.")
    assert datos.mensaje_seguimiento(rota) is None


def test_no_gasta_ia_ni_manda_nada(datos, monkeypatch):
    from flow_lexa import resumen
    monkeypatch.setattr(resumen, "generar_texto", lambda *a, **k: pytest.fail("llamó a la IA"))
    monkeypatch.setattr(resumen, "_pedir", lambda *a, **k: pytest.fail("llamó a la IA"))
    assert datos.mensaje_seguimiento(_reunion(datos))
    fuente = inspect.getsource(datos.mensaje_seguimiento) + inspect.getsource(datos.enlace_mail)
    for prohibido in ("smtp", "sendmail", "subprocess", "urlopen", "requests"):
        assert prohibido not in fuente


def test_enlace_de_mail_sin_destinatario(datos):
    m = datos.mensaje_seguimiento(_reunion(datos))
    uri = datos.enlace_mail(m["asunto"], m["cuerpo"])
    u = urlparse(uri)
    assert u.scheme == "mailto" and u.path == ""                # nadie en «Para»: lo pone la persona
    q = parse_qs(u.query)
    assert q["subject"] == [m["asunto"]]
    assert q["body"][0].replace("\r\n", "\n") == m["cuerpo"]
    assert "+" not in uri.split("?", 1)[1]                       # espacios como %20: los programas de mail no leen «+»


def test_el_panel_es_el_de_resumir_y_el_boton_esta_en_la_grabacion():
    from flow_lexa import textos_en, ventana
    V = ventana.Ventana
    abrir = inspect.getsource(V._abrir_seguimiento)
    assert "_abrir_resumir(" in abrir and "mensaje_seguimiento" in abrir     # un solo panel, no uno nuevo
    assert "_al_resumir" not in abrir                                         # abrirlo no llama a la IA
    assert "SEGUIMIENTO_BTN" in inspect.getsource(V._llenar_detalle_llamada)
    assert "SEGUIMIENTO_BTN" not in inspect.getsource(V._acciones_nota)   # ahí no entra en una ventana común
    mail = inspect.getsource(V._al_abrir_mail)
    assert "enlace_mail" in mail and "launch_default_for_uri" in mail
    assert "SEGUIMIENTO_ABRIR_MAIL" in inspect.getsource(V._armar_resumir)
    assert "AVISO_LLAMADA_SW" in inspect.getsource(V._ajustes_notas)
    assert "volver_a_preguntar" in inspect.getsource(V._al_volver_a_preguntar)
    for k in ("SEGUIMIENTO_BTN", "SEGUIMIENTO_TIT", "SEGUIMIENTO_PISTA", "SEGUIMIENTO_ABRIR_MAIL",
              "SEGUIMIENTO_CON_IA", "SEGUIMIENTO_ASUNTO", "SEGUIMIENTO_INTRO"):
        assert getattr(tx, k) and textos_en.EN[k]
