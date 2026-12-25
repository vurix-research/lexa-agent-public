"""Rutas y constantes del registro de gasto de IA y del clima. Sin secretos hardcodeados."""
from __future__ import annotations

import math
import os
from pathlib import Path

PRESUPUESTO_DEFAULT_USD = 60.0
AVISO_50 = 0.50
AVISO_80 = 0.80

VOZ_ENV_DEFAULT = Path.home() / ".config" / "voz" / ".env"   # compat; voz_env_path() es la que manda

DATA_DIR_DEFAULT = Path.home() / ".local" / "share" / "lexa-bot"
USO_JSONL_NAME = "uso.jsonl"
GASTO_ESTADO_NAME = "gasto_estado.json"

MODULO_DIR = Path(__file__).resolve().parent
PRECIOS_PATH = MODULO_DIR / "precios.json"


def data_dir(override: Path | None = None) -> Path:
    if override is not None:
        return Path(override)
    env = os.environ.get("LEXA_BOT_DATA")
    if env:
        return Path(env)
    return DATA_DIR_DEFAULT


def uso_path(base: Path | None = None) -> Path:
    return data_dir(base) / USO_JSONL_NAME


def gasto_estado_path(base: Path | None = None) -> Path:
    return data_dir(base) / GASTO_ESTADO_NAME


def voz_env_path() -> Path:
    """Mismo orden que app/flow_lexa/paths.voz_env_path(): LEXA_ENV, VOZ_ENV, FLOW_LEXA_VOZ_ENV,
    XDG_CONFIG_HOME/voz/.env y, si no, ~/.config/voz/.env. Así la app escribe el tope donde lo lee el bot."""
    for k in ("LEXA_ENV", "VOZ_ENV", "FLOW_LEXA_VOZ_ENV"):
        if os.environ.get(k):
            return Path(os.environ[k])
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg) / "voz" / ".env"
    return VOZ_ENV_DEFAULT


def _parse_env_file(path: Path) -> dict[str, str]:
    """Lee KEY=VAL de un .env. No imprime valores. Ignora líneas rotas."""
    out: dict[str, str] = {}
    try:
        texto = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return out
    for line in texto.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, _, v = s.partition("=")
        k = k.strip()
        v = v.strip().strip("'").strip('"')
        if k:
            out[k] = v
    return out


def cargar_env(voz_env: Path | None = None) -> dict[str, str]:
    """Lee el .env de voz (voz_env_path(); sin pisar os.environ)."""
    p = Path(voz_env or voz_env_path())
    return _parse_env_file(p) if p.is_file() else {}


def _tope_valido(raw) -> float | None:
    """Número finito y mayor que 0. Acepta coma decimal ("10,5"). inf, nan, 0 y basura: None."""
    try:
        v = float(str(raw).strip().replace(",", "."))
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) and v > 0 else None


def presupuesto_usd(env: dict[str, str] | None = None) -> float:
    raw = None
    if env:
        raw = env.get("LEXA_BOT_BUDGET_USD")
    if raw is None:
        raw = os.environ.get("LEXA_BOT_BUDGET_USD")
    if raw is None and env is None:
        raw = cargar_env().get("LEXA_BOT_BUDGET_USD")
    if raw is None or str(raw).strip() == "":
        return PRESUPUESTO_DEFAULT_USD
    v = _tope_valido(raw)
    return v if v is not None else PRESUPUESTO_DEFAULT_USD


def asegurar_data_dir(base: Path | None = None) -> Path:
    d = data_dir(base)
    d.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(d, 0o700)
    except OSError:
        pass
    return d
