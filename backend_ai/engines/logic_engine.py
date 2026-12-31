"""Agente lógico do Airport Manager: base de factos + regras + encadeamento progressivo.

Um facto é um tuplo, ex.: ("vento", 52). Nas regras, textos começados por "?"
são variáveis. O motor aplica as regras até não surgir nenhum facto novo e
guarda, para cada facto derivado, a regra e as premissas que o produziram
(é isso que responde ao botão "Porquê esta decisão?").

O motor só usa a biblioteca padrão; `evaluate_rules` liga-o ao servidor.
"""
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from backend_ai.schemas import (WEATHER_WIND_KMH, EvaluateRulesRequest,
                                EvaluateRulesResponse)

# Limiares (alterar aqui durante a defesa)
VENTO_MAX_KMH = 45
VISIBILIDADE_MIN_M = 1000
COMBUSTIVEL_CRITICO_MIN = 15
COMPRIMENTO_MIN_CLASSE_L_M = 2500
ATRASO_MAX_MIN = 20
AVIOES_CONGESTIONAMENTO = 2
SEPARACAO_NORMAL = 2
SEPARACAO_MAU_TEMPO = 3
PENALIZACAO_CONGESTIONAMENTO = 50


@dataclass(frozen=True)
class Regra:
    nome: str
    descricao: str
    condicoes: tuple            # padrões que têm de existir na base de factos
    conclusao: tuple            # facto produzido
    guarda: Callable = None     # teste numérico sobre as variáveis


REGRAS = (
    Regra("R1", f"vento > {VENTO_MAX_KMH} km/h e pista exposta -> interditar pista",
          (("vento", "?v"), ("pista_exposta", "?p")),
          ("pista_interditada", "?p"),
          lambda b: b["?v"] > VENTO_MAX_KMH),
    Regra("R2a", "chuva forte -> separação de pista aumentada",
          (("chuva", "forte"),),
          ("separacao", SEPARACAO_MAU_TEMPO)),
    Regra("R2b", f"visibilidade < {VISIBILIDADE_MIN_M} m -> separação de pista aumentada",
          (("visibilidade", "?m"),),
          ("separacao", SEPARACAO_MAU_TEMPO),
          lambda b: b["?m"] < VISIBILIDADE_MIN_M),
    Regra("R3", f"combustível < {COMBUSTIVEL_CRITICO_MIN} min -> prioridade CRITICA",
          (("combustivel", "?voo", "?c"),),
          ("prioridade", "?voo", "CRITICA"),
          lambda b: b["?c"] < COMBUSTIVEL_CRITICO_MIN),
    Regra("R4", f"classe L e pista < {COMPRIMENTO_MIN_CLASSE_L_M} m -> pista proibida para o voo",
          (("classe", "?voo", "L"), ("comprimento", "?p", "?m")),
          ("proibida", "?voo", "?p"),
          lambda b: b["?m"] < COMPRIMENTO_MIN_CLASSE_L_M),
    # Liga a conclusão de R1 a cada voo (encadeamento de regras)
    Regra("R1v", "pista interditada -> proibida para todos os voos",
          (("pista_interditada", "?p"), ("classe", "?voo", "?k")),
          ("proibida", "?voo", "?p")),
    Regra("R5", f"{AVIOES_CONGESTIONAMENTO}+ aviões num segmento -> penalizar a aresta",
          (("avioes_no_segmento", "?s", "?n"),),
          ("penalizar", "?s", PENALIZACAO_CONGESTIONAMENTO),
          lambda b: b["?n"] >= AVIOES_CONGESTIONAMENTO),
    Regra("R6", f"atraso previsto > {ATRASO_MAX_MIN} min e portão ocupado -> reorganizar (CSP)",
          (("atraso_previsto", "?voo", "?a"), ("portao_atribuido", "?voo", "?g"),
           ("portao_ocupado", "?g")),
          ("reorganizar", "?voo"),
          lambda b: b["?a"] > ATRASO_MAX_MIN),
)


def carregar_layout():
    caminho = Path(__file__).resolve().parents[2] / "shared" / "airport_layout.json"
    return json.loads(caminho.read_text(encoding="utf-8"))


def _unificar(padrao, facto, ligacoes):
    """Devolve as ligações alargadas se o facto encaixar no padrão, senão None."""
    if len(padrao) != len(facto):
        return None
    novas = dict(ligacoes)
    for p, f in zip(padrao, facto):
        if isinstance(p, str) and p.startswith("?"):
            if novas.setdefault(p, f) != f:
                return None
        elif p != f:
            return None
    return novas


def _correspondencias(condicoes, factos, ligacoes=None, premissas=()):
    ligacoes = ligacoes or {}
    if not condicoes:
        yield ligacoes, premissas
        return
    for facto in factos:
        novas = _unificar(condicoes[0], facto, ligacoes)
        if novas is not None:
            yield from _correspondencias(condicoes[1:], factos, novas, premissas + (facto,))


def inferir(factos_iniciais, regras):
    """Encadeamento progressivo até ao ponto fixo. Devolve {facto: (regra, premissas)}."""
    base = {f: (None, ()) for f in factos_iniciais}
    mudou = True
    while mudou:
        mudou = False
        for regra in regras:
            for ligacoes, premissas in list(_correspondencias(regra.condicoes, list(base))):
                if regra.guarda and not regra.guarda(ligacoes):
                    continue
                novo = tuple(ligacoes.get(t, t) if isinstance(t, str) else t
                             for t in regra.conclusao)
                if novo not in base:
                    base[novo] = (regra, premissas)
                    mudou = True
    return base


def _texto(facto):
    return f"{facto[0]}({', '.join(str(x) for x in facto[1:])})"


