"""ES_CLAVE de instalar-lexa: solo el prompt de sudo recibe la contraseña."""
import os
import re
import subprocess
from pathlib import Path

SRC = (Path(__file__).resolve().parents[2] / "instalar-lexa").read_text()


def _es_clave():
    m = re.search(r'^ES_CLAVE = (re\.compile\(.*\))$', SRC, re.M)
    assert m, "no encontré ES_CLAVE en instalar-lexa"
    return eval(m.group(1), {"re": re})


def test_prompts():
    r = _es_clave()
    assert r.search("[sudo] password for ana:")
    assert r.search("[sudo: authenticate] Password:")
    assert not r.search("Password for 'https://github.com':")
    assert not r.search("Enter passphrase:")


def test_hijo_en_ingles_y_sin_prompt_git():
    assert 'os.environ["LC_ALL"] = "C.UTF-8"' in SRC
    assert 'GIT_TERMINAL_PROMPT"] = "0"' in SRC


def _tar_del_paquete(fuente, uid):
    m = re.search(r"^tar_del_paquete\(\) \{\n.*?^\}", SRC, re.M | re.S)
    assert m, "no encontré tar_del_paquete en instalar-lexa"
    guion = f"stat() {{ echo {uid}; }}\n{m.group(0)}\ntar_del_paquete"
    return subprocess.run(["bash", "-c", guion], env={**os.environ, "FUENTE_TAR": fuente}).returncode == 0


def test_solo_el_tar_del_paquete_va_sin_firma_aparte():
    # el .deb/.rpm no trae lexa.tar.gz.asc: si se lo pide, nadie puede instalar desde el paquete (pasó desde el 2026-12-12)
    inicia = (Path(__file__).resolve().parents[2] / "packaging" / "lexa-iniciar").read_text()
    assert 'PAQ="${LEXA_PAQUETE_DIR:-/usr/share/lexa}"' in inicia and 'LEXA_FUENTE_TAR="file://$PAQ/lexa.tar.gz"' in inicia
    del_paquete = "file:///usr/share/lexa/lexa.tar.gz"
    assert _tar_del_paquete(del_paquete, 0)
    assert not _tar_del_paquete(del_paquete, 1000)
    for otra in ("file:///tmp/lexa.tar.gz", "https://github.com/x/lexa.tar.gz", del_paquete + ".x"):
        assert not _tar_del_paquete(otra, 0)
