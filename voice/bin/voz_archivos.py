"""Archivos y documentos por voz, todo local: 0 tokens y nada sale de la compu.

"buscame el pdf del contrato", "dónde está el archivo de la factura", "abrí la planilla de gastos de octubre",
"buscá en mis documentos beca", "la foto de ayer". Si hay varios, una tarjeta numerada y "la segunda" / "abrí la carpeta".
Índice: sqlite FTS5 en ~/.local/share/lexa/archivos.db con nombre, carpeta, tipo, fecha y el texto de los documentos
(pdf, docx, odt, xlsx, pptx, txt, md, csv). Se arma en segundo plano y después solo lee lo que cambió.
Carpetas: las personales (Documentos, Descargas, Escritorio, Imágenes, Videos, Música) y las que agregues en
~/.config/voz/archivos.txt (una por renglón; "-carpeta" la saca). Afuera: ocultas, repos de git, node_modules y carpetas
que se llaman secret, privado, claves o contraseñas.
Pruebas: VOZ_ARCHIVOS_DIRS (carpetas separadas por ":"), VOZ_ARCHIVOS_DB, VOZ_ARCHIVOS_ESTADO.
"""
import difflib
import fcntl
import json
import os
import re
import sqlite3
import subprocess
import time
import unicodedata
import zipfile
from datetime import datetime, timedelta

CASA = os.path.expanduser("~")
DB = os.environ.get("VOZ_ARCHIVOS_DB") or os.path.join(
    os.environ.get("XDG_DATA_HOME") or os.path.join(CASA, ".local", "share"), "lexa", "archivos.db")
CONFIG = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(CASA, ".config"), "voz", "archivos.txt")
ESTADO = os.environ.get("VOZ_ARCHIVOS_ESTADO") or os.path.join(CASA, ".cache", "voz", "archivos-ultima.json")
VIGENCIA = 180          # s que vale "la segunda" después de una lista
VIEJO = 30 * 60         # índice más viejo que esto: se actualiza en segundo plano
MAX_TEXTO = 20000       # caracteres de texto por documento
MAX_MB_TEXTO = 50
MAX_PROFUNDIDAD = 8
MAX_ARCHIVOS = 60000
MAX_LISTA = 4

TIPOS = {
    "foto": {"jpg", "jpeg", "png", "webp", "gif", "heic", "heif", "avif", "bmp", "tif", "tiff"},
    "pdf": {"pdf"},
    "documento": {"pdf", "doc", "docx", "odt", "rtf", "txt", "md"},
    "planilla": {"xls", "xlsx", "ods", "csv"},
    "presentacion": {"ppt", "pptx", "odp", "key"},
    "video": {"mp4", "mkv", "webm", "mov", "avi"},
    "audio": {"mp3", "ogg", "wav", "m4a", "flac", "opus"},
    "comprimido": {"zip", "rar", "7z", "tar", "gz", "tgz"},
}
TODOS = set().union(*TIPOS.values())
CON_TEXTO = {"pdf", "docx", "odt", "ods", "odp", "xlsx", "pptx", "txt", "md", "csv", "rtf"}
_PALABRA_TIPO = {
    "archivo": None, "archivos": None, "file": None, "files": None,
    "foto": "foto", "fotos": "foto", "imagen": "foto", "imagenes": "foto", "captura": "foto", "capturas": "foto",
    "photo": "foto", "photos": "foto", "picture": "foto", "pictures": "foto", "image": "foto", "images": "foto", "screenshot": "foto",
    "pdf": "pdf", "pdfs": "pdf",
    "documento": "documento", "documentos": "documento", "doc": "documento", "docs": "documento", "word": "documento",
    "document": "documento", "documents": "documento",
    "planilla": "planilla", "planillas": "planilla", "excel": "planilla", "hoja de calculo": "planilla", "spreadsheet": "planilla",
    "presentacion": "presentacion", "presentaciones": "presentacion", "powerpoint": "presentacion", "diapositivas": "presentacion",
    "video": "video", "videos": "video", "audio": "audio", "audios": "audio", "grabacion": "audio",
    "zip": "comprimido", "comprimido": "comprimido",
}
_SALTAR = {"node_modules", "__pycache__", "venv", "site-packages", "dist", "build", "target", "vendor", "cache",
           "secret", "secrets", "secreto", "secretos", "privado", "privada", "private", "claves", "passwords",
           "contrasenas", "contraseñas"}
