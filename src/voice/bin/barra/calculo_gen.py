"""Ejercicios del juego Cálculo (lógica pura, sin dibujo): `generar(modo, nivel, rng)` arma uno de opción múltiple.
Seis modos (MODOS) y cinco niveles; en "mixto" se sortea el modo. El mismo `rng` (un random.Random con semilla) da el
mismo ejercicio. Los distractores son errores típicos (signo, olvidar la regla, sumar porcentajes), no números al azar.
`_chequeo` es solo para las pruebas: la cuenta en limpio, para recomputar la respuesta por otro camino."""
import math

MODOS = (("mental", "Mental"), ("porcentajes", "Porcentajes"), ("algebra", "Álgebra"), ("derivadas", "Derivadas"),
         ("negocios", "Negocios"), ("mixto", "Mixto"))
NIVEL_MAX = 5
MENOS = "−"                                   # el signo menos de verdad (U+2212), no el guion
_SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
_SALTOS = (1, -1, 2, -2, 3, -3, 5, -5, 10, -10, 4, -4, 6, -6, 20, -20)
_SUCESIVOS = (10, 20, 25, 30, 40, 50)        # porcentajes que, encadenados, dan números redondos


# ------------------------------------------------------------------ cómo se escribe
def _n(v):
    """Número para mostrar: entero si lo es, si no hasta 2 decimales."""
    v = round(float(v), 2)
    s = str(int(v)) if v == int(v) else ("%.2f" % v).rstrip("0").rstrip(".")
    return s.replace("-", MENOS)


def _plata(v):
    v = round(float(v), 2)
    s = "{:,}".format(int(abs(v))) if v == int(v) else "{:,.2f}".format(abs(v))
    return (MENOS if v < 0 else "") + "$" + s


def _pct(v):
    return _n(v) + " %"


def _dec(v):
    """Un factor con todos sus decimales (0.875): redondeado a dos no cerraría la cuenta que se explica."""
    return ("%.4f" % v).rstrip("0").rstrip(".").replace("-", MENOS)


def _sup(n):
    return str(n).translate(_SUP)


def _mono(c, e):
    """c·xᵉ como se escribe a mano: 3x², −x, 5."""
    if e == 0:
        return _n(c)
    base = "x" if e == 1 else "x" + _sup(e)
    return base if c == 1 else MENOS + base if c == -1 else _n(c) + base


def _poli(terminos):
    """[(coef, exp), ...] → '3x² − 4x + 1' (saltea los términos nulos)."""
    out = ""
    for c, e in terminos:
        if c == 0:
            continue
        t = _mono(abs(c), e)
        out = ((MENOS if c < 0 else "") + t) if not out else out + (" − " if c < 0 else " + ") + t
    return out or "0"


def _py(terminos):
    return "+".join("(%d)*x**%d" % (c, e) for c, e in terminos) or "0"


def _deriv(terminos):
    return [(c * e, e - 1) for c, e in terminos if e > 0]


def _valor(terminos, x):
    return sum(c * x ** e for c, e in terminos)


def _lin(a, b):
    """ax + b entre paréntesis: (2x − 1)."""
    return "(" + _poli([(a, 1), (b, 0)]) + ")"


