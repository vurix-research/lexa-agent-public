"""Registro de tokens/USD del bot + presupuesto mensual.

Escribe JSONL en ~/.local/share/lexa-bot/uso.jsonl (IA) y servicios.jsonl (Groq, xAI y ElevenLabs).
Precios desde precios.json (editable): modelos de IA y bloque "servicios" (Groq, xAI, ElevenLabs).
El tope mensual (LEXA_BOT_BUDGET_USD) compara contra IA + Groq + xAI + ElevenLabs: gasto_mes().
"""
from __future__ import annotations

import calendar
import json
import math
import os
from datetime import date, datetime
from pathlib import Path
from typing import Any

from . import config

# Umbrales de aviso (fracción del presupuesto)
UMBRAL_50 = config.AVISO_50
UMBRAL_80 = config.AVISO_80

# uso.jsonl rota solo (a uso.jsonl.1, filas de meses anteriores) al pasar este tamaño.
USO_MAX_BYTES = int(float(os.environ.get("LEXA_BOT_USO_MAX_MB") or 5) * 1024 * 1024)


def _hoy() -> date:
    env = os.environ.get("LEXA_BOT_HOY") or os.environ.get("FLOW_LEXA_HOY")
    if env:
        try:
            return date.fromisoformat(env[:10])
        except ValueError:
            pass
    return date.today()


def _mes_clave(dia: date | None = None) -> str:
    d = dia or _hoy()
    return f"{d.year:04d}-{d.month:02d}"


def cargar_precios(path: Path | None = None) -> dict[str, Any]:
    p = Path(path) if path else config.PRECIOS_PATH
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {"modelos": {}}
    if not isinstance(data, dict):
        return {"modelos": {}}
    modelos = data.get("modelos")
    if not isinstance(modelos, dict):
        data["modelos"] = {}
    return data


def precio_modelo(modelo: str, precios: dict | None = None) -> dict[str, float]:
    precios = precios if precios is not None else cargar_precios()
    m = (precios.get("modelos") or {}).get(modelo) or {}
    def _f(k, default=None):
        try:
            v = m.get(k, default)
            if v is None:
                return None
            return float(v)
        except (TypeError, ValueError):
            return None
    return {
        "input_per_mtok": _f("input_per_mtok"),
        "output_per_mtok": _f("output_per_mtok"),
        "cache_write_5m_per_mtok": _f("cache_write_5m_per_mtok"),
        "cache_read_per_mtok": _f("cache_read_per_mtok"),
    }


def modelo_mas_caro(precios: dict | None = None) -> dict[str, float] | None:
    """Precio del modelo más caro (input+output) de precios.json; None si no hay ninguno válido."""
    precios = precios if precios is not None else cargar_precios()
    mejor = None
    mejor_k = -1.0
    for nombre in (precios.get("modelos") or {}):
        p = precio_modelo(nombre, precios)
        if p["input_per_mtok"] is None or p["output_per_mtok"] is None:
            continue
        k = p["input_per_mtok"] + p["output_per_mtok"]
        if k > mejor_k:
            mejor, mejor_k = p, k
    return mejor


# --- Groq (oído) y xAI (voz): mismos precios que app/flow_lexa/gasto.py (lo lee de precios.json) ---
_SERVICIOS_DEFECTO = {
    "groq_usd_hora": 0.04,        # whisper-large-v3-turbo, USD por hora de audio
    "groq_v3_usd_hora": 0.111,    # whisper-large-v3
    "groq_minimo_s": 10.0,        # Groq cobra al menos 10 s por pedido
    "xai_usd_millon": 15.0,       # xAI voz, USD por millón de letras
    "eleven_usd_millon": 40.0,    # ElevenLabs Flash v2.5, USD por millón de letras
    "oido_openai_usd_hora": 0.27,  # gpt-transcribe, USD por hora de audio
    "oido_eleven_usd_hora": 0.22,  # ElevenLabs Scribe v2, USD por hora de audio
}
OIDOS = ("oido_openai", "oido_eleven")     # los otros servicios de Oído: cobran por hora de audio
VOCES = ("xai", "eleven")         # servicios que cobran por letra leída