_VACIAS = set("""el la los las lo un una unos unas de del al a que con en por para sobre y o e mi mis tu tus su sus ese esa esos
esas este esta estos estas esto eso aquel donde se le me te habla hablaba dice decia diga tiene tenia trata llama llamado
llamada nombre aparece sale salga hay the of a an my about with named called in on that this which is""".split())
_MESES = {m: i for i, m in enumerate("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split(), 1)}
_MESES["setiembre"] = 9
_ORDINAL = {"primera": 1, "primero": 1, "primer": 1, "uno": 1, "una": 1, "1": 1, "first": 1,
            "segunda": 2, "segundo": 2, "dos": 2, "2": 2, "second": 2,
            "tercera": 3, "tercero": 3, "tercer": 3, "tres": 3, "3": 3, "third": 3,
            "cuarta": 4, "cuarto": 4, "cuatro": 4, "4": 4, "fourth": 4}


def norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"\s+", " ", re.sub(r"[^\w]+", " ", s)).strip()


# ------------------------------------------------------------------ entender el pedido

_VERBO = (r"(?:busca(?:r|me|rme)?|encontra(?:r|me|rme)?|encuentra(?:me)?|abri(?:r|me|rme)?|abre(?:me)?|mostra(?:r|me|rme)?|"
          r"muestra(?:me)?|trae(?:me)?|traer|pasame|quiero ver|find|open|show(?: me)?|search(?: for)?|look for|"
          r"(?P<donde>(?:(?:a ?)?donde|en que carpeta) (?:esta|estan|quedo|quedaron|deje|guarde|puse|tengo|baje)|where(?: is| are|s)?))")
_TIPO_RE = "|".join(sorted((re.escape(k) for k in _PALABRA_TIPO), key=len, reverse=True))
_RE_PEDIDO = re.compile(
    r"^(?:(?:por favor|porfa|please)\s+)?" + _VERBO +
    r"\s+(?:(?:a|el|la|las|los|un|una|mi|mis|the|my|me|that|this|tus|esos|esas|ese|esa)\s+)*(?:(?:ultim[oa]s?|mas (?:nuev|recient)[oa]s?|latest|newest|last)\s+)?(?P<t>" + _TIPO_RE + r")\b(?P<resto>.*)$")
_RE_EN_MIS = re.compile(
    r"^(?:busca(?:r|me)?|encontra(?:r|me)?|search)\s+(?:en|in)\s+(?:mis|los|las|my)\s+(?P<t>archivos|documentos|fotos|files|documents|photos)"
    r"\s+(?:(?:a|el|la|las|los|un|una)\s+)*(?P<resto>.+)$")
_RE_CONECTOR = re.compile(r"^(?:de|del|de la|de los|de las|que|donde|con|sobre|llamad[oa]|que se llama|que dice|que habla de|"
                          r"en (?:el|la) que|of|about|named|called|with|for)\s+")
_RE_RELLENO = re.compile(r"\s+(?:en (?:mi|la) (?:compu|computadora|pc|maquina)|en mis archivos|por favor|please|on my computer)$")
_RE_ULTIMO = re.compile(r"\b(?:ultim[oa]s?|mas (?:nuev|recient)[oa]s?|recientes?|latest|newest|last)\b")
_RE_EN_CARPETA = re.compile(r"\s+(?:en|in)\s+(?:(?:la|el|mi|mis|the|my)\s+)*(?:(?:carpeta|folder)\s+(?:de\s+)?)?"
                            r"(?P<c>descargas|documentos|imagenes|escritorio|videos|musica|downloads|documents|pictures|desktop|"
                            r"(?<=carpeta )\w[\w ]*|(?<=carpeta de )\w[\w ]*)$")
_RE_ELEGIR = re.compile(
    r"^(?:(?:abri(?:me)?|abre(?:me)?|mostra(?:me)?|dame|quiero|open|show me)\s+)?(?:(?:el|la|the)\s+)?(?:(?:numero|opcion|number)\s+)?"
    r"(?P<n>" + "|".join(_ORDINAL) + r")(?:\s+(?:foto|archivo|opcion|documento|pdf|one|file))?$")
_RE_CARPETA_DE = re.compile(r"^(?:abri(?:me)?|abre(?:me)?|mostra(?:me)?|open|show me)\s+(?:la\s+|the\s+)?(?:carpeta|folder)"
                            r"(?:\s+(?:de (?:esa|ese|eso)|donde esta|donde estan|where it is))?$|^(?:mostrame )?donde esta$")
_RE_NINGUNA = re.compile(r"^(?:ninguna|ninguno|ningun|ninguna de esas|ninguno de esos|none|cerra(?: eso)?|deja(?:lo)?)$")


def fechas(resto, ahora=None):
    """(resto sin la fecha, desde, hasta) con desde/hasta en segundos o None."""
    ahora = ahora or datetime.now()
    hoy = ahora.replace(hour=0, minute=0, second=0, microsecond=0)
    reglas = [
        (r"(?:de |del )?(?:hoy|today)", lambda m: (hoy, hoy + timedelta(days=1))),
        (r"(?:de )?(?:ayer|yesterday)", lambda m: (hoy - timedelta(days=1), hoy)),
        (r"(?:de )?(?:esta semana|this week)", lambda m: (hoy - timedelta(days=hoy.weekday()), None)),
        (r"(?:de )?(?:la semana pasada|last week)", lambda m: (hoy - timedelta(days=hoy.weekday() + 7), hoy - timedelta(days=hoy.weekday()))),
        (r"(?:de |del )?(?:este mes|this month)", lambda m: (hoy.replace(day=1), None)),
        (r"(?:de |del )?(?:mes pasado|last month)", lambda m: ((hoy.replace(day=1) - timedelta(days=1)).replace(day=1), hoy.replace(day=1))),
        (r"(?:de |del )?(?:este ano|this year)", lambda m: (hoy.replace(month=1, day=1), None)),
        (r"(?:de |del )?(?:ano pasado|last year)", lambda m: (hoy.replace(year=hoy.year - 1, month=1, day=1), hoy.replace(month=1, day=1))),
        (r"(?:de |en )(?P<mes>" + "|".join(_MESES) + r")(?: (?:de |del )?(?P<a>20\d\d))?", None),
        (r"(?:de |del |en )(?:ano )?(?P<a>20\d\d)", lambda m: (datetime(int(m["a"]), 1, 1), datetime(int(m["a"]) + 1, 1, 1))),
    ]
    for patron, f in reglas:
        m = re.search(r"(?:^|\s)" + patron + r"$", resto)
        if not m:
            continue
        if f is None:
            mes = _MESES[m["mes"]]
            anio = int(m["a"]) if m["a"] else (ahora.year if mes <= ahora.month else ahora.year - 1)
            d, h = datetime(anio, mes, 1), datetime(anio + (mes == 12), mes % 12 + 1, 1)
        else:
            d, h = f(m)
        return resto[:m.start()].strip(), d.timestamp(), h.timestamp() if h else None
    return resto, None, None


def entender(texto):
    """dict(modo, tipo, q, desde, hasta, ultimo, carpeta) si pide buscar un archivo, o None. texto: normalizado (norm)."""
    t = norm(texto)
    if re.search(r"\b(?:en|on|de|from) (?:el )?(?:youtube|netflix|twitch|tiktok|instagram|spotify)\b", t):
        return None   # "abrí un video de X en YouTube" no es un archivo de la compu
    m = _RE_PEDIDO.match(t) or _RE_EN_MIS.match(t)
    if not m:
        return None
    tipo = _PALABRA_TIPO.get(m["t"])
    resto = _RE_RELLENO.sub("", " " + m["resto"]).strip()
    carpeta = None
    c = _RE_EN_CARPETA.search(" " + resto)
    if c:
        carpeta, resto = c["c"].strip(), (" " + resto)[:c.start()].strip()
    resto, desde, hasta = fechas(resto)
    ultimo = bool(_RE_ULTIMO.search(resto) or _RE_ULTIMO.search(t[:m.start("t")] if m.re is _RE_PEDIDO else ""))
    resto = _RE_ULTIMO.sub(" ", resto)
    while _RE_CONECTOR.match(resto.strip()):
        resto = _RE_CONECTOR.sub("", resto.strip(), count=1)
    palabras = [p for p in resto.split() if p not in _VACIAS]
    if not palabras and desde is None and not ultimo:
        return None   # "abrí mis fotos": es la carpeta; "buscame un pdf": no hay qué buscar
    if re.search(r"\b(?:en (?:la )?(?:web|internet|google)|online)\b", t):
        return None
    return {"modo": "donde" if m.re is _RE_PEDIDO and m["donde"] else "abrir", "tipo": tipo, "q": " ".join(palabras),
            "desde": desde, "hasta": hasta, "ultimo": ultimo, "carpeta": carpeta, "en": bool(re.match(r"(?:find|open|show|search|look|where|please)\b", t))}


def eleccion(texto, ahora=None):
    """("elegir", n) / ("carpeta", 1) / ("ninguna", 0) si contesta a la última lista (menos de VIGENCIA s), o None."""
    t = norm(texto)
    m, c, ning = _RE_ELEGIR.match(t), _RE_CARPETA_DE.match(t), _RE_NINGUNA.match(t)
    if not (m or c or ning):
        return None
    e = leer_estado()
    if not e or (ahora or time.time()) - e.get("t", 0) > VIGENCIA:
        return None
    if ning:
        return ("ninguna", 0)
    if c:
        return ("carpeta", e.get("elegido") or 1)
    n = _ORDINAL[m["n"]]
    return ("elegir", n) if n <= len(e.get("rutas") or []) else None


def leer_estado():
    try:
        with open(ESTADO, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def guardar_estado(rutas, modo, elegido=None):
    os.makedirs(os.path.dirname(ESTADO), exist_ok=True)
    tmp = ESTADO + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"t": time.time(), "rutas": rutas, "modo": modo, "elegido": elegido}, f)
    os.replace(tmp, ESTADO)


