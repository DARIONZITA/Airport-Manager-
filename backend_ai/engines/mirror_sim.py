"""Aeroporto espelhado sem gráficos (P2.8): IA rival e Modo Demonstração.

Aplica as mesmas regras de tempo e pontuação de scripts/main.gd.
Correr um duelo no terminal (na raiz):  python -m backend_ai.engines.mirror_sim
"""
import logging
import pickle
import random

from backend_ai.schemas import (WEATHER_WIND_KMH, MirrorAgentState,
                                MirrorAircraftSnapshot, MirrorStepRequest,
                                MirrorStepResponse)

from .agents_engine import AgenteA, AgenteB
from .csp_engine import CONSUMO_POR_S, OCUPACAO_PISTA_S, OCUPACAO_PORTAO_S
from .logic_engine import avaliar_regras, carregar_layout

INTERVALO_DECISAO_S = 1.8   # igual ao demo_timer do jogo
TEMPO_ATE_CONCLUIR_S = 21.0 # aterrar + táxi + portão + descolar
PASSO_S = 0.1
LIMITE_PONTUAL_MIN = 5.0    # igual a _advance_flight_phase() no main.gd
LOGGER = logging.getLogger(__name__)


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
        self.concluidos = self.desviados = self.pontuais = 0
        self.log = []
        self.esperas = []                      # segundos no radar até ser autorizado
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
                voo["entrou_s"] = self.tempo      # a espera conta desde a chegada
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
                atraso = item[0]["atraso_min"]
                if atraso <= LIMITE_PONTUAL_MIN:
                    self.pontuais += 1
                    self.score += 50
                else:
                    self.score = max(0, self.score - int(atraso) * 2)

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
        self.em_operacao.append([voo, TEMPO_ATE_CONCLUIR_S, accao["pista"], accao["portao"]])
        espera = self.tempo - voo.get("entrou_s", 0.0)
        voo["atraso_min"] = espera * 0.5       # 1 s = 0,5 min do jogo
        self.esperas.append(espera)
        self.score += 100
        self.log.append(f"{self.tempo:5.1f}s {voo['id']} -> {accao['pista']} / {accao['portao']}")

    def atraso_medio_min(self):
        """Espera média no radar, em minutos do jogo (1 s = 0,5 min)."""
        if not self.esperas:
            return 0.0
        return round(sum(self.esperas) / len(self.esperas) * 0.5, 2)

    def estado_api(self):
        posicao = {g["id"]: g["position"] for g in self.layout["gates"]}
        no_radar = self.estado()["voos"]
        avioes = [MirrorAircraftSnapshot(
            id=v["id"], classe=v["classe"], estado="radar", x=-125.0, z=0.0,
            combustivel_min=round(max(0.0, v["combustivel"]), 1)) for v in no_radar]
        avioes += [MirrorAircraftSnapshot(
            id=v["id"], classe=v["classe"], estado="em_operacao",
            x=posicao[portao][0], z=posicao[portao][2], runway=pista, gate=portao,
            combustivel_min=round(v["combustivel"], 1))
            for v, _, pista, portao in self.em_operacao]
        return MirrorAgentState(
            score=self.score, atraso_medio=self.atraso_medio_min(),
            seguranca=self.seguranca, conflitos=0,  # os agentes nunca violam regras
            avioes_no_radar=len(no_radar),
            portoes_ocupados=[g for g, t in self.portoes.items() if t > 0],
            pistas_ocupadas=[p for p, t in self.pistas.items() if t > 0],
            avioes=avioes)

    def snapshot(self):
        return {"agente": self.agente.nome, "tempo_s": round(self.tempo, 1),
                "score": self.score, "seguranca": self.seguranca,
                "concluidos": self.concluidos, "desviados": self.desviados,
                "atraso_medio": self.atraso_medio_min(),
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


_duelos = {}   # seed -> {"tick", "nivel", "A", "B"}


def step(request: MirrorStepRequest) -> MirrorStepResponse:
    """Chamada por POST /api/mirror/step. `tick` = segundos de jogo desde o início do nível."""
    duelo_actual = _duelos.get(request.seed)
    if (duelo_actual is None or request.tick == 0 or request.tick < duelo_actual["tick"]
            or request.level != duelo_actual["nivel"]):
        layout = carregar_layout()
        try:
            from .ml_engine import obter_engine
            ml = obter_engine()   # partilhado: carregar os modelos demora mais de 1 s
        except (ImportError, OSError, pickle.UnpicklingError, TypeError, ValueError) as exc:
            LOGGER.warning("Duelo espelhado sem ML: não foi possível carregar o modelo: %s", exc)
            ml = None
        duelo_actual = {"tick": 0, "nivel": request.level, "vistos": set(),
                        "A": Simulacao(layout, AgenteA(layout, ml), []),
                        "B": Simulacao(layout, AgenteB(layout), [])}
        _duelos[request.seed] = duelo_actual

    tempestade = request.weather == 3 or bool(request.storm_active)
    vento = request.wind_kmh
    if vento is None:
        vento = WEATHER_WIND_KMH[3 if tempestade else request.weather]
    decorrido = min(request.tick - duelo_actual["tick"], 30)
    duelo_actual["tick"] = request.tick

    # Se o jogo repetir um pedido (timeout), os mesmos voos não entram duas vezes.
    novos = [f for f in request.new_flights if f.id not in duelo_actual["vistos"]]
    duelo_actual["vistos"].update(f.id for f in novos)

    registo = []
    for nome in ("A", "B"):
        sim = duelo_actual[nome]
        sim.clima = {"vento_kmh": vento, "chuva": "forte" if tempestade else "nenhuma"}
        for f in novos:
            sim.radar.append({"id": f.id, "classe": f.classe, "prioridade": f.prioridade,
                              "combustivel": f.combustivel_min, "entrou_s": sim.tempo,
                              "chega_em_s": f.chega_em_s})
        if novos:
            sim.terminado = sim.falhou
        antes = len(sim.log)
        if decorrido and (sim.radar or sim.em_operacao):
            sim.avancar(decorrido)
        registo += [f"{nome}: {linha}" for linha in sim.log[antes:]]

    a, b = duelo_actual["A"].estado_api(), duelo_actual["B"].estado_api()
    rival = b if request.demo_mode else a
    etiqueta = "Agente B" if request.demo_mode else "IA Rival"
    return MirrorStepResponse(
        tick=request.tick, seed=request.seed, ai_score=rival.score,
        ai_score_label=f"{etiqueta}: {rival.score}", agente_a=a, agente_b=b,
        decisions_log=registo)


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
