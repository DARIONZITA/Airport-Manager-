# Game Design Document — *Airport Manager 3D*

**Plataforma:** Desktop (Windows/Linux, execução local) · **Motor:** Godot 4 + Python (`OR-Tools`, `NetworkX`, `Scikit-learn`) · **Estilo Visual:** 3D Low-Poly ("maquete interactiva")

## 1. Visão Geral, Cenário 3D e Objectivo Educativo

O jogador assume o papel de controlador-chefe de um aeroporto regional em miniatura, tendo de organizar chegadas, aterragens, deslocações no solo, estacionamento nos portões e partidas sem colisões nem cascatas de atrasos. Alinhado com as directrizes pedagógicas do enunciado, não existe violência nem eliminação: a pressão nasce da escassez de tempo, espaço e mudanças meteorológicas, estimulando **logística operacional, raciocínio lógico, gestão de recursos sob restrições e tomada de decisão sob incerteza**.

### Âmbito da Maquete Aeroportuária (Controlado e Riquíssimo)

* **2 Pistas com assimetria real:**
* `RWY-09L` (3 000 m simulados): pista principal; aceita aviões Pequenos (`S`), Médios (`M`) e Grandes (`L`).
* `RWY-27R` (1 800 m simulados): pista secundária; aceita apenas `S` e `M` e é mais exposta a vento cruzado (ideal para testar restrições e interdições).


* **6 Portões de Embarque (`G1` a `G6`):**
* `G1` e `G2` (Grandes / Internacionais): suportam `S`, `M` e `L`.
* `G3` e `G4` (Médios / Regionais): suportam `S` e `M`.
* `G5` e `G6` (Pequenos / Domésticos): suportam apenas `S` (`G6` funciona também como posição remota de contingência).


* **Terminal e Elementos Vivos:** 1 terminal central com paredes semitransparentes (para ver passageiros a caminhar), 1 torre de controlo com radar giratório, árvores, estradas de acesso e veículos de solo autónomos (camião de combustível, bagagem e carro *Follow-Me*).
* **Rede de *Taxiways*:** conjunto de vias que ligam saídas de pista, cruzamentos (`TWY_A` a `TWY_D`), pontos de espera (*holding points*) e portões — modelada internamente como grafo para os algoritmos de pesquisa.
* **Ambiente Dinâmico:** ciclo dia/noite gradual com iluminação automática das pistas e do terminal, mais 4 estados meteorológicos (Sol, Chuva Leve, Nevoeiro, Tempestade).

### Classes de Aeronaves

| Classe | Exemplo visual | *Turnaround* no portão | Pistas aceites | Portões aceites |
| --- | --- | --- | --- | --- |
| **Pequeno (`S`)** | Turboélice regional | 2 slots | `RWY-09L`, `RWY-27R` | `G1`–`G6` |
| **Médio (`M`)** | Jacto comercial | 3 slots | `RWY-09L`, `RWY-27R` | `G1`–`G4` |
| **Grande (`L`)** | Longo curso | 4 slots | Apenas `RWY-09L` | `G1`–`G2` |

Além da classe física, cada voo possui um **nível de prioridade**: **Regular**, **VIP / Carga Médica** ou **Emergência (combustível baixo)**.

## 2. Mecânicas, Ciclo de Voo, Níveis e Pontuação

### Ciclo de Operação de cada Voo (*Core Loop*)

1. **Detecção no radar:** o voo surge com hora prevista de chegada (`ETA`), classe (`S/M/L`), combustível restante, prioridade e risco de atraso estimado por Machine Learning.
2. **Atribuição (*Dispatch*):** o jogador (ou agente IA) define **Pista**, **Portão** e **Janela de Tempo (`slot`)** — podendo aceitar a sugestão automática do sistema ou decidir manualmente.
3. **Aterragem e Táxi de Chegada:** o avião aterra na pista designada e percorre a rota de *taxiway* até ao portão escolhido.
4. **Serviço no Portão (*Turnaround*):** veículos de combustível e bagagem aproximam-se automaticamente; passageiros entram/saem no terminal.
5. ***Pushback* e Partida:** terminada a escala, o avião recebe rota de táxi até ao ponto de espera da pista e descola, libertando o portão.
6. **Reorganização de Imprevistos:** sempre que surge uma tempestade, falha de taxiway ou emergência, o jogador tem de realocar os voos afectados antes que o atraso se propague a todo o aeroporto.

*Nota de ritmo:* um `slot` lógico equivale a cerca de 10 segundos em velocidade `1x` (o jogador pode acelerar o relógio em `1x`, `2x` ou `4x`, essencial tanto para jogabilidade como para a demonstração na defesa).

### Progressão em 4 Níveis (Turnos)