# ------------------------------------------------------------------ índice

def _xdg(cual):
    try:
        with open(os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(CASA, ".config"), "user-dirs.dirs"), encoding="utf-8") as f:
            for linea in f:
                if linea.startswith(f"XDG_{cual}_DIR="):
                    return linea.split("=", 1)[1].strip().strip('"').replace("$HOME", CASA)
    except OSError:
        pass
    return os.path.join(CASA, {"DOWNLOAD": "Downloads"}.get(cual, cual.capitalize()))


def carpetas():
    """Las carpetas que se indexan, sin repetir ni anidar."""
    if os.environ.get("VOZ_ARCHIVOS_DIRS"):
        lista = [c for c in os.environ["VOZ_ARCHIVOS_DIRS"].split(":") if c]
    else:
        lista = [_xdg(c) for c in ("DOCUMENTS", "DOWNLOAD", "DESKTOP", "PICTURES", "VIDEOS", "MUSIC")]
        try:
            with open(CONFIG, encoding="utf-8") as f:
                for linea in f:
                    linea = linea.strip()
                    if not linea or linea.startswith("#"):
                        continue
                    if linea.startswith("-"):
                        sacar = os.path.realpath(os.path.expanduser(linea[1:].strip()))
                        lista = [c for c in lista if os.path.realpath(c) != sacar]
                    else:
                        lista.append(os.path.expanduser(linea))
        except OSError:
            pass
    reales = []
    for c in lista:
        r = os.path.realpath(c)
        if os.path.isdir(r) and r != CASA and r not in reales:
            reales.append(r)
    return [r for r in reales if not any(r != o and r.startswith(o + os.sep) for o in reales)]


