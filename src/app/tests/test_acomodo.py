"""Filas que se acomodan solas: qué baja, qué se esconde y qué aparece encima según el ancho."""


def _sin_pantalla():
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import Gdk, Gtk
    if Gdk.Display.get_default() is None and not Gtk.init_check():
        return True
    return False


def _fija(ancho, alto=20, minimo=None):
    from gi.repository import Gtk
    b = Gtk.Box()
    b.set_size_request(ancho if minimo is None else minimo, alto)
    return b


def _asignar(caja, ancho):
    """Reparte de verdad y devuelve {hijo: (x, y, ancho, alto, se ve)}."""
    from gi.repository import Gdk, Gtk
    alto = caja.measure(Gtk.Orientation.VERTICAL, ancho)[1]
    r = Gdk.Rectangle()
    r.x, r.y, r.width, r.height = 0, 0, ancho, alto
    caja.size_allocate(r, -1)
    out, h = {}, caja.get_first_child()
    while h is not None:
        ok, b = h.compute_bounds(caja)
        out[h] = (round(b.get_x()), round(b.get_y()), round(b.get_width()), round(b.get_height()), h.get_child_visible())
        h = h.get_next_sibling()
    return alto, out


def test_el_control_baja_en_vez_de_aplastar_el_texto():
    if _sin_pantalla():
        return
    from gi.repository import Gtk
    from flow_lexa import acomodo as A
    f = A.fila(sep=10, sep_v=6)
    icono, texto, control = _fija(20), _fija(0), _fija(300, 30)
    texto.set_hexpand(True)
    for h in (icono, A.marcar(texto, comodo=150), A.marcar(control, A.BAJA)):
        f.append(h)
    alto, p = _asignar(f, 600)                       # entra: una sola línea y el texto toma lo que sobra
    assert alto == 30 and p[control][:3] == (300, 0, 300) and p[texto][:3] == (30, 0, 260)
    alto, p = _asignar(f, 400)                       # 20 + 10 + 150 + 10 + 300 no entra: baja, alineado con el texto
    assert alto == 20 + 6 + 30 and p[control][:3] == (30, 26, 300) and p[texto][2] == 370
    _alto, p = _asignar(f, 310)                      # debajo del texto no entra: se corre a la izquierda, sin salirse
    assert p[control][0] == 10 and p[control][0] + p[control][2] == 310
    assert f.measure(Gtk.Orientation.HORIZONTAL, -1)[0] == 300        # la página nunca se ensancha más que el control


def test_lo_opcional_se_esconde_y_vuelve():
    if _sin_pantalla():
        return
    from flow_lexa import acomodo as A
    f = A.fila(sep=10)
    frase, estado, hora = _fija(0), _fija(100), _fija(50)
    frase.set_hexpand(True)
    for h in (A.marcar(frase, comodo=200), A.marcar(estado, A.OPCIONAL), hora):
        f.append(h)
    _alto, p = _asignar(f, 500)
    assert p[estado][4] and p[frase][2] == 500 - 100 - 50 - 20
    _alto, p = _asignar(f, 300)
    assert not p[estado][4] and p[frase][2] == 300 - 50 - 10 and p[hora][0] == 250
    _alto, p = _asignar(f, 500)
    assert p[estado][4]


def test_lo_que_aparece_encima_no_roba_ancho():
    if _sin_pantalla():
        return
    from flow_lexa import acomodo as A
    f = A.fila(sep=10)
    texto, vence, boton = _fija(0), _fija(90), _fija(80)
    texto.set_hexpand(True)
    for h in (A.marcar(boton, A.ENCIMA), A.marcar(texto, comodo=100), A.marcar(vence, cede=True)):
        f.append(h)
    _alto, p = _asignar(f, 400)
    assert p[boton][:1] == (320,) and p[vence][0] == 310 and p[texto][2] == 300       # usa el lugar de «vence»
    g = A.fila(sep=10)
    texto2, boton2 = _fija(0), _fija(80)
    texto2.set_hexpand(True)
    for h in (A.marcar(boton2, A.ENCIMA), A.marcar(texto2, comodo=100)):
        g.append(h)
    _alto, p = _asignar(g, 400)
    assert p[texto2][2] == 400 - 90                  # sin nada que ceda, guarda su lugar
    k = A.fila(sep=10)
    texto3, hoy, boton3 = _fija(0), _fija(30), _fija(80)
    texto3.set_hexpand(True)
    for h in (A.marcar(boton3, A.ENCIMA), A.marcar(texto3, comodo=100), A.marcar(hoy, cede=True)):
        k.append(h)
    _alto, p = _asignar(k, 400)                      # lo que cede es más angosto: igual queda contra el borde
    assert p[hoy][0] + p[hoy][2] == 400 and p[texto3][2] == 400 - 90 and p[boton3][0] == 320


