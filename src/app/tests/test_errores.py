"""Una página que falla no vacía la ventana, descartar Ajustes no tira la app y los errores quedan anotados."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from flow_lexa import errores, textos as tx
from tests.test_inicio_acciones import _botones, _con_ventana


def test_pagina_que_falla_ofrece_reintentar():
    def probar(win, res):
        win._probar_fallas = True
        buena = win._pag_inicio

        def rota():
            raise RuntimeError("a propósito")
        win._pag_inicio = rota
        win._recargar()
        pag = win._stack.get_visible_child()
        res["hay_pagina"] = pag is not None
        res["botones"] = len(_botones(pag, tx.PAGINA_REINTENTAR))
        res["anotado"] = "a propósito" in errores.ruta().read_text(encoding="utf-8")
        win._pag_inicio = buena
        _botones(pag, tx.PAGINA_REINTENTAR)[0].emit("clicked")
        res["volvio"] = not _botones(win._stack.get_visible_child(), tx.PAGINA_REINTENTAR)
    res = _con_ventana(probar, "pagina_falla")
    if res is None:
        return
    assert res.get("error") is None, res["error"]
    assert res["hay_pagina"] and res["botones"] == 1 and res["anotado"] and res["volvio"], res


def test_ajustes_se_descarta_sin_nada_elegido():
    """Liberar la lista de Ajustes con una fila elegida tiraba la app (SIGSEGV en row-selected)."""
    def probar(win, res):
        win.mostrar("ajustes")
        lista = win._ajustes_lista
        res["antes"] = lista.get_selected_row() is not None
        win._recargar()
        res["despues"] = lista.get_selected_row()
        res["otra"] = win._ajustes_lista is not lista and win._ajustes_lista.get_selected_row() is not None
    res = _con_ventana(probar, "ajustes_suelta")
    if res is None:
        return
    assert res.get("error") is None, res["error"]
    assert res["antes"] and res["despues"] is None and res["otra"], res


def test_errores_tiene_tope():
    with tempfile.TemporaryDirectory() as tmp:
        antes = os.environ.get("XDG_CACHE_HOME")
        os.environ["XDG_CACHE_HOME"] = tmp
        try:
            errores.ruta().parent.mkdir(parents=True)
            errores.ruta().write_text("x" * (errores.TOPE_BYTES + 10), encoding="utf-8")
            try:
                raise ValueError("el nuevo")
            except ValueError:
                errores.anotar("prueba")
            texto = errores.ruta().read_text(encoding="utf-8")
        finally:
            os.environ.pop("XDG_CACHE_HOME")
            if antes is not None:
                os.environ["XDG_CACHE_HOME"] = antes
    assert len(texto) < errores.TOPE_BYTES and "el nuevo" in texto and "prueba" in texto


def test_en_ingles_no_queda_nada_en_espanol():
    """Lo definido debajo de _aplicar() quedaba en español para quien usa Lexa en inglés."""
    codigo = ("from flow_lexa import textos as t, textos_en as e\n"
              "print([k for k, v in e.EN.items() if isinstance(v, (str, tuple)) and hasattr(t, k) and getattr(t, k) != v])")
    r = subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True, timeout=60,
                       cwd=Path(__file__).resolve().parent.parent, env={**os.environ, "FLOW_LEXA_IDIOMA": "en"})
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "[]", r.stdout
