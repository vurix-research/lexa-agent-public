"""Ajustes › Conexiones: un bloque por servicio; al pegar la clave se prueba y se guarda sola."""
import os
import tempfile
import time

import json
from tests.test_fase2 import _entorno


def test_textos_sin_probar_y_guardar():
    from flow_lexa import textos as tx
    assert tx.AJUSTES_CAT_CLAVES == "Conexiones"
    for t in (tx.CLAVES_FALTA, tx.ARRANQUE_CLAVES_DET, tx.IA_SUGERENCIA):
        assert "Guardar" not in t and "Probar" not in t and "proveedor" not in t


def _con_ventana(prueba):
    """Corre prueba(win, girar) con una ventana de verdad; sin pantalla, se saltea."""
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gdk, GLib
    Adw.init()
    if Gdk.Display.get_default() is None:
        import pytest   # recién acá: sin pytest, las pruebas sin fixtures corren igual con run.py
        pytest.skip("sin pantalla")
    from flow_lexa.ventana import Ventana
    errores = []

    def girar(listo, seg=5):
        fin = time.monotonic() + seg
        while not listo() and time.monotonic() < fin:
            if not GLib.MainContext.default().iteration(False):
                time.sleep(0.005)
        assert listo(), "no terminó a tiempo"

    with tempfile.TemporaryDirectory(prefix="flow-lexa.", ignore_cleanup_errors=True) as tmp:  # un hilo de la ventana anterior puede escribir tarde
        _entorno(tmp)
        os.environ["FLOW_LEXA_ARRANQUE"] = "0"
        app = Adw.Application(application_id="ar.lexa.flow.conexiones")

        def act(_app):
            import traceback
            try:
                win = Ventana(app)
                win.present()
                win._arr = None
                prueba(win, girar)
            except BaseException:
                errores.append(traceback.format_exc())
            app.quit()

        app.connect("activate", act)
        app.run([])
    assert not errores, errores[0]


