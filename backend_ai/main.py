"""P1.2 — Servidor FastAPI do Airport Manager 3D (camada HTTP).

Arranque (na raiz do projeto, com Python 3.15):
    py -3.15 -m uvicorn backend_ai.main:app --host 127.0.0.1 --port 8000

Estrutura de cada endpoint:
1. Recebe e valida o input com o modelo Pydantic de `backend_ai/schemas.py`.
2. Chama a função responsável pela lógica em `backend_ai/engines/` (ainda por implementar).
3. Devolve o resultado na estrutura de retorno Pydantic de `backend_ai/schemas.py`.

Enquanto a função do motor levantar `NotImplementedError`, a rota responde
`501 Not Implemented` com a indicação do módulo e tarefa responsável.

Documentação interactiva (Swagger): http://127.0.0.1:8000/docs
"""
from __future__ import annotations

import sys
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend_ai.engines import (  # noqa: E402
    csp_engine,
    logic_engine,
    mirror_sim,
    ml_service,
    search_engine,
)
from backend_ai.schemas import (  # noqa: E402
    AdaptDifficultyRequest,
    AdaptDifficultyResponse,
    EvaluateRulesRequest,
    EvaluateRulesResponse,
    MirrorStepRequest,
    MirrorStepResponse,
    MlMetricsResponse,
    PredictDelayRequest,
    PredictDelayResponse,
    ScheduleRequest,
    ScheduleResponse,
    TaxiRouteRequest,
    TaxiRouteResponse,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Carrega os modelos de ML antes do primeiro pedido (demora mais de 1 s)."""
    try:
        ml_service.obter_engine()
    except Exception as erro:  # sem modelos, os outros motores continuam a funcionar
        ml_service.LOGGER.warning("Modelos de ML não carregados: %s", erro)
    yield


app = FastAPI(
    lifespan=lifespan,
    title="Airport Manager 3D — Backend de IA",
    description="API local de IA para o Airport Manager 3D (Godot 4 + FastAPI).",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(NotImplementedError)
async def not_implemented_handler(_request: Request, exc: NotImplementedError) -> JSONResponse:
    """Traduz `NotImplementedError` dos stubs dos motores para HTTP 501."""
    return JSONResponse(status_code=501, content={"detail": str(exc)})


@app.get("/health", tags=["Infraestrutura"])
def health() -> dict[str, str]:
    """P1.2 — Verificação de estado do servidor."""
    return {"status": "ok", "service": "airport-manager-ai"}


@app.post("/api/taxi-route", response_model=TaxiRouteResponse, tags=["Pesquisa"])
def taxi_route(payload: TaxiRouteRequest) -> TaxiRouteResponse:
    resultado = search_engine.compute_taxi_route(payload)
    return TaxiRouteResponse.model_validate(resultado)


@app.post("/api/schedule", response_model=ScheduleResponse, tags=["CSP"])
def schedule(payload: ScheduleRequest) -> ScheduleResponse:
    resultado = csp_engine.solve_schedule(payload)
    return ScheduleResponse.model_validate(resultado)


@app.post("/api/evaluate-rules", response_model=EvaluateRulesResponse, tags=["Regras"])
def evaluate_rules(payload: EvaluateRulesRequest) -> EvaluateRulesResponse:
    resultado = logic_engine.evaluate_rules(payload)
    return EvaluateRulesResponse.model_validate(resultado)


@app.post("/api/predict-delay", response_model=PredictDelayResponse, tags=["Machine Learning"])
def predict_delay(payload: PredictDelayRequest) -> PredictDelayResponse:
    resultado = ml_service.predict_delay(payload)
    return PredictDelayResponse.model_validate(resultado)


@app.post("/api/mirror/step", response_model=MirrorStepResponse, tags=["Duelo Espelhado"])
def mirror_step(payload: MirrorStepRequest) -> MirrorStepResponse:
    resultado = mirror_sim.step(payload)
    return MirrorStepResponse.model_validate(resultado)


@app.post("/api/adapt-difficulty", response_model=AdaptDifficultyResponse, tags=["Machine Learning"])
def adapt_difficulty(payload: AdaptDifficultyRequest) -> AdaptDifficultyResponse:
    resultado = ml_service.adapt_difficulty(payload)
    return AdaptDifficultyResponse.model_validate(resultado)


@app.get("/api/ml-metrics", response_model=MlMetricsResponse, tags=["Machine Learning"])
def ml_metrics() -> MlMetricsResponse:
    resultado = ml_service.get_ml_metrics()
    return MlMetricsResponse.model_validate(resultado)


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
