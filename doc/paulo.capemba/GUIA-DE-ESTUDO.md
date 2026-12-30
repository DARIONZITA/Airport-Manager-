# Guia de estudo: Airport Manager 3D

Este guia parte do zero. Não é preciso saber IA nem conhecer o projecto.

**Para ler no VS Code:** abre este ficheiro e carrega em `Ctrl+Shift+V`. As imagens aparecem.

| Parte | O que aprendes |
|---|---|
| [1. O projecto em 2 minutos](#1-o-projecto-em-2-minutos) | O que é, e o que o professor pede |
| [2. Fundamentos de IA](#2-fundamentos-de-ia) | Os 5 domínios, sempre com exemplos do aeroporto |
| [3. Aprendizagem automática a fundo](#3-aprendizagem-automática-a-fundo) | A tua área: modelos, treino, métricas |
| [4. O jogo](#4-o-jogo) | Regras, como jogar, como ganhar |
| [5. A implementação](#5-a-implementação) | Como as peças encaixam e o que já funciona |
| [6. O que já fizeste](#6-o-que-já-fizeste-p31-e-p32) | P3.1 e P3.2 explicados passo a passo |
| [7. O que falta fazer](#7-o-que-falta-fazer-p33-a-p37) | P3.3 a P3.7 |
| [8. Preparar a defesa](#8-preparar-a-defesa) | Perguntas e respostas |
| [9. Glossário](#9-glossário) | Consulta rápida |

Se tiveres pouco tempo, lê as partes 1, 3, 6 e 8.

---

## 1. O projecto em 2 minutos

A disciplina pede um jogo que use Inteligência Artificial. Havia 30 temas, e o grupo escolheu o 22: **Airport Manager**, "organizar voos, pistas, horários e portões de embarque sem conflitos".

**A ideia do jogo:** és o controlador de um aeroporto. Há aviões às voltas no céu a gastar combustível. Para cada um, escolhes uma **pista** e um **portão**. Se demorares, o avião fica sem combustível e é desviado. Se escolheres mal, crias um conflito.

**Porque é um bom problema de IA:** há poucos recursos (2 pistas, 6 portões), muitas regras (um avião grande não cabe em qualquer lado) e imprevistos (tempestades). Decidir bem é difícil, e cada técnica de IA resolve uma parte.

O projecto tem duas metades:

- **O jogo**, feito em Godot (um programa para criar jogos). É o que se vê.
- **O "cérebro" de IA**, em Python. É o que pensa.

**Quem faz o quê:**

| Pessoa | Parte |
|---|---|
| 1 | Pesquisa de caminhos, e a ligação entre o jogo e o Python |
| 2 | Restrições (CSP), regras lógicas e agentes |
| **3 (tu)** | **Aprendizagem automática, adaptação da dificuldade, testes e gráficos** |

---

## 2. Fundamentos de IA

### O que é a IA

IA é fazer um programa tomar decisões que pareceriam exigir inteligência. Há dois grandes caminhos:

1. **Nós escrevemos o conhecimento.** Exemplo: "se o vento passar de 45 km/h, fecha a pista". O computador aplica.
2. **O computador aprende com exemplos.** Mostramos-lhe milhares de voos e ele descobre sozinho o que causa atrasos. É a **aprendizagem automática** (*machine learning*, ML).

Quatro dos cinco domínios do projecto seguem o primeiro caminho. O teu segue o segundo.

### Resumo dos 5 domínios

| Domínio | Pergunta a que responde no aeroporto |
|---|---|
| Agentes | Quem decide, e com que objectivo? |
| Pesquisa | Por onde vai o avião da pista até ao portão? |
| CSP | Que pista e que portão dou a cada avião, sem choques? |
| Lógica | O que é proibido ou obrigatório agora, e porquê? |
| **ML** | **Quanto se vai atrasar este voo?** |

### 2.1 Agentes inteligentes

Um **agente** é algo que **percebe** o ambiente, **decide** e **age** para atingir um objectivo.

O Agente Torre, por exemplo:

- **percebe:** o clima, os aviões em espera, as pistas livres;
- **decide:** que avião aterra primeiro e onde;
- **age:** dá a autorização;
- **objectivo:** poucos atrasos e nenhum conflito.

O plano é ter dois agentes a competir: o **Agente A** (usa todas as técnicas) e o **Agente B** (básico, escolhe a primeira opção livre). Comparar os dois mostra se a IA "inteligente" vale a pena.

### 2.2 Algoritmos de pesquisa

Servem para encontrar um caminho. O chão do aeroporto é representado como um **grafo**: pontos (**nós**) ligados por estradas (**arestas**). No nosso ficheiro `airport_layout.json` há 27 nós e 29 arestas.

Os cinco algoritmos diferem em **que nó exploram a seguir**:

| Algoritmo | Como explora | Dá o caminho mais curto? |
|---|---|---|
| **BFS** | Em círculos, camada a camada | Só garante o menor número de troços |
| **DFS** | Segue um caminho até ao fim antes de tentar outro | Não |
| **Dijkstra** | Sempre o nó mais barato até agora | Sim |
| **Greedy** | Sempre o nó que parece mais perto do destino | Não garante |
| **A\*** | Junta os dois anteriores | Sim, com `w` até 1 |

O A\* usa esta fórmula para cada nó:

```text
f(n) = g(n) + w × h(n)
```

- **g(n)**: distância já percorrida.
- **h(n)**: estimativa do que falta, em linha recta. Chama-se **heurística**, ou seja, um palpite informado.
- **w**: quanto confiamos no palpite. Com `w = 0`, é o Dijkstra. Com `w` acima de 1, procura menos, mas pode falhar o melhor caminho.

**Exemplo com o nosso mapa**, do fim da pista 09L até ao portão G3:

| Algoritmo | Nós explorados | Comprimento da rota |
|---|---:|---:|
| BFS | 27 | 85,5 |
| DFS | 18 | **140,5** |
| Dijkstra | 18 | 85,5 |
| A\* (w = 1) | 13 | 85,5 |
| Greedy | 8 | 85,5 |

O A\* encontra a mesma rota que o Dijkstra com menos trabalho. O DFS dá uma volta enorme. O Greedy foi rápido e acertou aqui, mas isso não é garantido noutros mapas.

> Estes números vêm de um teste rápido feito para este guia. A implementação da Pessoa 1 pode dar contagens de nós um pouco diferentes, conforme a ordem de exploração.

### 2.3 CSP: problemas de satisfação de restrições

É como fazer um Sudoku ou um horário escolar. Tem três peças:

- **Variáveis:** o que falta decidir. Exemplo: o portão do voo TP104.
- **Domínios:** os valores possíveis. Exemplo: G1 a G6.
- **Restrições:** o que não pode acontecer. Exemplo: dois aviões no mesmo portão ao mesmo tempo.

O computador procura uma combinação que respeite todas as restrições. Entre as válidas, escolhe a melhor, com menos atraso. A biblioteca prevista é o **OR-Tools**, da Google.

**Exemplo:** um avião grande (L) só cabe em G1 e G2. Se os dois estiverem ocupados, não há solução imediata: tem de esperar.

### 2.4 Agentes lógicos

São regras "SE... ENTÃO..." aplicadas a factos:

| Regra | Se... | Então... |
|---|---|---|
| R1 | vento acima de 45 km/h | fecha a pista 27R |
| R2 | chuva forte ou pouca visibilidade | mais espaço entre aviões |
| R3 | combustível abaixo de 15 min | prioridade crítica |
| R4 | avião L e pista com menos de 2500 m | proíbe essa pista |
| R5 | 2 ou mais aviões no mesmo troço | evita esse troço |
| R6 | **atraso previsto pelo ML acima de 20 min** e portão ocupado | reorganiza tudo |

**Forward chaining** (encadeamento para a frente) é partir dos factos e aplicar regras até não haver mais conclusões novas. Uma conclusão pode activar outra regra.

A grande vantagem é **poder explicar**: "a pista 27R foi fechada porque o vento é 52 e a R1 diz que acima de 45 fecha".

Repara na R6: usa a **tua** previsão. É aí que o teu trabalho entra nas decisões do aeroporto.

---

## 3. Aprendizagem automática a fundo

### 3.1 A ideia

Imagina um funcionário com 20 anos de aeroporto. Olha para um voo e diz: "com esta tempestade e as pistas cheias, isto vai atrasar meia hora". Ninguém lhe deu uma fórmula. Aprendeu vendo milhares de voos.

O ML faz o mesmo:

```text
Programação normal:   dados + regras      ->  resposta
Machine learning:     dados + respostas   ->  regras (o "modelo")
```

Um **modelo** é o resultado dessa aprendizagem. Dás-lhe um voo novo e ele devolve uma previsão. No projecto, cada modelo é um ficheiro `.joblib`.

### 3.2 Vocabulário essencial

| Termo | Significado | No projecto |
|---|---|---|
| **Dataset** | Tabela de exemplos | `voos_historico.csv`, 4000 voos |
| **Feature** | Coluna que o modelo usa para prever | vento, clima, portões ocupados... (7) |
| **Target** | A resposta a prever | risco e minutos de atraso |
| **Treino** | Aprender com os exemplos | `train_models.py` |
| **Inferência** | Usar o modelo já treinado | será o P3.3 |

O nosso caso chama-se **aprendizagem supervisionada**, porque os exemplos trazem a resposta certa. Existem mais dois tipos, que não usamos: **não supervisionada** (encontrar grupos sem respostas) e **por reforço** (aprender por tentativa e recompensa).

### 3.3 Classificação e regressão

- **Classificação:** a resposta é uma **categoria**. "Risco Baixo, Médio ou Alto?"
- **Regressão:** a resposta é um **número**. "Quantos minutos?"

Temos um modelo de cada.

### 3.4 Modelo 1: árvore de decisão (classificação)

É um jogo de perguntas de sim ou não, até chegar a uma resposta. Esta é uma versão simplificada:

```text
            Há tempestade?
           /              \
         não              sim
         /                  \
  Voo anterior          As pistas estão
  atrasou > 7 min?      todas ocupadas?
    /      \               /       \
  não      sim           não       sim
  ...      ...           ...       ...
```

**Como escolhe as perguntas?** Ninguém lhas diz. Experimenta muitas e fica com a que melhor separa os grupos. Mede isso com o **índice de Gini**, que indica a mistura num grupo: 0 é um grupo puro, e quanto maior, mais misturado.

Na nossa árvore, a primeira pergunta escolhida foi "há tempestade?". Vê o que aconteceu aos 3200 voos de treino:

| Grupo | Voos | Baixo | Médio | Alto | Gini |
|---|---:|---:|---:|---:|---:|
| Todos | 3200 | 42% | 50% | 8% | 0,57 |
| Sem tempestade | 2508 | 52% | 43% | 5% | 0,54 |
| **Com tempestade** | 692 | **3%** | 75% | **22%** | 0,39 |

Com tempestade, quase nenhum voo tem risco Baixo. Uma só pergunta já ajudou muito. Depois repete o processo em cada grupo.

**Um caso real do nosso modelo:** avião L, tempestade, vento 52, 2 pistas e 5 portões ocupados, voo anterior com 10 min de atraso. O caminho foi:

1. Há tempestade? **Sim.**
2. Voo anterior com mais de 19,95 min de atraso? **Não** (10).
3. Mais de 1,5 pistas ocupadas? **Sim** (2).
4. Vento acima de 44,4? **Sim** (52).
5. Mais de 2,5 portões ocupados? **Sim** (5).
6. Voo anterior com mais de 1,1 min de atraso? **Sim** (10).

Resposta: **Alto**.

O vento de 44,4 é interessante. A regra que criou os dados usa 45. **O modelo descobriu sozinho um valor quase igual, só a olhar para exemplos.** É um óptimo argumento para a defesa.

### 3.5 Modelo 2: random forest (regressão)

Uma *random forest* ("floresta aleatória") são **100 árvores**. Cada uma treina com uma amostra diferente dos dados, por isso erram de formas diferentes. A resposta final é a **média**, e os erros compensam-se em parte.

É como perguntar a 100 pessoas quantos feijões há num frasco: a média costuma acertar melhor do que uma pessoa sozinha.

| | Árvore | Random forest |
|---|---|---|
| Fácil de explicar | Sim | Não (são 100 árvores) |
| Estável | Menos | Mais |
| Usamos para | Risco, onde queremos explicar | Minutos, onde queremos um número estável |

No mesmo voo de cima, a floresta previu **29,1 minutos**.

### 3.6 Treino e teste: a regra mais importante

Se o professor desse no exame exactamente os exercícios resolvidos na aula, uma boa nota não provaria nada: podias ter decorado. Com modelos é igual.

Por isso dividimos os 4000 voos:

- **3200 (80%) para treino:** o modelo aprende com eles.
- **800 (20%) para teste:** ficam escondidos e só servem para avaliar.

**Sobreajuste** (*overfitting*) é quando o modelo decora em vez de aprender. Nota-se porque acerta muito mais no treino do que no teste. O nosso tem 83,5% no treino e 77,5% no teste: há **algum** sobreajuste.

### 3.7 Hiperparâmetros e validação cruzada

**Hiperparâmetros** são as configurações escolhidas *antes* do treino, como os botões de um forno. Os nossos:

- `max_depth = 8`: a árvore faz no máximo 8 perguntas seguidas. Mais profunda, decora; menos, é simplista.
- `min_samples_leaf = 5`: cada resposta final tem de se apoiar em pelo menos 5 voos.

**Como foram escolhidos?** O programa experimentou várias combinações com **validação cruzada**: divide os dados de treino em 5 partes, treina com 4, avalia na que sobra, e repete 5 vezes, trocando a parte. Ganha a combinação com melhor média. Os 800 voos de teste não entram nisto.

### 3.8 Como se mede se o modelo é bom

#### Matriz de confusão

Mostra onde acerta e onde erra. As linhas são a verdade e as colunas são a previsão. A diagonal são os acertos.

![Matriz de confusão](../../docs_relatorio/matriz_confusao.png)

Na linha "Alto": havia 66 voos de risco Alto. O modelo acertou em 35, chamou "Médio" a 29 e "Baixo" a 2.

#### As métricas da classificação

| Métrica | Pergunta | Conta |
|---|---|---|
| **Accuracy** | De todos, quantos acertou? | (275 + 310 + 35) / 800 = **77,5%** |
| **Precision** de Alto | Quando diz "Alto", acerta? | 35 / (0 + 19 + 35) = **65%** |
| **Recall** de Alto | Dos que eram Alto, quantos apanhou? | 35 / 66 = **53%** |
| **F1** de Alto | Equilíbrio das duas anteriores | **0,58** |

O nosso **F1 geral é 0,72**, a média do F1 das três classes.

**Porque não chega a accuracy?** Só 8% dos voos são de risco Alto. Um modelo que nunca dissesse "Alto" podia ter boa accuracy e falhar todos os casos graves. O F1 denuncia isso.

#### As métricas da regressão

- **MAE** (erro absoluto médio): em média, por quantos minutos falha. O nosso: **2,65 min**.
- **R²**: que parte da variação dos atrasos o modelo explica. O nosso: **0,70**, em que 1 seria perfeito.

#### Comparar com um modelo trivial

77,5% é bom? Só se sabe comparando. Um modelo "preguiçoso", que responde sempre "Médio", acerta 50,1%. E responder sempre o atraso mediano falha por 5,72 min.

| | Nosso | Trivial |
|---|---:|---:|
| Accuracy | 77,5% | 50,1% |
| F1 | 0,72 | 0,22 |
| MAE | 2,65 min | 5,72 min |

Logo, os modelos aprenderam mesmo alguma coisa.

### 3.9 Importância das variáveis

![Importância das variáveis](../../docs_relatorio/importancia_variaveis.png)

**Como se lê:** baralhamos os valores de uma coluna e vemos quanto o modelo piora. Se piorar muito, essa coluna era importante.

- **Esquerda (risco):** barra maior significa que o F1 desce mais. O clima é o mais importante.
- **Direita (minutos):** barra maior significa que o erro sobe mais. Baralhar o vento aumenta o erro em cerca de 2 minutos.

**Porque é que o clima lidera à esquerda e o vento à direita?** Porque dizem quase o mesmo: há tempestade, há vento forte. Um modelo apoia-se mais num e o outro no outro.

**Porque é que a hora não conta quase nada?** Porque a hora só enche pistas e portões, e o modelo já vê directamente quantos estão ocupados.

---

## 4. O jogo

### 4.1 Abrir

Em PowerShell, na raiz do projecto:

```powershell
$godot = (Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\GodotEngine*\Godot*_win64.exe").FullName
& $godot --path .
```

Se for a primeira vez, vê [requisitos.md](requisitos.md).

### 4.2 As peças

**Duas pistas:**

| Pista | Aceita | Nota |
|---|---|---|
| RWY-09L (3000 m) | S, M, L | A principal |
| RWY-27R (1800 m) | S, M | Fecha com tempestade |

**Três tamanhos de avião:**

| Classe | Pistas | Portões |
|---|---|---|
| **S** (pequeno) | As duas | G1 a G6 |
| **M** (médio) | As duas | G1 a G4 |
| **L** (grande) | Só 09L | G1 e G2 |

**Três prioridades:** Regular, VIP (`*` na lista) e Emergência (`!` na lista, com pouco combustível).

### 4.3 A vida de um voo

```text
Radar (às voltas, a gastar combustível)
  -> autorizas -> Aproximação -> Pista -> Táxi até ao portão
  -> Portão (serviço) -> Táxi de saída -> Descolagem -> Concluído
```

"Táxi" é o avião a andar no chão. As estradas por onde anda são as *taxiways*.

Só intervéns no primeiro passo. O resto é automático.

### 4.4 Como jogar

1. Clica num voo na lista à esquerda, ou no próprio avião.
2. Escolhe pista e portão. Verde está livre, laranja está ocupado e vermelho é incompatível.
3. Clica em **Atribuir Voo**, ou carrega em Enter.
4. Passa ao voo seguinte.

| Tecla | Faz |
|---|---|
| Enter | Atribuir |
| Espaço | Pausa |
| F1 | Painel de IA |
| Tab | Esconder ou mostrar a lista |
| WASD, botão direito, scroll | Mover, rodar e aproximar a câmara |

O botão **Auto IA** resolve um voo por ti.

### 4.5 Pontos e derrota (como está hoje no código)

| Acontecimento | Pontos | Segurança |
|---|---:|---:|
| Atribuir um voo | +100 | |
| Voo descola | +50 | |
| Conflito (escolha inválida) | -50 | -5 ou -10 |
| Voo desviado (sem combustível) | -80 | -25 |
| Turno sem conflitos nem desvios | +200 | |

**Perdes** com 3 voos desviados ou com a segurança a 0%. **Passas** quando todos os voos terminarem sem isso acontecer.

### 4.6 Dicas para ganhar

- **O combustível desce depressa.** Um voo com "10m" tem cerca de 30 segundos reais a 1x, não 10 minutos.
- **Começa pelos que têm menos combustível**, normalmente os `!`.
- **Usa as duas pistas ao mesmo tempo.** Cada autorização ocupa a pista 5,5 segundos (7,5 com tempestade).
- **Guarda G1 e G2 para os aviões L.** Põe os S em G5 e G6. Um portão fica ocupado 26 segundos.
- **Não cliques à toa.** Cada escolha inválida custa pontos e segurança.

### 4.7 Os 4 níveis

| Nível | Voos | Dificuldade |
|---|---:|---|
| 1. Manhã Calma | 7 | Aprender |
| 2. Hora de Ponta | 11 | Aparecem aviões L e um troço bloqueado |
| 3. Tempestade Nocturna | 14 | Pista 27R fechada |
| 4. Gestão Adaptativa | 16 | Devia adaptar-se ao jogador. **É o teu P3.4** |

> **Problema encontrado: o nível 3 não se consegue ganhar cumprindo as regras.** Com tempestade só há uma pista, ocupada 7,5 s por cada voo. O combustível máximo (17,5) dura cerca de 55 s. Nesse tempo cabem no máximo 8 aterragens, mas há 14 voos: pelo menos 6 são desviados, e com 3 já se perde. Só se passa mudando o clima no botão, ou desligando regras no F1. O grupo deve corrigir isto antes da defesa, por exemplo com mais combustível ou voos a chegar aos poucos.

---

## 5. A implementação

### 5.1 O desenho

```text
+---------------------+     pergunta (JSON)      +----------------------+
|  JOGO (Godot)       |  --------------------->  |  CÉREBRO (Python)    |
|  scripts/main.gd    |                          |  backend_ai/         |
|  O que se vê        |  <---------------------  |  O que pensa         |
+---------------------+     resposta (JSON)      +----------------------+
```

É como um restaurante: o jogo é a sala, o Python é a cozinha. O empregado que leva os pedidos chama-se **API**.

| Termo | O que é |
|---|---|
| **API** | Forma combinada de um programa pedir coisas a outro |
| **FastAPI** | Biblioteca Python para criar APIs |
| **Endpoint** | Um "balcão" da API com função própria, como `/api/predict-delay` |
| **JSON** | Formato de texto para trocar dados |
| **localhost:8000** | O endereço do Python, no teu próprio computador. Não precisa de internet |

**Exemplo do que será o P3.3.** O jogo pergunta:

```json
{"hora_dia": 18, "classe_aeronave": "L", "codigo_clima": 3, "vento_kmh": 52,
 "ocupacao_pistas": 2, "ocupacao_portoes": 5, "atraso_voo_anterior": 10}
```

E o Python responde algo como:

```json
{"risco": "Alto", "minutos": 29.1}
```

### 5.2 Uma tempestade, do princípio ao fim (o plano)

1. O vento sobe para 52 km/h.
2. **Lógica:** a R1 fecha a pista 27R.
3. **ML:** recalcula os atrasos previstos. Há voos acima de 20 min.
4. **Lógica:** a R6 pede uma reorganização.
5. **CSP:** encontra novas pistas e portões sem conflitos.
6. **Pesquisa:** o A\* calcula os novos caminhos.
7. O jogo mostra tudo, e o botão "Porquê esta decisão?" explica.

Este exemplo mostra como os cinco domínios trabalham juntos. Vale a pena sabê-lo de cor.

### 5.3 O que existe mesmo hoje

O painel F1 já parece ter IA, mas quase tudo ainda é provisório. **Convém saberes isto antes da defesa.** O enunciado avisa que "não basta colocar um botão com o nome de IA".

| Parte | Hoje | Falta |
|---|---|---|
| Cenário 3D, aviões, interface | Funciona | |
| Bloqueios por classe, pista, portão e tempestade | Funciona, com `if` simples no jogo | Motor lógico real |
| "Auto IA" e "Reorganizar IA (CSP)" | Escolhem o voo mais urgente e o primeiro portão livre. **Não há CSP** | OR-Tools |
| Algoritmos de pesquisa no F1 | Os "nós expandidos" são **números inventados**. A rota tem dois formatos fixos, e o `w` não a altera | NetworkX |
| "IA Rival" | Ganha **75 pontos a cada 6,5 segundos**. Não joga | Agentes A e B |
| Risco no cartão do voo | **Sorteado ao acaso** (Emergência é sempre Alto) | O teu P3.3 |
| Separador "Modelo ML" | Texto fixo | O teu P3.5 |
| Atrasos | **Não são medidos.** Todo o voo concluído conta como pontual | Necessário para o P3.4 |
| Servidor Python (FastAPI) | Não existe | Pessoa 1 |
| Dataset e modelos de ML | **Feito, com testes a passar** | |

Isto reflecte a branch actual e a `main`. Os colegas podem ter trabalho por enviar: pergunta-lhes.

### 5.4 Mapa das pastas

```text
scripts/main.gd              Todo o jogo
shared/airport_layout.json   Mapa: pistas, portões e caminhos
backend_ai/
  training/                  Os teus programas (gerar dados, treinar)
  data/                      O dataset e as métricas
  models/                    Os modelos treinados (.joblib)
  tests/                     Os teus testes
docs_relatorio/              Os teus gráficos
doc/                         Documentação e backlog
```

---

## 6. O que já fizeste (P3.1 e P3.2)

### 6.1 P3.1: criar os dados

**Ficheiro:** [generate_dataset.py](../../backend_ai/training/generate_dataset.py)

Não temos dados reais de um aeroporto, por isso o programa inventa 4000 voos **realistas**. Chamam-se **dados sintéticos**. Para cada voo:

1. Sorteia as condições: hora, classe, clima, vento, pistas e portões ocupados, atraso do voo anterior.
2. Calcula o atraso com regras nossas.
3. Junta acaso, para não ser perfeito.
4. Converte minutos em risco: até 5 é Baixo, até 20 é Médio, acima é Alto.

**Exemplo da conta**, para o voo da secção 3.4:

| Parcela | Minutos |
|---|---:|
| Base | -1,0 |
| 2 pistas ocupadas × 2,5 | +5,0 |
| 3 portões acima de 2 × 1,8 | +5,4 |
| 35% do atraso anterior (10 min) | +3,5 |
| Tempestade | +6,0 |
| Vento acima de 45, com 2 pistas cheias | +8,0 |
| Avião L com 4 ou mais portões ocupados | +6,0 |
| **Total, sem o acaso** | **32,9** |

O modelo previu 29,1 **sem nunca ver esta fórmula**. Só viu exemplos.

**O que é a seed?** Um número (42) que fixa os sorteios. Com a mesma seed, saem sempre os mesmos dados, e qualquer pessoa pode repetir a experiência.

### 6.2 P3.2: treinar os modelos

**Ficheiro:** [train_models.py](../../backend_ai/training/train_models.py)

1. Lê o CSV.
2. Separa 80% para treino e 20% para teste, mantendo a proporção de cada risco (**estratificação**).
3. Converte texto em números, porque os modelos só entendem números. A classe S, M, L passa a 0, 1, 2. O clima passa a quatro colunas de sim ou não (***one-hot***), porque "tempestade" não é "três vezes sol".
4. Escolhe os hiperparâmetros por validação cruzada e treina os dois modelos.
5. Avalia com os 800 voos escondidos.
6. Guarda os modelos, as métricas e os gráficos.

**Um cuidado importante:** o risco e os minutos nunca entram como features. Seria dar as respostas ao aluno antes do exame. Esse erro chama-se **fuga de dados** (*data leakage*).

### 6.3 Experimenta

É a melhor forma de perceber. Na raiz do projecto:

```powershell
backend_ai/.venv/Scripts/python backend_ai/training/generate_dataset.py
backend_ai/.venv/Scripts/python backend_ai/training/train_models.py
backend_ai/.venv/Scripts/python -m unittest discover -s backend_ai/tests -v
```

Depois abre [voos_historico.csv](../../backend_ai/data/voos_historico.csv) e tenta adivinhar o risco de alguns voos antes de ver a resposta. É o que o modelo faz.

### 6.4 Pontos fracos (assume-os na defesa)

- **Os dados são sintéticos.** Provamos que o modelo aprende as nossas regras, não que prevê atrasos reais.
- **Só apanha 53% dos voos de risco Alto.** Há poucos exemplos, e parte dos atrasos é puro acaso.
- **Há algum sobreajuste** (83,5% no treino, 77,5% no teste).

Mais detalhe em [P3.1-dataset.md](P3.1-dataset.md) e [P3.2-treino-modelos.md](P3.2-treino-modelos.md).

---

## 7. O que falta fazer (P3.3 a P3.7)

| Tarefa | Em palavras simples | Depende de |
|---|---|---|
| **P3.3** | O jogo pergunta ao teu modelo o risco de cada voo, em vez de o sortear | Servidor da Pessoa 1 |
| **P3.4** | No fim do turno, classifica o jogador (Iniciante, Intermédio, Avançado) e ajusta o nível seguinte | O jogo medir atrasos |
| **P3.5** | Mostrar as métricas reais no separador "Modelo ML" do F1 | Servidor da Pessoa 1 |
| **P3.6** | Correr 30 simulações automáticas e comparar agentes e algoritmos | Pessoas 1 e 2 |
| **P3.7** | Tabelas e gráficos finais, e registos das partidas | P3.6 |

**Ponto de situação:** a parte em Python do P3.3, P3.4 e P3.5 já está feita e testada (`ml_engine.py`). Falta ligá-la ao servidor e ao jogo. Ver [P3.3-a-P3.5-ml-engine.md](P3.3-a-P3.5-ml-engine.md).

**Exemplo de adaptação (P3.4):**

| Jogador | Desempenho | Nível seguinte |
|---|---|---|
| Iniciante | Muitos atrasos e conflitos | Menos voos, mais combustível |
| Avançado | Quase sem erros | Mais voos, mais tempestades |

A adaptação é uma das regras pedagógicas do enunciado (a número 7). Mostrar dois jogadores diferentes a receberem níveis diferentes seria uma boa demonstração.

**A decidir em grupo:**

- **Atraso do voo anterior:** o modelo precisa deste valor, mas o jogo ainda não o calcula.
- **O nível 3 impossível** (secção 4.7).
- **A grelha de avaliação:** o enunciado traz duas. Numa, ML vale 15 e testes, relatório e defesa valem 10. Na outra, ML vale 20, testes 10, e relatório e defesa 10. O nosso backlog mistura as duas (soma 105). Convém perguntar ao professor qual conta.

---

## 8. Preparar a defesa

### Os 6 desafios obrigatórios

| # | O professor pede | Quem responde |
|---|---|---|
| 1 | Jogar contra o sistema | Pessoa 2 |
| 2 | Explicar como o agente escolhe | Pessoa 2 |
| 3 | Mudar um parâmetro da pesquisa | Pessoa 1 |
| 4 | Mostrar uma restrição ou regra | Pessoa 2 |
| **5** | **Mostrar como o ML foi treinado** | **Tu** |
| 6 | Explicar uma decisão | Todos |

A defesa é **individual**, por isso convém saberes o essencial de tudo (parte 2).

### O teu discurso em 1 minuto

> "Fiz a parte de aprendizagem automática. Gerámos 4000 voos sintéticos com sete variáveis, como clima, vento e ocupação das pistas. Treinei dois modelos: uma árvore de decisão, que classifica o risco em Baixo, Médio ou Alto, e uma random forest, que prevê os minutos. Usei 80% dos dados para treino e 20% para teste, e escolhi os hiperparâmetros por validação cruzada. A árvore acerta 77,5%, contra 50% de um modelo trivial, e o erro médio nos minutos é 2,65. O ponto fraco é o risco Alto: só apanha 53%, porque há poucos exemplos."

Não o decores. Treina até o conseguires dizer por palavras tuas.

### Perguntas prováveis

**Porquê uma árvore de decisão?**
Porque se explica. Consigo mostrar as perguntas que levaram a cada resposta. O próprio enunciado diz que chega.

**Porquê random forest nos minutos?**
A média de 100 árvores é mais estável do que uma só. Aí a explicação passo a passo era menos importante.

**Os dados são reais?**
Não, são sintéticos. O modelo aprende as regras que definimos, com acaso à mistura.

**Então, se vocês criaram as regras, para que serve o ML?**
O modelo nunca vê as regras, só os exemplos, e chegou perto delas: descobriu um limite de vento de 44,4 quando o nosso era 45. Com dados reais, o mesmo processo funcionaria sem conhecermos as regras.

**Porque não chega a accuracy?**
Porque só 8% dos voos são de risco Alto. Ignorá-los quase não baixaria a accuracy, mas seria grave. O F1 mostra esse problema.

**O que é overfitting? O vosso modelo tem?**
É decorar em vez de aprender. Tem algum: 83,5% no treino e 77,5% no teste. Limitámos a profundidade da árvore para o controlar.

**Como o melhorariam?**
Com mais exemplos de risco Alto, dados de partidas reais, ou uma random forest também na classificação.

**Onde é que o ML influencia o jogo?**
No plano, em três sítios: o risco no cartão do voo, a regra R6 (mais de 20 min previstos leva a reorganizar) e a dificuldade do nível seguinte. *Só digas que funciona depois de P3.3 e P3.4 estarem ligados.*

### Testa-te

Responde em voz alta, sem olhar:

1. Qual é a diferença entre classificação e regressão?
2. Porque se guardam 20% dos dados?
3. O que significa um recall de 53% no risco Alto?
4. Porque é que a hora do dia tem importância quase zero?
5. Qual é a diferença entre Dijkstra e A\*?
6. Quais são as três peças de um CSP?

<details>
<summary>Ver respostas</summary>

1. Classificação prevê uma categoria; regressão prevê um número.
2. Para avaliar com voos que o modelo nunca viu e perceber se aprendeu ou decorou.
3. De cada 100 voos que eram mesmo de risco Alto, o modelo identifica cerca de 53.
4. A hora só actua enchendo pistas e portões, e isso o modelo já vê directamente.
5. O A\* soma uma estimativa do que falta até ao destino, por isso explora menos nós.
6. Variáveis, domínios e restrições.

</details>

---

## 9. Glossário

| Termo | Significado |
|---|---|
| **Accuracy** | Percentagem de respostas certas |
| **Agente** | Algo que percebe, decide e age |
| **Backend / frontend** | A parte que pensa / a parte que se vê |
| **Branch** | Cópia de trabalho do código no Git. A tua é `feat/paulo.capemba` |
| **CSP** | Problema de encontrar valores que respeitem restrições |
| **F1-score** | Equilíbrio entre precision e recall |
| **F1 (tecla)** | Abre o painel de IA. Nada a ver com o F1-score |
| **Feature** | Variável de entrada do modelo |
| **Godot** | Programa usado para fazer o jogo |
| **Headless** | Correr sem abrir a parte gráfica |
| **Heurística** | Palpite informado que orienta a pesquisa |
| **Hiperparâmetro** | Configuração escolhida antes do treino |
| **joblib** | Formato em que os modelos são guardados |
| **MAE** | Erro médio, em minutos |
| **Overfitting** | Decorar os exemplos em vez de aprender |
| **scikit-learn** | Biblioteca Python de ML que usamos |
| **Seed** | Número que fixa os sorteios, para se poder repetir |
| **Turnaround** | Tempo do avião no portão, entre chegar e partir |
| **venv** | Pasta com as bibliotecas Python só deste projecto |
