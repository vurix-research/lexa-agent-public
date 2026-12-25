"""Acciones de una tarea sacada de una grabación: recordarme o agendarla (todo local).

Usa los mismos módulos que el resto de Lexa: recordatorios.crear y tareas.crear.
Nada sale a internet desde acá.
"""
import datetime

HORA_AVISO = 9  # «mañana a las 9»


def manana_9(ahora=None):
    """Mañana a las 9:00, hora local, como texto ISO (AAAA-MM-DDTHH:MM:SS)."""
    base = ahora or datetime.datetime.now()
    dia = (base + datetime.timedelta(days=1)).date()
    return datetime.datetime(dia.year, dia.month, dia.day, HORA_AVISO, 0, 0).isoformat(timespec="seconds")


def texto_tarea(texto, responsable=""):
    """Texto para el recordatorio o la tarea: la tarea tal cual, con el responsable si no es «Yo»."""
    t = " ".join(str(texto or "").split())
    resp = " ".join(str(responsable or "").split())
    if resp and resp.lower() not in ("yo", "me") and resp.lower() not in t.lower():
        t = f"{t} ({resp})"
    return t[:200]


def recordarme(texto, responsable="", cuando=None, path=None):
    """Crea un recordatorio para la tarea. Devuelve el id del recordatorio."""
    from flow_lexa import recordatorios
    t = texto_tarea(texto, responsable)
    if not t:
        raise ValueError("tarea vacía")
    return recordatorios.crear(t, cuando or manana_9(), origen="grabacion", path=path)


def agendar(texto, responsable="", cuando=None, path=None):
    """Agrega la tarea a Tareas con vencimiento mañana a las 9. Devuelve el id."""
    from flow_lexa import tareas
    t = texto_tarea(texto, responsable)
    if not t:
        raise ValueError("tarea vacía")
    return tareas.crear(t, vencimiento=cuando or manana_9(), path=path)


def en_una_hora(ahora=None):
    """Dentro de una hora, al minuto, como texto ISO."""
    base = ahora or datetime.datetime.now()
    return (base.replace(second=0, microsecond=0) + datetime.timedelta(hours=1)).isoformat(timespec="seconds")


def desde_eleccion(anio, mes, dia, hora, minuto, ahora=None):
    """Fecha y hora que eligió la persona, como ISO. ValueError si ya pasó o no existe."""
    base = ahora or datetime.datetime.now()
    cuando = datetime.datetime(int(anio), int(mes), int(dia), int(hora), int(minuto), 0)  # ValueError si no existe
    if cuando <= base:
        raise ValueError("esa hora ya pasó")
    return cuando.isoformat(timespec="seconds")


def cuando_texto(iso, ahora=None, hoy="hoy a las {h}", manana="mañana a las {h}",
                 fecha="el {d}/{m} a las {h}"):
    """Cómo se dice una fecha ISO: «hoy», «mañana» o la fecha, y la hora. Las frases vienen del idioma."""
    base = ahora or datetime.datetime.now()
    d = datetime.datetime.fromisoformat(iso)
    h = d.strftime("%H:%M")
    if d.date() == base.date():
        return hoy.format(h=h)
    if d.date() == (base + datetime.timedelta(days=1)).date():
        return manana.format(h=h)
    return fecha.format(d=f"{d.day:02d}", m=f"{d.month:02d}", h=h)
