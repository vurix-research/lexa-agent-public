"""Aviso «¿La grabo?»: qué cuenta como llamada, cuándo se pregunta y que sin clic no se graba nunca.
Las salidas de pactl son inventadas (con la forma real de PipeWire); no se abre ningún micrófono."""
import inspect
import json

import pytest


@pytest.fixture(autouse=True)
def _aislar_home(tmp_path, monkeypatch):
    """Nunca tocar el HOME real, aunque la suite corra fuera del sandbox."""
    casa = tmp_path / "home"
    casa.mkdir(exist_ok=True)
    monkeypatch.setenv("HOME", str(casa))
    for var, sub in (("XDG_DATA_HOME", ".local/share"), ("XDG_CONFIG_HOME", ".config"),
                     ("XDG_CACHE_HOME", ".cache"), ("XDG_STATE_HOME", ".local/state"),
                     ("XDG_RUNTIME_DIR", "run")):
        ruta = casa / sub
        ruta.mkdir(parents=True, exist_ok=True)
        monkeypatch.setenv(var, str(ruta))

from flow_lexa import aviso_llamada as av
from flow_lexa import detector_llamadas as det
from flow_lexa import textos as tx

MIC, MIC_SIN_ECO, MONITOR = 63, 36, 61
FUENTES = [
    {"index": MIC, "name": "alsa_input.pci-0000_c4.HiFi__Mic__source", "properties": {"device.class": "sound"}},
    {"index": MIC_SIN_ECO, "name": "lexa_mic_sin_eco", "properties": {"node.virtual": "true"}},
    {"index": MONITOR, "name": "alsa_output.pci-0000_c4.HiFi__Speaker__sink.monitor",
     "properties": {"device.class": "monitor"}},
]


def _stream(nombre=None, binario=None, pid=None, fuente=MIC_SIN_ECO, corked=False, **extra):
    p = {"media.class": "Stream/Input/Audio"}
    if nombre is not None:
        p["application.name"] = nombre
    if binario is not None:
        p["application.process.binary"] = binario
    if pid is not None:
        p["application.process.id"] = str(pid)
    p.update({k.replace("_", "."): v for k, v in extra.items()})
    return {"index": 100 + len(p), "source": fuente, "corked": corked, "properties": p}


# Siempre abiertos en la compu de desarrollo: la cancelación de eco de Lexa. Sin nombre de app ni binario.
ECO = [
    {"index": 35, "source": MIC, "corked": False, "properties": {
        "node.name": "lexa_eco_captura", "node.link-group": "echo-cancel-1488-29", "node.virtual": "true",
        "media.name": "Echo-Cancel Capture", "media.class": "Stream/Input/Audio"}},
    {"index": 37, "source": MONITOR, "corked": False, "properties": {
        "node.name": "lexa_eco_referencia", "node.link-group": "echo-cancel-1488-29", "stream.monitor": "true",
        "stream.capture.sink": "true", "media.name": "Echo-Cancel Sink", "media.class": "Stream/Input/Audio"}},
]
NAVEGADOR = _stream("LibreWolf", "librewolf", 4001, media_name="AudioCallbackDriver")
CHROME = _stream("Google Chrome input", "chrome", 4002, media_name="RecordStream")
ZOOM = _stream("ZOOM VoiceEngine", "zoom", 4003)
DISCORD = _stream("WEBRTC VoiceEngine", "Discord", 4004)
# Así se ve hyprwhspr de verdad (visto con pactl mientras dictaba): sin binario ni proceso.
DICTADO = _stream("PipeWire ALSA [python3.14]", node_name="alsa_capture.python3.14", media_name="ALSA Capture")
DICTADO_CON_PID = _stream("PipeWire ALSA [python3.14]", "python3.14", 5001)
VOZ_PAREC = _stream("parec", "pacat", 5002, media_name="parec")            # voz-escucha, charla
VOZ_PWREC = _stream("pw-record", node_name="pw-record")                    # voz (tecla) y el grabador
GRABADOR_SISTEMA = _stream("pw-record", fuente=MONITOR, stream_capture_sink="true")
CMD = {4001: "/usr/lib/librewolf/librewolf", 4002: "/opt/google/chrome/chrome", 4003: "/opt/zoom/zoom",
       4004: "/opt/discord/Discord", 5001: "/usr/lib/hyprwhspr/venv/bin/python /usr/lib/hyprwhspr/lib/main.py",
       5002: "parec --format=s16le --rate=16000"}


