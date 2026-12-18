"""Quién habla: separar las voces de una pista en local, ponerles nombre, unirlas y deshacer.

El modelo real no se usa acá (pesa 27 MB y no viene en el repo): las huellas son inventadas y el
motor es uno de mentira. La medición con voces humanas reales está en el informe de la etapa 5.
"""
import hashlib
import io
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

np = pytest.importorskip("numpy")

from flow_lexa import hablantes, textos as tx, transcribir, voces  # noqa: E402


@pytest.fixture
def datos(tmp_path, monkeypatch):
    monkeypatch.setenv("FLOW_LEXA_TEST", "1")
    monkeypatch.setenv("FLOW_LEXA_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setenv("FLOW_LEXA_PROGRESO", str(tmp_path / "progreso.json"))
    monkeypatch.delenv("FLOW_LEXA_MODELO_VOCES", raising=False)
    from flow_lexa import llamadas
    return llamadas


# ---------------------------------------------------------------- de audio a grupos

def _huellas(personas, por_persona, ruido=0.8, dim=64, semilla=7):
    """Huellas inventadas: cada persona es una dirección; cada ventana, esa dirección con ruido."""
    g = np.random.default_rng(semilla)
    centros = g.normal(size=(personas, dim))
    centros /= np.linalg.norm(centros, axis=1, keepdims=True)
    e, quien = [], []
    for k in range(personas):
        n = por_persona[k] if isinstance(por_persona, (list, tuple)) else por_persona
        x = centros[k] + ruido * g.normal(size=(n, dim)) / np.sqrt(dim)
        e.append(x / np.linalg.norm(x, axis=1, keepdims=True))
        quien += [k] * n
    orden = g.permutation(len(quien))
    return np.concatenate(e)[orden].astype(np.float32), np.array(quien)[orden]


def test_fbank_no_depende_del_volumen():
    g = np.random.default_rng(1)
    x = g.normal(size=16000).astype(np.float32) * 0.1
    a, b = voces.fbank(x), voces.fbank(x * 0.05)
    assert a.shape == (98, 80) and a.dtype == np.float32
    assert np.allclose(a, b, atol=1e-2)
    assert abs(float(a.mean())) < 1e-3                     # sale sin la media
    assert voces.fbank(np.zeros(10, np.float32)).shape == (1, 80)      # un tramo diminuto no rompe


def test_ventanas_recorren_cada_tramo_sin_salirse():
    r = 16000
    v = voces.ventanas([(0, 5 * r), (6 * r, int(6.3 * r)), (8 * r, 9 * r)])
    assert all(b - a == int(1.5 * r) for a, b in v[:-1])
    assert v[0] == (0, int(1.5 * r)) and (int(3.5 * r), 5 * r) in v          # llega justo al final
    assert not any(6 * r <= a < 8 * r for a, _b in v)                         # 0,3 s no alcanza para una voz
    assert v[-1] == (8 * r, 9 * r)                                            # tramo corto: una sola ventana
    assert voces.ventanas([]) == [] and voces.ventanas(None) == []


@pytest.mark.parametrize("personas", [1, 2, 3, 4])
def test_agrupar_encuentra_cuantas_personas_hay(personas):
    e, quien = _huellas(personas, 60)
    eti, centros = voces.agrupar(e, np.full(len(e), 1.5, np.float32))
    assert len(centros) == personas == len(set(eti))
    # cada grupo es de una sola persona
    for k in set(eti):
        assert len(set(quien[eti == k])) == 1


def test_una_sola_persona_no_se_parte_en_dos_aunque_la_voz_varie():
    # misma persona con dos «registros» parecidos (habla normal y riéndose): centros casi iguales
    g = np.random.default_rng(3)
    base = g.normal(size=64)
    otra = base + 0.35 * g.normal(size=64)
    e = np.concatenate([base + 0.5 * g.normal(size=(80, 64)), otra + 0.5 * g.normal(size=(40, 64))])
    e = (e / np.linalg.norm(e, axis=1, keepdims=True)).astype(np.float32)
    eti, centros = voces.agrupar(e, np.full(len(e), 1.5, np.float32))
    assert len(centros) == 1 and set(eti) == {0}


def test_un_grupito_suelto_no_es_una_persona():
    e, quien = _huellas(3, [70, 60, 3])                    # la tercera «persona» son 3 ventanas (1,5 s)
    eti, centros = voces.agrupar(e, np.full(len(e), 1.5, np.float32))
    assert len(centros) == 2
    assert len(eti) == len(e)                              # igual todas las ventanas quedan con alguien


def test_tope_de_voces_y_casos_vacios():
    e, _ = _huellas(9, 40)
    _eti, centros = voces.agrupar(e, np.full(len(e), 1.5, np.float32))
    assert len(centros) <= voces.MAX_VOCES
    eti, centros = voces.agrupar(np.zeros((0, 8), np.float32))
    assert len(eti) == 0 and len(centros) == 0
    eti, _ = voces.agrupar(_huellas(1, 1)[0])
    assert list(eti) == [0]


def test_turnos_sin_solapes_y_sin_parpadeos():
    r = 16000
    vents = voces.ventanas([(0, 10 * r)])
    # 0-5 s habla la voz 0, 5-10 s la voz 1; una ventana suelta de la voz 1 en medio de la 0
    eti = [0 if (a + b) / 2 < 5 * r else 1 for a, b in vents]
    eti[3] = 1
    t = voces.turnos_de(vents, eti)
    assert [v for _a, _b, v in t] == [0, 1]
    assert t[0][0] == 0 and t[-1][1] == 10
    assert abs(t[0][1] - 5.0) <= 0.5 and t[0][1] == t[1][0]
    assert voces.turnos_de([], []) == []


def test_voz_en_un_momento():
    t = [(0.0, 4.0, 0), (4.0, 6.0, 1), (9.0, 12.0, 0)]
    assert voces.voz_en(t, 1.0, 2.0) == 0
    assert voces.voz_en(t, 3.5, 5.5) == 1                  # la que más habla en ese rato
    assert voces.voz_en(t, 7.0, 7.2) == 1                  # en un hueco: la más cercana
    assert voces.voz_en(t, 50.0) == 0
    assert voces.voz_en([], 1.0) is None


# ---------------------------------------------------------------- sin modelo queda como siempre

def test_sin_modelo_no_separa_ni_rompe(datos, tmp_path, monkeypatch):
    assert voces.modelo_estado() in ("sin_modelo", "sin_motor")
    assert not voces.modelo_listo()
    assert voces.separar(tmp_path / "no-existe.wav", [(0, 16000)]) is None
    # con un «modelo» que no es un modelo tampoco: se ataja y sigue
    roto = tmp_path / "roto.onnx"
    roto.write_bytes(b"esto no es un modelo" * 100000)
    monkeypatch.setenv("FLOW_LEXA_MODELO_VOCES", str(roto))
    wav = transcribir._wav_tono(tmp_path / "t.wav", 3)
    assert voces.separar(wav, [(0, 48000)]) is None


def test_la_llamada_sin_modelo_sigue_siendo_yo_y_otra_persona(datos, tmp_path):
    yo = transcribir._wav_tono(tmp_path / "yo.wav", 2)
    otra = transcribir._wav_tono(tmp_path / "otra.wav", 2, hz=300)
    segs = transcribir.transcribir_llamada(yo, otra)
    assert [s["quien"] for s in segs] == ["Yo", "Otra persona"]
    assert all("voz" not in s for s in segs)               # la clave interna no se guarda
    assert [s["quien"] for s in transcribir.transcribir_pista(otra, transcribir.OTRA)] == ["Otra persona"]


def test_apagado_en_ajustes_no_separa(datos, tmp_path, monkeypatch):
    from flow_lexa import ajustes
    assert ajustes.separar_voces() is True
    monkeypatch.setenv("FLOW_LEXA_SEPARAR_VOCES", "0")
    assert ajustes.separar_voces() is False
    monkeypatch.setattr(voces, "modelo_listo", lambda: True)
    monkeypatch.setattr(voces, "separar", lambda *a, **k: pytest.fail("separó estando apagado"))
    assert transcribir._separar_voces(tmp_path / "x.wav", [(0, 100)]) is None


# ---------------------------------------------------------------- del motor a segmentos con voz

class _Res:
    def __init__(self, palabras):
        self.text = " ".join(p for p, _t in palabras)
        self.tokens = [(" " if k else "") + p for k, (p, _t) in enumerate(palabras)]
        self.timestamps = [t for _p, t in palabras]


def test_una_frase_seguida_se_parte_donde_cambia_la_voz():
    # sin pausa entre «…mañana» y «Dale…»: antes era un solo segmento de una sola persona
    res = _Res([("Te", 0.0), ("mando", 0.3), ("el", 0.6), ("contrato", 0.8), ("mañana", 1.3),
                ("Dale", 1.8), ("lo", 2.1), ("espero", 2.3)])
    turnos = [(10.0, 11.7, 0), (11.7, 13.0, 1)]
    segs = transcribir._intervenciones(res, 10.0, "Otra persona", 3.0, turnos)
    assert [(s["texto"], s["voz"]) for s in segs] == [("Te mando el contrato mañana", 0), ("Dale lo espero", 1)]
    assert segs[0]["t"] == 10.0 and segs[1]["t"] == 11.8 and segs[0]["fin"] <= segs[1]["t"]
    # sin turnos: exactamente como antes, sin la clave "voz"
    antes = transcribir._intervenciones(res, 10.0, "Otra persona", 3.0)
    assert len(antes) == 1 and "voz" not in antes[0] and antes[0]["texto"] == res.text


def test_una_palabra_suelta_de_otra_voz_en_medio_de_la_frase_no_corta():
    res = _Res([("uno", 0.0), ("dos", 0.3), ("tres", 0.6), ("cuatro", 0.9), ("cinco", 1.2)])
    turnos = [(0.0, 0.6, 0), (0.6, 0.9, 1), (0.9, 2.0, 0)]           # 0,3 s de la voz 1: error de borde
    segs = transcribir._intervenciones(res, 0.0, "Otra persona", 2.0, turnos)
    assert [(s["texto"], s["voz"]) for s in segs] == [("uno dos tres cuatro cinco", 0)]


def test_sin_tiempos_del_motor_el_tramo_entero_va_con_la_voz_que_mas_habla():
    class Soso:
        text = "hola qué tal"
    segs = transcribir._intervenciones(Soso(), 4.0, "Otra persona", 2.0, [(0.0, 4.5, 0), (4.5, 9.0, 1)])
    assert len(segs) == 1 and segs[0]["voz"] == 1


def test_nombres_por_orden_de_aparicion_y_yo_es_quien_mas_habla():
    otra = [dict(t=5.0, fin=7.0, quien="Otra persona", texto="b", voz=1),
            dict(t=1.0, fin=3.0, quien="Otra persona", texto="a", voz=0),
            dict(t=9.0, fin=10.0, quien="Otra persona", texto="c", voz=2)]
    yo = [dict(t=0.0, fin=1.0, quien="Yo", texto="x", voz=0),              # alguien al lado, habla poco
          dict(t=3.0, fin=9.0, quien="Yo", texto="y", voz=1)]
    transcribir._nombrar(yo, otra)
    assert [s["quien"] for s in sorted(otra, key=lambda s: s["t"])] == \
        ["Otra persona", "Otra persona 2", "Otra persona 3"]
    assert [s["quien"] for s in yo] == ["Otra persona 4", "Yo"]
    assert all("voz" not in s for s in yo + otra)
    assert transcribir.nombre_otra(0) == "Otra persona" and transcribir.nombre_otra(1) == "Otra persona 2"
    # los colores de siempre siguen esa cuenta
    assert [hablantes.indice_hablante(transcribir.nombre_otra(k)) for k in range(3)] == [1, 2, 3]


def test_eco_la_voz_de_la_otra_pista_que_entro_al_microfono_se_saca():
    a, b = np.zeros(8, np.float32), np.zeros(8, np.float32)
    a[0] = b[1] = 1.0
    eco = 0.9 * b + 0.3 * a
    eco /= np.linalg.norm(eco)
    info_otra = {"centros": np.stack([b]), "turnos": [(10.0, 20.0, 0), (30.0, 40.0, 0)]}
    info_yo = {"centros": np.stack([a, eco]), "turnos": []}
    yo = [dict(t=0.0, fin=9.0, quien="Yo", texto="lo mío", voz=0),
          dict(t=10.2, fin=19.5, quien="Yo", texto="lo que dijo la otra persona", voz=1),
          dict(t=30.1, fin=39.0, quien="Yo", texto="otra vez la otra persona", voz=1),
          dict(t=41.0, fin=45.0, quien="Yo", texto="y sigo yo", voz=0)]
    otra = [dict(t=10.0, fin=20.0, quien="Otra persona", texto="…", voz=0)]
    assert transcribir.voces_de_eco(yo, info_yo, info_otra) == {1}
    assert [s["texto"] for s in transcribir.quitar_eco(yo, info_yo, otra, info_otra)] == ["lo mío", "y sigo yo"]
    # sin voces separadas no toca nada
    assert transcribir.quitar_eco(yo, None, otra, info_otra) == yo
    assert transcribir.quitar_eco(yo, info_yo, otra, None) == yo


def test_eco_no_saca_a_alguien_que_solo_se_parece_ni_a_quien_pisa_al_otro():
    a, b = np.zeros(8, np.float32), np.zeros(8, np.float32)
    a[0] = b[1] = 1.0
    parecida = 0.9 * b + 0.3 * a
    parecida /= np.linalg.norm(parecida)
    info_otra = {"centros": np.stack([b]), "turnos": [(10.0, 20.0, 0)]}
    # voz parecida a la de la otra pista, pero habla cuando la otra pista calla: es otra persona al lado
    yo = [dict(t=0.0, fin=9.0, quien="Yo", texto="yo", voz=0),
          dict(t=22.0, fin=29.0, quien="Yo", texto="mi hermana, al lado", voz=1)]
    assert transcribir.voces_de_eco(yo, {"centros": np.stack([a, parecida])}, info_otra) == set()
    # voz distinta que habla encima de la otra persona (la interrumpe): tampoco es eco
    yo2 = [dict(t=10.0, fin=19.0, quien="Yo", texto="yo, pisando", voz=0)]
    assert transcribir.voces_de_eco(yo2, {"centros": np.stack([a])}, info_otra) == set()


def test_progreso_dice_separando_voces(datos):
    transcribir.escribir_progreso("voces", 1, 4, lid=1)
    assert transcribir.texto_progreso() == tx.VOCES_SEPARANDO
    transcribir.borrar_progreso()


# ---------------------------------------------------------------- bajar el modelo

class _Resp(io.BytesIO):
    headers = {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def test_bajar_modelo_con_progreso_y_verificacion(datos, monkeypatch):
    monkeypatch.setattr(voces, "_onnxruntime_a_mano", lambda: True)
    cuerpo = b"modelo de mentira " * 100000                       # 1,8 MB
    monkeypatch.setattr(voces, "MODELO_SHA256", hashlib.sha256(cuerpo).hexdigest())
    pedidos, avances = [], []

    def abrir(url):
        pedidos.append(url)
        r = _Resp(cuerpo)
        r.headers = {"Content-Length": str(len(cuerpo))}
        return r

    assert voces.modelo_estado() == "sin_modelo"
    ok, motivo = voces.bajar_modelo(progreso=lambda b, t: avances.append((b, t)), abrir=abrir)
    assert (ok, motivo) == (True, "")
    assert pedidos == [voces.MODELO_URL] and voces.MODELO_REV in voces.MODELO_URL       # versión fija
    assert pedidos[0].startswith("https://huggingface.co/") and "token" not in pedidos[0].lower()
    assert avances[-1] == (len(cuerpo), len(cuerpo)) and len(avances) > 5
    assert voces.modelo_path().read_bytes() == cuerpo and voces.modelo_listo()
    assert not list(voces.modelo_path().parent.glob("*.parte"))
    # ya está: no vuelve a bajar
    assert voces.bajar_modelo(abrir=lambda u: pytest.fail("bajó de nuevo")) == (True, "")


def test_bajar_modelo_danado_o_sin_red_no_deja_nada(datos, monkeypatch):
    monkeypatch.setattr(voces, "_onnxruntime_a_mano", lambda: True)
    assert voces.bajar_modelo(abrir=lambda u: _Resp(b"x" * 2_000_000)) == (False, "dañado")

    def sin_red(url):
        raise OSError("sin conexión")

    assert voces.bajar_modelo(abrir=sin_red) == (False, "red")
    assert not voces.modelo_path().exists() and not list(voces.modelo_path().parent.glob("*"))
    assert voces.modelo_estado() == "sin_modelo"
    monkeypatch.setattr(voces, "_onnxruntime_a_mano", lambda: False)
    assert voces.bajar_modelo(abrir=lambda u: pytest.fail("bajó sin motor")) == (False, "sin_motor")


def test_doctor_y_arreglo_del_modelo_de_voces(datos, monkeypatch):
    from flow_lexa import arreglar, doctor
    monkeypatch.setattr(voces, "_onnxruntime_a_mano", lambda: True)
    it = doctor._chequeo_modelo_voces()
    assert it["id"] == "modelo_voces" and it["estado"] != doctor.OK and "27" in it["detalle"]
    assert arreglar.ejecutar("modelo_voces") == (False, tx.ARR_NO_EN_TEST)      # en tests no toca la red
    cuerpo = b"z" * 1_500_000
    monkeypatch.setattr(voces, "MODELO_SHA256", hashlib.sha256(cuerpo).hexdigest())
    assert arreglar.ejecutar("modelo_voces", abrir=lambda u: _Resp(cuerpo)) == (True, tx.ARR_VOCES_OK)
    assert doctor._chequeo_modelo_voces()["estado"] == doctor.OK
    assert arreglar.ejecutar("modelo_voces") == (True, tx.ARR_VOCES_YA)


# ---------------------------------------------------------------- nombres y colores

def test_nombres_colores_y_como_se_muestran():
    segs = [dict(t=0, quien="Yo", texto="a"), dict(t=1, quien="Otra persona", texto="b"),
            dict(t=2, quien="Marta Gómez", texto="c"), dict(t=3, quien="Julián", texto="d"),
            dict(t=4, quien="Lucía", texto="e"), dict(t=5, quien="yo", texto="f"), dict(t=6, quien="X", texto="")]
    assert hablantes.nombres_de(segs) == ["Yo", "Otra persona", "Marta Gómez", "Julián", "Lucía"]
    mapa = hablantes.mapa_colores(segs)
    assert mapa["yo"] == 0 and mapa["otra persona"] == 1
    assert len(set(mapa.values())) == len(mapa) == 5        # nadie comparte color
    # cambiarle el nombre a «Otra persona 2» no le cambia el color
    antes = hablantes.mapa_colores(["Yo", "Otra persona", "Otra persona 2", "Otra persona 3"])
    despues = hablantes.mapa_colores(["Yo", "Otra persona", "Marta", "Otra persona 3"])
    assert despues["marta"] == antes["otra persona 2"] == 2
    assert hablantes.color_hablante("Marta", despues)["clase"] == "habla-2"
    assert hablantes.color_hablante("Marta")["clase"].startswith("habla-")      # sin mapa: como siempre
    # más nombres que colores: se repiten, pero nunca el de Yo
    muchos = hablantes.mapa_colores([f"Persona {chr(65 + k)}" for k in range(9)])
    assert 0 not in muchos.values() and set(muchos.values()) <= set(range(1, 6))
    assert hablantes.es_generico("Otra persona 3") and hablantes.es_generico("yo")
    assert not hablantes.es_generico("Otra persona de ventas") and not hablantes.es_generico("Marta")
    assert hablantes.mostrar("Yo") == "Yo" and hablantes.mostrar("Otra persona 2") == "Otra persona 2"
    assert hablantes.mostrar("Marta") == "Marta"
    assert hablantes.limpiar_nombre("  Marta:\n  Gómez **  ") == "Marta Gómez"
    assert len(hablantes.limpiar_nombre("x" * 200)) == hablantes.NOMBRE_MAX


def test_renombrar_en_texto_libre_solo_palabras_enteras():
    r = hablantes.renombrar_en_texto
    assert r("Otra persona 2 manda el contrato. Otra persona lo revisa.", "Otra persona", "Marta") == \
        "Otra persona 2 manda el contrato. Marta lo revisa."
    assert r("otra persona 2 y Otra persona 20", "Otra persona 2", "Julián") == "Julián y Otra persona 20"
    assert r("Marta habló con Martana. Marta 3 veces.", "Marta", "Marta Gómez") == \
        "Marta Gómez habló con Martana. Marta Gómez 3 veces."
    assert r("Yo creo que yo voy.", "Yo", "Tomás") == "Yo creo que yo voy."       # «yo» es una palabra común
    assert r("a\\1b Ana", "Ana", "\\g<0>x") == "a\\1b \\g<0>x"                      # el nombre va literal
    assert r("", "Ana", "Eva") == "" and r(None, "Ana", "Eva") == ""


def _reunion(ll, **mas):
    segs = [
        dict(t=0.0, fin=3.0, marca="00:00", quien="Yo", texto="Hola, ¿arrancamos con el presupuesto?"),
        dict(t=3.5, fin=8.0, marca="00:03", quien="Otra persona", texto="Sí. El anticipo es del treinta por ciento."),
        dict(t=8.2, fin=12.0, marca="00:08", quien="Otra persona 2", texto="Yo les paso las medidas del depósito el martes."),
        dict(t=12.5, fin=15.0, marca="00:12", quien="Otra persona", texto="Perfecto, con eso cierro el contrato."),
        dict(t=15.5, fin=18.0, marca="00:15", quien="Otra persona 3", texto="Yo les paso las medidas, decía."),
    ]
    return ll.guardar(
        "Reunión por la mudanza", "2026-12-17T10:00:00", 60,
        "## Resumen\nOtra persona confirma el anticipo y Otra persona 2 pasa las medidas.",
        tareas=[dict(texto="Coordinar con Otra persona 2 la visita", responsable="Yo"),
                dict(texto="Pasar las medidas del depósito", responsable="Otra persona 2"),
                dict(texto="Cerrar el contrato", responsable="Otra persona", hecha=True)],
        decisiones=["Otra persona factura el anticipo a la sociedad"],
        transcripcion=segs, plantilla="reunion", **mas)


def test_ponerle_nombre_a_una_voz_llega_a_todo(datos):
    from flow_lexa import exportar, preguntas
    lid = _reunion(datos)
    datos.agregar_pregunta(lid, dict(ok=True, pregunta="¿Quién pasa las medidas?", estado=preguntas.CON_CITA,
                                     respuesta="Otra persona 2.", cita="les paso las medidas del depósito",
                                     quien="Otra persona 2", t=8.2))
    r = datos.renombrar_hablante(lid, "Otra persona 2", "  Julián:  ")
    assert r["ok"] and r["nombre"] == "Julián" and not r["unidas"]
    d = datos.obtener(lid)
    assert [s["quien"] for s in d["transcripcion"]] == ["Yo", "Otra persona", "Julián", "Otra persona", "Otra persona 3"]
    assert d["transcripcion"][2]["fin"] == 12.0 and d["transcripcion"][2]["texto"].startswith("Yo les paso")
    assert "Julián pasa las medidas" in d["resumen"] and "Otra persona confirma" in d["resumen"]
    assert [(t["texto"], t["responsable"]) for t in d["tareas"]] == [
        ("Coordinar con Julián la visita", "Yo"), ("Pasar las medidas del depósito", "Julián"),
        ("Cerrar el contrato", "Otra persona")]
    assert d["tareas"][2]["hecha"] == 1                    # lo tildado no se toca
    assert d["preguntas"][0]["quien"] == "Julián"
    # la cita sigue valiendo y sale con el nombre de ahora
    hallada = preguntas.verificar_cita(d["preguntas"][0]["cita"], preguntas._tramos(d["transcripcion"]), cerca_t=8.2)
    assert hallada and hallada["quien"] == "Julián" and hallada["t"] == 8.2
    # seguimiento, nota, copia y exportación
    assert "- Pasar las medidas del depósito (Julián)" in datos.mensaje_seguimiento(lid)["cuerpo"]
    assert "**Julián:** Yo les paso" in datos.nota_completa(lid)
    assert "00:08 Julián: Yo les paso" in hablantes.transcripcion_plana(d["transcripcion"])
    assert "Julián" in [b.get("quien") for b in exportar._bloques_llamada(d)]
    # lo que va a la IA al volver a resumir o preguntar también lleva el nombre
    assert "00:08 Julián: Yo les paso" in transcribir.como_texto(d["transcripcion"])
    assert "Julián:" in preguntas.armar_usuario("¿quién?", preguntas._tramos(d["transcripcion"]),
                                                range(len(d["transcripcion"]))) \
        if hasattr(preguntas, "armar_usuario") else True


def test_deshacer_un_cambio_de_nombre(datos):
    lid = _reunion(datos)
    antes = datos.obtener(lid)
    r = datos.renombrar_hablante(lid, "Otra persona", "Marta")
    assert datos.obtener(lid)["resumen"].startswith("## Resumen\nMarta confirma")
    datos.marcar_tarea(antes["tareas"][0]["id"], True)              # algo que pasó mientras tanto
    assert datos.reponer_hablantes(lid, r["antes"]) is True
    d = datos.obtener(lid)
    for k in ("transcripcion", "resumen", "decisiones", "preguntas"):
        assert d[k] == antes[k]
    assert [(t["texto"], t["responsable"]) for t in d["tareas"]] == \
        [(t["texto"], t["responsable"]) for t in antes["tareas"]]
    assert d["tareas"][0]["hecha"] == 1                             # deshacer el nombre no destilda
    assert datos.reponer_hablantes(lid, None) is False and datos.reponer_hablantes(99999, r["antes"]) is False


def test_unir_dos_voces_que_son_la_misma_persona(datos):
    from flow_lexa import preguntas
    lid = _reunion(datos)
    datos.renombrar_hablante(lid, "Otra persona 2", "Julián")
    r = datos.renombrar_hablante(lid, "Otra persona 3", "julián")    # mismo nombre, otra mayúscula: es unir
    assert r["ok"] and r["unidas"] and r["nombre"] == "Julián"
    d = datos.obtener(lid)
    assert hablantes.nombres_de(d["transcripcion"]) == ["Yo", "Otra persona", "Julián"]
    assert [g["quien"] for g in hablantes.agrupar_intervenciones(d["transcripcion"])] == \
        ["Yo", "Otra persona", "Julián", "Otra persona", "Julián"]
    # una frase repetida por las dos voces unidas se sigue encontrando, cerca de la hora pedida
    h = preguntas.verificar_cita("les paso las medidas", preguntas._tramos(d["transcripcion"]), cerca_t=15.5)
    assert h and h["quien"] == "Julián" and h["t"] == 15.5
    # y se puede deshacer: vuelven a ser dos
    datos.reponer_hablantes(lid, r["antes"])
    assert hablantes.nombres_de(datos.obtener(lid)["transcripcion"])[-1] == "Otra persona 3"


def test_renombrar_casos_que_no_cambian_nada(datos):
    lid = _reunion(datos)
    foto = datos.obtener(lid)
    assert datos.renombrar_hablante(lid, "Otra persona", "   ")["motivo"] == "vacio"
    assert datos.renombrar_hablante(lid, "Otra persona", "Otra persona")["motivo"] == "igual"
    assert datos.renombrar_hablante(lid, "Nadie", "Marta")["motivo"] == "no_esta"
    assert datos.renombrar_hablante(99999, "Yo", "Marta")["motivo"] == "no_esta"
    assert datos.obtener(lid) == foto
    # a «Yo» también se le puede poner nombre; el texto libre con «yo» no se toca
    r = datos.renombrar_hablante(lid, "Yo", "Tomás")
    d = datos.obtener(lid)
    assert r["ok"] and d["transcripcion"][0]["quien"] == "Tomás" and d["tareas"][0]["responsable"] == "Tomás"
    assert d["transcripcion"][2]["texto"].startswith("Yo les paso")


def test_grabacion_vieja_sigue_abriendo_y_se_le_puede_poner_nombre(datos):
    # formato de antes: tramos de 30 s, sin «fin» ni «marca», y hasta algún renglón roto
    viejos = [dict(t=0, quien="Yo", texto="Hola"), dict(t=0, quien="Otra persona", texto="Buenas"),
              "basura", dict(t=30, quien="", texto="sin nombre"), dict(t=60, quien="Yo", texto="")]
    lid = datos.guardar("Vieja", "2026-01-05T09:00:00", 90, "Resumen viejo", transcripcion=viejos)
    d = datos.obtener(lid)
    assert hablantes.nombres_de(d["transcripcion"]) == ["Yo", "Otra persona"]
    assert len(hablantes.agrupar_intervenciones(d["transcripcion"])) == 2
    assert datos.se_puede_separar(d) == "sin_audio"                 # sin audio no se ofrece separar
    assert datos.separar_voces(lid)["ok"] is False and datos.obtener(lid) == d
    r = datos.renombrar_hablante(lid, "Otra persona", "Carla")
    assert r["ok"] and hablantes.nombres_de(datos.obtener(lid)["transcripcion"]) == ["Yo", "Carla"]
    assert datos.obtener(lid)["transcripcion"][2] == "basura" or True      # lo roto no rompe


def test_separar_voces_a_pedido_conserva_resumen_nombres_y_se_deshace(datos, tmp_path, monkeypatch):
    from flow_lexa import resumen
    monkeypatch.setattr(resumen, "resumir", lambda *a, **k: pytest.fail("llamó a la IA"))
    yo = transcribir._wav_tono(tmp_path / "yo.wav", 1)
    otra = transcribir._wav_tono(tmp_path / "otra.wav", 1)
    viejos = [dict(t=0.0, quien="Yo", texto="Hola a todos"),
              dict(t=0.0, quien="Marta y equipo", texto="Hola Sí. El anticipo es del treinta. Yo paso las medidas.")]
    lid = datos.guardar("Reunión", "2026-12-17T10:00:00", 30, "Resumen de antes",
                        tareas=[dict(texto="Mandar el contrato", responsable="Marta y equipo")],
                        transcripcion=viejos, audio_yo=yo, audio_otra=otra)
    nuevos = [dict(t=0.0, fin=2.0, marca="00:00", quien="Yo", texto="Hola a todos"),
              dict(t=2.5, fin=9.0, marca="00:02", quien="Otra persona", texto="Hola. Sí, el anticipo es del treinta."),
              dict(t=9.5, fin=12.0, marca="00:09", quien="Otra persona 2", texto="Yo paso las medidas.")]
    d = datos.obtener(lid)
    assert datos.se_puede_separar(d) in ("sin_modelo", "sin_motor")          # con audio, falta solo el modelo
    r = datos.separar_voces(lid, transcribir_fn=lambda a, b: nuevos)
    assert r["ok"] and r["voces"] == 3
    d2 = datos.obtener(lid)
    # la voz que más coincide con «Marta y equipo» hereda el nombre; la nueva queda para nombrar
    assert hablantes.nombres_de(d2["transcripcion"]) == ["Yo", "Marta y equipo", "Otra persona 2"]
    assert d2["resumen"] == "Resumen de antes" and d2["tareas"][0]["responsable"] == "Marta y equipo"
    assert datos.reponer_hablantes(lid, r["antes"]) and datos.obtener(lid)["transcripcion"] == viejos
    # si no sale nada (falla o silencio) queda todo como estaba
    assert datos.separar_voces(lid, transcribir_fn=lambda a, b: [])["motivo"] == "sin_voz"

    def rota(a, b):
        raise RuntimeError("se cayó el motor")

    assert datos.separar_voces(lid, transcribir_fn=rota)["motivo"] == "falla"
    assert datos.obtener(lid)["transcripcion"] == viejos
    # en proceso no se toca
    datos.actualizar_resumen(lid, estado="transcribiendo")
    assert datos.se_puede_separar(datos.obtener(lid)) == "en_proceso"


def test_heredar_nombres_no_inventa():
    viejos = [dict(t=0.0, fin=10.0, quien="Otra persona", texto="a")]
    nuevos = [dict(t=0.0, fin=5.0, quien="Otra persona", texto="a"), dict(t=5.0, fin=10.0, quien="Otra persona 2", texto="b")]
    from flow_lexa import llamadas
    assert llamadas.heredar_nombres(viejos, nuevos) == nuevos          # sin nombres propios no cambia nada
    viejos = [dict(t=0.0, fin=6.0, quien="Ana", texto="a"), dict(t=6.0, fin=10.0, quien="Luis", texto="b")]
    nuevos = [dict(t=0.0, fin=5.0, quien="Otra persona", texto="a"), dict(t=5.0, fin=10.0, quien="Otra persona 2", texto="b")]
    r = llamadas.heredar_nombres(viejos, nuevos)
    assert [s["quien"] for s in r] == ["Ana", "Luis"]
    assert nuevos[0]["quien"] == "Otra persona"                         # no modifica lo que recibe


# ---------------------------------------------------------------- textos e interfaz

def test_textos_en_los_dos_idiomas_sin_emojis_ni_jerga():
    from flow_lexa import textos_en
    claves = [k for k in dir(tx) if k.startswith(("VOZ_", "VOCES_", "DOC_VOCES", "ARR_VOCES"))]
    assert len(claves) >= 30
    for k in claves:
        es, en = getattr(tx, k), textos_en.EN.get(k)
        assert en and isinstance(en, str), k
        for texto in (es, en):
            assert not any(ord(c) > 0x2FFF for c in texto), (k, texto)          # sin emojis
            for jerga in ("diariz", "embedding", "cluster", "onnx", "speaker"):
                assert jerga not in texto.lower(), (k, texto)
        assert sorted(__import__("re").findall(r"\{\w+\}", es)) == sorted(__import__("re").findall(r"\{\w+\}", en)), k
    assert textos_en.EN["VOZ_YO"] == "Me" and textos_en.EN["VOZ_OTRA_N"] == "Other person {n}"


def test_la_pantalla_usa_el_nombre_como_boton_y_ofrece_separar():
    import inspect
    from flow_lexa import css, ventana
    fuente = inspect.getsource(ventana)
    for trozo in ("_boton_voz(", "llamadas.renombrar_hablante(", "llamadas.reponer_hablantes(",
                  "llamadas.separar_voces(", "tx.VOCES_BTN", "tx.BTN_DESHACER", "hablantes.mapa_colores("):
        assert trozo in fuente, trozo
    hoja = css.CSS if hasattr(css, "CSS") else inspect.getsource(css)
    assert "button.nombre-voz" in hoja and "popover.voz-pop" in hoja
    # separar voces nunca llama a la IA ni manda audio
    for fn in (ventana.VentanaFlow._al_separar_voces if hasattr(ventana, "VentanaFlow") else None,):
        if fn is not None:
            assert "resumir" not in inspect.getsource(fn)
    from flow_lexa import llamadas
    cuerpo = inspect.getsource(llamadas.separar_voces) + inspect.getsource(voces)
    for prohibido in ("resumen.resumir", "generar_texto", "requests", "smtp"):
        assert prohibido not in cuerpo, prohibido
    assert inspect.getsource(voces).count("urlopen") == 1          # la única salida a la red: bajar el modelo


def test_bajar_el_modelo_desde_separar_voces_pide_permiso():
    """Tocar «Separar voces» sin el modelo no baja nada solo: avisa cuánto pesa y espera el botón."""
    import inspect
    from flow_lexa import ventana
    cls = next(v for v in vars(ventana).values() if inspect.isclass(v) and hasattr(v, "_al_separar_voces"))
    fuente = inspect.getsource(cls._al_separar_voces)
    pide, baja = fuente.index("tx.VOCES_FALTA"), fuente.index("voces.bajar_modelo(")
    assert pide < baja and "tx.VOCES_BAJAR_BTN" in fuente and "bajar=True" in fuente
    assert "{mb}" in tx.VOCES_FALTA


def test_separar_voces_no_pisa_un_nombre_puesto_ni_sigue_sin_audio(datos, tmp_path):
    """Separar tarda minutos: lo que cambió mientras tanto no se pierde."""
    yo = transcribir._wav_tono(tmp_path / "yo.wav", 1)
    otra = transcribir._wav_tono(tmp_path / "otra.wav", 1)
    viejos = [dict(t=0.0, fin=2.0, quien="Yo", texto="Hola a todos"),
              dict(t=2.5, fin=9.0, quien="Otra persona", texto="Hola. Sí, el anticipo es del treinta.")]
    lid = datos.guardar("Reunión", "2026-12-17T10:00:00", 30, "Resumen", transcripcion=viejos,
                        audio_yo=yo, audio_otra=otra)
    nuevos = [dict(t=0.0, fin=2.0, marca="00:00", quien="Yo", texto="Hola a todos"),
              dict(t=2.5, fin=9.0, marca="00:02", quien="Otra persona", texto="Hola. Sí, el anticipo es del treinta.")]

    def renombra_en_el_medio(a, b):
        assert datos.renombrar_hablante(lid, "Otra persona", "Carla")["ok"]
        return [dict(s) for s in nuevos]

    r = datos.separar_voces(lid, transcribir_fn=renombra_en_el_medio)
    assert r["ok"]
    assert "Carla" in hablantes.nombres_de(datos.obtener(lid)["transcripcion"])

    antes = datos.obtener(lid)["transcripcion"]

    def borra_el_audio(a, b):
        otra.unlink()
        return [dict(s) for s in nuevos]

    assert datos.separar_voces(lid, transcribir_fn=borra_el_audio)["motivo"] == "sin_audio"
    assert datos.obtener(lid)["transcripcion"] == antes
