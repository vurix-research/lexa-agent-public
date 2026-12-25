"""Grabaciones simple: el resumen no repite los pendientes ni comenta el audio; pestañas y Compartir."""
import inspect
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def test_separar_resumen_saca_pendientes_y_notas_de_audio():
    from flow_lexa import resumen
    txt = ("## Contenido\n"
           "- La transcripción es confusa: hay fragmentos incompletos y palabras mal reconocidas.\n"
           "- La interfaz se cambió para ser más simple.\n"
           "## Pendientes\n"
           "- Revisar la promoción.\n"
           "- Verificar en el audio original los fragmentos que no se entienden bien.\n")
    cuerpo, pend = resumen.separar_resumen(txt)
    assert cuerpo == "- La interfaz se cambió para ser más simple."
    assert pend == ["Revisar la promoción."]


def test_separar_resumen_deja_secciones_de_clase():
    from flow_lexa import resumen
    txt = "## Temas vistos\n- Derivadas\n## Tarea y fechas de examen\n- Parcial el 3/2\n## Follow-ups\n- Mandar mail\n"
    cuerpo, pend = resumen.separar_resumen(txt)
    assert "## Tarea y fechas de examen" in cuerpo and "Parcial" in cuerpo
    assert pend == ["Mandar mail"]


def test_el_pedido_no_pide_pendientes_en_el_resumen():
    from flow_lexa import resumen
    for clave in ("reunion", "cliente", "auto"):
        assert "## Pendientes" not in resumen.reglas(clave)
    assert "calidad" in resumen.reglas("reunion")


def test_quien_hace():
    from flow_lexa import textos as tx
    assert tx.quien_hace("Yo", es_yo=True) == tx.GRAB_TOCA_YO
    assert tx.quien_hace(tx.VOZ_OTRA) == tx.GRAB_TOCA_OTRA
    assert tx.quien_hace("Paula") == tx.GRAB_TOCA_OTRO.format(quien="Paula")


def test_dos_lados_sin_pestanas_ni_filtros():
    os.environ.setdefault("FLOW_LEXA_TEST", "1")
    from flow_lexa import ventana, textos as tx, textos_en
    V = ventana.Ventana
    det = inspect.getsource(V._llenar_detalle_llamada)
    for k in ("GRAB_LEER_TODO", "GRAB_IA_BTN", "GRAB_HACER", "separar_resumen", "_armar_preguntas"):
        assert k in det
    assert "self._trans_doc.append(trans_inner)" in det and "_ofrecer_resumen" in det    # se lee sin tocar nada
    assert "GRAB_VOLVER_RESUMEN" in inspect.getsource(V._grab_mostrar_tab)
    assert not hasattr(V, "_pestanas_grab") and not hasattr(V, "_al_filtro_grab")
    assert "chip" not in inspect.getsource(V._pag_grabaciones)
    assert set(ventana.GRAB_PAGINAS) == {"grabaciones", "notas"}
    en = Path(textos_en.__file__).read_text(encoding="utf-8")
    for k in [n for n in dir(tx) if n.startswith(("GRAB_NOTA_", "GRAB_PASOS", "GRAB_MARCAR", "GRAB_FILA_",
                                                  "GRAB_LEER", "GRAB_IA_", "PREG_ABRIR", "GRAB_RESUMIR", "GRAB_OFRECE", "GRAB_CONVERSACION", "GRAB_SIN_TITULO", "GRAB_VOLVER", "GRAB_VACIO_", "GRAB_HACER", "GRAB_ARREGLAR", "GRAB_DICHO_",
                                                  "PREG_HECHAS"))]:
        assert f"'{k}'" in en, k


def test_cada_pagina_muestra_solo_lo_suyo(monkeypatch):
    from types import SimpleNamespace
    from flow_lexa import ventana
    filas = [{"id": 1, "tipo": "nota"}, {"id": 2, "tipo": "llamada"}, {"id": 3, "tipo": "clase"}]
    monkeypatch.setattr(ventana.llamadas, "listar", lambda q="", tipo=None: filas)
    ver = lambda d: [c["id"] for c in ventana.Ventana._visibles_llamadas(SimpleNamespace(_grab_dueno=d, _llamada_q=""))]
    assert ver("notas") == [1] and ver("grabaciones") == [2, 3]


