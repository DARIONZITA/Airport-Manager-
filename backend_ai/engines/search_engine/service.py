"""Orquestração da rota de táxi chamada pelo `main.py`."""
from __future__ import annotations

import time

from backend_ai.engines.search_engine.algorithms import ALGORITHMS
from backend_ai.engines.search_engine.builder import build_request_graph
from backend_ai.schemas import TaxiRouteRequest, TaxiRouteResponse


def compute_taxi_route(request: TaxiRouteRequest) -> TaxiRouteResponse:
    """Executa o algoritmo pedido sobre o grafo construído a partir do request (P1.3 + P1.4)."""
    graph = build_request_graph(request)
    start, goal = graph.graph["origin"], graph.graph["destination"]

    algoritmo = ALGORITHMS.get(request.algorithm)
    if algoritmo is None:
        raise ValueError(f"Algoritmo de pesquisa desconhecido: {request.algorithm!r}.")

    t0 = time.perf_counter()
    result = algoritmo(graph, start, goal, weight=request.weight)
    time_ms = (time.perf_counter() - t0) * 1000.0

    path = result["path"] if result["found"] else []
    coordinates = [[float(graph.nodes[n]["x"]), float(graph.nodes[n]["z"])] for n in path]

    return TaxiRouteResponse(
        path=path,
        coordinates=coordinates,
        cost=float(result["cost"]),
        nodes_expanded=int(result["nodes_expanded"]),
        time_ms=time_ms,
        algorithm=request.algorithm,
        weight=float(request.weight),
        distance=float(result["distance"]),
        found=bool(result["found"]),
        expanded_order=list(result["expanded_order"]),
    )
