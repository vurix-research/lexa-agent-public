"""Accesos de Google (calendario y correo) en el llavero. Siempre con llavero falso y carpeta temporal."""
import contextlib
import json
import os
import tempfile
from pathlib import Path

from tests.test_cifrado_claves import LlaveroFalso

TOK = {"access_token": "a1", "refresh_token": "r1", "token_type": "Bearer", "expira": "", "cuenta": "x@y.z"}


class _Ll(LlaveroFalso):
    def guardar(self, n, v):
        if self.rompe:
            return False
        self.d[n] = v
        return True


@contextlib.contextmanager
def _entorno(ll):
    from flow_lexa import gcal
    viejo = os.environ.get("FLOW_LEXA_GCAL_DIR")
    with tempfile.TemporaryDirectory() as d:
        os.environ["FLOW_LEXA_GCAL_DIR"] = d
        gcal.set_llavero(ll)
        try:
            yield gcal, Path(d)
        finally:
            gcal.set_llavero(None)
            if viejo is None:
                os.environ.pop("FLOW_LEXA_GCAL_DIR", None)
            else:
                os.environ["FLOW_LEXA_GCAL_DIR"] = viejo


def test_archivo_pasa_al_llavero_y_se_borra():
    ll = _Ll()
    with _entorno(ll) as (g, d):
        for n in g.ACCESOS:
            (d / f"{n}.json").write_text(json.dumps(TOK))
        assert g.cifrar_accesos() == []
        assert not list(d.glob("*.json"))
        assert g.leer_tokens() == TOK and set(ll.d) == {"GCAL_CLIENT", "GCAL_TOKENS", "GCAL_MAIL", "GCAL_LECTURA"}


def test_llavero_que_falla_no_pierde_nada():
    with _entorno(_Ll(rompe_guardar=True)) as (g, d):
        (d / "tokens.json").write_text(json.dumps(TOK))
        assert g.cifrar_accesos() == ["tokens"] and g.leer_tokens() == TOK
        g._guardar_tokens({"access_token": "a2"})
        assert json.loads((d / "tokens.json").read_text())["refresh_token"] == "r1"


def test_renovar_conserva_refresh_y_archivo_viejo_no_lo_pisa():
    with _entorno(_Ll()) as (g, d):
        g._guardar_tokens(TOK)
        g._guardar_tokens({"access_token": "a2"})
        assert g.leer_tokens()["refresh_token"] == "r1"
        (d / "tokens.json").write_text(json.dumps({"access_token": "a3", "refresh_token": ""}))
        t = g.leer_tokens()
        assert (t["access_token"], t["refresh_token"]) == ("a3", "r1") and not (d / "tokens.json").exists()


def test_borrar_saca_de_los_dos_lados():
    ll = _Ll()
    with _entorno(ll) as (g, d):
        g.guardar_client("id", "sec")
        g._guardar_tokens(TOK)
        assert g.leer_client() == {"client_id": "id", "client_secret": "sec"} and g.logueado()
        g.borrar_accesos()
        assert not ll.d and not g.logueado() and g.leer_client() is None


def test_carpeta_de_prueba_nunca_usa_el_llavero_real():
    from flow_lexa import gcal
    assert gcal._llavero(Path("/tmp/otra/tokens.json")) is None
