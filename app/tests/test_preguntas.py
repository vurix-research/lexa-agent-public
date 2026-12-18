"""Preguntas a una grabación con cita verificada. IA simulada: cero llamadas reales. Datos inventados."""
import datetime
import json
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_fase2 import _entorno  # noqa: E402

SEGS = [
    {"t": 0, "quien": "Yo", "texto": "Buenas tardes, arrancamos con el presupuesto de la obra."},
    {"t": 30, "quien": "Marta", "texto": "El plazo de entrega será el quince de marzo, sin falta."},
    {"t": 60, "quien": "Yo", "texto": "Perfecto, y el pago se hace en dos cuotas iguales"},
    {"t": 90, "quien": "Marta", "texto": "iguales, la primera al firmar el contrato."},
]


def _ia(monkeypatch, bruto=None, err=None, visto=None):
    from flow_lexa import resumen

    def falsa(sistema, usuario, fake="", json_mode=False, max_tokens=800):
        if visto is not None:
            visto.append((sistema, usuario))
        return bruto, err

    monkeypatch.setattr(resumen, "generar_texto", falsa)


def _json(**kw):
    return json.dumps(kw, ensure_ascii=False)


def test_cita_real_aunque_cambien_tildes_mayusculas_y_espacios(monkeypatch):
    from flow_lexa import preguntas
    _ia(monkeypatch, _json(dice=True, respuesta="El quince de marzo.",
                           cita="EL  PLAZO de entrega  sera el quince de marzo", tramo=2))
    r = preguntas.preguntar("¿Cuándo es la entrega?", SEGS)
    assert r["ok"] and r["estado"] == "cita"
    assert r["cita"] == "El plazo de entrega será el quince de marzo"   # el texto real, no el de la IA
    assert r["quien"] == "Marta" and r["t"] == 30
    assert r["respuesta"] == "El quince de marzo."


# Como lo deja el transcriptor: un tramo cada 30 s por pista, las dos pistas intercaladas.
BLOQUES = [
    {"t": 0, "quien": "Yo", "texto": "Hola. ¿Podemos pasar la reunión al martes a las diez? El lunes no llego."},
    {"t": 0, "quien": "Marta", "texto": "Sí, martes a las diez me queda bien."},
    {"t": 30, "quien": "Yo", "texto": "Perfecto, y el pago se hace en dos cuotas"},
    {"t": 30, "quien": "Marta", "texto": "Bueno, anotado."},
    {"t": 60, "quien": "Yo", "texto": "iguales, la primera al firmar el contrato. Martes a las diez me queda bien."},
    {"t": 300, "quien": "Yo", "texto": "Retomo después de la pausa con otro tema."},
]


def test_cita_que_sigue_en_el_tramo_siguiente_de_la_misma_persona(monkeypatch):
    from flow_lexa import preguntas
    _ia(monkeypatch, _json(dice=True, respuesta="Dos cuotas.",
                           cita="el pago se hace en dos cuotas iguales, la primera al firmar", tramo=3))
    r = preguntas.preguntar("¿Cómo se paga?", BLOQUES)
    # aunque en el medio haya un tramo de la otra pista; la hora es donde empieza la frase
    assert r["estado"] == "cita" and r["quien"] == "Yo" and r["t"] == 30
    assert r["cita"] == "el pago se hace en dos cuotas iguales, la primera al firmar"


def test_no_se_arma_una_cita_con_frases_de_dos_personas_ni_de_momentos_lejanos(monkeypatch):
    from flow_lexa import preguntas, textos as tx
    T = preguntas._tramos(BLOQUES)
    # mitad Marta, mitad Yo: nadie dijo eso
    assert preguntas.verificar_cita("martes a las diez me queda bien perfecto y el pago", T) is None
    # mismo hablante pero cuatro minutos después: no es una frase seguida
    assert preguntas.verificar_cita("me queda bien retomo despues de la pausa", T) is None
    # pedazos de palabras no valen
    assert preguntas.verificar_cita("artes a las diez me queda", T) is None
    _ia(monkeypatch, _json(dice=True, respuesta="El martes.",
                           cita="Sí, martes a las diez me queda bien. Perfecto, y el pago", tramo=2))
    r = preguntas.preguntar("¿Cuándo?", BLOQUES)
    assert r["estado"] == "sin_respaldo" and r["respuesta"] == tx.PREG_SIN_RESPALDO and not r["cita"]


