"""Lexa aprende sola de la charla: una frase que no entendió como orden y que la IA resolvió con una orden que salió
("entrame en el workspace 2" -> "andá al workspace 2") queda anotada, y la próxima vez se hace directo, sin pensar.
Si después la corregís ("no, eso no", "te equivocaste"), se borra. Todo local, a la vista y editable:
Lexa/Aprendido.md, al lado de Memoria.md (Obsidian si hay, si no la carpeta de datos de la app). Borrar una línea la olvida.
VOZ_CHARLA_APRENDIDO=ruta cambia el archivo; vacío lo apaga. Con VOZ_CHARLA_FAKE=1 (pruebas) está apagado."""
import json
import os
import re
import time
import unicodedata

MAX_FRASES = 200
MIN_PALABRAS, MAX_PALABRAS = 2, 14
MAX_ORDEN = 90
REPETIDA_S = 60      # la dijo de nuevo enseguida: la vez anterior quizá no salió bien, que la piense la IA
CORREGIR_S = 90      # "no, eso no" hasta 90 s después borra lo recién aprendido
CABECERA = """# Lo que Lexa aprendió a hacer

Frases que le dijiste charlando y la orden que hizo. La próxima vez las hace directo. Borrá una línea para que la olvide.

"""
_LINEA = re.compile(r"^- (.+?) → (.+?)(?: \((\d{4}-\d{2}-\d{2})\))?$")
_NUM = re.compile(r"\b\d{1,2}\b")
# Corrección de lo que acaba de hacer. "no sé" o "no me gusta" no corrigen nada: el "no" tiene que ir solo o con coma.
_CORRIGE = re.compile(r"^\W*(?:(?:lexa|che|ay|uh|ah)\W+)?(?:no+\s*(?:[,.!]|$)|no\s+no\b|eso\s+no\b|no\s+(?:era|es)\s+eso|"
                      r"no\s+te\s+(?:pedi|dije)\s+eso|yo\s+no\s+(?:te\s+)?(?:dije|pedi)\s+eso|mal\W*$|"
                      r"nada\s+que\s+ver|(?:no){2,}\b|te\s+(?:equivocaste|confundiste)|(?:estas?|esta)\s+(?:mal|equivocada)|deshac\w*|volve\s+(?:a\s+)?como\s+estaba)")
# Palabras que no sirven para ver si la orden tiene que ver con la frase.
_VACIAS = set("""que con por para los las del una uno unos unas este esta esto ese esa eso aca ahi alla mas muy
algo todo nada porfa favor lexa dale bueno ahora quiero queria podes puedes necesito me te le lo la el en al de y o a""".split())


def _plano(t):
    t = unicodedata.normalize("NFKD", (t or "").casefold())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9ñ ]", " ", t).split())


def ruta():
    env = os.environ.get("VOZ_CHARLA_APRENDIDO")
    if env is not None:
        return env or None
    if os.environ.get("VOZ_CHARLA_FAKE") == "1":
        return None
    try:
        import voz_memoria
        return os.path.join(voz_memoria._base_lexa(), "Aprendido.md")
    except Exception:
        return None


def _ruta_ultimo():
    r = ruta()
    return os.path.join(os.path.dirname(r), ".aprendido-ultimo.json") if r else None


def clave(frase):
    """La frase como la compara Lexa: sin la palabra clave ni muletillas, y el número como {n}."""
    t = _plano(frase)
    try:
        import voz_clave
        t = voz_clave.quitar_muletillas(voz_clave.quitar_palabra_clave_todas(voz_clave.normalizar(frase))[0])
        t = _plano(t)
    except Exception:
        pass
    return _NUM.sub("{n}", t)


def leer():
    """[(clave, orden, fecha)] en el orden en que se aprendió."""
    r = ruta()
    if not r:
        return []
    try:
        with open(r, encoding="utf-8") as f:
            lineas = f.read().splitlines()
    except OSError:
        return []
    out = []
    for l in lineas:
        m = _LINEA.match(l.strip())
        if m:
            out.append((m.group(1).strip(), m.group(2).strip(), m.group(3) or ""))
    return out


def _guardar(items):
    r = ruta()
    if not r:
        return
    items = items[-MAX_FRASES:]
    os.makedirs(os.path.dirname(r), exist_ok=True)
    tmp = f"{r}.{os.getpid()}.tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(CABECERA + "".join(f"- {c} → {o}" + (f" ({d})" if d else "") + "\n" for c, o, d in items))
    os.replace(tmp, r)