def test_conectar_prueba_guarda_y_explica(monkeypatch):
    from flow_lexa import arranque, claves, textos as tx
    guardadas, avisos = [], []
    respuesta = {"r": claves.INVALIDA}
    monkeypatch.setattr(arranque, "probar_clave", lambda *a: respuesta["r"])
    monkeypatch.setattr(claves, "probar_ia", lambda *a, **k: respuesta["r"])
    monkeypatch.setattr(claves, "guardar_groq", lambda v: guardadas.append(("groq", v)) or {})
    monkeypatch.setattr(claves, "guardar_ia", lambda p, k, m, u: guardadas.append((p, k)) or {"mascara": "…1234"})
    monkeypatch.setattr(claves, "leer_ia", lambda *a: {"proveedor": "", "key": "", "modelo": "", "url": ""})

    def prueba(win, girar):
        win.aviso = lambda msg, **k: avisos.append((msg, bool(k.get("check"))))

        def esperar(accion):
            n = len(avisos)
            accion()
            girar(lambda: len(avisos) > n)
            return avisos[-1]

        win._cuerpo_conectar("groq")
        c = win._conectar
        c["btn"].emit("clicked")                               # vacía: lo dice al lado, sin probar nada
        assert avisos == [] and guardadas == []
        # Pegar alcanza: se prueba sola. Una clave que no anda no se guarda y queda para corregirla.
        assert esperar(lambda: c["entry"].set_text("gsk_falsa_0001234")) == (tx.CLAVES_MALA_AYUDA, False)
        assert c["entry"].get_text() == "gsk_falsa_0001234" and c["entry"].get_sensitive()
        respuesta["r"] = claves.SIN_RED
        assert esperar(lambda: c["btn"].emit("clicked")) == (tx.CLAVES_SIN_RED, False)
        assert guardadas == []
        respuesta["r"] = claves.OK
        assert esperar(lambda: c["btn"].emit("clicked")) == (tx.CON_LISTO.format(nombre="Groq"), True)
        assert c["entry"].get_text() == "" and guardadas == [("groq", "gsk_falsa_0001234")]

        # IA: nada viene elegido de fábrica; al pegar una clave reconoce de cuál es.
        win._cuerpo_conectar("ia")
        c = win._conectar
        assert c["st"]["op"] == "" and list(c["opciones"]) == ["gemini", "openai", "anthropic", "openrouter", "compu"]
        c["opciones"]["gemini"].emit("clicked")
        assert c["st"]["op"] == "gemini" and c["opciones"]["gemini"].has_css_class("elegida")
        assert esperar(lambda: c["entry"].set_text("sk-ant-falsa-0001234")) == (tx.CON_LISTO.format(nombre="Claude"), True)
        assert guardadas[-1] == ("anthropic", "sk-ant-falsa-0001234")
        # Cada servicio tiene sus pasos y su página.
        for tipo in ("ia", "groq", "xai", "cal"):
            for op, (nombre, _dato, _intro, pasos, url) in win._opciones_conectar(tipo).items():
                assert nombre and (op == "compu" or pasos and (op == "otro" or url.startswith("https://"))), (tipo, op)
                assert not any("en Lexa" in p for p in pasos)
        for t in ("gemini", "anthropic", "openai", "openrouter", "groq", "xai", "eleven"):
            win._ayuda_clave(t)
        # Voz natural: dos servicios; al pegar una clave reconoce de cuál es y prende esa voz.
        monkeypatch.setattr(claves, "motor_en_uso", lambda *a: "")
        monkeypatch.setattr(claves, "guardar_eleven", lambda v: guardadas.append(("eleven", v)))
        monkeypatch.setattr(claves, "guardar_xai", lambda v: guardadas.append(("xai", v)))
        monkeypatch.setattr(claves, "poner_voz_premium", lambda si, motor=None: guardadas.append(("voz", motor)))
        win._cuerpo_conectar("xai")
        c = win._conectar
        assert c["st"]["op"] == "" and list(c["opciones"]) == ["xai", "eleven", "compu"]
        c["opciones"]["xai"].emit("clicked")
        assert esperar(lambda: c["entry"].set_text("sk_falsa_000000001234")) == (tx.CON_LISTO.format(nombre="ElevenLabs"), True)
        assert guardadas[-2:] == [("eleven", "sk_falsa_000000001234"), ("voz", "eleven")]
        # Una de ElevenLabs pegada en Cerebro: dice de quién es y no la guarda.
        win._cuerpo_conectar("ia")
        c, antes = win._conectar, list(guardadas)
        c["opciones"]["gemini"].emit("clicked")
        c["entry"].set_text("sk_falsa_000000001234")
        girar(lambda: c["estado"]._texto == tx.CON_ES_DE_OTRO.format(nombre="ElevenLabs", bloque=tx.CON_XAI))
        assert guardadas == antes
    _con_ventana(prueba)


def test_paginas_de_ajustes_y_las_de_adentro():
    from flow_lexa import nav

    def prueba(win, girar):
        for pest, _t in nav.PESTANAS["ajustes"]:
            win.mostrar("ajustes", pestana=pest)
            assert win._ajustes_stack.get_visible_child_name() == pest
            padre = {"calendario": "claves", "papelera": "privacidad"}.get(pest, pest)
            assert win._ajustes_lista.get_selected_row().clave == padre
            # Se armó de verdad: construir_cat deja solo un título si la página falla.
            hoja = win._ajustes_stack.get_visible_child()
            assert "Gtk.Box object" not in repr(hoja), pest
        win._ajustes_ir("papelera")
        win._ajustes_ir("privacidad")
        assert win._ajustes_stack.get_visible_child_name() == "privacidad"
        win.mostrar("ajustes", pestana="notas")              # nombre viejo
        assert win._ajustes_stack.get_visible_child_name() == "grabaciones"
        for armar in (win._ajustes_claves, win._ajustes_general, win._ajustes_atajos, win._ajustes_dictado,
                      win._ajustes_notas, win._ajustes_lexa_voz, win._ajustes_privacidad, win._ajustes_sistema,
                      win._ajustes_calendario, win._ajustes_papelera, win._ajustes_aprende):
            assert armar().get_first_child() is not None
    _con_ventana(prueba)


