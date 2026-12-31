"""Agentes inteligentes do aeroporto (P2.7).

Os dois percebem o mesmo estado e agem sobre o mesmo aeroporto:
- Agente A (optimizado): regras -> ML -> CSP -> A*.
- Agente B (guloso): primeiro voo da fila, primeira pista e portão livres, BFS.
"""
from backend_ai.schemas import TaxiRouteRequest

from . import csp_engine
from .logic_engine import avaliar_regras
from .search_engine import compute_taxi_route

SAIDA_DA_PISTA = {"RWY-09L": "R09_E", "RWY-27R": "R27_E"}


def rota_taxi(pista, portao, algoritmo="A*", bloqueadas=()):
    """Caminho no solo, calculado pelo search_engine da Pessoa 1."""
    rota = compute_taxi_route(TaxiRouteRequest(
        origin=SAIDA_DA_PISTA[pista], destination=portao, algorithm=algoritmo,
        blocked_edges=[list(a) for a in bloqueadas]))
    return rota.path


class AgenteA:
    nome = "A"

    def __init__(self, layout, ml=None):
        self.layout = layout
        self.ml = ml      # MLEngine da Pessoa 3 (opcional)

    def _perceber(self, estado):
        """Junta a cada voo o risco de atraso previsto pelo modelo de ML."""
        if not self.ml:
            return estado
        clima = estado.get("clima", {})
        voos = []
        for v in estado["voos"]:
            previsao = self.ml.prever_atraso({
                "hora_dia": estado.get("hora_dia", 10),
                "classe_aeronave": v["classe"],
                "codigo_clima": estado.get("codigo_clima", 0),
                "vento_kmh": clima.get("vento_kmh", 18),
                "ocupacao_pistas": sum(t > 0 for t in estado.get("pistas_livres_em_s", {}).values()),
                "ocupacao_portoes": sum(t > 0 for t in estado.get("portoes_livres_em_s", {}).values()),
                "atraso_voo_anterior": 0,
            })
            voos.append({**v, "risco_ml": previsao["risco"]})
        return {**estado, "voos": voos}

    def decidir(self, estado):
        """Acção a executar AGORA, ou None se o melhor é esperar."""
        if not estado.get("voos"):
            return None
        estado = self._perceber(estado)
        plano = csp_engine.resolver(estado, self.layout)
        agora = [a for a in plano["assignments"] if a["inicio_s"] <= 0]
        if not agora:
            return None
        escolha = agora[0]
        voo = next(v for v in estado["voos"] if v["id"] == escolha["voo"])
        rota = rota_taxi(escolha["pista"], escolha["portao"],
                         bloqueadas=estado.get("arestas_bloqueadas", []))
        porque = [
            f"Voo {voo['id']} [{voo['classe']}], {voo.get('prioridade', 'Regular')}, "
            f"combustível {voo['combustivel']:.0f}",
            f"Regras: {', '.join(plano['regras']['regras_disparadas']) or 'nenhuma disparada'}",
            f"ML: risco de atraso {voo.get('risco_ml', 'não avaliado')}",
            f"CSP ({plano['status']}, {plano['solve_ms']} ms): "
            f"{escolha['pista']} / {escolha['portao']} agora",
            f"A*: {' -> '.join(rota) or 'sem caminho'}",
        ]
        return {**escolha, "rota": rota, "porque": porque}


class AgenteB:
    nome = "B"

    def __init__(self, layout, ml=None):
        self.layout = layout

    def decidir(self, estado):
        if not estado.get("voos"):
            return None
        voo = estado["voos"][0]           # ordem de chegada, sem pensar em prioridades
        regras = avaliar_regras(
            {"clima": estado.get("clima", {}),
             "voos": [{**voo, "combustivel_min": voo["combustivel"]}]}, self.layout)
        proibidas = regras["pistas_proibidas"].get(voo["id"], [])
        pista = next((p["id"] for p in self.layout["runways"]
                      if p["id"] not in proibidas
                      and voo["classe"] in p["accepted_classes"]
                      and estado.get("pistas_livres_em_s", {}).get(p["id"], 0) <= 0), None)
        portao = next((g["id"] for g in self.layout["gates"]
                       if voo["classe"] in g["accepted_classes"]
                       and estado.get("portoes_livres_em_s", {}).get(g["id"], 0) <= 0), None)
        if not pista or not portao:
            return None
        rota = rota_taxi(pista, portao, "BFS",
                         estado.get("arestas_bloqueadas", []))
        return {"voo": voo["id"], "pista": pista, "portao": portao, "inicio_s": 0.0,
                "rota": rota,
                "porque": [f"Primeiro da fila ({voo['id']}), primeiro lugar livre: {pista} / {portao}",
                           f"BFS: {' -> '.join(rota) or 'sem caminho'}"]}
