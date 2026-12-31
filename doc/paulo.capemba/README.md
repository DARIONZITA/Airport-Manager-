# Trabalho de paulo.capemba (Pessoa 3)

Aprendizagem automática, adaptação da dificuldade, testes e gráficos do relatório.
Cada funcionalidade tem aqui um documento com o que faz, como correr e o que afecta os outros.

| Tarefa | Estado | Documento |
|---|---|---|
| Guia de estudo (IA, jogo e projecto, a partir do zero) | Feito | [GUIA-DE-ESTUDO.md](GUIA-DE-ESTUDO.md) |
| Requisitos e instalação | Feito | [requisitos.md](requisitos.md) |
| P3.1 Dataset de voos | Feito | [P3.1-dataset.md](P3.1-dataset.md) |
| P3.2 Treino dos modelos | Feito | [P3.2-treino-modelos.md](P3.2-treino-modelos.md) |
| P3.3 `/api/predict-delay` | Feito | [P3.3-a-P3.5-ml-engine.md](P3.3-a-P3.5-ml-engine.md) |
| P3.4 `/api/adapt-difficulty` | Feito | [P3.3-a-P3.5-ml-engine.md](P3.3-a-P3.5-ml-engine.md) |
| P3.5 `/api/ml-metrics` no F1 | Feito | [P3.3-a-P3.5-ml-engine.md](P3.3-a-P3.5-ml-engine.md) |
| P3.6 `evaluate_agents.py` | Feito | [P3.6-P3.7-avaliacao.md](P3.6-P3.7-avaliacao.md) |
| P3.7 Gráficos e registos de partidas | Feito | [P3.6-P3.7-avaliacao.md](P3.6-P3.7-avaliacao.md) |
| Manual de utilizador | Feito | [MANUAL_UTILIZADOR.md](../../docs_relatorio/MANUAL_UTILIZADOR.md) |
| Alterações em ficheiros da equipa | Feito | [ALTERACOES-FICHEIROS-DA-EQUIPA.md](ALTERACOES-FICHEIROS-DA-EQUIPA.md) |

## O que preciso dos outros

- **Pessoa 2:** resolver o conflito de `feat/paulo.kelvin` com a `main` em `scripts/main.gd`. O `p2_bridge.gd` só envia ao rival os voos que já estão no radar no início. Com chegadas espaçadas tem de enviar todos, com `chega_em_s` e `fuel_inicial`, como faz `_request_mirror_step()`.
- **Pessoas 1 e 2:** decidir qual das duas ligações ao rival fica (a do `main.gd` ou a do `p2_bridge.gd`).

## O que os outros podem usar já

- `backend_ai/engines/ml_engine.py`: previsão de atrasos, adaptação e métricas, prontas para o servidor.
- `backend_ai/models/*.joblib`: os dois modelos treinados.
- `backend_ai/data/ml_metrics.json`: as métricas para o separador "Modelo ML" do F1.
- `docs_relatorio/`: gráficos para o relatório.
