"""Motor lógico Forward Chaining com regras R1–R6 (Pessoa 2 — P2.5 e P2.6)."""
from __future__ import annotations

from backend_ai.schemas import EvaluateRulesRequest, EvaluateRulesResponse


def evaluate_rules(request: EvaluateRulesRequest) -> EvaluateRulesResponse:
    """Executa o Forward Chaining das regras R1–R6 sobre os factos de entrada.

    TODO (P2.5 / P2.6 — Pessoa 2):
    - Partir dos factos (`request.wind_kmh`, `request.weather`, `request.rain`,
      `request.visibility_m`, `request.flights`, `request.segment_occupancy`,
      `request.occupied_gates`, `request.ml_delays`, `request.blocked_runways`).
    - Disparar as regras aplicáveis:
      R1 (`wind_kmh > 45` e `enforce_r1` -> interdita `RWY-27R`),
      R2 (chuva forte ou visibilidade < 1000 m -> separação = 3 slots),
      R3 (`combustivel_min < 15` -> prioridade `CRITICA`),
      R4 (classe `L` em pista < 2500 m -> bloquear pista para esse voo),
      R5 (`segment_occupancy >= 2` -> penalização +50 na aresta/segmento),
      R6 (`atraso_ml` > 20 e portão ocupado -> `trigger_csp_reorganization=True`).
    - Devolver `EvaluateRulesResponse` com `facts`, `triggered_rules`,
      `blocked_runways`, `runway_separation`, `penalized_edges`,
      `priority_overrides`, `trigger_csp_reorganization`, `proof_chain`
      e `explanation` (texto para o botão "Porquê esta decisão?").
    """
    raise NotImplementedError(
        "logic_engine.evaluate_rules (P2.5–P2.6) ainda não está implementado."
    )