def test_segmento_num_no_pierde_un_valor_propio():
    def prueba(win, girar):
        elegidos = []
        caja = win._segmento_num((60, 300, 0), "90", lambda v: f"{v:g}", elegidos.append)
        botones, b = [], caja.get_first_child()
        while b is not None:
            botones.append(b)
            b = b.get_next_sibling()
        assert [b.get_label() for b in botones] == ["60", "90", "300", "0"]
        assert [b.has_css_class("activo") for b in botones] == [False, True, False, False]
        botones[3].emit("clicked")
        assert elegidos == [0.0] and botones[3].has_css_class("activo") and not botones[1].has_css_class("activo")
    _con_ventana(prueba)


def test_desconectar_borra_solo_lo_suyo():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.", ignore_cleanup_errors=True) as tmp:  # un hilo de la ventana anterior puede escribir tarde
        p = _entorno(tmp)
        from flow_lexa import claves
        from flow_lexa.paths import hyprwhspr_credentials, voz_env_path
        claves.guardar_ia("anthropic", "sk-ant-falsa-0001234")
        claves.guardar_groq("gsk_falsa_0001234")
        cred = hyprwhspr_credentials()
        datos = json.loads(open(cred, encoding="utf-8").read())
        datos["otro"] = "queda"
        open(cred, "w", encoding="utf-8").write(json.dumps(datos))
        claves.quitar_ia()
        assert claves.tiene_ia() is False and claves.tiene_anthropic() is False and claves.tiene_groq() is True
        claves.quitar_groq()
        assert claves.tiene_groq() is False
        assert json.loads(open(cred, encoding="utf-8").read()) == {"otro": "queda"}
        assert "falsa" not in open(voz_env_path(), encoding="utf-8").read()
        assert p


def test_velocidad_idioma_y_animaciones(tmp_path):
    import pytest
    from flow_lexa import ajustes, claves, gasto
    cfg = tmp_path / "config.txt"
    cfg.write_text("# nota\nOTRA=1\nVOZ_VELOCIDAD=1.2\n", encoding="utf-8")
    assert claves.velocidad_voz(cfg) == 1.2
    claves.guardar_velocidad_voz(1.0, cfg)
    claves.guardar_idioma_dictado("es", cfg)
    assert claves.velocidad_voz(cfg) == 1.0 and gasto.leer_idioma(cfg) == "es"
    assert cfg.read_text(encoding="utf-8").startswith("# nota\nOTRA=1\n")
    for mal in (lambda: claves.guardar_velocidad_voz(9, cfg), lambda: claves.guardar_idioma_dictado("fr", cfg)):
        with pytest.raises(ValueError):
            mal()
    with tempfile.TemporaryDirectory(prefix="flow-lexa.", ignore_cleanup_errors=True) as tmp:  # un hilo de la ventana anterior puede escribir tarde
        _entorno(tmp)
        os.environ.pop("FLOW_LEXA_REDUCIR_MOVIMIENTO", None)
        assert ajustes.animaciones() == "todas"
        for nivel in ("suaves", "ninguna", "todas"):
            ajustes.guardar_animaciones(nivel)
            assert ajustes.animaciones() == nivel and ajustes.reducir_movimiento() is (nivel == "ninguna")


