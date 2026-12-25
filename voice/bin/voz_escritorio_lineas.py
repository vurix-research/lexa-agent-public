"""Órdenes de una línea para el piloto de escritorio: la IA escribe una línea por paso y cada línea completa se valida al
llegar, mientras la IA sigue escribiendo. También: la validación de las coordenadas y el detector de cambio de pantalla
(en miniatura, así no cuesta casi nada). Las reglas de seguridad no están acá: están en voz_escritorio.py.

Adaptado de Freefall (https://github.com/walidboulanouar/freefall), commit 67d375713405aab12cea4bc5eadab121d822af71:
el analizador de líneas en streaming (src/freefall/commands.py, LineParser). Freefall usa una grilla de 0 a 1000; acá van
píxeles de la captura: con la grilla, el modelo rápido acertó 0 de 12 clics, y en píxeles 12 de 12 (2026-12-23). Licencia MIT, Copyright (c) 2026 Freefall contributors. Esta versión es modificada.
Textos en THIRD_PARTY_NOTICES.md (en la raíz de lexa-agent).
"""
import re

RIESGOS = ("ninguno", "enviar", "pagar", "borrar")
MIN_DIF_MUESTRA = 30     # suma de diferencias RGB que cuenta un píxel de la miniatura como cambiado
PASO_MINIATURA = 8       # un píxel de cada 8 en la miniatura
TOPE_MUESTRAS = 6        # cuántas muestras tienen que cambiar para decir que la pantalla cambió

RE_ORDEN = re.compile(r"^(ABRIR|VENTANA|ESCRIBIR|TECLA|CLIC|DOBLE|ACERCAR|ESPERAR|LISTO|NECESITO)(?![\w])[ \t]*:?[ \t]*(.*)$", re.I)


def caja_valida(nums, ancho, alto):
    """[x0, y0, x1, y1] en píxeles de la captura, o None si no tiene sentido (fuera de la imagen o vacía)."""
    if len(nums) != 4:
        return None
    x0, y0, x1, y1 = nums
    return [x0, y0, x1, y1] if 0 <= x0 < x1 <= ancho and 0 <= y0 < y1 <= alto else None


def _campo(partes, i):
    """Un campo opcional de CLIC: "" si falta o es un guion."""
    if len(partes) <= i:
        return ""
    v = partes[i].strip()
    return "" if v in ("", "-") else v


def parse(linea, ancho, alto):
    """Una línea de comando -> acción para voz_escritorio.correr, o None si no es un comando válido.

    Formas (la IA escribe una por línea):
      ABRIR: app | VENTANA: nombre | ESCRIBIR: texto | TECLA: nombre | ESPERAR
      CLIC x0 y0 x1 y1 | etiqueta | cartel | riesgo      (DOBLE, igual; coordenadas en píxeles de la captura)
      LISTO: lo que quedó | evidencia                     NECESITO: qué falta
      ACERCAR x0 y0 x1 y1                                 mirar de cerca esa zona
    """
    s = re.sub(r"^[\s`*-]+|[\s`]+$", "", linea)  # viñetas, comillas invertidas y espacios de los bordes
    m = RE_ORDEN.match(s)
    if not m:
        return None
    verbo, resto = m.group(1).upper(), m.group(2).strip()
    if verbo == "ABRIR" and resto:
        return {"tipo": "abrir", "texto": resto[:80]}
    if verbo == "VENTANA" and resto:
        return {"tipo": "ventana", "texto": resto[:80]}
    if verbo == "ESCRIBIR" and resto:
        return {"tipo": "escribir", "texto": resto[:2000]}
    if verbo == "TECLA" and resto:
        return {"tipo": "tecla", "tecla": resto.split()[0].lower()}
    if verbo == "ESPERAR":
        return {"tipo": "esperar"}
    if verbo == "NECESITO" and resto:
        return {"tipo": "necesito", "texto": resto[:300]}
    if verbo == "LISTO":
        texto, _, evidencia = resto.partition(" | ")
        return {"tipo": "listo", "texto": texto.strip()[:600], "evidencia": evidencia.strip()[:300]}
    if verbo in ("CLIC", "DOBLE", "ACERCAR"):
        partes = resto.split("|")
        nums = partes[0].replace(",", " ").split()
        try:
            numeros = [float(n) for n in nums]
        except ValueError:
            return None
        caja = caja_valida(numeros, ancho, alto)
        if caja is None:
            return None
        if verbo == "ACERCAR":
            return {"tipo": "acercar", "caja": caja}
        riesgo = _campo(partes, 3).lower()
        return {"tipo": "doble_clic" if verbo == "DOBLE" else "clic", "caja": caja,
                "etiqueta": _campo(partes, 1)[:80], "cartel": _campo(partes, 2)[:160],
                "riesgo": riesgo if riesgo in RIESGOS else ""}
    return None