def _apps(*salidas, **k):
    return det.apps_con_microfono(ECO + list(salidas), FUENTES, cmdline=lambda pid: CMD.get(int(pid), ""), **k)


def _claves(*salidas, **k):
    return sorted(a["clave"] for a in _apps(*salidas, **k))


class Reloj:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t

    def pasar(self, s):
        self.t += s


# ---- qué es una llamada ----------------------------------------------------------------------------

def test_solo_con_los_nodos_de_eco_no_hay_llamada():
    assert _apps() == []


def test_llamada_en_navegador():
    assert _apps(NAVEGADOR) == [{"clave": "librewolf", "nombre": "LibreWolf", "activa": True}]
    assert _apps(CHROME) == [{"clave": "chrome", "nombre": "Google Chrome", "activa": True}]


def test_llamada_en_app_nativa():
    assert _apps(ZOOM) == [{"clave": "zoom", "nombre": "Zoom", "activa": True}]
    assert _apps(DISCORD) == [{"clave": "discord", "nombre": "Discord", "activa": True}]
    # Una app que no está en la lista también cuenta, con el nombre que ella misma declara.
    assert _apps(_stream("Cool Call", "coolcall", 4009)) == [
        {"clave": "cool call", "nombre": "Cool Call", "activa": True}]


def test_el_microfono_fisico_o_el_virtual_sin_eco_valen_igual():
    assert _claves(_stream("Zoom", "zoom", 4003, fuente=MIC)) == ["zoom"]
    assert _claves(_stream("Zoom", "zoom", 4003, fuente=MIC_SIN_ECO)) == ["zoom"]


def test_el_dictado_no_es_una_llamada():
    assert _apps(DICTADO) == []
    assert _apps(DICTADO_CON_PID) == []
    # Una app hecha en Python que sí dice su nombre se sigue viendo.
    assert _claves(_stream("Mumble", "python3.14", 4010)) == ["mumble"]


def test_la_voz_de_lexa_no_es_una_llamada():
    assert _apps(VOZ_PAREC, VOZ_PWREC) == []
    script = _stream("PipeWire ALSA [python3.14]", "python3.14", 5003)
    assert det.apps_con_microfono([script], FUENTES,
                                  cmdline=lambda _p: "python3 /home/x/.local/bin/voz-modo-charla-vivo") == []


def test_el_propio_grabador_no_es_una_llamada():
    assert _apps(VOZ_PWREC, GRABADOR_SISTEMA) == []
    assert det.apps_con_microfono([_stream("Lexa", "python3.14", 7)], FUENTES,
                                  cmdline=lambda _p: "python3 /x/bin/flow-lexa grabar") == []


def test_stream_sin_nombre_de_app_se_ignora():
    assert _apps(_stream()) == []
    assert _apps(_stream(media_name="algo", node_name="nodo")) == []


def test_escuchar_el_parlante_o_medir_volumen_no_es_una_llamada():
    assert _apps(_stream("LibreWolf", "librewolf", 4001, fuente=MONITOR)) == []     # compartir audio, visualizador
    assert _apps(_stream("Mezclador", "mezclador", 1, media_name="Peak detect")) == []
    assert _apps(_stream("pavucontrol", "pavucontrol", 1)) == []
    assert _apps(_stream("OBS", "obs", 1)) == []


def test_dos_apps_a_la_vez_y_un_stream_en_pausa():
    assert _claves(NAVEGADOR, ZOOM, DICTADO) == ["librewolf", "zoom"]
    pausa = _stream("ZOOM VoiceEngine", "zoom", 4003, corked=True)
    assert _apps(pausa) == [{"clave": "zoom", "nombre": "Zoom", "activa": False}]


