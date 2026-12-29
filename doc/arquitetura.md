A estrutura mais sólida, simples de manter e à prova de falhas para a defesa é uma **arquitectura cliente-servidor local de duas camadas**: um cliente visual em **Godot 4** e um **único backend modular em Python (`FastAPI`)** a correr na mesma máquina, sem Docker nem bases de dados pesadas para configurar.

## 1. Arquitectura Geral do Sistema

Em vez de espalhar vários servidores, tudo comunica via HTTP/REST (JSON) em `[http://127.0.0.1:8000](http://127.0.0.1:8000)`, o que permite ainda abrir o painel automático `/docs` do FastAPI no browser para testar e mostrar os algoritmos ao professor em separado, caso necessário.

```text
+-----------------------------------------------------------------------+
|  FRONTEND / MOTOR DE JOGO (Godot 4 - GDScript, Desktop Windows/Linux) |
|  - Ambiente 3D low-poly (@lowpoly_tatico_nocturno) & animações        |
|  - Câmara isométrica, ciclo dia/noite, efeitos tácticos (rotas/zonas) |
|  - HUD, Lista de Voos, Painel de Defesa (F1) e Relógio da Simulação   |
|  - Estado visual local + APIClient (pool de nós HTTPRequest)          |
+----------------------------------+------------------------------------+
                                   |  HTTP / JSON  (localhost:8000)
                                   v
+-----------------------------------------------------------------------+
|  BACKEND DE IA (Python 3.11+ / FastAPI + Uvicorn)                     |
|  - main.py (rotas REST + CORS + /docs)                                |
|  - Motor de Agentes    -> Torre, Agente A (Opt.), Agente B (Básico)   |
|  - Motor de Pesquisa   -> NetworkX (BFS, DFS, Dijkstra, Greedy, A*)   |
|  - Motor CSP           -> Google OR-Tools (CP-SAT)                    |
|  - Motor Lógico        -> Forward Chaining (Regras R1-R6 + prova)     |
|  - Motor de ML         -> Scikit-learn (Previsão + Adaptação)         |
|  - Simulador Headless  -> Aeroporto espelhado do adversário IA        |
+----------------------------------+------------------------------------+
                                   |  Leitura / Escrita local
                                   v
+-----------------------------------------------------------------------+
|  CAMADA DE DADOS E CONFIGURAÇÃO (ficheiros locais, sem BD externa)    |
|  - shared/airport_layout.json  (Fonte única de verdade do aeroporto)  |
|  - backend_ai/models/*.joblib  (Modelos ML treinados)                 |
|  - backend_ai/data/            (voos_historico.csv, métricas, logs)   |
+-----------------------------------------------------------------------+

```

### Porque REST local e não WebSocket?

Como os *slots* lógicos do aeroporto duram cerca de 10 segundos em velocidade `1x`, não precisas de enviar coordenadas a 60 FPS entre Godot e Python. O Godot trata suavemente de toda a física visual e animações frame-a-frame (interpolando aviões ao longo dos *waypoints*), enquanto só chama o Python em momentos discretos: novo voo, atribuição de pista/portão, mudança de clima, pedido de rota, alteração no painel `F1` ou fim de turno. Isso simplifica bastante o código e a depuração.

### Fonte Única de Verdade (`airport_layout.json`)

Um erro clássico neste tipo de projecto é os portões e pistas no 3D ficarem desalinhados com o grafo da IA. A solução é criar um único ficheiro `shared/airport_layout.json` com as coordenadas `(x, z)`, comprimento e exposição ao vento de cada pista (`RWY-09L`, `RWY-27R`), classes aceites por cada portão (`G1`–`G6`), nós de cruzamento (`TWY_A`–`TWY_D`) e arestas das *taxiways*. Tanto o Godot 4 (para colocar marcadores e desenhar linhas luminosas no chão) como o Python (para montar o grafo do `NetworkX` e os domínios do `OR-Tools`) lêem exactamente esse ficheiro.

## 2. Os 5 Módulos e os Motores Internos

A arquitectura de referência do enunciado organiza o sistema em cinco módulos. A tabela abaixo mostra como mapear cada módulo para os respectivos motores e tecnologias:

| Módulo | Onde corre | Motor / Biblioteca | Responsabilidades concretas |
| --- | --- | --- | --- |
| **1. Interface e Ambiente** | Godot 4 | GDScript + Shaders/UI | Diorama 3D, avião/veículo/passageiro animados, luzes nocturnas, sobreposições holográficas, HUD e Painel `F1`. |
| **2. Estados e Regras Base** | Godot 4 + Python | GDScript + `schemas.py` | Relógio (`1x`/`2x`/`4x`), *seed* partilhada, ondas de voos, eventos climáticos, trava de segurança e cálculo de pontuação. |
| **3. Motor de Agentes** | Godot 4 + Python | Máquinas de Estado + `agents_engine.py` | Agentes aeronave e veículos de solo no Godot; Agente Torre estratégico e simulador paralelo dos adversários (`Agente A` vs. `Agente B`) no Python. |
| **4. Pesquisa, Lógica e CSP** | Python | `NetworkX`, `OR-Tools`, motor de regras | Rotas no grafo de *taxiways* (com peso heurístico `w`), escalonamento CP-SAT sem conflitos e inferência *Forward Chaining* com explicação textual. |
| **5. ML e Avaliação** | Python | `Scikit-learn`, `pandas`, `joblib` | Previsão de atraso (classificação e regressão), adaptação de dificuldade entre turnos, métricas (`Accuracy`, `F1`, `MAE`) e exportação CSV de partidas. |

