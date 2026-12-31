# Backend de IA — *Airport Manager 3D*

Servidor local em **Python + FastAPI** responsável pelos motores de Inteligência Artificial do jogo (Pesquisa em Grafos, CSP, Regras Lógicas, Machine Learning e Duelo Espelhado), comunicando com o cliente **Godot 4** via HTTP/JSON em `http://127.0.0.1:8000`.

---

## 1. Estrutura da Pasta

```text
backend_ai/
├── main.py                  # Servidor FastAPI, rotas REST e CORS
├── schemas.py               # Contratos Pydantic (validação de entrada/saída)
├── requirements-ml.txt      # Dependências de ML (scikit-learn, pandas, joblib)
├── engines/
│   ├── search_engine/       # NetworkX: BFS, DFS, Dijkstra, Greedy, Weighted A*
│   ├── ml_engine.py         # Inferência de atrasos (.joblib) e adaptação de dificuldade
│   ├── ml_service.py        # Adapter entre schemas.py e ml_engine.py
│   ├── csp_engine.py        # OR-Tools CP-SAT (escalonamento sem conflitos) [stub P2]
│   ├── logic_engine.py      # Forward Chaining (Regras R1–R6) [stub P2]
│   └── mirror_sim.py        # Simulador headless do Duelo Espelhado [stub P2]
├── training/
│   ├── generate_dataset.py  # Gera data/voos_historico.csv
│   └── train_models.py      # Treina DecisionTree + RandomForest e grava .joblib
├── models/
│   ├── delay_clf.joblib     # Classificador de risco (Baixo / Medio / Alto)
│   └── delay_reg.joblib     # Regressor de atraso estimado (minutos)
├── data/
│   ├── voos_historico.csv   # Dataset histórico sintético
│   └── ml_metrics.json      # Métricas de treino/teste para o painel F1
└── tests/
    ├── test_ml_engine.py    # Testes unitários do motor de ML e adaptação
    └── test_ml.py           # Testes do pipeline de treino
```

---

## 2. Pré-requisitos e Instalação

Recomenda-se **Python 3.15** (ou 3.11+ compatível com as versões dos `.joblib`).

```powershell
# Na raiz do projecto (airplane-manager/)
py -3.15 -m pip install fastapi uvicorn pydantic networkx ortools
py -3.15 -m pip install -r backend_ai/requirements-ml.txt
```

*(Opcional, se quiser correr `training/train_models.py` ou `tests/test_ml.py` com gráficos:)*
```powershell
py -3.15 -m pip install matplotlib
```

---

## 3. Como Executar o Servidor

Sempre a partir da **raiz do projecto** (`airplane-manager/`):

```powershell
py -3.15 -m uvicorn backend_ai.main:app --host 127.0.0.1 --port 8000 --reload
```

Depois de arrancar:
- **Health check:** http://127.0.0.1:8000/health
- **Documentação interactiva (Swagger /docs):** http://127.0.0.1:8000/docs

Com o servidor a correr, basta abrir `Main.tscn` no **Godot 4** e executar o jogo — o `BackendClient` liga-se automaticamente a `http://127.0.0.1:8000` (e entra em *fallback* local se o servidor estiver desligado).

---

## 4. Endpoints Disponíveis

| Endpoint | Método | Motor | Estado |
| :--- | :---: | :--- | :--- |
| `/health` | `GET` | Infraestrutura | Activo |
| `/api/taxi-route` | `POST` | `search_engine` (`NetworkX`: BFS, DFS, Dijkstra, Greedy, A*) | Activo |
| `/api/predict-delay` | `POST` | `ml_engine` (`DecisionTreeClassifier` + `RandomForestRegressor`) | Activo |
| `/api/adapt-difficulty` | `POST` | `ml_engine` (`adaptar_dificuldade`) | Activo |
| `/api/ml-metrics` | `GET` | `ml_engine` (`data/ml_metrics.json`) | Activo |
| `/api/schedule` | `POST` | `csp_engine` (`OR-Tools CP-SAT`) | *Stub (501)* — Pessoa 2 |
| `/api/evaluate-rules` | `POST` | `logic_engine` (`R1`–`R6`) | *Stub (501)* — Pessoa 2 |
| `/api/mirror/step` | `POST` | `mirror_sim` (Duelo Espelhado) | *Stub (501)* — Pessoa 2 |

---

## 5. Testes e Re-treino dos Modelos ML

```powershell
# Correr testes do motor de ML e adaptação
py -3.15 -m unittest backend_ai.tests.test_ml_engine -v

# Gerar novamente o dataset e re-treinar os modelos (requer matplotlib)
py -3.15 backend_ai/training/generate_dataset.py
py -3.15 backend_ai/training/train_models.py
```
