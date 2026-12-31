"""CSP do aeroporto com Google OR-Tools CP-SAT (P2.1 a P2.4).

Variáveis (por voo): instante de aterragem, pista e portão.
Domínios: 0..prazo de combustível; pistas e portões compatíveis.
Restrições: uma aterragem de cada vez por pista, um avião de cada vez por portão.
Objectivo: 1) desviar o menos possível; 2) aterrar cedo os prioritários;
3) preferir portões com menos táxi.

O tempo é contado em décimos de segundo do jogo (o CP-SAT só aceita inteiros).
"""
import math
import time

from ortools.sat.python import cp_model

from backend_ai.schemas import (WEATHER_WIND_KMH, Assignment, ScheduleRequest,
                                ScheduleResponse)

from .logic_engine import avaliar_regras, carregar_layout

# Valores iguais aos de scripts/main.gd
CONSUMO_POR_S = 0.32
OCUPACAO_PISTA_S = {2: 5.5, 3: 7.5}   # separação normal / mau tempo
OCUPACAO_PORTAO_S = 26.0

PESO_PRIORIDADE = {"Regular": 1, "VIP": 3, "Emergência": 10, "CRITICA": 10}
CUSTO_DESVIO = 100_000                 # multiplicado pelo peso do voo
TEMPO_LIMITE_S = 1.5


def _d(segundos):
    """Segundos -> décimos (inteiro, arredondado para cima)."""
    return int(math.ceil(segundos * 10 - 1e-9))


def resolver(estado, layout, tempo_limite_s=TEMPO_LIMITE_S):
    """Modelo CP-SAT. Usado pelos agentes e por solve_schedule()."""
    inicio = time.perf_counter()
    voos = estado.get("voos", [])
    restricoes = estado.get("restricoes", {})
    separar = restricoes.get("separacao", True)
    respeitar_classe = restricoes.get("classe", True)

    desactivadas = set(estado.get("regras_desactivadas", []))
    if not respeitar_classe:
        desactivadas.add("R4")
    regras = avaliar_regras(
        {"clima": estado.get("clima", {}),
         "voos": [{**v, "combustivel_min": v["combustivel"]} for v in voos]},
        layout, desactivadas)

    duracao_pista = _d(OCUPACAO_PISTA_S[regras["separacao_slots"]])
    duracao_portao = _d(estado.get("duracao_portao_s", OCUPACAO_PORTAO_S))
    pistas_livres = estado.get("pistas_livres_em_s", {})
    portoes_livres = estado.get("portoes_livres_em_s", {})

    modelo = cp_model.CpModel()
    usa_pista = {p["id"]: [] for p in layout["runways"]}
    usa_portao = {g["id"]: [] for g in layout["gates"]}
    variaveis, desviados, objectivo = {}, [], []

    for voo in voos:
        vid, classe = voo["id"], voo["classe"]
        proibidas = regras["pistas_proibidas"].get(vid, [])
        pistas = [p for p in layout["runways"]
                  if p["id"] not in proibidas
                  and (not respeitar_classe or classe in p["accepted_classes"])]
        portoes = [g for g in layout["gates"]
                   if not respeitar_classe or classe in g["accepted_classes"]]
        cedo = _d(voo.get("chega_em_s", 0))
        # Tem de aterrar antes de o combustível acabar
        tarde = int(voo["combustivel"] / CONSUMO_POR_S * 10) - 1
        if not pistas or not portoes or tarde < cedo:
            desviados.append({"voo": vid, "motivo": "sem combustível ou sem pista/portão compatível"})
            continue

        prioridade = regras["prioridades"].get(vid, voo.get("prioridade", "Regular"))
        peso = max(PESO_PRIORIDADE.get(prioridade, 1),
                   PESO_PRIORIDADE.get(voo.get("prioridade"), 1))
        if voo.get("risco_ml") == "Alto":
            peso += 1

        servido = modelo.new_bool_var(f"servido_{vid}")
        t = modelo.new_int_var(cedo, tarde, f"inicio_{vid}")

        escolha_pista = {}
        for p in pistas:
            pid = p["id"]
            b = modelo.new_bool_var(f"{vid}_{pid}")
            escolha_pista[pid] = b
            modelo.add(t >= _d(pistas_livres.get(pid, 0))).only_enforce_if(b)
            usa_pista[pid].append(modelo.new_optional_fixed_size_interval_var(
                t, duracao_pista, b, f"i_{vid}_{pid}"))

        escolha_portao = {}
        for g in portoes:
            gid = g["id"]
            b = modelo.new_bool_var(f"{vid}_{gid}")
            escolha_portao[gid] = b
            modelo.add(t >= _d(portoes_livres.get(gid, 0))).only_enforce_if(b)
            usa_portao[gid].append(modelo.new_optional_fixed_size_interval_var(
                t, duracao_portao, b, f"i_{vid}_{gid}"))
            # Distância de táxi desde a saída das pistas (x = 45)
            objectivo.append(int(abs(45 - g["position"][0]) / 10) * b)

        modelo.add(sum(escolha_pista.values()) == servido)
        modelo.add(sum(escolha_portao.values()) == servido)

        # custo = desvio, ou espera ponderada se for servido
        espera = modelo.new_int_var(0, tarde, f"espera_{vid}")
        modelo.add(espera == t).only_enforce_if(servido)
        modelo.add(espera == 0).only_enforce_if(~servido)
        objectivo.append(peso * espera)
        objectivo.append(CUSTO_DESVIO * peso * (1 - servido))
        variaveis[vid] = (servido, t, escolha_pista, escolha_portao)

    if separar:
        for intervalos in usa_pista.values():
            modelo.add_no_overlap(intervalos)
    for intervalos in usa_portao.values():
        modelo.add_no_overlap(intervalos)

    modelo.minimize(sum(objectivo))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = tempo_limite_s
    solver.parameters.num_workers = 8
    solver.parameters.random_seed = 42
    codigo = solver.solve(modelo)

    atribuicoes = []
    if codigo in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        for vid, (servido, t, pistas, portoes) in variaveis.items():
            if not solver.boolean_value(servido):
                desviados.append({"voo": vid, "motivo": "não há vaga antes de acabar o combustível"})
                continue
            atribuicoes.append({
                "voo": vid,
                "pista": next(p for p, b in pistas.items() if solver.boolean_value(b)),
                "portao": next(g for g, b in portoes.items() if solver.boolean_value(b)),
                "inicio_s": solver.value(t) / 10,
            })
    atribuicoes.sort(key=lambda a: a["inicio_s"])

    if codigo not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        status = solver.status_name(codigo)
    elif desviados:
        status = "INFEASIBLE"          # não dá para servir todos; o plano é parcial
    else:
        status = solver.status_name(codigo)

    return {
        "status": status,
        "objective": solver.objective_value if atribuicoes else None,
        "assignments": atribuicoes,
        "conflicts": desviados,
        "regras": regras,
        "solve_ms": round((time.perf_counter() - inicio) * 1000, 1),
    }


