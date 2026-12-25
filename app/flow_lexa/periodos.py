"""Hoy, esta semana (desde el lunes) y este mes. Cada uno se compara con el mismo tramo del anterior."""
import calendar
import datetime

from flow_lexa import paths

PERIODOS = ("hoy", "semana", "mes")


def ahora():
    """La hora actual, en el día que diga paths.hoy() (las pruebas lo cambian)."""
    return datetime.datetime.combine(paths.hoy(), datetime.datetime.now().time())


def cuando(fecha):
    """Fecha de un registro como hora local sin zona, o None si no se entiende."""
    try:
        d = datetime.datetime.fromisoformat(str(fecha).strip())
    except ValueError:
        return None
    return d.astimezone().replace(tzinfo=None) if d.tzinfo else d


def desde(periodo, momento):
    dia = datetime.datetime.combine(momento.date(), datetime.time())
    if periodo == "semana":
        return dia - datetime.timedelta(days=dia.weekday())
    if periodo == "mes":
        return dia.replace(day=1)
    return dia


def anterior(periodo, momento):
    """(desde, hasta) del período pasado, cortado a la misma altura: un martes se compara hasta el martes pasado."""
    if periodo == "mes":
        fin_mes = desde("mes", momento) - datetime.timedelta(days=1)
        ini = fin_mes.replace(day=1)
        ultimo = calendar.monthrange(ini.year, ini.month)[1]
        if momento.day > ultimo:
            return ini, desde("mes", momento)
        return ini, momento.replace(year=ini.year, month=ini.month, day=momento.day)
    paso = datetime.timedelta(days=7 if periodo == "semana" else 1)
    return desde(periodo, momento) - paso, momento - paso


def separar(filas, periodo, momento=None):
    """(las del período, las del mismo tramo del anterior). Cada fila sale con su hora en «cuando»."""
    momento = momento or ahora()
    ini, (a_ini, a_fin) = desde(periodo, momento), anterior(periodo, momento)
    ahora_, antes = [], []
    for f in filas:
        c = cuando(f.get("fecha"))
        if c is None:
            continue
        if ini <= c <= momento:
            ahora_.append({**f, "cuando": c})
        elif a_ini <= c <= a_fin:
            antes.append({**f, "cuando": c})
    return ahora_, antes


def serie(filas, periodo, momento=None, valor=lambda f: 1):
    """Cómo se repartió: por hora si es hoy, por día si es semana o mes. Llega hasta este momento."""
    momento = momento or ahora()
    ini = desde(periodo, momento)
    n = momento.hour + 1 if periodo == "hoy" else (momento.date() - ini.date()).days + 1
    out = [0] * n
    for f in filas:
        i = f["cuando"].hour if periodo == "hoy" else (f["cuando"].date() - ini.date()).days
        if 0 <= i < n:
            out[i] += valor(f)
    return out
