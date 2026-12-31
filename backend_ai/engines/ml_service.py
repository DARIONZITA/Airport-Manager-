"""Adapter entre os schemas da API e o MLEngine da Pessoa 3 (P3.3–P3.5)."""
from __future__ import annotations

from fastapi import HTTPException

from backend_ai.schemas import (
    WEATHER_WIND_KMH,
    AdaptDifficultyRequest,
    AdaptDifficultyResponse,
    MlMetricsResponse,
    PredictDelayRequest,
    PredictDelayResponse,
)
from .ml_engine import MLEngine, adaptar_dificuldade

_engine: MLEngine | None = None
_LIMITE_ATRASO = {"Iniciante": 8.0, "Intermédio": 5.0, "Avançado": 3.0}


def _get_engine() -> MLEngine:
    global _engine
    if _engine is None:
        _engine = MLEngine()
    return _engine


def _run(func, dados):
    try:
        return func(dados)
    except ValueError as erro:
        raise HTTPException(status_code=422, detail=str(erro)) from erro


def predict_delay(request: PredictDelayRequest) -> PredictDelayResponse:
    """Valida o pedido, chama `MLEngine.prever_atraso` e adapta a resposta."""
    dados = {
        "hora_dia": request.hora_dia,
        "classe_aeronave": request.classe_aeronave,
        "codigo_clima": request.codigo_clima,
        "vento_kmh": request.vento_kmh if request.vento_kmh is not None else WEATHER_WIND_KMH[request.codigo_clima],
        "ocupacao_pistas": request.ocupacao_pistas,
        "ocupacao_portoes": request.ocupacao_portoes,
        "atraso_voo_anterior": request.atraso_voo_anterior,
    }
    res = _run(_get_engine().prever_atraso, dados)
    prob_baixo = float(res["probabilidades"].get("Baixo", 0.0))
    return PredictDelayResponse(
        risco=res["risco"],
        atraso_estimado_min=float(res["atraso_estimado_min"]),
        probabilidade_atraso=min(1.0, max(0.0, round(1.0 - prob_baixo, 4))),
        probabilidades=res["probabilidades"],
        fatores_principais=list(res["factores"]),
        modelo_origem="joblib",
        flight_id=request.flight_id,
    )


def adapt_difficulty(request: AdaptDifficultyRequest) -> AdaptDifficultyResponse:
    """Chama `adaptar_dificuldade` e mapeia os parâmetros para o contrato da API."""
    res = _run(adaptar_dificuldade, {
        "pontualidade": request.pontualidade,
        "conflitos": request.conflitos,
        "score_delta": request.score_delta,
    })
    p = res["parametros"]
    perfil = res["perfil"]
    intervalo = float(p["intervalo_chegadas_s"])
    return AdaptDifficultyResponse(
        perfil=perfil,
        nivel_seguinte=min(10, request.nivel_actual + 1),
        frequencia_voos_por_min=60.0 / intervalo,
        intervalo_chegadas_s=intervalo,
        probabilidade_tempestade=float(p["prob_tempestade"]),
        combustivel_inicial=(float(p["combustivel_min"]) + float(p["combustivel_max"])) / 2.0,
        limite_atraso_tolerado_min=_LIMITE_ATRASO[perfil],
        voos_turno=int(p["num_voos"]),
        justificacao=res["motivo"],
    )


def get_ml_metrics() -> MlMetricsResponse:
    """Devolve `MLEngine.metricas` já validado."""
    return MlMetricsResponse.model_validate(_get_engine().metricas)
