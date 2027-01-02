"""Nota rápida: graba solo el micrófono, transcribe en la compu y la guarda en Grabaciones.

Sin audio afuera: la transcripción es local (transcribir.py). Lo que sale a la IA es solo
texto, y solo si hay clave configurada (ordenar_con_ia). El WAV se borra al terminar.
"""
import datetime
import json
import re
import time
from pathlib import Path

from flow_lexa import textos as tx

MAX_SEG = 180          # una nota rápida no pasa de 3 minutos
PASO_S = 0.25

_MULETILLAS = re.compile(
    r"(?<![\wáéíóúñ])(e+h+m*|u+m+|m+h+m*|a+h+|ee+)(?![\wáéíóúñ])[,.]?\s*",
    re.IGNORECASE,
)


def limpiar_dictado(texto):
    """Texto de voz listo para leer: sin muletillas («eh», «um»), espacios prolijos,
    mayúscula al inicio y punto final. Las palabras del diccionario se aplican antes."""
    s = str(texto or "")
    if not s.strip():
        return ""
    s = _MULETILLAS.sub("", s)
    s = re.sub(r"\s+([,.;:!?])", r"\1", s)
    s = re.sub(r"([,.;:!?])(?=\S)", r"\1 ", s)
    s = " ".join(s.split())
    if not s:
        return ""
    s = s[0].upper() + s[1:]
    if s[-1] not in ".!?…":
        s += "."
    return s


def titulo_de(texto, largo=48):
    """Título corto sacado del texto: primeras palabras, sin punto final."""
    s = " ".join(str(texto or "").split()).rstrip(".!?…")
    if not s:
        return tx.NOTA_RAPIDA_TIT
    if len(s) <= largo:
        return s
    corte = s[:largo].rsplit(" ", 1)[0]
    return (corte or s[:largo]).rstrip(",;:") + "…"


def tipo_ia_valido(v):
    v = str(v or "").strip().lower()
    return v if v in ("idea", "pendiente", "mail") else "idea"


def interpretar_respuesta(bruto):
    """JSON {tipo, titulo, texto} de la IA. None si no se entiende."""
    s = str(bruto or "").strip()
    if s.startswith("```"):
        s = s.strip("`")
        if s.lower().startswith("json"):
            s = s[4:]
    try:
        d = json.loads(s.strip())
    except (ValueError, TypeError):
        return None
    if not isinstance(d, dict):
        return None
    texto = str(d.get("texto") or "").strip()
    if not texto:
        return None
    return {
        "tipo": tipo_ia_valido(d.get("tipo")),
        "titulo": " ".join(str(d.get("titulo") or "").split())[:80],
        "texto": texto,
    }


_SISTEMA_IA = (
    "Ordenás una nota de voz corta en español argentino. Devolvé SOLO un JSON con: "
    "tipo (\"idea\", \"pendiente\" si es algo que hay que hacer, o \"mail\" si es para "
    "mandar por correo), titulo (máximo 6 palabras), texto (la nota ordenada, sin "
    "inventar datos ni agregar cosas que no se dijeron)."
)


def ordenar_con_ia(texto):
    """Ordena la nota con la IA SOLO si hay clave configurada. Devuelve dict o None.
    Nunca manda audio: solo el texto ya transcripto."""
    from flow_lexa import resumen
    if not str(texto or "").strip():
        return None
    try:
        if not resumen._fake() and not resumen._leer_key():
            return None
        bruto, _err = resumen.generar_texto(_SISTEMA_IA, texto, json_mode=True, max_tokens=400)
    except Exception:
        return None
    return interpretar_respuesta(bruto)


def grabar_mic(path, parar, max_seg=MAX_SEG, arrancar=None, quitar=None):
    """Graba solo el micrófono en `path` hasta que parar() sea True o pase max_seg.
    Devuelve los segundos grabados. arrancar/quitar: para pruebas (sin pw-record)."""
    from flow_lexa import grabador
    path = Path(path)
    proc = (arrancar or (lambda p: grabador._arrancar_pw(p)))(path)
    t0 = time.monotonic()
    try:
        while not parar():
            if time.monotonic() - t0 >= max_seg:
                break
            time.sleep(PASO_S)
    finally:
        (quitar or grabador._parar_proc)(proc)
    return round(time.monotonic() - t0, 1)


def transcribir_wav(path, modelo=None):
    """Texto de una nota grabada (motor local, sin voces). Devuelve '' si no hay nada."""
    from flow_lexa import transcribir
    segs, _voces = transcribir._pista(path, transcribir.YO, modelo=modelo, con_voces=False)
    return " ".join(str(s.get("texto") or "").strip() for s in segs).strip()


def preparar_texto(bruto, pares=None):
    """Diccionario personal + limpieza, en ese orden."""
    from flow_lexa import diccionario
    if pares is None:
        pares = diccionario.pares_activos()
    return limpiar_dictado(diccionario.aplicar(bruto, pares))


def guardar(texto, duracion=0, orden=None, path=None):
    """Guarda la nota en Grabaciones (plantilla «nota»). orden: salida de ordenar_con_ia."""
    from flow_lexa import llamadas
    texto = str(texto or "").strip()
    if not texto:
        raise ValueError("nota vacía")
    titulo = (orden or {}).get("titulo") or titulo_de(texto)
    cuerpo = (orden or {}).get("texto") or texto
    tareas = []
    if orden and orden.get("tipo") == "pendiente":
        tareas = [{"texto": cuerpo, "responsable": "Yo"}]
    fecha = datetime.datetime.now().isoformat(timespec="seconds")
    return llamadas.guardar(
        titulo=titulo,
        fecha=fecha,
        duracion=int(round(duracion or 0)),
        resumen=cuerpo,
        tareas=tareas,
        transcripcion=[],
        plantilla=llamadas.NOTA_PLANTILLA,
        estado="",
        path=path,
    )


def tipo_etiqueta(orden):
    """Etiqueta corta para la lista: idea, pendiente o mail."""
    t = (orden or {}).get("tipo") or ""
    return {"pendiente": tx.NOTA_TIPO_PENDIENTE, "mail": tx.NOTA_TIPO_MAIL}.get(t, tx.NOTA_TIPO_IDEA)


def ruta_nueva():
    """Dónde se graba la nota (carpeta de caché del usuario; el WAV se borra al terminar)."""
    import os
    carpeta = Path(os.path.expanduser("~/.cache/flow-lexa/notas"))
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta / f"nota-{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}.wav"


def borrar_wav(path):
    try:
        Path(path).unlink()
    except OSError:
        pass
