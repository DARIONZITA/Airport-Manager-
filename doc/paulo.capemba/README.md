# Trabalho de paulo.capemba (Pessoa 3)

Aprendizagem automática, adaptação da dificuldade, testes e gráficos do relatório.
Cada funcionalidade tem aqui um documento com o que faz, como correr e o que afecta os outros.

| Tarefa | Estado | Documento |
|---|---|---|
| Guia de estudo (IA, jogo e projecto, a partir do zero) | Feito | [GUIA-DE-ESTUDO.md](GUIA-DE-ESTUDO.md) |
| Requisitos e instalação | Feito | [requisitos.md](requisitos.md) |
| P3.1 Dataset de voos | Feito | [P3.1-dataset.md](P3.1-dataset.md) |
| P3.2 Treino dos modelos | Feito | [P3.2-treino-modelos.md](P3.2-treino-modelos.md) |
| P3.3 `/api/predict-delay` | Python feito, falta ligar ao jogo | [P3.3-a-P3.5-ml-engine.md](P3.3-a-P3.5-ml-engine.md) |
| P3.4 `/api/adapt-difficulty` | Python feito, falta ligar ao jogo | [P3.3-a-P3.5-ml-engine.md](P3.3-a-P3.5-ml-engine.md) |
| P3.5 `/api/ml-metrics` no F1 | Python feito, falta ligar ao jogo | [P3.3-a-P3.5-ml-engine.md](P3.3-a-P3.5-ml-engine.md) |
| P3.6 `evaluate_agents.py` | Por fazer | |
| P3.7 Gráficos e registos de partidas | Por fazer | |

## O que preciso dos outros

- **Pessoa 1:** `backend_ai/main.py` (FastAPI) para ligar os endpoints P3.3 a P3.5, e os 5 algoritmos de pesquisa para P3.6.
- **Pessoa 2:** Agentes A e B e `mirror_sim.py` para P3.6.
- **Todos:** usar a mesma versão do Python (ver [requisitos.md](requisitos.md)).
- **Jogo (`scripts/main.gd`):** ainda não mede atrasos. `delayed_count` nunca aumenta e todo o voo concluído conta como pontual. A adaptação (P3.4) precisa desse valor.

## O que os outros podem usar já

- `backend_ai/engines/ml_engine.py`: previsão de atrasos, adaptação e métricas, prontas para o servidor.
- `backend_ai/models/*.joblib`: os dois modelos treinados.
- `backend_ai/data/ml_metrics.json`: as métricas para o separador "Modelo ML" do F1.
- `docs_relatorio/`: gráficos para o relatório.
