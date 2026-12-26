"""Barra de Lexa: lógica sin GTK (oído, respuesta de una orden, charla escrita), textos y página Lexa."""
import os
import re
import stat
import subprocess
import tempfile
from pathlib import Path

from flow_lexa import barra_lexa as bl
from flow_lexa import lexa
from flow_lexa import textos as tx
from flow_lexa import textos_en

ROOT = Path(__file__).resolve().parent.parent

CLAVES = [
    "BARRA_OIDO", "BARRA_OIDO_TIP", "BARRA_HABLAR_TIP", "BARRA_CAMPO_PH", "BARRA_CAMPO_TIP",
    "BARRA_CHARLAR_TIP", "BARRA_PENSANDO", "BARRA_HECHO", "BARRA_NO_ENTENDI", "BARRA_NO_CHARLA",
    "BARRA_TOPE", "BARRA_SIN_VOZ", "BARRA_SIN_ISLA", "BARRA_NO_LANZO", "BARRA_COPIAR_TIP",
]


def _script(tmp, nombre, cuerpo):
    p = Path(tmp) / nombre
    p.write_text("#!/bin/sh\n" + cuerpo + "\n", encoding="utf-8")
    p.chmod(p.stat().st_mode | stat.S_IXUSR)
    return p


def test_args_oido_segun_burbuja_y_oido():
    assert bl.args_oido(True, False, False) == []
    assert bl.args_oido(True, True, False) == ["--alternar"]
    assert bl.args_oido(True, True, True) is None
    assert bl.args_oido(False, True, True) == ["--alternar"]
    assert bl.args_oido(False, True, False) is None
    assert bl.args_oido(False, False, False) is None


def test_poner_oido_lanza_voz_isla_inyectado():
    with tempfile.TemporaryDirectory() as tmp:
        isla = Path(tmp) / "voz-isla"
        lanzados = []
        buscar = lambda nombre, env: isla if nombre == "voz-isla" else None
        ok, aviso, _ = bl.poner_oido(True, False, False, buscar=buscar, lanzar=lanzados.append)
        assert ok and lanzados == [[str(isla)]]
        lanzados.clear()
        bl.poner_oido(True, True, False, buscar=buscar, lanzar=lanzados.append)
        assert lanzados == [[str(isla), "--alternar"]]
        lanzados.clear()
        bl.poner_oido(False, True, True, buscar=buscar, lanzar=lanzados.append)
        assert lanzados == [[str(isla), "--alternar"]]
        lanzados.clear()
        bl.poner_oido(False, True, False, buscar=buscar, lanzar=lanzados.append)
        assert lanzados == []


def test_poner_oido_sin_ejecutable_avisa_y_no_lanza():
    lanzados = []
    ok, aviso, _ = bl.poner_oido(True, False, False, buscar=lambda *_: None, lanzar=lanzados.append)
    assert not ok and aviso == tx.BARRA_SIN_ISLA and lanzados == []
    # en tests el buscador real nunca devuelve el binario de verdad
    ok, aviso, _ = bl.poner_oido(True, False, False, lanzar=lanzados.append)
    assert not ok and lanzados == []


def test_oido_vivo_lee_escucha_pid():
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "voz").mkdir()
        assert bl.oido_vivo(tmp) is False
        pid = Path(tmp) / "voz" / "escucha.pid"
        pid.write_text(str(os.getpid()), encoding="utf-8")
        assert bl.oido_vivo(tmp) is True
        pid.write_text("basura", encoding="utf-8")
        assert bl.oido_vivo(tmp) is False


def _log(path, lineas):
    Path(path).write_text("\n".join(lineas) + "\n", encoding="utf-8")


def test_buscar_respuesta_en_log_falso():
    with tempfile.TemporaryDirectory() as tmp:
        log = Path(tmp) / "voz.log"
        _log(log, ["2026-10-24 09:00:00 | poné spotify | OK: spotify"])
        leer = lambda n=10: lexa.leer_ordenes(path=log, n=n)
        previas = {bl._clave(o) for o in leer()}
        assert bl.buscar_respuesta("abrí youtube", previas, leer) is None
        _log(log, [
            "2026-10-24 09:00:00 | poné spotify | OK: spotify",
            "2026-10-24 09:05:00 | Abrí YouTube | OK-IA: abrir youtube",
            "2026-10-24 09:05:01 | otra cosa | NOMATCH",
        ])
        o = bl.buscar_respuesta("abri youtube", previas, leer)  # sin acentos / minúsculas
        assert o and o["frase"] == "Abrí YouTube"
        assert "YouTube" in bl.texto_de_orden(o)
        # sin coincidencia de frase: la primera nueva
        o2 = bl.buscar_respuesta("zzz", previas, leer)
        assert o2 and o2["frase"] == "otra cosa"