| Nível | Cenário e Atmosfera | Volume de Voos | Desafio Principal |
| --- | --- | --- | --- |
| **1. Manhã Calma** | Sol, 2 pistas activas | 8 voos (`S` e `M`) | Aprender atribuição básica sem sobreposição de portões. |
| **2. Hora de Ponta** | Fim de tarde, tráfego denso | 14 voos (`S`, `M` e `L`) | Restrições de tamanho (`L` só em `G1–G2` / `RWY-09L`) e filas no táxi. |
| **3. Tempestade Nocturna** | Noite, luzes ligadas, vento forte | 18 voos + 2 emergências | `RWY-27R` interditada temporariamente; visibilidade reduzida aumenta separação entre aviões; reorganização automática exigida. |
| **4. Gestão Adaptativa** | Ciclo dia/noite dinâmico | Variável (16–24 voos) | A frequência de voos, atrasos externos e tempestades é ajustada pelo módulo de ML conforme o desempenho anterior do jogador. |

### Pontuação e Condições de Fim de Turno

A pontuação de eficiência de cada turno é calculada de forma transparente e exibida no HUD e no gráfico comparativo:

$$\text{Score} = 100 \cdot V_{\text{pontuais}} + 50 \cdot V_{\text{atrasados}} - 10 \cdot M_{\text{atraso}} - 150 \cdot C_{\text{conflitos}} - 80 \cdot R_{\text{desviados}} + B_{\text{segurança}}$$

* $V_{\text{pontuais}}$: voos concluídos com atraso $\le 5\text{ min}$ simulados.
* $V_{\text{atrasados}}$: voos concluídos com atraso $> 5\text{ min}$.
* $M_{\text{atraso}}$: minutos totais de atraso acumulado.
* $C_{\text{conflitos}}$: tentativas de atribuição inválida ou aproximação sem separação mínima (bloqueadas pela trava de segurança do jogo).
* $R_{\text{desviados}}$: voos redireccionados para outro aeroporto por excesso de espera ou falta de combustível.
* $B_{\text{segurança}}$: bónus de $+200$ se o turno terminar com zero incidentes críticos e todos os voos de emergência atendidos a tempo.
* **Vitória no turno:** terminar a onda de voos com pontualidade $\ge 70\%$ e índice de segurança $\ge 60\%$ (e, no Modo Jogador, pontuação superior ou igual à do Agente IA).
* **Derrota no turno:** índice de segurança chega a $0\%$ ou **3 voos desviados/cancelados**.

## 3. Modos de Jogo e Os 5 Domínios de IA

### Dois Modos Obrigatórios (Duelo Espelhado)

Para cumprir a exigência de dois modos sem poluir o ecrã 3D, ambos os modos usam uma **arquitectura de duelo espelhado**: os dois concorrentes recebem exactamente a mesma lista de voos e eventos climáticos (mesma *seed* aleatória), correndo a simulação lógica do adversário em paralelo com visualização alternável ou em janela *picture-in-picture*.

* **Modo Jogador (Humano vs. Computador):** o jogador controla o aeroporto principal em 3D enquanto um Agente IA gere uma cópia idêntica em paralelo; um marcador no topo compara ao vivo `Score`, `Atraso Médio` e `Segurança` entre ambos.
* **Modo Demonstração (IA vs. IA):** dois agentes autónomos gerem aeroportos espelhados lado a lado, permitindo comparação científica sem depender da habilidade humana:
* **Agente A ("Optimizado"):** combina `OR-Tools (CSP) + A* + Regras Lógicas + Previsão ML`.
* **Agente B ("Básico / Guloso"):** aloca o primeiro portão/pista livre compatível, usa `Greedy`/`BFS` e ignora previsões de atraso do ML.





### Especificação dos 5 Domínios de Inteligência Artificial

