"""Constantes e parâmetros configuráveis da pesquisa de táxi."""
from pathlib import Path

LAYOUT_PATH = Path(__file__).resolve().parents[3] / "shared" / "airport_layout.json"

# Aliases de pista apontam para a saída Este (x=45). Cabeceira oeste: 'R09_W'/'R27_W'.
RUNWAY_NODE_ALIASES: dict[str, str] = {
    "RWY-09L": "R09_E", "RWY09L": "R09_E", "RWY_09L": "R09_E", "09L": "R09_E",
    "RWY-27R": "R27_E", "RWY27R": "R27_E", "RWY_27R": "R27_E", "27R": "R27_E",
}

# 1 aresta por corredor da TWY_A: força desvio pela TWY_B sem isolar portões G1–G6.
# (As ligações verticais A<->B só existem em A_W, A_C1, A_C2 e A_E.)
SEGMENT_BLOCKED_EDGES: dict[str, tuple[tuple[str, str], ...]] = {
    "center": (("A_G3", "A_G4"),),  # G1–G3 por B_C1; G4–G6 pela direita
    "east": (("A_G6", "A_E"),),     # pistas Este -> portões passam por B_E -> B_C2
    "west": (("A_W", "A_G1"),),     # portões -> R09_W/R27_W passam por B_C1 -> B_W
}

# Penalização nas arestas R27_* (não penaliza a TWY_B, que é o desvio).
WEATHER_R27_PENALTY: dict[int, float] = {0: 0.0, 1: 5.0, 2: 5.0, 3: 25.0}
WIND_CROSSWIND_THRESHOLD_KMH = 45.0  # limiar de R1 (interdição total fica no logic_engine)
WIND_R27_EXTRA_PENALTY = 25.0
