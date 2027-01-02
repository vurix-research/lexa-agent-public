"""Modo transparente: interruptor aparte que se combina con claro, oscuro o sistema."""
import re

from flow_lexa import ajustes, css, dibujo, fondo, textos, textos_en


def _alfa(v):
    return float(re.search(r"([0-9.]+)\)$", v).group(1))


def test_tema_y_transparente_son_independientes(tmp_path, monkeypatch):
    monkeypatch.delenv("FLOW_LEXA_TEMA", raising=False)
    monkeypatch.delenv("FLOW_LEXA_TRANSPARENTE", raising=False)
    ruta = tmp_path / "ajustes.json"
    assert ajustes.tema(path=ruta) == "sistema"
    assert ajustes.transparente(path=ruta) is False
    for tema in ("claro", "oscuro", "sistema"):
        for valor, esperado in (("1", True), ("0", False)):
            ajustes.guardar("tema", tema, path=ruta)
            ajustes.guardar("transparente", valor, path=ruta)
            assert ajustes.tema(path=ruta) == tema
            assert ajustes.transparente(path=ruta) is esperado
    monkeypatch.setenv("FLOW_LEXA_TRANSPARENTE", "1")
    assert ajustes.transparente(path=ruta) is True


def test_el_liquido_viejo_pasa_a_oscuro_transparente(tmp_path, monkeypatch):
    monkeypatch.delenv("FLOW_LEXA_TEMA", raising=False)
    monkeypatch.delenv("FLOW_LEXA_TRANSPARENTE", raising=False)
    ruta = tmp_path / "ajustes.json"
    for viejo in ("liquido", "Líquido", "liquid", "transparente"):
        ajustes.guardar("tema", viejo, path=ruta)
        assert ajustes.tema(path=ruta) == "oscuro"
        assert ajustes.transparente(path=ruta) is True
    ajustes.guardar("transparente", "0", path=ruta)   # apagarlo manda sobre el valor viejo
    assert ajustes.transparente(path=ruta) is False


def test_css_tiene_los_cuatro_vidrios():
    assert css.TEMAS == ("sistema", "claro", "oscuro")
    assert set(css._VIDRIO) == {"claro", "oscuro", "transp_claro", "transp_oscuro"}
    claves = set(css._VIDRIO["claro"])
    assert all(set(t) == claves for t in css._VIDRIO.values())
    for clase in ("tema-liquido", "tema-liquido-claro"):
        for sel in ("box.tarjeta", "button.boton-vidrio", "entry", "scrollbar slider",
                    "popover > contents", "button:focus-visible"):
            assert f"window.flow-lexa.{clase} {sel}" in css.CSS, (clase, sel)
        assert f"window.flow-pildora.{clase} box.pildora" in css.CSS_PILDORA
    assert "window.flow-lexa.tema-liquido-claro label.meta" in css.CSS   # grises pasados a tinta


def test_transparente_deja_ver_mas_que_su_tema():
    for base in ("claro", "oscuro"):
        tr, normal = css._VIDRIO[f"transp_{base}"], css._VIDRIO[base]
        assert _alfa(tr["ventana"]) < _alfa(normal["ventana"])
    assert _alfa(css._VIDRIO["transp_claro"]["tarjeta"]) < _alfa(css._VIDRIO["claro"]["tarjeta"])
    # La letra de siempre: título 31, texto 17, detalle 16, en Inter.
    assert (css.px(26), css.px(14), css.px(13)) == (31, 17, 16) and css.FUENTE.startswith('"Inter"')


def test_clases_de_tema_en_la_ventana(monkeypatch):
    monkeypatch.setattr(fondo, "es_oscuro", lambda: False)
    monkeypatch.setattr(fondo, "pide_firme", lambda blancas: False)

    class Falsa:
        def __init__(self):
            self.clases = set()

        def add_css_class(self, c):
            self.clases.add(c)

        def remove_css_class(self, c):
            self.clases.discard(c)

    w = Falsa()
    try:
        for oscuro, tr, clases in (
            (True, True, {"tema-oscuro", "tema-liquido"}),
            (False, True, {"tema-liquido-claro"}),   # cambia solo al pasar de oscuro a claro
            (True, False, {"tema-oscuro"}),
            (False, False, set()),
        ):
            css.sync_clase_oscuro(w, oscuro, transparente=tr)
            assert w.clases == clases
            assert dibujo.liquido() is (oscuro and tr)
        # El claro mira el fondo de pantalla: oscuro = letras blancas; desconocido = más denso.
        monkeypatch.setattr(fondo, "es_oscuro", lambda: True)
        css.sync_clase_oscuro(w, False, transparente=True)
        assert w.clases == {"tema-oscuro", "tema-liquido", "vidrio-claro"}
        monkeypatch.setattr(fondo, "es_oscuro", lambda: None)
        css.sync_clase_oscuro(w, False, transparente=True)
        assert w.clases == {"tema-liquido-claro", "vidrio-denso"}
        # Con zonas que se comen las letras, los dos tapan más.
        monkeypatch.setattr(fondo, "es_oscuro", lambda: False)
        monkeypatch.setattr(fondo, "pide_firme", lambda blancas: True)
        css.sync_clase_oscuro(w, False, transparente=True)
        assert w.clases == {"tema-liquido-claro", "vidrio-denso"}
        css.sync_clase_oscuro(w, True, transparente=True)
        assert w.clases == {"tema-oscuro", "tema-liquido", "vidrio-firme"}
        css.sync_clase_oscuro(w, True, transparente=False)
        assert w.clases == {"tema-oscuro"}
        # En la ventana de la app el claro es claro siempre: con un fondo oscuro, vidrio más blanco.
        class App(Falsa):
            def has_css_class(self, c):
                return c == "flow-lexa"

        monkeypatch.setattr(fondo, "pide_firme", lambda blancas: False)
        for brillo, clases in ((True, {"tema-liquido-claro", "vidrio-denso"}), (False, {"tema-liquido-claro"})):
            monkeypatch.setattr(fondo, "es_oscuro", lambda b=brillo: b)
            app = App()
            css.sync_clase_oscuro(app, False, transparente=True)
            assert app.clases == clases
    finally:
        css.sync_clase_oscuro(w, False)
    assert css.aplicar_esquema(None, "oscuro") is True
    assert css.aplicar_esquema(None, "claro") is False