### Como funciona o Duelo Espelhado sem pesar na GPU

O enunciado exige um **Modo Jogador** (humano vs. IA) e um **Modo Demonstração** (dois agentes IA). Em vez de correr duas cenas 3D pesadas lado a lado em simultâneo:

* O aeroporto principal (**A**) é renderizado em 3D completo no Godot.
* O aeroporto adversário (**B** — seja a IA no Modo Jogador ou o *Agente B* no Modo Demonstração) corre em modo *headless* no Python (`mirror_sim.py`), alimentado exactamente pela mesma `seed` de voos e tempestades.
* O Godot recebe a cada poucos segundos um *snapshot* leve de **B** (pontuação, atraso médio, segurança e posição lógica dos aviões) para actualizar o placar no topo — e, se o utilizador clicar em **"Ver Aeroporto IA"**, o Godot carrega esse *snapshot* na própria cena 3D (com um filtro visual ciano ou etiqueta "Modo Espelho") sem duplicar memória nem placa gráfica.

## 3. Estrutura de Pastas e Contratos da API

```text
airport-manager-3d/
├── shared/
│   └── airport_layout.json          # Coordenadas, pistas, portões, arestas taxiway
├── backend_ai/
│   ├── requirements.txt             # fastapi, uvicorn, ortools, networkx, scikit-learn, pandas, joblib
│   ├── main.py                      # App FastAPI, endpoints REST e CORS
│   ├── schemas.py                   # Modelos Pydantic (validação estrita dos JSONs)
│   ├── config.py                    # Portas, timeouts do solver, constantes
│   ├── engines/
│   │   ├── search_engine.py         # Grafo NetworkX + BFS, DFS, Dijkstra, Greedy, Weighted A*
│   │   ├── csp_engine.py            # Modelo OR-Tools CP-SAT + toggles de restrições
│   │   ├── logic_engine.py          # Factos, regras R1-R6 e cadeia de explicação
│   │   ├── ml_engine.py             # Carregamento .joblib, inferência e adaptação
│   │   ├── agents_engine.py         # Agente Torre, Agente A (Optimizado), Agente B (Básico)
│   │   └── mirror_sim.py            # Simulador headless para duelo espelhado
│   ├── training/
│   │   ├── generate_dataset.py      # Gera voos_historico.csv sintético realista
│   │   ├── train_models.py          # Treina DecisionTree + RandomForest + exporta gráficos
│   │   └── evaluate_agents.py       # Script para tabelas/gráficos do relatório
│   ├── models/                      # delay_clf.joblib, delay_reg.joblib, adapt_clf.joblib
│   └── data/
│       ├── voos_historico.csv
│       ├── ml_metrics.json          # Accuracy, F1, MAE, matriz confusão, importâncias
│       └── match_logs/              # Registos CSV exportados no fim de cada partida
├── frontend_godot/
│   ├── project.godot
│   ├── assets/                      # Modelos .glb low-poly, texturas mate, fontes (Barlow, Inter)
│   ├── scenes/
│   │   ├── Main.tscn                # Cena principal (diorama + HUD + iluminação)
│   │   ├── Aircraft.tscn            # Variantes S / M / L + badge de estado/ML
│   │   ├── ServiceVehicle.tscn      # Combustível, bagagem, Follow-Me
│   │   └── UI/                      # HUD.tscn, FlightList.tscn, DefensePanelF1.tscn
│   ├── scripts/
│   │   ├── autoload/
│   │   │   ├── GameState.gd         # Relógio, nível, score, seed e estado global
│   │   │   └── APIClient.gd         # Pool de HTTPRequest + fallback se timeout
│   │   ├── airport/
│   │   │   ├── AirportLoader.gd     # Lê airport_layout.json e posiciona nós
│   │   │   ├── RouteRenderer.gd     # Desenha linhas luminosas de táxi e alertas no 3D
│   │   │   └── DayNightWeather.gd   # Luz solar/nocturna, chuva, vento, luzes de pista
│   │   └── agents/
│   │       ├── AircraftAgent.gd     # Máquina de estados (Aproximar -> Táxi -> Turnaround -> Partir)
│   │       └── VehicleAgent.gd      # Despacho automático aos portões ocupados
├── docs_relatorio/                  # Gráficos gerados, árvore de decisão PNG, slides
├── run_windows.bat                  # Arranque com 1 clique (Windows)
└── run_linux.sh                     # Arranque com 1 clique (Linux)

```

### Principais Endpoints REST (`backend_ai/main.py`)