def test_recorrido_conectar_y_desconectar(monkeypatch):
    """La ventanita se cierra sola al conectar, el bloque se actualiza y la página no cambia."""
    from flow_lexa import arranque, claves, textos as tx
    monkeypatch.setattr(arranque, "probar_clave", lambda *a: claves.OK)

    def prueba(win, girar):
        win.aviso = lambda *a, **k: None
        win.mostrar("ajustes", pestana="claves")
        girar(lambda: win._botones_conexion["groq"].get_mapped())
        assert win._botones_conexion["groq"].get_label() == tx.CAL_WIZ_CONECTAR
        dlg = win._abrir_conectar("groq")
        cerrado = []
        dlg.connect("closed", lambda *_: cerrado.append(1))
        win._conectar["entry"].set_text("gsk_falsa_0001234")
        girar(lambda: win._botones_conexion["groq"].get_label() == tx.CON_CAMBIAR, 8)
        assert cerrado and claves.tiene_groq()
        assert win._pagina == "ajustes" and win._ajustes_stack.get_visible_child_name() == "claves"
        win._desconectar("groq")
        assert not claves.tiene_groq()
        assert win._botones_conexion["groq"].get_label() == tx.CAL_WIZ_CONECTAR
        assert win._pagina == "ajustes" and win._ajustes_stack.get_visible_child_name() == "claves"
        # Animaciones: «suaves» deja el paso entre páginas; «ninguna» no.
        from flow_lexa import ajustes
        for nivel in ("suaves", "ninguna", "todas"):
            assert win._al_animaciones(nivel) is not False and ajustes.animaciones() == nivel
            assert win.has_css_class("reducir-movimiento") is (nivel != "todas")
        # Un valor que no vale no se guarda, y lo avisa devolviendo False.
        assert win._guardar_dictado_max("-5") is False
        assert win._guardar_papelera_dias("0") is False
    _con_ventana(prueba)


def test_cada_falla_de_clave_dice_lo_suyo(monkeypatch):
    import io
    import urllib.error
    from flow_lexa import claves
    pedidas = []

    def responder(codigo, cuerpo=b""):
        def http(req, timeout):
            pedidas.append(req.full_url)
            raise urllib.error.HTTPError(req.full_url, codigo, "x", {}, io.BytesIO(cuerpo))
        monkeypatch.setattr(claves, "_http", http)

    # OpenRouter muestra /models a cualquiera: con eso una clave inventada «funcionaba».
    responder(401)
    assert claves.probar_ia("openrouter", "sk-or-v1-falsa0001234") == claves.INVALIDA
    assert pedidas[-1] == "https://openrouter.ai/api/v1/key"
    for codigo, cuerpo, espera in ((402, b"", claves.SIN_SALDO), (429, b"", claves.LIMITE), (503, b"", claves.SIN_RED),
                                   (400, b"Please pass a valid API key", claves.INVALIDA), (403, b"no", claves.INVALIDA),
                                   (403, b"Missing scopes: api.model.read", claves.OK)):
        responder(codigo, cuerpo)
        assert claves.probar_ia("openai", "sk-falsa0001234") == espera, codigo


def test_limpia_lo_pegado_y_reconoce_de_quien_es():
    from flow_lexa import claves
    k = "gsk_falsa_0001234"
    for pegado in (k, f"  {k}\n", f'"{k}"', f"Bearer {k}", f"GROQ_API_KEY={k}", f"export GROQ_API_KEY='{k}'", f"Authorization: Bearer {k}", f"gsk_falsa\n_0001234"):
        assert claves.limpiar_pegado(pegado) == k, pegado
    assert claves.limpiar_pegado("AQ.Ab8-x_y=") == "AQ.Ab8-x_y="      # formato nuevo de Google: se respeta entero
    assert claves.servicio_de(k) == "groq" and claves.servicio_de("xai-1") == "xai"
    assert claves.servicio_de("AIzaX") == "gemini" and claves.servicio_de("AQ.x") == ""
    assert claves.parece_recortada("sk-...a1b2") and claves.parece_recortada("sk-•••") and not claves.parece_recortada("AQ.Ab8-x")