def explicar(base, facto, nivel=0):
    """Cadeia de prova de um facto, da conclusão até aos dados observados."""
    regra, premissas = base[facto]
    origem = f"[{regra.nome}: {regra.descricao}]" if regra else "[observado]"
    linhas = [f"{'   ' * nivel}{_texto(facto)}  {origem}"]
    for p in premissas:
        linhas += explicar(base, p, nivel + 1)
    return linhas


def factos_do_estado(estado, layout):
    """Converte o JSON enviado pelo Godot (+ airport_layout.json) em factos."""
    factos = []
    for pista in layout["runways"]:
        factos.append(("comprimento", pista["id"], pista["length_m"]))
        if pista.get("crosswind_exposed"):
            factos.append(("pista_exposta", pista["id"]))

    clima = estado.get("clima", {})
    factos.append(("vento", clima.get("vento_kmh", 0)))
    factos.append(("chuva", clima.get("chuva", "nenhuma")))
    factos.append(("visibilidade", clima.get("visibilidade_m", 10000)))

    for voo in estado.get("voos", []):
        vid = voo["id"]
        factos.append(("classe", vid, voo["classe"]))
        if "combustivel_min" in voo:
            factos.append(("combustivel", vid, voo["combustivel_min"]))
        if "atraso_ml_min" in voo:
            factos.append(("atraso_previsto", vid, voo["atraso_ml_min"]))
        if voo.get("portao"):
            factos.append(("portao_atribuido", vid, voo["portao"]))

    factos += [("portao_ocupado", g) for g in estado.get("portoes_ocupados", [])]
    factos += [("avioes_no_segmento", s, n) for s, n in estado.get("segmentos", {}).items()]
    return factos


def avaliar_regras(estado, layout, desactivadas=()):
    """Ponto de entrada para POST /api/evaluate-rules.

    `desactivadas` recebe nomes de regras (ex.: {"R1"}) vindos das checkboxes do F1.
    """
    regras = [r for r in REGRAS if r.nome not in desactivadas]
    base = inferir(factos_do_estado(estado, layout), regras)
    derivados = [f for f, (r, _) in base.items() if r]

    def de(predicado):
        return [f for f in derivados if f[0] == predicado]

    proibidas = {}
    for _, voo, pista in de("proibida"):
        proibidas.setdefault(voo, []).append(pista)

    return {
        "pistas_interditadas": [f[1] for f in de("pista_interditada")],
        "separacao_slots": max([f[1] for f in de("separacao")], default=SEPARACAO_NORMAL),
        "prioridades": {f[1]: f[2] for f in de("prioridade")},
        "pistas_proibidas": proibidas,
        "penalizacoes": {f[1]: f[2] for f in de("penalizar")},
        "reorganizar": [f[1] for f in de("reorganizar")],
        "regras_disparadas": sorted({base[f][0].nome for f in derivados}),
        "prova": ["\n".join(explicar(base, f)) for f in derivados],
    }


def evaluate_rules(request: EvaluateRulesRequest) -> EvaluateRulesResponse:
    """Chamada por POST /api/evaluate-rules (main.py)."""
    tempestade = request.weather == 3 or bool(request.storm_active)
    vento = request.wind_kmh
    if tempestade and "wind_kmh" not in request.model_fields_set:
        vento = WEATHER_WIND_KMH[3]

    voos, ocupados = [], list(request.occupied_gates)
    for f in request.flights:
        atraso = request.ml_delays.get(f.id, f.atraso_ml)
        if atraso is None and request.use_ml:
            from .ml_engine import MLEngine
            atraso = MLEngine().prever_atraso({
                "hora_dia": 12, "classe_aeronave": f.classe,
                "codigo_clima": 3 if tempestade else request.weather,
                "vento_kmh": min(vento, 90), "ocupacao_pistas": 0,
                "ocupacao_portoes": min(len(ocupados), 6),
                "atraso_voo_anterior": 0})["atraso_estimado_min"]
        voo = {"id": f.id, "classe": f.classe, "combustivel_min": f.combustivel_min,
               "portao": f.gate}
        if atraso is not None:
            voo["atraso_ml_min"] = atraso
        if f.gate and f.gate_occupied:
            ocupados.append(f.gate)
        voos.append(voo)

    chuva = request.rain or ("forte" if tempestade else "nenhuma")
    visibilidade = 10000 if request.visibility_m is None else request.visibility_m
    desactivadas = set() if request.enforce_r1 else {"R1"}
    r = avaliar_regras(
        {"clima": {"vento_kmh": vento, "chuva": chuva, "visibilidade_m": visibilidade},
         "voos": voos, "portoes_ocupados": ocupados,
         "segmentos": request.segment_occupancy},
        carregar_layout(), desactivadas)

    # R2a/R2b/R1v são passos internos: para o jogo contam como R2 e R1
    nomes = {"R2a": "R2", "R2b": "R2", "R1v": "R1"}
    disparadas = sorted({nomes.get(n, n) for n in r["regras_disparadas"]})
    interditadas = list(dict.fromkeys(request.blocked_runways + r["pistas_interditadas"]))
    return EvaluateRulesResponse(
        facts={"vento_kmh": vento, "chuva": chuva, "visibilidade_m": visibilidade,
               "pistas_interditadas": interditadas, "separacao_slots": r["separacao_slots"]},
        triggered_rules=disparadas,
        blocked_runways=interditadas,
        runway_separation=r["separacao_slots"],
        penalized_edges=r["penalizacoes"],
        priority_overrides=r["prioridades"],
        flight_blocked_runways=r["pistas_proibidas"],
        trigger_csp_reorganization=bool(r["reorganizar"]),
        flights_to_reorganize=r["reorganizar"],
        proof_chain=r["prova"],
        explanation="\n\n".join(r["prova"]) or "Nenhuma regra disparada: operação normal.",
    )
