"""El Oído de cada persona (Groq, OpenAI, ElevenLabs o la compu), sin claves reales, sin red y sin bajar nada."""
import datetime
import json
import tempfile

import pytest

from tests.test_conexiones import _con_ventana, _entorno

K_OPENAI, K_ELEVEN, K_GROQ = "sk-falsa000000001234", "sk_falsa_000000001234", "gsk_falsa_0001234"


def _cred():
    from flow_lexa.paths import hyprwhspr_credentials
    return json.loads(open(hyprwhspr_credentials(), encoding="utf-8").read())


@pytest.fixture
def casa():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        yield tmp


def test_elegir_cambiar_y_quitar(casa, monkeypatch):
    from flow_lexa import claves, estado_sistema, oido
    from flow_lexa.paths import voz_config
    assert oido.elegido() == "groq" and oido.conectado() == ""
    oido.usar("groq", K_GROQ)
    assert oido.conectado() == "groq"
    oido.usar("openai", K_OPENAI)
    assert oido.conectado() == "openai" and _cred()["groq"] == K_GROQ and _cred()["openai"] == K_OPENAI
    assert "VOZ_OIDO=openai" in open(voz_config(), encoding="utf-8").read()
    oido.quitar()                                    # vuelve a Groq, que seguía conectado
    assert oido.conectado() == "groq" and "openai" not in _cred()
    monkeypatch.setattr(oido, "local_estado", lambda: "sin_modelo")
    oido.usar("compu")
    assert oido.conectado() == "" and estado_sistema.chequear_groq()["estado"] == estado_sistema.MAL
    monkeypatch.setattr(oido, "local_estado", lambda: "ok")
    assert oido.conectado() == "compu" and estado_sistema.chequear_groq()["estado"] == estado_sistema.OK
    with pytest.raises(ValueError):
        oido.usar("otro")
    claves._poner_config("VOZ_OIDO", "cualquiera")
    assert oido.elegido() == "groq"


def test_no_prueba_groq_si_el_oido_es_otro(casa, monkeypatch):
    from flow_lexa import claves, oido
    probadas = []
    monkeypatch.setattr(claves, "probar_groq", lambda k: probadas.append("groq") or claves.INVALIDA)
    monkeypatch.setattr(claves, "probar_ia", lambda p, k, *a: probadas.append((p, k)) or claves.OK)
    oido.usar("groq", K_GROQ)
    oido.usar("openai", K_OPENAI)
    assert claves.probar_guardada("groq") == claves.OK
    oido.usar("eleven", K_ELEVEN)
    assert claves.probar_guardada("groq") == ""
    assert probadas == [("openai", K_OPENAI)]


def test_probar_eleven_distingue_la_clave_mala(monkeypatch):
    import io
    import urllib.error
    from flow_lexa import claves, oido
    for codigo, espera in ((422, claves.OK), (401, claves.INVALIDA), (503, claves.SIN_RED)):
        def http(req, timeout, codigo=codigo):
            assert req.full_url.endswith("/v1/speech-to-text") and b"scribe_v2" in req.data
            raise urllib.error.HTTPError(req.full_url, codigo, "x", {}, io.BytesIO(b"{}"))
        monkeypatch.setattr(claves, "_http", http)
        assert oido.probar("eleven", K_ELEVEN) == espera, codigo


def test_gasto_suma_el_oido_y_no_cuenta_como_groq_lo_de_otros():
    from flow_lexa import gasto
    dia = datetime.date.today().isoformat()
    filas = [{"ts": f"{dia}T00:00:01", "servicio": "compu", "segundos": 5},
             {"ts": f"{dia}T10:00:00", "servicio": "oido_openai", "segundos": 3600},
             {"ts": f"{dia}T10:00:00", "servicio": "oido_eleven", "segundos": 1800}]
    assert gasto.oido_por_dia("oido_openai", filas) == {dia: pytest.approx(0.27)}
    assert gasto.oido_por_dia("oido_eleven", filas) == {dia: pytest.approx(0.11)}
    dictado = {"fecha": f"{dia}T12:00:00", "duracion": 60, "palabras": 100}
    original = gasto._leer_estadisticas_groq
    gasto._leer_estadisticas_groq = lambda path=None: [dictado]
    try:
        assert gasto.groq_por_dia(servicios=filas) == {}
        assert gasto.groq_por_dia(servicios=[])[dia] > 0
    finally:
        gasto._leer_estadisticas_groq = original


def test_calendario_de_otra_pagina(casa, monkeypatch):
    from flow_lexa import agenda, ajustes
    link = "https://nube.ejemplo.org/cal/x.ics"
    monkeypatch.setattr(agenda, "probar_url", lambda u: (agenda.url_permitida(u), "", 0))
    assert not agenda.url_permitida(link)
    assert agenda.probar_otro(link)[0] and agenda.url_permitida(link)
    antes = ajustes.leer("ics_hosts")
    monkeypatch.setattr(agenda, "probar_url", lambda u: (False, "no", 0))
    assert not agenda.probar_otro("https://no.es.un.calendario/x")[0] and ajustes.leer("ics_hosts") == antes
    assert not agenda.probar_otro("http://sin-candado.org/x.ics")[0] and ajustes.leer("ics_hosts") == antes


def test_palabras_aprendidas(tmp_path, monkeypatch):
    from flow_lexa import palabras
    ruta = tmp_path / "vocabulario.txt"
    monkeypatch.setenv("VOZ_VOCABULARIO", str(ruta))
    assert palabras.leer() == []
    ruta.write_text("Mía\n\n# Aprendidas solas (voz-palabras)\nLexa Agent\nMía\n", encoding="utf-8")
    assert palabras.leer() == ["Lexa Agent", "Mía"]
    palabras.borrar("Mía")
    assert palabras.leer() == ["Lexa Agent"] and ruta.read_text(encoding="utf-8").startswith("Mía\n")