def test_errores_de_pegado_se_explican_sin_usar_la_red(monkeypatch):
    from flow_lexa import arranque, claves, textos as tx
    probadas = []
    monkeypatch.setattr(arranque, "probar_clave", lambda *a: probadas.append(a) or claves.INVALIDA)

    def prueba(win, girar):
        win._cuerpo_conectar("groq")
        c = win._conectar
        dice = lambda: c["estado"]._texto if hasattr(c["estado"], "_texto") else c["estado"].get_text()
        for pegado, espera in (("", tx.CON_NADA_COPIADO), (None, tx.CON_NADA_COPIADO), ("gsk_abc...1234567890", tx.CON_RECORTADA),
                               ("hola", tx.CON_NO_PARECE), ("esto es una frase que copié de otro lado", tx.CON_NO_PARECE),
                               ("sk-ant-falsa-0001234567", tx.CON_ES_DE_OTRO.format(nombre="Claude", bloque=tx.CON_IA))):
            c["recibir"](pegado)
            assert dice() == espera, pegado
            assert c["estado"].has_css_class("estado-mal")
        assert probadas == []
        win._cuerpo_conectar("ia")
        c = win._conectar
        c["opciones"]["gemini"].emit("clicked")
        c["recibir"]("gsk_falsa_0001234")
        assert dice() == tx.CON_ES_DE_OTRO.format(nombre="Groq", bloque=tx.CON_GROQ)
    _con_ventana(prueba)


def test_empezar_gratis_lleva_de_una_conexion_a_la_otra(monkeypatch):
    from flow_lexa import arranque, claves, textos as tx
    monkeypatch.setattr(arranque, "probar_clave", lambda *a: claves.OK)
    monkeypatch.setattr(claves, "probar_ia", lambda *a, **k: claves.OK)

    def prueba(win, girar):
        avisos = []
        win.aviso = lambda m, **k: avisos.append(m)
        win.mostrar("ajustes", pestana="claves")
        assert win._faltan_conexiones() == ["ia", "groq"]
        win._btn_empezar.emit("clicked")
        ia = win._conectar
        assert ia["st"]["op"] == "gemini"                      # lo gratis, porque se tocó «Empezar gratis»
        ia["recibir"]("AQ.formato-nuevo-de-google-0001234")
        girar(lambda: win._conectar is not ia, 8)               # pasó sola a Oído
        assert win._conectar["st"]["op"] == "groq"                # lo gratis también acá
        win._conectar["recibir"]("GROQ_API_KEY=gsk_falsa_0001234")
        girar(lambda: tx.CON_TODO_LISTO in avisos, 8)
        assert claves.tiene_ia() and claves.leer_groq() == "gsk_falsa_0001234" and win._faltan_conexiones() == []
        # Se quedó sin saldo: el bloque lo dice y ofrece arreglarlo; al cambiar de clave se olvida.
        win._claves_mal = {"groq": "clave"}
        monkeypatch.setattr(claves, "estado_cuenta_ia", lambda: {"motivo": "saldo"})
        win._refrescar_conexiones()
        assert win._botones_conexion["ia"].get_label() == win._botones_conexion["groq"].get_label() == tx.ARREGLAR
        win._olvidar_problema("groq")
        win._refrescar_conexiones()
        assert win._botones_conexion["groq"].get_label() == tx.CON_CAMBIAR
    _con_ventana(prueba)


def test_la_guia_usa_los_mismos_pasos(monkeypatch):
    from flow_lexa import arranque, claves
    monkeypatch.setattr(claves, "probar_ia", lambda *a, **k: claves.OK)

    def prueba(win, girar):
        from gi.repository import Gtk
        win._armar_arranque()
        win._arranque_rev.set_reveal_child(True)
        for paso in range(len(arranque.PASOS) + 1):
            win._arranque_paso = paso
            win._pintar_arranque()
        win._arranque_paso = arranque.PASOS.index("claves")
        win._pintar_arranque()

        def campos(w):
            n, h = int(isinstance(w, Gtk.Entry)), w.get_first_child()
            while h is not None:
                n, h = n + campos(h), h.get_next_sibling()
            return n
        assert campos(win._arranque_cuerpo) == 0                # nada de formularios: se abre la ventanita
        antes = win._arranque_cuerpo.get_last_child()
        win._abrir_conectar("ia")
        win._conectar["opciones"]["gemini"].emit("clicked")
        win._conectar["recibir"]("AIzaFalsa000123456")
        girar(lambda: win._arranque_cuerpo.get_last_child() is not antes, 8)
        assert claves.tiene_ia()
    _con_ventana(prueba)


