"""Juegos del panel Juegos (lógica pura, sin dibujo): Memoria, Trivia y Cálculo.
Cada juego es un dict de datos (`modo_juego` dice cuál); cada jugada devuelve un dict nuevo.
`rng` es un random.Random (se pasa uno con semilla en las pruebas)."""
import copy
import datetime
import json
import os
import random
import time

MODOS = (("memoria", "Memoria"), ("trivia", "Trivia"), ("calculo", "Cálculo"))
SIMBOLOS = "ABCDEFGHIJKL"                 # una letra por par; a cada letra le toca una figura distinta en cada partida
NIVELES = (8, 10, 12)                     # pares de cada nivel de Memoria (16, 20 y 24 cartas)
FIGURAS = ("perro", "rana", "pez", "manzana", "uva", "pizza", "auto", "cohete", "pelota", "corazon", "flor", "regalo")   # figuras.py
SEG_ACIERTO = 0.9                         # trivia: tras acertar pasa sola a la siguiente
SEG_TAPAR = 0.9                           # lo que quedan a la vista dos cartas que no coinciden
RONDA = 5                                 # preguntas por ronda de trivia
DIAS_REPASO = (2, 5, 12)                  # lo que errás vuelve a los 2 días; cada acierto lo aleja, y tras el último sale del repaso
MAX_REPASO = 3                            # repasos por ronda, como mucho: el resto son preguntas nuevas

CATEGORIAS = {"M": ("Matemática", "medio"), "G": ("Geografía", "mundo"), "C": ("Ciencia", "atomo"), "H": ("Historia", "reloj"),
              "A": ("Arte y letras", "libro")}      # letra -> (nombre, icono)