def solve_schedule(request: ScheduleRequest) -> ScheduleResponse:
    """Chamada por POST /api/schedule (main.py)."""
    layout = carregar_layout()
    tempestade = request.weather == 3
    vento = request.wind_kmh if request.wind_kmh is not None else WEATHER_WIND_KMH[request.weather]
    clima = {"vento_kmh": vento,
             "chuva": request.rain or ("forte" if tempestade else "nenhuma")}
    if request.visibility_m is not None:
        clima["visibilidade_m"] = request.visibility_m

    # Pistas e portões fora do pedido (ou interditados) saem dos domínios
    layout["runways"] = [p for p in layout["runways"]
                         if p["id"] in request.available_runways
                         and p["id"] not in request.blocked_runways]
    layout["gates"] = [g for g in layout["gates"] if g["id"] in request.available_gates]

    voos = [{"id": f.id, "classe": f.classe, "prioridade": f.prioridade,
             "combustivel": f.combustivel_min} for f in request.flights
            if f.estado == "radar"]
    ocupados = request.occupied_gates if request.enforce_separation else []
    plano = resolver({
        "voos": voos, "clima": clima,
        "portoes_livres_em_s": {g: request.gate_duration_s for g in ocupados},
        "duracao_portao_s": request.gate_duration_s,
        "restricoes": {"separacao": request.enforce_separation,
                       "classe": request.enforce_class},
        "regras_desactivadas": [] if request.enforce_r1 else ["R1"],
    }, layout, request.timeout_s)

    eta = {f.id: f.eta for f in request.flights}
    prioridades = {v["id"]: plano["regras"]["prioridades"].get(v["id"], v["prioridade"])
                   for v in voos}
    atribuicoes = []
    for a in plano["assignments"]:
        slot = int(a["inicio_s"] // request.slot_duration_s)
        atribuicoes.append(Assignment(
            voo=a["voo"], pista=a["pista"], portao=a["portao"], slot=slot,
            atraso_slots=max(0, int(slot - eta[a["voo"]])),
            prioridade=prioridades[a["voo"]]))
    status = plano["status"]
    return ScheduleResponse(
        assignments=atribuicoes,
        status=status if status in ("OPTIMAL", "FEASIBLE") else "INFEASIBLE",
        conflicts=[f"{c['voo']}: {c['motivo']}" for c in plano["conflicts"]],
        solve_ms=plano["solve_ms"],
        objective_value=plano["objective"],
    )