def test_frase_repetida_gana_la_del_tramo_que_indico_la_ia(monkeypatch):
    from flow_lexa import preguntas
    cita = "martes a las diez me queda bien"
    _ia(monkeypatch, _json(dice=True, respuesta="Sí.", cita=cita, tramo=2))
    r = preguntas.preguntar("¿Marta puede?", BLOQUES)
    assert (r["quien"], r["t"]) == ("Marta", 0)
    _ia(monkeypatch, _json(dice=True, respuesta="Sí.", cita=cita, tramo=5))
    r = preguntas.preguntar("¿Y vos?", BLOQUES)
    assert (r["quien"], r["t"]) == ("Yo", 60)
    # sin pista (o con una pista rota), la primera vez que se dijo
    for tramo in (None, "x", 999):
        _ia(monkeypatch, _json(dice=True, respuesta="Sí.", cita=cita, tramo=tramo))
        r = preguntas.preguntar("¿Y?", BLOQUES)
        assert r["estado"] == "cita" and r["quien"] in ("Marta", "Yo")
    _ia(monkeypatch, _json(dice=True, respuesta="Sí.", cita=cita))
    assert preguntas.preguntar("¿Y?", BLOQUES)["quien"] == "Marta"


def test_la_cita_lleva_sus_signos_de_pregunta(monkeypatch):
    from flow_lexa import preguntas
    _ia(monkeypatch, _json(dice=True, respuesta="Al martes.", cita="podemos pasar la reunion al martes a las diez", tramo=1))
    assert preguntas.preguntar("¿A cuándo?", BLOQUES)["cita"] == "¿Podemos pasar la reunión al martes a las diez?"


def test_la_cita_se_revisa_de_nuevo_contra_la_transcripcion_de_ahora():
    """Lo que hace la pantalla al mostrar una respuesta guardada: nombre y hora salen de la transcripción
    actual (por si se renombró a quien habla), y si la frase ya no está, deja de mostrarse como cita."""
    from flow_lexa import preguntas
    renombrada = [dict(s, quien="Marta Gómez" if s["quien"] == "Marta" else s["quien"]) for s in BLOQUES]
    ix = preguntas.indice(preguntas._tramos(renombrada))
    h = preguntas.verificar_cita("Martes a las diez me queda bien", ix, cerca_t=0)
    assert (h["quien"], h["t"]) == ("Marta Gómez", 0)
    assert preguntas.verificar_cita("Martes a las diez me queda bien", ix, cerca_t=61)["quien"] == "Yo"
    otra = preguntas.indice(preguntas._tramos([{"t": 0, "quien": "Yo", "texto": "Se transcribió de nuevo y dice otra cosa."}]))
    assert preguntas.verificar_cita("Martes a las diez me queda bien", otra, cerca_t=0) is None


def test_cita_inventada_no_se_muestra(monkeypatch):
    from flow_lexa import preguntas, textos as tx
    _ia(monkeypatch, _json(dice=True, respuesta="Son tres cuotas.",
                           cita="el pago se hará en tres cuotas mensuales", tramo=3))
    r = preguntas.preguntar("¿Cómo se paga?", SEGS)
    assert r["estado"] == "sin_respaldo" and r["cita"] == "" and r["quien"] == ""
    assert r["respuesta"] == tx.PREG_SIN_RESPALDO
    assert "tres cuotas" not in r["respuesta"]