# (pregunta, [la correcta primero, y tres incorrectas], categoría) — cultura general y de clases de facultad
PREGUNTAS = (
    ("¿Cuál es la derivada de x²?", ["2x", "x", "x²", "2"], "M"),
    ("¿Cuál es la derivada de una constante?", ["0", "1", "La misma constante", "Infinito"], "M"),
    ("¿Cuánto es la derivada de sen(x)?", ["cos(x)", "-cos(x)", "-sen(x)", "tan(x)"], "M"),
    ("¿Cuál es la derivada de eˣ?", ["eˣ", "x·eˣ⁻¹", "ln(x)", "1"], "M"),
    ("En el cálculo, ¿qué mide la derivada?", ["La razón de cambio", "El área bajo la curva", "El promedio", "El máximo"], "M"),
    ("¿Qué mide la integral definida?", ["El área bajo la curva", "La pendiente", "El límite", "La velocidad"], "M"),
    ("¿Cuál es la capital de Colombia?", ["Bogotá", "Medellín", "Cali", "Cartagena"], "G"),
    ("¿Cuál es la capital de Argentina?", ["Buenos Aires", "Córdoba", "Rosario", "Mendoza"], "G"),
    ("¿Cuál es el planeta más grande del sistema solar?", ["Júpiter", "Saturno", "Neptuno", "La Tierra"], "C"),
    ("¿Cuántos huesos tiene un adulto?", ["206", "180", "250", "300"], "C"),
    ("¿En qué año llegó el hombre a la Luna?", ["1969", "1959", "1972", "1981"], "H"),
    ("¿Cuál es el océano más grande?", ["Pacífico", "Atlántico", "Índico", "Ártico"], "G"),
    ("¿Quién pintó la Mona Lisa?", ["Leonardo da Vinci", "Miguel Ángel", "Rafael", "Van Gogh"], "A"),
    ("¿Cuál es el río más largo de Sudamérica?", ["El Amazonas", "El Orinoco", "El Paraná", "El Magdalena"], "G"),
    ("¿Cuál es el elemento químico del oro?", ["Au", "Ag", "Or", "Go"], "C"),
    ("¿Cuántos lados tiene un hexágono?", ["6", "5", "7", "8"], "M"),
    ("¿Cuánto es 7 × 8?", ["56", "54", "48", "63"], "M"),
    ("¿Cuál es la raíz cuadrada de 144?", ["12", "14", "11", "13"], "M"),
    ("¿En qué continente está Egipto?", ["África", "Asia", "Europa", "Oceanía"], "G"),
    ("¿Qué gas respiramos para vivir?", ["Oxígeno", "Nitrógeno", "Helio", "Hidrógeno"], "C"),
    ("¿Cuál es el animal terrestre más rápido?", ["El guepardo", "El león", "El caballo", "La gacela"], "C"),
    ("¿Cuántos minutos tiene un día?", ["1440", "1200", "1600", "2400"], "M"),
    ("¿Cuál es la derivada de ln(x)?", ["1/x", "x", "eˣ", "ln(x)/x"], "M"),
    ("¿Cuál es la derivada de x³?", ["3x²", "x²", "3x", "x⁴/4"], "M"),
    ("¿Cuál es la integral de 2x?", ["x² + C", "2 + C", "2x² + C", "x + C"], "M"),
    ("Si el costo marginal iguala al ingreso marginal, ¿qué se maximiza?", ["La ganancia", "El costo", "El precio", "La demanda"], "M"),
    ("¿Qué regla se usa para derivar f(g(x))?", ["La de la cadena", "La del producto", "La del cociente", "La de L'Hôpital"], "M"),
    ("¿Cuál es la capital de Australia?", ["Canberra", "Sídney", "Melbourne", "Perth"], "G"),
    ("¿Cuál es la capital de Canadá?", ["Ottawa", "Toronto", "Montreal", "Vancouver"], "G"),
    ("¿Cuál es la capital de Brasil?", ["Brasilia", "Río de Janeiro", "San Pablo", "Salvador"], "G"),
    ("¿Cuál es el país más grande del mundo?", ["Rusia", "Canadá", "China", "Estados Unidos"], "G"),
    ("¿Cuál es la montaña más alta sobre el nivel del mar?", ["El Everest", "El Aconcagua", "El K2", "El Kilimanjaro"], "G"),
    ("¿Cuál es la montaña más alta de América?", ["El Aconcagua", "El Denali", "El Chimborazo", "El Huascarán"], "G"),
    ("¿Qué planeta está más cerca del Sol?", ["Mercurio", "Venus", "Marte", "La Tierra"], "C"),
    ("¿Cuál es el símbolo químico del sodio?", ["Na", "So", "S", "Sn"], "C"),
    ("¿Cuál es el gas más abundante en el aire?", ["Nitrógeno", "Oxígeno", "Argón", "Dióxido de carbono"], "C"),
    ("¿Cuántos corazones tiene un pulpo?", ["3", "1", "2", "8"], "C"),
    ("¿Cuántas cuerdas tiene una guitarra clásica?", ["6", "4", "7", "12"], "A"),
    ("¿Quién escribió «Cien años de soledad»?", ["Gabriel García Márquez", "Julio Cortázar", "Jorge Luis Borges", "Mario Vargas Llosa"], "A"),
    ("¿Quién escribió «Rayuela»?", ["Julio Cortázar", "Jorge Luis Borges", "Ernesto Sabato", "Adolfo Bioy Casares"], "A"),
    ("¿Quién pintó «La noche estrellada»?", ["Vincent van Gogh", "Claude Monet", "Pablo Picasso", "Salvador Dalí"], "A"),
    ("¿En qué año cayó el Muro de Berlín?", ["1989", "1985", "1991", "1979"], "H"),
    ("¿En qué país se jugó el Mundial de 1978?", ["Argentina", "España", "México", "Alemania"], "H"),
    ("¿Cuánto es el 15 % de 200?", ["30", "15", "25", "35"], "M"),
    ("¿Cuánto es 2 elevado a la 10?", ["1024", "512", "2048", "1000"], "M"),
    ("¿Cuántos grados suman los ángulos de un triángulo?", ["180", "90", "270", "360"], "M"),
    ("¿Cuál es la capital de Perú?", ["Lima", "Cusco", "Arequipa", "Trujillo"], "G"),
    ("¿Cuál es la capital de Turquía?", ["Ankara", "Estambul", "Esmirna", "Antalya"], "G"),
    ("¿Cuál es la capital de Suiza?", ["Berna", "Zúrich", "Ginebra", "Basilea"], "G"),
    ("¿Cuál es la capital de Marruecos?", ["Rabat", "Casablanca", "Marrakech", "Fez"], "G"),
    ("¿Qué estrecho separa España de Marruecos?", ["Gibraltar", "Bering", "Bósforo", "Magallanes"], "G"),
    ("¿Cuál es el estado más grande de Estados Unidos?", ["Alaska", "Texas", "California", "Montana"], "G"),
    ("¿Cuál es el país más chico del mundo?", ["El Vaticano", "Mónaco", "San Marino", "Malta"], "G"),
    ("¿A qué temperatura hierve el agua al nivel del mar?", ["100 °C", "90 °C", "110 °C", "120 °C"], "C"),
    ("¿Cuál es el órgano más grande del cuerpo humano?", ["La piel", "El hígado", "El pulmón", "El cerebro"], "C"),
    ("¿Qué parte de la célula guarda casi todo el ADN?", ["El núcleo", "La membrana", "El ribosoma", "La vacuola"], "C"),
    ("¿Cuál es el planeta más caliente del sistema solar?", ["Venus", "Mercurio", "Marte", "Júpiter"], "C"),
    ("¿Qué partícula tiene carga negativa?", ["El electrón", "El protón", "El neutrón", "El fotón"], "C"),
    ("¿Cuál es el símbolo químico del hierro?", ["Fe", "Hi", "Ir", "Hr"], "C"),
    ("¿Cuántos dientes tiene un adulto, con las muelas de juicio?", ["32", "28", "30", "36"], "C"),
    ("¿En qué año empezó la Primera Guerra Mundial?", ["1914", "1918", "1939", "1905"], "H"),
    ("¿En qué año terminó la Segunda Guerra Mundial?", ["1945", "1939", "1943", "1950"], "H"),
    ("¿En qué año llegó Colón a América?", ["1492", "1482", "1502", "1519"], "H"),
    ("¿Quién fue el primer presidente de Estados Unidos?", ["George Washington", "Thomas Jefferson", "Abraham Lincoln", "John Adams"], "H"),
    ("¿Qué civilización construyó Machu Picchu?", ["La inca", "La maya", "La azteca", "La olmeca"], "H"),
    ("¿En qué año empezó la Revolución francesa?", ["1789", "1776", "1810", "1848"], "H"),
    ("¿En qué ciudad estaba el Coliseo de los gladiadores?", ["Roma", "Atenas", "Cartago", "Esparta"], "H"),
    ("¿Quién escribió «Don Quijote de la Mancha»?", ["Miguel de Cervantes", "Lope de Vega", "Francisco de Quevedo", "Federico García Lorca"], "A"),
    ("¿Quién escribió «Romeo y Julieta»?", ["William Shakespeare", "Charles Dickens", "Oscar Wilde", "Jane Austen"], "A"),
    ("¿Quién pintó el «Guernica»?", ["Pablo Picasso", "Salvador Dalí", "Joan Miró", "Francisco de Goya"], "A"),
    ("¿Cuántas teclas tiene un piano estándar?", ["88", "76", "92", "100"], "A"),
    ("¿Quién compuso «Las cuatro estaciones»?", ["Vivaldi", "Mozart", "Bach", "Beethoven"], "A"),
    ("¿Cuál es la integral de 1/x?", ["ln|x| + C", "1/x² + C", "eˣ + C", "x + C"], "M"),
    ("¿Cuánto vale log₁₀(1000)?", ["3", "2", "10", "100"], "M"),
    ("¿Cuál de estos números es primo?", ["97", "91", "87", "93"], "M"),
    ("Si f'(x) = 0 y f''(x) > 0, ¿qué hay en x?", ["Un mínimo local", "Un máximo local", "Un punto de inflexión", "Una asíntota"], "M"),
)


