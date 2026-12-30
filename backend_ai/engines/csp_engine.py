"""Motor CSP com OR-Tools CP-SAT (Pessoa 2 — P2.1 a P2.4).

Responsabilidade: escalonamento de pistas, portões e slots com restrições
controladas pelas flags do painel F1.
"""
from __future__ import annotations

from backend_ai.schemas import ScheduleRequest, ScheduleResponse


def solve_schedule(request: ScheduleRequest) -> ScheduleResponse:
    """Escalona os voos em pistas, portões e slots.

    TODO (P2.1–P2.4 — Pessoa 2):
    - Criar modelo CP-SAT com variáveis `runway[i]`, `gate[i]` e `slot_in[i]`.
    - Aplicar restrições conforme `request.enforce_separation` (NoOverlap de
      portão e separação de pista 2/3 slots), `request.enforce_class` (S/M/L),
      `request.enforce_r1` (vento > 45 km/h / `request.blocked_runways`) e
      `request.available_runways` / `request.available_gates` / `request.occupied_gates`.
    - Minimizar atraso ponderado por prioridade (`request.flights[i].prioridade`)
      respeitando `request.timeout_s`.
    - Devolver `ScheduleResponse` com `assignments` (`Assignment`), `status`
      (`OPTIMAL`, `FEASIBLE` ou `INFEASIBLE`), `conflicts` e `solve_ms`.
    """
    raise NotImplementedError(
        "csp_engine.solve_schedule (P2.1–P2.4) ainda não está implementado."
    )
