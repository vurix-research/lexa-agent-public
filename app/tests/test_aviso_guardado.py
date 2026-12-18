"""«Guardado»: confirmación breve de los ajustes que se guardan solos, sin duplicar otros avisos."""
import inspect

from flow_lexa import css, textos as tx


class _Falsa:
    def __init__(self):
        self.avisos = []
        self._aviso_widgets = {}

    def _empujar_aviso(self, texto, **_k):
        self.avisos.append(texto)
        self._aviso_widgets[len(self.avisos)] = object()
        return len(self.avisos)


def test_guardado_sale_una_vez_y_no_pisa_otro_aviso(monkeypatch):
    from flow_lexa import ventana
    cola = []
    monkeypatch.setattr(ventana.GLib, "timeout_add", lambda _ms, fn, *a: cola.append(fn) or 1)
    v = _Falsa()
    guardado = ventana.Ventana._avisar_guardado

    guardado(v)
    cola.pop()()
    assert v.avisos == [tx.GUARDADO]

    # Todavía se ve el anterior: no se apila.
    guardado(v)
    cola.pop()()
    assert v.avisos == [tx.GUARDADO]

    # El cambio ya mostró su propio aviso (un error, «Tema: Oscuro»…): «Guardado» no se suma.
    v._aviso_widgets.clear()
    guardado(v)
    v._aviso_ult_ms = int(ventana.GLib.get_monotonic_time() / 1000)
    cola.pop()()
    assert v.avisos == [tx.GUARDADO]

    # Cambio silencioso más tarde: vuelve a salir.
    v._aviso_ult_ms = 0
    guardado(v)
    cola.pop()()
    assert v.avisos == [tx.GUARDADO, tx.GUARDADO]


def test_los_interruptores_avisan_y_la_transcripcion_es_compacta():
    from flow_lexa import ventana
    assert "_avisar_guardado" in inspect.getsource(ventana.Ventana._fila_sw)
    assert "self._aviso_ult_ms" in inspect.getsource(ventana.Ventana._empujar_aviso)
    fila = inspect.getsource(ventana.Ventana._fila_intervencion)
    assert "copiar-habla" in fila and "marca-habla" in fila
    assert 'add_css_class("chip")' not in fila      # la hora ya no es un botón que no hacía nada
    assert "boton-vidrio" not in fila                # ni hay un renglón propio para «Copiar»
    assert "panel-grab" in inspect.getsource(ventana.Ventana._pag_grabaciones)
    for raiz in (v.get("raiz") or css._VIDRIO[m]["raiz"] for m, v in css._FINO.items()):
        assert f"{raiz} box.panel-grab" in css.CSS
        assert f"{raiz} button.copiar-habla" in css.CSS
