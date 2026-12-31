"""Motor de pesquisa em taxiways (Pessoa 1) — pacote modular.

Módulos:
- `constants`: caminhos, aliases, segmentos bloqueados e penalizações.
- `graph`: grafo base NetworkX (27 nós / 29 arestas) e resolução de nós.
- `obstacles`: tradução de `blocked_segments` + `blocked_edges`.
- `weights`: penalizações de tráfego e clima por aresta.
- `builder`: `build_request_graph` (P1.3 — grafo pronto a pesquisar).
- `algorithms`: BFS, DFS, Dijkstra, Greedy e A* (P1.4 — por implementar).
- `service`: `compute_taxi_route` (entrada chamada pelo `main.py`).
"""
from backend_ai.engines.search_engine.algorithms import ALGORITHMS, astar, bfs, dfs, dijkstra, greedy
from backend_ai.engines.search_engine.builder import build_request_graph
from backend_ai.engines.search_engine.constants import (
    LAYOUT_PATH,
    RUNWAY_NODE_ALIASES,
    SEGMENT_BLOCKED_EDGES,
    WEATHER_R27_PENALTY,
    WIND_CROSSWIND_THRESHOLD_KMH,
    WIND_R27_EXTRA_PENALTY,
)
from backend_ai.engines.search_engine.graph import (
    build_base_graph,
    get_base_graph,
    load_layout,
    resolve_node,
)
from backend_ai.engines.search_engine.obstacles import resolve_blocked_edges
from backend_ai.engines.search_engine.service import compute_taxi_route
from backend_ai.engines.search_engine.weights import climate_penalty_for_edge, traffic_penalty_for_edge

__all__ = [
    "ALGORITHMS",
    "LAYOUT_PATH",
    "RUNWAY_NODE_ALIASES",
    "SEGMENT_BLOCKED_EDGES",
    "WEATHER_R27_PENALTY",
    "WIND_CROSSWIND_THRESHOLD_KMH",
    "WIND_R27_EXTRA_PENALTY",
    "astar",
    "bfs",
    "build_base_graph",
    "build_request_graph",
    "climate_penalty_for_edge",
    "compute_taxi_route",
    "dfs",
    "dijkstra",
    "get_base_graph",
    "greedy",
    "load_layout",
    "resolve_blocked_edges",
    "resolve_node",
    "traffic_penalty_for_edge",
]
