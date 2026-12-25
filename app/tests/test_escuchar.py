"""Escuchar la grabación y buscar en la transcripción. pw-cat es de mentira: nunca suena nada."""
import array
import math
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_fase2 import _entorno  # noqa: E402

# Lee la entrada (o el WAV) a velocidad real y guarda lo que «sonó» en FALSO_SALIDA.
FALSO = r'''#!/usr/bin/env python3
import os, sys, time
a = sys.argv[1:]
if "--help" in a:
    print("  -a, --raw   RAW mode"); sys.exit(0)
if os.environ.get("FALSO_FALLA") == "1":
    sys.exit(1)
rate = int(a[a.index("--rate") + 1]) if "--rate" in a else 16000
tubo = a[-1] == "-"
src = None if tubo else open(a[-1], "rb")
if src: src.read(44)
o = open(os.environ["FALSO_SALIDA"], "ab")
paso = rate * 2 // 20
t = time.monotonic()
while True:
    d = os.read(0, paso) if tubo else src.read(paso)
    if not d: break
    o.write(d); o.flush()
    t += len(d) / (rate * 2.0)
    time.sleep(max(0, t - time.monotonic()))
'''


def _muestras(path, n=None):
    m = array.array("h")
    raw = Path(path).read_bytes()
    m.frombytes(raw[:len(raw) - len(raw) % 2] if n is None else raw[:2 * n])
    return m