| Endpoint | Método | Entrada principal | Saída principal |
| --- | --- | --- | --- |
| `/health` | `GET` | — | Estado dos motores e confirmação de modelos `.joblib` carregados. |
| `/api/evaluate-rules` | `POST` | Clima, vento, estado de pistas, lista de voos | Factos derivados, pistas interditadas, separação activa e texto de explicação (`R1`–`R6`). |
| `/api/schedule` | `POST` | Voos activos, pistas/portões disponíveis, restrições ligadas/desligadas | Atribuições `{voo, pista, portão, slot}`, `status` (`OPTIMAL`/`FEASIBLE`/`INFEASIBLE`), tempo de cálculo e conflitos. |
| `/api/taxi-route` | `POST` | Nó origem, destino, ocupação das arestas, `algoritmo`, peso `w` | Lista de nós da rota, custo total, nós expandidos e tempo em `ms` (para redesenhar no 3D e exibir no `F1`). |
| `/api/predict-delay` | `POST` | Atributos do voo e ocupação actual | Probabilidade/classe de risco (Baixo/Médio/Alto), minutos estimados e factores que mais pesaram. |
| `/api/mirror/step` | `POST` | `tick` actual, eventos climáticos e novos voos | Novo estado dos aeroportos espelhados (`Agente A`/`Agente B`) e log de decisões tomadas. |
| `/api/adapt-difficulty` | `POST` | Resumo do turno anterior do jogador | Perfil estimado (`Iniciante`/`Intermédio`/`Avançado`) e parâmetros ajustados para o nível seguinte. |
| `/api/ml-metrics` | `GET` | — | Métricas de treino/teste, matriz de confusão e importância das variáveis (alimenta o separador ML no `F1`). |

*Detalhe técnico importante no Godot 4:* cada nó `HTTPRequest` processa apenas **um pedido de cada vez**. No `APIClient.gd`, instancia 3 ou 4 nós `HTTPRequest` distintos (ex.: um para `routes`, um para `schedule`, um para `ml/rules` e um para `mirror`) para que pedidos simultâneos nunca bloqueiem nem se substituam uns aos outros.

## 4. Fluxo em Tempo Real, Resiliência e Arranque

### Exemplo do Fluxo de uma Tempestade (O Ciclo Completo)

1. **Evento:** o `DayNightWeather.gd` activa `vento_kmh = 52` e `chuva = forte` (por guião do Nível 3 ou pelo botão no Painel `F1`).
2. **Regras Lógicas:** o Godot envia o estado para `/api/evaluate-rules`; o `logic_engine.py` dispara `R1` (interdita `RWY-27R`) e `R2` (aumenta separação mínima para 3 slots) e devolve o texto de explicação.
3. **ML:** `/api/predict-delay` recalcula o risco de atraso dos voos afectados; o `R6` marca os voos acima do limite.
4. **CSP:** o `csp_engine.py` (`OR-Tools`) recebe `RWY-27R` fora do domínio e propõe a nova alocação de pistas/portões/slots sem sobreposições.
5. **Pesquisa:** `/api/taxi-route` (`NetworkX`) recalcula as rotas no solo evitando segmentos congestionados e devolve o novo caminho + estatísticas.
6. **Resposta Visual e Prova:** o Godot realça `RWY-27R` a coral raiado, desenha as novas rotas luminosas em verde-menta/ciano, mostra o popup *"Aceitar Reorganização IA"* e grava a cadeia de prova completa para o botão **"Porquê esta decisão?"**.

### Boas Práticas de Estabilidade para a Defesa

* **Timeout curto no solver:** configura o CP-SAT do `OR-Tools` com limite máximo de ~`1.5` a `2.0` segundos (`max_time_in_seconds`). Como o backend em C++ do OR-Tools liberta o GIL do Python durante a resolução e o FastAPI corre endpoints `def` síncronos em *threadpool*, o servidor continua responsivo durante o cálculo.
* **Modo *fallback* no cliente:** se um pedido local demorar mais de 3 segundos ou falhar, o Godot avisa discretamente no HUD em vez de congelar o jogo.
* **Persistência para o relatório:** no fim de cada partida, o backend grava um ficheiro em `backend_ai/data/match_logs/`. O script `evaluate_agents.py` pode correr 30 *seeds* automáticas em modo *headless* (sem abrir o Godot!) e exportar gráficos prontos (`Agente A` vs. `Agente B`, comparação `BFS` vs. `Dijkstra` vs. `A*`) para o teu relatório.
* **Script de arranque único (`run_windows.bat`):**
1. Activa o ambiente virtual Python (`.venv\Scripts\activate`).
2. Arranca `uvicorn main:app --host 127.0.0.1 --port 8000` em janela minimizada.
3. Faz *poll* a `[http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)` até responder `200 OK` (garante que os modelos `.joblib` já carregaram antes do jogo abrir).
4. Lança o executável `AirportManager3D.exe`.



Para começarmos a passar do desenho para código funcional, queres que eu gere primeiro o `shared/airport_layout.json` e o esqueleto do backend Python (`main.py` + motores `NetworkX` e `OR-Tools`), ou prefere começar pelo script gerador de *dataset* e treino do modelo de Machine Learning?