def test_las_acciones_quedan_contra_la_derecha():
    if _sin_pantalla():
        return
    from flow_lexa import acomodo as A
    f = A.fila(sep=8, fin=True)
    cartel, nuevo, ordenar = _fija(200), _fija(90), _fija(80)
    for h in (A.marcar(cartel, A.OPCIONAL), nuevo, ordenar):
        f.append(h)
    _alto, p = _asignar(f, 300)
    assert not p[cartel][4] and p[ordenar][0] == 220 and p[nuevo][0] == 122
    _alto, p = _asignar(f, 500)
    assert p[cartel][4] and p[ordenar][0] == 420 and p[cartel][0] == 500 - 386


def test_muy_angosto_ceden_los_textos_y_no_se_pisa_nada():
    if _sin_pantalla():
        return
    from flow_lexa import acomodo as A
    f = A.fila(sep=10)
    a, b, c = _fija(0), _fija(0), _fija(60)
    for h in (A.marcar(a, comodo=200), A.marcar(b, comodo=100), c):
        f.append(h)
    for ancho in (380, 300, 200, 120, 80):
        _alto, p = _asignar(f, ancho)
        assert p[a][0] + p[a][2] + 10 <= p[b][0] + 1 and p[b][0] + p[b][2] + 10 <= p[c][0] + 1
        assert p[c][0] + p[c][2] <= ancho + 1, (ancho, p[c])


def test_el_selector_es_parejo_solo_si_entra():
    if _sin_pantalla():
        return
    from gi.repository import Gtk
    from flow_lexa import acomodo as A
    caja = Gtk.Box()
    caja.set_layout_manager(A.Parejo(sep=2))
    hijos = [_fija(130), _fija(60), _fija(50)]
    for h in hijos:
        caja.append(h)
    assert caja.measure(Gtk.Orientation.HORIZONTAL, -1)[:2] == (244, 394)
    _alto, p = _asignar(caja, 394)
    assert [p[h][2] for h in hijos] == [130, 130, 130]
    _alto, p = _asignar(caja, 250)
    assert [p[h][2] for h in hijos] == [132, 62, 52] and p[hijos[2]][0] + p[hijos[2]][2] == 250


def test_el_selector_se_achica_antes_de_que_el_boton_baje():
    if _sin_pantalla():
        return
    from gi.repository import Gtk
    from flow_lexa import acomodo as A
    seg = Gtk.Box()
    seg.set_layout_manager(A.Parejo(sep=0))
    for ancho in (130, 60):
        seg.append(_fija(ancho))
    boton = _fija(100)
    f = A.fila(sep=10, sep_v=6)
    for h in (A.marcar(seg, elastico=True), A.marcar(boton, A.BAJA)):
        f.append(h)
    assert f.measure(Gtk.Orientation.HORIZONTAL, -1)[:2] == (190, 370)
    alto, p = _asignar(f, 370)
    assert alto == 20 and p[seg][2] == 260
    alto, p = _asignar(f, 320)                       # no entra parejo: achica el selector, el botón sigue al lado
    assert alto == 20 and p[seg][2] == 210 and p[boton][:3] == (220, 0, 100)
    alto, p = _asignar(f, 250)                       # ni así: el botón baja
    assert alto == 46 and p[seg][2] == 250 and p[boton][:3] == (0, 26, 100)
    fuera = A.fila(sep=10)                           # la fila de afuera nunca pide más que el mínimo de adentro
    fuera.append(A.marcar(_fija(0), comodo=200))
    fuera.append(A.marcar(f, A.BAJA))
    assert fuera.measure(Gtk.Orientation.HORIZONTAL, -1)[0] == 190
    _alto, p = _asignar(fuera, 300)
    assert p[f][0] + p[f][2] <= 300


def _girar(listo, seg=4):
    import time
    from gi.repository import GLib
    fin = time.monotonic() + seg
    while not listo() and time.monotonic() < fin:
        if not GLib.MainContext.default().iteration(False):
            time.sleep(0.005)
    return listo()


def _recibe_el_clic(win, boton):
    """¿Un clic en el borde izquierdo, el centro y el derecho del botón le llega a él y no a algo que está encima?"""
    from gi.repository import Gtk
    ok, b = boton.compute_bounds(win)
    if not ok or b.get_width() < 4:
        return False
    for parte in (0.15, 0.5, 0.85):
        w = win.pick(b.get_x() + b.get_width() * parte, b.get_y() + b.get_height() / 2, Gtk.PickFlags.DEFAULT)
        while w is not None and w is not boton:
            w = w.get_parent()
        if w is None:
            return False
    return True


