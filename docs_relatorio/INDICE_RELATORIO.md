# Índice do Relatório Técnico — *Airport Manager 3D*

> **Disciplina:** Inteligência Artificial · **Tema:** 22. *Airport Manager – Gere o Aeroporto*  
> **Equipa:** 3 Elementos · **Stack:** Godot 4 (GDScript) + Python (`FastAPI`, `NetworkX`, `OR-Tools`, `Scikit-learn`)

Este índice segue directamente a grelha de avaliação de **100 valores** e os **6 desafios obrigatórios da defesa** definidos no enunciado do projecto.

---

## Estrutura e Índice do Relatório

### Capa e Resumo Executivo
- **Título do Projecto:** *Airport Manager 3D — Gestão Inteligente de Tráfego Aeroportuário*
- **Resumo (Abstract):** Contextualização do problema, objectivo educativo (logística operacional e tomada de decisão sob restrições, sem violência), os 5 domínios de IA aplicados e principais resultados comparativos.

---

### 1. Introdução e Objectivo Educativo *(10 val. — Criatividade e Valor Educativo)*
- **1.1. Enquadramento e Motivação**
  - Porque foi escolhido o Tema 22 (*Airport Manager*) e qual o problema real modelado (escassez de pistas, portões, combustível limitado e imprevistos meteorológicos).
- **1.2. Objectivo Pedagógico e Regras Sem Violência**
  - Competências desenvolvidas: raciocínio lógico, gestão de recursos sob restrições e decisão sob incerteza.
- **1.3. Regras do Jogo, Níveis e Pontuação**
  - Classes de aeronaves (`S`, `M`, `L`), pistas (`RWY-09L`, `RWY-27R`), portões (`G1`–`G6`).
  - Os 4 níveis progressivos (*Manhã Calma*, *Hora de Ponta*, *Tempestade Nocturna*, *Gestão Adaptativa*).
  - Fórmula de pontuação e condições de vitória/derrota.

---

### 2. Arquitectura do Sistema e Interface 3D *(10 val. — Funcionamento, Jogabilidade e Interface)*
- **2.1. Arquitectura Cliente-Servidor Local (5 Módulos)**
  - Diagrama da comunicação Godot 4 (`APIClient` / `backend_client.gd`) $\leftrightarrow$ Python `FastAPI` (`http://127.0.0.1:8000`).
  - Fonte única de verdade (`shared/airport_layout.json`) para alinhar o cenário 3D ao grafo de IA.
- **2.2. Ambiente 3D, Usabilidade e Fluxo de Jogo**
  - Cenário *low-poly*, ciclo dia/noite/tempestade, veículos de serviço, tutorial interactivo (5 passos) e feedback visual de compatibilidade nos portões.
  - Os dois modos obrigatórios: **Modo Jogador (Humano vs. IA)** e **Modo Demonstração (Agente A vs. Agente B)**.
- **2.3. Painel de Defesa ao Vivo (`F1`)**
  - Visão geral dos 4 separadores interactivos (`Pesquisa`, `CSP & Regras`, `Agente & Prova`, `Modelo ML`).

---

### 3. Agentes Inteligentes *(10 val.)*
- **3.1. Agente Torre (Decisão Estratégica)**
  - Ciclo *Percepção $\rightarrow$ Decisão $\rightarrow$ Acção* (monitorização de radar, combustível, clima e pistas).
- **3.2. Agentes Aeronave e Veículos de Solo**
  - Máquina de estados finitos (*Radar $\rightarrow$ Aproximação $\rightarrow$ Aterragem $\rightarrow$ Táxi $\rightarrow$ Turnaround $\rightarrow$ Saída $\rightarrow$ Descolagem*) e despacho de camiões de combustível/bagagem.
- **3.3. Agentes Comparativos (Duelo Espelhado)**
  - **Agente A ("Optimizado"):** `OR-Tools (CSP) + A* + Regras Lógicas + ML`.
  - **Agente B ("Básico / Guloso"):** Alocação gulosa ao primeiro portão livre + `Greedy/BFS`, sem previsão ML.

---

### 4. Algoritmos de Pesquisa em Grafos *(15 val.)*
- **4.1. Modelação da Rede de *Taxiways* (`NetworkX`)**
  - Mapa dos **27 nós** e **29 arestas** (`TWY_A`, `TWY_B`, travessas `W/C1/C2/E`, `RWY-09L`, `RWY-27R`, `G1`–`G6`).
  - Função de custo das arestas: $\text{distância} + \text{tráfego} + \text{penalização\_clima}$, e tratamento de bloqueios dinâmicos (`blocked_segments` e `blocked_edges`).