def test_dice_que_si_pero_sin_cita_o_cita_diminuta_no_vale(monkeypatch):
    from flow_lexa import preguntas
    for cita in ("", "sí", "el"):
        _ia(monkeypatch, _json(dice=True, respuesta="Sí.", cita=cita))
        assert preguntas.preguntar("¿Algo?", SEGS)["estado"] == "sin_respaldo"


def test_sin_respaldo_la_transcripcion_no_lo_dice(monkeypatch):
    from flow_lexa import preguntas, textos as tx
    _ia(monkeypatch, _json(dice=False, respuesta="No se menciona el color.", cita="", tramo=0))
    r = preguntas.preguntar("¿De qué color es la casa?", SEGS)
    assert r["ok"] and r["estado"] == "no_dice" and r["cita"] == ""
    # lo que la IA escribe sin cita no se puede comprobar: se muestra el texto fijo, no el de ella
    assert r["respuesta"] == tx.PREG_NO_DICE
    _ia(monkeypatch, _json(dice=False, respuesta="La casa es verde.", cita="la casa es verde"))
    r = preguntas.preguntar("¿Otra?", SEGS)
    assert r["respuesta"] == tx.PREG_NO_DICE and "verde" not in json.dumps(r, ensure_ascii=False)


def test_respuesta_ilegible_es_error_claro(monkeypatch):
    from flow_lexa import preguntas, textos as tx
    _ia(monkeypatch, "esto no es json")
    r = preguntas.preguntar("¿Hola?", SEGS)
    assert not r["ok"] and r["aviso"] == tx.PREG_ERR_FORMATO
    _ia(monkeypatch, "```json\n" + _json(dice=False, respuesta="No.") + "\n```")
    assert preguntas.preguntar("¿Hola?", SEGS)["estado"] == "no_dice"


def test_transcripcion_enorme_se_recorta_y_sigue_citando(monkeypatch):
    from flow_lexa import preguntas
    segs = [{"t": i * 30, "quien": "Yo" if i % 2 else "Ana",
             "texto": f"Relleno número {i} sobre temas varios de la oficina y el clima. " * 3}
            for i in range(4000)]
    segs[2500]["texto"] = "El código del candado es siete cuatro uno nueve."
    visto = []
    _ia(monkeypatch, _json(dice=True, respuesta="7419.", cita="el codigo del candado es siete cuatro uno nueve"),
        visto=visto)
    r = preguntas.preguntar("¿Cuál es el código del candado?", segs)
    usuario = visto[0][1]
    enviado = usuario.split("Transcripción:\n", 1)[1]
    assert len(enviado) <= preguntas.MAX_CHARS_TRANS   # el tope es exacto, con números, horas y nombres
    assert len(enviado) > preguntas.MAX_CHARS_TRANS * 0.95      # y el cupo se aprovecha
    assert "[2501]" in usuario and "[2500]" in usuario and "[2502]" in usuario   # el tramo y lo que lo rodea
    nums = [int(l[1:l.index("]")]) for l in enviado.splitlines()]
    assert nums == sorted(nums)                        # en el orden de la grabación
    assert r["estado"] == "cita" and r["recortada"] and r["t"] == 2500 * 30
    assert isinstance(usuario, str)                    # solo texto


def test_tramo_gigante_y_pregunta_gigante_se_acotan(monkeypatch):
    from flow_lexa import preguntas
    visto = []
    _ia(monkeypatch, _json(dice=False, respuesta="No."), visto=visto)
    preguntas.preguntar("x" * 5000, [{"t": 0, "quien": "Yo", "texto": "palabra " * 50000}])
    assert len(visto[0][1]) < preguntas.MAX_CHARS_TRANS


