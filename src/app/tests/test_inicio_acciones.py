"""Inicio: pedirle a Lexa desde ahí, lo más urgente con acciones, salud, primeros pasos y altas rápidas."""
import datetime

import gi
gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk

from flow_lexa import ajustes, hoy, lexa, paths, tareas, textos as tx, textos_en


def _todos(w, tipo=None):
    out = []
    c = w.get_first_child()
    while c is not None:
        if tipo is None or isinstance(c, tipo):
            out.append(c)
        out += _todos(c, tipo)
        c = c.get_next_sibling()
    return out


def _botones(w, rotulo):
    return [b for b in _todos(w, Gtk.Button) if (b.get_label() or "") == rotulo]


def _con_ventana(probar, id_="inicio"):
    """Abre la ventana en una carpeta temporal, corre probar(win, res) y devuelve res."""
    import os
    import tempfile
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gdk
    if Gdk.Display.get_default() is None:
        Adw.init()
    if Gdk.Display.get_default() is None:
        return None
    from tests.test_fase2 import _entorno
    from flow_lexa.ventana import Ventana
    res = {}
    with tempfile.TemporaryDirectory(prefix="flow-lexa.", ignore_cleanup_errors=True) as tmp:
        _entorno(tmp)
        os.environ["FLOW_LEXA_ARRANQUE"] = "0"
        app = Adw.Application(application_id="ar.lexa.flow." + id_)

        def act(_a):
            win = Ventana(app)
            win.present()
            try:
                probar(win, res)
            except Exception as err:      # que el fallo llegue al assert, no se pierda en el bucle de GTK
                res["error"] = repr(err)

            vueltas = [0]

            def cerrar():
                vueltas[0] += 1
                if not res.get("listo", lambda: True)() and vueltas[0] < 15:
                    return True          # en una compu lenta el texto tarda: se espera, hasta 6 s
                res.pop("listo", None)
                fin = res.pop("al_final", None)
                try:
                    if fin:
                        fin()
                except Exception as err:
                    res["error"] = repr(err)
                win.close()
                app.quit()
                return False
            GLib.timeout_add(400, cerrar)

        app.connect("activate", act)
        GLib.timeout_add(8000, app.quit)
        app.run(None)
    return res


def test_textos_nuevos_en_los_dos_idiomas():
    for k in ("INICIO_TODO_ANDA", "INICIO_SIN_MIC", "INICIO_URGENTE", "INICIO_MANANA", "INICIO_NUEVA_TAREA",
              "INICIO_AGREGAR_EVENTO", "PASOS_TIT", "PASO_DICTAR", "INICIO_AHORRO_SEMANA", "LEXA_EJEMPLO_TIP_MANDA"):
        assert getattr(tx, k)
        assert k in textos_en.EN


def test_evento_vivo_dice_cuanto_hace_que_empezo():
    t = datetime.datetime.now().astimezone()
    evs = [{"titulo": "Reunión", "start": t - datetime.timedelta(minutes=5), "end": t + datetime.timedelta(minutes=25)}]
    v = hoy.evento_vivo(evs, ahora=t)
    assert v["estado"] == "en_curso" and 290 <= v["pasado_s"] <= 310


def test_pasar_a_manana_una_vencida(tmp_path):
    db = tmp_path / "t.db"
    hace = (paths.hoy() - datetime.timedelta(days=11)).isoformat()
    tid = tareas.crear("Vieja", vencimiento=hace, path=db, recordar=False)
    manana = paths.hoy() + datetime.timedelta(days=1)
    uid = tid if str(tid).startswith("t:") else f"t:{tid}"
    assert tareas.posponer(uid, hasta=manana, path=db)
    _o, n = tareas.partir_uid(uid)
    assert str(tareas.obtener(n, path=db)["vencimiento"])[:10] == manana.isoformat()


def test_inicio_tiene_barra_y_altas_sin_fila_urgente():
    def probar(win, res):
        tareas.crear("Llamar al contador", vencimiento=paths.hoy().isoformat(), recordar=False)
        win.mostrar("inicio")
        win._recargar()
        pag = win._stack.get_visible_child()
        res["otra_barra"] = win._barra_inicio is not win._barra
        res["colgada"] = win._barra_inicio.cuerpo.is_ancestor(pag)
        # «Lo más urgente» se sacó de Inicio: la tarea ya está en Tareas, con su «Mañana».
        res["urgente"] = not _botones(pag, tx.INICIO_HECHA) and bool(_botones(pag, tx.INICIO_MANANA))
        res["altas"] = bool(_botones(pag, tx.INICIO_AGREGAR_EVENTO) and _botones(pag, tx.INICIO_BUSCAR))
        rapidas = [e for e in _todos(pag, Gtk.Entry) if e.has_css_class("tarea-rapida")]
        res["rapida"] = bool(rapidas)
        antes = len(tareas.pendientes_hoy())
        rapidas[0].set_text("Comprar yerba")
        win._tarea_rapida(rapidas[0])
        res["creada"] = len(tareas.pendientes_hoy()) == antes + 1
        enviados = []
        b = win._barra_inicio
        b._al_enter = lambda *a: enviados.append(b._entry.get_text())
        b.mandar("¿Qué tengo hoy?")
        res["mandado"] = enviados
        win._evento_rapido()
        res["agenda"] = b._entry.get_text()

    res = _con_ventana(probar, "inicio1")
    if res is None:
        return
    assert "error" not in res, res
    assert res["otra_barra"] and res["colgada"] and res["urgente"] and res["altas"] and res["rapida"]
    assert res["creada"]
    assert res["mandado"] == ["¿Qué tengo hoy?"]
    assert res["agenda"] == tx.INICIO_AGENDA_PREFIJO


