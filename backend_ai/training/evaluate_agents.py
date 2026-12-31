"""P3.6 e P3.7 - Compara os agentes e os algoritmos de pesquisa, sem abrir o jogo.

Uso (na raiz do projecto):
    backend_ai/.venv/Scripts/python backend_ai/training/evaluate_agents.py
"""
import argparse
import re
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # grava PNG sem abrir janelas
import matplotlib.pyplot as plt
import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
from backend_ai.engines.search_engine import ALGORITHMS, build_request_graph
from backend_ai.schemas import TaxiRouteRequest

DOCS = RAIZ / "docs_relatorio"
LOGS = RAIZ / "backend_ai" / "data" / "match_logs"
TEMPESTADE = {"vento_kmh": 52, "chuva": "forte"}
PORTOES = ["G1", "G2", "G3", "G4", "G5", "G6"]
PESOS = [0.0, 0.5, 1.0, 1.5, 2.0, 3.0]
CORES = {"A": "#257de0", "B": "#f47230"}
TINTA, TINTA_2, GRELHA = "#191919", "#666666", "#e7e7e7"


def intervalos_do_jogo():
    """Lê os segundos entre chegadas do main.gd, para avaliar o jogo como ele está."""
    codigo = (RAIZ / "scripts" / "main.gd").read_text(encoding="utf-8")
    linha = re.search(r"INTERVALO_CHEGADAS_S: Dictionary = \{(.+?)\}", codigo).group(1)
    return {int(n): float(s) for n, s in re.findall(r"(\d+): ([\d.]+)", linha)}


def uma_partida(tarefa):
    """A, A sem ML e B com exactamente os mesmos voos."""
    from backend_ai.engines import mirror_sim as ms
    from backend_ai.engines.ml_engine import obter_engine

    nivel, seed, intervalo = tarefa
    layout = ms.carregar_layout()
    agentes = {"A": ms.AgenteA(layout, obter_engine()), "A sem ML": ms.AgenteA(layout),
               "B": ms.AgenteB(layout)}
    linhas = []
    for nome, agente in agentes.items():
        voos = ms.cenario(nivel, seed, intervalo)
        total = len(voos)
        sim = ms.Simulacao(layout, agente, voos,
                           TEMPESTADE if nivel == 3 else None)
        while not sim.terminado and sim.tempo < 400:
            sim.avancar(1.0)
        linhas.append({"nivel": nivel, "seed": seed, "agente": nome, "pontos": sim.score,
                       "concluidos": sim.concluidos, "desviados": sim.desviados,
                       "pontualidade_pct": round(100 * sim.pontuais / total, 1),
                       "atraso_medio_min": sim.atraso_medio_min(),
                       "seguranca": sim.seguranca, "passou": not sim.falhou})
    return linhas


def avaliar_agentes(seeds, processos):
    intervalos = intervalos_do_jogo()
    tarefas = [(n, s, i) for n, i in intervalos.items() for s in range(1, seeds + 1)]
    with ProcessPoolExecutor(processos) as ex:
        return pd.DataFrame([linha for r in ex.map(uma_partida, tarefas) for linha in r])


def resumir_agentes(df):
    r = df.groupby(["nivel", "agente"]).agg(
        pontos=("pontos", "mean"), pontos_dp=("pontos", "std"),
        pontualidade_pct=("pontualidade_pct", "mean"),
        atraso_medio_min=("atraso_medio_min", "mean"),
        desviados=("desviados", "mean"), passou_pct=("passou", "mean"))
    r["passou_pct"] *= 100
    return r.round(2).reset_index()


def avaliar_pesquisa(repeticoes=30):
    """Todas as rotas pista -> portão, com e sem cada troço bloqueado (48 casos)."""
    variantes = [(a, a, 1.0) for a in ALGORITHMS] + [(f"A* w={w}", "A*", w) for w in PESOS]
    linhas = []
    for origem in ("R09_E", "R27_E"):
        for destino in PORTOES:
            for bloqueio in ("", "center", "east", "west"):
                g = build_request_graph(TaxiRouteRequest(
                    origin=origem, destination=destino,
                    blocked_segments=[bloqueio] if bloqueio else []))
                inicio, fim = g.graph["origin"], g.graph["destination"]
                optimo = ALGORITHMS["Dijkstra"](g, inicio, fim)["cost"]
                for nome, algoritmo, w in variantes:
                    tempos = []
                    for _ in range(repeticoes):
                        t = time.perf_counter()
                        r = ALGORITHMS[algoritmo](g, inicio, fim, weight=w)
                        tempos.append((time.perf_counter() - t) * 1000)
                    linhas.append({"origem": origem, "destino": destino,
                                   "bloqueio": bloqueio or "nenhum", "variante": nome,
                                   "encontrou": r["found"], "nos": r["nodes_expanded"],
                                   "custo": r["cost"],
                                   "excesso_pct": (r["cost"] / optimo - 1) * 100,
                                   "ms": statistics.median(tempos)})
    return pd.DataFrame(linhas)