def test_ventanita_de_oido(monkeypatch):
    from flow_lexa import arreglar, claves, oido, textos as tx
    monkeypatch.setattr(oido, "probar", lambda *a: claves.OK)
    estado = {"local": "sin_modelo"}
    monkeypatch.setattr(oido, "local_estado", lambda: estado["local"])

    def bajar(arreglo_id):
        assert arreglo_id == "modelo_local"
        estado["local"] = "ok"
        return True, ""
    monkeypatch.setattr(arreglar, "ejecutar", bajar)

    def botones(w, out=None):
        from gi.repository import Gtk
        out = [] if out is None else out
        if isinstance(w, Gtk.Button) and w.get_label():
            out.append(w)
        h = w.get_first_child()
        while h is not None:
            botones(h, out)
            h = h.get_next_sibling()
        return out

    def tocar(caja, texto):
        next(b for b in botones(caja) if b.get_label() == texto).emit("clicked")

    def prueba(win, girar):
        avisos = []
        win.aviso = lambda m, **k: avisos.append(m)
        # Con clave de OpenAI en el Cerebro, el Oído ofrece usar esa misma.
        claves.guardar_ia("openai", K_OPENAI)
        caja = win._cuerpo_conectar("groq")
        c = win._conectar
        assert list(c["opciones"]) == ["groq", "openai", "eleven", "compu"] and c["st"]["op"] == ""
        c["opciones"]["openai"].emit("clicked")
        tocar(caja, tx.CON_USAR_ESA)
        girar(lambda: oido.conectado() == "openai" and avisos)
        assert win._conexion("groq") == "OpenAI" and _cred()["openai"] == K_OPENAI
        # «Poner otra» deja pegar una distinta.
        claves._poner_config("VOZ_OIDO", "")
        caja = win._cuerpo_conectar("groq")
        win._conectar["opciones"]["openai"].emit("clicked")
        tocar(caja, tx.CON_OTRA_CLAVE)
        assert win._conectar["entry"].get_parent() is not None
        # Tu compu: sin clave; baja lo que falta y queda elegida.
        caja = win._cuerpo_conectar("groq")
        win._conectar["opciones"]["compu"].emit("clicked")
        tocar(caja, tx.COMPU_BAJAR_OIDO)
        girar(lambda: oido.conectado() == "compu")
        assert win._conexion("groq") == tx.CON_COMPU
        # Y se ve en Privacidad: el audio no sale.
        assert win._ajustes_privacidad() is not None
        win._cuerpo_conectar("groq")
        assert win._conectar["st"]["op"] == "compu"
        win._desconectar("groq")
        assert oido.elegido() == "groq"
    _con_ventana(prueba)


def test_ia_en_la_compu(monkeypatch):
    from flow_lexa import claves, oido, textos as tx
    modelos = {"m": None}
    monkeypatch.setattr(oido, "modelos_ollama", lambda: modelos["m"])

    def prueba(win, girar):
        win.aviso = lambda *a, **k: None
        from gi.repository import Gtk

        def hijos(w):
            yield w
            h = w.get_first_child()
            while h is not None:
                yield from hijos(h)
                h = h.get_next_sibling()

        def boton(caja, texto):
            return next((b for b in hijos(caja) if isinstance(b, Gtk.Button) and b.get_label() == texto), None)
        caja = win._cuerpo_conectar("ia")
        win._conectar["opciones"]["compu"].emit("clicked")
        girar(lambda: boton(caja, tx.OLLAMA_BUSCAR) is not None)
        modelos["m"] = ["llama3.2", "qwen3"]
        boton(caja, tx.OLLAMA_BUSCAR).emit("clicked")
        girar(lambda: boton(caja, tx.COMPU_USAR) is not None)
        next(w for w in hijos(caja) if isinstance(w, Gtk.DropDown)).set_selected(1)
        boton(caja, tx.COMPU_USAR).emit("clicked")
        ia = claves.leer_ia()
        assert (ia["proveedor"], ia["modelo"], ia["key"]) == ("ollama", "qwen3", "") and win._conexion("ia") == tx.CON_COMPU
    _con_ventana(prueba)


def test_lo_que_aprende(tmp_path, monkeypatch):
    from flow_lexa import lexa, memoria, palabras
    monkeypatch.setattr(memoria, "leer", lambda: [{"texto": "Le gusta River", "fecha": "2026-11-01"}])
    monkeypatch.setattr(palabras, "leer", lambda: ["Lexa Agent"])
    vivos = [{"id": "1", "tipo": "correccion", "mala": "ollo", "buena": "oyó", "motivo": "x"}]
    monkeypatch.setattr(lexa, "repaso_cambios", lambda n=5: list(vivos))
    monkeypatch.setattr(lexa, "repaso_deshacer", lambda cid: vivos.clear() or True)

    def prueba(win, girar):
        avisos = []
        win.aviso = lambda m, **k: avisos.append(m)
        win.mostrar("ajustes", pestana="aprende")

        def filas(caja):
            n, h = 0, caja.get_first_child()
            while h is not None:
                n, h = n + 1, h.get_next_sibling()
            return n
        assert filas(win._caja_memoria) == 3 and filas(win._caja_palabras) == 3      # título, línea y lo aprendido
        girar(lambda: filas(win._caja_corrigio) == 3)
        win._deshacer_corregido("1")
        girar(lambda: avisos and filas(win._caja_corrigio) == 2)
    _con_ventana(prueba)
