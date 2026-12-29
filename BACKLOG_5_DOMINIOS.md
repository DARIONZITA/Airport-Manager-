# Backlog dos 5 Domínios de IA — *Airport Manager 3D* (Equipa de 3 Pessoas)

Este documento organiza o trabalho de implementação do **Backend de IA (`backend_ai/` em Python + FastAPI)** e a sua ligação ao **Frontend (`scripts/main.gd` no Godot 4)**, que já tem a interface, o cenário 3D e os 4 separadores do painel `F1` prontos para receber os dados reais.

---

## Divisão Equilibrada pela Equipa (3 Pessoas)

| Membro | Domínios / Módulos sob Responsabilidade | Peso na Grelha (PDF) | Ficheiros Principais |
| :--- | :--- | :---: | :--- |
| **Pessoa 1** | **Algoritmos de Pesquisa (`NetworkX`)** + **Servidor `FastAPI` (`main.py`)** + **Cliente HTTP no Godot (`APIClient`)** | **15 val.** + Infraestrutura | `backend_ai/main.py`, `backend_ai/schemas.py`, `backend_ai/engines/search_engine.py`, `scripts/main.gd` (ligação HTTP) |
| **Pessoa 2** | **CSP (`OR-Tools CP-SAT`)** + **Agentes Lógicos (`R1`–`R6`)** + **Agentes Inteligentes & Duelo Espelhado** | **15 + 15 + 10 = 40 val.** | `backend_ai/engines/csp_engine.py`, `backend_ai/engines/logic_engine.py`, `backend_ai/engines/agents_engine.py`, `backend_ai/engines/mirror_sim.py` |
| **Pessoa 3** | **Aprendizagem Automática (`Scikit-learn`)** + **Adaptação de Dificuldade** + **Testes, Métricas e Gráficos do Relatório** | **20 + 10 = 30 val.** | `backend_ai/training/generate_dataset.py`, `backend_ai/training/train_models.py`, `backend_ai/engines/ml_engine.py`, `backend_ai/training/evaluate_agents.py` |

> [!NOTE]
> Os restantes **10 val. (Criatividade)** + **10 val. (Funcionamento, Jogabilidade e Interface)** já estão garantidos no cliente Godot 4 (`scripts/main.gd` + `shared/airport_layout.json`).

---

## Setup Inicial Comum (Fazer em Conjunto no Início)

- [ ] Criar a pasta `backend_ai/` com ambiente virtual Python 3.11+ (`.venv`).
- [ ] Criar `backend_ai/requirements.txt` com: `fastapi`, `uvicorn`, `pydantic`, `networkx`, `ortools`, `scikit-learn`, `pandas`, `joblib`, `matplotlib`.
- [ ] Confirmar que `shared/airport_layout.json` é lido correctamente pelo Python para pistas (`RWY-09L`, `RWY-27R`), portões (`G1`–`G6`) e `taxiway_z = 11.0`.
- [ ] Criar `run_windows.bat` para arrancar o `uvicorn main:app --host 127.0.0.1 --port 8000` e abrir o jogo com 1 clique.

---

## Backlog — Pessoa 1: Pesquisa (`NetworkX`) + API FastAPI + Ligação Godot

**Objectivo na defesa (Desafio 3):** Alterar o algoritmo (`BFS`, `DFS`, `Dijkstra`, `Greedy`, `A*`) e o peso heurístico `w` (`0.0` a `3.0`) no painel `F1 > Pesquisa` e ver a rota 3D, nós expandidos e tempo de cálculo mudarem ao vivo.

### Backend (`backend_ai/`)
- [ ] **P1.1** — Criar `backend_ai/schemas.py` com modelos Pydantic para os pedidos/respostas (`/api/taxi-route`, `/api/schedule`, `/api/evaluate-rules`, `/api/predict-delay`, `/api/mirror/step`, `/api/adapt-difficulty`).
- [ ] **P1.2** — Criar `backend_ai/main.py` com `FastAPI`, CORS activado e rota `GET /health`.
- [ ] **P1.3** — Em `backend_ai/engines/search_engine.py`, construir o grafo `NetworkX` das *taxiways* a partir de `shared/airport_layout.json` (nós de pista, cruzamentos `TWY_A`..`TWY_D`, portões `G1`..`G6` e coordenadas `(x, z)`).
- [ ] **P1.4** — Implementar os 5 algoritmos com contagem exacta de **nós expandidos**, **custo total** e **tempo em ms**:
  - [ ] `BFS` (Breadth-First Search)
  - [ ] `DFS` (Depth-First Search)
  - [ ] `Dijkstra` (Uniform Cost Search, usando peso das arestas = distância + tráfego + clima)
  - [ ] `Greedy Best-First` (usa apenas heurística Euclidiana $h(n)$)
  - [ ] `Weighted A*` ($f(n) = g(n) + w \cdot h(n)$ com $w$ configurável de `0.0` a `3.0`)
