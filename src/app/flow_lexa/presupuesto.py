"""Presupuesto mensual de la API: lo gastado este mes y el tope (LEXA_BOT_BUDGET_USD en el .env de voz)."""
import os
import sys
from pathlib import Path

from flow_lexa import claves
from flow_lexa.paths import voz_env_path
from flow_lexa import textos as tx

DEFECTO_USD = 60.0


def _lexa_bot():
    raiz = Path(__file__).resolve().parents[2] / "service"
    if raiz.is_dir() and str(raiz) not in sys.path:
        sys.path.append(str(raiz))
    from lexa_bot import config, gasto
    return config, gasto


def leer():
    """{'gastado': USD del mes, 'presupuesto': USD}. Sin datos: 0 y el valor por defecto."""
    try:
        config, gasto = _lexa_bot()
        return {"gastado": float(gasto.gasto_mes()), "presupuesto": float(config.presupuesto_usd())}
    except Exception:
        # App instalada sin service/: gasto propio de la app y tope guardado en el .env de voz.
        try:
            from flow_lexa import gasto as _g
            gastado = float(_g.leer_gasto_mes().get("usd_mes") or 0.0)
        except Exception:
            gastado = 0.0
        return {"gastado": gastado, "presupuesto": _tope_fallback()}


def _tope_fallback():
    crudo = os.environ.get("LEXA_BOT_BUDGET_USD")
    if not (crudo or "").strip():
        try:
            crudo = claves._parse_env(voz_env_path()).get("LEXA_BOT_BUDGET_USD")
        except Exception:
            crudo = None
    try:
        v = float(str(crudo).strip().replace(",", "."))
    except (TypeError, ValueError):
        return DEFECTO_USD
    return v if v > 0 and v != float("inf") else DEFECTO_USD


def guardar(texto):
    """Guarda el tope mensual. ValueError si no es un número mayor que 0."""
    try:
        v = float(str(texto).strip().replace(",", "."))
    except ValueError:
        raise ValueError(tx.PRESU_NUMERO)
    if not (v > 0) or v == float("inf"):
        raise ValueError(tx.PRESU_MAYOR_0)
    claves._upsert_env(voz_env_path(), {"LEXA_BOT_BUDGET_USD": f"{v:g}"})
    os.environ["LEXA_BOT_BUDGET_USD"] = f"{v:g}"
    return v
