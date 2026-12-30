"""Simulador headless do Duelo Espelhado (Pessoa 2 — P2.7 e P2.8).

Usa os agentes de `agents_engine.py` (Agente A Optimizado e Agente B Básico/Guloso).
"""
from __future__ import annotations

from backend_ai.schemas import MirrorStepRequest, MirrorStepResponse


def step(request: MirrorStepRequest) -> MirrorStepResponse:
    """Avança um tick na simulação espelhada com a seed partilhada do Godot.

    TODO (P2.7 / P2.8 — Pessoa 2):
    - Manter o estado dos dois aeroportos headless indexado por `request.seed`
      (e modo `request.demo_mode` / `request.player_score`).
    - Avançar até `request.tick` aplicando `request.new_flights`, clima
      (`request.weather`, `request.wind_kmh`, `request.storm_active`) e `request.level`:
      Agente A usa CSP + A* + Regras + ML; Agente B usa guloso (1.º portão livre + Greedy/BFS).
    - Devolver `MirrorStepResponse` com `tick`, `seed`, `ai_score`, `ai_score_label`
      (`"IA Rival: X"` ou `"Agente B: X"`), `agente_a`, `agente_b` (`MirrorAgentState`)
      e `decisions_log`.
    """
    raise NotImplementedError(
        "mirror_sim.step (P2.7–P2.8) ainda não está implementado."
    )