def test_ejecutar_orden_sin_voz_da_error():
    ok, texto = bl.ejecutar_orden("hola", voz=None)
    assert not ok and texto == tx.BARRA_SIN_VOZ  # en tests voz_cmd() es None


def test_ejecutar_orden_con_voz_falsa_y_log():
    with tempfile.TemporaryDirectory() as tmp:
        log = Path(tmp) / "voz.log"
        _log(log, [])
        voz = _script(tmp, "voz", f'echo "2026-10-24 10:00:00 | $2 | OK: spotify" >> "{log}"')
        leer = lambda n=10: lexa.leer_ordenes(path=log, n=n)
        ok, texto = bl.ejecutar_orden("poné spotify", voz=voz, leer=leer, espera_log=0.5)
        assert ok
        assert texto and texto != tx.BARRA_NO_ENTENDI
        # voz que no deja rastro: "Hecho" si salió bien, "No entendí" si falló
        mudo = _script(tmp, "mudo", "exit 0")
        assert bl.ejecutar_orden("x", voz=mudo, leer=leer, espera_log=0.3) == (True, tx.BARRA_HECHO)
        falla = _script(tmp, "falla", "exit 1")
        assert bl.ejecutar_orden("x", voz=falla, leer=leer, espera_log=0.3) == (False, tx.BARRA_NO_ENTENDI)


def test_charla_escrita_con_ejecutable_falso():
    with tempfile.TemporaryDirectory() as tmp:
        ok = _script(tmp, "ok", 'echo "respuesta a: $1 clase=$VOZ_MODO_CLASE"')
        tope = _script(tmp, "tope", 'echo "tope de gasto"; exit 3')
        mal = _script(tmp, "mal", "echo ruido; exit 1")
        def con(p):
            return lambda nombre, env: p if nombre == "voz-charla" else None
        est, txt = bl.charla_escrita("hola", buscar=con(ok))
        assert est == "ok" and txt == "respuesta a: hola clase=/dev/null"
        assert bl.charla_escrita("hola", buscar=con(tope)) == ("tope", "tope de gasto")
        si = lambda: True
        assert bl.charla_escrita("hola", buscar=con(mal), hay_ia=si) == ("error", tx.BARRA_NO_CHARLA)
        assert bl.charla_escrita("hola", buscar=lambda *_: None, hay_ia=si) == ("error", tx.BARRA_NO_CHARLA)
        # Sin una IA conectada dice qué falta y dónde, no un «no pude» a secas.
        assert bl.charla_escrita("hola", buscar=con(mal), hay_ia=lambda: False) == ("error", tx.BARRA_SIN_IA)
        assert "Conexiones" in tx.BARRA_SIN_IA


def test_apilar_charla_maximo_10():
    items = []
    for i in range(14):
        items = bl.apilar_charla(items, f"p{i}", f"r{i}")
    assert len(items) == bl.MAX_CHARLA == 10
    assert items[0] == ("p4", "r4") and items[-1] == ("p13", "r13")


def test_textos_en_los_dos_idiomas():
    for k in CLAVES:
        assert isinstance(getattr(tx, k, None), str) and getattr(tx, k)
        assert k in textos_en.EN and textos_en.EN[k]
    assert tx.BARRA_OIDO == "Te escucha" and textos_en.EN["BARRA_OIDO"] == "Listening"
    for k in ("ORDEN", "BURBUJA", "CONVERSA_LEXA"):  # tarjetas que la barra reemplaza
        assert k not in textos_en.EN


def test_pag_lexa_sin_accesos_y_controles_en_la_pagina():
    src = (ROOT / "flow_lexa" / "ventana.py").read_text(encoding="utf-8")
    assert "acceso(tx.ORDEN" not in src and "acceso(tx.BURBUJA" not in src
    assert "_sw_burbuja" not in src and "acceso-lexa" not in src
    assert "barra_lexa.crear_barra(self)" in src and "self._barra.montar()" in src
    assert "col_contenido" not in src  # ya no hay barra arriba de todas las páginas
    assert "self._barra.refrescar()" in src


