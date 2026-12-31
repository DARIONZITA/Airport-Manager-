Analyzed airport_layout.json:L25-73

Aqui está o **mapa completo do grafo das estradas (*taxiways* e pistas)** já definido em [airport_layout.json](file:///c:/Users/DELL/OneDrive/Documents/airplane-manager/shared/airport_layout.json), com os **27 nós** e **29 arestas** alinhados 1-para-1 com as coordenadas `(x, z)` do cenário 3D no Godot:

### 1. Mapa Espacial do Aeroporto (Vista de Cima)

```text
x =     -68       -30    -24    -18     -6      6     12     18     30      45
        (W)       (G1)   (C1)   (G2)   (G3)   (G4)   (C2)   (G5)   (G6)     (E)
z=-6.5             G1            G2     G3     G4            G5     G6           [PORTÕES]
                   |             |      |      |             |      |
z=+6.5  A_W ------A_G1---A_C1---A_G2---A_G3---A_G4---A_C2---A_G5---A_G6----- A_E  [TWY_A Norte]
         |                |                           |                      |
z=+16.0 B_W ------------ B_C1 ---------------------- B_C2 ----------------- B_E  [TWY_B Sul]
         |                |                           |                      |
z=+28.0 R09_W ---------- R09_C1 -------------------- R09_C2 --------------- R09_E [RWY-09L]
         |                                            |                      |
z=+52.0 R27_W -------------------------------------- R27_C2 --------------- R27_E [RWY-27R]
```

---

### 2. Diagrama do Grafo (`NetworkX`)

```mermaid
graph TB
    subgraph Portoes ["Portões de Embarque (z = -6.5)"]
        G1["G1 (-30, -6.5)"]
        G2["G2 (-18, -6.5)"]
        G3["G3 (-6, -6.5)"]
        G4["G4 (6, -6.5)"]
        G5["G5 (18, -6.5)"]
        G6["G6 (30, -6.5)"]
    end

    subgraph TWY_A ["Taxiway A - Norte (z = 6.5)"]
        A_W["A_W (-68, 6.5)"] --- A_G1["A_G1"] --- A_C1["A_C1 (-24, 6.5)"] --- A_G2["A_G2"] --- A_G3["A_G3"] --- A_G4["A_G4"] --- A_C2["A_C2 (12, 6.5)"] --- A_G5["A_G5"] --- A_G6["A_G6"] --- A_E["A_E (45, 6.5)"]
    end

    subgraph TWY_B ["Taxiway B - Sul / Desvio (z = 16.0)"]
        B_W["B_W (-68, 16)"] --- B_C1["B_C1 (-24, 16)"] --- B_C2["B_C2 (12, 16)"] --- B_E["B_E (45, 16)"]
    end

    subgraph RWY_09L ["Pista Principal RWY-09L (z = 28.0)"]
        R09_W["R09_W (-68, 28)"]
        R09_C1["R09_C1 (-24, 28)"]
        R09_C2["R09_C2 (12, 28)"]
        R09_E["R09_E (45, 28)"]
    end

    subgraph RWY_27R ["Pista Secundária RWY-27R (z = 52.0)"]
        R27_W["R27_W (-68, 52)"]
        R27_C2["R27_C2 (12, 52)"]
        R27_E["R27_E (45, 52)"]
    end

    G1 --- A_G1
    G2 --- A_G2
    G3 --- A_G3
    G4 --- A_G4
    G5 --- A_G5
    G6 --- A_G6

    A_W --- B_W --- R09_W --- R27_W
    A_C1 --- B_C1 --- R09_C1
    A_C2 --- B_C2 --- R09_C2 --- R27_C2
    A_E --- B_E --- R09_E --- R27_E
```

---

### 3. O que cada grupo de nós representa
| Prefixo / Nó | Função no Aeroporto | Quando é usado |
| :--- | :--- | :--- |
| **`G1` a `G6`** | Portões de embarque | Destino da chegada (`taxi_in`) e origem da partida (`taxi_out`). |
| **`A_G1` a `A_G6`** | Entradas dos portões na `TWY_A` | Cruzamentos em `T` para entrar/sair de cada portão. |
| **`A_W`, `A_C1`, `A_C2`, `A_E`** | Cruzamentos principais da `TWY_A` | Ligam a via norte às 4 travessas verticais (`x = -68, -24, 12, 45`). |
| **`B_W`, `B_C1`, `B_C2`, `B_E`** | Cruzamentos da `TWY_B` | **Rota alternativa** quando há obras/cones na `TWY_A`. |
| **`R09_E` / `R27_E`** | Saída Este das pistas (aterragem) | **Origem** do táxi de chegada (`landing_roll` termina em `x = 45`). |
| **`R09_W` / `R27_W`** | Cabeceira Oeste das pistas (descolagem) | **Destino** do táxi de saída (`taxi_out` vai até `x = -68` para alinhar e descolar). |
| **`R09_C1`, `R09_C2`, `R27_C2`** | Saídas rápidas intermediárias | Permitem entrar/sair das pistas pelo meio sem ir até ao fim. |

### Como calcular o peso das arestas no `NetworkX`
Para cada aresta `(u, v)` em `taxiway_graph["edges"]`:
1. **Distância base:** $\text{dist}(u, v) = \sqrt{(x_v - x_u)^2 + (z_v - z_u)^2}$ (calculada directamente a partir das coordenadas em `nodes`).
2. **Penalizações dinâmicas:**
   * Se a aresta estiver bloqueada por obras (ex.: `A_C1`–`A_G2` no Nível 2): **remover aresta** ou dar peso $\infty$ (`1e9`).
   * Se houver congestão ou chuva forte: somar `+50` ao peso da aresta afectada.