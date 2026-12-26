"""Instalación guiada: qué falta, con qué comando, y que nada corra sin aceptar."""
import os
import subprocess
import tempfile
import time
from pathlib import Path

from tests.test_arreglar import Run
from tests.test_botones import _botones, _walk
from tests.test_fase2 import _entorno


def _w(*hay):
    return lambda n: f"/usr/bin/{n}" if n in hay else None


def test_pendiente_por_caso():
    from flow_lexa import instalar
    sin_unidad = Run(rcs={"systemctl --user cat": 1})
    p = instalar.pendiente("hyprwhspr", which=_w("pacman", "yay"), run=sin_unidad, repo_fn=lambda: None)
    assert p["comando"] == "yay -S hyprwhspr" and p["sigue"]
    p = instalar.pendiente("hyprwhspr", which=_w("pacman"), run=sin_unidad, repo_fn=lambda: None)
    assert p["comando"] is None and p["url"] == instalar.URL_DICTADO     # Arch sin paru ni yay
    p = instalar.pendiente("hyprwhspr", which=_w("hyprwhspr"), run=sin_unidad, repo_fn=lambda: None)
    assert p["comando"] == "hyprwhspr setup"
    assert instalar.pendiente("hyprwhspr", which=_w("hyprwhspr"), run=Run(), repo_fn=lambda: None) is None
    p = instalar.pendiente("ydotool", which=_w("apt-get"))
    assert p["comando"] == "sudo apt install -y ydotool"
    p = instalar.pendiente("ydotool", which=_w("ydotool"), grupos_fn=lambda: {"wheel"}, uinput_fn=lambda: False)
    assert "70-lexa-uinput.rules" in p["comando"] and p["sigue"] and p["boton"]
    assert "usermod" not in p["comando"]     # el grupo input deja leer el teclado
    # con acceso a uinput (la regla del dictado ya lo da) no se pide nada
    assert instalar.pendiente("ydotool", which=_w("ydotool"), grupos_fn=lambda: set(), uinput_fn=lambda: True) is None
    assert instalar.pendiente("ydotool", which=_w("ydotool"), grupos_fn=lambda: {"input"}, uinput_fn=lambda: False) is None
    assert instalar.pendiente("piper", repo_fn=lambda: None) is None
    assert instalar.pendiente("microfono") is None


def test_dictado_con_el_instalador_de_lexa_sin_terminal(tmp_path):
    """hyprwhspr pregunta en inglés («Select backend»): el instalador de Lexa contesta solo, con ventanas."""
    from flow_lexa import instalar
    sin_unidad = Run(rcs={"systemctl --user cat": 1})
    (tmp_path / "con espacio").mkdir()
    guion = tmp_path / "con espacio" / "instalar-lexa"
    guion.write_text('[ "$LEXA_SOLO_DICTADO" = 1 ] || exit 3\nexit ${PRUEBA_RC:-0}\n')
    for hay in (("apt-get", "wget"), ("pacman",), ("hyprwhspr",)):      # falta todo, Arch sin AUR, falta el setup
        p = instalar.pendiente("hyprwhspr", which=_w(*hay), run=sin_unidad, repo_fn=lambda: guion.parent)
        assert p["ventanas"] and p["sigue"] and "LEXA_SOLO_DICTADO=1" in p["comando"]
    ab = instalar.abrir(p["comando"], which=_w(), popen=subprocess.Popen, ventanas=True)   # no necesita terminal
    assert instalar.esperar(ab, tope_s=10, paso_s=0.05) is True
    ab = instalar.abrir("PRUEBA_RC=130 " + p["comando"], popen=subprocess.Popen, ventanas=True)    # canceló
    assert instalar.esperar(ab, tope_s=10, paso_s=0.05) is False