- **4.2. Algoritmos Implementados**
  - `BFS`, `DFS`, `Dijkstra (Uniform Cost)`, `Greedy Best-First` e `Weighted A*` ($f(n) = g(n) + w \cdot h(n)$).
- **4.3. Impacto do Peso Heurístico $w$ ($0.0$ a $3.0$)**
  - Análise comparativa entre Dijkstra ($w = 0$), A\* admissível ($w = 1$) e Weighted A\* ($w > 1$): nós expandidos, custo da rota e tempo em milissegundos.

---

### 5. Problemas de Satisfação de Restrições — CSP *(15 val.)*
- **5.1. Formulação do Problema (`Google OR-Tools CP-SAT`)**
  - **Variáveis de decisão:** `runway[i]`, `gate[i]`, `slot_in[i]` e intervalos temporais por voo.
  - **Restrições duras (*Hard Constraints*):** `NoOverlap` por portão, separação mínima na mesma pista (`2` ou `3` slots), compatibilidade de classe (`S/M/L`) e exclusão de pistas interditadas.
  - **Função objectivo (*Soft Constraints*):** minimizar atrasos ponderados pela prioridade (`Emergência > VIP > Regular`) e distância de táxi.
- **5.2. Reorganização Dinâmica em Imprevistos**
  - Como o solver reescalona voos afectados após tempestades ou atrasos em cascata, e demonstração de conflitos ao desactivar restrições no painel `F1`.

---

### 6. Agentes Lógicos e Inferência *(15 val.)*
- **6.1. Base de Conhecimento e Motor *Forward Chaining***
  - Factos operacionais e formalização das regras `SE ... ENTÃO ...` (**R1** Vento Cruzado, **R2** Baixa Visibilidade, **R3** Emergência de Combustível, **R4** Comprimento de Pista, **R5** Congestão de Solo, **R6** Atraso em Cascata).
- **6.2. Explicabilidade das Decisões ("Porquê esta decisão?")**
  - Exemplos reais da cadeia de prova gerada pelo sistema (ex.: `R1 disparada -> RWY-27R interditada -> CSP realocou voo -> A* desviou por TWY_B`).

---

### 7. Aprendizagem Automática e Adaptação *(20 val.)*
- **7.1. Construção e Pré-processamento do Dataset (`voos_historico.csv`)**
  - Descrição das variáveis de entrada (`hora_dia`, `classe_aeronave`, `codigo_clima`, `vento_kmh`, `ocupacao_pistas`, `ocupacao_portoes`, `atraso_voo_anterior`) e divisão 80/20 treino/teste.
- **7.2. Modelos Treinados (`Scikit-learn`)**
  - **Classificação (`DecisionTreeClassifier`):** previsão do risco de atraso (*Baixo / Médio / Alto*) + imagem da árvore de decisão e hiperparâmetros.
  - **Regressão (`RandomForestRegressor`):** estimativa de atraso em minutos (`MAE`) + gráfico de importância das variáveis.
- **7.3. Mecanismo de Adaptação Dinâmica**
  - Classificação do perfil do jogador (*Iniciante / Intermédio / Avançado*) no fim de cada turno e ajuste automático da dificuldade do nível seguinte (com evidência de experiências distintas para desempenhos diferentes).

---

### 8. Testes, Análise de Resultados e Comparação Científica *(10 val.)*
- **8.1. Metodologia Experimental**
  - Execução automatizada de 30 *seeds* em modo *headless* (`evaluate_agents.py`) com condições meteorológicas e ondas de tráfego idênticas.
- **8.2. Resultados da Pesquisa (`BFS` vs `DFS` vs `Dijkstra` vs `Greedy` vs `A*`)**
  - Tabela e gráfico comparativo: nós expandidos, custo total e tempo de execução (`ms`).
- **8.3. Resultados dos Agentes (`Agente A Optimizado` vs `Agente B Básico`)**
  - Tabela e gráfico comparativo: pontuação média, taxa de pontualidade (%), atraso médio (min), conflitos e voos desviados.
- **8.4. Resultados de Machine Learning**
  - *Accuracy*, *F1-Score*, *MAE* e matriz de confusão.

---

### 9. Conclusões, Limitações e Trabalho Futuro
- Síntese do cumprimento dos 5 domínios de IA.
- Limitações encontradas durante o desenvolvimento e melhorias futuras possíveis.

---

### Anexos (Preparação para a Defesa)
- **Anexo A:** [Manual de Utilizador](MANUAL_UTILIZADOR.md) (instalação, execução e regras) e endpoints FastAPI (`/docs`).
- **Anexo B:** Mapeamento directo dos **6 Desafios Obrigatórios da Defesa** para os controlos do painel `F1`.
