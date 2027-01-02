"""Claude Code por voz, para voz-manos: abrirlo en una carpeta, pedirle algo y copiar lo último que dijo. Usa tu plan de Claude (la
terminal de siempre), no la API de Lexa. m es el módulo voz-manos."""
import os
import re
import shutil
import subprocess
import sys
from urllib.parse import unquote_plus

BIN = os.path.dirname(os.path.realpath(__file__))


def es_claude_code(ventana):
    """Claude Code pone en el título "Claude Code" o el nombre de la charla con un dibujito adelante (✳, ◑, ⠂...)."""
    return bool(re.search(r"claude code|^[✳✻✽✶✢·◐◓◑◒\u2800-\u28ff]\s", str(ventana.get("title") or ""), re.I))


def ultima_claude(m):
    """Última respuesta de Claude Code (transcript local, 0 tokens)."""
    if m.prueba() and os.environ.get("VOZ_CLAUDE_DIR") is None:
        m.anotar("voz-claude-ultima")
        return os.environ.get("VOZ_MANOS_CLAUDE", "")
    try:
        r = subprocess.run([sys.executable, os.path.join(BIN, "voz-claude-ultima")],
                           capture_output=True, text=True, timeout=5)
        return r.stdout if r.returncode == 0 else ""
    except Exception:
        return ""


def claude_ultima(m, donde):
    """Copia la última respuesta de Claude al portapapeles; 'actual' la deja ahí, izquierda/derecha
    enfoca esa terminal y la pega con Sí/No. Nunca manda Enter ni sale a la IA."""
    if donde not in ("copiar", "actual", "izquierda", "derecha"):
        m.avisar("Decime dónde pegarlo")
        return 2
    texto = ultima_claude(m)
    if not texto.strip():
        m.avisar("No encuentro ninguna respuesta de Claude")
        return 1
    if m.prueba():
        m.anotar("wl-copy")
    else:
        m.voz_portapapeles.escribir(texto.encode("utf-8"))
    if donde == "copiar":
        m.avisar("Copié lo que dijo Claude")
        return 0
    if donde == "actual":
        return m.tecla("pegar")
    terms = m.terminales_visibles()
    if len(terms) < 2:
        m.avisar("Necesito dos terminales en este workspace")
        return 1
    destino = terms[0 if donde == "izquierda" else -1]
    m.enfocar(destino.get("address") or "")
    if not es_claude_code(destino) and not m.confirmar_pegar_terminal():
        m.avisar("No pegué nada")
        return 1
    m.wtype_args(["-M", "ctrl", "-M", "shift", "-k", "v", "-m", "shift", "-m", "ctrl"])
    return 0


def terminal(carpeta, *claude):
    """La orden para abrir Claude Code en una terminal nueva, con la primera que haya."""
    for nombre, args in (("alacritty", ["--working-directory", carpeta, "-e"]), ("kitty", ["--directory", carpeta]),
                         ("foot", ["--working-directory", carpeta]), ("konsole", ["--workdir", carpeta, "-e"])):
        if shutil.which(nombre):
            return [nombre, *args, "claude", *claude]
    return ["xdg-terminal-exec", "claude", *claude]


def donde(m, q):
    """La carpeta nombrada: una tuya ("imágenes", "descargas") o un proyecto. Sin nombre, tu carpeta personal."""
    import voz_apps
    q = q.strip()
    return (voz_apps.carpeta(q) if q else "") or m.carpeta_proyecto(q)


def lanzar(m, argv):
    if m.prueba():
        m.anotar(" ".join(argv))
        return
    if not shutil.which("claude"):
        m.avisar("No encuentro Claude Code en esta compu. Instalalo y probá de nuevo")
        return
    # Sin la clave de la API: así usa tu plan.
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "ANTHROPIC_API_KEY", "LD_PRELOAD")}
    subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, env=env)


def claude_abrir(m, q, pegar):
    """Abre Claude Code en la carpeta. Con pegar, espera la ventana y pega lo copiado ahí (nunca Enter)."""
    carpeta = donde(m, q)
    if not carpeta:
        m.avisar(f"No encontré la carpeta {q.strip()}")
        return 1
    antes = {c.get("address") for c in m.clientes()}
    lanzar(m, terminal(carpeta))
    if not pegar:
        return 0
    c = m.esperar_ventana(lambda w: m.en_terminal(str(w.get("class") or "")) and es_claude_code(w)
                          and (m.prueba() or w.get("address") not in antes), 25, extra=2.0)
    if not c:
        m.avisar("Claude no abrió a tiempo: no pegué nada")
        return 1
    m.wtype_args(["-M", "ctrl", "-M", "shift", "-k", "v", "-m", "shift", "-m", "ctrl"])
    return 0


def claude_pedir(m, q, texto):
    """Abre Claude Code en la carpeta ya con el pedido hecho. Los permisos los pide él, en su ventana."""
    carpeta = donde(m, q)
    if not carpeta:
        m.avisar(f"No encontré la carpeta {q.strip()}")
        return 1
    lanzar(m, terminal(carpeta, "--", texto))
    m.avisar(f"Se lo pedí a Claude en {os.path.basename(carpeta) if carpeta != os.path.expanduser('~') else 'tu carpeta personal'}.")
    return 0


def comando(m, cmd, args):
    """Código de salida, o None si la orden no es de Claude."""
    if cmd == "claude-abrir" and len(args) <= 2:
        resto = [a for a in args if a != "pegar"]
        return claude_abrir(m, unquote_plus(resto[0]) if resto else "", "pegar" in args)
    if cmd == "claude-pedir" and len(args) == 2:
        return claude_pedir(m, m.decodificar(args[0]) if args[0] != "-" else "", m.decodificar(args[1]))
    if cmd == "claude-ultima" and len(args) == 1:
        return claude_ultima(m, args[0])
    return None
