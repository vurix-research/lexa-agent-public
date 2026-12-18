"""Colores estables por hablante, agrupado de intervenciones y texto exportable.

Yo y Otra persona tienen tono fijo. El resto (Otra persona 2, nombres, …)
toma una paleta de 4 extras según el nombre, siempre el mismo.
"""
import re
import unicodedata

YO = "Yo"
OTRA = "Otra persona"

# Cada hablante tiene un tono; cómo se pinta depende del modo de la ventana, porque un fondo suave
# claro con letras blancas encima (o un nombre oscuro sobre vidrio oscuro) no se lee.
# Por modo: "fg" = color del nombre y de la barra; "bg" = (r, g, b, alfa) del fondo de la intervención.
# El texto de la intervención usa la tinta normal del modo.
MODOS = ("claro", "oscuro", "transp_oscuro", "transp_claro")

# Nombre/barra sobre fondos claros y sobre fondos oscuros.
_FG_CLARO = ("#2A2145", "#2f6b4f", "#7a5a1e", "#6b3d5c", "#1f5f5f", "#8b3a32")
_FG_OSCURO = ("#CDBEFA", "#9ED8BA", "#E8C987", "#E6B5D6", "#93D6D6", "#F2ADA3")
# Fondo suave: pastel en claro, el mismo tono bien oscuro en oscuro.
_BG_CLARO = ((239, 237, 245), (240, 248, 243), (248, 243, 232), (244, 234, 241), (230, 243, 243), (246, 235, 233))
_BG_OSCURO = ((38, 33, 58), (24, 44, 35), (50, 40, 20), (48, 30, 43), (20, 44, 46), (54, 30, 27))
# Cuánto tapa el fondo suave. En los transparentes va más denso: detrás puede haber cualquier foto.
_ALFA = {"claro": 1.0, "oscuro": 0.70, "transp_oscuro": 0.62, "transp_claro": 0.78}
# De qué raíz cuelga cada modo (mismo orden de cascada que css._VIDRIO).
_RAIZ = {
    "claro": "window.flow-lexa",
    "oscuro": "window.flow-lexa.tema-oscuro",
    "transp_oscuro": "window.flow-lexa.tema-liquido",
    "transp_claro": "window.flow-lexa.tema-liquido-claro",
}
NOMBRES_PALETA = (YO, OTRA, "ámbar", "ciruela", "teal", "rojo ladrillo")


def paleta(modo="claro"):
    """Lista de {"fg", "bg"} por hablante para un modo. bg = (r, g, b, alfa)."""
    if modo not in MODOS:
        modo = "claro"
    oscuro = modo in ("oscuro", "transp_oscuro")
    fgs = _FG_OSCURO if oscuro else _FG_CLARO
    bgs = _BG_OSCURO if oscuro else _BG_CLARO
    return [{"fg": fg, "bg": (*bg, _ALFA[modo])} for fg, bg in zip(fgs, bgs)]


def _hex(rgb):
    return "#%02x%02x%02x" % tuple(int(round(c)) for c in rgb[:3])


# Compatibilidad: pares (fg, bg) del modo claro, con el fondo opaco.
PALETA = tuple((d["fg"], _hex(d["bg"])) for d in paleta("claro"))
YO_FG, YO_BG = PALETA[0]
OTRA_FG, OTRA_BG = PALETA[1]
EXTRAS = PALETA[2:]


def _norm(nombre):
    return " ".join(str(nombre or "").strip().lower().split())


def _hash_estable(s):
    h = 2166136261
    for ch in s:
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def indice_hablante(nombre):
    """0=Yo, 1=Otra persona, 2–5 extras. Estable para el mismo nombre."""
    n = _norm(nombre)
    if n in ("yo", "vos", "me", "mí", "mi"):
        return 0
    if n in ("otra persona", "otra persona 1", "otra", "el otro", "la otra"):
        return 1
    m = re.fullmatch(r"otra persona (\d+)", n)
    if m:
        k = int(m.group(1))
        if k <= 1:
            return 1
        return 2 + ((k - 2) % 4)
    if not n:
        return 1
    return 2 + (_hash_estable(n) % 4)


def es_generico(nombre):
    """True para Yo, Otra persona y Otra persona N: los nombres que pone Lexa sola."""
    n = _norm(nombre)
    return n in ("yo", "otra persona") or bool(re.fullmatch(r"otra persona \d+", n))