def _recorrer(raiz):
    pila = [(raiz, 0)]
    while pila:
        d, prof = pila.pop()
        try:
            entradas = list(os.scandir(d))
        except OSError:
            continue
        if d != raiz and any(e.name == ".git" for e in entradas):
            continue   # un repo: es código, no un documento tuyo
        for e in entradas:
            if e.name.startswith("."):
                continue
            try:
                if e.is_dir(follow_symlinks=False):
                    if prof < MAX_PROFUNDIDAD and norm(e.name) not in _SALTAR and e.name.lower() not in _SALTAR:
                        pila.append((e.path, prof + 1))
                elif e.is_file(follow_symlinks=False):
                    ext = os.path.splitext(e.name)[1].lower().lstrip(".")
                    if ext in TODOS:
                        st = e.stat(follow_symlinks=False)
                        yield e.path, ext, st.st_mtime, st.st_size
            except OSError:
                continue


def _xml_a_texto(datos):
    s = re.sub(rb"<[^>]+>", b" ", datos).decode("utf-8", "ignore")
    return re.sub(r"&(?:amp|lt|gt|quot|apos);", " ", s)


def texto_de(ruta, ext):
    """Texto de un documento (hasta MAX_TEXTO). "" si no hay o falla."""
    try:
        if os.path.getsize(ruta) > MAX_MB_TEXTO * 1024 * 1024:
            return ""
        if ext == "pdf":
            r = subprocess.run(["pdftotext", "-l", "5", "-q", "-enc", "UTF-8", ruta, "-"], capture_output=True, timeout=15)
            s = r.stdout.decode("utf-8", "ignore")
        elif ext in ("txt", "md", "csv", "rtf"):
            with open(ruta, "rb") as f:
                s = f.read(MAX_TEXTO * 2).decode("utf-8", "ignore")
            if ext == "rtf":
                s = re.sub(r"\\[a-z]+-?\d* ?|[{}]", " ", s)
        else:
            with zipfile.ZipFile(ruta) as z:
                nombres = z.namelist()
                if ext == "docx":
                    partes = ["word/document.xml"]
                elif ext in ("odt", "ods", "odp"):
                    partes = ["content.xml"]
                elif ext == "pptx":
                    partes = sorted(n for n in nombres if re.match(r"ppt/slides/slide\d+\.xml$", n))
                else:   # xlsx
                    partes = [n for n in ("xl/sharedStrings.xml",) if n in nombres]
                s, total = [], 0
                for p in partes:
                    if p in nombres and total < MAX_TEXTO:
                        with z.open(p) as f:
                            t = _xml_a_texto(f.read(4 * 1024 * 1024))
                        s.append(t)
                        total += len(t)
                s = " ".join(s)
    except (OSError, subprocess.SubprocessError, zipfile.BadZipFile, KeyError, RuntimeError, ValueError):
        return ""
    return re.sub(r"\s+", " ", s).strip()[:MAX_TEXTO]