def precios_servicios(precios: dict | None = None) -> dict[str, float]:
    """Precios de Groq y xAI. FLOW_LEXA_GROQ_USD_HORA pisa el de hora de Groq (igual que la app)."""
    precios = precios if precios is not None else cargar_precios()
    out = dict(_SERVICIOS_DEFECTO)
    bloque = precios.get("servicios") if isinstance(precios.get("servicios"), dict) else {}
    for k in out:
        try:
            v = float(bloque.get(k))
            if math.isfinite(v) and v >= 0:
                out[k] = v
        except (TypeError, ValueError):
            pass
    env = (os.environ.get("FLOW_LEXA_GROQ_USD_HORA") or "").strip().replace(",", ".")
    try:
        v = float(env)
        if math.isfinite(v) and v >= 0:
            out["groq_usd_hora"] = v
    except ValueError:
        pass
    return out


def usd_groq(segundos: float, modelo: str = "", precios: dict | None = None) -> float:
    """Groq cobra por hora de audio y nunca menos de groq_minimo_s por pedido."""
    p = precios_servicios(precios)
    hora = p["groq_usd_hora"]
    if modelo == "whisper-large-v3":
        hora = max(hora, p["groq_v3_usd_hora"])
    try:
        seg = max(0.0, float(segundos or 0))
    except (TypeError, ValueError):
        seg = 0.0
    return max(p["groq_minimo_s"], seg) / 3600.0 * hora


def usd_oido(motor: str, segundos: float, precios: dict | None = None) -> float:
    """OpenAI o ElevenLabs pasando voz a texto. motor: 'openai' o 'eleven'. Sin duración se cuentan 10 s."""
    try:
        seg = max(0.0, float(segundos or 0)) or 10.0
    except (TypeError, ValueError):
        seg = 10.0
    return seg / 3600.0 * precios_servicios(precios)[f"oido_{motor}_usd_hora"]


def usd_voz(servicio: str, letras: float, precios: dict | None = None) -> float:
    """Voz de xAI o ElevenLabs: USD por letra leída (no informan el cobro; se mide por texto enviado)."""
    try:
        n = max(0.0, float(letras or 0))
    except (TypeError, ValueError):
        n = 0.0
    return n * precios_servicios(precios)[f"{servicio}_usd_millon"] / 1e6


def usd_xai(letras: float, precios: dict | None = None) -> float:
    return usd_voz("xai", letras, precios)


def precio_web_search(precios: dict | None = None) -> float:
    """USD por cada búsqueda web (server tool). Default 0.01 (= 10 USD / 1000)."""
    precios = precios if precios is not None else cargar_precios()
    try:
        if precios.get("web_search_usd_cada") is not None:
            return float(precios["web_search_usd_cada"])
    except (TypeError, ValueError):
        pass
    try:
        if precios.get("web_search_usd_per_1000") is not None:
            return float(precios["web_search_usd_per_1000"]) / 1000.0
    except (TypeError, ValueError):
        pass
    return 0.01


def calcular_usd(
    modelo: str,
    input_tokens: int = 0,
    output_tokens: int = 0,
    cache_write_tokens: int = 0,
    cache_read_tokens: int = 0,
    web_search_requests: int = 0,
    precios: dict | None = None,
    estimar_si_falta: bool = False,
) -> float | None:
    """USD estimado (tokens + búsquedas web). None si faltan precios de modelo.

    estimar_si_falta=True: con modelo sin precio usa el del modelo más caro de precios.json
    (así el gasto cuenta contra el tope en vez de sumar 0). None solo si no hay ningún precio.
    """
    p = precio_modelo(modelo, precios)
    if p["input_per_mtok"] is None or p["output_per_mtok"] is None:
        p = modelo_mas_caro(precios) if estimar_si_falta else None
        if p is None:
            return None
    usd = 0.0
    usd += (max(0, int(input_tokens)) / 1_000_000.0) * float(p["input_per_mtok"])
    usd += (max(0, int(output_tokens)) / 1_000_000.0) * float(p["output_per_mtok"])
    cw = p["cache_write_5m_per_mtok"]
    cr = p["cache_read_per_mtok"]
    if cw is not None:
        usd += (max(0, int(cache_write_tokens)) / 1_000_000.0) * float(cw)
    elif cache_write_tokens:
        # Sin precio de cache write: tratar como input
        usd += (max(0, int(cache_write_tokens)) / 1_000_000.0) * float(p["input_per_mtok"])
    if cr is not None:
        usd += (max(0, int(cache_read_tokens)) / 1_000_000.0) * float(cr)
    elif cache_read_tokens:
        usd += (max(0, int(cache_read_tokens)) / 1_000_000.0) * float(p["input_per_mtok"]) * 0.1
    n_web = max(0, int(web_search_requests or 0))
    if n_web:
        usd += n_web * precio_web_search(precios)
    return round(usd, 8)