def test_recorte_sin_palabras_en_comun_manda_el_principio_hasta_el_tope(monkeypatch):
    from flow_lexa import preguntas
    segs = [{"t": i * 30, "quien": "Hablante con nombre bien largo", "texto": f"Frase corta {i}."} for i in range(4000)]
    visto = []
    _ia(monkeypatch, _json(dice=False), visto=visto)
    r = preguntas.preguntar("¿Zzzz qqqq?", segs)
    enviado = visto[0][1].split("Transcripción:\n", 1)[1]
    assert r["recortada"] and enviado.startswith("[1] 00:00 ")
    assert preguntas.MAX_CHARS_TRANS - 80 < len(enviado) <= preguntas.MAX_CHARS_TRANS
    for n in (1, 100, 23999, 24000, 24001):       # justo en el borde tampoco se pasa
        tramos = preguntas._tramos(segs)
        idx, rec = preguntas.elegir_tramos(tramos, "zzzz", max_chars=n)
        assert rec and len(preguntas.armar_material(tramos, idx, "").split("Transcripción:\n", 1)[1]) <= n


def test_pequena_no_se_recorta(monkeypatch):
    from flow_lexa import preguntas
    _ia(monkeypatch, _json(dice=False, respuesta="No."))
    assert preguntas.preguntar("¿Algo?", SEGS)["recortada"] is False


def test_sin_clave_con_el_camino_real(monkeypatch):
    from flow_lexa import preguntas, resumen, textos as tx
    monkeypatch.setattr(resumen, "_fake", lambda: False)
    monkeypatch.setattr(resumen, "permitir", lambda: True)
    monkeypatch.setattr(resumen, "_leer_key", lambda: "")
    r = preguntas.preguntar("¿Algo?", SEGS)
    assert not r["ok"] and r["aviso"] == tx.PREG_ERR_KEY


def test_error_de_red_o_del_proveedor(monkeypatch):
    from flow_lexa import preguntas, resumen, textos as tx
    _ia(monkeypatch, None, "error")
    r = preguntas.preguntar("¿Algo?", SEGS)
    assert not r["ok"] and r["aviso"] == tx.PREG_ERR_RED

    def revienta(*a, **k):
        raise OSError("sin red")
    monkeypatch.setattr(resumen, "generar_texto", revienta)
    r = preguntas.preguntar("¿Algo?", SEGS)
    assert not r["ok"] and r["aviso"] == tx.PREG_ERR_RED

    # camino real: el proveedor falla al consultar
    monkeypatch.undo()
    from flow_lexa import resumen as rs

    class VL:
        @staticmethod
        def modelo_rapido():
            return "m"

        @staticmethod
        def consultar_texto(*a, **k):
            raise ConnectionError("sin red")
    monkeypatch.setattr(rs, "_fake", lambda: False)
    monkeypatch.setattr(rs, "permitir", lambda: True)
    monkeypatch.setattr(rs, "_leer_key", lambda: "k")
    monkeypatch.setattr(rs, "_importar_voz_llm", lambda: VL)
    monkeypatch.setattr(rs, "sumar", lambda *a, **k: None)
    r = preguntas.preguntar("¿Algo?", SEGS)
    assert not r["ok"] and r["aviso"] == tx.PREG_ERR_RED


def test_presupuesto_agotado_con_el_camino_real(monkeypatch):
    from flow_lexa import preguntas, resumen, textos as tx
    llamado = []
    monkeypatch.setattr(resumen, "permitir", lambda: False)
    monkeypatch.setattr(resumen, "_importar_voz_llm", lambda: llamado.append(1))
    r = preguntas.preguntar("¿Algo?", SEGS)
    assert not r["ok"] and r["aviso"] == tx.PREG_ERR_TOPE and not llamado


def test_la_ia_simulada_registra_gasto_por_el_mismo_camino(monkeypatch):
    """Con la IA fake de la app (sin red) la pregunta pasa por permitir() y sumar() como el resumen."""
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import preguntas, resumen
        cuenta = []
        monkeypatch.setattr(resumen, "sumar", lambda *a, **k: cuenta.append(1))
        r = preguntas.preguntar("¿Algo?", SEGS)
        assert r["ok"] and r["estado"] == "no_dice" and cuenta == [1]


