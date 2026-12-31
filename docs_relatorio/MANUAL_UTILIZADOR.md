# Manual de Utilizador: Airport Manager 3D

És o controlador de tráfego de um aeroporto. Escolhes a pista e o portão de cada avião antes que o combustível acabe, enquanto uma IA rival gere os mesmos voos.

**Conteúdo:** [1. Instalar](#1-instalar) · [2. Abrir o jogo](#2-abrir-o-jogo) · [3. Como jogar](#3-como-jogar) · [4. O ecrã](#4-o-ecrã) · [5. Regras e pontos](#5-regras-e-pontos) · [6. Níveis](#6-níveis) · [7. Modo Demonstração](#7-modo-demonstração) · [8. Painel F1](#8-painel-f1) · [9. Controlos](#9-controlos) · [10. Problemas comuns](#10-problemas-comuns)

## 1. Instalar

Só é preciso fazer isto uma vez. As instruções são para Windows, com ligação à internet.

**1. Instala o Python e o Godot.** Abre o PowerShell e corre:

```powershell
winget install Python.Python.3.15
winget install GodotEngine.GodotEngine
```

Fecha o PowerShell no fim, para ele reconhecer o Python.

**2. Descarrega o projecto.** Na [página do repositório](https://github.com/DARIONZITA/Airport-Manager-), escolhe **Code > Download ZIP** e extrai a pasta.

**3. Abre o PowerShell na pasta do projecto**, a que tem o ficheiro `project.godot`. No Explorador de Ficheiros, escreve `powershell` na barra de endereço e carrega em Enter.

**4. Instala as bibliotecas.** Pode demorar vários minutos.

```powershell
python -m venv backend_ai/.venv
backend_ai/.venv/Scripts/python -m pip install -r backend_ai/requirements-ml.txt -r backend_ai/requirements-p2.txt
```

**5. Prepara os modelos 3D:**

```powershell
$godot = (Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\GodotEngine*\Godot*_win64.exe").FullName
Start-Process $godot "--path . --import" -Wait
```

Está pronto quando o PowerShell voltar a aceitar comandos.

## 2. Abrir o jogo

São precisas duas janelas do PowerShell, ambas na pasta do projecto.

**Janela 1: servidor de IA.** Deixa-a aberta enquanto jogas.

```powershell
backend_ai/.venv/Scripts/python -m uvicorn backend_ai.main:app --port 8000
```

Está pronto quando aparece `Uvicorn running on http://127.0.0.1:8000`.

**Janela 2: jogo.**

```powershell
$godot = (Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\GodotEngine*\Godot*_win64.exe").FullName
& $godot --path .
```

No menu, escolhe **Modo Jogador** para jogar contra a IA, ou **Modo Demonstração** para ver duas IA a competir.

![Menu inicial](manual/menu.png)

Para sair, fecha a janela do jogo e carrega em `Ctrl+C` na janela do servidor.

## 3. Como jogar

### O objectivo

Os aviões chegam ao radar e ficam a voar em círculos, à espera da tua autorização. Enquanto esperam, gastam combustível. Tens de dar a cada um uma pista livre e um portão onde ele caiba, o mais depressa possível e sem erros. O nível acaba quando todos os voos estiverem tratados.

### Atribuir um voo, passo a passo

Os números da imagem correspondem aos passos 1 a 5.

![Os cinco passos no ecrã](manual/jogada-1-escolher.png)

**1. Escolhe um voo que diga "Radar".** Clica nele na lista da esquerda, ou no próprio avião, no mapa. Os que dizem "em 12s" ainda não chegaram e não podem ser atribuídos.

**2. Lê o cartão do voo**, por baixo da lista. Por exemplo:

> **AZ157 [M] • VIP • Risco Baixo (~2.4m)**
> Compatível: RWY-09L/27R | Portões G1–G4 | Fuel: 22m

É um avião médio e VIP. A IA prevê pouco risco e cerca de 2,4 minutos de atraso. Pode usar qualquer das pistas e os portões G1 a G4, e tem 22 de combustível.

**3. Escolhe a pista** na caixa "Pista". Confirma no painel da direita que está "Livre". Se disser "Ocupada (3.2s)", espera esse tempo ou usa a outra.

**4. Escolhe o portão** na caixa "Portão", ou clica nele no mapa. Procura um verde. A linha no chão mostra o caminho que o avião vai fazer.

**5. Carrega em "Atribuir Voo"** ou em Enter. Se estiver tudo certo, ganhas 100 pontos e aparece "AZ157 autorizado". Se houver um erro, aparece um aviso vermelho com o motivo e perdes pontos. O voo continua no radar e podes tentar de novo.

**6. Passa logo ao voo seguinte.** O avião faz o resto sozinho.

### O que acontece ao avião depois

| Estado na lista | O que está a fazer |
|---|---|
| **em 12s** | Ainda não chegou |
| **Radar** | À espera da tua autorização, a gastar combustível |
| **Aprox.** e **Pista** | A aproximar-se e a aterrar |
| **Táxi** | A caminho do portão |
| **Portão** | A ser abastecido |
| **Saída** e **Descol.** | A voltar à pista e a descolar |
| **OK** | Terminado: contam os pontos da descolagem |
| **Desviado** | Ficou sem combustível e foi para outro aeroporto |

Só tens de agir quando o voo está em **Radar**.

### Que voo atender primeiro

1. **Os que têm menos combustível.** À velocidade 1x, 10 de combustível duram cerca de 30 segundos. Um voo desviado custa 80 pontos e 25% de segurança.
2. **As emergências (`!`)**, porque chegam quase sempre com pouco combustível.
3. **Os grandes (`L`)**, se o G1 ou o G2 estiver livre, porque não têm alternativa.
4. **Os restantes, por ordem de chegada.** Autoriza cada um até 10 segundos depois de chegar, à velocidade 1x, para contar como pontual.

O `*` dos voos VIP serve para os reconheceres: não dá pontos extra.

### Que pista e portão escolher

A regra é **usar o portão mais limitado que sirva**, para deixar os outros livres:

| Avião | Portão a tentar primeiro | Pista |
|---|---|---|
| **S** | G5 ou G6 | A que estiver livre, de preferência a RWY-27R |
| **M** | G3 ou G4 | A que estiver livre, de preferência a RWY-27R |
| **L** | G1 ou G2 | RWY-09L, a única possível |

Em tempestade, a RWY-27R fecha e todos têm de usar a RWY-09L.

### Exemplo: o início do nível 1

| Momento | Voo | Boa escolha | Porquê |
|---|---|---|---|
| Início | TP150 [S] | RWY-27R, G5 | É pequeno e cabe em qualquer portão |
| 8 segundos | AZ157 [M] | RWY-27R, G3 | A pista já está livre outra vez |
| 16 segundos | LX164 [S] | RWY-27R, G6 | O G5 ainda está ocupado |
| 24 segundos | IB171 [M] | RWY-27R, G4 | O G3 ainda está ocupado |

As duas primeiras jogadas, em imagens:

**Jogada 1: o TP150 é autorizado.** Ganhas 100 pontos, o voo passa a "Aprox." e o painel da direita mostra a RWY-27R ocupada durante uns segundos.

![TP150 autorizado para a RWY-27R e o G5](manual/jogada-2-autorizado.png)

**Jogada 2: escolher o portão do AZ157.** É um avião médio, por isso o G5 e o G6 ficam a vermelho. A linha contínua é o caminho até ao G3, que escolheste. A tracejada é a do TP150.

![Portões incompatíveis a vermelho](manual/jogada-3-portoes.png)

**O TP150 chega ao G5.** Os veículos de serviço vão ter com ele, enquanto o AZ157 já está a caminho do G3.

![TP150 a ser abastecido no portão](manual/jogada-4-portao.png)

**O TP150 sai.** Segue a sua rota até à cabeceira da pista para descolar. Se saiu a horas, ganhas mais 50 pontos.

![TP150 a sair para a pista](manual/jogada-5-saida.png)

### Exemplo de uma jogada errada

No nível 3 há tempestade e a RWY-27R está fechada. Se a escolheres, a jogada é recusada: aparece o aviso vermelho e perdes 50 pontos e 10% de segurança. O voo continua no radar, à espera de uma escolha válida, que aqui é a RWY-09L.

![Jogada recusada por causa da tempestade](manual/jogada-6-erro.png)

### Quando precisares de ajuda

- **Pausa (Espaço):** o tempo pára, mas podes escolher o voo, a pista e o portão com calma, e até atribuí-lo.
- **Auto IA:** escolhe o voo mais urgente, a pista e o portão, e atribui-o. Se não houver pista ou portão livre, só avisa e não perdes pontos.
- **Vel:** acelera o jogo para 2x ou 4x quando há pouco movimento. O combustível também se gasta mais depressa.
- **? Tutorial:** repete a explicação que aparece na primeira partida.

### Erros comuns

- **Insistir numa pista ocupada.** Cada tentativa custa 50 pontos e 5% de segurança. Espera pelo "Livre".
- **Pôr aviões pequenos no G1 e no G2.** Quando chegar um grande, não terá lugar.
- **Esquecer a caixa da pista ou do portão.** Mantêm a última escolha: confirma-as antes de cada voo.
- **Mudar o clima sem querer.** O botão **Clima** pode activar uma tempestade e fechar a RWY-27R.

### No fim do nível

Aparece um resumo com pontos, segurança, voos pontuais, atrasados e desviados. Se passaste, carrega em **Próximo Nível**. Se falhaste, carrega em **Tentar Novamente**. Os pontos acumulam-se de um nível para o outro.

![Resumo do nível 1](manual/fim-de-nivel.png)

Neste exemplo, os 7 voos foram autorizados (700 pontos) e descolaram a horas (350), sem nenhum erro (bónus de 200): total de 1250.

## 4. O ecrã

![Ecrã do jogo](manual/ecra-jogo.png)

| Zona | O que mostra |
|---|---|
| Barra de cima | Nível, os teus pontos, os pontos da IA rival, segurança, hora e velocidade |
| Painel esquerdo | Lista de voos, cartão do voo escolhido, pista, portão e botões |
| Painel direito | Clima, vento, estado das pistas e última rota calculada |
| Barra de baixo | Pausa, velocidade, clima, modo, câmaras, F1 e tutorial |

**Como ler um voo.** `*AZ157 [M] | 22m | Radar` é o voo AZ157, de tamanho médio, com 22 de combustível, à espera no radar. O `*` indica um voo VIP e o `!` uma emergência.

**Cores dos portões:** verde está livre, laranja está ocupado e vermelho não serve para o avião escolhido.

**Linha no chão:** é a rota calculada entre a pista e o portão. A faixa vermelha com cones, a partir do nível 2, é um troço fechado que os aviões contornam.

## 5. Regras e pontos

| Avião | Pistas | Portões |
|---|---|---|
| **S** (pequeno) | RWY-09L e RWY-27R | G1 a G6 |
| **M** (médio) | RWY-09L e RWY-27R | G1 a G4 |
| **L** (grande) | Só RWY-09L | G1 e G2 |

- Uma pista fica ocupada cerca de 6 segundos por aterragem (8 em tempestade), e um portão 26 segundos.
- Com **tempestade**, a RWY-27R fecha.
- O combustível só baixa enquanto o avião espera no radar. Se chegar a zero, o voo é **desviado**.
- Um segundo real vale meio minuto no jogo, à velocidade 1x.

| Acontecimento | Pontos | Segurança |
|---|---:|---:|
| Voo autorizado | +100 | |
| Descolagem de um voo com até 5 min de atraso | +50 | |
| Descolagem de um voo com mais de 5 min de atraso | −2 por minuto | |
| Pista ou portão ocupado | −50 | −5% |
| Pista ou portão incompatível, ou pista fechada | −50 | −10% |
| Voo desviado | −80 | −25% |
| Nível sem erros nem desvios | +200 | |

O atraso é o tempo entre a chegada do voo ao radar e a tua autorização.

**Passas o nível** quando todos os voos estiverem tratados. **Perdes** se a segurança chegar a 0% ou se 3 voos forem desviados. Não precisas de bater a IA rival para avançar.

## 6. Níveis

| Nível | Voos | Clima | Dificuldade |
|---|---:|---|---|
| 1. Manhã Calma | 7 | Sol | Só aviões S e M, com tempo para aprender |
| 2. Hora de Ponta | 11 | Entardecer | Chegadas muito seguidas, emergências e um troço fechado |
| 3. Tempestade Nocturna | 14 | Tempestade | Só há uma pista |
| 4. Gestão Adaptativa | 12 a 20 | Noite, com possível tempestade | Ajusta-se ao teu desempenho |

No fim de cada nível, o jogo classifica-te como **Iniciante**, **Intermédio** ou **Avançado**. O nível 4 usa a última classificação para decidir o número de voos, o ritmo, o combustível e a probabilidade de tempestade.

## 7. Modo Demonstração

Duas IA gerem os mesmos voos, sem precisares de fazer nada:

- **Agente A:** usa regras lógicas, planeamento, previsão de atrasos e a melhor rota.
- **Agente B:** escolhe a primeira opção livre, sem planear.

A barra de cima compara os pontos dos dois. Os aviões que vês são comandados pelo piloto automático do jogo; o duelo entre A e B é calculado no servidor.

![Modo Demonstração](manual/modo-demonstracao.png)

Podes mudar de modo a qualquer momento, no botão **Modo**.

## 8. Painel F1

Carrega em **F1** para ver e alterar a IA enquanto jogas. O separador "Modelo ML" pode estar escondido: usa a seta à direita dos separadores.

![Painel F1](manual/painel-f1.png)

| Separador | O que podes fazer |
|---|---|
| **Pesquisa** | Trocar o algoritmo de rota (A*, Dijkstra, Greedy, BFS ou DFS), mudar o peso heurístico e comparar nós, distância e tempo |
| **CSP & Regras** | Ligar e desligar restrições, forçar uma tempestade e pedir à IA que atribua o próximo voo |
| **Agente & Prova** | Ver, em "Porquê esta decisão?", as razões da última atribuição |
| **Modelo ML** | Consultar a qualidade dos modelos que prevêem os atrasos |

## 9. Controlos

| Acção | Controlo |
|---|---|
| Escolher avião ou portão | Botão esquerdo do rato |
| Atribuir o voo escolhido | Enter |
| Pausa | Espaço |
| Rodar a câmara | Botão direito do rato e arrastar |
| Aproximar ou afastar | Roda do rato |
| Mover o mapa | W, A, S, D ou setas |
| Esconder ou mostrar a lista de voos | Tab |
| Abrir ou fechar o painel de IA | F1 |
| Velocidade 1x, 2x ou 4x | Botão **Vel** |
| Vistas prontas | Botões **Global**, **Torre** e **Pistas** |

## 10. Problemas comuns

| Problema | Solução |
|---|---|
| "IA Rival: indisponível" ou rota com "[Local]" | O servidor está desligado. Liga-o (parte 2). O jogo funciona sem ele, mas sem rival, previsão de atraso nem adaptação. |
| Modelo ML diz "Servidor de IA desligado" | Liga o servidor, fecha o painel e volta a abri-lo com F1. |
| O servidor diz que o endereço 8000 já está em uso | Já há um servidor ligado. Usa esse, ou fecha a outra janela. |
| `python` não é reconhecido | Fecha e volta a abrir o PowerShell. Se continuar, reinstala o Python. |
| "No module named..." ao ligar o servidor | Repete o passo 4 da instalação. |
| Faltam modelos 3D | Repete o passo 5 da instalação. |
| O jogo está lento | Fecha outros programas ou reduz a janela do jogo. |
| O voo não é atribuído | Lê a mensagem por baixo dos botões: diz se a pista ou o portão está ocupado, ou se o voo ainda não chegou. |
