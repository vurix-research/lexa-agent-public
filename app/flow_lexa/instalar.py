"""Lo que `arreglar` no puede hacer solo porque pide la contraseña o preguntas: se corre en una terminal a la vista.

Lexa no usa sudo ni ve la contraseña: la persona lee qué se va a hacer, acepta y la escribe en esa ventana.
Los comandos salen fijos de este módulo y de distro.py; nunca de texto del usuario, de la voz o de la IA.
"""
import os
import shlex
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from flow_lexa import arreglar, distro
from flow_lexa import textos as tx
from flow_lexa.paths import es_test

URL_DICTADO = "https://hyprwhspr.com"
URL_LEXA = "https://github.com/vurix-research/lexa-agent-public#readme"

# Permiso para simular teclas: solo escribir en uinput y solo para quien tiene la sesión abierta. No usa el grupo
# input, que además deja leer el teclado a cualquier programa y obliga a volver a entrar a la sesión.
_REGLA = 'KERNEL=="uinput", SUBSYSTEM=="misc", TAG+="uaccess", OPTIONS+="static_node=uinput"'
CMD_PERMISO = (f"echo '{_REGLA}' | sudo tee /etc/udev/rules.d/70-lexa-uinput.rules >/dev/null"
               " && echo uinput | sudo tee /etc/modules-load.d/lexa-uinput.conf >/dev/null"
               " && sudo modprobe uinput && sudo udevadm control --reload"
               " && sudo udevadm trigger --action=change --sysname-match=uinput && sudo udevadm settle")

# programa -> lo que va antes del comando
_TERMINALES = (
    ("xdg-terminal-exec", []), ("kitty", []), ("alacritty", ["-e"]), ("foot", []), ("ghostty", ["-e"]),
    ("konsole", ["-e"]), ("gnome-terminal", ["--wait", "--"]), ("ptyxis", ["--"]), ("kgx", ["--"]),
    ("wezterm", ["start", "--"]), ("xfce4-terminal", ["--disable-server", "-x"]), ("xterm", ["-e"]),
)

# El resultado va a un archivo: la mayoría de las terminales no devuelven el código de lo que corrieron.
_GUION = ('printf "%s\\n\\n" "$2"; eval "$1"; rc=$?; echo "$rc" > "$5"; echo; '
          'if [ $rc -eq 0 ]; then echo "$3"; else echo "$4"; fi; read -r _; exit $rc')


def _repo_voz():
    try:
        return Path((Path.home() / ".config" / "voz" / "repo").read_text(encoding="utf-8").strip())
    except OSError:
        return None


def _cmd_dictado(which=None, repo_fn=None):
    """(comando, con_ventanas): el instalador de Lexa contesta solo las preguntas de hyprwhspr, con ventanas simples.
    Sin él (instalación a mano), el de hyprwhspr en una terminal."""
    repo = (repo_fn or _repo_voz)()
    guion = Path(repo) / "instalar-lexa" if repo else None
    if guion and guion.is_file():
        return f"LEXA_SOLO_DICTADO=1 LEXA_IDIOMA={tx.IDIOMA_ACTUAL} bash {shlex.quote(str(guion))}", True
    return None, False