def mostrar(nombre):
    """El nombre como se le muestra a la persona: los que pone Lexa van en el idioma de la interfaz
    (guardados quedan siempre «Yo» / «Otra persona N»); los que escribió alguien, tal cual."""
    from flow_lexa import textos as tx
    n = _norm(nombre)
    if n == "yo":
        return tx.VOZ_YO
    m = re.fullmatch(r"otra persona(?: (\d+))?", n)
    if m:
        return tx.VOZ_OTRA if not m.group(1) or int(m.group(1)) <= 1 else tx.VOZ_OTRA_N.format(n=int(m.group(1)))
    return str(nombre or "")


NOMBRE_MAX = 40


def limpiar_nombre(nombre):
    """Nombre de una voz tal como se guarda: un renglón, sin signos que rompan «Nombre: texto»."""
    s = " ".join(str(nombre or "").replace(":", " ").replace("*", " ").split())
    return s[:NOMBRE_MAX].strip()


def nombres_de(segs):
    """Los nombres que aparecen en la transcripción, en orden de aparición."""
    out, vistos = [], set()
    for s in segs or []:
        if not isinstance(s, dict) or not str(s.get("texto") or "").strip():
            continue
        q = str(s.get("quien") or "").strip() or OTRA
        if _norm(q) not in vistos:
            vistos.add(_norm(q))
            out.append(q)
    return out


def mapa_colores(segs_o_nombres):
    """{nombre normalizado: índice de color} para UNA grabación, sin repetir color mientras alcancen.

    Yo y «Otra persona N» conservan su color de siempre. Un nombre propio toma el primer color libre
    (nunca el de Yo), en orden de aparición: así tres personas con nombre no quedan del mismo color,
    que es lo que pasaba al elegirlo solo por el nombre.
    """
    nombres = segs_o_nombres or []
    if nombres and isinstance(nombres[0], dict):
        nombres = nombres_de(nombres)
    mapa, propios = {}, []
    for q in nombres:
        n = _norm(q)
        if n in mapa or n in propios:
            continue
        if es_generico(q) or not n:
            mapa[n] = indice_hablante(q)
        else:
            propios.append(n)
    libres = [i for i in range(1, len(_FG_CLARO)) if i not in mapa.values()]
    for k, n in enumerate(propios):
        mapa[n] = libres[k] if k < len(libres) else 1 + (k % (len(_FG_CLARO) - 1))
    return mapa


def renombrar_en_segs(segs, viejo, nuevo):
    """Copia de los segmentos con `viejo` cambiado por `nuevo`. (segmentos, cuántos cambió)."""
    v, out, n = _norm(viejo), [], 0
    for s in segs or []:
        if isinstance(s, dict) and _norm(str(s.get("quien") or "").strip() or OTRA) == v:
            s = dict(s, quien=nuevo)
            n += 1
        out.append(s)
    return out, n


def renombrar_en_texto(texto, viejo, nuevo):
    """Cambia el nombre en un texto libre (resumen, tarea, decisión), solo como palabra entera.

    «Yo» no se toca en texto libre: es una palabra común («yo creo que…») y no se puede saber cuándo
    nombra a la persona. «Otra persona» no arrastra a «Otra persona 2».
    """
    t, v = str(texto or ""), " ".join(str(viejo or "").split())
    if not t or not v or _norm(v) == "yo" or v == nuevo:
        return t
    gen = es_generico(v)
    patron = r"(?<!\w)" + r"\s+".join(re.escape(x) for x in v.split()) + r"(?!\w)" + (r"(?!\s+\d)" if gen else "")
    return re.sub(patron, lambda _m: nuevo, t, flags=re.I if gen else 0)


def color_hablante(nombre, mapa=None):
    i = (mapa or {}).get(_norm(nombre))
    if i is None:
        i = indice_hablante(nombre)
    fg, bg = PALETA[i]
    return {
        "indice": i,
        "fg": fg,
        "bg": bg,
        "clase": f"habla-{i}",
        "nombre": NOMBRES_PALETA[i],
    }


def agrupar_intervenciones(segs):
    """Junta intervenciones consecutivas del mismo hablante."""
    out = []
    for s in segs or []:
        if not isinstance(s, dict):
            continue
        texto = " ".join(str(s.get("texto") or "").split())
        if not texto:
            continue
        quien = str(s.get("quien") or "").strip() or OTRA
        try:
            t = float(s.get("t") or 0)
        except (TypeError, ValueError):
            t = 0.0
        marca = str(s.get("marca") or "")
        if out and out[-1]["quien"] == quien:
            out[-1]["textos"].append(texto)
            out[-1]["tiempos"].append(t)
            out[-1]["texto"] = " ".join(out[-1]["textos"])
            continue
        out.append({
            "t": t,
            "marca": marca,
            "quien": quien,
            "texto": texto,
            "textos": [texto],
            "tiempos": [t],      # inicio de cada tramo de `textos`, para escuchar desde ahí
        })
    return out


