"""P3.3 a P3.5 - Previsão de atrasos, adaptação da dificuldade e métricas de ML.

Não depende do FastAPI: o main.py só tem de criar um MLEngine no arranque e
chamar os métodos. Dados inválidos dão ValueError (responder com HTTP 422).
"""
import json
import math
from functools import lru_cache
from pathlib import Path

import joblib
import pandas as pd

BACKEND = Path(__file__).resolve().parents[1]
CLASSES_AERONAVE = ["S", "M", "L"]
CLIMAS = ["sol", "entardecer", "noite", "tempestade"]

# Limites iguais aos do dataset de treino: fora deles o modelo não é fiável.
LIMITES = {
    "hora_dia": (0, 23),
    "codigo_clima": (0, 3),
    "vento_kmh": (0, 90),
    "ocupacao_pistas": (0, 2),
    "ocupacao_portoes": (0, 6),
    "atraso_voo_anterior": (0, 60),
}
INTEIROS = {"hora_dia", "codigo_clima", "ocupacao_pistas", "ocupacao_portoes"}

# Afinado por simulação: sem tempestade, o Agente A atende todos os voos nos três
# perfis e o Agente B falha no Avançado. Com tempestade (só uma pista), o jogo
# nunca usa menos de 7 s entre chegadas (INTERVALO_MIN_TEMPESTADE_S no main.gd).
PARAMETROS = {
    "Iniciante": {"num_voos": 12, "intervalo_chegadas_s": 8.0, "prob_tempestade": 0.10,
                  "combustivel_min": 20.0, "combustivel_max": 28.0},
    "Intermédio": {"num_voos": 16, "intervalo_chegadas_s": 6.0, "prob_tempestade": 0.25,
                   "combustivel_min": 14.0, "combustivel_max": 22.0},
    "Avançado": {"num_voos": 20, "intervalo_chegadas_s": 4.0, "prob_tempestade": 0.45,
                 "combustivel_min": 10.0, "combustivel_max": 17.5},
}


# Pontualidade média do Agente A em cada nível (docs_relatorio/tabela_agentes.csv).
# É a referência: no nível 3 nem a melhor IA chega aos 70% de voos pontuais.
PONTUALIDADE_IA = {1: 1.00, 2: 0.54, 3: 0.25, 4: 0.83}
TOLERANCIA_PONTOS = 200  # o bónus de um turno sem desvios nem conflitos


def _numero(dados, campo, minimo=-math.inf, maximo=math.inf, inteiro=False):
    if campo not in dados:
        raise ValueError(f"Falta o campo '{campo}'.")
    valor = dados[campo]
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not math.isfinite(valor):
        raise ValueError(f"'{campo}' tem de ser um número.")
    if not minimo <= valor <= maximo:
        raise ValueError(f"'{campo}' tem de estar entre {minimo} e {maximo}.")
    if inteiro and valor != int(valor):
        raise ValueError(f"'{campo}' tem de ser um número inteiro.")
    return int(valor) if inteiro else float(valor)


def adaptar_dificuldade(resumo):
    """Classifica o jogador pelo turno e devolve os parâmetros do nível seguinte.

    resumo: pontualidade (0 a 1), conflitos, score_delta (jogador menos IA) e,
    opcionalmente, nivel (1 a 4). A pontualidade é comparada com a da IA nesse nível.
    """
    pontualidade = _numero(resumo, "pontualidade", 0, 1)
    conflitos = _numero(resumo, "conflitos", 0, inteiro=True)
    delta = _numero(resumo, "score_delta")

    nivel = _numero({"nivel": 1, **resumo}, "nivel", 1, inteiro=True)
    referencia = PONTUALIDADE_IA.get(nivel, PONTUALIDADE_IA[4])
    relativa = pontualidade / referencia

    if relativa < 0.70 or conflitos >= 4:
        perfil = "Iniciante"
    elif relativa >= 0.90 and conflitos <= 1 and delta >= -TOLERANCIA_PONTOS:
        perfil = "Avançado"
    else:
        perfil = "Intermédio"
    return {
        "perfil": perfil,
        "parametros": dict(PARAMETROS[perfil]),
        "motivo": f"Pontualidade {pontualidade:.0%} (IA: {referencia:.0%}), {conflitos} conflito(s), "
                  f"{delta:+.0f} pontos face à IA.",
    }


@lru_cache(maxsize=1)
def obter_engine():
    """Um só MLEngine para todo o servidor."""
    return MLEngine()


class MLEngine:
    """Carrega os modelos uma só vez, no arranque do servidor."""

    def __init__(self, pasta=BACKEND):
        pasta = Path(pasta)
        self.clf = joblib.load(pasta / "models" / "delay_clf.joblib")
        self.reg = joblib.load(pasta / "models" / "delay_reg.joblib")
        self.metricas = json.loads(
            (pasta / "data" / "ml_metrics.json").read_text(encoding="utf-8"))

    def prever_atraso(self, voo):
        """Risco, probabilidade de cada risco, minutos e factores da decisão."""
        classe = voo.get("classe_aeronave")
        if classe not in CLASSES_AERONAVE:
            raise ValueError("'classe_aeronave' tem de ser S, M ou L.")
        limpo = {c: _numero(voo, c, *lim, inteiro=c in INTEIROS) for c, lim in LIMITES.items()}
        limpo["classe_aeronave"] = classe
        x = pd.DataFrame([limpo])[list(self.clf.feature_names_in_)]
        probs = self.clf.predict_proba(x)[0]
        return {
            "risco": str(self.clf.predict(x)[0]),
            "probabilidades": {str(c): round(float(p), 3)
                               for c, p in zip(self.clf.classes_, probs)},
            "atraso_estimado_min": round(float(self.reg.predict(x)[0]), 1),
            "factores": self._factores(x),
        }

    def _factores(self, x):
        """Condições da árvore que levaram ao risco, uma por variável."""
        preparar, arvore = self.clf[:-1], self.clf[-1]
        valores = preparar.transform(x)
        nomes = preparar.get_feature_names_out()
        t = arvore.tree_
        intervalos = {}  # variável -> (acima de, até)
        for no in arvore.decision_path(valores).indices:
            f = t.feature[no]
            if f < 0:  # folha
                continue
            limite = float(t.threshold[no])
            baixo, alto = intervalos.get(nomes[f], (-math.inf, math.inf))
            # A mesma direcção que a árvore seguiu (compara em float32).
            if valores[0, f].astype("float32") <= limite:
                alto = min(alto, limite)
            else:
                baixo = max(baixo, limite)
            intervalos[nomes[f]] = (baixo, alto)
        return [self._texto(nome, *lim) for nome, lim in intervalos.items()]

    @staticmethod
    def _texto(nome, baixo, alto):
        if nome.startswith("codigo_clima_"):
            clima = CLIMAS[int(nome[-1])]
            return f"clima é {clima}" if baixo >= 0 else f"clima não é {clima}"
        if nome == "classe_aeronave":
            classes = [c for i, c in enumerate(CLASSES_AERONAVE) if baixo < i <= alto]
            return "classe " + " ou ".join(classes)
        if baixo == -math.inf:
            return f"{nome} até {alto:.1f}"
        if alto == math.inf:
            return f"{nome} acima de {baixo:.1f}"
        return f"{nome} entre {baixo:.1f} e {alto:.1f}"