def test_sin_pregunta_o_sin_transcripcion(monkeypatch):
    from flow_lexa import preguntas, textos as tx
    _ia(monkeypatch, _json(dice=False, respuesta="x"))
    assert preguntas.preguntar("  ", SEGS)["aviso"] == tx.PREG_VACIA
    assert preguntas.preguntar("¿Algo?", [])["aviso"] == tx.PREG_SIN_TRANS
    assert preguntas.preguntar("¿Algo?", [{"t": "x"}, "roto", None])["aviso"] == tx.PREG_SIN_TRANS


def test_guardar_reabrir_y_borrar(monkeypatch):
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import llamadas, preguntas
        lid = llamadas.guardar("Obra", "2026-10-24T10:00:00", 120, transcripcion=SEGS)
        assert llamadas.obtener(lid)["preguntas"] == []
        _ia(monkeypatch, _json(dice=True, respuesta="Quince de marzo.", cita="el quince de marzo"))
        r = preguntas.preguntar("¿Cuándo?", SEGS)
        e1 = llamadas.agregar_pregunta(lid, r)
        _ia(monkeypatch, _json(dice=False, respuesta="No se dice."))
        e2 = llamadas.agregar_pregunta(lid, preguntas.preguntar("¿Quién paga?", SEGS))
        assert (e1["id"], e2["id"]) == (1, 2)
        # no se guardan los errores
        assert llamadas.agregar_pregunta(lid, {"ok": False, "aviso": "x"}) is None
        # reabrir
        g = llamadas.obtener(lid)["preguntas"]
        assert [p["pregunta"] for p in g] == ["¿Cuándo?", "¿Quién paga?"]
        assert g[0]["cita"] == "el quince de marzo" and g[0]["quien"] == "Marta" and g[0]["t"] == 30
        assert llamadas.obtener(lid)["transcripcion"] == SEGS      # la transcripción no se toca
        # borrar una, luego todas
        assert llamadas.borrar_pregunta(lid, 1) and not llamadas.borrar_pregunta(lid, 1)
        assert [p["id"] for p in llamadas.obtener(lid)["preguntas"]] == [2]
        assert llamadas.borrar_preguntas(lid)
        assert llamadas.obtener(lid)["preguntas"] == []
        assert llamadas.agregar_pregunta(9999, r) is None


def test_deshacer_un_borrado_no_pisa_lo_que_se_pregunto_despues(monkeypatch):
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import llamadas
        lid = llamadas.guardar("Obra", "2026-10-24T10:00:00", 120, transcripcion=SEGS)
        for i in range(3):
            llamadas.agregar_pregunta(lid, {"ok": True, "pregunta": f"p{i}", "estado": "no_dice", "respuesta": "x"})
        antes = llamadas.obtener(lid)["preguntas"]
        assert llamadas.borrar_pregunta(lid, 3)
        llamadas.agregar_pregunta(lid, {"ok": True, "pregunta": "nueva", "estado": "no_dice", "respuesta": "x"})  # reusa el id 3
        assert llamadas.reponer_preguntas(lid, antes)
        g = llamadas.obtener(lid)["preguntas"]
        assert sorted(p["pregunta"] for p in g) == ["nueva", "p0", "p1", "p2"]
        assert len({p["id"] for p in g}) == 4
        assert llamadas.reponer_preguntas(lid, antes) and len(llamadas.obtener(lid)["preguntas"]) == 4   # dos veces no duplica
        llamadas.borrar_preguntas(lid)
        assert llamadas.reponer_preguntas(lid, antes)
        assert [p["pregunta"] for p in llamadas.obtener(lid)["preguntas"]] == ["p0", "p1", "p2"]
        assert not llamadas.reponer_preguntas(9999, antes)