def _leer_estado(path: Path) -> dict:
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def _escribir_estado(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, path)


def registrar(
    modelo: str,
    input_tokens: int = 0,
    output_tokens: int = 0,
    cache_write_tokens: int = 0,
    cache_read_tokens: int = 0,
    web_search_requests: int = 0,
    nivel: int | None = None,
    uso_path: Path | None = None,
    precios_path: Path | None = None,
    ahora: datetime | None = None,
    gratis: bool = False,
) -> dict:
    """Append una línea al JSONL. Devuelve el registro (con usd)."""
    precios = cargar_precios(precios_path)
    n_web = max(0, int(web_search_requests or 0))
    usd = calcular_usd(
        modelo,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cache_write_tokens=cache_write_tokens,
        cache_read_tokens=cache_read_tokens,
        web_search_requests=n_web,
        precios=precios,
        estimar_si_falta=not gratis,
    )
    pm = precio_modelo(modelo, precios)
    estimado = not gratis and (pm["input_per_mtok"] is None or pm["output_per_mtok"] is None)
    ts = (ahora or datetime.now().astimezone()).isoformat()
    fila = {
        "ts": ts,
        "modelo": modelo,
        "nivel": nivel,
        "input_tokens": int(input_tokens or 0),
        "output_tokens": int(output_tokens or 0),
        "cache_write_tokens": int(cache_write_tokens or 0),
        "cache_read_tokens": int(cache_read_tokens or 0),
        "web_search_requests": n_web,
        "usd": usd if usd is not None else 0.0,
        "usd_ok": usd is not None and not estimado,
    }
    if estimado:
        fila["precio_estimado"] = True  # modelo sin precio: se cobró al más caro para no burlar el tope
    path = Path(uso_path) if uso_path else config.uso_path()
    if not path.parent.is_dir():
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)  # gasto = dato privado
    rotar_uso(path, ts[:7])
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)  # nace 600, sin ventana
    with os.fdopen(fd, "a", encoding="utf-8") as f:
        f.write(json.dumps(fila, ensure_ascii=False) + "\n")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return fila


def rotar_uso(path: Path, mes: str, max_bytes: int | None = None) -> bool:
    """Si uso.jsonl pasa de max_bytes, manda las filas de meses ANTERIORES a `mes` a uso.jsonl.1
    (un solo archivo, se pisa) y deja el mes en curso: gasto_mes() no pierde nada. True si rotó."""
    tope = USO_MAX_BYTES if max_bytes is None else max_bytes
    try:
        if tope <= 0 or path.stat().st_size <= tope:
            return False
        lineas = [ln + "\n" for ln in path.read_text(encoding="utf-8", errors="replace").split("\n") if ln]  # no splitlines: U+2028 parte filas
    except OSError:
        return False
    viejas, quedan = [], []
    for ln in lineas:
        ts = ""
        try:
            d = json.loads(ln)
            ts = str(d.get("ts") or "") if isinstance(d, dict) else ""
        except ValueError:
            pass
        # Fila sin ts legible: se queda (no se tira un gasto que no sé fechar).
        (viejas if len(ts) >= 7 and ts[:7] < mes else quedan).append(ln if ln.endswith("\n") else ln + "\n")
    if not viejas:
        return False
    try:
        p1 = path.with_name(path.name + ".1")
        t1 = p1.with_name(p1.name + ".tmp")
        t1.write_text("".join(viejas), encoding="utf-8")
        os.chmod(t1, 0o600)
        os.replace(t1, p1)
        t0 = path.with_name(path.name + ".tmp")
        t0.write_text("".join(quedan), encoding="utf-8")
        os.chmod(t0, 0o600)
        os.replace(t0, path)
    except OSError:
        return False
    return True


def _iter_uso(uso_path: Path | None = None):
    path = Path(uso_path) if uso_path else config.uso_path()
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if isinstance(d, dict):
                    yield d
    except OSError:
        return


def servicios_path(uso_path: Path | None = None) -> Path:
    """servicios.jsonl: al lado de uso.jsonl (mismo data dir)."""
    if uso_path is not None:
        return Path(uso_path).with_name("servicios.jsonl")
    return config.data_dir() / "servicios.jsonl"


def leer_servicios(path: Path | None = None):
    """Filas de servicios.jsonl (Groq y xAI). Las marcadas "prueba" no cuentan (las pruebas automáticas)."""
    out = []
    for d in _iter_uso(path):
        if d.get("prueba") or len(str(d.get("ts") or "")) < 7:
            continue
        out.append(d)
    return out


