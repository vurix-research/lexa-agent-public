"""Juegos del panel Juegos (lógica pura, sin dibujo): Memoria, Trivia y Cálculo.
Cada juego es un dict de datos (`modo_juego` dice cuál); cada jugada devuelve un dict nuevo.
`rng` es un random.Random (se pasa uno con semilla en las pruebas)."""
import copy
import datetime
import json
import math
import os
import random
import time

from . import calculo_gen as CG, trivia_banco as TB      # los bancos viven aparte

MODOS = (("memoria", "Memoria"), ("trivia", "Trivia"), ("calculo", "Cálculo"))
SIMBOLOS = "ABCDEFGHIJKL"                 # una letra por par; a cada letra le toca una figura distinta en cada partida
NIVELES = (8, 10, 12)                     # pares de cada nivel de Memoria (16, 20 y 24 cartas)
FIGURAS = ("corazon", "cerezo", "fuego", "luna", "planeta", "cactus", "gema", "cohete", "velero", "guitarra", "pavo", "trofeo")   # figuras.py
SEG_ACIERTO = 0.9                         # trivia: tras acertar pasa sola a la siguiente
SEG_TAPAR = 0.9                           # lo que quedan a la vista dos cartas que no coinciden
RONDA = 5                                 # preguntas por ronda de trivia
DIAS_REPASO = (2, 5, 12)                  # lo que errás vuelve a los 2 días; cada acierto lo aleja, y tras el último sale del repaso
MAX_REPASO = 3                            # repasos por ronda, como mucho: el resto son preguntas nuevas

_ICONO_CAT = {"M": "medio", "G": "mundo", "C": "atomo", "H": "reloj", "A": "libro", "T": "jgTec", "N": "jgNegocio", "D": "jgCopa"}
CATEGORIAS = {k: (v, _ICONO_CAT[k]) for k, v in TB.CATEGORIAS.items()}      # letra -> (nombre, icono)
# (pregunta, [la correcta primero, y tres incorrectas], categoría, dato o "")
PREGUNTAS = tuple((p[0], list(p[1]), p[2], p[3] if len(p) > 3 else "") for p in TB.PREGUNTAS)


def _copia(d):
    return copy.deepcopy(d or {})


# ------------------------------------------------------------------ progreso común (XP, nivel, días seguidos)
XP_ACIERTO, XP_RACHA, XP_PERFECTA, XP_PAR = 10, 5, 20, 2
XP_POR_NIVEL = 50                         # nivel = 1 + ⌊√(xp/50)⌋


def _ruta_progreso():
    return os.environ.get("LEXA_JUEGOS_PROGRESO") or os.path.join(os.path.dirname(_ruta_records()), "juegos-progreso.json")


_CACHE = {}                               # ruta -> (marca del archivo, datos): el dibujo lo pide en cada cuadro


def _leer_progreso():
    ruta = _ruta_progreso()
    try:
        st = os.stat(ruta)
        marca = (st.st_mtime_ns, st.st_size, st.st_ino)
        if _CACHE.get(ruta, (None,))[0] != marca:
            with open(ruta, encoding="utf-8") as f:
                _CACHE[ruta] = (marca, json.load(f))
        r = _CACHE[ruta][1]
    except (OSError, ValueError):
        return {}
    return copy.deepcopy(r) if isinstance(r, dict) else {}


def _entero(v, base=0):
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else base