def _nombre_para_buscar(ruta):
    base = os.path.splitext(os.path.basename(ruta))[0]
    base = re.sub(r"([a-z])([A-Z])", r"\1 \2", base)   # camelCase
    return re.sub(r"[_\-.+]+", " ", base)


def conectar():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    con = sqlite3.connect(DB, timeout=10)
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript("""
        CREATE TABLE IF NOT EXISTS archivos (id INTEGER PRIMARY KEY, ruta TEXT UNIQUE, ext TEXT, mtime REAL, tam INTEGER, con_texto INTEGER DEFAULT 0);
        CREATE VIRTUAL TABLE IF NOT EXISTS busq USING fts5(nombre, carpeta, texto, tokenize='unicode61 remove_diacritics 2');
        CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT);
    """)
    return con


def ultima_actualizacion():
    if not os.path.exists(DB):
        return 0.0
    try:
        con = sqlite3.connect(DB, timeout=2)
        fila = con.execute("SELECT v FROM meta WHERE k='actualizado'").fetchone()
        con.close()
        return float(fila[0]) if fila else 0.0
    except (sqlite3.Error, ValueError):
        return 0.0


def actualizar(con_texto=True, aviso=None):
    """Pone el índice al día. Primero los nombres (rápido), después el texto de lo que falta. Devuelve (nuevos, borrados).
    Un solo proceso a la vez: si otro ya está actualizando, sale sin hacer nada (None)."""
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    lock = open(DB + ".lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        lock.close()
        return None
    try:
        con = conectar()
        viejos = {r: (i, m, t) for i, r, m, t in con.execute("SELECT id, ruta, mtime, tam FROM archivos")}
        vistos, nuevos, n = set(), 0, 0
        for raiz in carpetas():
            for ruta, ext, mtime, tam in _recorrer(raiz):
                n += 1
                if n > MAX_ARCHIVOS:
                    break
                vistos.add(ruta)
                v = viejos.get(ruta)
                if v and v[1] == mtime and v[2] == tam:
                    continue
                if v:
                    con.execute("DELETE FROM busq WHERE rowid=?", (v[0],))
                    con.execute("DELETE FROM archivos WHERE id=?", (v[0],))
                cur = con.execute("INSERT INTO archivos (ruta, ext, mtime, tam) VALUES (?,?,?,?)", (ruta, ext, mtime, tam))
                carpeta = os.path.relpath(os.path.dirname(ruta), CASA) if ruta.startswith(CASA + os.sep) else os.path.dirname(ruta)
                con.execute("INSERT INTO busq (rowid, nombre, carpeta, texto) VALUES (?,?,?,?)",
                            (cur.lastrowid, _nombre_para_buscar(ruta), re.sub(r"[/_\-.]+", " ", carpeta), ""))
                nuevos += 1
        borrados = [i for r, (i, _, _) in viejos.items() if r not in vistos]
        for i in borrados:
            con.execute("DELETE FROM busq WHERE rowid=?", (i,))
            con.execute("DELETE FROM archivos WHERE id=?", (i,))
        con.execute("INSERT OR REPLACE INTO meta VALUES ('actualizado', ?)", (str(time.time()),))
        con.commit()
        if con_texto:
            faltan = con.execute("SELECT id, ruta, ext FROM archivos WHERE con_texto=0 AND ext IN (%s)"
                                 % ",".join("?" * len(CON_TEXTO)), sorted(CON_TEXTO)).fetchall()
            for k, (i, ruta, ext) in enumerate(faltan, 1):
                t = texto_de(ruta, ext)
                fila = con.execute("SELECT nombre, carpeta FROM busq WHERE rowid=?", (i,)).fetchone()
                if fila:
                    con.execute("DELETE FROM busq WHERE rowid=?", (i,))
                    con.execute("INSERT INTO busq (rowid, nombre, carpeta, texto) VALUES (?,?,?,?)", (i, fila[0], fila[1], t))
                con.execute("UPDATE archivos SET con_texto=1 WHERE id=?", (i,))
                if k % 50 == 0:
                    con.commit()
                    if aviso:
                        aviso(k, len(faltan))
            con.commit()
        con.close()
        return nuevos, len(borrados)
    finally:
        fcntl.flock(lock, fcntl.LOCK_UN)
        lock.close()


def estado():
    if not os.path.exists(DB):
        return {"archivos": 0, "con_texto": 0, "actualizado": 0.0, "carpetas": carpetas()}
    con = sqlite3.connect(DB, timeout=5)
    total, texto = con.execute("SELECT count(*), sum(con_texto) FROM archivos").fetchone()
    por_tipo = dict(con.execute("SELECT ext, count(*) FROM archivos GROUP BY ext ORDER BY 2 DESC LIMIT 12").fetchall())
    con.close()
    return {"archivos": total, "con_texto": texto or 0, "actualizado": ultima_actualizacion(), "carpetas": carpetas(), "por_tipo": por_tipo}


# ------------------------------------------------------------------ buscar

def _filtros(p):
    donde, args = [], []
    exts = TIPOS.get(p.get("tipo")) if p.get("tipo") else None
    if exts:
        donde.append("a.ext IN (%s)" % ",".join("?" * len(exts)))
        args += sorted(exts)
    if p.get("desde") is not None:
        donde.append("a.mtime >= ?")
        args.append(p["desde"])
    if p.get("hasta") is not None:
        donde.append("a.mtime < ?")
        args.append(p["hasta"])
    if p.get("carpeta_ruta"):
        donde.append("(a.ruta LIKE ? ESCAPE '\\')")
        args.append(p["carpeta_ruta"].replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "/%")
    return donde, args


def _fts(palabras, unir):
    return f" {unir} ".join('"%s"*' % w if len(w) >= 3 else '"%s"' % w for w in palabras)


def _en_nombre(palabras, ruta):
    nombre = norm(_nombre_para_buscar(ruta)).split()
    return all(any(n.startswith(w) for n in nombre) for w in palabras)


def buscar(p, n=8):
    """[(ruta, mtime, en_nombre, seguro)] de mejor a peor; seguro=False si solo coincide alguna palabra. p: lo de entender() (q, tipo, desde, hasta, ultimo, carpeta_ruta)."""
    if not os.path.exists(DB):
        return []
    con = sqlite3.connect(DB, timeout=5)
    palabras = [w for w in norm(p.get("q", "")).split() if w not in _VACIAS]
    donde, args = _filtros(p)
    filtro = (" AND " + " AND ".join(donde)) if donde else ""
    filas, seguro = [], True
    try:
        if not palabras:
            filas = con.execute(f"SELECT a.ruta, a.mtime FROM archivos a WHERE 1{filtro} ORDER BY a.mtime DESC LIMIT ?",
                                args + [n]).fetchall()
        else:
            orden = "a.mtime DESC" if p.get("ultimo") else "bm25(busq, 10.0, 2.0, 1.0), a.mtime DESC"
            for unir in ("AND", "OR"):
                seguro = unir == "AND"
                filas = con.execute(
                    f"SELECT a.ruta, a.mtime FROM busq JOIN archivos a ON a.id = busq.rowid "
                    f"WHERE busq MATCH ?{filtro} ORDER BY {orden} LIMIT ?", [_fts(palabras, unir)] + args + [n]).fetchall()
                if filas or len(palabras) == 1:
                    break
            if not filas:   # la transcripción cambió una letra: parecido en el nombre
                todos = con.execute(f"SELECT a.ruta, a.mtime FROM archivos a WHERE 1{filtro}", args).fetchall()
                puntos = []
                for ruta, mtime in todos:
                    nombre = norm(_nombre_para_buscar(ruta)).split()
                    if not nombre:
                        continue
                    s = sum(max(difflib.SequenceMatcher(None, w, x).ratio() for x in nombre) for w in palabras) / len(palabras)
                    if s >= 0.8:
                        puntos.append((s, mtime, ruta))
                filas = [(r, m) for _, m, r in sorted(puntos, reverse=True)[:n]]
    except sqlite3.Error:
        filas = []
    finally:
        con.close()
    return [(r, m, bool(palabras) and _en_nombre(palabras, r), seguro) for r, m in filas if os.path.exists(r)]


def decidir(resultados, ultimo=False):
    """La ruta a abrir sin preguntar, o None si hay que mostrar la lista."""
    if not resultados or not resultados[0][3]:
        return None   # coincide solo una parte de lo que dijiste: mejor mostrar
    if len(resultados) == 1 or ultimo:
        return resultados[0][0]
    en_nombre = [r for r in resultados if r[2]]
    return en_nombre[0][0] if len(en_nombre) == 1 else None


# ------------------------------------------------------------------ cómo se dice

_LINDO = {"Documents": "Documentos", "Downloads": "Descargas", "Pictures": "Imágenes", "Desktop": "Escritorio",
          "Videos": "Videos", "Music": "Música"}


def donde_dicho(ruta, en=False):
    rel = os.path.relpath(os.path.dirname(ruta), CASA) if ruta.startswith(CASA + os.sep) else os.path.dirname(ruta)
    partes = [] if rel == "." else rel.split(os.sep)
    if partes and not en:
        partes[0] = _LINDO.get(partes[0], partes[0])
    if not partes:
        return "your home folder" if en else "tu carpeta personal"
    return ("in " if en else "en ") + " / ".join(partes[-2:] if len(partes) > 2 else partes)


def fecha_dicha(mtime, ahora=None):
    d = datetime.fromtimestamp(mtime)
    hoy = (ahora or datetime.now()).date()
    if d.date() == hoy:
        return "hoy"
    if d.date() == hoy - timedelta(days=1):
        return "ayer"
    mes = "ene feb mar abr may jun jul ago sep oct nov dic".split()[d.month - 1]
    return f"{d.day} {mes}" + ("" if d.year == hoy.year else f" {d.year}")
