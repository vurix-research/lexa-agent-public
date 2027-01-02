"""Números del dictado. Todo sale de estadisticas.jsonl: una línea por dictado, sin el texto.

El tiempo ahorrado usa cuánto duró de verdad cada audio («segundos»); lo que no se midió se calcula al ritmo real de esa
persona, sacado de sus dictados medidos (ritmo). Lo único que no
sale de la persona es ESCRIBIR_PPM, la velocidad promedio al teclado, y la tarjeta lo dice."""
import collections
import datetime
import json
from pathlib import Path

from flow_lexa import historial as hist, periodos
from flow_lexa.paths import estadisticas_path, hoy as fecha_hoy

ESCRIBIR_PPM = 40


def _de_historial(path_hist=None):
    out = []
    for e in reversed(hist.leer(path_hist, n=hist.MAX_HISTORIAL)):
        out.append({
            "dia": str(e.get("fecha", ""))[:10],
            "app": e.get("app", ""),
            "palabras": len(str(e.get("texto", "")).split()),
            "fuente": "historial",
        })
    return out


def leer_dictados(path=None, path_hist=None):
    """Una entrada por dictado. Si no hay estadisticas.jsonl, usa el historial."""
    ruta = Path(path or estadisticas_path())
    if not ruta.exists():
        return _de_historial(path_hist)
    out = []
    try:
        with open(ruta, encoding="utf-8") as f:
            for linea in f:
                try:
                    e = json.loads(linea)
                except (ValueError, TypeError):
                    continue
                if not isinstance(e, dict) or e.get("prueba"):     # lo que dejó una prueba automática no es de nadie
                    continue
                try:
                    e["palabras"] = int(e.get("palabras") or 0)
                except (TypeError, ValueError):
                    continue
                e["dia"] = str(e.get("fecha", ""))[:10]
                out.append(e)
    except OSError:
        return _de_historial(path_hist)
    return out


def racha(dias, hoy):
    """Días seguidos con al menos un dictado, hasta hoy (o ayer si hoy todavía no)."""
    dias = set(dias)
    d = hoy if hoy.isoformat() in dias else hoy - datetime.timedelta(days=1)
    n = 0
    while d.isoformat() in dias:
        n += 1
        d -= datetime.timedelta(days=1)
    return n


def calcular(dictados=None, hoy=None, path=None, path_hist=None):
    hoy = hoy or fecha_hoy()
    dictados = leer_dictados(path, path_hist) if dictados is None else dictados
    dictados = [e for e in dictados if e.get("fuente") != "edicion"]
    semana = (hoy - datetime.timedelta(days=6)).isoformat()
    total = sum(int(e.get("palabras") or 0) for e in dictados)
    apps = collections.Counter()
    por_dia = collections.Counter()
    for e in dictados:
        apps[(e.get("app") or "?").lower()] += int(e.get("palabras") or 0)
        por_dia[e.get("dia") or ""] += int(e.get("palabras") or 0)
    ultimos7 = [(hoy - datetime.timedelta(days=i)).isoformat() for i in range(6, -1, -1)]
    return {
        "hoy": hoy.isoformat(),
        "palabras_hoy": por_dia[hoy.isoformat()],
        "palabras_semana": sum(int(e.get("palabras") or 0) for e in dictados
                               if (e.get("dia") or "") >= semana),
        "palabras_total": total,
        "dictados_total": len(dictados),
        "racha_dias": racha(por_dia, hoy),
        "apps": apps.most_common(5),
        "por_dia": [[d, por_dia[d]] for d in ultimos7],
    }


def _segundos(e):
    """Cuánto duró el audio, o None si no se midió."""
    try:
        s = float(e.get("segundos") or 0)
    except (TypeError, ValueError):
        return None
    return s if s > 0 else None


MIN_RITMO = 10     # con menos dictados medidos el ritmo todavía no dice nada


def ritmo(dictados):
    """Palabras por minuto que dicta esta persona, de los audios medidos. None si todavía hay pocos."""
    medidos = [e for e in dictados if _segundos(e)]
    if len(medidos) < MIN_RITMO:
        return None
    return sum(e["palabras"] for e in medidos) * 60.0 / sum(_segundos(e) for e in medidos)


def del_periodo(periodo, momento=None, dictados=None, path=None, path_hist=None):
    """Lo dictado hoy, esta semana o este mes, y las palabras del mismo tramo anterior."""
    momento = momento or periodos.ahora()
    dictados = leer_dictados(path, path_hist) if dictados is None else dictados
    dictados = [e for e in dictados if e.get("fuente") != "edicion"]
    filas, antes = periodos.separar(dictados, periodo, momento)
    ppm = ritmo(dictados)
    apps = collections.Counter()
    for e in filas:
        if e.get("app"):
            apps[e["app"].lower()] += e["palabras"]
    medidos = [e for e in filas if _segundos(e)]

    def ahorro(e):
        seg = _segundos(e) or (e["palabras"] * 60.0 / ppm if ppm else None)
        return e["palabras"] * 60.0 / ESCRIBIR_PPM - seg if seg else 0.0
    ahorrado = sum(map(ahorro, filas))
    horas = [0] * 24
    for e in filas:
        horas[e["cuando"].hour] += 1
    return {
        "palabras": sum(e["palabras"] for e in filas),
        "palabras_antes": sum(e["palabras"] for e in antes),
        "dictados": len(filas),
        "medidos": len(medidos),
        "minutos_ahorrados": max(0.0, ahorrado / 60) if filas and (ppm or medidos) else None,
        "ritmo": ppm,
        "horas": horas,
        "serie_ahorro": periodos.serie(filas, periodo, momento, lambda e: max(0.0, ahorro(e))),
        "app": apps.most_common(1)[0] if apps else None,
        "serie": periodos.serie(filas, periodo, momento, lambda e: e["palabras"]),
        "serie_dictados": periodos.serie(filas, periodo, momento),
    }