def test_abrir_corre_y_devuelve_el_resultado():
    from flow_lexa import instalar
    assert instalar.abrir("true") is None                                # en pruebas no abre nada real
    assert instalar.abrir("true", which=_w(), popen=lambda *a, **k: 1 / 0) is None      # sin terminal

    def popen(cmd, **k):        # corre el guion sin la terminal
        assert cmd[0] == "kitty"
        return subprocess.Popen(cmd[1:], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
    for cmd, esperado in (("true", True), ("false", False)):
        ab = instalar.abrir(cmd, which=_w("kitty"), popen=popen)
        assert instalar.esperar(ab, tope_s=10, paso_s=0.05) is esperado
        assert not ab[1].parent.exists()

    class Cerrada:
        def poll(self):
            return 0
    res = Path(tempfile.mkdtemp()) / "rc"
    assert instalar.esperar((Cerrada(), res), tope_s=5, gracia_s=0.1, paso_s=0.05) is None


def test_textos_de_pantalla_sin_comandos():
    from flow_lexa import textos as tx
    for k in dir(tx):
        if not k.startswith(("SIST_", "SISTEMA_", "ARR_", "DICTADO_HW", "PARA_PARAR", "AVISO_PILDORA", "ERR_MODELO")):
            continue
        if k.startswith("SIST_CMD") or k == "ARR_HW_NO_INSTALADO":      # los usa `lexa doctor`, en la terminal
            continue
        for mal in ("sudo", "systemctl", "journalctl", "flow-lexa ", "lexa doctor", "PATH", "venv"):
            assert mal not in str(getattr(tx, k)), (k, mal)


def test_boton_arreglar_ofrece_instalar(monkeypatch):
    import gi
    import pytest
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gdk, GLib
    Adw.init()
    if Gdk.Display.get_default() is None:
        pytest.skip("sin pantalla")
    from flow_lexa import arreglar, estado_sistema, instalar, textos as tx
    from flow_lexa.ventana import Ventana

    abiertas, avisos, corridos, errores, res = [], [], [], [], {}
    falta = {"id": "ydotool", "titulo": "T", "detalle": "D", "comando": "cmd-falso", "url": None, "sigue": True}
    filas = [{"id": i, "nombre": i, "detalle": "x", "estado": estado_sistema.AVISO, "arreglo": a, "auto": bool(a),
              "comando": "algo"} for i, a in (("ydotool", "ydotool"), ("atajos", None), ("gcal", None))]
    monkeypatch.setattr(estado_sistema, "chequear_todo", lambda *a: filas)
    monkeypatch.setattr(arreglar, "ejecutar", lambda i: corridos.append(i) or (len(corridos) > 1, "msg"))
    monkeypatch.setattr(instalar, "pendiente", lambda i: falta)
    monkeypatch.setattr(instalar, "abrir", lambda c: abiertas.append(c) or ("p", "r"))
    monkeypatch.setattr(instalar, "esperar", lambda a: True)
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        os.environ["FLOW_LEXA_ARRANQUE"] = "0"
        app = Adw.Application(application_id="ar.lexa.flow.instalar")

        def act(_app):
            try:
                win = Ventana(app)
                win.present()
                win.aviso = lambda msg, **k: avisos.append((msg, bool(k.get("check"))))
                dialogos = []
                real = win._dialogo_instalar
                win._dialogo_instalar = lambda f, fin: dialogos.append(real(f, fin)) or dialogos[-1]

                def hasta(cond):
                    fin = time.monotonic() + 5
                    while not cond() and time.monotonic() < fin:
                        GLib.MainContext.default().iteration(False)
                card = win._tarjeta_estado_sistema()
                res["botones"] = [b.get_label() for b in _botones(card)]
                next(b for b in _botones(card) if b.get_label() == tx.ARREGLAR).emit("clicked")
                hasta(lambda: dialogos)
                res["antes"] = list(abiertas)          # con el cartel a la vista todavía no corrió nada
                win._instalar_en_ventana(falta, lambda: None)
                hasta(lambda: len(corridos) > 1 and ("msg", True) in avisos)
                for paso in range(8):                  # la guía entera se arma sin errores
                    win._abrir_arranque()
                    win._arranque_paso = paso
                    win._pintar_arranque()
                win._dialogo_atajo_manual()
            except Exception as e:
                errores.append(repr(e))
            app.quit()

        app.connect("activate", act)
        app.run([])
    assert not errores, errores
    assert res["botones"] == [tx.ARREGLAR, tx.COMO_ARREGLAR, tx.CAL_WIZ_CONECTAR]
    assert res["antes"] == [] and abiertas == ["cmd-falso"]
    assert corridos == ["ydotool", "ydotool"]           # al terminar de instalar, sigue sola
    assert ("msg", True) in avisos


def test_fondo_solido_sin_hyprland():
    from flow_lexa import css
    from flow_lexa.ventana import fondo_solido
    assert fondo_solido({"XDG_CURRENT_DESKTOP": "ubuntu:GNOME"})
    assert not fondo_solido({"HYPRLAND_INSTANCE_SIGNATURE": "x"})
    assert "fondo-solido:not(.tema-liquido)" in css._css_ventana()     # el tema transparente sigue transparente


def test_falta_el_agente_de_voz(tmp=None):
    """Sin `voz` (instalación lite): con el repo a mano corre su instalador; sin repo, manda a la página."""
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "voice").mkdir()
        for n in ("install.sh", "voice/install.sh"):
            (Path(d) / n).write_text("#!/bin/sh\n")
        p = instalar.pendiente("voz", repo_fn=lambda: d)
        assert p["comando"] == f"bash {d}/install.sh" and not p["url"] and not p["sigue"]
        assert p["titulo"] == tx.INST_LEXA_VOZ
    p = instalar.pendiente("voz", repo_fn=lambda: None)
    assert p["url"] == instalar.URL_LEXA and not p["comando"]
