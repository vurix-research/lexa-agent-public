"""Gmail en el navegador donde está la cuenta: la pestaña Correo y Hoy abren la bandeja, un mail o un mail nuevo en
Chrome, con el perfil y la cuenta guardados en un archivo local (nunca en el repo):

    ~/.config/voz/barra-gmail.json   {"navegador": "google-chrome-stable", "perfil": "Profile 2", "cuenta": "vos@gmail.com"}

Sin archivo: Chrome con el perfil "usa" de lexa-piloto y la primera cuenta de ese perfil (/u/0/). Sin GTK ni red."""
import json
import os
import re
import shutil
from urllib.parse import quote

BASE = "https://mail.google.com/mail/"
_HILO = re.compile(r"[0-9a-f]{8,20}")
_CUENTA = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
_PERFIL = re.compile(r"[A-Za-z0-9 _.-]{1,40}")


def _ruta():
    return os.environ.get("LEXA_BARRA_GMAIL") or os.path.expanduser("~/.config/voz/barra-gmail.json")


def _ruta_piloto():
    return os.environ.get("LEXA_BARRA_NAVEGADOR") or os.path.expanduser("~/.local/share/lexa-piloto/navegador.json")


def _json(ruta):
    try:
        with open(ruta, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def config():
    """{"navegador", "perfil", "cuenta"}: lo del archivo local, ya validado. Lo que falte o venga raro queda en None
    (navegador: google-chrome-stable; perfil: el que usa lexa-piloto)."""
    d = _json(_ruta())
    nav = d.get("navegador")
    c = {"navegador": nav.strip() if isinstance(nav, str) and re.fullmatch(r"[A-Za-z0-9._/-]{1,80}", nav.strip()) else "google-chrome-stable",
         "perfil": None, "cuenta": None}
    if isinstance(d.get("cuenta"), str) and _CUENTA.fullmatch(d["cuenta"].strip()):
        c["cuenta"] = d["cuenta"].strip()
    perfil = d.get("perfil")
    if not isinstance(perfil, str) or not perfil.strip():
        p = _json(_ruta_piloto())
        perfil = (p.get("perfiles") or {}).get(p.get("usa")) if isinstance(p.get("perfiles"), dict) else None
    if isinstance(perfil, str) and _PERFIL.fullmatch(perfil.strip()):
        c["perfil"] = perfil.strip()
    return c


def url(hilo=None, asunto=None, redactar=False, cfg=None):
    """El link de Gmail: un mail nuevo, un hilo (por su id hexadecimal), la búsqueda de un asunto o, sin nada, la bandeja.
    Con la cuenta guardada va `?authuser=<cuenta>`: abre esa cuenta aunque el perfil tenga varias."""
    cuenta = (cfg or config()).get("cuenta")
    raiz = BASE + ("?authuser=" + quote(cuenta, safe="@._-+") if cuenta else "u/0/")
    if redactar:
        return raiz + ("&" if cuenta else "?") + "view=cm&fs=1"
    hilo = str(hilo or "").strip().lower()
    if _HILO.fullmatch(hilo):
        return raiz + "#all/thread-f:%d" % int(hilo, 16)      # el mismo formato que da la API de Gmail en su viewUrl
    a = " ".join(str(asunto or "").replace('"', " ").split())
    if a:
        return raiz + "#search/" + quote('subject:("%s")' % a, safe="")
    return raiz + "#inbox"


def comando(destino, cfg=None):
    """La orden que abre `destino` en el navegador y perfil guardados (con abrir-aqui si está), o None si ese navegador
    no está instalado: ahí quien llama abre el link como cualquier otro. Va en ventana nueva: si el navegador ya está
    abierto en otro escritorio, una pestaña se abriría allá y acá no se vería nada."""
    c = cfg or config()
    if not shutil.which(c["navegador"]):
        return None
    cmd = [c["navegador"]] + (["--profile-directory=" + c["perfil"]] if c.get("perfil") else []) + ["--new-window", destino]
    aqui = shutil.which("abrir-aqui")
    return ([aqui] if aqui else []) + cmd