- [ ] **P1.5** — Expor `POST /api/taxi-route` em `main.py` recebendo `{origin, destination, algorithm, weight, blocked_edges, weather}`.

### Ligação Godot (`scripts/main.gd`)
- [ ] **P1.6** — Instanciar um pequeno pool de nós `HTTPRequest` em `main.gd` (um para rotas, um para CSP/regras, um para ML/mirror) com *timeout* de 2.5s e *fallback* local se o servidor estiver desligado.
- [ ] **P1.7** — Ligar `_on_f1_search_changed` e `_on_f1_weight_changed` a `POST /api/taxi-route`, actualizar `f1_search_stats` com os valores reais e redesenhar `_draw_taxi_route()` com a lista de coordenadas `(x, z)` devolvida pelo Python.

---

## Backlog — Pessoa 2: CSP (`OR-Tools`) + Agentes Lógicos + Agente Torre / Duelo

**Objectivo na defesa (Desafios 1, 2, 4 e 6):** Jogar contra o Agente IA (e correr o Modo Demonstração `Agente A` vs `Agente B`), ligar/desligar restrições CSP no `F1`, forçar tempestade para disparar a regra `R1` e responder ao botão **"Porquê esta decisão?"**.

### Motor CSP (`backend_ai/engines/csp_engine.py`)
- [ ] **P2.1** — Criar modelo `OR-Tools CP-SAT` com variáveis para cada voo: `runway[i]`, `gate[i]`, `slot_in[i]` e intervalos temporais.
- [ ] **P2.2** — Implementar restrições duras controláveis por *flags* vindas do `F1`:
  - [ ] `NoOverlap` por portão (`G1`–`G6`)
  - [ ] Separação mínima na mesma pista (`2 slots` normal, `3 slots` sob chuva/tempestade) — ligada ao checkbox `csp_enforce_separation`
  - [ ] Compatibilidade de classe (`L` só `RWY-09L`/`G1–G2`; `M` só `G1–G4`) — ligada ao checkbox `csp_enforce_class`
  - [ ] Exclusão de pistas interditadas (ex.: `RWY-27R` em tempestade)
- [ ] **P2.3** — Função objectivo: minimizar atraso ponderado por prioridade (`Emergência` > `VIP` > `Regular`) + distância de táxi.
- [ ] **P2.4** — Expor `POST /api/schedule` devolvendo `{assignments, status (OPTIMAL/FEASIBLE/INFEASIBLE), conflicts, solve_ms}` e ligar ao botão **"Reorganizar IA (CSP)"** no `F1`.

### Motor Lógico (`backend_ai/engines/logic_engine.py`)
- [ ] **P2.5** — Implementar motor *Forward Chaining* com factos e regras `R1`–`R6`:
  - [ ] `R1`: `vento_kmh > 45` e pista exposta $\rightarrow$ interditar `RWY-27R`
  - [ ] `R2`: `chuva == forte` ou `visibilidade < 1000` $\rightarrow$ `separacao_pista = 3`
  - [ ] `R3`: `combustivel_min < 15` $\rightarrow$ `prioridade = CRITICA`
  - [ ] `R4`: `classe == L` e `comprimento < 2500` $\rightarrow$ bloquear `RWY-27R`
  - [ ] `R5`: `avioes_no_segmento >= 2` $\rightarrow$ penalizar aresta `+50`
  - [ ] `R6`: `atraso_ML > 20` e portão ocupado $\rightarrow$ disparar reorganização CSP
- [ ] **P2.6** — Expor `POST /api/evaluate-rules` devolvendo factos derivados, regras disparadas e **cadeia de prova textual** para alimentar o botão **"Porquê esta decisão?"** no `F1 > Agente & Prova`.

### Agentes & Duelo Espelhado (`agents_engine.py` + `mirror_sim.py`)
- [ ] **P2.7** — Implementar **Agente A (Optimizado)** (`OR-Tools` + `A*` + Regras + ML) e **Agente B (Básico/Guloso)** (primeiro portão livre + `Greedy`/`BFS`, sem ML).
- [ ] **P2.8** — Criar `mirror_sim.py` e endpoint `POST /api/mirror/step` para correr o adversário (ou o duelo `Agente A` vs `Agente B` no Modo Demonstração) com a mesma *seed* de voos do Godot e devolver o placar comparativo real para a barra superior (`ai_score_label`).