def test_barra_montada_en_ventana_si_hay_pantalla():
    if os.environ.get("FLOW_LEXA_SKIP_UI") == "1":
        return
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gdk, GLib
    display = Gdk.Display.get_default()
    if display is None:
        Adw.init()
        display = Gdk.Display.get_default()
    if display is None:
        return
    from tests.test_fase2 import _entorno
    from flow_lexa.ventana import Ventana
    res = {}
    with tempfile.TemporaryDirectory(prefix="flow-lexa.", ignore_cleanup_errors=True) as tmp:
        _entorno(tmp)
        os.environ["FLOW_LEXA_ARRANQUE"] = "0"
        app = Adw.Application(application_id="ar.lexa.flow.barra")

        def act(_a):
            win = Ventana(app)
            win.present()
            win.mostrar("inicio")
            res["fuera"] = win._barra.cuerpo.get_ancestor(type(win._stack)) is None or \
                not win._barra.cuerpo.get_mapped()
            win.mostrar("lexa")
            res["css"] = win._barra.campo.has_css_class("campo-lexa")
            win._recargar()
            win.mostrar("lexa")
            res["remonta"] = win._barra.cuerpo.get_parent() is not None
            win._barra.refrescar(True)
            win._b_charla is win._barra._b_charla or res.setdefault("mal", "b_charla")
            win.close()
            app.quit()

        app.connect("activate", act)
        GLib.timeout_add(8000, app.quit)
        app.run([])
    assert res.get("css") is True and res.get("fuera") and res.get("remonta") and "mal" not in res, res


def test_entendi_y_deshacer_solo_la_ultima(monkeypatch, tmp_path):
    import json
    import time
    from datetime import datetime
    o = {"frase": "abrime el yutub", "resultado_crudo": "OK-IA: abrir youtube", "tipo": "OK-IA", "dato": "abrir youtube"}
    assert bl.texto_de_orden(o).startswith(tx.BARRA_ENTENDI.format(que="")) and "YouTube" in bl.texto_de_orden(o)
    assert bl.texto_de_orden({"frase": "x", "resultado_crudo": "NOMATCH", "tipo": "NOMATCH", "dato": ""}) == tx.NO_ENTENDI

    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    ruta = tmp_path / "voz" / "volver.json"
    ruta.parent.mkdir()
    assert lexa.cambio_deshacible() is None
    ya = time.time()
    ruta.write_text(json.dumps([{"t": ya, "cambios": []}]))                 # de antes de este cambio: sin t0
    assert lexa.cambio_deshacible() is None
    ruta.write_text(json.dumps([{"t": ya - 2000, "t0": ya - 2001, "cambios": []}]))
    assert lexa.cambio_deshacible() is None, "muy viejo"
    ruta.write_text(json.dumps([{"t": ya, "t0": ya - 5, "cambios": []}]))
    t0 = lexa.cambio_deshacible()
    assert t0 == ya - 5
    f = lambda s: datetime.fromtimestamp(ya - s).strftime("%Y-%m-%d %H:%M:%S")
    ordenes = [{"fecha": f(1), "tipo": "NOMATCH"}, {"fecha": f(6), "tipo": "OK"}, {"fecha": f(60), "tipo": "OK"}]
    assert lexa.orden_del_cambio(ordenes, t0) is ordenes[1]
    assert lexa.orden_del_cambio(ordenes[2:], t0) is None and lexa.orden_del_cambio(ordenes, None) is None

    pedido = tmp_path / "pedido"
    monkeypatch.setenv("FLOW_LEXA_VOZ_VOLVER", str(_script(tmp_path, "voz-volver", f'echo "$@" > {pedido}')))
    assert lexa.deshacer_orden(t0) and pedido.read_text().split() == ["--de", repr(t0)]
    monkeypatch.setenv("FLOW_LEXA_VOZ_VOLVER", str(_script(tmp_path, "falla", "exit 1")))
    assert not lexa.deshacer_orden(t0)


def test_boton_deshacer_aparece_solo_si_la_orden_cambio_algo(monkeypatch):
    import json
    import time
    from tests.test_conexiones import _con_ventana
    pedidos = []
    monkeypatch.setattr(lexa, "deshacer_orden", lambda t0: pedidos.append(t0) or True)

    def prueba(win, girar):
        b = win._barra_inicio
        win.mostrar("inicio")
        ruta = Path(os.environ["XDG_RUNTIME_DIR"]) / "voz" / "volver.json"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ya = time.time()
        ruta.write_text(json.dumps([{"t": ya, "t0": ya - 30, "cambios": []}]))      # lo de una orden anterior
        b._modo = "orden"
        b._fin_orden("subí el volumen", "Entendí: Subir volumen", ya)
        fin = time.monotonic() + 1
        girar(lambda: time.monotonic() > fin)
        assert not b._b_deshacer.get_visible(), "ese cambio es de otra orden"
        ruta.write_text(json.dumps([{"t": ya + 1, "t0": ya + 0.5, "cambios": []}]))
        girar(b._b_deshacer.get_visible)
        b._b_deshacer.emit("clicked")
        girar(lambda: b._items[-1][1] == tx.BARRA_DESHECHO)
        assert pedidos == [ya + 0.5] and not b._b_deshacer.get_visible()
    _con_ventana(prueba)