def test_leer_apps_con_pactl_inventado(tmp_path, monkeypatch):
    falso = tmp_path / "pactl"
    falso.write_text("#!/bin/sh\ncase \"$*\" in\n *source-outputs*) cat %s;;\n *sources*) cat %s;;\nesac\n"
                     % (tmp_path / "so.json", tmp_path / "s.json"))
    falso.chmod(0o755)
    (tmp_path / "so.json").write_text(json.dumps(ECO + [ZOOM, VOZ_PAREC]))
    (tmp_path / "s.json").write_text(json.dumps(FUENTES))
    monkeypatch.setenv("FLOW_LEXA_PACTL", str(falso))
    assert det.leer_apps() == [{"clave": "zoom", "nombre": "Zoom", "activa": True}]
    monkeypatch.setenv("FLOW_LEXA_PACTL", str(tmp_path / "no-existe"))
    assert det.leer_apps() is None          # sin sistema de audio a mano: no se sabe, no se pregunta


# ---- navegadores: reunión sí, dictado no -------------------------------------------------------------

CH = {"clave": "chrome", "nombre": "Google Chrome", "activa": True}
ZM = {"clave": "zoom", "nombre": "Zoom", "activa": True}


def _v(titulo, enfocada=True, clase="google-chrome"):
    return {"clase": clase, "titulo": titulo, "enfocada": enfocada}


def test_dictarle_a_claude_en_el_navegador_no_es_una_llamada():
    # Caso real: dictando en claude.ai con Chrome, sin audio saliendo.
    assert det.reuniones_web([CH], set(), [_v("New session - Claude - Google Chrome")]) == []
    assert det.reuniones_web([CH], set(), []) == []                 # sin títulos: sin audio no es llamada
    # Modo voz de Claude o ChatGPT: suena, pero la ventana enfocada es un chat de IA.
    assert det.reuniones_web([CH], {"chrome"}, [_v("ChatGPT - Google Chrome")]) == []


def test_reunion_en_el_navegador_si_pregunta():
    assert det.reuniones_web([CH], set(), [_v("Meet - abc-defg-hij - Google Chrome", enfocada=False)]) == [CH]
    for t in ("Microsoft Teams", "Zoom Meeting", "Discord | #general", "Slack | huddle", "Webex",
              "Jitsi Meet", "Skype", "Whereby"):
        assert det.reuniones_web([CH], set(), [_v(t + " - Google Chrome")]) == [CH], t
    # Otra plataforma cualquiera: el navegador toma el micrófono y suena la otra persona.
    assert det.reuniones_web([CH], {"chrome"}, [_v("Sala - Google Chrome")]) == [CH]
    assert det.reuniones_web([CH], {"chrome"}, []) == [CH]


def test_la_terminal_con_claude_no_cuenta_como_chat_de_ia_y_las_apps_nativas_pasan():
    vs = [_v("Claude Code", clase="kitty"), _v("Sala - Google Chrome", enfocada=False)]
    assert det.reuniones_web([CH], {"chrome"}, vs) == [CH]
    assert det.reuniones_web([ZM, CH], set(), [_v("Claude - Google Chrome")]) == [ZM]


def test_apps_reproduciendo():
    so = [{"corked": False, "properties": {"application.name": "Google Chrome", "application.process.binary": "chrome"}},
          {"corked": True, "properties": {"application.name": "Spotify", "application.process.binary": "spotify"}}]
    assert det.apps_reproduciendo(so) == {"chrome"}


# ---- cuándo se pregunta ----------------------------------------------------------------------------

def test_pregunta_una_vez_por_llamada_y_recien_a_los_segundos():
    r = Reloj()
    v = det.Vigia(reloj=r)
    zoom = _apps(ZOOM)
    assert v.paso(zoom) is None                     # recién aparece: puede ser una prueba de micrófono
    r.pasar(det.ARRANQUE_S)
    assert v.paso(zoom) == {"clave": "zoom", "nombre": "Zoom"}
    for _ in range(200):                            # diez minutos de llamada: no insiste
        r.pasar(3)
        assert v.paso(zoom) is None


def test_un_uso_fugaz_del_microfono_no_pregunta():
    r = Reloj()
    v = det.Vigia(reloj=r)
    assert v.paso(_apps(NAVEGADOR)) is None
    r.pasar(2)
    assert v.paso([]) is None
    r.pasar(det.FIN_S + 5)
    assert v.paso([]) is None and v.llamadas == {}