def _copia(d):
    return copy.deepcopy(d or {})


# ------------------------------------------------------------------ memoria
def memoria_nueva(rng=None, pares=NIVELES[0]):
    rng = rng or random
    pares = pares if pares in NIVELES else NIVELES[0]
    c = list(SIMBOLOS[:pares] * 2)
    rng.shuffle(c)
    return {"modo_juego": "memoria", "figs": rng.sample(FIGURAS, pares), "cartas": c, "vistas": [], "hechas": [], "jugadas": 0, "dice": "Encontrá los pares."}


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


def trivia_nueva(rng=None, ahora=None, racha=0):
    """Una ronda (la racha de aciertos sigue de una a otra): hasta MAX_REPASO preguntas que erraste y ya toca repasar, y el resto nuevas (sin las que esperan su día)."""
    rng = rng or random
    hoy, pend = _dia(ahora), repaso(ahora)
    lugar = {q: i for i, (q, _, _) in enumerate(PREGUNTAS)}
    vencidas = sorted((e["dia"], lugar[q]) for q, e in pend.items() if e["dia"] <= hoy)
    rep = [i for _, i in vencidas[:MAX_REPASO]]
    esperan = {lugar[q] for q in pend}
    libres = [i for i in range(len(PREGUNTAS)) if i not in _RECIENTES and i not in esperan]
    if len(libres) < RONDA - len(rep):                    # muchas en espera: antes que quedarse sin ronda, repite recientes
        libres = [i for i in range(len(PREGUNTAS)) if i not in esperan]
    if len(libres) < RONDA - len(rep):
        libres = [i for i in range(len(PREGUNTAS)) if i not in rep]
    ids = rep + rng.sample(libres, RONDA - len(rep))
    rng.shuffle(ids)
    _RECIENTES.extend(ids)
    del _RECIENTES[:-RONDA * 8]
    return {"modo_juego": "trivia", "ids": ids, "repaso": rep, "dia": hoy, "hist": [], "pos": 0, "puntos": 0, "racha": racha,
            "perm": _perm(rng), "resp": None, "fin": False, "dice": "Elegí una opción."}