def test_textos_del_modo_transparente():
    assert textos.TRANSPARENTE and textos.TRANSPARENTE_DET
    assert "'TRANSPARENTE_DET'" in open(textos_en.__file__, encoding="utf-8").read()


def test_la_ventana_pide_el_blur_al_compositor():
    # Sin esto GTK 4.24+ registra la ventana sin zona de blur y Hyprland se lo apaga.
    assert "backdrop-filter: blur(" in css.CSS


def test_los_cuatro_modos_comparten_los_controles_finos():
    for modo in ("claro", "oscuro", "transp_oscuro", "transp_claro"):
        q, hoja = css._FINO[modo].get("raiz") or css._VIDRIO[modo]["raiz"], css._css_fino(modo)
        assert hoja.strip() in css.CSS
        assert f"{q} label {{ text-shadow: none; }}" in hoja
        for boton in ("button.boton-vidrio", "button.boton-principal", "dropdown.combo-vidrio > button"):
            assert f"{q} {boton}" in hoja   # ninguno queda afuera con el estilo viejo
        # Botones redondos, con el mismo borde de 1 px en los cuatro lados (nada de luz solo arriba).
        botones = css._css_botones(modo)
        assert botones in css.CSS and f"border-radius: {css.RADIO_B}px" in botones
        assert "inset 0 1px" not in botones and f"inset 0 0 0 1px {css._BOTON[modo]['borde']}" in botones


def test_cambiar_de_tema_repinta_los_dibujos():
    class Falso:
        def __init__(self, *hijos):
            self.hijos, self.sig, self.pintado = hijos, None, 0
            for a, b in zip(hijos, hijos[1:]):
                a.sig = b

        def queue_draw(self):
            self.pintado += 1

        def get_first_child(self):
            return self.hijos[0] if self.hijos else None

        def get_next_sibling(self):
            return self.sig

        def add_css_class(self, c):
            pass

        remove_css_class = add_css_class

    sw1, sw2 = Falso(), Falso()
    css.sync_clase_oscuro(Falso(Falso(sw1), sw2), True, transparente=True)
    css.sync_clase_oscuro(None, False)
    assert sw1.pintado == sw2.pintado == 1


def test_brillo_del_fondo(tmp_path, monkeypatch):
    monkeypatch.delenv("FLOW_LEXA_FONDO", raising=False)
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    assert fondo.ruta_fondo() is None and fondo.es_oscuro() is None
    conf = tmp_path / "state" / "noctalia" / "settings.toml"
    conf.parent.mkdir(parents=True)
    for gris, esperado in ((10, True), (200, False)):
        img = tmp_path / f"{gris}.ppm"
        img.write_bytes(b"P6 8 8 255\n" + bytes([gris]) * 192)
        conf.write_text(f'[wallpaper.last]\npath = "{img}"\n')
        assert fondo.ruta_fondo() == str(img)
        assert fondo.es_oscuro() is esperado
    conf.write_text('[wallpaper.last]\npath = "/no/existe.jpg"\n')
    assert fondo.es_oscuro() is None


def test_botones_de_ventana_solo_donde_hacen_falta():
    from flow_lexa.ventana import con_botones_de_ventana as con, disposicion_botones as orden
    for escritorio in ("GNOME", "ubuntu:GNOME", "KDE", "X-Cinnamon", "XFCE", ""):
        assert con({"XDG_CURRENT_DESKTOP": escritorio}) is True
    for escritorio in ("Hyprland", "sway", "i3", "niri"):
        assert con({"XDG_CURRENT_DESKTOP": escritorio}) is False
    assert con({"HYPRLAND_INSTANCE_SIGNATURE": "x"}) is False
    assert con({"HYPRLAND_INSTANCE_SIGNATURE": "x", "FLOW_LEXA_BOTONES_VENTANA": "1"}) is True
    assert orden("appmenu:close") == ":minimize,maximize,close"
    assert orden("close,minimize:") == "close,minimize,maximize:"
    assert orden(None) == ":minimize,maximize,close"


def test_boton_principal_se_lee_dentro_de_una_ventanita():
    """La letra negra de la ventanita le ganaba a la blanca del botón («Pegar» no se veía en claro transparente)."""
    raices = {v.get("raiz") or css._VIDRIO[m]["raiz"] for m, v in css._FINO.items()}
    assert len(raices) == 4
    for q in raices:
        for parte in (" {", " label {", ":hover {"):
            assert f"{q} dialog.alert sheet button.boton-principal{parte}" in css.CSS, (q, parte)


def test_los_graficos_no_pisan_funciones():
    """Dos funciones con el mismo nombre en dibujo.py: gana la última y el gráfico queda a medio dibujar."""
    import ast
    import inspect
    arbol = ast.parse(inspect.getsource(dibujo))
    nombres = [n.name for n in arbol.body if isinstance(n, ast.FunctionDef) and n.name != "_tinta"]
    assert len(nombres) == len(set(nombres))
    assert len(dibujo._lavanda()) == 3