def gasto_servicios_mes(
    uso_path: Path | None = None,
    dia: date | None = None,
    servicios: list | None = None,
    precios: dict | None = None,
) -> float:
    """USD de Groq y xAI del mes de `dia`, a partir de servicios.jsonl (igual que la app)."""
    mes = _mes_clave(dia)
    filas = leer_servicios(servicios_path(uso_path)) if servicios is None else servicios
    total = 0.0
    for d in filas:
        if str(d.get("ts") or "")[:7] != mes:
            continue
        if d.get("servicio") == "groq":
            try:
                seg = float(d.get("segundos") or 0)
            except (TypeError, ValueError):
                seg = 0.0
            total += usd_groq(seg, str(d.get("modelo") or ""), precios)
        elif d.get("servicio") in OIDOS:
            total += usd_oido(d["servicio"].removeprefix("oido_"), d.get("segundos"), precios)
        elif d.get("servicio") in VOCES:
            total += usd_voz(d["servicio"], d.get("letras"), precios)
    return round(total, 8)


def gasto_ia_mes(uso_path: Path | None = None, dia: date | None = None) -> float:
    """USD de la IA (uso.jsonl) del mes de `dia`."""
    mes = _mes_clave(dia)
    total = 0.0
    for d in _iter_uso(uso_path):
        if d.get("prueba"):
            continue
        ts = str(d.get("ts") or "")
        if len(ts) < 7 or ts[:7] != mes:
            continue
        try:
            u = float(d.get("usd") or 0)
            if math.isfinite(u) and u >= 0:
                total += u
        except (TypeError, ValueError):
            pass
    return round(total, 8)


def gasto_mes(uso_path: Path | None = None, dia: date | None = None) -> float:
    """Suma USD del mes calendario de `dia`: IA (uso.jsonl) + Groq y xAI (servicios.jsonl).
    Es el número que decide el corte del tope."""
    return round(gasto_ia_mes(uso_path, dia) + gasto_servicios_mes(uso_path, dia), 8)


def iter_uso(uso_path: Path | None = None):
    """Lector público de uso.jsonl: lo usan voz_gasto (dictation) y la app, no lo reimplementan."""
    return _iter_uso(uso_path)


def resumen_dia(uso_path: Path | None = None, dia: date | None = None) -> dict:
    """Suma única de uso.jsonl: USD del día y del mes de `dia`, llamadas y tokens del día."""
    d = dia or _hoy()
    iso, mes = d.isoformat(), _mes_clave(d)
    r = {"usd": 0.0, "usd_mes": 0.0, "llamadas": 0, "entrada": 0, "salida": 0}
    for fila in _iter_uso(uso_path):
        ts = str(fila.get("ts") or "")
        if len(ts) < 10:
            continue
        try:
            usd = float(fila.get("usd") or 0)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(usd) or usd < 0:
            continue
        if ts[:7] == mes:
            r["usd_mes"] = round(r["usd_mes"] + usd, 8)
        if ts[:10] == iso:
            r["usd"] = round(r["usd"] + usd, 8)
            r["llamadas"] += 1
            r["entrada"] += int(fila.get("input_tokens") or 0)
            r["salida"] += int(fila.get("output_tokens") or 0)
    # Groq y xAI: mismo criterio que la IA (mes y día según su ts)
    filas = leer_servicios(servicios_path(uso_path))
    r["usd_mes"] = round(r["usd_mes"] + gasto_servicios_mes(uso_path, d, servicios=filas), 8)
    r["usd"] = round(r["usd"] + gasto_servicios_mes(uso_path, d, servicios=[f for f in filas if str(f.get("ts") or "")[:10] == iso]), 8)
    return r


def fraccion_presupuesto(
    presupuesto: float | None = None,
    uso_path: Path | None = None,
    dia: date | None = None,
) -> float:
    bud = float(presupuesto if presupuesto is not None else config.presupuesto_usd())
    if bud <= 0:
        return 1.0
    return gasto_mes(uso_path=uso_path, dia=dia) / bud


def llm_permitido(
    presupuesto: float | None = None,
    uso_path: Path | None = None,
    dia: date | None = None,
) -> bool:
    """False si el mes ya gastó ≥ 100 % del presupuesto (niveles 1-2 cortados)."""
    return fraccion_presupuesto(presupuesto, uso_path, dia) < 1.0


