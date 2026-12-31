"""Construção do grafo específico de cada pedido (P1.3)."""
from __future__ import annotations

import networkx as nx

from backend_ai.engines.search_engine.graph import get_base_graph, resolve_node
from backend_ai.engines.search_engine.obstacles import resolve_blocked_edges
from backend_ai.engines.search_engine.weights import climate_penalty_for_edge, traffic_penalty_for_edge
from backend_ai.schemas import TaxiRouteRequest


def build_request_graph(
    request: TaxiRouteRequest,
    base_graph: nx.Graph | None = None,
) -> nx.Graph:
    """Cópia do grafo base com `weight = distance + traffic + climate_penalty` e bloqueios removidos.

    As arestas bloqueadas são removidas porque BFS/DFS ignoram pesos.
    Metadados em `graph.graph`: `origin`, `destination`, `blocked_edges` ('U-V'), `all_base_edges`, etc.
    """
    base = base_graph if base_graph is not None else get_base_graph()
    g = base.copy()

    start = resolve_node(request.origin, base)
    goal = resolve_node(request.destination, base)

    for u, v, data in g.edges(data=True):
        dist = float(data["distance"])
        traf = traffic_penalty_for_edge(request.traffic, u, v)
        clim = climate_penalty_for_edge(u, v, request.weather, request.wind_kmh)
        data["traffic"] = traf
        data["climate_penalty"] = clim
        data["weight"] = dist + traf + clim

    blocked_pairs = resolve_blocked_edges(request, base)
    g.remove_edges_from(blocked_pairs)

    all_pairs = sorted(tuple(sorted((u, v))) for u, v in base.edges())
    g.graph.update({
        "origin": start,
        "destination": goal,
        "weather": int(request.weather),
        "wind_kmh": request.wind_kmh,
        "blocked_segments": list(request.blocked_segments),
        "blocked_edges": [f"{a}-{b}" for a, b in blocked_pairs],
        "blocked_edge_pairs": blocked_pairs,
        "all_base_edges": all_pairs,
    })
    return g
