"""Adapter entre os schemas da API e o MLEngine da Pessoa 3 (P3.3–P3.5)."""
from __future__ import annotations

import csv
import logging
from datetime import datetime
from pathlib import Path

from fastapi import HTTPException

from backend_ai.schemas import (
    WEATHER_WIND_KMH,
    AdaptDifficultyRequest,
    AdaptDifficultyResponse,
    MlMetricsResponse,
    PredictDelayRequest,
    PredictDelayResponse,
)
from .ml_engine import adaptar_dificuldade, obter_engine

LOGGER = logging.getLogger(__name__)
REGISTO_PARTIDAS = Path(__file__).resolve().parents[1] / "data" / "match_logs" / "partidas.csv"
_LIMITE_ATRASO = {"Iniciante": 8.0, "Intermédio": 5.0, "Avançado": 3.0}


def _registar_partida(request: AdaptDifficultyRequest, perfil: str) -> None:
    """P3.7: uma linha por turno terminado. Falhar aqui nunca pára o jogo."""
    linha = {
        "data": datetime.now().isoformat(timespec="seconds"),
        "nivel": request.nivel_actual,
        "pontualidade": request.pontualidade,
        "conflitos": request.conflitos,
        "score_delta": request.score_delta,
        "perfil": perfil,
    }
    try:
        REGISTO_PARTIDAS.parent.mkdir(parents=True, exist_ok=True)
        novo = not REGISTO_PARTIDAS.exists()
        with REGISTO_PARTIDAS.open("a", newline="", encoding="utf-8") as f:
            escritor = csv.DictWriter(f, fieldnames=list(linha))
            if novo:
                escritor.writeheader()
            escritor.writerow(linha)
    except OSError as erro:
        LOGGER.warning("Partida não registada: %s", erro)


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
    res = _run(obter_engine().prever_atraso, dados)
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
        "nivel": request.nivel_actual,
    })
    p = res["parametros"]
    perfil = res["perfil"]
    _registar_partida(request, perfil)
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
    return MlMetricsResponse.model_validate(obter_engine().metricas)
