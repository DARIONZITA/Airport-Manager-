"""Penalizações de peso por aresta: tráfego (congestão) e clima/vento."""
from __future__ import annotations

from typing import Mapping

from backend_ai.engines.search_engine.constants import (
    WEATHER_R27_PENALTY,
    WIND_CROSSWIND_THRESHOLD_KMH,
    WIND_R27_EXTRA_PENALTY,
)


def _is_r27_edge(u: str, v: str) -> bool:
    return u.startswith("R27_") or v.startswith("R27_")


def traffic_penalty_for_edge(traffic: Mapping[str, float], u: str, v: str) -> float:
    """Penalização de `traffic` lida nos dois sentidos ('U-V' e 'V-U')."""
    for chave in (f"{u}-{v}", f"{v}-{u}", f"{u}->{v}", f"{v}->{u}"):
        if chave in traffic:
            return float(traffic[chave])
    return 0.0


def climate_penalty_for_edge(u: str, v: str, weather: int, wind_kmh: float | None) -> float:
    """Penalização climática nas arestas `R27_*` (weather + wind_kmh > 45)."""
    if not _is_r27_edge(u, v):
        return 0.0
    pen = float(WEATHER_R27_PENALTY.get(int(weather), 0.0))
    if wind_kmh is not None and float(wind_kmh) > WIND_CROSSWIND_THRESHOLD_KMH:
        pen += WIND_R27_EXTRA_PENALTY
    return pen
