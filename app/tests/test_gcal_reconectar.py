"""Permiso de Google vencido: la Agenda ofrece «Reconectar Google» con un clic, sin terminal."""
import os
import tempfile
import time

from tests.test_botones import _botones
from tests.test_fase2 import _entorno


def test_textos_sin_comandos_de_terminal():
    from flow_lexa import textos as tx, textos_en
    fuente = open(textos_en.__file__, encoding="utf-8").read()
    for t in (tx.GCAL_REVOCADO, tx.GCAL_NO_CUENTA, tx.CAL_ESTADO_VENCIDO, fuente):
        assert "flow-lexa cal login" not in t


def test_agenda_vencida_muestra_reconectar(monkeypatch):
    import gi
    import pytest
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gdk, GLib
    Adw.init()
    if Gdk.Display.get_default() is None:
        pytest.skip("sin pantalla")
    from flow_lexa import gcal, textos as tx
    from flow_lexa.ventana import Ventana

    est = {"revocado": True, "logueado": True, "cuenta": "ana@example.com",
           "ultima_sync": "", "offline": False, "client": True}
    logins, res, errores = [], {}, []

    def login(timeout=0):
        logins.append(timeout)
        est["revocado"] = False
        return dict(est)

    monkeypatch.setattr(gcal, "estado", lambda: dict(est))
    monkeypatch.setattr(gcal, "logueado", lambda: True)
    monkeypatch.setattr(gcal, "login", login)
    monkeypatch.setattr(gcal, "sincronizar", lambda *a, **k: [])
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        os.environ["FLOW_LEXA_ARRANQUE"] = "0"
        app = Adw.Application(application_id="ar.lexa.flow.reconectar")

        def etiquetas(win):
            return {b.get_label(): b for b in _botones(win) if b.get_label()}

        def act(_app):
            try:
                win = Ventana(app)
                win.present()
                win.mostrar("agenda")
                antes = etiquetas(win)
                res["antes"] = set(antes)
                antes[tx.GCAL_RECONECTAR].emit("clicked")
                fin = time.monotonic() + 5
                ctx = GLib.MainContext.default()
                while time.monotonic() < fin and tx.GCAL_RECONECTAR in etiquetas(win):
                    ctx.iteration(False)
                res["despues"] = set(etiquetas(win))
            except Exception as e:
                errores.append(repr(e))
            app.quit()

        app.connect("activate", act)
        app.run([])
    assert not errores, errores
    assert tx.GCAL_RECONECTAR in res["antes"] and tx.CAL_SYNC not in res["antes"]
    assert logins == [600]
    assert tx.CAL_SYNC in res["despues"] and tx.GCAL_RECONECTAR not in res["despues"]


def test_crear_eventos_tiene_link_en_cada_paso(monkeypatch):
    import webbrowser

    import gi
    import pytest
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gdk, Gtk
    Adw.init()
    if Gdk.Display.get_default() is None:
        pytest.skip("sin pantalla")
    from flow_lexa import textos as tx
    from flow_lexa.ventana import Ventana

    abiertas, res, errores = [], {}, []
    monkeypatch.setattr(webbrowser, "open", lambda u, **k: abiertas.append(u) or True)
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        os.environ["FLOW_LEXA_ARRANQUE"] = "0"
        app = Adw.Application(application_id="ar.lexa.flow.ayuda")

        def act(_app):
            try:
                win = Ventana(app)
                win.present()
                vacio = [b.get_label() for b in _botones(win._asistente_calendario())]
                res["vacio"] = vacio
                pag = win._dialogo_gcal_client()
                res["sin_datos"] = pag.get_response_enabled("conectar")
                pag = pag.get_extra_child()
                for b in _botones(pag):
                    if b.get_label() == tx.CAL_ABRIR:
                        b.emit("clicked")
            except Exception as e:
                errores.append(repr(e))
            app.quit()

        app.connect("activate", act)
        app.run([])
    assert not errores, errores
    assert abiertas == [tx.CAL_URL_PROYECTO, tx.CAL_URL_API, tx.CAL_URL_APP,
                        tx.CAL_URL_PUBLICAR, tx.CAL_URL_CLIENTE]
    assert res["vacio"] == [tx.CAL_WIZ_CONECTAR, tx.CAL_VACIO_EDITAR]     # Agenda sin conectar: sin formularios
    assert res["sin_datos"] is False                                      # no deja conectar a medias
