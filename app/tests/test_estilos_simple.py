"""Estilos del dictado sin código a la vista, y que lo agregado de verdad se aplique."""
import re
import tempfile

from tests.test_conexiones import _con_ventana
from tests.test_fase2 import _entorno


def test_lo_agregado_gana_y_lo_general_va_ultimo():
    from flow_lexa import store
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        store.agregar_estilo("Notion", "mail")
        store.agregar_estilo("Figma", "chat")
        patrones = [r["patron"] for r in store.listar_estilos()]
        assert patrones[:2] == ["Figma", "Notion"] and patrones[-1] == "*"


def test_cada_regla_de_fabrica_tiene_nombre_en_los_dos_idiomas():
    from flow_lexa import store, textos, textos_en
    for t in (textos.ESTILO_APPS, textos_en.EN["ESTILO_APPS"]):
        assert set(t) == {p for p, _e in store.ESTILOS_DEFAULT}
    for t in (textos.ESTILO_NOMBRE, textos_en.EN["ESTILO_NOMBRE"]):
        assert set(t) == set(store.ESTILOS_VALIDOS)
    assert set(textos_en.EN["PRIO_NOMBRE"]) == set(textos.PRIO_NOMBRE)


def test_pantalla_de_estilos_sin_codigo():
    def prueba(win, girar):
        from flow_lexa import store, textos as tx
        from flow_lexa.ventana import Gtk, TextoWrap
        win.aviso = lambda *a, **k: None
        pagina = win._pag_estilos()
        combo = win._combo_estilo("chat")
        win._agregar_est("web.notion (mío)", combo)
        primera = store.listar_estilos()[0]
        assert re.search(primera["patron"], "abierto web.notion (mío) - Firefox") and primera["estilo"] == "chat"
        assert win._nombre_regla(primera["patron"]) == ("web.notion (mío)", tx.ESTILO_TUYA)
        textos, combos = [], []

        def rec(w):
            if isinstance(w, Gtk.Label):
                textos.append(w.get_text())
            elif isinstance(w, TextoWrap):
                textos.append(w._texto or "")
            if isinstance(w, Gtk.DropDown):
                combos.append(w)
                return
            h = w.get_first_child()
            while h is not None:
                rec(h)
                h = h.get_next_sibling()
        rec(pagina)
        assert "WhatsApp" in textos
        assert not [t for t in textos if "class:" in t or "title:" in t or "|" in t]
        combos[0].set_selected(store.ESTILOS_VALIDOS.index("mail"))      # se guarda al elegir
        assert "mail" in [r["estilo"] for r in store.listar_estilos() if r["patron"].startswith("title:nvim")]
        assert win._check_tarea(False, "x").get_tooltip_text() == tx.TAREA_MARCAR
    _con_ventana(prueba)