def _pista(path, seg, base):
    """En el segundo k todas las muestras valen base + k: así se sabe qué segundo está sonando."""
    from flow_lexa.transcribir import _escribir_wav
    return _escribir_wav(path, array.array("h", [base + i // 16000 for i in range(int(seg * 16000))]))


@pytest.fixture
def banco():
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        p = _entorno(tmp)
        falso = Path(tmp) / "falso-pw-cat"
        falso.write_text(FALSO)
        falso.chmod(0o755)
        os.environ["FLOW_LEXA_PW_CAT"] = str(falso)
        os.environ["FALSO_SALIDA"] = str(Path(tmp) / "sono.raw")
        os.environ["XDG_CACHE_HOME"] = str(Path(tmp) / "cache")
        os.environ.pop("FALSO_FALLA", None)
        os.environ.pop("FLOW_LEXA_ESCUCHAR_MODO", None)
        os.environ.pop("FLOW_LEXA_ESCUCHAR_SINK", None)
        from flow_lexa import reproductor
        reproductor._MODOS.clear()
        p["tmp"] = Path(tmp)
        p["falso"] = falso
        p["sono"] = Path(tmp) / "sono.raw"
        yield p
        reproductor.detener_todo()


def _vivos(falso):
    r = subprocess.run(["pgrep", "-f", f"^[^ ]*python3 {falso}"], capture_output=True, text=True)
    return len(r.stdout.split())


def _esperar(cond, tope=5.0):
    t = time.monotonic()
    while time.monotonic() - t < tope:
        if cond():
            return True
        time.sleep(0.02)
    return False


# ---------------------------------------------------------------- mezcla

def test_mezcla_igual_a_sumar_muestra_por_muestra_con_tope():
    import random
    from flow_lexa import reproductor as R
    random.seed(7)
    extremos = [-32768, -32767, -1, 0, 1, 32766, 32767]
    for n in (1, 2, 9, 500):
        a = array.array("h", [random.choice(extremos + [random.randint(-32768, 32767)] * 3) for _ in range(n)])
        b = array.array("h", [random.choice(extremos + [random.randint(-32768, 32767)] * 3) for _ in range(n)])
        out = array.array("h")
        out.frombytes(R.mezclar(a.tobytes(), b.tobytes()))
        assert list(out) == [max(-32768, min(32767, x + y)) for x, y in zip(a, b)]


def test_mezcla_de_pistas_de_distinto_largo():
    from flow_lexa import reproductor as R
    a = array.array("h", [100, 200, 300, 400, 500])
    b = array.array("h", [1, 2])
    for x, y in ((a, b), (b, a)):
        out = array.array("h")
        out.frombytes(R.mezclar(x.tobytes(), y.tobytes()))
        assert list(out) == [101, 202, 300, 400, 500]
    assert R.mezclar(a.tobytes(), b"") == a.tobytes()
    assert R.mezclar(b"", b"") == b""


def test_fuente_lee_desde_cualquier_punto_y_rellena_la_pista_corta(banco):
    from flow_lexa import reproductor as R
    yo, otra = banco["tmp"] / "yo.wav", banco["tmp"] / "otra.wav"
    _pista(yo, 6, 100)
    _pista(otra, 3, 1000)
    info = R.analizar({"audio_yo": str(yo), "audio_otra": str(otra)})
    assert info["estado"] == "ok" and info["notas"] == []
    assert info["duracion"] == pytest.approx(6.0)
    assert info["bytes"] == yo.stat().st_size + otra.stat().st_size
    f = R.Fuente(info["pistas"])
    m = array.array("h")
    m.frombytes(f.leer(2 * 16000, 16000))          # segundo 2: suenan las dos
    assert set(m) == {102 + 1002}
    m = array.array("h")
    m.frombytes(f.leer(int(2.5 * 16000), 16000))   # de 2,5 a 3,5: la corta se termina a mitad
    assert m[0] == 102 + 1002 and m[7999] == 102 + 1002 and m[8000] == 103 and m[-1] == 103
    m = array.array("h")
    m.frombytes(f.leer(5 * 16000, 99999))          # el final: devuelve lo que queda
    assert len(m) == 16000 and set(m) == {105}
    assert f.leer(6 * 16000, 100) == b""
    f.cerrar()


# ---------------------------------------------------------------- qué audio hay

def test_audio_faltante_roto_incompleto_o_de_una_sola_pista(banco):
    from flow_lexa import reproductor as R
    d = banco["tmp"]
    yo, otra = d / "yo.wav", d / "otra.wav"
    assert R.analizar({})["estado"] == "sin_audio"
    assert R.analizar({"audio_yo": None, "audio_otra": ""})["estado"] == "sin_audio"
    falta = R.analizar({"audio_yo": str(yo), "audio_otra": str(otra)})
    assert falta["estado"] == "falta" and falta["bytes"] == 0
    _pista(yo, 2, 5)
    solo = R.analizar({"audio_yo": str(yo), "audio_otra": str(otra)})
    assert solo["estado"] == "ok" and solo["notas"] == ["solo_yo"]
    otra.write_bytes(b"esto no es audio" * 10)
    medio = R.analizar({"audio_yo": str(yo), "audio_otra": str(otra)})
    assert medio["estado"] == "ok" and medio["notas"] == ["solo_yo"]     # la sana se escucha igual
    yo.write_bytes(b"RIFF\x00\x00")
    roto = R.analizar({"audio_yo": str(yo), "audio_otra": str(otra)})
    assert roto["estado"] == "roto" and roto["bytes"] > 0
    # Grabación cortada: la cabecera no cerró (tamaño sin escribir). Se escucha lo que hay.
    _pista(yo, 2, 5)
    raw = bytearray(yo.read_bytes())
    raw[4:8] = b"\xff\xff\xff\xff"
    raw[40:44] = b"\x00\x00\x00\x00"
    yo.write_bytes(bytes(raw) + b"\x01")           # y con un byte suelto al final
    otra.unlink()
    inc = R.analizar({"audio_yo": str(yo), "audio_otra": str(otra)})
    assert inc["estado"] == "ok" and "incompleto" in inc["notas"]
    assert inc["duracion"] == pytest.approx(2.0)
    # Solo la cabecera: no hay nada que escuchar.
    from flow_lexa.transcribir import wav_solo_cabecera
    wav_solo_cabecera(yo, 0)
    yo.write_bytes(yo.read_bytes()[:44])
    assert R.analizar({"audio_yo": str(yo)})["estado"] == "roto"


# ---------------------------------------------------------------- frase activa y búsqueda

def test_frase_activa_por_tiempo():
    from flow_lexa import reproductor as R
    t = [0, 4, 9, 72, 90]
    assert R.activos(t, 0) == [0]
    assert R.activos(t, 3.99) == [0]
    assert R.activos(t, 4) == [1]
    assert R.activos(t, 71.9) == [2]
    assert R.activos(t, 500) == [4]
    assert R.activos([5, 9], 2) == []                 # antes de la primera frase, ninguna
    assert R.activos([], 3) == []
    # Como transcribe hoy: un tramo cada 30 s por pista. Suenan los dos de ese tramo.
    assert R.activos([0, 0, 30, 60, 60], 10) == [0, 1]
    assert R.activos([0, 0, 30, 60, 60], 45) == [2]
    assert R.activos([0, 0, 30, 60, 60], 60) == [3, 4]
    assert R.activos([30, 0, 60], 31) == [0]          # no hace falta que vengan en orden


def test_busqueda_sin_tildes_ni_mayusculas():
    from flow_lexa import hablantes as h
    t = "El Camión llegó tarde. ¿CAMION o camioneta?"
    hits = h.coincidencias(t, "camion")
    assert [t[a:z] for a, z in hits] == ["Camión", "CAMION", "camion"]
    assert [t[a:z] for a, z in h.coincidencias(t, "CAMIÓN")] == ["Camión", "CAMION", "camion"]
    assert h.coincidencias(t, "llego") == [(10, 15)]
    assert h.coincidencias("año, ano", "año") == [(0, 3), (5, 8)]     # sin tildes: la ñ pasa a n
    assert h.coincidencias(t, "   ") == [] and h.coincidencias("", "x") == []
    assert h.coincidencias("uno  dos", "uno   dos") == []            # el texto no se toca
    nfd = "camio\u0301n de mudanza"                                   # tilde suelta (texto pegado de otro lado)
    (a, z), = h.coincidencias(nfd, "camión")
    assert nfd[a:z] == "camio\u0301n"
    assert h.coincidencias("aaaa", "aa") == [(0, 2), (2, 4)]
    assert h.plegar("Ñandú ÁRBOL") == "nandu arbol"


def test_los_grupos_guardan_la_hora_de_cada_tramo():
    from flow_lexa.hablantes import agrupar_intervenciones
    g = agrupar_intervenciones([
        {"t": 0, "marca": "00:00", "quien": "Yo", "texto": "uno"},
        {"t": 30, "marca": "00:30", "quien": "Yo", "texto": "dos"},
        {"t": 30, "marca": "00:30", "quien": "Otra persona", "texto": "tres"},
    ])
    assert [x["tiempos"] for x in g] == [[0.0, 30.0], [30.0]]
    assert g[0]["textos"] == ["uno", "dos"] and g[0]["texto"] == "uno dos" and g[0]["marca"] == "00:00"


def test_reloj_y_velocidad():
    from flow_lexa import reproductor as R
    assert R.reloj(0) == "0:00" and R.reloj(83.9) == "1:23" and R.reloj(3725) == "1:02:05" and R.reloj(None) == "0:00"
    assert R.texto_velocidad(1.0) == "1×" and R.texto_velocidad(1.25) == "1,25×"


# ---------------------------------------------------------------- velocidad sin cambiar el tono

def test_cambiar_la_velocidad_no_cambia_el_tono():
    from flow_lexa import reproductor as R
    tono = array.array("h", [int(9000 * math.sin(2 * math.pi * 220 * i / 16000)) for i in range(3 * 16000)]).tobytes()
    for vel in (0.75, 1.5, 2.0):
        e = R.Estirador(vel)
        out = b"".join(e.pasar(tono[i:i + 8000]) for i in range(0, len(tono), 8000)) + e.terminar()
        m = array.array("h")
        m.frombytes(out)
        dur = len(m) / 16000.0
        assert dur == pytest.approx(3.0 / vel, abs=0.06)
        cruces = sum(1 for i in range(1, len(m)) if m[i - 1] < 0 <= m[i])
        assert cruces / dur == pytest.approx(220, abs=3)                 # misma nota
        medio = m[1600:len(m) - 3200]
        rms = [math.sqrt(sum(s * s for s in medio[i:i + 800]) / 800) for i in range(0, len(medio) - 800, 800)]
        assert min(rms) > 0.9 * 9000 / math.sqrt(2) and max(rms) < 1.1 * 9000 / math.sqrt(2)   # sin baches


# ---------------------------------------------------------------- reproducir de verdad (pw-cat de mentira)

@pytest.mark.parametrize("modo", ["tubo", "archivo"])
def test_reproducir_saltar_pausar_y_terminar(banco, modo):
    from flow_lexa import reproductor as R
    os.environ["FLOW_LEXA_ESCUCHAR_MODO"] = modo
    yo, otra = banco["tmp"] / "yo.wav", banco["tmp"] / "otra.wav"
    _pista(yo, 12, 100)
    _pista(otra, 8, 1000)
    eventos = []
    r = R.Reproductor(R.analizar({"audio_yo": str(yo), "audio_otra": str(otra)}), al_cambiar=eventos.append)
    assert r.estado == R.DETENIDO and r.duracion == pytest.approx(12.0) and not r.activo()

    # Saltar a 5 s y escuchar: lo primero que suena es el segundo 5 de las dos pistas.
    assert r.reproducir(desde=5.0)
    assert _esperar(lambda: banco["sono"].exists() and banco["sono"].stat().st_size >= 3200)
    assert _muestras(banco["sono"], 1)[0] == 105 + 1005
    assert r.sonando() and r.activo()
    time.sleep(0.6)
    p = r.posicion()
    assert 5.2 < p < 6.2                                   # avanza con el audio

    # Pausa: no queda proceso, la posición se guarda.
    r.pausar()
    assert r.estado == R.PAUSADO and _vivos(banco["falso"]) == 0
    assert r.posicion() == pytest.approx(p, abs=0.25)
    quieto = r.posicion()
    time.sleep(0.2)
    assert r.posicion() == quieto

    # Mover la posición en pausa no hace sonar nada; al seguir, arranca desde ahí.
    banco["sono"].write_bytes(b"")
    r.ir_a(10.2)
    assert r.estado == R.PAUSADO and _vivos(banco["falso"]) == 0 and r.posicion() == pytest.approx(10.2)
    r.saltar(+1.0)
    assert r.posicion() == pytest.approx(11.2)
    r.saltar(-0.2)
    assert r.reproducir()
    assert _esperar(lambda: banco["sono"].stat().st_size >= 2)
    assert _muestras(banco["sono"], 1)[0] == 111           # segundo 11: solo queda la pista larga

    # Llega al final: avisa, queda detenido en el final y sin procesos ni archivos temporales.
    assert _esperar(lambda: r.estado == R.DETENIDO, tope=4.0)
    assert _esperar(lambda: eventos == ["fin"])
    assert r.posicion() == pytest.approx(12.0) and not r.activo()
    assert _vivos(banco["falso"]) == 0
    assert list(R.carpeta_temporal().glob("*.wav")) == []
    todo = _muestras(banco["sono"])
    assert todo[-1] == 111 and abs(len(todo) - 16000) < 1700      # sonó el último segundo entero

    # Escuchar de nuevo desde el final vuelve a empezar.
    banco["sono"].write_bytes(b"")
    assert r.reproducir()
    assert _esperar(lambda: banco["sono"].stat().st_size >= 2)
    assert _muestras(banco["sono"], 1)[0] == 100 + 1000
    r.saltar(-50)                                          # antes del principio: se queda en 0
    assert r.posicion() < 1.0
    r.saltar(+999)                                         # después del final: se queda en el final
    assert r.posicion() <= 12.0
    r.cerrar()
    assert _vivos(banco["falso"]) == 0


@pytest.mark.parametrize("modo", ["tubo", "archivo"])
def test_no_queda_proceso_vivo_al_cerrar_ni_al_cortar_de_afuera(banco, modo):
    from flow_lexa import reproductor as R
    os.environ["FLOW_LEXA_ESCUCHAR_MODO"] = modo
    yo = banco["tmp"] / "yo.wav"
    _pista(yo, 30, 100)
    eventos = []
    info = R.analizar({"audio_yo": str(yo)})
    r = R.Reproductor(info, al_cambiar=eventos.append)
    r.reproducir()
    assert _esperar(lambda: _vivos(banco["falso"]) == 1)
    # Otro proceso (el grabador al empezar una llamada) lo corta: queda en pausa donde estaba.
    assert _esperar(lambda: banco["sono"].exists() and banco["sono"].stat().st_size > 6400)
    corte = subprocess.run([sys.executable, "-c",
                            "from flow_lexa import reproductor as r; print(r.cortar_externo())"],
                           capture_output=True, text=True, cwd=str(ROOT))
    assert corte.stdout.strip() == "True"
    assert _esperar(lambda: r.estado == R.PAUSADO)
    assert _esperar(lambda: eventos == ["cortado"])
    assert _vivos(banco["falso"]) == 0 and 0 < r.posicion() < 3
    assert R.cortar_externo() is False                     # ya no hay nada que cortar
    # Dos reproductores sonando y se cierra todo (cerrar la ventana, salir de Lexa).
    r.reproducir()
    r2 = R.Reproductor(info)
    r2.reproducir(desde=3)
    assert _esperar(lambda: _vivos(banco["falso"]) == 2)
    R.detener_todo()
    assert _esperar(lambda: _vivos(banco["falso"]) == 0)
    assert r.estado == R.PAUSADO and r2.estado == R.PAUSADO
    assert list(R.carpeta_temporal().glob("*.wav")) == []


@pytest.mark.parametrize("modo", ["tubo", "archivo"])
def test_si_lexa_muere_de_golpe_el_audio_se_corta_solo(banco, modo):
    """kill -9 a Lexa: nadie llama a cerrar(). pw-cat tiene que terminar igual."""
    os.environ["FLOW_LEXA_ESCUCHAR_MODO"] = modo
    yo = banco["tmp"] / "yo.wav"
    _pista(yo, 30, 100)
    codigo = (
        "import time, sys\n"
        "from flow_lexa import reproductor as R\n"
        f"r = R.Reproductor(R.analizar({{'audio_yo': {str(yo)!r}}}))\n"
        "r.reproducir(); print('listo', flush=True); time.sleep(60)\n"
    )
    hijo = subprocess.Popen([sys.executable, "-c", codigo], cwd=str(ROOT), stdout=subprocess.PIPE, text=True)
    try:
        assert hijo.stdout.readline().strip() == "listo"
        assert _esperar(lambda: _vivos(banco["falso"]) == 1)
        hijo.kill()
        hijo.wait()
        assert _esperar(lambda: _vivos(banco["falso"]) == 0, tope=4.0)
    finally:
        hijo.kill()


def test_velocidad_y_error_al_arrancar(banco):
    from flow_lexa import reproductor as R
    yo = banco["tmp"] / "yo.wav"
    _pista(yo, 20, 100)
    info = R.analizar({"audio_yo": str(yo)})
    r = R.Reproductor(info)
    r.reproducir()
    r.fijar_velocidad(2.0)                                 # cambia sin dejar de sonar
    assert r.sonando() and r.velocidad == 2.0
    t0, p0 = time.monotonic(), r.posicion()
    time.sleep(1.2)
    avance = (r.posicion() - p0) / (time.monotonic() - t0)
    assert 1.4 < avance < 2.4                              # el doble de rápido que el reloj
    r.fijar_velocidad(7)                                   # una velocidad que no existe: vuelve a normal
    assert r.velocidad == 1.0
    r.cerrar()
    assert _vivos(banco["falso"]) == 0
    # El programa de audio falla al arrancar: avisa «error» y no queda nada colgado.
    os.environ["FALSO_FALLA"] = "1"
    eventos = []
    r = R.Reproductor(info, al_cambiar=eventos.append)
    r.reproducir()
    assert _esperar(lambda: eventos == ["error"])
    assert r.estado == R.ERROR and r.error == "no_arranca" and _vivos(banco["falso"]) == 0
    os.environ.pop("FALSO_FALLA")
    assert r.reproducir() and _esperar(lambda: _vivos(banco["falso"]) == 1)   # se puede reintentar
    r.cerrar()


def test_sin_programa_de_audio_no_explota(banco):
    from flow_lexa import reproductor as R
    yo = banco["tmp"] / "yo.wav"
    _pista(yo, 2, 1)
    os.environ.pop("FLOW_LEXA_PW_CAT")
    assert R.programa() is None                            # en los tests nunca se usa el pw-cat real
    r = R.Reproductor(R.analizar({"audio_yo": str(yo)}))
    assert r.reproducir() is False
    assert r.estado == R.ERROR and r.error == "sin_programa"
    os.environ["FLOW_LEXA_PW_CAT"] = str(banco["tmp"] / "no-existe")
    assert R.programa() is None


def test_temporales_viejos_se_limpian(banco):
    from flow_lexa import reproductor as R
    d = R.carpeta_temporal()
    d.mkdir(parents=True)
    muerto = d / "999999999-abc.wav"
    mio = d / f"{os.getpid()}-abc.wav"
    muerto.write_bytes(b"x")
    mio.write_bytes(b"x")
    R.limpiar_temporales()
    assert not muerto.exists() and mio.exists()


# ---------------------------------------------------------------- borrar solo el audio

def _llamada_con_audio(banco):
    from flow_lexa import llamadas
    d = banco["tmp"] / "llamadas" / "2026-10-24" / "101500"
    yo, otra = d / "yo.wav", d / "otra.wav"
    _pista(yo, 2, 100)
    _pista(otra, 1, 1000)
    lid = llamadas.guardar(
        titulo="Cierre con Ana", fecha="2026-10-24T17:30:00-04:00", duracion=2,
        resumen="Hablamos del mes.", tareas=[{"texto": "Mandar papeles", "responsable": "Yo"}],
        transcripcion=[{"t": 0, "marca": "00:00", "quien": "Yo", "texto": "Hola Ana"}],
        audio_yo=yo, audio_otra=otra,
    )
    llamadas.guardar_nota_local(lid)
    return lid, yo, otra


def test_borrar_solo_el_audio_conserva_todo_lo_demas(banco):
    import datetime
    from flow_lexa import llamadas, papelera, reproductor as R
    T0 = datetime.datetime(2026, 10, 24, 12, 0, 0, tzinfo=datetime.timezone.utc)
    lid, yo, otra = _llamada_con_audio(banco)
    antes = llamadas.obtener(lid)
    tam = yo.stat().st_size + otra.stat().st_size
    assert antes["bytes"] == tam

    pid = papelera.tirar_audio(lid, ahora=T0)
    assert pid
    despues = llamadas.obtener(lid)
    assert despues is not None and despues["bytes"] == 0
    for clave in ("titulo", "resumen", "transcripcion", "tareas", "duracion", "fecha"):
        assert despues[clave] == antes[clave]
    assert not yo.exists() and not otra.exists()
    assert (yo.parent / "nota.md").is_file()               # lo que no es audio se queda en su carpeta
    assert R.analizar(despues)["estado"] == "borrado"
    item, = papelera.listar(ahora=T0)
    assert item["tipo"] == "audio" and item["etiqueta_tipo"] == "Audio de grabación"
    assert "Cierre con Ana" in item["titulo"] and item["payload"]["bytes"] == tam
    guardado = Path(item["audio_dir"])
    assert guardado.parent == banco["data"] / "papelera"
    assert sorted(f.name for f in guardado.iterdir()) == ["otra.wav", "yo.wav"]
    assert papelera.audio_en_papelera(lid) == pid
    assert papelera.tirar_audio(lid) is None               # ya no hay audio que borrar
    assert papelera.tirar_audio(99999) is None

    # Deshacer: el audio vuelve a su lugar y se puede escuchar.
    assert papelera.restaurar(pid) is True
    assert yo.is_file() and otra.is_file() and papelera.listar() == []
    vuelta = R.analizar(llamadas.obtener(lid))
    assert vuelta["estado"] == "ok" and vuelta["bytes"] == tam
    assert papelera.audio_en_papelera(lid) is None

    # A los 7 días se elimina de verdad: queda «borraste el audio», sin recuperar.
    pid = papelera.tirar_audio(lid, ahora=T0)
    assert papelera.purgar(ahora=T0 + datetime.timedelta(days=8)) == 1
    assert not guardado.exists() and papelera.listar() == []
    final = llamadas.obtener(lid)
    assert final["transcripcion"] == antes["transcripcion"] and final["resumen"] == antes["resumen"]
    assert R.analizar(final)["estado"] == "borrado" and papelera.audio_en_papelera(lid) is None


def test_recuperar_audio_cuando_la_grabacion_tambien_fue_a_la_papelera(banco):
    from flow_lexa import llamadas, papelera, reproductor as R
    lid, yo, otra = _llamada_con_audio(banco)
    pid_audio = papelera.tirar_audio(lid)
    pid_llamada = papelera.tirar_llamada(lid)
    assert pid_audio and pid_llamada and llamadas.obtener(lid) is None
    assert papelera.restaurar(pid_audio) is True           # vuelve a la carpeta de la grabación borrada
    assert papelera.restaurar(pid_llamada) is True
    c = llamadas.obtener(lid)
    assert R.analizar(c)["estado"] == "ok" and Path(c["audio_yo"]).is_file()
    # Si la grabación ya no existe en ningún lado, el audio suelto no se restaura (y no se pierde).
    pid_audio = papelera.tirar_audio(lid)
    pid_llamada = papelera.tirar_llamada(lid)
    assert papelera.eliminar_para_siempre(pid_llamada)
    assert papelera.restaurar(pid_audio) is False
    assert papelera.obtener(pid_audio) is not None


def test_no_se_borra_un_audio_que_no_es_archivo_propio(banco):
    from flow_lexa import llamadas, papelera
    lid, yo, otra = _llamada_con_audio(banco)
    real = banco["tmp"] / "otro-lado.wav"
    yo.rename(real)
    yo.symlink_to(real)                                    # un enlace no se mueve a la papelera
    otra.unlink()
    assert papelera.tirar_audio(lid) is None
    assert real.is_file() and llamadas.obtener(lid) is not None


def test_textos_nuevos_sin_jerga_y_en_ingles():
    from flow_lexa import textos as tx
    from flow_lexa.textos_en import EN
    for clave in ("ESCUCHAR_PLAY", "ESCUCHAR_FALTA", "ESCUCHAR_ROTO", "ESCUCHAR_BORRADO", "ESCUCHAR_SIN_PROGRAMA",
                  "AUDIO_BORRAR_AYUDA", "AUDIO_BORRAR_TODO", "BUSCAR_TRANS", "BUSCAR_TRANS_N", "TIPO_AUDIO"):
        es = getattr(tx, clave)
        assert es and clave in EN and EN[clave] != ""
        for mala in ("pw-cat", "wav", "PipeWire", "stdin"):
            assert mala.lower() not in es.lower()
    assert tx.AUDIO_BORRAR_AYUDA.count("{") == EN["AUDIO_BORRAR_AYUDA"].count("{") == 1