def test_primeros_pasos_aparecen_y_se_ocultan():
    def probar(win, res):
        orig = lexa.leer_ordenes
        win._faltan_conexiones = lambda: ["ia"]
        lexa.leer_ordenes = lambda *a, **k: []
        try:
            card = win._primeros_pasos([])
            res["aparece"] = card is not None and bool(_botones(card, tx.INICIO_CONECTAR))
            win._faltan_conexiones = lambda: []
            lexa.leer_ordenes = lambda *a, **k: [{"frase": "x"}]
            res["completo"] = win._primeros_pasos([{"texto": "hola"}]) is None
            win._faltan_conexiones = lambda: ["ia"]
            ajustes.guardar("pasos_ocultos", "1")
            res["oculto"] = win._primeros_pasos([]) is None
        finally:
            lexa.leer_ordenes = orig

    res = _con_ventana(probar, "inicio2")
    if res is None:
        return
    assert "error" not in res, res
    assert res["aparece"] and res["completo"] and res["oculto"]


def test_salud_dice_que_falla():
    def probar(win, res):
        orig = lexa.estado
        lexa.estado = lambda: {"clave": "activo", "texto": "", "microfono": False}
        caja = win._salud_inicio()
        holder = Gtk.Box()
        holder.append(caja)
        res["holder"] = holder

        def al_final():
            lexa.estado = orig
            res.pop("holder", None)
            res["textos"] = [l.get_text() for l in _todos(caja, Gtk.Label)]
            res["boton"] = bool(_botones(caja, tx.INICIO_ARREGLAR))
        res["al_final"] = al_final
        res["listo"] = lambda: any(l.get_text() == tx.INICIO_SIN_MIC for l in _todos(caja, Gtk.Label))

    res = _con_ventana(probar, "inicio3")
    if res is None:
        return
    assert "error" not in res, res
    assert tx.INICIO_SIN_MIC in res["textos"] and res["boton"]


def test_hablar_sin_microfono_no_dice_que_escucha():
    def probar(win, res):
        avisos, llamadas = [], []
        orig = (lexa.voz_cmd, lexa.microfono_disponible, lexa.iniciar_escucha, win.aviso)
        lexa.voz_cmd = lambda: "/usr/bin/voz"
        lexa.microfono_disponible = lambda: False
        lexa.iniciar_escucha = lambda: llamadas.append(1) or (True, "")
        win.aviso = lambda t, **k: avisos.append(t)
        try:
            win._al_hablar_lexa()
            res["sin_mic"] = (list(avisos), list(llamadas))
            lexa.microfono_disponible = lambda: True
            win._al_hablar_lexa()
            res["con_mic"] = len(llamadas)
        finally:
            lexa.voz_cmd, lexa.microfono_disponible, lexa.iniciar_escucha, win.aviso = orig

    res = _con_ventana(probar, "inicio-hablar")
    if res is None:
        return
    assert "error" not in res, res
    assert res["sin_mic"] == ([tx.INICIO_SIN_MIC], []) and res["con_mic"] == 1


def test_arreglar_sin_la_voz_ofrece_instalarla():
    from flow_lexa import instalar

    def probar(win, res):
        dialogos, paginas = [], []
        orig = (lexa.voz_cmd, instalar.pendiente, win._dialogo_instalar, win.mostrar)
        lexa.voz_cmd = lambda: None
        instalar.pendiente = lambda i, **k: {"id": i, "titulo": "t", "detalle": "d", "comando": "c", "url": None}
        win._dialogo_instalar = lambda falta, al_fin: dialogos.append(falta["id"])
        win.mostrar = lambda *a, **k: paginas.append((a, k))
        try:
            win._arreglar_lexa()
            res["sin_voz"] = (list(dialogos), list(paginas))
            lexa.voz_cmd = lambda: "/usr/bin/voz"
            win._arreglar_lexa()
            res["con_voz"] = (list(dialogos), list(paginas))
        finally:
            lexa.voz_cmd, instalar.pendiente, win._dialogo_instalar, win.mostrar = orig

    res = _con_ventana(probar, "inicio-arreglar")
    if res is None:
        return
    assert "error" not in res, res
    assert res["sin_voz"] == (["voz"], [])
    assert res["con_voz"] == (["voz"], [(("ajustes",), {"pestana": "sistema"})])


def test_inicio_se_rearma_aunque_la_pagina_vieja_ya_no_exista():
    """La página vieja se liberaba, el panel quedaba sin padre e Inicio fallaba: ventana en blanco."""
    def probar(win, res):
        import gc
        win.mostrar("agenda")
        win._recargar()              # saca Inicio del stack: queda pendiente
        gc.collect()
        panel = win._barra_inicio.panel
        if panel.get_parent() is not None:      # si GTK todavía no la liberó, se fuerza el mismo estado
            panel.get_parent().remove(panel)
        win.mostrar("inicio")
        win._recargar()
        res["visible"] = win._stack.get_visible_child_name()
        res["panel"] = panel.get_parent() is not None
    res = _con_ventana(probar, "inicio_rearmar")
    if res is None:
        return
    assert res.get("error") is None, res["error"]
    assert res["visible"] == "inicio"
    assert res["panel"]