def test_estado_de_la_cuenta_lo_deja_la_voz_y_lo_lee_la_app(tmp_path, monkeypatch):
    import time as reloj
    from flow_lexa import claves
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    monkeypatch.setattr(claves, "leer_ia", lambda *a: {"proveedor": "anthropic", "key": "x", "modelo": "", "url": ""})
    f = tmp_path / "voz" / "ia-cuenta.json"
    f.parent.mkdir()
    assert claves.estado_cuenta_ia() == {}
    f.write_text(json.dumps({"proveedor": "anthropic", "motivo": "saldo", "ts": 1}))
    assert claves.estado_cuenta_ia()["motivo"] == "saldo"
    f.write_text(json.dumps({"proveedor": "gemini", "motivo": "saldo", "ts": 1}))
    assert claves.estado_cuenta_ia() == {}                      # era de otra IA
    f.write_text(json.dumps({"proveedor": "anthropic", "motivo": "limite", "ts": reloj.time() - 4000}))
    assert claves.estado_cuenta_ia() == {}                      # un límite de hace rato ya pasó
    claves.olvidar_estado_cuenta()
    assert not f.exists()


def test_tema_parejo_borde_suave_y_fondo_opaco():
    from flow_lexa import css, dibujo
    for modo in ("claro", "oscuro"):       # «Fondo transparente» apagado: no se ve nada detrás
        assert css._VIDRIO[modo]["ventana"].endswith(", 1)")

    def prueba(win, girar):
        from flow_lexa.ventana import Desplazable
        win.aviso = lambda *a, **k: None
        for tema, claro in (("oscuro", False), ("claro", True), ("oscuro", False)):
            win._aplicar_tema(tema)
            assert win.has_css_class("cambiando-tema")
            assert (sum(dibujo._tinta()) < 1) is claro          # el ✓ y el anillo siguen al tema
        girar(lambda: not win.has_css_class("cambiando-tema"))
        win.mostrar("ajustes", pestana="atajos")
        sw = win._ajustes_stack.get_visible_child()
        assert isinstance(sw, Desplazable)
        girar(lambda: sw.get_vadjustment().get_upper() > sw.get_height() > 0)
        sw.get_vadjustment().set_value(50)
        hasta = time.monotonic() + 0.3
        girar(lambda: time.monotonic() > hasta)                 # se dibuja desplazado sin errores
    _con_ventana(prueba)


def test_como_funciona_esta_detras_de_un_signo_de_pregunta():
    """Conexiones no muestra la explicación de entrada: hay un «?» junto al título y recién ahí sale."""
    from flow_lexa import textos as tx
    assert not any("Grok" in d for _t, d in tx.CON_COMO_PARTES)

    def prueba(win, _girar):
        from gi.repository import Gtk
        pagina = win._ajustes_claves()
        afuera, adentro, signos = [], [], []

        def andar(w, en_pop):
            en_pop = en_pop or isinstance(w, Gtk.Popover)
            if isinstance(w, Gtk.Label):
                (adentro if en_pop else afuera).append(w.get_text())
            if isinstance(w, Gtk.MenuButton) and w.get_tooltip_text() == tx.CON_COMO_TIT:
                signos.append(w)
                andar(w.get_popover(), True)
            h = w.get_first_child()
            while h is not None:
                andar(h, en_pop)
                h = h.get_next_sibling()

        andar(pagina, False)
        assert len(signos) == 1, (len(signos), adentro[:6])
        for titulo, _texto in tx.CON_COMO_PARTES:
            assert titulo in adentro and titulo not in afuera, (titulo, adentro)
        assert tx.CON_COMO_TIT not in afuera

    _con_ventana(prueba)