---

## Backlog — Pessoa 3: Aprendizagem Automática (`Scikit-learn`) + Adaptação + Avaliação

**Objectivo na defesa (Desafio 5):** Mostrar como o modelo foi treinado/configurado (`voos_historico.csv`, hiperparâmetros, `Accuracy`, `F1-Score`, `MAE`, matriz de confusão e imagem da árvore de decisão) e provar que o jogo adapta a dificuldade ao jogador.

### Dataset e Treino (`backend_ai/training/`)
- [ ] **P3.1** — Criar `generate_dataset.py` para gerar `backend_ai/data/voos_historico.csv` (3 000 a 5 000 voos sintéticos realistas com `hora_dia`, `classe_aeronave`, `codigo_clima`, `vento_kmh`, `ocupacao_pistas`, `ocupacao_portoes`, `atraso_voo_anterior`, `risco_atraso` e `atraso_min`).
- [ ] **P3.2** — Criar `train_models.py` com divisão **80/20 treino/teste**:
  - [ ] Treinar `DecisionTreeClassifier` (`max_depth` controlado) para classificar risco (`Baixo` / `Médio` / `Alto`) e guardar `models/delay_clf.joblib`.
  - [ ] Treinar `RandomForestRegressor` para prever `atraso_estimado_min` e guardar `models/delay_reg.joblib`.
  - [ ] Exportar `data/ml_metrics.json` (`accuracy`, `f1_score`, `mae`, `confusion_matrix`, `feature_importances`, hiperparâmetros) e guardar PNG da árvore de decisão e gráficos em `docs_relatorio/`.

### Inferência e Adaptação (`backend_ai/engines/ml_engine.py`)
- [ ] **P3.3** — Carregar `.joblib` no arranque e expor `POST /api/predict-delay` (ligado ao cartão do voo no Godot para mostrar risco real e minutos estimados).
- [ ] **P3.4** — Implementar `POST /api/adapt-difficulty`: recebe `{pontualidade, conflitos, score_delta}` do fim do turno, classifica o jogador em **Iniciante**, **Intermédio** ou **Avançado**, e devolve parâmetros ajustados para o nível seguinte (frequência de voos, probabilidade de tempestade, combustível inicial).
- [ ] **P3.5** — Expor `GET /api/ml-metrics` e ligar ao separador `F1 > Modelo ML` no Godot (`f1_ml_label`) para exibir as métricas ao vivo durante a defesa.

### Testes e Gráficos para o Relatório (`evaluate_agents.py`)
- [ ] **P3.6** — Criar `evaluate_agents.py` para correr **30 seeds automáticas em modo headless** comparando:
  - [ ] `Agente A (Optimizado)` vs `Agente B (Básico)` (Pontuação, Atraso Médio, Conflitos).
  - [ ] `BFS` vs `DFS` vs `Dijkstra` vs `Greedy` vs `A*` (Nós expandidos e Tempo em ms).
- [ ] **P3.7** — Exportar tabelas e gráficos PNG para `docs_relatorio/` e registar logs de partida em `backend_ai/data/match_logs/`.

---

## Checklist Final Pré-Defesa (Todos os 6 Desafios do Enunciado)

- [ ] **1. Jogar contra o sistema:** Modo Jogador vs IA com placar real ligado a `/api/mirror/step` + Modo Demonstração (`Agente A` vs `Agente B`).
- [ ] **2. Como o agente escolhe acções:** Separador `F1 > Agente & Prova` actualizado em tempo real.
- [ ] **3. Alterar parâmetro de pesquisa:** Trocar algoritmo e *slider* `w` em `F1 > Pesquisa` e ver rota 3D + nós expandidos mudarem.
- [ ] **4. Demonstrar restrição / regra lógica:** Ligar/desligar checkboxes em `F1 > CSP & Regras` + botão `Forçar Tempestade (R1)`.
- [ ] **5. Mostrar treino e configuração de ML:** Separador `F1 > Modelo ML` + gráficos/árvore em `docs_relatorio/`.
- [ ] **6. Explicar uma decisão:** Botão **"Porquê esta decisão?"** exibindo a cadeia completa (`Regra -> CSP -> A*`).