def _leer_ultimo():
    try:
        with open(_ruta_ultimo(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def _poner_ultimo(d):
    p = _ruta_ultimo()
    if not p:
        return
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
    except OSError:
        pass


def _ahora():
    try:
        return float(os.environ["VOZ_CHARLA_AHORA"])   # reloj de mentira para las pruebas
    except (KeyError, ValueError):
        return time.time()


def _palabras(t):
    return {w for w in _plano(t).replace("{n}", " ").split() if len(w) >= 3 and w not in _VACIAS}


def _tiene_que_ver(frase, orden):
    """La orden comparte algo con la frase (una palabra o el número). "y el otro también" -> "cerrá Spotify"
    depende de la charla: eso no se aprende."""
    nf, no = set(_NUM.findall(frase)), set(_NUM.findall(orden))
    if nf & no:
        return True
    pf, po = _palabras(frase), _palabras(orden)
    return any(a[:5] == b[:5] for a in pf for b in po)


# Verbos y palabras de orden que la IA puede poner aunque no los dijiste ("entrame en el 2" -> "andá al workspace 2").
_DE_ORDEN = set("""anda abri abrir abrime entra entrar entrame busca buscar buscame mostra mostrame pone poner poneme cerra cerrar
move mover mova manda mandar lleva llevar llevame pasa pasar baja bajar subi subir hace clic click dale play pausa segui volve
cambia saca quita deja workspace escritorio ventana pagina pestana video""".split())


def _agrega_algo(frase, orden):
    """La orden nombra algo que no dijiste: "dejame ver las series" -> "entrá a Netflix y mostrame las series" sale de lo
    que venían hablando, no de la frase. Eso no sirve como atajo: otro día "las series" puede ser otra cosa."""
    pf = _palabras(frase)
    return any(w not in _DE_ORDEN and not any(w[:5] == b[:5] for b in pf) for w in _palabras(orden))


def _orden_local(orden):
    """La orden la entiende el match local, sin IA, y no es peligrosa: si no, no sirve como atajo."""
    try:
        import voz_charla_clasificar as clase
        tipo, datos = clase.clasificar(orden, aprendido=False)
        if tipo != "ORDEN" or not datos:
            return False
        return clase.resolver(datos, ia=False)[0] == "MATCH"
    except Exception:
        return False


def anotar(frase, orden, era_charla=None):
    """Guarda frase -> orden si vale la pena. True si quedó anotada."""
    if not ruta() or not isinstance(frase, str) or not isinstance(orden, str):
        return False
    frase, orden = " ".join(frase.split()), " ".join(orden.split())
    c = clave(frase)
    n_pal = len(c.split())
    if not (MIN_PALABRAS <= n_pal <= MAX_PALABRAS) or not orden or len(orden) > MAX_ORDEN or "→" in frase + orden:
        return False
    try:
        from voz_seguridad import sospechoso
        if sospechoso(frase) or sospechoso(orden):
            return False
    except Exception:
        pass
    if not _tiene_que_ver(frase, orden) or _agrega_algo(frase, orden):
        return False
    if era_charla is None:
        try:
            import voz_charla_clasificar as clase
            era_charla = clase.clasificar(frase, aprendido=False)[0] == "CHARLA"
        except Exception:
            era_charla = False
    if not era_charla:
        return False     # ya era una orden: no hace falta atajo
    # El número de la frase pasa a la orden: "entrame en el 3" hace "andá al workspace 3".
    nums = _NUM.findall(clave_literal(frase))
    plantilla = _plano(orden)
    if len(nums) == 1 and nums[0] in _NUM.findall(plantilla):
        plantilla = re.sub(rf"\b{nums[0]}\b", "{n}", plantilla)
    elif nums:
        c = clave_literal(frase)     # el número no pasa a la orden (o hay varios): se guarda tal cual
    if not _orden_local(plantilla.replace("{n}", nums[0]) if "{n}" in plantilla else plantilla):
        return False
    items = [i for i in leer() if i[0] != c]
    items.append((c, plantilla, time.strftime("%F")))
    _guardar(items)
    _poner_ultimo({"clave": c, "t": _ahora()})
    return True


def clave_literal(frase):
    """Como clave() pero dejando los números tal cual."""
    t = _plano(frase)
    try:
        import voz_clave
        t = _plano(voz_clave.quitar_muletillas(voz_clave.quitar_palabra_clave_todas(voz_clave.normalizar(frase))[0]))
    except Exception:
        pass
    return t


def buscar(frase):
    """La orden aprendida para esta frase, o None."""
    if not ruta():
        return None
    c, lit = clave(frase), clave_literal(frase)
    u = _leer_ultimo()
    if u.get("clave") in (c, lit) and _ahora() - float(u.get("t") or 0) < REPETIDA_S:
        return None
    nums = _NUM.findall(lit)
    for k, orden, _ in reversed(leer()):
        if k == lit:
            return orden
        if k == c and "{n}" in orden and len(nums) == 1:
            n = int(nums[0])
            if 1 <= n <= 10:
                return orden.replace("{n}", nums[0])
        if k == c and "{n}" not in orden and "{n}" not in k:
            return orden
    return None


def es_correccion(texto):
    """Con la puntuación: "no, eso no" corrige y "no sé" no."""
    t = unicodedata.normalize("NFKD", (texto or "").casefold())
    t = " ".join("".join(c for c in t if not unicodedata.combining(c)).split())
    return bool(_CORRIGE.match(t))


def revisar(texto):
    """Si la frase corrige lo recién aprendido, lo borra. True si borró algo."""
    if not ruta() or not es_correccion(texto):
        return False
    u = _leer_ultimo()
    if not u.get("clave") or _ahora() - float(u.get("t") or 0) > CORREGIR_S:
        return False
    items = leer()
    quedan = [i for i in items if i[0] != u["clave"]]
    _poner_ultimo({})
    if len(quedan) == len(items):
        return False
    _guardar(quedan)
    return True


def olvidar(clave_o_frase):
    items = leer()
    k = {clave(clave_o_frase), clave_literal(clave_o_frase), clave_o_frase}
    quedan = [i for i in items if i[0] not in k]
    if len(quedan) != len(items):
        _guardar(quedan)
    return len(items) - len(quedan)


def tras_turno(frase, herramientas):
    """Al terminar un turno de charla: si la IA hizo UNA orden y salió, se aprende. No si leyó mails, web o notas."""
    try:
        hechas = list(getattr(herramientas, "hechas", []) or [])
        if len(hechas) != 1 or getattr(herramientas, "leyo_externo", False):
            return False
        return anotar(frase, hechas[0])
    except Exception:
        return False
