"""Resumen de llamadas con el modelo de esta compu: el texto no sale a la IA de internet, ni siquiera si falla."""
import json
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_fase2 import _entorno  # noqa: E402

BIEN = {"tipo": "llamada", "titulo": "Web de la panadería", "resumen": "Marta quiere una web.",
        "tareas": [{"texto": "Mandar el contrato mañana", "responsable": "Yo"}],
        "decisiones": ["Sale 1.450 dólares"], "calidad": "buena"}


class _Falso:
    """Servidor de mentira en un puerto libre; anota lo que le piden."""

    def __init__(self, respuestas):
        self.pedidos, cola = [], list(respuestas)

        class H(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def _json(self, d, codigo=200):
                raw = json.dumps(d).encode()
                self.send_response(codigo)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self):
                self._json({"status": "ok"})

            def do_POST(h):  # noqa: N805
                self.pedidos.append(json.loads(h.rfile.read(int(h.headers["Content-Length"]))))
                r = cola.pop(0)
                if r is None:
                    return h._json({"error": "sin memoria"}, 500)
                h._json({"choices": [{"message": {"content": r if isinstance(r, str) else json.dumps(r)}}]})
        self.srv = HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()


def _con(respuestas, hacer, prendido="1"):
    with tempfile.TemporaryDirectory() as tmp:
        _entorno(tmp)
        os.environ["FLOW_LEXA_RESUMEN_LOCAL"] = prendido
        from flow_lexa import resumen
        falso, nube = _Falso(respuestas), []
        viejo = {k: getattr(resumen, k) for k in ("_fake", "LOCAL_URL", "LOCAL_SERVICIO", "_pedir", "_pedir_mapa",
                                                  "permitir", "sumar", "_leer_key")}
        try:
            resumen._fake = lambda: False
            resumen.LOCAL_URL = f"http://127.0.0.1:{falso.srv.server_port}"
            resumen.LOCAL_SERVICIO = "servicio-que-no-existe-lexa-test"
            resumen._pedir = resumen._pedir_mapa = lambda *a, **k: nube.append(a) or {"texto": json.dumps(BIEN)}
            resumen.permitir, resumen._leer_key = (lambda: True), (lambda: "k")
            resumen.sumar = lambda *a, **k: nube.append("gasto")
            return hacer(resumen), falso.pedidos, nube
        finally:
            for k, v in viejo.items():
                setattr(resumen, k, v)
            os.environ["FLOW_LEXA_RESUMEN_LOCAL"] = "0"
            falso.srv.shutdown()


def test_va_a_la_compu_y_no_a_internet():
    d, pedidos, nube = _con([BIEN], lambda r: r.resumir("[00:01] Yo: hola Marta"))
    assert d["ok"] and d["titulo"] == "Web de la panadería" and d["tareas"][0]["responsable"] == "Yo"
    assert d["tipo"] == "llamada" and d["plantilla"]
    assert len(pedidos) == 1 and "hola Marta" in pedidos[0]["messages"][1]["content"]
    assert pedidos[0]["response_format"]["type"] == "json_schema"
    assert nube == []


def test_si_falla_no_se_manda_a_internet():
    for malo in (None, "", "{cortado"):
        d, _pedidos, nube = _con([malo], lambda r: r.resumir("[00:01] Yo: algo privado"))
        assert d["ok"] is False and nube == []


def test_llamada_larga_va_en_partes_y_se_une():
    largo = "\n".join(f"[00:{i % 60:02d}] Yo: frase número {i} de una charla larga." for i in range(1600))
    d, pedidos, nube = _con([BIEN] * 9, lambda r: r.resumir(largo))
    from flow_lexa import resumen
    n = len(resumen.partir_texto(largo, resumen.LOCAL_CHARS))
    assert d["ok"] and n > 1 and len(pedidos) == n + 1 and nube == []
    assert "Mandar el contrato" in pedidos[-1]["messages"][1]["content"]  # las tareas de cada parte llegan al final


def test_si_falta_una_parte_no_hay_resumen_a_medias():
    largo = "\n".join(f"[00:{i % 60:02d}] Yo: frase número {i} de una charla larga." for i in range(1600))
    d, _pedidos, nube = _con([BIEN, None], lambda r: r.resumir(largo))
    assert d["ok"] is False and nube == []


def test_apagado_sigue_como_siempre():
    d, pedidos, nube = _con([], lambda r: r.resumir("[00:01] Yo: hola"), prendido="0")
    assert d["ok"] and pedidos == [] and len(nube) == 2  # el pedido y su gasto


def test_lo_que_quedo_sin_dueno_y_lo_dudoso_se_leen_en_el_resumen():
    suelto = {**BIEN, "sin_dueno": ["Alquilar el sonido"], "dudoso": ["El catering saldría 900, falta confirmarlo"]}
    d, pedidos, _nube = _con([suelto], lambda r: r.resumir("[00:01] Yo: hola Marta"))
    assert d["resumen"].splitlines()[-2:] == ["- Sin dueño: Alquilar el sonido", "- Dudoso: El catering saldría 900, falta confirmarlo"]
    from flow_lexa import resumen
    assert "Sin dueño" in resumen.separar_resumen(d["resumen"])[0]  # la app no las filtra
    forma = pedidos[0]["response_format"]["json_schema"]["schema"]
    assert {"sin_dueno", "dudoso"} <= set(forma["required"])
    claro = {**BIEN, "sin_dueno": [], "dudoso": [" "]}
    d, _pedidos, _nube = _con([claro], lambda r: r.resumir("[00:01] Yo: hola Marta"))
    assert d["resumen"] == BIEN["resumen"]  # si quedó todo claro, no avisa nada