def quedo_vieja(datos, ahora=None):
    """Una ronda sin contestar que quedó abierta de otro día: conviene rearmarla, porque puede haber repasos que tocan hoy."""
    d = datos or {}
    return d.get("modo_juego") == "trivia" and not d.get("hist") and not d.get("fin") and d.get("dia") != _dia(ahora)


def trivia_vista(datos):
    """(pregunta, opciones en el orden mostrado, índice de la correcta)."""
    q, ops, _ = PREGUNTAS[datos["ids"][datos["pos"]]]
    p = datos["perm"]
    return q, [ops[k] for k in p], p.index(0)


def trivia_categoria(datos):
    """(nombre, icono) de la categoría de la pregunta actual."""
    return CATEGORIAS[PREGUNTAS[datos["ids"][datos["pos"]]][2]]


def trivia_es_repaso(datos):
    return datos["ids"][datos["pos"]] in (datos.get("repaso") or [])


def trivia_responder(datos, i, ahora=None):
    """Marca la respuesta. Si acertaste (y se pasa `ahora`), la siguiente llega sola a los SEG_ACIERTO; si no, esperás vos."""
    d = _copia(datos)
    if d.get("resp") is not None or d.get("fin") or not 0 <= i < 4:
        return d
    _, ops, ok = trivia_vista(d)
    if i == ok:
        d["puntos"] += 1
        d["racha"] = int(d.get("racha") or 0) + 1
        d["dice"] = "Correcto."
        if ahora is not None:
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
        return trivia_nueva(rng, None, int(d.get("racha") or 0))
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
    d["dice"] = "Elegí una opción."
    return d