def test_corte_breve_no_vuelve_a_preguntar_y_una_llamada_nueva_si():
    r = Reloj()
    v = det.Vigia(reloj=r)
    zoom = _apps(ZOOM)
    v.paso(zoom)
    r.pasar(5)
    assert v.paso(zoom)
    r.pasar(3)
    assert v.paso([]) is None                       # silenció o cambió de micrófono
    r.pasar(40)
    assert v.paso(zoom) is None                     # vuelve: es la misma llamada
    r.pasar(3)
    assert v.paso(_apps(_stream("ZOOM VoiceEngine", "zoom", 4003, corked=True))) is None
    r.pasar(det.FIN_S + 10)                         # cortó de verdad
    assert v.paso([]) is None
    r.pasar(600)
    assert v.paso(zoom) is None
    r.pasar(5)
    assert v.paso(zoom) == {"clave": "zoom", "nombre": "Zoom"}      # otra llamada, otra pregunta


def test_reiniciar_el_dictado_o_la_voz_de_lexa_no_pregunta():
    """Otra sesión reinicia hyprwhspr, la escucha y voz-hablar: sus micrófonos aparecen y desaparecen de golpe."""
    r = Reloj()
    v = det.Vigia(reloj=r)
    escenas = [[DICTADO], [], [VOZ_PAREC, DICTADO], [VOZ_PWREC], [], [DICTADO_CON_PID, VOZ_PAREC, GRABADOR_SISTEMA]]
    for _ in range(20):
        for escena in escenas:
            assert v.paso(_apps(*escena)) is None
            r.pasar(3)
    assert v.llamadas == {}


def test_app_silenciada_no_pregunta():
    r = Reloj()
    v = det.Vigia(reloj=r)
    for _ in range(5):
        assert v.paso(_apps(ZOOM), mudas={"zoom"}) is None
        r.pasar(5)
    assert v.paso(_apps(ZOOM, NAVEGADOR), mudas={"zoom"}) is None
    r.pasar(5)
    assert v.paso(_apps(ZOOM, NAVEGADOR), mudas={"zoom"})["clave"] == "librewolf"


def test_dos_apps_a_la_vez_un_solo_aviso():
    r = Reloj()
    v = det.Vigia(reloj=r)
    dos = _apps(ZOOM, NAVEGADOR)
    v.paso(dos)
    r.pasar(5)
    assert v.paso(dos) is not None
    r.pasar(3)
    assert v.paso(dos, aviso_abierto=True) is None
    r.pasar(3)
    assert v.paso(dos) is None                      # la segunda quedó cubierta por el mismo aviso


def test_si_ya_se_esta_grabando_no_pregunta():
    r = Reloj()
    v = det.Vigia(reloj=r)
    v.paso(_apps(ZOOM), grabando=True)
    r.pasar(5)
    assert v.paso(_apps(ZOOM), grabando=True) is None
    r.pasar(5)
    assert v.paso(_apps(ZOOM), grabando=False) is None       # terminó de grabar en la misma llamada: no molesta


# ---- sin clic no se graba nunca ---------------------------------------------------------------------

class _Proc:
    def __init__(self, salida=None, codigo=0):
        self._salida, self.returncode, self.terminado = salida, codigo, False

        class _S:
            def read(s):
                return salida or ""
        self.stdout = _S()

    def poll(self):
        return None if self._salida is None and not self.terminado else self.returncode

    def terminate(self):
        self.terminado = True