def transcripcion_md(segs):
    """Markdown sin colores: **Yo:** texto, grupos separados por línea en blanco."""
    grupos = agrupar_intervenciones(segs)
    if not grupos:
        return "(sin transcripción)\n"
    lineas = []
    for g in grupos:
        lineas.append(f"**{mostrar(g['quien'])}:** {g['texto']}")
        lineas.append("")
    return "\n".join(lineas).rstrip() + "\n"


def _plegar(texto):
    """Texto sin tildes ni mayúsculas, y de qué letra del original sale cada letra plegada."""
    letras, origen = [], []
    for i, ch in enumerate(texto or ""):
        for c in unicodedata.normalize("NFD", ch):
            if unicodedata.combining(c):
                continue
            for k in c.lower():
                letras.append(k)
                origen.append(i)
    return "".join(letras), origen


def plegar(texto):
    """'Mudanza MÉNDEZ' -> 'mudanza mendez' (para comparar sin tildes ni mayúsculas)."""
    return _plegar(texto)[0]


def coincidencias(texto, q):
    """Lista de (inicio, fin) en el texto, sin distinguir mayúsculas ni tildes («camion» encuentra
    «Camión»). Las posiciones son del texto original."""
    t = texto or ""
    needle = plegar(" ".join(str(q or "").split()))
    if not needle:
        return []
    low, origen = _plegar(t)
    out = []
    i = 0
    step = max(1, len(needle))
    while True:
        j = low.find(needle, i)
        if j < 0:
            break
        a = origen[j]
        z = origen[j + len(needle) - 1] + 1
        while z < len(t) and unicodedata.combining(t[z]):     # la tilde suelta va con su letra
            z += 1
        out.append((a, z))
        i = j + step
    return out


def siguiente_hit(hits, actual, direccion=1):
    """Índice del siguiente/anterior hit. actual puede ser None."""
    if not hits:
        return None
    if actual is None:
        return 0 if direccion >= 0 else len(hits) - 1
    nxt = int(actual) + (1 if direccion >= 0 else -1)
    if nxt >= len(hits):
        return 0
    if nxt < 0:
        return len(hits) - 1
    return nxt


def indice_marca(grupos, marca):
    """Índice del grupo cuya marca coincide (00:12 / 0:12). None si no hay."""
    q = str(marca or "").strip()
    if not q:
        return None
    qn = q.replace(".", ":")
    for i, g in enumerate(grupos or []):
        m = str(g.get("marca") or "").strip().replace(".", ":")
        if m == qn or m.lstrip("0") == qn.lstrip("0"):
            return i
        # 1:02 == 01:02
        try:
            def _segs(s):
                a, b = s.split(":")
                return int(a) * 60 + int(b)
            if _segs(m) == _segs(qn):
                return i
        except (ValueError, TypeError):
            pass
    return None


def transcripcion_plana(segs):
    """Texto para copiar toda la transcripción (con marcas discretas)."""
    grupos = agrupar_intervenciones(segs)
    lineas = []
    for g in grupos:
        marca = g.get("marca") or ""
        quien = mostrar(g.get("quien") or "")
        texto = g.get("texto") or ""
        if marca:
            lineas.append(f"{marca} {quien}: {texto}".strip())
        else:
            lineas.append(f"{quien}: {texto}".strip())
    return "\n".join(lineas)


def contraste(fg, bg):
    """Contraste WCAG de dos hex #rrggbb."""

    def lin(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    def lum(h):
        h = str(h).lstrip("#")
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)

    L1, L2 = lum(fg), lum(bg)
    hi, lo = max(L1, L2), min(L1, L2)
    return (hi + 0.05) / (lo + 0.05)


def css_hablantes():
    """Reglas CSS para barras, nombres y fondos suaves, en los cuatro modos."""
    partes = []
    for modo in MODOS:
        q = _RAIZ[modo]
        for i, d in enumerate(paleta(modo)):
            r, g, b, alfa = d["bg"]
            partes.append(f"""
{q} box.intervencion.habla-{i} {{
    background: rgba({r}, {g}, {b}, {alfa});
}}
{q} box.barra-habla.habla-{i} {{
    background: {d["fg"]};
}}
{q} label.quien-habla.habla-{i}, {q} .quien-habla.habla-{i} {{
    color: {d["fg"]};
}}
""")
    return "\n".join(partes)
