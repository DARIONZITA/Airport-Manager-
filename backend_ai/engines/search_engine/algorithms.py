"""Algoritmos de pesquisa em grafo (P1.4).

Contrato: cada função recebe `(graph, start, goal, weight=1.0)` e devolve `SearchResult`.
`time_ms` e `coordinates` são montados em `service.py`; bloqueios já foram removidos em `builder`.
"""
from __future__ import annotations

import heapq
import math
from collections import deque
from typing import Callable, TypedDict

import networkx as nx


class SearchResult(TypedDict):
    path: list[str]
    found: bool
    cost: float
    distance: float
    nodes_expanded: int
    expanded_order: list[str]


def euclidean_h(graph: nx.Graph, node: str, goal: str) -> float:
    """Heurística h(n): distância Euclidiana até ao objetivo no plano (x, z)."""
    return math.hypot(graph.nodes[node]["x"] - graph.nodes[goal]["x"], graph.nodes[node]["z"] - graph.nodes[goal]["z"])


def reconstruct_path(parents: dict[str, str | None], start: str, goal: str) -> list[str]:
    """Reconstrói `start -> goal` a partir de `parents` (vazio se não houver caminho)."""
    if goal not in parents:
        return []
    path = [goal]
    while path[-1] != start:
        pai = parents[path[-1]]
        if pai is None:
            return []
        path.append(pai)
    path.reverse()
    return path


def _path_metrics(graph: nx.Graph, path: list[str]) -> tuple[float, float]:
    """(custo total, distância geométrica) de um caminho."""
    cost = 0.0
    dist = 0.0
    for a, b in zip(path, path[1:]):
        data = graph[a][b]
        cost += float(data.get("weight", data.get("distance", 0.0)))
        dist += float(data.get("distance", 0.0))
    return cost, dist


def _result(graph: nx.Graph, parents: dict[str, str | None], start: str, goal: str, expanded: list[str]) -> SearchResult:
    path = reconstruct_path(parents, start, goal)
    found = len(path) > 0
    cost, dist = _path_metrics(graph, path) if found else (0.0, 0.0)
    return {
        "path": path,
        "found": found,
        "cost": cost,
        "distance": dist,
        "nodes_expanded": len(expanded),
        "expanded_order": expanded,
    }


def _neighbors(graph: nx.Graph, node: str) -> list[str]:
    # Ordem determinística (útil para demonstração/defesa).
    return sorted(graph.neighbors(node))


def bfs(graph: nx.Graph, start: str, goal: str, weight: float = 1.0) -> SearchResult:
    """BFS — menor número de saltos (ignora pesos)."""
    queue: deque[str] = deque([start])
    parents: dict[str, str | None] = {start: None}
    expanded: list[str] = []
    seen = {start}

    while queue:
        node = queue.popleft()
        expanded.append(node)
        if node == goal:
            break
        for nb in _neighbors(graph, node):
            if nb not in seen:
                seen.add(nb)
                parents[nb] = node
                queue.append(nb)

    return _result(graph, parents, start, goal, expanded)


def dfs(graph: nx.Graph, start: str, goal: str, weight: float = 1.0) -> SearchResult:
    """DFS — profundidade primeiro (ignora pesos)."""
    stack: list[tuple[str, str | None]] = [(start, None)]
    parents: dict[str, str | None] = {}
    expanded: list[str] = []
    visited: set[str] = set()

    while stack:
        node, parent = stack.pop()
        if node in visited:
            continue
        visited.add(node)
        parents[node] = parent
        expanded.append(node)
        if node == goal:
            break
        for nb in reversed(_neighbors(graph, node)):
            if nb not in visited:
                stack.append((nb, node))

    return _result(graph, parents, start, goal, expanded)


def dijkstra(graph: nx.Graph, start: str, goal: str, weight: float = 1.0) -> SearchResult:
    """Dijkstra (UCS) — menor custo acumulado g(n) por `edge['weight']`."""
    pq: list[tuple[float, int, str]] = [(0.0, 0, start)]
    g_cost: dict[str, float] = {start: 0.0}
    parents: dict[str, str | None] = {start: None}
    expanded: list[str] = []
    closed: set[str] = set()
    tie = 0

    while pq:
        cost, _, node = heapq.heappop(pq)
        if node in closed:
            continue
        if cost > g_cost.get(node, math.inf):
            continue
        closed.add(node)
        expanded.append(node)
        if node == goal:
            break
        for nb in _neighbors(graph, node):
            new_cost = cost + float(graph[node][nb]["weight"])
            if new_cost < g_cost.get(nb, math.inf):
                g_cost[nb] = new_cost
                parents[nb] = node
                tie += 1
                heapq.heappush(pq, (new_cost, tie, nb))

    return _result(graph, parents, start, goal, expanded)


def greedy(graph: nx.Graph, start: str, goal: str, weight: float = 1.0) -> SearchResult:
    """Greedy Best-First — prioridade apenas em h(n) (Euclidiana)."""
    pq: list[tuple[float, int, str]] = [(euclidean_h(graph, start, goal), 0, start)]
    parents: dict[str, str | None] = {start: None}
    expanded: list[str] = []
    closed: set[str] = set()
    tie = 0

    while pq:
        _, _, node = heapq.heappop(pq)
        if node in closed:
            continue
        closed.add(node)
        expanded.append(node)
        if node == goal:
            break
        for nb in _neighbors(graph, node):
            if nb in closed or nb in parents:
                continue
            parents[nb] = node
            tie += 1
            heapq.heappush(pq, (euclidean_h(graph, nb, goal), tie, nb))

    return _result(graph, parents, start, goal, expanded)


def astar(graph: nx.Graph, start: str, goal: str, weight: float = 1.0) -> SearchResult:
    """Weighted A* — f(n) = g(n) + weight * h(n). weight=0 equivale a Dijkstra."""
    pq: list[tuple[float, int, str]] = [(float(weight) * euclidean_h(graph, start, goal), 0, start)]
    g_cost: dict[str, float] = {start: 0.0}
    parents: dict[str, str | None] = {start: None}
    expanded: list[str] = []
    closed: set[str] = set()
    tie = 0

    while pq:
        _, _, node = heapq.heappop(pq)
        if node in closed:
            continue
        closed.add(node)
        expanded.append(node)
        if node == goal:
            break
        for nb in _neighbors(graph, node):
            tentative = g_cost[node] + float(graph[node][nb]["weight"])
            if tentative < g_cost.get(nb, math.inf):
                g_cost[nb] = tentative
                parents[nb] = node
                tie += 1
                f = tentative + float(weight) * euclidean_h(graph, nb, goal)
                heapq.heappush(pq, (f, tie, nb))

    return _result(graph, parents, start, goal, expanded)


# `request.algorithm` (schemas.py) já normaliza para estas 5 chaves.
ALGORITHMS: dict[str, Callable[..., SearchResult]] = {
    "BFS": bfs,
    "DFS": dfs,
    "Dijkstra": dijkstra,
    "Greedy": greedy,
    "A*": astar,
}
