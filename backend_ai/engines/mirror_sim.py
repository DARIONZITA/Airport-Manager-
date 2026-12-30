"""Aeroporto espelhado sem gráficos (P2.8): IA rival e Modo Demonstração.

Aplica as mesmas regras de tempo e pontuação de scripts/main.gd.
Correr um duelo no terminal (dentro de backend_ai):  python -m engines.mirror_sim
"""
import json
import random
from pathlib import Path

from engines.agents_engine import AgenteA, AgenteB
from engines.csp_engine import (CONSUMO_POR_S, OCUPACAO_PISTA_S,
                                OCUPACAO_PORTAO_S)
from engines.logic_engine import avaliar_regras

INTERVALO_DECISAO_S = 1.8   # igual ao demo_timer do jogo
TEMPO_ATE_CONCLUIR_S = 21.0 # aterrar + táxi + portão + descolar
PASSO_S = 0.1


def carregar_layout():
    caminho = Path(__file__).resolve().parents[2] / "shared" / "airport_layout.json"
    return json.loads(caminho.read_text(encoding="utf-8"))


class Simulacao:
    def __init__(self, layout, agente, voos, clima=None, arestas_bloqueadas=()):
        self.layout, self.agente = layout, agente
        self.clima = clima or {}
        self.bloqueadas = list(arestas_bloqueadas)
        self.radar = [dict(v) for v in voos]
        self.pistas = {p["id"]: 0.0 for p in layout["runways"]}
        self.portoes = {g["id"]: 0.0 for g in layout["gates"]}
        self.em_operacao = []                 # [voo, segundos que faltam]
        self.tempo = 0.0
        self.proxima_decisao = INTERVALO_DECISAO_S
        self.score = 0
        self.seguranca = 100
        self.concluidos = self.desviados = 0
        self.log = []
        self.terminado = False
        self.falhou = False

    def estado(self):
        """O que o agente consegue perceber neste instante."""
        return {"voos": [v for v in self.radar if v.get("chega_em_s", 0) <= 0],
                "pistas_livres_em_s": dict(self.pistas),
                "portoes_livres_em_s": dict(self.portoes),
                "clima": self.clima,
                "codigo_clima": 3 if self.clima.get("vento_kmh", 0) > 45 else 0,
                "arestas_bloqueadas": self.bloqueadas}

    def avancar(self, dt):
        restante = dt
        while restante > 1e-9 and not self.terminado:
            self._passo(min(PASSO_S, restante))
            restante -= PASSO_S
        return self.snapshot()

    def _passo(self, dt):
        self.tempo += dt
        for recurso in (self.pistas, self.portoes):
            for chave in recurso:
                recurso[chave] = max(0.0, round(recurso[chave] - dt, 3))

        for voo in list(self.radar):
            if voo.get("chega_em_s", 0) > 0:          # ainda não chegou ao radar
                voo["chega_em_s"] -= dt
                continue
            voo["combustivel"] -= dt * CONSUMO_POR_S
            if voo["combustivel"] <= 0:
                self.radar.remove(voo)
                self.desviados += 1
                self.score -= 80
                self.seguranca = max(0, self.seguranca - 25)
                self.log.append(f"{self.tempo:5.1f}s DESVIADO {voo['id']}")

        for item in list(self.em_operacao):
            item[1] -= dt
            if item[1] <= 0:
                self.em_operacao.remove(item)
                self.concluidos += 1
                self.score += 50

        self.proxima_decisao -= dt
        if self.proxima_decisao <= 1e-9:
            self.proxima_decisao = INTERVALO_DECISAO_S
            self._decidir()

        if self.desviados >= 3 or self.seguranca <= 0:
            self.terminado = self.falhou = True
        elif not self.radar and not self.em_operacao:
            self.terminado = True
            if self.desviados == 0:
                self.score += 200

    def _decidir(self):
        accao = self.agente.decidir(self.estado())
        if not accao:
            return
        voo = next(v for v in self.radar if v["id"] == accao["voo"])
        slots = avaliar_regras({"clima": self.clima}, self.layout)["separacao_slots"]
        self.radar.remove(voo)
        self.pistas[accao["pista"]] = OCUPACAO_PISTA_S[slots]
        self.portoes[accao["portao"]] = OCUPACAO_PORTAO_S
        self.em_operacao.append([voo, TEMPO_ATE_CONCLUIR_S])
        self.score += 100
        self.log.append(f"{self.tempo:5.1f}s {voo['id']} -> {accao['pista']} / {accao['portao']}")

    def snapshot(self):
        return {"agente": self.agente.nome, "tempo_s": round(self.tempo, 1),
                "score": self.score, "seguranca": self.seguranca,
                "concluidos": self.concluidos, "desviados": self.desviados,
                "em_espera": len(self.radar), "terminado": self.terminado,
                "falhou": self.falhou, "log": self.log[-5:]}


def cenario(nivel, seed=None, intervalo_s=0.0):
    """Voos de teste parecidos com _seed_flights_for_level() do jogo."""
    rng = random.Random(seed if seed is not None else 100 + nivel * 37)
    total = {1: 7, 2: 11, 3: 14, 4: 16}[nivel]
    classes = ["S", "M"] if nivel == 1 else ["S", "S", "M", "L", "L", "M"]
    voos = []
    for i in range(total):
        prio = "Regular"
        fuel = rng.uniform(16, 26) if nivel == 1 else rng.uniform(10, 17.5)
        if nivel >= 2 and i % 5 == 2:
            prio, fuel = "Emergência", rng.uniform(8.5, 12.5)
        elif i % 3 == 1:
            prio, fuel = "VIP", rng.uniform(11, 16)
        voos.append({"id": f"V{i:02d}", "classe": classes[i % len(classes)],
                     "prioridade": prio, "combustivel": fuel,
                     "chega_em_s": i * intervalo_s})
    return voos


def duelo(voos, clima=None, layout=None, ml=None, limite_s=400):
    """Corre A e B com os mesmos voos e o mesmo clima."""
    layout = layout or carregar_layout()
    resultados = {}
    for agente in (AgenteA(layout, ml), AgenteB(layout)):
        sim = Simulacao(layout, agente, voos, clima)
        while not sim.terminado and sim.tempo < limite_s:
            sim.avancar(1.0)
        resultados[agente.nome] = sim.snapshot()
    return resultados


if __name__ == "__main__":
    TEMPESTADE = {"vento_kmh": 52, "chuva": "forte"}
    for intervalo in (0.0, 8.0):
        print(f"\nIntervalo entre chegadas: {intervalo:.0f} s")
        for nivel in (1, 2, 3, 4):
            r = duelo(cenario(nivel, intervalo_s=intervalo),
                      TEMPESTADE if nivel == 3 else None)
            print(f"  Nível {nivel}: " + " | ".join(
                f"{n}: {x['score']:5d} pts, {x['concluidos']:2d} ok, {x['desviados']} desv"
                for n, x in r.items()))