# ------------------------------------------------------------------ cálculo (sin reloj: solo la racha, uso real 2026-12-24)
def calculo_nueva(rng=None, puntos=0, racha=0, total=0):
    """Una cuenta de sumar, restar o multiplicar con 4 opciones (una correcta). Cada 6 aciertos los números crecen."""
    rng = rng or random
    nivel = min(2, puntos // 6)
    suma, prod = ((5, 49), (10, 99), (40, 199))[nivel], ((2, 9), (3, 12), (6, 19))[nivel]
    op = rng.choice("+-×")
    if op == "+":
        a, b = rng.randint(*suma), rng.randint(*suma)
        r = a + b
    elif op == "-":
        a = rng.randint(suma[0] + 10, suma[1])
        b = rng.randint(suma[0], a)
        r = a - b
    else:
        a, b = rng.randint(*prod), rng.randint(2, 9) if nivel == 2 else rng.randint(*prod)
        r = a * b
    cerca = (-10, -2, -1, 1, 2, 10) + ((-a, a, -b, b) if op == "×" else (-3, 3))      # errores creíbles
    ops = {r}
    while len(ops) < 4:
        x = r + rng.choice(cerca)
        if x >= 0:
            ops.add(x)
    ops = list(ops)
    rng.shuffle(ops)
    return {"modo_juego": "calculo", "a": a, "b": b, "op": op, "opciones": ops, "res": r, "puntos": puntos, "racha": racha,
            "total": total, "resp": None, "fin": False, "bien": None, "dice": "Sin apuro: lo que cuenta es la racha."}


def calculo_responder(datos, i, rng=None):
    """Si acertás, sube la racha y llega otra cuenta. Si no, la racha vuelve a 0 y la cuenta queda a la vista, con la
    correcta marcada, hasta que toques Siguiente."""
    d = _copia(datos)
    if d.get("resp") is not None or not 0 <= i < len(d.get("opciones") or []):
        return d
    if d["opciones"][i] != d["res"]:
        d.pop("nuevo_record", None)
        return dict(d, resp=i, bien=False, racha=0, total=d["total"] + 1, dice="Era %d." % d["res"])
    n = calculo_nueva(rng, d["puntos"] + 1, d["racha"] + 1, d["total"] + 1)
    n["dice"] = "Bien."
    n["bien"] = True
    n["previa"] = "%d %s %d = %d" % (d["a"], {"-": "−"}.get(d["op"], d["op"]), d["b"], d["res"])       # la cuenta anterior, resuelta
    return n


def calculo_siguiente(datos, rng=None):
    """Tras un error, otra cuenta (solo si ya contestaste)."""
    d = datos or {}
    return calculo_nueva(rng, d["puntos"], d["racha"], d["total"]) if d.get("resp") is not None else _copia(d)


def siguiente(datos, rng=None):
    """Botón Siguiente de Trivia y de Cálculo."""
    return (calculo_siguiente if (datos or {}).get("modo_juego") == "calculo" else trivia_siguiente)(datos, rng)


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
    if k == "enter":
        if m in ("trivia", "calculo"):
            return "sig" if fin or d.get("resp") is not None else None
        return "otra" if fin else None
    if k in ("1", "2", "3", "4") and not fin:
        if m == "trivia" and d.get("resp") is None:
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
    valen, tope = {q for q, _, _ in PREGUNTAS}, _dia(ahora) + 400      # un día imposible la escondería para siempre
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
    """Suma el récord a los datos y lo guarda si esta partida terminó mejor. En la trivia, además, anota el repaso."""
    d = _copia(datos)
    m, r = d.get("modo_juego"), records()
    if m == "trivia" and d.get("resp") is not None and d.get("repasada") != d["pos"]:
        d["repasada"] = d["pos"]                          # una sola vez por pregunta
        anotar_repaso(PREGUNTAS[d["ids"][d["pos"]]][0], d["hist"][-1], ahora)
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