# ------------------------------------------------------------------ armado
def _N(tema, texto, val, errores, explica, expr, fmt=_n, paso=1):
    """Ejercicio de respuesta numérica: `errores` son los resultados de equivocarse de la forma típica."""
    return (tema, texto, fmt(val), [fmt(e) for e in errores], explica, {"expr": expr},
            lambda i: fmt(val + paso * _SALTOS[i % len(_SALTOS)] * (1 + i // len(_SALTOS))))


def _T(tema, texto, bien, malos, explica, chequeo):
    return tema, texto, bien, malos, explica, chequeo, None


# ------------------------------------------------------------------ mental
def _mental(nv, rng):
    r = rng.randint
    if nv == 1:
        if rng.random() < .5:
            a, b = r(12, 59), r(11, 39)
            return _N("Suma", "%d + %d" % (a, b), a + b, [a + b + 10, a + b - 10, a + b + 1, a + b - 1],
                      "Primero las decenas: %d + %d = %d; después las unidades: + %d = %d." % (a, b // 10 * 10, a + b // 10 * 10, b % 10, a + b),
                      "%d+%d" % (a, b))
        a, b = r(41, 99), r(11, 39)
        return _N("Resta", "%d − %d" % (a, b), a - b, [a - b + 10, a - b - 10, a - b + 1, a - b - 1],
                  "Primero las decenas: %d − %d = %d; después las unidades: − %d = %d." % (a, b // 10 * 10, a - b // 10 * 10, b % 10, a - b),
                  "%d-%d" % (a, b))
    if nv == 2:
        k = rng.randrange(3)
        if k == 0:
            a, b = r(3, 9), r(4, 12)
            return _N("Tablas", "%d × %d" % (a, b), a * b, [a * b + a, a * b - a, a * b + b, a * b - b, a + b],
                      "%d × %d: es sumar %d veces el %d. Da %d." % (a, b, a, b, a * b), "%d*%d" % (a, b))
        if k == 1:
            a, b = r(110, 480), r(25, 95)
            return _N("Suma", "%d + %d" % (a, b), a + b, [a + b + 10, a + b - 10, a + b + 100, a + b - 1],
                      "Redondeá: %d + %d = %d, y ajustá %s%d. Da %d." % (a, (b + 5) // 10 * 10, a + (b + 5) // 10 * 10,
                                                                    "−" if (b + 5) // 10 * 10 >= b else "+", abs((b + 5) // 10 * 10 - b), a + b),
                      "%d+%d" % (a, b))
        a, b = r(120, 500), r(25, 95)
        return _N("Resta", "%d − %d" % (a, b), a - b, [a - b + 10, a - b - 10, a - b + 100, a - b + 1],
                  "Restá %d de a partes: − %d = %d, y después − %d = %d." % (b, b // 10 * 10, a - b // 10 * 10, b % 10, a - b),
                  "%d-%d" % (a, b))
    if nv == 3:
        k = rng.randrange(3)
        if k == 0:
            a, b = r(12, 29), r(3, 9)
            return _N("Producto", "%d × %d" % (a, b), a * b, [a * b + b, a * b - b, a * b + 10, a * b - 10, (a // 10 * 10) * b],
                      "Separá: %d × %d + %d × %d = %d + %d = %d." % (a // 10 * 10, b, a % 10, b, a // 10 * 10 * b, a % 10 * b, a * b),
                      "%d*%d" % (a, b))
        if k == 1:
            q, d = r(4, 12), r(3, 12)
            return _N("División", "%d ÷ %d" % (q * d, d), q, [q + 1, q - 1, q + 2, d],
                      "Buscá qué número por %d da %d: %d × %d = %d." % (d, q * d, q, d, q * d), "%d/%d" % (q * d, d))
        a, b, c = r(15, 60), r(15, 60), r(11, 40)
        return _N("Suma de tres", "%d + %d + %d" % (a, b, c), a + b + c, [a + b + c + 10, a + b + c - 10, a + b, a + b + c + 1],
                  "De a dos: %d + %d = %d, y %d + %d = %d." % (a, b, a + b, a + b, c, a + b + c), "%d+%d+%d" % (a, b, c))
    if nv == 4:
        if rng.random() < .5:
            a, b = r(11, 19), r(11, 19)
            return _N("Producto", "%d × %d" % (a, b), a * b, [a * b + 10, a * b - 10, a * 10 + b, a * b + a, 100 + (a % 10) * (b % 10)],
                      "%d × 10 = %d, más %d × %d = %d. Da %d." % (a, a * 10, a, b - 10, a * (b - 10), a * b), "%d*%d" % (a, b))
        a, b, c = r(6, 15), r(4, 9), r(11, 40)
        return _N("Combinada", "%d × %d + %d" % (a, b, c), a * b + c, [a * (b + c), a * b - c, a * b + c + 10, (a + c) * b],
                  "Primero el producto: %d × %d = %d; después + %d = %d." % (a, b, a * b, c, a * b + c), "%d*%d+%d" % (a, b, c))
    k = rng.randrange(4)
    if k == 0:
        a, b, c = r(8, 30), r(3, 9), r(4, 12)
        return _N("Orden de operaciones", "%d + %d × %d" % (a, b, c), a + b * c, [(a + b) * c, a + b + c, a * b + c, a + b * c + 10],
                  "La multiplicación va primero: %d × %d = %d; después %d + %d = %d." % (b, c, b * c, a, b * c, a + b * c),
                  "%d+%d*%d" % (a, b, c))
    if k == 1:
        a, b, c = r(6, 25), r(4, 15), r(3, 9)
        return _N("Paréntesis", "(%d + %d) × %d" % (a, b, c), (a + b) * c, [a + b * c, a * c + b, (a + b) * c + c, (a + b) + c],
                  "Primero el paréntesis: %d + %d = %d; después × %d = %d." % (a, b, a + b, c, (a + b) * c), "(%d+%d)*%d" % (a, b, c))
    if k == 2:
        n = r(13, 29)
        return _N("Cuadrados", "%d²" % n, n * n, [n * 2, n * n + n, n * n - n, n * n + 10, (n // 10 * 10) ** 2 + (n % 10) ** 2],
                  "%d² = (%d + %d)² = %d + %d + %d = %d." % (n, n // 10 * 10, n % 10, (n // 10 * 10) ** 2, 2 * (n // 10 * 10) * (n % 10), (n % 10) ** 2, n * n),
                  "%d**2" % n)
    a, b, c, d = r(6, 12), r(6, 12), r(2, 5), r(3, 9)
    return _N("Combinada", "%d × %d − %d × %d" % (a, b, c, d), a * b - c * d, [a * b + c * d, (a * b - c) * d, a * b - c - d, a * b - c * d + 10],
              "Los dos productos primero: %d − %d = %d." % (a * b, c * d, a * b - c * d), "%d*%d-%d*%d" % (a, b, c, d))


# ------------------------------------------------------------------ porcentajes
def _porcentajes(nv, rng):
    r = rng.randint
    if nv == 1:
        p = rng.choice((10, 20, 25, 50, 75))
        n = (100 // math.gcd(p, 100)) * r(4, 30)
        v = n * p // 100
        frase = {10: "la décima parte", 20: "la quinta parte", 25: "la cuarta parte", 50: "la mitad", 75: "tres cuartos"}[p]
        return _N("Porcentaje de un número", "¿Cuánto es el %d %% de %d?" % (p, n), v, [n - v, v * 2, v / 2, n * p / 10, v + 10],
                  "El %d %% es %s: %d × %s = %d." % (p, frase, n, _n(p / 100), v), "%d*%d/100" % (n, p))
    if nv == 2:
        if rng.random() < .5:
            p = rng.choice((5, 15, 30, 40, 60, 12))
            n = (100 // math.gcd(p, 100)) * r(2, 12)
            v = n * p // 100
            return _N("Porcentaje de un número", "¿Cuánto es el %d %% de %d?" % (p, n), v, [n - v, v * 10, v / 10, v + p, n * p / 10],
                      "Pasá el porcentaje a decimal: %d × %s = %d." % (n, _n(p / 100), v), "%d*%d/100" % (n, p))
        b, p = rng.choice((20, 40, 80, 200, 400)), rng.choice((5, 10, 20, 25, 40, 60, 75))
        a = b * p // 100
        return _N("Qué porcentaje es", "¿Qué porcentaje es %d de %d?" % (a, b), p, [100 - p, p / 2, p * 2, a, b - a, p + 5],
                  "Parte sobre total: %d ÷ %d = %s, o sea %d %%." % (a, b, _n(p / 100), p), "100*%d/%d" % (a, b), _pct, 5)
    if nv == 3:
        n, p = 20 * r(2, 20), rng.choice((10, 15, 20, 25, 30, 40))
        if rng.random() < .5:
            v = n * (100 - p) / 100
            return _N("Descuento", "%s con %d %% de descuento queda en…" % (_plata(n), p), v, [n - p, n * p / 100, n * (100 + p) / 100, v + 10],
                      "Pagás el %d %%: %d × %s = %s." % (100 - p, n, _n((100 - p) / 100), _n(v)), "%d*(100-%d)/100" % (n, p), _plata, 5)
        v = n * (100 + p) / 100
        return _N("Aumento", "%s sube %d %%. ¿Cuánto queda?" % (_plata(n), p), v, [n + p, n * p / 100, n * (100 - p) / 100, v + 10],
                  "Queda en el %d %%: %d × %s = %s." % (100 + p, n, _n((100 + p) / 100), _n(v)), "%d*(100+%d)/100" % (n, p), _plata, 5)
    if nv == 4:
        if rng.random() < .5:
            n, p = 20 * r(1, 10), rng.choice((15, 18, 20))
            v = n * (100 + p) / 100
            return _N("Propina", "Cuenta de %s y %d %% de propina. ¿Total?" % (_plata(n), p), v, [n + p, n * p / 100, n * (100 + p + 5) / 100, v - 1],
                      "Propina: %d × %s = %s. Total: %d + %s = %s." % (n, _n(p / 100), _n(n * p / 100), n, _n(n * p / 100), _n(v)),
                      "%d*(100+%d)/100" % (n, p), _plata, 2)
        p = rng.choice((10, 20, 25, 50))
        orig = (100 // math.gcd(p, 100)) * r(2, 12) * 5
        f = orig * (100 - p) // 100
        return _N("Precio original", "Con %d %% de descuento pagás %s. ¿Precio original?" % (p, _plata(f)), orig,
                  [f * (100 + p) / 100, f + p, f * 100 / p, orig + 10, f * 2],
                  "Pagaste el %d %% del precio: %d ÷ %s = %d." % (100 - p, f, _n((100 - p) / 100), orig), "%d/((100-%d)/100)" % (f, p), _plata, 5)
    if rng.random() < .5:
        a, b = rng.choice(_SUCESIVOS), rng.choice(_SUCESIVOS)
        v = (100 + a) * (100 - b) / 100 - 100
        return _N("Cambios sucesivos", "Un precio sube %d %% y después baja %d %%. ¿Cambio total?" % (a, b), v, [a - b, -v if v else 5, a + b, 0 if v else -5, v - 2],
                  "Se multiplican: %s × %s = %s, o sea %s." % (_n((100 + a) / 100), _n((100 - b) / 100), _dec((100 + a) * (100 - b) / 10000), _pct(v)),
                  "(100+%d)*(100-%d)/100-100" % (a, b), _pct, 2)
    a, b = rng.choice(_SUCESIVOS), rng.choice(_SUCESIVOS)
    v = 100 - (100 - a) * (100 - b) / 100
    return _N("Descuentos sucesivos", "Descuentos seguidos de %d %% y %d %% equivalen a uno de…" % (a, b), v, [a + b, a + b + 2, (a + b) / 2, a * b / 100, v - 2],
              "Lo que queda: %s × %s = %s. El descuento total es %s." % (_n((100 - a) / 100), _n((100 - b) / 100), _dec((100 - a) * (100 - b) / 10000), _pct(v)),
              "100-(100-%d)*(100-%d)/100" % (a, b), _pct, 2)


# ------------------------------------------------------------------ álgebra
def _algebra(nv, rng):
    r = rng.randint
    if nv == 1:
        if rng.random() < .5:
            x, a = r(-6, 20), r(3, 18)
            return _N("Ecuación de un paso", "Resolvé: x + %d = %d" % (a, x + a), x, [x + 2 * a, -x if x else 3, x + a, a],
                      "Restá %d de los dos lados: x = %d − %d = %s." % (a, x + a, a, _n(x)), "%d-%d" % (x + a, a))
        x, a = r(2, 12), r(2, 9)
        return _N("Ecuación de un paso", "Resolvé: %dx = %d" % (a, a * x), x, [a * x - a, a * x * a, x + a, a * x + a],
                  "Dividí los dos lados por %d: x = %d ÷ %d = %d." % (a, a * x, a, x), "%d/%d" % (a * x, a))
    if nv == 2:
        a, x, b = r(2, 9), rng.choice([i for i in range(-8, 13) if i]), rng.choice([i for i in range(-15, 21) if i])
        c = a * x + b
        return _N("Ecuación lineal", "Resolvé: %s = %s" % (_poli([(a, 1), (b, 0)]), _n(c)), x, [(c + b) / a, c - b, -x, x + 1, (c - b) * a],
                  "Pasá el %s: %dx = %s. Dividí por %d: x = %s." % (_n(b), a, _n(c - b), a, _n(x)), "(%d-(%d))/%d" % (c, b, a))
    if nv == 3:
        k = rng.randrange(3)
        if k == 0:
            a, b, c, x = r(1, 4), rng.choice([i for i in range(-6, 7) if i]), r(-9, 9), r(-3, 5)
            t = [(a, 2), (b, 1), (c, 0)]
            v = _valor(t, x)
            return _N("Evaluar una función", "Si f(x) = %s, ¿cuánto vale f(%s)?" % (_poli(t), _n(x)), v,
                      [a * 2 * x + b * x + c, (a * x) ** 2 + b * x + c, a * x * x - b * x + c, v - c, v + 2],
                      "Reemplazá x por %s: %s%s%s = %s." % (_n(x), _n(a * x * x), (" − %s" if b * x < 0 else " + %s") % _n(abs(b * x)),
                                                           ((" − %s" if c < 0 else " + %s") % _n(abs(c))) if c else "", _n(v)),
                      "(%d)*(%d)**2+(%d)*(%d)+(%d)" % (a, x, b, x, c))
        if k == 1:
            b, e = rng.choice(((2, 5), (2, 6), (2, 7), (3, 3), (3, 4), (4, 3), (5, 3), (2, 8), (6, 2), (7, 2), (10, 3)))
            return _N("Potencias", "¿Cuánto es %d%s?" % (b, _sup(e)), b ** e, [b * e, b ** (e - 1), b ** (e + 1), e ** b if e ** b != b ** e else b ** e + b, b ** e + b],
                      "Es %d multiplicado por sí mismo %d veces: %s = %d." % (b, e, " × ".join([str(b)] * e) if e <= 4 else "%d × … × %d" % (b, b), b ** e),
                      "%d**%d" % (b, e))
        n = r(6, 20)
        return _N("Raíces", "¿Cuánto es √%d?" % (n * n), n, [n * n / 2, n + 1, n - 1, n * 2, n + 2],
                  "Buscá el número que al cuadrado da %d: %d × %d = %d." % (n * n, n, n, n * n), "%d**0.5" % (n * n))
    if nv == 4:
        if rng.random() < .5:
            m, dx = rng.choice([i for i in range(-5, 7) if i]), r(1, 4)
            x1, y1 = r(-3, 4), r(-5, 8)
            x2, y2 = x1 + dx, y1 + m * dx
            return _N("Pendiente", "Pendiente de la recta por (%s, %s) y (%s, %s)" % (_n(x1), _n(y1), _n(x2), _n(y2)), m,
                      [-m, m * dx, dx, m + 1, (y2 + y1) / dx],
                      "Cambio en y sobre cambio en x: (%s − %s) ÷ (%s − %s) = %s." % (_n(y2), _n(y1) if y1 >= 0 else "(%s)" % _n(y1),
                                                                                    _n(x2), _n(x1) if x1 >= 0 else "(%s)" % _n(x1), _n(m)),
                      "(%d-(%d))/(%d-(%d))" % (y2, y1, x2, x1))
        a, c = rng.sample(range(2, 10), 2)
        if a < c:
            a, c = c, a
        x, b = rng.choice([i for i in range(-6, 10) if i]), r(-12, 12)
        d = (a - c) * x + b
        return _N("x de los dos lados", "Resolvé: %s = %s" % (_poli([(a, 1), (b, 0)]), _poli([(c, 1), (d, 0)])), x,
                  [(d + b) / (a - c), (d - b) / (a + c), -x, x + 1, d - b],
                  "Juntá las x: %dx = %s. Dividí por %d: x = %s." % (a - c, _n(d - b), a - c, _n(x)), "(%d-(%d))/(%d-%d)" % (d, b, a, c))
    k = rng.randrange(3)
    if k == 0:
        x, y = r(2, 15), r(1, 9)
        if x == y:
            x += 3
        s, d = x + y, x - y
        return _N("Sistema 2×2", "x + y = %d y x − y = %s. ¿Cuánto vale x?" % (s, _n(d)), x, [y, s - d, s + d, s / 2, x + 1],
                  "Sumá las dos ecuaciones: 2x = %s, entonces x = %d." % (_n(s + d), x), "(%d+(%d))/2" % (s, d))
    if k == 1:
        p, q = sorted(rng.sample([i for i in range(-6, 9) if i], 2))
        t = [(1, 2), (-(p + q), 1), (p * q, 0)]
        return _N("Cuadrática", "%s = 0. ¿Cuál es la raíz mayor?" % _poli(t), q, [p, -q, p + q, p * q, q + 1, -p],
                  "Factorizá: (x − %s)(x − %s) = 0. Las raíces son %s y %s." % (_n(p) if p > 0 else "(%s)" % _n(p), _n(q) if q > 0 else "(%s)" % _n(q), _n(p), _n(q)),
                  "max(%d,%d)" % (p, q))
    a, b = r(2, 6), r(2, 6)
    if rng.random() < .5:
        return _T("Reglas de exponentes", "Simplificá: x%s · x%s" % (_sup(a), _sup(b)), "x" + _sup(a + b),
                  ["x" + _sup(a * b), "2x" + _sup(a + b), "x" + _sup(abs(a - b) or 1), "x" + _sup(a + b + 1), "2x" + _sup(a * b)],
                  "Misma base: los exponentes se suman. %d + %d = %d." % (a, b, a + b), {"potencia": a + b})
    return _T("Reglas de exponentes", "Simplificá: (x%s)%s" % (_sup(a), _sup(b)), "x" + _sup(a * b),
              ["x" + _sup(a + b), "x" + _sup(a ** b) if a ** b != a * b else "2x" + _sup(a), "%dx%s" % (b, _sup(a)), "x" + _sup(a * b + 1), "%dx%s" % (b, _sup(a * b))],
              "Potencia de una potencia: los exponentes se multiplican. %d × %d = %d." % (a, b, a * b), {"potencia": a * b})


# ------------------------------------------------------------------ derivadas
def _derivadas(nv, rng):
    r = rng.randint
    if nv == 1:
        if rng.random() < .7:
            c, e = r(2, 9), r(2, 6)
            return _T("Regla de la potencia", "¿Cuál es la derivada de %s?" % _mono(c, e), _mono(c * e, e - 1),
                      [_mono(c, e - 1), _mono(c * e, e), _mono(c * (e - 1), e - 1), _mono(e, e - 1), _mono(c * e, e + 1)],
                      "Bajá el exponente y restale 1: %d · %d = %d, y queda %s." % (c, e, c * e, _mono(c * e, e - 1)), {"f": _py([(c, e)])})
        a, b = r(2, 12), rng.choice([i for i in range(-9, 10) if i])
        return _T("Derivada de una recta", "¿Cuál es la derivada de %s?" % _poli([(a, 1), (b, 0)]), _n(a),
                  [_mono(a, 1), _n(b), _n(a + b), "0", _poli([(a, 1), (b, 0)])],
                  "La derivada de %s es %d (la pendiente) y la de una constante es 0." % (_mono(a, 1), a), {"f": _py([(a, 1), (b, 0)])})
    if nv == 2:
        a, b, c = r(1, 5), rng.choice([i for i in range(-5, 6) if i]), r(1, 9)
        e = rng.choice((3, 4))
        t = [(a, e), (b, 2), (c, 0)]
        d = _deriv(t)
        return _T("Suma de términos", "f(x) = %s. ¿f′(x)?" % _poli(t), _poli(d),
                  [_poli([(a * e, e), (b * 2, 2)]), _poli([(a, e - 1), (b, 1)]), _poli(d + [(c, 0)]), _poli([(a * e, e - 1), (-b * 2, 1)]),
                   _poli([(a * e, e - 1), (b, 1)])],
                  "Término a término: %s → %s, %s → %s, y la constante da 0." % (_mono(a, e), _mono(a * e, e - 1), _mono(b, 2), _mono(b * 2, 1)),
                  {"f": _py(t)})
    if nv == 3:
        k = rng.randrange(3)
        if k == 0:
            a, b, x = r(1, 4), rng.choice([i for i in range(-9, 10) if i]), r(1, 4)
            e = rng.choice((2, 3))
            t = [(a, e), (b, 1)]
            v = _valor(_deriv(t), x)
            return _N("Derivada en un punto", "f(x) = %s. ¿Cuánto vale f′(%d)?" % (_poli(t), x), v,
                      [_valor(t, x), a * e * x ** (e - 1), a * e * x ** (e - 1) - b, v + a, a * x ** (e - 1) + b],
                      "f′(x) = %s. En x = %d: %s." % (_poli(_deriv(t)), x, _n(v)), "(%d)*%d*(%d)**%d+(%d)" % (a, e, x, e - 1, b))
        c = r(2, 9)
        if k == 1:
            return _T("Exponencial", "¿Cuál es la derivada de %deˣ?" % c, "%deˣ" % c, ["%dx·eˣ⁻¹" % c, _n(c), "eˣ", "%dxeˣ" % c, "%deˣ⁻¹" % c],
                      "eˣ es su propia derivada; la constante %d queda multiplicando." % c, {"f": "%d*exp(x)" % c})
        return _T("Logaritmo", "¿Cuál es la derivada de %d ln x?" % c, "%d/x" % c, ["%dx" % c, "%d ln x" % c, "1/x", "%d/x²" % c, "ln x"],
                  "La derivada de ln x es 1/x; la constante %d queda multiplicando." % c, {"f": "%d*log(x)" % c})
    if nv == 4:
        k = rng.randrange(3)
        if k == 0:
            a, b, n = r(2, 5), rng.choice([i for i in range(-9, 10) if i]), r(2, 4)
            u = _lin(a, b)
            return _T("Regla de la cadena", "¿Cuál es la derivada de %s%s?" % (u, _sup(n)), "%d%s%s" % (n * a, u, _sup(n - 1) if n > 2 else ""),
                      ["%d%s%s" % (n, u, _sup(n - 1) if n > 2 else ""), "%d%s%s" % (n * a, u, _sup(n)), "%d%s%s" % (a, u, _sup(n - 1) if n > 2 else ""),
                       "%d%s%s" % (n, u, _sup(n)), "%d%s%s" % (n * a, u, _sup(n + 1))],
                      "Afuera: %d·( )%s. Adentro: la derivada de %s es %d. Se multiplican: %d." % (n, _sup(n - 1), u[1:-1], a, n * a),
                      {"f": "((%d)*x+(%d))**%d" % (a, b, n)})
        if k == 1:
            c = r(2, 9)
            return _T("Regla de la cadena", "¿Cuál es la derivada de e%sˣ?" % _sup(c), "%de%sˣ" % (c, _sup(c)),
                      ["e%sˣ" % _sup(c), "%deˣ" % c, "%dx·e%sˣ" % (c, _sup(c)), "e%sˣ/%d" % (_sup(c), c), "%de%sˣ" % (c, _sup(c - 1))],
                      "eᵘ se deriva como eᵘ por la derivada de u: la de %dx es %d." % (c, c), {"f": "exp(%d*x)" % c})
        a, b = r(2, 6), r(1, 9)
        return _T("Regla de la cadena", "¿Cuál es la derivada de ln%s?" % _lin(a, b), "%d/%s" % (a, _lin(a, b)),
                  ["1/%s" % _lin(a, b), "%d ln%s" % (a, _lin(a, b)), "%d/x" % a, "1/(%dx)" % a, "%d%s" % (a, _lin(a, b))],
                  "ln u se deriva como u′/u: arriba va %d, abajo %s." % (a, _lin(a, b)[1:-1]), {"f": "log((%d)*x+(%d))" % (a, b)})
    k = rng.randrange(4)
    if k == 0:
        c = r(1, 6)
        pre = "" if c == 1 else str(c)
        return _T("Regla del producto", "¿Cuál es la derivada de %sx·eˣ?" % pre, "%seˣ(x + 1)" % pre,
                  ["%seˣ" % pre, "%sx·eˣ" % pre, "%seˣ(x − 1)" % pre, "%sx²·eˣ" % pre, "%seˣ + 1" % pre],
                  "(u·v)′ = u′v + u·v′: %seˣ + %sx·eˣ. Sacá eˣ de factor común." % (pre, pre), {"f": "%d*x*exp(x)" % c})
    if k == 1:
        return _T("Regla del producto", "¿Cuál es la derivada de x·ln x?", "ln x + 1", ["1/x", "ln x", "ln x + x", "x/ln x", "1 + 1/x"],
                  "(u·v)′ = u′v + u·v′: 1·ln x + x·(1/x) = ln x + 1.", {"f": "x*log(x)"})
    if k == 2:
        a, b = rng.choice([i for i in range(-6, 8) if i]), rng.choice([i for i in range(-6, 8) if i])
        t = [(1, 2), (a + b, 1), (a * b, 0)]
        fx = "(x %s %d)(x %s %d)" % ("+" if a > 0 else MENOS, abs(a), "+" if b > 0 else MENOS, abs(b))
        return _T("Regla del producto", "¿Cuál es la derivada de %s?" % fx, _poli(_deriv(t)),
                  [_poli([(2, 1), (a * b, 0)]), _poli([(1, 1), (a + b, 0)]), "1", _poli([(2, 1), (-(a + b), 0)]) if a + b else "2x + 1", _poli(t), "2"],
                  "Distribuí: %s. Después derivá término a término." % _poli(t), {"f": _py(t)})
    a, b, n, x = r(2, 3), rng.choice((-3, -2, -1, 1, 2)), rng.choice((2, 3)), r(1, 2)
    v = n * a * (a * x + b) ** (n - 1)
    return _N("Cadena en un punto", "f(x) = %s%s. ¿Cuánto vale f′(%d)?" % (_lin(a, b), _sup(n), x), v,
              [n * (a * x + b) ** (n - 1), (a * x + b) ** n, n * a * (a * x + b) ** n, v + a, a * (a * x + b) ** (n - 1)],
              "f′(x) = %d%s%s. En x = %d: %d · %s = %s." % (n * a, _lin(a, b), _sup(n - 1) if n > 2 else "", x, n * a, _n((a * x + b) ** (n - 1)), _n(v)),
              "%d*%d*((%d)*%d+(%d))**%d" % (n, a, a, x, b, n - 1))


# ------------------------------------------------------------------ negocios
def _negocios(nv, rng):
    r = rng.randint
    if nv == 1:
        if rng.random() < .5:
            q, p = 10 * r(2, 9), r(6, 25)
            c = 10 * r(max(1, q * p // 40), max(2, q * p // 14))
            v = q * p - c
            return _N("Ganancia", "Vendés %d unidades a %s; el costo total es %s. ¿Ganancia?" % (q, _plata(p), _plata(c)), v,
                      [q * p, q * p + c, c - q * p, v + 100, p - c],
                      "Ganancia = ingreso − costo: %d × %d = %s, menos %s = %s." % (q, p, _n(q * p), _n(c), _n(v)), "%d*%d-%d" % (q, p, c), _plata, 10)
        cap, t, años = 500 * r(1, 10), rng.choice((2, 4, 5, 6, 8, 10)), r(2, 5)
        v = cap * t * años // 100
        return _N("Interés simple", "%s al %d %% anual simple por %d años. ¿Interés ganado?" % (_plata(cap), t, años), v,
                  [cap * t // 100, cap + v, cap * t * años // 10, v + cap * t // 100, cap * años // 100],
                  "I = capital × tasa × tiempo: %d × %s × %d = %s." % (cap, _n(t / 100), años, _n(v)), "%d*%d*%d/100" % (cap, t, años), _plata, 10)
    if nv == 2:
        cu, m = r(3, 12), rng.choice((2, 4, 5, 8, 10))
        p = cu + m
        q = 10 * r(3, 30)
        fijo = m * q
        if rng.random() < .6:
            return _N("Punto de equilibrio", "Costo fijo %s, costo unitario %s, precio %s. ¿Equilibrio?" % (_plata(fijo), _plata(cu), _plata(p)), q,
                      [fijo / p, fijo / cu, fijo // (p + cu), q + 10, fijo / m / 2],
                      "Cada unidad deja %d − %d = %d. Hacen falta %s ÷ %d = %d unidades." % (p, cu, m, _n(fijo), m, q), "%d/(%d-%d)" % (fijo, p, cu), _n, 10)
        n = q + 10 * r(1, 9)
        v = n * m - fijo
        return _N("Ganancia", "Fijo %s, costo unitario %s, precio %s. ¿Ganancia con %d?" % (_plata(fijo), _plata(cu), _plata(p), n), v,
                  [n * p - fijo, n * m, n * m + fijo, v + 100, n * p],
                  "Cada unidad deja %d: %d × %d = %s, menos el fijo %s = %s." % (m, n, m, _n(n * m), _n(fijo), _n(v)), "%d*(%d-%d)-%d" % (n, p, cu, fijo), _plata, 10)
    if nv == 3:
        x = 5 * r(1, 8)
        if rng.random() < .5:
            a, b, c = r(1, 4), r(2, 30), 50 * r(1, 10)
            t = [(a, 2), (b, 1), (c, 0)]
            v = 2 * a * x + b
            return _N("Costo marginal", "C(x) = %s. ¿Costo marginal en x = %d?" % (_poli(t), x), v,
                      [_valor(t, x), 2 * a * x, a * x + b, v + c, 2 * a + b],
                      "El costo marginal es C′(x) = %s. En x = %d da %s." % (_poli(_deriv(t)), x, _n(v)), "2*%d*%d+%d" % (a, x, b), _plata, 5)
        a = r(1, 3)
        b = 2 * a * x + 10 * r(1, 9)
        t = [(b, 1), (-a, 2)]
        v = b - 2 * a * x
        return _N("Ingreso marginal", "R(x) = %s. ¿Ingreso marginal en x = %d?" % (_poli(t), x), v,
                  [_valor(t, x), b, b - a * x, -2 * a * x, b + 2 * a * x],
                  "El ingreso marginal es R′(x) = %s. En x = %d da %s." % (_poli(_deriv(t)), x, _n(v)), "%d-2*%d*%d" % (b, a, x), _plata, 5)
    if nv == 4:
        if rng.random() < .5:
            a, xv = r(1, 4), 5 * r(2, 12)
            b, c = 2 * a * xv, 100 * r(1, 9)
            t = [(-a, 2), (b, 1), (-c, 0)]
            return _N("Ganancia máxima", "P(x) = %s. ¿Qué x maximiza la ganancia?" % _poli(t), xv, [b / a, b, xv * 2 + 5, xv / 2, c / a],
                      "Máximo donde P′(x) = 0: %s = 0, entonces x = %d ÷ %d = %d." % (_poli(_deriv(t)), b, 2 * a, xv), "%d/(2*%d)" % (b, a), _n, 5)
        cap, t, años = 1000 * r(1, 9), rng.choice((10, 20, 5)), rng.choice((2, 2, 3))
        v = cap * (100 + t) ** años / 100 ** años
        return _N("Interés compuesto", "%s al %d %% anual compuesto por %d años. ¿Monto final?" % (_plata(cap), t, años), v,
                  [cap + cap * t * años / 100, cap * t * años / 100, cap * (100 + t) / 100, v + cap * t / 100, cap * (100 + t * años) ** 2 / 10000],
                  "M = capital × (1 + tasa)ⁿ: %d × %s%s = %s." % (cap, _n((100 + t) / 100), _sup(años), _n(v)), "%d*(1+%d/100)**%d" % (cap, t, años), _plata, 10)
    k = rng.randrange(3)
    if k == 0:
        dp, e = rng.choice((5, 10, 20, 25)), rng.choice((0.4, 0.5, 0.8, 1.2, 1.5, 2, 3))
        dq = dp * e
        return _N("Elasticidad", "El precio sube %d %% y la demanda baja %s. ¿Elasticidad?" % (dp, _pct(dq)), e, [dp / dq, dq - dp if dq != dp else 1.1, dp * dq / 100, e + 1, dq + dp],
                  "E = cambio %% de la cantidad ÷ cambio %% del precio: %s ÷ %d = %s." % (_n(dq), dp, _n(e)), "%s/%d" % (dq, dp), _n, .5)
    if k == 1:
        e = rng.choice((0.3, 0.5, 0.8, 1.4, 2, 2.5))
        bien = "Inelástica" if e < 1 else "Elástica"
        return _T("Elasticidad", "La elasticidad de la demanda es %s. Entonces es…" % _n(e), bien,
                  ["Elástica" if e < 1 else "Inelástica", "Unitaria", "Perfecta", "Nula"],
                  "Menor que 1: inelástica (la cantidad reacciona poco). Mayor que 1: elástica.", {"texto": bien})
    p, x = 10 * r(4, 9), 5 * r(1, 3)
    b, c = 10 * r(1, 3), 100 * r(1, 5)
    v = p - b - 2 * x
    return _N("Ganancia marginal", "R(x) = %dx y C(x) = x² + %dx + %d. ¿Cuánto vale P′(%d)?" % (p, b, c, x), v,
              [p - b, p * x - (x * x + b * x + c), p - 2 * x, v - c, p - b + 2 * x],
              "P = R − C, así que P′(x) = %d − 2x. En x = %d da %s." % (p - b, x, _n(v)), "%d-%d-2*%d" % (p, b, x), _plata, 5)


_GEN = {"mental": _mental, "porcentajes": _porcentajes, "algebra": _algebra, "derivadas": _derivadas, "negocios": _negocios}
_ORDEN = ("mental", "porcentajes", "algebra", "derivadas", "negocios")


def generar(modo, nivel, rng):
    """Un ejercicio: {"modo", "nivel", "tema", "texto", "opciones" (4, ya mezcladas), "bien" (índice), "explica"}."""
    try:
        nivel = int(nivel)
    except (TypeError, ValueError):
        nivel = 1
    nivel = min(NIVEL_MAX, max(1, nivel))
    for _ in range(40):                       # si un sorteo deja menos de 4 opciones distintas, se sortea otro
        real = modo if modo in _GEN else rng.choice(_ORDEN)
        tema, texto, bien, malos, explica, chequeo, relleno = _GEN[real](nivel, rng)
        ops = [bien]
        for m in malos:
            if m not in ops and len(ops) < 4:
                ops.append(m)
        i = 0
        while relleno is not None and len(ops) < 4 and i < 60:
            c = relleno(i)
            i += 1
            if c not in ops:
                ops.append(c)
        if len(ops) == 4:
            rng.shuffle(ops)
            return {"modo": real, "nivel": nivel, "tema": tema, "texto": texto, "opciones": ops, "bien": ops.index(bien),
                    "explica": explica, "_chequeo": chequeo}
    raise RuntimeError("no pude armar un ejercicio de %s nivel %s" % (modo, nivel))