def test_lo_que_aparece_encima_recibe_el_clic():
    """«Mañana», «Copiar» y los botones del evento se dibujan sobre la fecha: si quedan debajo, no se pueden apretar."""
    import datetime
    from flow_lexa import textos as tx
    from tests.test_inicio_acciones import _botones, _con_ventana

    def probar(win, res):
        from gi.repository import Gtk
        ini = datetime.datetime.now().astimezone().replace(hour=12, minute=0, second=0, microsecond=0)

        def suelto(contenido, cuales, n):
            otra = Gtk.Window(child=contenido)
            otra.set_default_size(900, 300)
            otra.present()
            listo = _girar(lambda: len(cuales(otra)) == n and all(_recibe_el_clic(otra, b) for b in cuales(otra)))
            otra.destroy()
            return listo
        res["mañana"] = suelto(
            win._bloque_tareas_inicio({"tareas": [{"uid": "t:1", "texto": "Llevar el informe", "vencimiento": "vence hoy"}]}),
            lambda w: _botones(w, tx.INICIO_MANANA), 1)
        res["copiar"] = suelto(
            win._bloque_dictados_inicio([{"app": "Slack", "texto": "hola", "fecha": ini.isoformat()}]),
            lambda w: _botones(w, tx.BTN_COPIAR), 1)
        res["evento"] = suelto(
            win._grilla_semana_cal([{"titulo": "Dentista", "start": ini, "end": ini + datetime.timedelta(hours=1)}]),
            lambda w: [b for b in _botones(w, "") if b.get_tooltip_text() in (tx.CAL_EDITAR, tx.CAL_BORRAR)], 2)

    res = _con_ventana(probar, "encima")
    if res is None:
        return
    assert res == {"mañana": True, "copiar": True, "evento": True}, res


def test_un_nombre_larguisimo_no_ensancha_la_pagina():
    from tests.test_inicio_acciones import _con_ventana
    largo = "Donaudampfschifffahrtselektrizitätenhauptbetriebswerkbauunterbeamtengesellschaft" * 2

    def probar(win, res):
        from gi.repository import Gtk
        H = Gtk.Orientation.HORIZONTAL
        corto = win._bloque_dictados_inicio([{"app": "Slack", "texto": "hola", "fecha": "2026-01-01T10:00:00"}])
        res["dictados"] = win._bloque_dictados_inicio(
            [{"app": largo, "texto": largo, "fecha": "2026-01-01T10:00:00"}]).measure(H, -1)[0] <= corto.measure(H, -1)[0]
        res["responsable"] = win._badge_responsable(largo).measure(H, -1)[0] < 80
        corto = win._badge_responsable(largo, corto=True)
        res["nombre"] = corto.measure(H, -1)[0] == corto.measure(H, -1)[1] < 160 and largo in corto.get_tooltip_text()
        ancho = Gtk.Box()
        ancho.set_size_request(500, 20)
        res["ajustes"] = win._fila_ajustes(largo, largo, icono="x-office-calendar-symbolic", control=ancho).measure(H, -1)[0] == 500

        # el mensaje de una página vacía baja de renglón (en una línea pedía 1043 px con 1024 de ventana)
        res["vacio"] = win._vacio_amigable("Tocá el botón de arriba y decí tu idea. " * 3, "Y acá el detalle").measure(H, -1)[0] < 300

    res = _con_ventana(probar, "largos")
    if res is None:
        return
    assert res == {"dictados": True, "responsable": True, "nombre": True, "ajustes": True, "vacio": True}, res