| Domínio | Biblioteca | Papel Concreto no *Airport Manager* | Como Fica Visível no Ecrã 3D |
| --- | --- | --- | --- |
| **Agentes Inteligentes** | Nativa Godot + Python | **Agente Torre** (monitoriza clima/filas e dispara replaneamento); **Agentes Aeronave** (executam máquina de estados e param em *holding* se o segmento à frente estiver ocupado); **Veículos de Solo** (atendem portões ocupados). | Etiqueta minimalista de estado/combustível sobre cada avião e ícone de acção da Torre. |
| **Pesquisa** | `NetworkX` | Encontra rotas no grafo das *taxiways* (pista $\rightarrow$ portão e portão $\rightarrow$ pista), onde o peso da aresta é `distância + factor_tráfego + penalização_clima`. Suporta **BFS, DFS, Uniform Cost (Dijkstra), Greedy Best-First e A***. | Linhas luminosas desenhadas no chão da *taxiway* (verde = rota óptima, laranja = alternativa, vermelho = aresta bloqueada). |
| **CSP** | `Google OR-Tools` (CP-SAT) | Resolve o escalonamento global sem conflitos e optimiza a reorganização quando há atrasos ou tempestades (detalhes abaixo). | Portões/pistas incompatíveis ficam com contorno vermelho; ao reorganizar, linhas tracejadas mostram as novas atribuições. |
| **Agentes Lógicos** | Motor Python (*Forward Chaining*) | Avalia factos operacionais com base em regras `SE... ENTÃO...` e gera explicações legíveis das decisões e bloqueios. | Símbolo de cadeado/vento sobre pista interditada e *log* textual da regra disparada. |
| **Aprendizagem Automática** | `Scikit-learn` | Prevê atrasos de cada voo (`DecisionTree` / `RandomForest`) e adapta a dificuldade do nível seguinte conforme o perfil do jogador.

 | *Badge* de risco sobre o voo no radar (Verde `<30%`, Âmbar `30–65%`, Vermelho `>65%` + minutos estimados). |

#### Detalhe do Modelo CSP (`OR-Tools`)

* **Variáveis:** para cada voo $i$, `runway[i]` $\in \{\text{RWY-09L}, \text{RWY-27R}\}$, `gate[i]` $\in \{G1..G6\}$, `slot_in[i]` $\in [ETA_i, ETA_i + \text{MaxDelay}]$, e intervalos temporais `iv_gate[i]` e `iv_rwy[i]`.
* **Restrições duras (*hard constraints*):**
1. `NoOverlap` por portão (nenhum portão pode ter dois aviões ao mesmo tempo).
2. Separação mínima na mesma pista (`2 slots` em condições normais; `3 slots` sob chuva forte/baixa visibilidade).
3. Compatibilidade de classe (ex.: `L` restrito a `RWY-09L` e `G1–G2`; `M` restrito a `G1–G4`).
4. Disponibilidade física (pistas ou portões interditados por tempestade/manutenção saem do domínio).


* **Função objectivo (*soft constraints*):** minimizar a soma de `peso_prioridade[i] * atraso[i] + custo_distancia_taxi[i]`.

#### Detalhe da Heurística de Pesquisa (`NetworkX`)

No algoritmo **A***, o custo de cada nó é $f(n) = g(n) + w \cdot h(n)$, em que $h(n)$ é a distância Euclidiana até ao portão/pista de destino e $w$ é um **peso ajustável ao vivo**: com $w = 0$ comporta-se como Dijkstra, com $w = 1$ garante a rota mais curta admissível e com $w > 1$ comporta-se como *Weighted A** (menos nós expandidos, podendo sacrificar optimalidade).

#### Base Inicial de Regras Lógicas (*Forward Chaining*)

* **R1 — Vento Cruzado:** `SE vento_kmh > 45 E pista_exposta(RWY) ENTÃO interditar(RWY)`
* **R2 — Baixa Visibilidade:** `SE visibilidade_m < 1000 OU chuva == forte ENTÃO separacao_pista = 3_slots`
* **R3 — Emergência:** `SE combustivel_min < 15 ENTÃO prioridade(Voo, CRITICA) E exigir_slot_imediato(Voo)`
* **R4 — Comprimento de Pista:** `SE classe(Voo) == L E comprimento(RWY) < 2500 ENTÃO bloquear_atribuicao(Voo, RWY)`
* **R5 — Congestão de Solo:** `SE avioes_no_segmento(E) >= 2 ENTÃO penalizar_aresta(E, +50) E recalcular_rota`
* **R6 — Atraso em Cascata:** `SE atraso_ML(Voo) > 20 E portao_ocupado(G) ENTÃO disparar_reorganizacao_CSP`

#### Dataset, Modelos de ML e Adaptação Dinâmica

* **Dataset (`voos_historico.csv`):** 2 500 a 5 000 registos gerados pelo simulador (com ruído realista) acrescidos dos registos gravados durante os testes.
* *Variáveis de entrada:* `hora_dia`, `classe_aeronave`, `codigo_clima`, `vento_kmh`, `ocupacao_pistas`, `ocupacao_portoes`, `atraso_voo_anterior`.
* *Saídas:* modelo de classificação (`DecisionTreeClassifier` para risco de atraso: Baixo/Médio/Alto — facilmente desenhável e explicável na defesa) e modelo de regressão (`RandomForestRegressor` para `atraso_estimado_min`).
* *Métricas expostas:* divisão 80/20 treino/teste, exibindo *Accuracy*, *F1-Score*, matriz de confusão, *MAE* e importância das variáveis.