def resumir_pesquisa(df):
    r = df.groupby("variante", sort=False).agg(
        casos=("nos", "size"), encontrou=("encontrou", "sum"), nos=("nos", "mean"),
        excesso_pct=("excesso_pct", "mean"),
        optimas_pct=("excesso_pct", lambda e: (e < 1e-6).mean() * 100), ms=("ms", "mean"))
    return r.round({"nos": 1, "excesso_pct": 1, "optimas_pct": 0, "ms": 4}).reset_index()


def _limpar(ax, titulo):
    ax.set_title(titulo, loc="left", color=TINTA, fontsize=11)
    ax.tick_params(length=0, colors=TINTA_2)
    ax.spines[:].set_visible(False)


def grafico_agentes(resumo, seeds, destino):
    paineis = [("pontos", "Pontuação média", "{:.0f}"),
               ("desviados", "Voos desviados por partida", "{:.1f}"),
               ("pontualidade_pct", "Voos pontuais (%)", "{:.0f}")]
    niveis = sorted(resumo["nivel"].unique())
    fig, eixos = plt.subplots(1, 3, figsize=(14, 4.2))
    for ax, (col, titulo, fmt) in zip(eixos, paineis):
        for k, agente in enumerate("AB"):
            v = resumo[resumo["agente"] == agente].set_index("nivel")[col]
            barras = ax.bar([i + (k - 0.5) * 0.38 for i in range(len(niveis))],
                            [v[n] for n in niveis], width=0.34, color=CORES[agente],
                            label=f"Agente {agente}")
            ax.bar_label(barras, labels=[fmt.format(v[n]) for n in niveis], padding=3,
                         color=TINTA, fontsize=9)
        _limpar(ax, titulo)
        ax.set_xticks(range(len(niveis)), [f"Nível {n}" for n in niveis])
        ax.set_yticks([])
        ax.axhline(0, color=GRELHA, linewidth=1)
        ax.margins(y=0.12)
    fig.legend(*eixos[0].get_legend_handles_labels(), loc="upper right", ncols=2, frameon=False)
    fig.suptitle(f"Agente A (optimizado) e Agente B (básico): {seeds} partidas por nível",
                 x=0.01, ha="left", color=TINTA)
    fig.tight_layout()
    fig.savefig(destino, dpi=150, bbox_inches="tight")
    plt.close(fig)


def grafico_pesquisa(resumo, destino):
    fig, eixos = plt.subplots(1, 3, figsize=(14, 3.6))
    r = resumo[resumo["variante"].isin(ALGORITHMS)].iloc[::-1]
    for ax, (col, titulo, fmt) in zip(eixos, [
            ("nos", "Nós expandidos (média)", "{:.1f}"),
            ("excesso_pct", "Rota mais longa do que a óptima (%)", "{:.1f}"),
            ("ms", "Tempo de cálculo (ms)", "{:.3f}")]):
        barras = ax.barh(r["variante"], r[col], height=0.55, color=CORES["A"])
        ax.bar_label(barras, labels=[fmt.format(v) for v in r[col]], padding=4, color=TINTA)
        _limpar(ax, titulo)
        ax.set_xticks([])
        ax.margins(x=0.15)
    fig.suptitle("Algoritmos de pesquisa: média de 48 rotas no mapa do jogo",
                 x=0.01, ha="left", color=TINTA)
    fig.tight_layout()
    fig.savefig(destino, dpi=150, bbox_inches="tight")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seeds", type=int, default=30, help="partidas por nível")
    ap.add_argument("--processos", type=int, default=6)
    args = ap.parse_args()
    LOGS.mkdir(parents=True, exist_ok=True)

    # A pesquisa vai primeiro e sozinha, para os tempos não serem perturbados.
    pesquisa = avaliar_pesquisa()
    rp = resumir_pesquisa(pesquisa)
    print(rp.to_string(index=False), "\n")
    agentes = avaliar_agentes(args.seeds, args.processos)
    ra = resumir_agentes(agentes)
    print(ra.to_string(index=False))

    csv = {"index": False, "lineterminator": "\n"}
    pesquisa.round(4).to_csv(LOGS / "avaliacao_pesquisa.csv", **csv)
    agentes.to_csv(LOGS / "avaliacao_agentes.csv", **csv)
    rp.to_csv(DOCS / "tabela_pesquisa.csv", **csv)
    ra.to_csv(DOCS / "tabela_agentes.csv", **csv)
    grafico_pesquisa(rp, DOCS / "comparacao_pesquisa.png")
    grafico_agentes(ra, args.seeds, DOCS / "comparacao_agentes.png")


if __name__ == "__main__":
    main()
