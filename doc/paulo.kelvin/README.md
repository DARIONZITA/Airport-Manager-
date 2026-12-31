# Trabalho de paulo.kelvin (Pessoa 2)

CSP, agentes lógicos, agentes inteligentes e duelo espelhado.

| Tarefa | Ficheiro | Estado |
|---|---|---|
| P2.1 a P2.4 CSP (OR-Tools) | `backend_ai/engines/csp_engine.py` | Python feito |
| P2.5 e P2.6 Regras R1-R6 e prova | `backend_ai/engines/logic_engine.py` | Python feito |
| P2.7 Agentes A e B | `backend_ai/engines/agents_engine.py` | Python feito |
| P2.8 Duelo espelhado | `backend_ai/engines/mirror_sim.py` | Python feito |
| Endpoints | `main.py` chama os meus motores | Feito |
| Ligação ao jogo (botões do F1, placar) | `scripts/main.gd` | Por fazer, depois do cliente HTTP |

## Instalar e testar (PowerShell, na raiz)

```powershell
backend_ai/.venv/Scripts/python -m pip install -r backend_ai/requirements-ml.txt -r backend_ai/requirements-p2.txt
backend_ai/.venv/Scripts/python -m unittest discover -s backend_ai/tests -v
backend_ai/.venv/Scripts/python -m backend_ai.engines.mirror_sim
```

## Como funciona (para a defesa)

- **CSP:** por voo, variáveis instante, pista e portão. `NoOverlap` por pista e por portão.
  Se não der para servir todos, o estado é `INFEASIBLE` e o plano é parcial.
- **Regras:** factos + regras + encadeamento progressivo, com cadeia de prova.
  R1v (liga a pista interditada a cada voo) e R2a/R2b são divisões nossas.
- **Agente A:** regras, risco de ML, CSP e A*. **Agente B:** fila de chegada, primeiro lugar livre e BFS.
- **ML no Agente A:** um voo de risco Alto ganha mais 1 de peso no objectivo do CSP.

## Ligação ao servidor

O `main.py` chama `logic_engine.evaluate_rules`, `csp_engine.solve_schedule` e `mirror_sim.step`,
com os formatos de `backend_ai/schemas.py`.

No `/api/mirror/step`, `tick` é o número de segundos de jogo desde o início do nível.
`tick = 0` reinicia o duelo e leva os voos em `new_flights`.

## Para a Pessoa 3 (comparações do P3.6)

```python
from backend_ai.engines.mirror_sim import cenario, duelo
resultado = duelo(cenario(nivel=2, seed=1))   # {"A": {...}, "B": {...}}
# chaves: score, concluidos, desviados, atraso_medio, seguranca
```

## Resultados do duelo (mesmos voos para os dois)

| Chegadas | Nível | Agente A | Agente B |
|---|---|---|---|
| Todos de uma vez | 1 | 0 desvios | 0 desvios |
| | 2 | 0 desvios | 3 desvios |
| | 3 (tempestade) | 3 desvios | 3 desvios |
| | 4 | 3 desvios | 3 desvios |
| Uma a cada 8 s | 1 a 4 | 0 desvios | 0 desvios |

## Problemas a decidir em grupo

- No jogo actual os voos aparecem todos ao mesmo tempo e o Modo Demonstração perde nos níveis 2, 3 e 4.
  Chegadas espaçadas resolvem, mas então A e B empatam. Falta afinar o intervalo ou o combustível.
- O `main.gd` ainda não chama `/api/schedule`, `/api/evaluate-rules` nem `/api/mirror/step`.
- O duelo do Python é uma aproximação: cada voo conclui 21 s depois de autorizado.