def test_se_guardan_a_lo_sumo_50(monkeypatch):
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import llamadas
        lid = llamadas.guardar("Obra", "2026-10-24T10:00:00", 1, transcripcion=SEGS)
        for i in range(55):
            llamadas.agregar_pregunta(lid, {"ok": True, "pregunta": f"p{i}", "estado": "no_dice", "respuesta": "x"})
        g = llamadas.obtener(lid)["preguntas"]
        assert len(g) == 50 and g[-1]["pregunta"] == "p54"


def test_papelera_conserva_las_preguntas(monkeypatch):
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import llamadas, papelera
        lid = llamadas.guardar("Obra", "2026-10-24T10:00:00", 1, transcripcion=SEGS)
        llamadas.agregar_pregunta(lid, {"ok": True, "pregunta": "¿Cuándo?", "estado": "cita",
                                        "respuesta": "Marzo.", "cita": "el quince de marzo",
                                        "quien": "Marta", "t": 30})
        pid = papelera.tirar_llamada(lid, ahora=datetime.datetime(2026, 10, 24, tzinfo=datetime.timezone.utc))
        assert llamadas.obtener(lid) is None
        papelera.restaurar(pid)
        g = llamadas.obtener(lid)["preguntas"]
        assert len(g) == 1 and g[0]["cita"] == "el quince de marzo"


def test_formato_viejo_sigue_abriendo():
    """Base creada antes de existir la columna, y valores raros dentro de ella."""
    with tempfile.TemporaryDirectory(prefix="flow-lexa.") as tmp:
        _entorno(tmp)
        from flow_lexa import llamadas, store
        ruta = Path(store.db_path())
        ruta.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(ruta))
        conn.executescript("""
            CREATE TABLE llamadas (
                id INTEGER PRIMARY KEY, titulo TEXT NOT NULL, fecha TEXT NOT NULL,
                duracion INTEGER NOT NULL DEFAULT 0, resumen TEXT NOT NULL DEFAULT '',
                decisiones TEXT NOT NULL DEFAULT '[]', transcripcion TEXT NOT NULL DEFAULT '[]',
                audio_yo TEXT, audio_otra TEXT);
            INSERT INTO llamadas (titulo, fecha, transcripcion) VALUES ('Vieja', '2025-01-01', '[{"t": 1, "quien": "Yo", "texto": "hola"}]');
        """)
        conn.commit()
        conn.close()
        d = llamadas.obtener(1)
        assert d["titulo"] == "Vieja" and d["preguntas"] == []
        # valores raros: texto roto, no-lista, entradas sueltas, campos faltantes
        with store.conectar() as c:
            for raro in ("", "{no es json", "{}", "null", '["suelta", 3, {"x": 1}, {"pregunta": "¿Q?"}]'):
                c.execute("UPDATE llamadas SET preguntas = ? WHERE id = 1", (raro,))
                c.commit()
                g = llamadas.obtener(1)["preguntas"]
                assert isinstance(g, list)
        assert g == [{"id": 1, "pregunta": "¿Q?", "estado": "no_dice", "respuesta": "", "cita": "",
                      "quien": "", "t": 0.0, "fecha": "", "recortada": False}]
        assert llamadas.listar()          # la lista también abre
        # transcripción vieja con segmentos sin quien ni t
        from flow_lexa import preguntas
        assert preguntas.verificar_cita("hola buenas tardes", preguntas._tramos([{"texto": "Hola, buenas tardes a todos"}]))["t"] == 0.0


def test_textos_en_ambos_idiomas_y_sin_emojis():
    from flow_lexa import textos, textos_en
    claves = [k for k in dir(textos) if k.startswith("PREG_")]
    assert len(claves) >= 20
    for k in claves:
        assert k in textos_en.EN, k
        for v in (getattr(textos, k), textos_en.EN[k]):
            assert not any(ord(ch) > 0x2FFF for ch in v), (k, v)
