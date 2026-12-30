"""Endpoints da Pessoa 2. A Pessoa 1 só precisa de acrescentar no main.py:

    from routes_p2 import router as router_p2
    app.include_router(router_p2)
"""
from fastapi import APIRouter, HTTPException

from engines import csp_engine
from engines.agents_engine import AgenteA, AgenteB
from engines.logic_engine import avaliar_regras
from engines.ml_engine import MLEngine
from engines.mirror_sim import Simulacao, carregar_layout

router = APIRouter(prefix="/api")
LAYOUT = carregar_layout()
ML = MLEngine()
_simulacoes = []


def _responder(funcao, *args):
    try:
        return funcao(*args)
    except (KeyError, TypeError, ValueError, StopIteration) as erro:
        raise HTTPException(422, f"Pedido inválido: {erro!r}")


@router.post("/evaluate-rules")
def evaluate_rules(estado: dict):
    return _responder(avaliar_regras, estado, LAYOUT, set(estado.get("regras_desactivadas", [])))


@router.post("/schedule")
def schedule(estado: dict):
    return _responder(csp_engine.resolver, estado, LAYOUT)


@router.post("/mirror/reset")
def mirror_reset(pedido: dict):
    """{voos, clima, demo}. Modo Jogador: só o A é o rival. Demo: A contra B."""
    def criar():
        agentes = [AgenteA(LAYOUT, ML)]
        if pedido.get("demo"):
            agentes.append(AgenteB(LAYOUT))
        _simulacoes[:] = [Simulacao(LAYOUT, a, pedido["voos"], pedido.get("clima"))
                          for a in agentes]
        return {s.agente.nome: s.snapshot() for s in _simulacoes}
    return _responder(criar)


@router.post("/mirror/step")
def mirror_step(pedido: dict):
    """{dt, clima}: avança o(s) aeroporto(s) espelhado(s) dt segundos de jogo."""
    if not _simulacoes:
        raise HTTPException(409, "Chamar primeiro /api/mirror/reset")

    def avancar():
        dt = min(float(pedido.get("dt", 1.0)), 10.0)
        for sim in _simulacoes:
            if "clima" in pedido:
                sim.clima = pedido["clima"]
        return {s.agente.nome: s.avancar(dt) for s in _simulacoes}
    return _responder(avancar)
