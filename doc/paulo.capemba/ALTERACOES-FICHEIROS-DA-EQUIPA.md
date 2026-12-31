# Alterações em ficheiros da Pessoa 1 e da Pessoa 2

Para ligar o ML ao jogo e corrigir erros vistos a jogar, a Pessoa 3 alterou ficheiros que não são seus. Esta é a lista completa. O trabalho dos motores de pesquisa, CSP, regras lógicas e agentes **não foi alterado**.

Estado: o ponto 1 está no commit `3e950a3`; os pontos 2 e 3 são posteriores a esse commit.

## 1. Ligação do ML e ritmo do jogo

### `scripts/main.gd` (Pessoa 1)

| O que mudou | Porquê | Onde |
|---|---|---|
| Os voos chegam um a um; a lista mostra "em 12s" | Chegavam todos juntos e o Modo Demo perdia os níveis 2 a 4 | `INTERVALO_CHEGADAS_S`, `_seed_flights_for_level()`, `_process_arrivals()` (substitui `_spawn_radar_aircraft()`) |
| Não se pode atribuir um voo que ainda não chegou | Consequência das chegadas espaçadas | `_try_assign_flight()` |
| Cada voo pede a previsão de atraso ao chegar | O ML tem de actuar em todos os voos | `_process_arrivals()` |
| O cartão mostra o risco dado pelo modelo | Dizia "Alto" em voos que o modelo dava como Médio | `_update_selected_card()` |
| A dificuldade também se adapta a quem perde | Só acontecia nas vitórias | `_show_level_result()` |
| Os pontos comparados são só os desse nível | Os do jogador eram acumulados e os da IA não | `level_start_score` |
| O nível 4 usa o intervalo adaptado, e a tempestade é sorteada de facto | A semente fixa dava sempre o mesmo resultado | `_seed_flights_for_level()` |
| O F1-score aparece certo e as métricas são pedidas de novo ao abrir o F1 | Aparecia 0%, ou nada se o servidor ligasse depois do jogo | `_on_backend_ml_ready()`, `_toggle_defense_panel()` |
| O rival recebe a hora de chegada e o combustível inicial de cada voo | Tem de jogar com as mesmas condições | `_request_mirror_step()` |

### Outros ficheiros

| Ficheiro | De quem | O que mudou |
|---|---|---|
| `scripts/backend_client.gd` | Pessoa 1 | Um pedido de ML em espera já não apaga os dados do que está em curso |
| `backend_ai/main.py` | Pessoa 1 | Carrega os modelos de ML ao arrancar |
| `backend_ai/schemas.py` | Pessoa 1 | Campo novo e opcional `Flight.chega_em_s` |
| `backend_ai/engines/ml_service.py` | Pessoa 1 | Usa um só motor de ML e grava cada turno em `data/match_logs/partidas.csv` |
| `backend_ai/engines/mirror_sim.py` | Pessoa 2 | Aceita `chega_em_s`; conta a espera desde a chegada; ignora voos repetidos; desconta pontos por atraso como o jogo |

## 2. Erros repetidos na consola: `scripts/main.gd`

"Node origin and target are in the same position". Era só visual.

- `_update_vehicles()`: os veículos viram-se antes de andar.
- `_add_taxi_route_segment()`: não desenha pedaços de tamanho quase zero.

## 3. Aviões por cima dos obstáculos

| Ficheiro | O que mudou | Porquê |
|---|---|---|
| `scripts/main.gd`, `_spawn_taxiway_obstacles()` | Cones entre G3 e G4 (nível 2) e à direita do G6 (nível 3) | Estavam à frente do G3 e do G6, fora do troço que o A* evita |
| `scripts/main.gd`, `_request_departure_route()`, `_store_departure_route()` | A saída também usa a rota do Python, desenhada a tracejado | Era um caminho fixo que atravessava os cones nos níveis 2 e 4 |
| `scripts/main.gd`, `_compute_departure_waypoints()`, `_compute_taxi_waypoints()` | Caminhos de reserva contornam os cones | São usados com o servidor desligado |
| `scripts/route_request_builder.gd` | `departure_node()`: cabeceira de descolagem de cada pista | Destino da rota de saída |
| `scripts/backend_client.gd` | Fila de rotas em vez de guardar só o último pedido | Com pedidos seguidos, um avião podia ficar parado à espera da rota |

Se `SEGMENT_BLOCKED_EDGES` (`search_engine/constants.py`) mudar, é preciso mudar também a posição dos cones.

### Testes do ponto 3

Modo Demo, sem janela, velocidade 2x, um servidor por jogo:

| Nível | Saídas com rota do Python | Aviões sobre os cones |
|---|---|---|
| 1 | 7 de 7 | sem cones |
| 2 | 9 de 9 | 0 |
| 3 | 12 de 12 | 0 |
| 4 | 15 de 15 | 0 |

Sem servidor, nos níveis 2 e 4, também 0. Os 41 testes Python passam.

**Limitação:** os aviões ainda se podem sobrepor uns aos outros, porque nada os faz esperar no táxi.

## Para a Pessoa 2 ao juntar a branch

Há conflito em `scripts/main.gd`. Já existia entre `feat/paulo.kelvin` e a `main` (8 zonas); com estas alterações passa a 10. Ao resolver:

- manter as chegadas espaçadas (`"scheduled"`, `_process_arrivals()`);
- escolher uma só ligação ao rival. Se ficar o `p2_bridge.gd`, tem de enviar todos os voos no início, com `chega_em_s` e `fuel_inicial`;
- manter as funções do ponto 3.