def test_en_un_tercio_de_pantalla_ninguna_pagina_se_corta():
    """Con 480 px de ventana cada página entra a lo ancho: antes Lexa pedía 644 y Dictado 703, y se cortaban a la derecha.
    Se mide con los estilos de la app: sin ellos los botones son los de fábrica, más anchos, y con la letra del sistema
    agrandada «Dictado» daba 511 sin que nada se cortara de verdad."""
    from tests.test_inicio_acciones import _con_ventana

    def probar(win, res):
        import time
        from gi.repository import Gdk, GLib, Gtk
        from flow_lexa import css
        estilos = Gtk.CssProvider()
        estilos.load_from_data(css.CSS.encode())
        pantalla = Gdk.Display.get_default()
        Gtk.StyleContext.add_provider_for_display(pantalla, estilos, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)

        def asentar(seg):                    # GTK aplica estilos y tamaños en el próximo cuadro
            fin = time.monotonic() + seg
            while time.monotonic() < fin:
                GLib.MainContext.default().iteration(False)
                time.sleep(.002)
        asentar(.5)
        win._aplicar_angosto(True)
        try:
            medir(win, res, Gtk, asentar)
        finally:
            Gtk.StyleContext.remove_provider_for_display(pantalla, estilos)

    def medir(win, res, Gtk, asentar):
        for sec, pes in (("inicio", None), ("lexa", None), ("agenda", "calendario"), ("agenda", "tareas"), ("dictado", None)):
            win.mostrar(sec, pestana=pes)
            asentar(.15)
            pide = win._scroll_de(win._stack.get_visible_child()).get_child().measure(Gtk.Orientation.HORIZONTAL, -1)[0]
            res[f"{sec} {pes or ''}".strip()] = pide if pide > 480 else True
        # Ajustes: la lista de secciones queda en íconos (con su nombre al pasar el mouse) y cada página usa el resto.
        win.mostrar("ajustes")
        asentar(.2)
        pila, lado = win._ajustes_stack, win._ajustes_lista.get_parent()
        res["íconos"] = not any(lab.get_visible() for lab in win._ajustes_rotulos) and bool(win._ajustes_lista.get_first_child().get_tooltip_text())
        libre = 480 - lado.measure(Gtk.Orientation.HORIZONTAL, -1)[0]
        for clave in ("claves", "general", "atajos", "dictado", "grabaciones", "lexa_voz", "aprende", "privacidad", "sistema",
                      "calendario", "papelera"):
            win._ajustes_ir(clave)
            asentar(.08)
            pide = win._scroll_de(pila.get_visible_child()).get_child().measure(Gtk.Orientation.HORIZONTAL, -1)[0]
            res[f"ajustes {clave}"] = pide if pide > libre else True
        win._aplicar_angosto(False)
        res["sale"] = not win.has_css_class("angosta") and all(lab.get_visible() for lab in win._ajustes_rotulos)

    # El que ordena las ventanas pudo abrirla grande: a 480 px los bloques de a dos van apilados, acá se piden así.
    from unittest import mock
    from flow_lexa.ventana import Ventana
    with mock.patch.object(Ventana, "PAR_COMODO", 9999):
        res = _con_ventana(probar, "tercio")
    if res is None:
        return
    assert set(res.values()) == {True}, res


def test_el_numero_se_lee_antes_que_su_dibujo():
    """Sin lugar para los dos, se esconde el dibujito; un valor largo («8:00 a 9:00») termina en puntos, no se sale."""
    from tests.test_inicio_acciones import _con_ventana

    def probar(win, res):
        from gi.repository import Gtk
        from flow_lexa import acomodo
        H = Gtk.Orientation.HORIZONTAL
        dibujo = Gtk.DrawingArea()
        dibujo.set_hexpand(True)
        t = win._tarjetas_numero((("Tu hora pico", 8, lambda v: f"{v}:00 a {v + 1}:00", "3 usos", dibujo, ""),))[0]
        fila = t.get_first_child().get_next_sibling()
        lab = fila.get_first_child()
        justo = lab.measure(H, -1)[1]
        res["cede"] = fila.measure(H, -1)[0] < justo
        res["no pide lugar"] = fila.measure(H, -1)[1] == justo + fila.get_layout_manager().sep + dibujo.measure(H, -1)[1]
        for nombre, ancho, se_ve in (("con lugar", justo + 120, True), ("sin lugar", justo + 20, False)):
            _asignar(fila, ancho)
            res[nombre] = dibujo.get_child_visible() is se_ve and (se_ve or lab.get_width() >= justo)
        assert isinstance(fila.get_layout_manager(), acomodo.Acomodo)

    res = _con_ventana(probar, "numero")
    if res is None:
        return
    assert res == {"cede": True, "no pide lugar": True, "con lugar": True, "sin lugar": True}, res


def test_dos_bloques_se_apilan_en_una_ventana_angosta():
    """A 440 px la lista de conversaciones quedaba en media columna (168 px) con las tareas al lado."""
    from tests.test_inicio_acciones import _con_ventana

    def probar(win, res):
        from gi.repository import Gtk
        cajas = {"440": win._par(_fija(40), _fija(40)), "820": win._par(_fija(40), _fija(40)),
                 "acciones": win._par(_fija(40), _fija(40), homogeneo=False)}     # pestañas y botones: solo si no entran
        fila = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for k, c in cajas.items():
            marco = Gtk.Box()               # el ancho lo da el lugar, no la caja: si no, cuenta como lo que ella pide
            marco.set_size_request(820 if k == "820" else 440, -1)
            marco.set_halign(Gtk.Align.START)
            marco.append(c)
            fila.append(marco)
        w = Gtk.Window()
        w.set_child(fila)
        w.present()
        _girar(lambda: cajas["440"].get_orientation() == Gtk.Orientation.VERTICAL)
        _girar(lambda: False, .4)
        res.update({k: c.get_orientation() == Gtk.Orientation.VERTICAL for k, c in cajas.items()})
        w.destroy()

    res = _con_ventana(probar, "pares")
    if res is None:
        return
    assert res == {"440": True, "820": False, "acciones": False}, res