def cabe_llamada(
    costo_max_usd: float,
    presupuesto: float | None = None,
    uso_path: Path | None = None,
    dia: date | None = None,
) -> bool:
    """True si gastado + costo_max_usd (peor caso de UNA llamada que se va a hacer) no supera el tope.
    Así el exceso posible queda acotado a lo que cuesta una sola llamada, no a una charla entera."""
    bud = float(presupuesto if presupuesto is not None else config.presupuesto_usd())
    if bud <= 0:
        return False
    try:
        extra = max(0.0, float(costo_max_usd))
    except (TypeError, ValueError):
        extra = 0.0
    return gasto_mes(uso_path=uso_path, dia=dia) + extra <= bud


def costo_max_ia(
    modelo: str,
    input_tokens: int,
    output_tokens: int,
    web_search_requests: int = 0,
    precios: dict | None = None,
) -> float:
    """Peor caso en USD de una llamada de IA: entrada estimada + max_tokens de salida + búsquedas.
    Modelo sin precio: el del más caro (estimar_si_falta)."""
    usd = calcular_usd(
        modelo,
        input_tokens=int(input_tokens),
        output_tokens=int(output_tokens),
        web_search_requests=int(web_search_requests or 0),
        precios=precios,
        estimar_si_falta=True,
    )
    return usd if usd is not None else 0.0


def proyeccion_fin_mes(
    uso_path: Path | None = None,
    dia: date | None = None,
) -> float:
    """Proyecta el gasto a fin de mes con el ritmo actual."""
    d = dia or _hoy()
    gastado = gasto_mes(uso_path=uso_path, dia=d)
    dias_mes = calendar.monthrange(d.year, d.month)[1]
    dia_n = max(1, d.day)
    return round(gastado * (dias_mes / dia_n), 8)


def _estado_path(base: Path | None = None) -> Path:
    if base is not None:
        # Si nos pasan el data dir o el path completo del estado
        p = Path(base)
        if p.name == config.GASTO_ESTADO_NAME:
            return p
        return p / config.GASTO_ESTADO_NAME
    return config.gasto_estado_path()


def evaluar_avisos(
    presupuesto: float | None = None,
    uso_path: Path | None = None,
    estado_path: Path | None = None,
    dia: date | None = None,
) -> list[str]:
    """Devuelve mensajes nuevos a mandar (50 %, 80 %, ritmo, 100 %).

    No repite avisos del mismo mes (estado en JSON).
    """
    d = dia or _hoy()
    mes = _mes_clave(d)
    bud = float(presupuesto if presupuesto is not None else config.presupuesto_usd())
    gastado = gasto_mes(uso_path=uso_path, dia=d)
    frac = (gastado / bud) if bud > 0 else 1.0
    path = Path(estado_path) if estado_path else _estado_path()
    st = _leer_estado(path)
    if st.get("mes") != mes:
        st = {"mes": mes, "avisos": []}
    hechos = set(st.get("avisos") or [])
    nuevos: list[str] = []

    def marcar(clave: str, texto: str) -> None:
        if clave not in hechos:
            nuevos.append(texto)
            hechos.add(clave)

    if frac >= UMBRAL_50 and frac < 1.0:
        marcar(
            "aviso_50",
            f"Aviso: llevás {frac * 100:.0f} % del presupuesto API "
            f"({gastado:.2f}/{bud:.2f} USD).",
        )
    if frac >= UMBRAL_80 and frac < 1.0:
        marcar(
            "aviso_80",
            f"Aviso: llevás {frac * 100:.0f} % del presupuesto API "
            f"({gastado:.2f}/{bud:.2f} USD).",
        )
    if frac >= 1.0:
        marcar(
            "corte_100",
            f"Presupuesto API agotado ({gastado:.2f}/{bud:.2f} USD). "
            "Niveles 1-2 cortados hasta el mes que viene; nivel 0 sigue.",
        )

    proy = proyeccion_fin_mes(uso_path=uso_path, dia=d)
    if proy > bud and gastado > 0 and frac < 1.0:
        marcar(
            "ritmo",
            f"Aviso de ritmo: a este paso proyectás ~{proy:.2f} USD a fin de mes "
            f"(presupuesto {bud:.2f} USD).",
        )

    st["avisos"] = sorted(hechos)
    st["mes"] = mes
    st["gastado"] = gastado
    st["presupuesto"] = bud
    _escribir_estado(path, st)
    return nuevos