def pendiente(arreglo_id, which=None, run=None, grupos_fn=None, repo_fn=None, uinput_fn=None):
    """Lo que falta y necesita a la persona: {id, titulo, detalle, comando, url, sigue, boton, ventanas}, o None.
    ventanas: el comando muestra sus propias ventanas, sin terminal.
    sigue: al terminar hay que volver a correr el arreglo. BLOQUEA: usar en hilo."""
    w = which or shutil.which

    def paso(titulo, detalle, comando=None, url=None, sigue=True, boton=None, ventanas=False):
        return {"id": arreglo_id, "titulo": titulo, "detalle": detalle, "comando": comando, "url": url,
                "sigue": sigue, "boton": boton, "ventanas": ventanas}

    if arreglo_id == "hyprwhspr":
        hay_unidad = arreglar._unidad_existe("hyprwhspr", run)
        propio, ventanas = _cmd_dictado(w, repo_fn)
        if propio and not hay_unidad:
            return paso(tx.INST_DICTADO, tx.INST_DICTADO_SOLO, propio, ventanas=ventanas)
        if not w("hyprwhspr") and not hay_unidad:
            if distro.gestor(w) == "pacman" and not (w("paru") or w("yay")):
                return paso(tx.INST_DICTADO, tx.INST_DICTADO_WEB, url=URL_DICTADO)
            return paso(tx.INST_DICTADO, tx.INST_DICTADO_DET, distro.comando_hyprwhspr(w))
        if not hay_unidad:
            return paso(tx.INST_DICTADO_FIN, tx.INST_DICTADO_FIN_DET, "hyprwhspr setup")
    elif arreglo_id == "ydotool":
        if not w("ydotool"):
            return paso(tx.INST_ESCRIBIR, tx.INST_ESCRIBIR_DET, distro.comando_instalar("ydotool", w))
        if not arreglar.puede_teclado(grupos_fn, uinput_fn):
            return paso(tx.INST_PERMISO, tx.INST_PERMISO_DET, CMD_PERMISO, boton=tx.INST_PERMISO_BOTON)
    elif arreglo_id == "piper":
        repo = (repo_fn or _repo_voz)()
        if repo and (Path(repo) / "voice" / "install.sh").is_file():
            return paso(tx.INST_VOZ, tx.INST_VOZ_DET, tx.SIST_CMD_PIPER.split("   #")[0])
    elif arreglo_id == "voz":
        # Instalación «lite» o a medias: falta el agente de voz entero (`voz`). Lo pone el instalador del repo.
        repo = (repo_fn or _repo_voz)()
        guion = Path(repo) / "install.sh" if repo else None
        if guion and guion.is_file() and (Path(repo) / "voice" / "install.sh").is_file():
            return paso(tx.INST_LEXA_VOZ, tx.INST_LEXA_VOZ_DET, f"bash {shlex.quote(str(guion))}", sigue=False)
        return paso(tx.INST_LEXA_VOZ, tx.INST_LEXA_VOZ_WEB, url=URL_LEXA, sigue=False)
    return None


def terminal(which=None):
    """Comienzo del comando para abrir una terminal, o None si no se reconoce ninguna."""
    w = which or shutil.which
    for nombre, args in _TERMINALES:
        if w(nombre):
            return [nombre, *args]
    return None


def abrir(comando, which=None, popen=None, ventanas=False):
    """Abre la terminal con el comando y devuelve (proceso, archivo del resultado), o None si no hay terminal.
    ventanas=True: el comando ya trae las suyas y corre sin terminal."""
    if popen is None and es_test():
        return None
    if ventanas:
        res = Path(tempfile.mkdtemp(prefix="lexa-instalar.")) / "rc"
        proc = (popen or subprocess.Popen)(
            ["bash", "-c", 'eval "$1"; echo "$?" > "$2"', "lexa", comando, str(res)], start_new_session=True,
            cwd=os.path.expanduser("~"), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL)
        return proc, res
    base = terminal(which)
    if not base:
        return None
    res = Path(tempfile.mkdtemp(prefix="lexa-instalar.")) / "rc"
    proc = (popen or subprocess.Popen)(
        [*base, "bash", "-c", _GUION, "lexa", comando, tx.INST_VENTANA, tx.INST_VENTANA_OK, tx.INST_VENTANA_MAL,
         str(res)],
        start_new_session=True, cwd=os.path.expanduser("~"))
    return proc, res


def esperar(abierta, tope_s=3600, gracia_s=600, paso_s=0.5):
    """True si se instaló, False si falló, None si cerraron la ventana. BLOQUEA: usar en hilo.
    gracia_s: algunas terminales vuelven enseguida y siguen en otro proceso."""
    proc, res = abierta
    fin = time.monotonic() + tope_s
    cerrada = None
    try:
        while time.monotonic() < fin:
            try:
                return int(res.read_text().strip()) == 0
            except (OSError, ValueError):
                pass
            rc = proc.poll()
            if rc is not None:
                if rc != 0:
                    return False
                cerrada = cerrada or time.monotonic()
                if time.monotonic() - cerrada > gracia_s:
                    return None
            time.sleep(paso_s)
        return None
    finally:
        shutil.rmtree(res.parent, ignore_errors=True)