class Lineas:
    """Pedazos de texto de la IA -> órdenes completas, en cuanto termina cada línea. Lo que no es un comando se cuenta y no se hace."""

    def __init__(self, ancho, alto):
        self.ancho, self.alto = ancho, alto
        self.resto = ""
        self.descartadas = 0

    def alimentar(self, pedazo):
        self.resto += pedazo
        salida = []
        while "\n" in self.resto:
            linea, self.resto = self.resto.split("\n", 1)
            salida += self._linea(linea)
        return salida

    def cerrar(self):
        """Al terminar la IA: la última línea, aunque no tenga salto."""
        linea, self.resto = self.resto, ""
        return self._linea(linea)

    def _linea(self, linea):
        if not linea.strip():
            return []
        a = parse(linea, self.ancho, self.alto)
        if a is None:
            self.descartadas += 1
            return []
        return [a]


# ------------------------------------------------------------------ cambio de pantalla

def miniatura(pix, ancho, alto, paso=PASO_MINIATURA, zona=None):
    """Una muestra chica de una captura RGB cruda (grim -t ppm): un píxel cada `paso`. Son bytes RGB, 3 por muestra.
    zona (x0, y0, x1, y1 en píxeles): solo esa parte, p. ej. la ventana en la que se trabaja (una terminal que escribe al
    lado no cuenta como "la pantalla todavía cambia")."""
    x0, y0, x1, y1 = zona or (0, 0, ancho, alto)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(ancho, x1), min(alto, y1)
    trozos = []
    for y in range(y0, y1, paso):
        base = y * ancho * 3
        trozos.extend(pix[i:i + 3] for i in range(base + x0 * 3, base + x1 * 3, paso * 3))
    return b"".join(trozos)


def hubo_cambio(a, b, tope=TOPE_MUESTRAS):
    """True si entre dos miniaturas cambiaron más de `tope` muestras. Si no se puede comparar (None o tamaños distintos), True:
    no se da por quieta una pantalla que no se pudo mirar."""
    if not a or not b or len(a) != len(b):
        return True
    n = 0
    for i in range(0, len(a), 3):
        if abs(a[i] - b[i]) + abs(a[i + 1] - b[i + 1]) + abs(a[i + 2] - b[i + 2]) > MIN_DIF_MUESTRA:
            n += 1
            if n > tope:
                return True
    return False



ANIMACION = 0.01         # hasta esta parte de la pantalla moviéndose es un cursor, un reloj o un ícono que gira


def solo_animacion(a, b):
    """True si lo que cambió entre dos miniaturas es tan poco que la pantalla ya está cargada."""
    if not a or not b or len(a) != len(b):
        return False
    return not hubo_cambio(a, b, tope=max(TOPE_MUESTRAS, int(len(a) / 3 * ANIMACION)))


# ------------------------------------------------------------------ ¿el scroll movió la página?
# Idea de Opensky (https://github.com/saadkamal/opensky, app/controls/outcome.js, commit 20b21ac1b82d2a05b92a70ff3d1d26b76f81ac3a,
# MIT, Copyright (c) 2026 Saad Kamal and Opensky contributors):
# votar cuánto se corrió cada renglón, así un video o un reloj no pasan por scroll. Reescrito para capturas crudas.
BANDAS = 8               # columnas en que se parte la ventana: un costado fijo o un video no tapan al resto
MIN_VOTOS = 12           # renglones que tienen que haberse corrido lo mismo
QUIETO = 0.7             # con esta parte igual y nada corrido, la página no se movió


def se_movio(antes, despues, zona, hacia):
    """¿La página se corrió entre dos capturas crudas (ancho, alto, píxeles)? hacia: 1 = bajó, -1 = subió.
    True si se corrió para ese lado, False si quedó en el lugar (aunque algo adentro se mueva), None si no se sabe."""
    if not antes or not despues or antes[:2] != despues[:2]:
        return None
    ancho, _, pa = antes
    pb = despues[2]
    x0, y0, x1, y1 = zona
    paso = (x1 - x0) // BANDAS
    if paso < 24 or y1 - y0 < 60:
        return None
    votos, iguales, total = {}, 0, 0
    for b in range(BANDAS):
        i = (x0 + b * paso) * 3
        fila = lambda pix, y: bytes(pix[y * ancho * 3 + i:y * ancho * 3 + i + paso * 3])
        donde = {}
        for y in range(y0, y1):
            f = fila(pa, y)
            if f != f[:3] * paso:  # un renglón de un solo color entra en cualquier lado: no dice nada
                donde.setdefault(f, []).append(y)
        for y in range(y0, y1, 3):
            f = fila(pb, y)
            if f == f[:3] * paso:
                continue
            total += 1
            if f == fila(pa, y):
                iguales += 1
                continue
            ys = donde.get(f, ())
            if len(ys) <= 3:       # lo que se repite por toda la página tampoco vota
                for y_antes in ys:
                    votos[y_antes - y] = votos.get(y_antes - y, 0) + 1
    if votos:
        corrido, n = max(votos.items(), key=lambda v: v[1])
        if n >= MIN_VOTOS and corrido * hacia > 0:
            return True
    return False if total and iguales >= QUIETO * total else None
