"""Resolução de bloqueios (`blocked_segments` + `blocked_edges`) do grafo."""
from __future__ import annotations

from typing import Any

import networkx as nx

from backend_ai.engines.search_engine.constants import SEGMENT_BLOCKED_EDGES
from backend_ai.engines.search_engine.graph import get_base_graph, resolve_node
from backend_ai.schemas import TaxiRouteRequest


def _parse_edge_pair(item: Any) -> tuple[str, str]:
    """Aceita ['U', 'V'] ou strings 'U-V', 'U->V', 'U|V'."""
    if isinstance(item, (list, tuple)) and len(item) == 2:
        u, v = str(item[0]).strip(), str(item[1]).strip()
    elif isinstance(item, str):
        texto = item.strip()
        sep = "->" if "->" in texto else ("-" if "-" in texto else ("|" if "|" in texto else None))
        if sep is None:
            raise ValueError(f"Aresta bloqueada inválida: {item!r}. Use ['U', 'V'] ou 'U-V'.")
        partes = texto.split(sep, 1)
        u, v = partes[0].strip(), partes[1].strip()
    else:
        raise ValueError(f"Aresta bloqueada inválida: {item!r}.")
    if not u or not v or u == v:
        raise ValueError(f"Aresta bloqueada deve ter dois nós distintos e não vazios: {item!r}.")
    return u, v


def resolve_blocked_edges(
    request: TaxiRouteRequest,
    graph: nx.Graph | None = None,
) -> list[tuple[str, str]]:
    """Junta `blocked_segments` e `blocked_edges` (pares ordenados, sem duplicados, validados)."""
    base = graph if graph is not None else get_base_graph()
    pares: set[tuple[str, str]] = set()

    for seg in request.blocked_segments:
        chave = seg.strip().lower() if isinstance(seg, str) else seg
        if chave not in SEGMENT_BLOCKED_EDGES:
            raise ValueError(f"Segmento bloqueado desconhecido: {seg!r}. Use 'center', 'east' ou 'west'.")
        for u, v in SEGMENT_BLOCKED_EDGES[chave]:
            pares.add(tuple(sorted((u, v))))

    for item in request.blocked_edges:
        raw_u, raw_v = _parse_edge_pair(item)
        u, v = resolve_node(raw_u, base), resolve_node(raw_v, base)
        if not base.has_edge(u, v):
            raise ValueError(f"Aresta bloqueada não existe no grafo: '{raw_u}-{raw_v}' ({u} não é vizinho de {v}).")
        pares.add(tuple(sorted((u, v))))

    return sorted(pares)