def test_cuenta_las_tareas_que_faltan():
    from flow_lexa import ventana
    c = {"estado": "lista", "tareas": [{"hecha": 0}, {"hecha": 1}],
         "resumen": "## Contenido\n- Algo.\n## Pendientes\n- Llamar al contador.\n"}
    assert ventana.Ventana._tareas_que_faltan(None, c) == 2


def test_un_pendiente_que_repite_una_tarea_no_sale_dos_veces():
    from flow_lexa import resumen
    tareas = [{"texto": "Evaluar promocionar Acme como alternativa"}]
    pend = ["Revisar si corresponde incluir Acme como alternativa en la promoción.", "Llamar al contador el lunes."]
    assert resumen.pendientes_nuevos(pend, tareas) == ["Llamar al contador el lunes."]
    # Parecidas pero distintas: no se pierde ninguna.
    assert resumen.pendientes_nuevos(["Mandar contrato a Juan"], [{"texto": "Mandar presupuesto a Juan"}]) \
        == ["Mandar contrato a Juan"]
    assert resumen.pendientes_nuevos([], None) == []


def test_tildar_un_pendiente_lo_guarda_como_tarea_hecha(tmp_path):
    from flow_lexa import llamadas, resumen
    db = tmp_path / "prueba.db"          # nunca la base real
    lid = llamadas.guardar("Prueba", "2026-12-21T10:00:00", 60, "## Pendientes\n- Llamar al contador.\n",
                           tareas=[{"texto": "Mandar la factura", "responsable": "Yo"}], path=db)
    tid = llamadas.agregar_tarea(lid, "Llamar al contador.", hecha=True, path=db)
    ts = llamadas.obtener(lid, path=db)["tareas"]
    assert [t["texto"] for t in ts] == ["Mandar la factura", "Llamar al contador."]
    assert ts[1]["id"] == tid and ts[1]["hecha"]
    assert resumen.pendientes_nuevos(["Llamar al contador."], ts) == []
    assert llamadas.agregar_tarea(lid, "  ", path=db) is None
    assert llamadas.agregar_tarea(999999, "x", path=db) is None


def test_copiar_para_pegar_sale_limpio():
    from flow_lexa import exportar
    d = {"titulo": "Presupuesto", "resumen": "Se cerró el **precio**.\n- Son 300.\n## Acuerdos\n- Firmar el lunes.\n",
         "tareas": [{"texto": "Mandar el contrato", "responsable": "Yo"}], "transcripcion": []}
    t = exportar.texto_para_pegar(d)
    assert "**" not in t and "#" not in t
    assert t.startswith("Presupuesto\n\nSe cerró el precio.") and "- Mandar el contrato (Yo)" in t
    sin = exportar.texto_para_pegar({"titulo": "X", "resumen": "", "transcripcion": [
        {"t": 0, "marca": "00:00", "quien": "Yo", "texto": "Hola"}]})
    assert "Hola" in sin


def test_las_partes_de_una_larga_no_pierden_tareas():
    from flow_lexa import resumen
    p = resumen._parcial_con_tareas({"resumen": "Hablaron.", "tareas": [{"texto": "Llamar a Ana", "responsable": "Yo"}],
                                     "decisiones": ["Ir el lunes"]})
    assert "Tarea: Llamar a Ana (Yo)" in p and "Decisión: Ir el lunes" in p


def test_se_resume_sola_al_abrirla_solo_si_falta(monkeypatch):
    from types import SimpleNamespace
    from flow_lexa import ventana
    c = {"id": 1, "transcripcion": [{"texto": "hola"}], "resumen": "", "estado": "", "tipo": "llamada"}
    auto = [True]
    monkeypatch.setattr(ventana.llamadas, "obtener", lambda lid: c)
    monkeypatch.setattr(ventana.ajustes, "resumir_llamadas_auto", lambda: auto[0])
    pedidos = []
    win = SimpleNamespace(_resumiendo=set(), _sin_clave_ia=lambda: False, _texto_costo_resumen=lambda lid: "hola",
                          _al_reresumir=lambda lid, p: pedidos.append(lid))
    f = ventana.Ventana._resumir_si_falta
    assert f(win, 1) and pedidos == [1]
    auto[0] = False
    assert not f(win, 1)                    # apagado en Ajustes: no sale nada
    auto[0] = True
    c["resumen"] = "ya está"
    assert not f(win, 1)
    c["resumen"], c["tipo"] = "", "nota"
    assert not f(win, 1) and pedidos == [1]