def _detector(monkeypatch, tmp_path, respuestas, apps):
    monkeypatch.setenv("FLOW_LEXA_TEST", "1")
    monkeypatch.setenv("FLOW_LEXA_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("FLOW_LEXA_AVISO_LLAMADA", raising=False)
    r = Reloj()
    grabadas, avisos = [], []

    def lanzar(app):
        avisos.append(app)
        return respuestas.pop(0)

    d = det.Detector(leer=lambda: apps[0], lanzar_aviso=lanzar, grabar=lambda: grabadas.append(1),
                     grabando=lambda: False, reloj=r)
    return d, r, grabadas, avisos


@pytest.mark.parametrize("salida,codigo", [
    ("no\n", 0), ("", 0), ("silenciar\n", 0), ("grabar\n", 1), ("GRABAR YA\n", 0), ("si\n", 0),
    ("grabar\nno\n", 0), ("Traceback...\n", 1), (None, 0),
])
def test_sin_clic_en_grabar_no_se_graba(monkeypatch, tmp_path, salida, codigo):
    apps = [_apps(ZOOM)]
    d, r, grabadas, avisos = _detector(monkeypatch, tmp_path, [_Proc(salida, codigo)], apps)
    d.tick()
    for _ in range(100):
        r.pasar(3)
        d.tick()
    assert len(avisos) == 1 and grabadas == [] and d.grabaciones == 0


def test_solo_el_clic_en_grabar_arranca_y_una_sola_vez(monkeypatch, tmp_path):
    apps = [_apps(ZOOM)]
    d, r, grabadas, avisos = _detector(monkeypatch, tmp_path, [_Proc("grabar\n", 0)], apps)
    d.tick()
    for _ in range(50):
        r.pasar(3)
        d.tick()
    assert avisos == [{"clave": "zoom", "nombre": "Zoom"}] and grabadas == [1]


def test_no_preguntar_mas_se_guarda_y_se_puede_deshacer(monkeypatch, tmp_path):
    apps = [_apps(ZOOM)]
    d, r, grabadas, avisos = _detector(monkeypatch, tmp_path, [_Proc("silenciar\n", 0)], apps)
    for _ in range(4):
        d.tick()
        r.pasar(3)
    assert det.silenciadas() == [{"clave": "zoom", "nombre": "Zoom"}] and grabadas == []
    r.pasar(det.FIN_S * 3)
    apps[0] = []
    d.tick()
    apps[0] = _apps(ZOOM)
    for _ in range(5):
        r.pasar(3)
        d.tick()
    assert len(avisos) == 1                         # llamada nueva de Zoom: ya no pregunta
    assert det.volver_a_preguntar("zoom") == [] and det.silenciadas() == []


def test_apagado_del_todo_no_mira_ni_pregunta(monkeypatch, tmp_path):
    apps = [_apps(ZOOM)]
    d, r, grabadas, avisos = _detector(monkeypatch, tmp_path, [], apps)
    from flow_lexa import ajustes
    ajustes.guardar("aviso_llamada", "0")
    assert not det.activo()
    leidas = []
    d._leer = lambda: leidas.append(1) or apps[0]
    for _ in range(10):
        d.tick()
        r.pasar(3)
    assert avisos == [] and grabadas == [] and leidas == []
    ajustes.guardar("aviso_llamada", "1")
    assert det.activo()


def test_si_corta_antes_de_contestar_el_aviso_se_cierra_y_no_graba(monkeypatch, tmp_path):
    apps = [_apps(ZOOM)]
    p = _Proc(None)
    d, r, grabadas, avisos = _detector(monkeypatch, tmp_path, [p], apps)
    d.tick()
    r.pasar(5)
    d.tick()
    assert d._proc is p
    apps[0] = []
    r.pasar(det.INTERVALO_S * 4)
    d.tick()
    assert p.terminado and d._proc is None and grabadas == []


def test_en_pruebas_el_hilo_no_arranca_y_el_grabador_sigue_sin_arrancar_solo(monkeypatch):
    monkeypatch.setenv("FLOW_LEXA_TEST", "1")
    monkeypatch.delenv("FLOW_LEXA_DETECTOR", raising=False)
    assert det.arrancar() is None
    # El único camino del detector al grabador pasa por la respuesta «grabar» del aviso.
    fuente = inspect.getsource(det)
    assert fuente.count("self._grabar()") == 1 and 'if r == "grabar":' in fuente
    assert "grabar" not in inspect.getsource(det.Vigia)
    from flow_lexa import grabador
    assert "NUNCA arranca solo" in grabador.__doc__


# ---- el aviso ---------------------------------------------------------------------------------------

def test_textos_y_acciones_del_aviso():
    t = av.textos_aviso("Zoom")
    assert t["titulo"] == tx.AVISO_LLAMADA_TIT and "Zoom" in t["detalle"] and "Zoom" in t["silenciar"]
    assert av.acciones_notificacion("Zoom")[::2] == ["grabar", "no", "silenciar"]
    assert av.respuesta_de_accion("grabar") == "grabar"
    assert av.respuesta_de_accion("silenciar") == "silenciar"
    for otra in ("default", "no", "", None, "cerrar"):       # tocar el cuerpo del aviso no graba
        assert av.respuesta_de_accion(otra) == "no"


def test_modo_del_aviso_segun_el_escritorio():
    assert av.elegir_modo(True, True, "") == "capa"                 # Hyprland, KDE, sway, labwc
    assert av.elegir_modo(False, True, "") == "notificacion"        # GNOME: sin layer-shell
    assert av.elegir_modo(False, False, "") == "ventana"            # ni una cosa ni la otra
    assert av.elegir_modo(False, True, "capa") == "notificacion"    # pedir capa donde no hay no rompe
    assert av.elegir_modo(True, False, "ventana") == "ventana"


def test_el_subcomando_en_prueba_contesta_sin_pantalla(monkeypatch, capsys):
    monkeypatch.setenv("FLOW_LEXA_TEST", "1")
    for pedido, sale in (("grabar", "grabar"), ("silenciar", "silenciar"), ("no", "no"), ("cualquiera", "no")):
        monkeypatch.setenv("FLOW_LEXA_AVISO_PRUEBA", pedido)
        assert av.cmd_aviso_llamada(["--app", "Zoom", "--clave", "zoom"]) == 0
        assert capsys.readouterr().out.strip() == sale


def test_textos_en_los_dos_idiomas_y_estilo_en_los_cuatro_modos():
    from flow_lexa import css, textos_en
    for k in ("AVISO_LLAMADA_TIT", "AVISO_LLAMADA_DET", "AVISO_LLAMADA_GRABAR", "AVISO_LLAMADA_NO",
              "AVISO_LLAMADA_SILENCIAR", "AVISO_LLAMADA_SW", "AVISO_LLAMADA_SW_DET", "AVISO_LLAMADA_VOLVER"):
        assert getattr(tx, k) and textos_en.EN[k]
    for modo in ("tema-oscuro", "tema-liquido", "tema-liquido-claro"):
        assert f"window.flow-pildora.{modo} button.enlace-aviso" in css.CSS_AVISO_LLAMADA
    assert "box.pildora.aviso-llamada" in css.CSS_AVISO_LLAMADA


def test_una_serie_con_el_microfono_tomado_no_es_una_llamada():
    # Caso real (2026-12-22): Netflix en Chrome, y Chrome con el micrófono abierto.
    for t in ("Netflix", "(3) Un video - YouTube", "Prime Video", "Disney+", "Twitch"):
        assert det.reuniones_web([CH], {"chrome"}, [_v(t + " - Google Chrome")]) == [], t
    # Con una reunión abierta al lado, sí se pregunta. Y una app nativa pasa igual.
    vs = [_v("Netflix - Google Chrome"), _v("Meet - abc-defg-hij - Google Chrome", enfocada=False)]
    assert det.reuniones_web([CH], {"chrome"}, vs) == [CH]
    assert det.reuniones_web([ZM], set(), [_v("Netflix - Google Chrome")]) == [ZM]


def test_cancelar_manda_a_la_papelera_y_no_procesa(monkeypatch, tmp_path):
    from flow_lexa import grabador, llamadas
    monkeypatch.setattr(grabador, "stop_path", lambda: tmp_path / "detener")
    monkeypatch.setattr(grabador, "leer_pid", lambda: None)
    monkeypatch.setattr(grabador, "esta_grabando", lambda: False)
    grabador.pedir_detener()
    assert not grabador._hay_cancelar()
    grabador.pedir_detener(cancelar=True)
    assert grabador._hay_cancelar() and grabador._hay_stop()
    hecho = []
    monkeypatch.setattr(llamadas, "guardar", lambda **k: hecho.append(k["titulo"]) or 7)
    monkeypatch.setattr(llamadas, "borrar", lambda lid: hecho.append(lid))
    monkeypatch.setattr(grabador, "aviso_breve", lambda t: None)
    grabador._descartar({"inicio_iso": "2026-12-22T22:31:46", "duracion": 3.2, "yo": "a", "otra": "b"})
    assert hecho == [grabador.tx.GRAB_CANCELADA, 7]
    fuente = inspect.getsource(grabador.grabar)
    assert fuente.index("_hay_cancelar()") < fuente.index("_procesar(sesion)")