def nivel_xp(xp):
    return 1 + math.isqrt(_entero(xp) // XP_POR_NIVEL)


def progreso(ahora=None):
    """Lo que muestra la cabecera: xp, nivel, frac (avance al nivel siguiente, 0..1), dias (racha viva) y mejor."""
    r, hoy = _leer_progreso(), _dia(ahora)
    xp = _entero(r.get("xp"))
    n = nivel_xp(xp)
    piso, techo = XP_POR_NIVEL * (n - 1) ** 2, XP_POR_NIVEL * n ** 2
    vivo = _entero(r.get("ultimo")) >= hoy - 1
    return {"xp": xp, "nivel": n, "frac": (xp - piso) / (techo - piso), "dias": _entero(r.get("dias")) if vivo else 0,
            "mejor": _entero(r.get("mejor_dias"))}


def sumar_xp(n, ahora=None):
    """Anota que hoy se jugó y suma n XP (puede ser 0: un error también cuenta el día)."""
    r, hoy = _leer_progreso(), _dia(ahora)
    ultimo, dias = _entero(r.get("ultimo")), _entero(r.get("dias"))
    if ultimo != hoy:
        dias = dias + 1 if ultimo == hoy - 1 else 1
    r.update(xp=_entero(r.get("xp")) + n, ultimo=hoy, dias=dias, mejor_dias=max(dias, _entero(r.get("mejor_dias"))))
    _guardar(r, _ruta_progreso())


def _recordar(clave, valor):
    r = _leer_progreso()
    r[clave] = valor
    _guardar(r, _ruta_progreso())


# ------------------------------------------------------------------ memoria
def memoria_nueva(rng=None, pares=NIVELES[0]):
    rng = rng or random
    pares = pares if pares in NIVELES else NIVELES[0]
    c = list(SIMBOLOS[:pares] * 2)
    rng.shuffle(c)
    return {"modo_juego": "memoria", "figs": rng.sample(FIGURAS, pares), "cartas": c, "vistas": [], "hechas": [], "jugadas": 0, "dice": "Tocá una carta para empezar."}


def memoria_pares(datos):
    return len((datos or {}).get("cartas") or []) // 2 or NIVELES[0]


def memoria_tocar(datos, i, ahora=None):
    """Da vuelta la carta i. Dos que no coinciden se tapan solas a los SEG_TAPAR (avanzar) o al tocar otra carta."""
    d = _copia(datos)
    c, v, h = list(d.get("cartas") or []), list(d.get("vistas") or []), list(d.get("hechas") or [])
    if not (0 <= i < len(c)) or i in h or i in v:
        return d
    d.pop("tapar_en", None)
    if len(v) == 2:
        v = []
    v.append(i)
    jug, dice = int(d.get("jugadas") or 0), "Ahora la segunda."
    if len(v) == 2:
        jug += 1
        if c[v[0]] == c[v[1]]:
            h += v
            v = []
            dice = "Listo en %d jugadas." % jug if len(h) == len(c) else "¡Par! Seguí."
        else:
            dice = "No coinciden."
            if ahora is not None:
                d["tapar_en"] = ahora + SEG_TAPAR
    return dict(d, vistas=v, hechas=h, jugadas=jug, dice=dice)


# ------------------------------------------------------------------ trivia
def _perm(rng):
    p = [0, 1, 2, 3]
    rng.shuffle(p)
    return p


_RECIENTES = []                            # preguntas de las últimas rondas: no se repiten enseguida


def categoria_elegida():
    """Letra de la categoría guardada, o "" (todas)."""
    c = _leer_progreso().get("categoria")
    return c if c in CATEGORIAS else ""


def trivia_nueva(rng=None, ahora=None, racha=0, cat=None):
    """Una ronda (la racha de aciertos sigue de una a otra): hasta MAX_REPASO preguntas que erraste y ya toca repasar, y el
    resto nuevas (sin las que esperan su día). `cat` None = la recordada; "" = todas."""
    rng = rng or random
    cat = categoria_elegida() if cat is None else (cat if cat in CATEGORIAS else "")
    de_cat = [i for i, p in enumerate(PREGUNTAS) if not cat or p[2] == cat]
    if len(de_cat) < RONDA:
        cat, de_cat = "", list(range(len(PREGUNTAS)))
    hoy, pend = _dia(ahora), repaso(ahora)
    lugar = {PREGUNTAS[i][0]: i for i in de_cat}
    vencidas = sorted((e["dia"], lugar[q]) for q, e in pend.items() if q in lugar and e["dia"] <= hoy)
    rep = [i for _, i in vencidas[:MAX_REPASO]]
    esperan = {lugar[q] for q in pend if q in lugar}
    faltan = RONDA - len(rep)
    libres = [i for i in de_cat if i not in _RECIENTES and i not in esperan]
    if len(libres) < faltan:                              # muchas en espera: antes que quedarse sin ronda, repite recientes
        libres = [i for i in de_cat if i not in esperan]
    if len(libres) < faltan:
        libres = [i for i in de_cat if i not in rep]
    ids = rep + rng.sample(libres, faltan)
    rng.shuffle(ids)
    _RECIENTES.extend(ids)
    del _RECIENTES[:-min(RONDA * 8, len(PREGUNTAS) // 2)]
    return {"modo_juego": "trivia", "cat": cat, "ids": ids, "repaso": rep, "dia": hoy, "hist": [], "pos": 0, "puntos": 0, "racha": racha,
            "perm": _perm(rng), "resp": None, "fin": False, "comodin": True, "fuera": [], "xp": 0, "dice": "Elegí una opción."}


def quedo_vieja(datos, ahora=None):
    """Una ronda sin contestar que quedó abierta de otro día: conviene rearmarla, porque puede haber repasos que tocan hoy."""
    d = datos or {}
    return d.get("modo_juego") == "trivia" and not d.get("hist") and not d.get("fin") and d.get("dia") != _dia(ahora)


def trivia_vista(datos):
    """(pregunta, opciones en el orden mostrado, índice de la correcta)."""
    q, ops = PREGUNTAS[datos["ids"][datos["pos"]]][:2]
    p = datos["perm"]
    return q, [ops[k] for k in p], p.index(0)


def trivia_categoria(datos):
    """(nombre, icono) de la categoría de la pregunta actual."""
    return CATEGORIAS[PREGUNTAS[datos["ids"][datos["pos"]]][2]]


def trivia_dato(datos):
    return PREGUNTAS[datos["ids"][datos["pos"]]][3]


def trivia_comodin(datos, rng=None):
    """50:50, una vez por ronda: saca dos incorrectas (índices mostrados en "fuera"). None si no se puede."""
    d = datos or {}
    if d.get("modo_juego") != "trivia" or d.get("fin") or d.get("resp") is not None or not d.get("comodin"):
        return None
    ok = trivia_vista(d)[2]
    return dict(_copia(d), comodin=False, fuera=sorted((rng or random).sample([i for i in range(4) if i != ok], 2)))


def categoria_floja(datos):
    """Letra de la categoría con peor proporción de aciertos en la ronda, o None si no erraste ninguna."""
    cuenta = {}
    for i, bien in zip(datos.get("ids") or [], datos.get("hist") or []):
        c = cuenta.setdefault(PREGUNTAS[i][2], [0, 0])
        c[0] += bool(bien)
        c[1] += 1
    malas = [(a / n, a - n, k) for k, (a, n) in cuenta.items() if a < n]
    return min(malas)[2] if malas else None


def trivia_es_repaso(datos):
    return datos["ids"][datos["pos"]] in (datos.get("repaso") or [])


def trivia_responder(datos, i, ahora=None):
    """Marca la respuesta. Si la pregunta trae dato, esperás vos (para leerlo); sin dato, un acierto (con `ahora`) pasa solo a
    los SEG_ACIERTO."""
    d = _copia(datos)
    if d.get("resp") is not None or d.get("fin") or not 0 <= i < 4 or i in (d.get("fuera") or []):
        return d
    _, ops, ok = trivia_vista(d)
    if i == ok:
        d["puntos"] += 1
        d["racha"] = int(d.get("racha") or 0) + 1
        d["dice"] = "Correcto."
        if ahora is not None and not trivia_dato(d):
            d["sigue_en"] = ahora + SEG_ACIERTO
    else:
        d["racha"] = 0
        d["dice"] = "Era: %s." % ops[ok]
    d["resp"] = i
    d["hist"] = list(d.get("hist") or []) + [i == ok]
    return d


def trivia_siguiente(datos, rng=None):
    """Pasa a la pregunta siguiente (solo si ya contestaste); al final de la ronda cierra con el puntaje."""
    rng = rng or random
    d = _copia(datos)
    if d.get("fin"):
        return trivia_nueva(rng, None, int(d.get("racha") or 0), d.get("cat"))
    if d.get("resp") is None:
        return d
    d.pop("sigue_en", None)
    if d["pos"] + 1 >= len(d["ids"]):
        d["fin"] = True
        d["dice"] = "Sacaste %d de %d." % (d["puntos"], len(d["ids"]))
        return d
    d["pos"] += 1
    d["perm"] = _perm(rng)
    d["resp"] = None
    d["fuera"] = []
    d["dice"] = "Elegí una opción."
    return d


# ------------------------------------------------------------------ cálculo (sin reloj: solo la racha)
MODOS_CALCULO = tuple(CG.MODOS)
NIVEL_MAX = CG.NIVEL_MAX
SUBE_CON, BAJA_CON = 3, 2                 # aciertos seguidos para subir de nivel, errores seguidos para bajar
VENTANA = 20                              # respuestas por modo que cuentan para la precisión


def modo_calculo_elegido():
    m = _leer_progreso().get("calc_modo")
    return m if m in dict(MODOS_CALCULO) else MODOS_CALCULO[0][0]


def calculo_estado(modo):
    """Lo recordado de un modo: nivel, aciertos/errores seguidos y las últimas respuestas."""
    todo = _leer_progreso().get("calculo")
    e = todo.get(modo) if isinstance(todo, dict) else None
    e = e if isinstance(e, dict) else {}
    hist = e.get("hist")
    return {"nivel": min(NIVEL_MAX, max(1, _entero(e.get("nivel"), 1))), "ok": _entero(e.get("ok")), "mal": _entero(e.get("mal")),
            "hist": [bool(x) for x in hist][-VENTANA:] if isinstance(hist, list) else []}


def _anotar_calculo(modo, est):
    r = _leer_progreso()
    todo = r.get("calculo") if isinstance(r.get("calculo"), dict) else {}
    todo[modo] = est
    r["calculo"] = todo
    _guardar(r, _ruta_progreso())


def _adaptar(est, bien):
    """Estado nuevo tras una respuesta: sube con SUBE_CON aciertos seguidos y baja con BAJA_CON errores seguidos."""
    n, ok, mal = est["nivel"], est["ok"] + 1 if bien else 0, 0 if bien else est["mal"] + 1
    if ok >= SUBE_CON:
        n, ok = min(NIVEL_MAX, n + 1), 0
    elif mal >= BAJA_CON:
        n, mal = max(1, n - 1), 0
    return {"nivel": n, "ok": ok, "mal": mal, "hist": (list(est["hist"]) + [bool(bien)])[-VENTANA:]}


def calculo_nueva(rng=None, puntos=0, racha=0, total=0, modo=None, est=None):
    """Una pregunta del modo (None = el recordado) al nivel adaptado, con 4 opciones."""
    rng = rng or random
    modo = modo if modo in dict(MODOS_CALCULO) else modo_calculo_elegido()
    est = est or calculo_estado(modo)
    g = CG.generar(modo, est["nivel"], rng)
    return {"modo_juego": "calculo", "modo": modo, "nivel": est["nivel"], "est": est, "tema": g.get("tema", ""), "texto": g["texto"],
            "opciones": list(g["opciones"]), "ok": g["bien"], "res": g["opciones"][g["bien"]], "explica": g.get("explica", ""),
            "puntos": puntos, "racha": racha, "total": total, "resp": None, "fin": False, "bien": None,
            "dice": "Sin apuro: lo que cuenta es la racha."}


def calculo_responder(datos, i, rng=None):
    """Si acertás, sube la racha y llega otra pregunta. Si no, la racha vuelve a 0 y la pregunta queda a la vista, con la
    correcta marcada y cómo se resuelve, hasta que toques Siguiente."""
    d = _copia(datos)
    if d.get("resp") is not None or not 0 <= i < len(d.get("opciones") or []):
        return d
    bien = i == d["ok"]
    est = _adaptar(d["est"], bien)
    if not bien:
        d.pop("nuevo_record", None)
        return dict(d, resp=i, bien=False, est=est, racha=0, total=d["total"] + 1, dice="Era %s." % d["res"])
    n = calculo_nueva(rng, d["puntos"] + 1, d["racha"] + 1, d["total"] + 1, d["modo"], est)
    n["dice"] = "Bien."
    n["bien"] = True
    n["previa"] = "%s → %s" % (d["texto"], d["res"])       # la anterior, resuelta
    return n


def calculo_siguiente(datos, rng=None):
    """Tras un error, otra pregunta (solo si ya contestaste)."""
    d = datos or {}
    if d.get("resp") is None:
        return _copia(d)
    return calculo_nueva(rng, d["puntos"], d["racha"], d["total"], d["modo"], d["est"])


def siguiente(datos, rng=None):
    """Botón Siguiente de Trivia y de Cálculo."""
    return (calculo_siguiente if (datos or {}).get("modo_juego") == "calculo" else trivia_siguiente)(datos, rng)


def accion(datos, id_, ahora=None, rng=None):
    """Zonas 'j:<id_>': "50", "cat:<letra|todas>" y "modo:<modo>". Devuelve la partida nueva, o None si no cambia nada."""
    d = datos or {}
    m = d.get("modo_juego")
    if id_ == "50":
        return trivia_comodin(d, rng)
    if m == "trivia" and id_.startswith("cat:"):
        c = id_[4:]
        if c != "todas" and c not in CATEGORIAS:
            return None
        c = "" if c == "todas" else c
        _recordar("categoria", c)
        if c == d.get("cat") and not d.get("fin"):
            return None                                   # ya estás en esa: no se tira la ronda
        return trivia_nueva(rng, ahora, int(d.get("racha") or 0), c)
    if m == "calculo" and id_.startswith("modo:"):
        c = id_[5:]
        if c not in dict(MODOS_CALCULO):
            return None
        _recordar("calc_modo", c)
        if c == d.get("modo"):
            return None
        return calculo_nueva(rng, d.get("puntos", 0), d.get("racha", 0), d.get("total", 0), c)
    return None


# ------------------------------------------------------------------ lo que pasa solo (la barra lo pregunta cada ~100 ms)
def avanzar(datos, ahora):
    """Datos nuevos si el paso del tiempo cambió algo (tapar cartas, pasar de pregunta); None si no."""
    d = datos or {}
    if d.get("modo_juego") == "memoria" and d.get("tapar_en") and ahora >= d["tapar_en"]:
        d = _copia(d)
        d.pop("tapar_en")
        return dict(d, vistas=[], dice="Probá otra vez.")
    if d.get("modo_juego") == "trivia" and d.get("sigue_en") and ahora >= d["sigue_en"]:
        return trivia_siguiente(d)
    return None


def terminado(d):
    d = d or {}
    if d.get("modo_juego") == "memoria":
        return bool(d.get("cartas")) and len(d.get("hechas") or []) == len(d["cartas"])
    return bool(d.get("fin"))


def tecla(datos, k):
    """Zona que toca una tecla ('1'..'4' o 'enter'), o None. En Memoria, Enter solo sirve para empezar otra al terminar."""
    d = datos or {}
    m, fin = d.get("modo_juego"), terminado(d)
    if k == "5":
        return "j:50" if m == "trivia" and not fin and d.get("resp") is None and d.get("comodin") else None
    if k == "enter":
        if m in ("trivia", "calculo"):
            return "sig" if fin or d.get("resp") is not None else None
        return "otra" if fin else None
    if k in ("1", "2", "3", "4") and not fin:
        if m == "trivia" and d.get("resp") is None and int(k) - 1 not in (d.get("fuera") or []):
            return "t:%d" % (int(k) - 1)
        if m == "calculo" and d.get("resp") is None:
            return "k:%d" % (int(k) - 1)
    return None


# ------------------------------------------------------------------ récords (sobreviven al reinicio de la barra)
def _ruta_records():
    return os.environ.get("LEXA_JUEGOS_RECORDS") or os.path.expanduser("~/.cache/voz/juegos-records.json")


def records():
    try:
        with open(_ruta_records(), encoding="utf-8") as f:
            r = json.load(f)
        return r if isinstance(r, dict) else {}
    except (OSError, ValueError):
        return {}


def _guardar(r, ruta=None):
    ruta = ruta or _ruta_records()
    try:
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta + ".tmp", "w", encoding="utf-8") as f:
            json.dump(r, f, ensure_ascii=False)
        os.replace(ruta + ".tmp", ruta)
    except OSError:
        pass


def clave_record(datos):
    """Clave del récord. Memoria de 8 pares sigue en 'memoria' (el récord de siempre); los otros niveles, en la suya."""
    m = datos.get("modo_juego")
    p = memoria_pares(datos)
    if m == "calculo":
        return "calculo_racha"                            # la mejor racha; "calculo" era el puntaje de cuando había reloj
    return "memoria%d" % p if m == "memoria" and p != NIVELES[0] else m


# ------------------------------------------------------------------ repaso de la trivia (lo que errás vuelve días después)
def _dia(ahora=None):
    return datetime.date.fromtimestamp(time.time() if ahora is None else ahora).toordinal()


def _ruta_repaso():
    return os.path.join(os.path.dirname(_ruta_records()), "trivia-repaso.json")


def repaso(ahora=None):
    """{pregunta: {"caja": cuántas veces seguidas la acertaste, "dia": cuándo vuelve}}. Va por texto: el orden de PREGUNTAS puede cambiar."""
    try:
        with open(_ruta_repaso(), encoding="utf-8") as f:
            r = json.load(f)
    except (OSError, ValueError):
        return {}
    valen, tope = {p[0] for p in PREGUNTAS}, _dia(ahora) + 400      # un día imposible la escondería para siempre
    return {q: e for q, e in (r.items() if isinstance(r, dict) else ()) if q in valen and isinstance(e, dict)
            and isinstance(e.get("dia"), int) and e["dia"] < tope and isinstance(e.get("caja"), int) and 0 <= e["caja"] < len(DIAS_REPASO)}


def anotar_repaso(pregunta, bien, ahora=None):
    r, hoy = repaso(ahora), _dia(ahora)
    e = r.get(pregunta)
    if not bien:
        r[pregunta] = {"caja": 0, "dia": hoy + DIAS_REPASO[0]}
    elif e is None or e["dia"] > hoy:
        return
    elif e["caja"] + 1 >= len(DIAS_REPASO):
        del r[pregunta]
    else:
        r[pregunta] = {"caja": e["caja"] + 1, "dia": hoy + DIAS_REPASO[e["caja"] + 1]}
    _guardar(r, _ruta_repaso())


def anotar(datos, ahora=None):
    """Suma el récord a los datos y lo guarda si esta partida terminó mejor. En la trivia, además, anota el repaso. Acá se
    cobran el XP, el día jugado y las estadísticas, una sola vez por jugada."""
    d = _copia(datos)
    m, r = d.get("modo_juego"), records()
    if m == "trivia" and d.get("resp") is not None and d.get("repasada") != d["pos"]:
        d["repasada"] = d["pos"]                          # una sola vez por pregunta
        bien = d["hist"][-1]
        anotar_repaso(PREGUNTAS[d["ids"][d["pos"]]][0], bien, ahora)
        xp = (XP_ACIERTO + (XP_RACHA if d.get("racha", 0) >= 3 else 0)) if bien else 0
        d["xp"] = d.get("xp", 0) + xp
        sumar_xp(xp, ahora)
    if m == "trivia" and d.get("fin") and d.get("puntos") == len(d.get("ids") or []) and not d.get("perfecta"):
        d["perfecta"] = True
        d["xp"] = d.get("xp", 0) + XP_PERFECTA
        sumar_xp(XP_PERFECTA, ahora)
    if m == "calculo" and d.get("bien") is not None and d.get("contado") != d.get("total"):
        d["contado"] = d["total"]
        sumar_xp((XP_ACIERTO + (XP_RACHA if d["racha"] >= 3 else 0)) if d["bien"] else 0, ahora)
        _anotar_calculo(d["modo"], d["est"])
    if m == "memoria":
        pares = len(d.get("hechas") or []) // 2
        if pares > d.get("pares_xp", 0):
            sumar_xp(XP_PAR * (pares - d.get("pares_xp", 0)), ahora)
            d["pares_xp"] = pares
    clave = clave_record(d)
    antes = r.get(clave)
    if isinstance(antes, bool) or not isinstance(antes, int):      # archivo tocado a mano: como si no hubiera récord
        antes = None
    if m == "calculo":                                    # no termina nunca: el récord es la racha, y se guarda en el momento
        if d["racha"] > (antes or 0):
            d["nuevo_record"] = antes is not None
            antes = d["racha"]
            _guardar(dict(r, **{clave: antes}))
        d["record"] = antes
        return d
    valor = d.get("jugadas" if m == "memoria" else "puntos", 0)
    if terminado(d) and not d.get("anotado"):
        d["anotado"] = True
        if valor > 0 and (antes is None or (valor < antes if m == "memoria" else valor > antes)):
            d["nuevo_record"] = antes is not None
            _guardar(dict(r, **{clave: valor}))
            antes = valor
    d["record"] = antes
    return d


def nuevo(modo, rng=None, pares=NIVELES[0]):
    """Datos de arranque de cada juego."""
    if modo == "memoria":
        return memoria_nueva(rng, pares)
    return {"trivia": trivia_nueva, "calculo": calculo_nueva}[modo](rng)