def test_copiar_para_mi_ia_lleva_todo():
    from flow_lexa import exportar
    segs = [{"t": 0, "marca": "00:00", "quien": "Yo", "texto": "Mañana te lo mando."}]
    d = {"titulo": "Presupuesto", "fecha": "2026-12-21T23:09:51-05:00", "resumen": "Se cerró el precio.",
         "tareas": [{"texto": "Mandar el contrato", "responsable": "Yo"}], "transcripcion": segs}
    t = exportar.texto_para_ia(d)
    for parte in ("21/12 23:09", "Presupuesto", "Se cerró el precio.", "Mandar el contrato", "Mañana te lo mando."):
        assert t.count(parte) == 1, parte
    sin = exportar.texto_para_ia(dict(d, resumen="", tareas=[]))
    assert sin.count("Mañana te lo mando.") == 1 and "Presupuesto" in sin


def test_menus_cortos():
    """A la vista: copiar el resumen, PDF y un solo «Borrar» (que ofrece borrar solo el audio). Sin menús."""
    import inspect
    from flow_lexa.ventana import Ventana as V
    src = inspect.getsource(V._acciones_nota)
    for fuera in ("Markdown", "docx", "CEREBRO", "SEGUIMIENTO", "AUDIO_BORRAR", "GRAB_MAS", "Popover"):
        assert fuera not in src
    assert src.count("_boton_original(") == 2 and "NOTAS_MENU_BORRAR" in src
    assert "_boton_reresumir" in inspect.getsource(V._llenar_detalle_llamada)
    borrar = inspect.getsource(V._confirmar_borrar_llamada)
    assert '"audio"' in borrar and "_borrar_audio" in borrar


def test_resumen_directo_en_todos_los_tipos():
    """La forma de escribir vale para cualquier plantilla, no solo para la automática."""
    from flow_lexa import resumen
    for tipo in ("auto", "reunion", "clase", "cliente", "entrevista"):
        r = resumen.reglas(tipo)
        assert "Escribi directo" in r and "'se menciona'" in r and "'se destaca'" in r


def test_se_escucho_mal_dice_que_hacer():
    from flow_lexa import textos as tx
    from flow_lexa.textos_en import EN
    assert "micrófono" in tx.GRAB_CALIDAD_CLARO and "mic" in EN["GRAB_CALIDAD_CLARO"]


def test_cada_cosa_del_resumen_va_en_su_bloque():
    from flow_lexa import resumen, textos as tx
    # Viñetas sueltas y acuerdos guardados aparte: cada uno con su título.
    r = resumen.en_bloques("Hablaron del local.\n- Son 300.\n- Es el lunes.", ["Firmar el lunes"])
    assert r == (f"Hablaron del local.\n\n## {tx.GRAB_PUNTOS}\n- Son 300.\n- Es el lunes.\n\n"
                 f"## {tx.GRAB_ACUERDOS}\n- Firmar el lunes")
    # Si el texto ya trae acuerdos no se repiten, y los títulos propios quedan como están.
    viejo = "Hola.\n## Puntos principales\n- Uno.\n## Acuerdos\n- Firmar."
    assert resumen.en_bloques(viejo, ["Firmar"]) == viejo
    assert resumen.en_bloques("Una charla corta.", []) == "Una charla corta."
    assert [resumen.tipo_bloque(t) for t in ("", "Puntos clave", "Acuerdos", "Decisiones", "Dudas para repasar")] \
        == ["", "puntos", "acuerdos", "acuerdos", "dudas"]


def test_los_acuerdos_tambien_se_copian():
    from flow_lexa import exportar
    t = exportar.texto_para_pegar({"titulo": "X", "resumen": "Hablaron.", "decisiones": ["Firmar el lunes"], "tareas": []})
    assert "Acuerdos\n- Firmar el lunes" in t and "#" not in t


def test_los_bloques_del_resumen_van_sin_color():
    from flow_lexa import css
    reglas = css._css_bloques_resumen("G")
    assert "box.bloque-md.bloque-resumen" in reglas and "alpha(currentColor" in reglas
    assert "#" not in reglas and "bloque-resumen" in css.CSS