* **Mecanismo de Adaptação:** no final de cada turno, um classificador agrupa o desempenho recente do jogador (`pontualidade`, `conflitos`, `tempo_reaccao`, `score_delta`) em 3 perfis (**Iniciante**, **Intermédio**, **Avançado**), ajustando automaticamente no nível seguinte o intervalo entre chegadas, a probabilidade de tempestade e o limite de atraso tolerado.

## 4. Interface, Efeitos Visuais e Painel de Defesa ao Vivo

### Interface Minimalista e Câmara

* **Câmara:** isométrica com órbita (`botão direito`), *pan* (`WASD`/setas), zoom (`scroll`) e botões de atalho rápido (`Vista Global`, `Torre`, `Aproximação`, `Aeroporto IA`).
* **HUD:** barra superior fina (nível, relógio/velocidade, clima, `Pontuação Jogador vs. IA`, `Segurança`), painel esquerdo recolhível com a **Lista de Voos** (clicável para atribuir pista/portão ou pedir sugestão CSP) e aviso flutuante discreto quando uma regra crítica ou tempestade dispara (ex.: botão `Aceitar Reorganização IA`).

### Painel de Defesa ao Vivo (Atalho `F1`)

Este painel ocultável garante resposta imediata a todos os desafios exigidos pelo docente durante a apresentação:

| Desafio obrigatório na defesa | Controlo / Ecrã no Painel `F1` |
| --- | --- |
| **Jogar contra o próprio sistema** | Alternador para **Modo Jogador** (Duelo Espelhado) ou **Modo Demonstração** (`Agente A` vs. `Agente B`). |
| **Explicar como o agente escolhe acções** | Secção *Estado do Agente Torre*: mostra percepções actuais, objectivo activo e tabela de utilidade das opções consideradas. |
| **Alterar parâmetro de pesquisa ao vivo** | Selector `BFS / DFS / Dijkstra / Greedy / A*` + *slider* do peso heurístico $w$ (0.0 a 3.0), mostrando nós expandidos, tempo de cálculo e redesenhando a rota no 3D instantaneamente. |
| **Demonstrar restrição ou regra lógica** | Botão para forçar **Tempestade / Vento > 45 km/h** (interdita `RWY-27R` pela regra `R1`), mais *checkboxes* para activar/desactivar restrições do CSP (ex.: `Separação de pista`) e ver o efeito nos conflitos. |
| **Mostrar treino e configuração do ML** | Separador *Modelo ML*: exibe tabela de hiperparâmetros, gráfico de importância das variáveis, *Accuracy*/*F1*/*MAE*, matriz de confusão e a imagem da árvore de decisão exportada. |
| **Explicar uma decisão do computador** | Botão **«Porquê esta decisão?»** em qualquer voo: abre a cadeia completa de prova (ex.: `R3 disparada [combustível=11 < 15] -> CSP realocou TP104 para RWY-09L/G1 -> A* desviou por TWY_B`).

 |

## 5. Arquitectura dos 5 Módulos (Godot 4 + Python)

A separação em frontend visual (Godot 4) e backend local de IA (Python + FastAPI em `localhost:8000`) reflecte directamente a arquitectura de referência do enunciado e permite testar cada algoritmo de forma isolada com scripts Python antes de concluir os modelos 3D:

| Módulo | Tecnologia | Responsabilidade Principal |
| --- | --- | --- |
| **1. Interface e Ambiente do Jogo** | Godot 4 (GDScript) | Cenário 3D low-poly, animações de aviões/veículos/passageiros, ciclo dia-noite, efeitos visuais de IA, HUD e Painel `F1`. |
| **2. Gestão dos Estados e Regras** | Godot 4 + API JSON | Loop de turnos, relógio, *seed* partilhada do duelo espelhado, geração de voos/eventos climáticos, pontuação e trava de segurança. |
| **3. Motor de Agentes Inteligentes** | Godot 4 + Python | Agente Torre (decisão estratégica), máquinas de estado de aviões/veículos e agentes comparativos (`Agente A` vs. `Agente B`). |
| **4. Motor de Pesquisa, Lógica e CSP** | Python (`NetworkX`, `OR-Tools`, motor de regras) | Endpoints REST: `POST /api/taxi-route`, `POST /api/evaluate-rules` e `POST /api/schedule`. |
| **5. Aprendizagem Automática e Avaliação** | Python (`Scikit-learn`, `pandas`) | Treino/carregamento dos modelos `.joblib`, endpoints `POST /api/predict-delay`, `POST /api/adapt-difficulty`, `GET /api/ml-metrics` e exportação de logs CSV para o relatório.

 |

Queres que avance agora para o **esquema JSON dos endpoints da API e o script gerador do *dataset* de Machine Learning**, ou preferes começar pela **estrutura de pastas e cenas no Godot 4**?