"""Grafo base NetworkX (27 nós, 29 arestas não dirigidas) e resolução de IDs.

Mapa (x horizontal, z profundidade no Godot):
    z=-6.5             G1            G2     G3     G4            G5     G6   [Portões]
                       |             |      |      |             |      |
    z=+6.5  A_W ------A_G1---A_C1---A_G2---A_G3---A_G4---A_C2---A_G5---A_G6-- A_E [TWY_A]
             |                |                           |                  |
    z=+16.0 B_W ------------ B_C1 ---------------------- B_C2 -------------- B_E [TWY_B]
             |                |                           |                  |
    z=+28.0 R09_W ---------- R09_C1 -------------------- R09_C2 ------------ R09_E [RWY-09L]
             |                                            |                  |
    z=+52.0 R27_W -------------------------------------- R27_C2 ------------ R27_E [RWY-27R]
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Any, Mapping

import networkx as nx

from backend_ai.engines.search_engine.constants import LAYOUT_PATH, RUNWAY_NODE_ALIASES


def load_layout(layout_path: Path | None = None) -> dict[str, Any]:
    """Lê `shared/airport_layout.json`."""
    path = layout_path or LAYOUT_PATH
    return json.loads(path.read_text(encoding="utf-8"))


def _node_kind(node_id: str, gate_ids: set[str]) -> str:
    if node_id in gate_ids:
        return "gate"
    if node_id.startswith("A_"):
        return "twy_a"
    if node_id.startswith("B_"):
        return "twy_b"
    if node_id.startswith("R09_"):
        return "rwy_09l"
    if node_id.startswith("R27_"):
        return "rwy_27r"
    return "other"


def _edge_kind(u_kind: str, v_kind: str) -> str:
    kinds = {u_kind, v_kind}
    if "gate" in kinds:
        return "gate_link"
    if kinds == {"twy_a"}:
        return "twy_a"
    if kinds == {"twy_b"}:
        return "twy_b"
    if kinds == {"twy_a", "twy_b"}:
        return "cross_ab"
    if kinds & {"rwy_09l", "rwy_27r"}:
        return "runway_link"
    return "other"


def build_base_graph(layout: Mapping[str, Any] | None = None) -> nx.Graph:
    """Grafo base: nós com `x`, `z`, `pos`, `kind` e arestas com `distance` e `weight`."""
    data = dict(layout) if layout is not None else load_layout()
    tg = data["taxiway_graph"]
    gate_ids = {g["id"] for g in data.get("gates", [])}
    runway_id_by_prefix = {"rwy_09l": "RWY-09L", "rwy_27r": "RWY-27R"}

    g = nx.Graph(name=data.get("name", "airport_taxiways"))
    g.graph["source"] = str(LAYOUT_PATH)

    for node_id, coords in tg["nodes"].items():
        x, z = float(coords[0]), float(coords[1])
        kind = _node_kind(node_id, gate_ids)
        g.add_node(
            node_id,
            x=x,
            z=z,
            pos=(x, z),
            kind=kind,
            runway_id=runway_id_by_prefix.get(kind),
        )

    for raw_u, raw_v in tg["edges"]:
        u, v = str(raw_u), str(raw_v)
        if not g.has_node(u) or not g.has_node(v):
            raise ValueError(f"Aresta do layout refere nó inexistente: ({u}, {v}).")
        distance = math.hypot(g.nodes[u]["x"] - g.nodes[v]["x"], g.nodes[u]["z"] - g.nodes[v]["z"])
        g.add_edge(
            u,
            v,
            distance=distance,
            weight=distance,
            kind=_edge_kind(g.nodes[u]["kind"], g.nodes[v]["kind"]),
        )
    return g


@lru_cache(maxsize=1)
def get_base_graph() -> nx.Graph:
    """Grafo base partilhado em cache (não alterar diretamente; usar `.copy()`)."""
    return build_base_graph()


def resolve_node(name: str, graph: nx.Graph | None = None) -> str:
    """Devolve o ID canónico de um nó ou alias de pista. Levanta `ValueError` se não existir."""
    g = graph if graph is not None else get_base_graph()
    texto = name.strip()
    if texto in g.nodes:
        return texto
    chave = texto.upper().replace(" ", "")
    if chave in RUNWAY_NODE_ALIASES and RUNWAY_NODE_ALIASES[chave] in g.nodes:
        return RUNWAY_NODE_ALIASES[chave]
    for node_id in g.nodes:
        if node_id.lower() == texto.lower():
            return node_id
    raise ValueError(
        f"Nó desconhecido: {name!r}. Use um dos 27 nós do grafo (ex.: 'R09_E', 'A_C1', 'G2') "
        f"ou um alias de pista ('RWY-09L'/'09L' -> R09_E, 'RWY-27R'/'27R' -> R27_E)."
    )
