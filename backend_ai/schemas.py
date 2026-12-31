"""P1.1 — Modelos Pydantic para os pedidos e respostas da API REST.

Valida os formatos e os intervalos dos JSONs trocados entre o Godot 4 (`scripts/main.gd`)
e o servidor FastAPI (`backend_ai/main.py`). As regras de negócio (R1–R6, CSP, ML, pesquisa)
são aplicadas nos motores/endpoints, nunca aqui.

Convenções:
- Chaves JSON em `snake_case` ASCII (sem acentos), alinhadas com o backlog e `arquitetura.md`.
- `populate_by_name=True` e `validation_alias` permitem enviar tanto os nomes da API
  (`wind_kmh`, `algorithm`) como os nomes já usados no Godot (`vento_kmh`, `weather_mode`,
  `class`, `fuel`, `priority`), sem obrigar o GDScript a traduzir dicionários à mão.
- Nos modelos de topo dos pedidos `extra="forbid"` apanha gralhas de escrita (resposta 422).
  Nos sub-modelos de voos (`Flight`) `extra="ignore"` deixa passar dicionários inteiros do
  Godot, que trazem campos extra (`orbit_angle`, `y_off`, `risk`, ...).
"""
from __future__ import annotations

from typing import Any, Literal, Union

from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    Field,
    computed_field,
    field_validator,
    model_validator,
)

# ---------------------------------------------------------------------------
# Tipos partilhados e normalizadores
# ---------------------------------------------------------------------------

AircraftClass = Literal["S", "M", "L"]
RiskLevel = Literal["Baixo", "Medio", "Alto"]
ScheduleStatus = Literal["OPTIMAL", "FEASIBLE", "INFEASIBLE"]
DifficultyProfile = Literal["Iniciante", "Intermédio", "Avançado"]
SearchAlgorithm = Literal["BFS", "DFS", "Dijkstra", "Greedy", "A*"]

# Códigos iguais a `weather_mode` em scripts/main.gd e `codigo_clima` em generate_dataset.py
# 0: Sol, 1: Entardecer, 2: Noite, 3: Tempestade
WEATHER_NAMES: dict[int, str] = {0: "Sol", 1: "Entardecer", 2: "Noite", 3: "Tempestade"}
WEATHER_WIND_KMH: dict[int, float] = {0: 18.0, 1: 24.0, 2: 14.0, 3: 52.0}

_WEATHER_ALIASES: dict[str, int] = {
    "sol": 0, "sol limpo": 0, "clear": 0, "normal": 0, "sun": 0,
    "entardecer": 1, "tarde": 1, "sunset": 1, "evening": 1,
    "noite": 2, "nocturno": 2, "night": 2,
    "tempestade": 3, "tempestade!": 3, "storm": 3, "chuva": 3, "rain": 3,
}

_ALGORITHM_ALIASES: dict[str, str] = {
    "bfs": "BFS", "breadth first": "BFS", "breadth-first": "BFS", "breadth_first_search": "BFS",
    "dfs": "DFS", "depth first": "DFS", "depth-first": "DFS", "depth_first_search": "DFS",
    "dijkstra": "Dijkstra", "ucs": "Dijkstra", "uniform cost": "Dijkstra",
    "dijkstra (ucs)": "Dijkstra", "uniform-cost": "Dijkstra",
    "greedy": "Greedy", "greedy best-first": "Greedy", "greedy best first": "Greedy",
    "greedy best-first search": "Greedy", "greedy_best_first": "Greedy",
    "a*": "A*", "astar": "A*", "a star": "A*", "weighted a*": "A*",
    "a* (weighted)": "A*", "weighted a* (w)": "A*",
}

_PRIORITY_ALIASES: dict[str, str] = {
    "regular": "Regular",
    "vip": "VIP",
    "emergencia": "Emergência", "emergência": "Emergência", "emergency": "Emergência",
    "critica": "CRITICA", "crítica": "CRITICA",
}

_RAIN_ALIASES: dict[str, str] = {
    "nenhuma": "nenhuma", "sem": "nenhuma", "sem chuva": "nenhuma", "none": "nenhuma", "seco": "nenhuma",
    "fraca": "fraca", "fraco": "fraca", "light": "fraca", "leve": "fraca", "moderada": "fraca",
    "forte": "forte", "heavy": "forte", "intensa": "forte", "storm": "forte",
}


def normalizar_weather(valor: Any) -> Any:
    """Aceita código 0–3 ou nome ('Sol', 'Tempestade', ...) e devolve int 0–3."""
    if isinstance(valor, bool):
        return 3 if valor else 0  # True em `storm_active` equivale a tempestade
    if isinstance(valor, str):
        texto = valor.strip().lower()
        if texto.isdigit():
            return int(texto)
        if texto in _WEATHER_ALIASES:
            return _WEATHER_ALIASES[texto]
        raise ValueError(f"Clima desconhecido: {valor!r}. Use 0 (Sol), 1 (Entardecer), 2 (Noite) ou 3 (Tempestade).")
    return valor


def normalizar_algoritmo(valor: Any) -> Any:
    """Normaliza rótulos do OptionButton do F1 ('A* (Weighted)', 'Dijkstra (UCS)', ...) para os 5 canónicos."""
    if isinstance(valor, str):
        chave = valor.strip().lower()
        if chave in _ALGORITHM_ALIASES:
            return _ALGORITHM_ALIASES[chave]
        raise ValueError(
            f"Algoritmo desconhecido: {valor!r}. Válidos: BFS, DFS, Dijkstra, Greedy, A*."
        )
    return valor


def normalizar_pista(valor: str) -> str:
    """'09L' -> 'RWY-09L'; '27R' -> 'RWY-27R'; mantém IDs já completos em maiúsculas."""
    texto = valor.strip().upper()
    if texto in ("09L", "27R"):
        return f"RWY-{texto}"
    if texto.startswith("RWY") and "-" not in texto and len(texto) > 3:
        return "RWY-" + texto[3:]
    return texto


def normalizar_pistas(valor: list[str]) -> list[str]:
    """Normaliza lista de pistas e remove duplicados preservando a ordem."""
    vistas: set[str] = set()
    saida: list[str] = []
    for item in valor:
        p = normalizar_pista(item)
        if p not in vistas:
            vistas.add(p)
            saida.append(p)
    return saida


def normalizar_chuva(valor: Any) -> Any:
    if valor is None:
        return None
    if isinstance(valor, bool):
        return "forte" if valor else "nenhuma"
    if isinstance(valor, str):
        chave = valor.strip().lower()
        if chave in _RAIN_ALIASES:
            return _RAIN_ALIASES[chave]
        raise ValueError(f"Chuva desconhecida: {valor!r}. Use 'nenhuma', 'fraca' ou 'forte'.")
    return valor


# ---------------------------------------------------------------------------
# Base models
# ---------------------------------------------------------------------------


class ApiModel(BaseModel):
    """Modelo estrito para contratos da API (rejeita campos desconhecidos nos pedidos)."""

    model_config = ConfigDict(
        populate_by_name=True,
        str_strip_whitespace=True,
        extra="forbid",
        protected_namespaces=(),
    )


class Flight(ApiModel):
    """Voo activo. Aceita directamente um dicionário de `flights` do `scripts/main.gd`."""

    model_config = ConfigDict(
        populate_by_name=True,
        str_strip_whitespace=True,
        extra="ignore",
        protected_namespaces=(),
    )

    id: str = Field(
        min_length=1, max_length=32,
        validation_alias=AliasChoices("id", "voo", "flight_id"),
        description="Identificador do voo (ex.: 'TP155').",
    )
    classe: AircraftClass = Field(
        validation_alias=AliasChoices("class", "classe", "aircraft_class", "classe_aeronave"),
        description="Classe da aeronave: S, M ou L.",
    )
    prioridade: str = Field(
        default="Regular",
        validation_alias=AliasChoices("priority", "prioridade"),
        description="Regular, VIP, Emergência ou CRITICA.",
    )
    combustivel_min: float = Field(
        default=20.0, ge=0.0, le=200.0,
        validation_alias=AliasChoices("fuel", "combustivel_min", "combustivel", "fuel_min"),
    )
    eta: float = Field(
        default=0.0, ge=0.0,
        validation_alias=AliasChoices("eta", "slot_in", "hora_chegada"),
        description="Slot de chegada previsto (ETA em unidades de slot).",
    )
    chega_em_s: float = Field(
        default=0.0, ge=0.0,
        description="Segundos até o voo aparecer no radar (chegadas espaçadas no duelo).",
    )
    runway: str | None = Field(
        default=None,
        validation_alias=AliasChoices("runway", "pista"),
        description="Pista já atribuída (opcional), ex.: 'RWY-09L' ou '09L'.",
    )
    gate: str | None = Field(
        default=None,
        validation_alias=AliasChoices("gate", "portao"),
        description="Portão já atribuído (opcional), ex.: 'G1'.",
    )
    gate_occupied: bool = Field(
        default=False,
        validation_alias=AliasChoices("gate_occupied", "portao_ocupado"),
        description="Indica se o portão deste voo está ocupado (usado na regra R6).",
    )
    atraso_ml: float | None = Field(
        default=None, ge=0.0,
        validation_alias=AliasChoices("atraso_ml", "predicted_delay_min", "atraso_estimado_min", "atraso_min_previsto"),
        description="Atraso previsto pelo modelo ML em minutos (usado na regra R6).",
    )
    estado: str = Field(default="radar", validation_alias=AliasChoices("state", "estado"))

    @field_validator("prioridade")
    @classmethod
    def _norm_prioridade(cls, v: str) -> str:
        return _PRIORITY_ALIASES.get(v.lower(), v)

    @field_validator("runway")
    @classmethod
    def _norm_runway(cls, v: str | None) -> str | None:
        return normalizar_pista(v) if v else None

    @field_validator("gate")
    @classmethod
    def _norm_gate(cls, v: str | None) -> str | None:
        return v.upper() if v else None


# ---------------------------------------------------------------------------
# 1. POST /api/taxi-route  (P1.5)
# ---------------------------------------------------------------------------


class TaxiRouteRequest(ApiModel):
    """Pedido de rota de táxi no grafo de taxiways (`shared/airport_layout.json`)."""

    origin: str = Field(
        min_length=1, max_length=64,
        validation_alias=AliasChoices("origin", "origem"),
        description="Nó de origem ('R09_E', 'R09_C1', ...), pista ('RWY-09L'/'09L') ou portão ('G1').",
    )
    destination: str = Field(
        min_length=1, max_length=64,
        validation_alias=AliasChoices("destination", "destino"),
        description="Nó de destino (mesmas convenções de `origin`).",
    )
    algorithm: SearchAlgorithm = Field(
        default="A*",
        validation_alias=AliasChoices("algorithm", "algoritmo"),
        description="BFS, DFS, Dijkstra, Greedy ou A* (aceita também rótulos do F1).",
    )
    weight: float = Field(
        default=1.0, ge=0.0, le=3.0,
        description="Peso heurístico w do Weighted A* (0.0 a 3.0; w=0 equivale a Dijkstra).",
    )
    blocked_edges: list[Union[tuple[str, str], list[str], str]] = Field(
        default_factory=list,
        description="Arestas bloqueadas: pares ['U', 'V'] ou strings 'U-V'.",
    )
    blocked_segments: list[Literal["center", "east", "west"]] = Field(
        default_factory=list,
        description="Segmentos obstruídos do jogo (`blocked_twy_segment` em main.gd).",
    )
    weather: int = Field(
        default=0, ge=0, le=3,
        validation_alias=AliasChoices("weather", "weather_mode", "codigo_clima"),
        description="Código do clima: 0 Sol, 1 Entardecer, 2 Noite, 3 Tempestade (penalização climática nas arestas).",
    )
    wind_kmh: float | None = Field(
        default=None, ge=0.0, le=200.0,
        validation_alias=AliasChoices("wind_kmh", "vento_kmh"),
        description="Vento actual em km/h (opcional; com vento > 45 km/h penaliza aproximações à RWY-27R).",
    )
    traffic: dict[str, float] = Field(
        default_factory=dict,
        description="Tráfego/penalização extra por aresta (ex.: saída de R5 'U-V': 50.0).",
    )

    @field_validator("algorithm", mode="before")
    @classmethod
    def _val_algorithm(cls, v: Any) -> Any:
        return normalizar_algoritmo(v)

    @field_validator("weather", mode="before")
    @classmethod
    def _val_weather(cls, v: Any) -> Any:
        return normalizar_weather(v)

    @field_validator("blocked_edges")
    @classmethod
    def _val_blocked_edges(cls, v: list[Any]) -> list[Any]:
        limpas: list[Any] = []
        for item in v:
            if isinstance(item, str):
                texto = item.strip()
                if texto.lower() in ("center", "east", "west"):
                    limpas.append(texto.lower())  # movido para blocked_segments no model_validator
                    continue
                sep = "->" if "->" in texto else ("-" if "-" in texto else ("|" if "|" in texto else None))
                if sep is None:
                    raise ValueError(
                        f"Aresta bloqueada inválida: {item!r}. Use ['U', 'V'], 'U-V' ou segmento 'center'/'east'/'west'."
                    )
                partes = [p.strip() for p in texto.split(sep, 1)]
            elif isinstance(item, (list, tuple)) and len(item) == 2 and all(isinstance(x, str) for x in item):
                partes = [item[0].strip(), item[1].strip()]
            else:
                raise ValueError(f"Aresta bloqueada inválida: {item!r}. Use ['U', 'V'] ou 'U-V'.")
            if not partes[0] or not partes[1] or partes[0] == partes[1]:
                raise ValueError(f"Aresta bloqueada deve ter dois nós distintos e não vazios: {item!r}.")
            limpas.append(partes)
        return limpas

    @model_validator(mode="after")
    def _mover_segmentos_bloqueados(self) -> "TaxiRouteRequest":
        restantes: list[Any] = []
        segmentos = list(self.blocked_segments)
        for item in self.blocked_edges:
            if isinstance(item, str) and item.lower() in ("center", "east", "west"):
                if item.lower() not in segmentos:
                    segmentos.append(item.lower())  # type: ignore[arg-type]
            else:
                restantes.append(item)
        self.blocked_edges = restantes
        self.blocked_segments = segmentos
        return self

    @field_validator("traffic")
    @classmethod
    def _val_traffic(cls, v: dict[str, float]) -> dict[str, float]:
        for k, val in v.items():
            if val < 0:
                raise ValueError(f"O tráfego da aresta {k!r} não pode ser negativo ({val}).")
        return v


class TaxiRouteResponse(ApiModel):
    """Resultado da pesquisa de rota com estatísticas exactas para o separador F1 > Pesquisa."""

    path: list[str] = Field(description="Sequência ordenada de IDs de nós desde origin até destination.")
    coordinates: list[list[float]] = Field(description="Lista de coordenadas [x, z] para desenhar no 3D.")
    cost: float = Field(ge=0.0, description="Custo total da rota (distância + clima + tráfego).")
    nodes_expanded: int = Field(ge=0, description="Número exacto de nós expandidos.")
    time_ms: float = Field(ge=0.0, description="Tempo de execução da pesquisa em milissegundos.")
    algorithm: SearchAlgorithm
    weight: float
    distance: float = Field(ge=0.0, description="Comprimento geométrico (soma das distâncias euclidianas).")
    found: bool = Field(default=True, description="False se não existir rota entre origem e destino.")
    expanded_order: list[str] = Field(
        default_factory=list, description="Ordem de expansão dos nós (útil para demonstração visual)."
    )


# ---------------------------------------------------------------------------
# 2. POST /api/schedule  (P2.4)
# ---------------------------------------------------------------------------


class ScheduleRequest(ApiModel):
    """Pedido de escalonamento CSP (pistas, portões e slots) com flags do painel F1."""

    flights: list[Flight] = Field(
        default_factory=list, validation_alias=AliasChoices("flights", "voos")
    )
    available_runways: list[str] = Field(
        default_factory=lambda: ["RWY-09L", "RWY-27R"],
        validation_alias=AliasChoices("available_runways", "runways", "pistas_disponiveis"),
    )
    available_gates: list[str] = Field(
        default_factory=lambda: [f"G{i}" for i in range(1, 7)],
        validation_alias=AliasChoices("available_gates", "gates", "portoes_disponiveis"),
    )
    blocked_runways: list[str] = Field(
        default_factory=list,
        validation_alias=AliasChoices("blocked_runways", "banned_runways", "pistas_interditadas"),
        description="Pistas fora do domínio por manutenção ou regras externas.",
    )
    occupied_gates: list[str] = Field(
        default_factory=list,
        validation_alias=AliasChoices("occupied_gates", "portoes_ocupados"),
        description="Portões ocupados neste instante (respeitados quando enforce_separation=True).",
    )
    enforce_separation: bool = Field(
        default=True,
        validation_alias=AliasChoices("enforce_separation", "csp_enforce_separation"),
        description="Checkbox 'Separação mínima de pista' / NoOverlap de portões do F1.",
    )
    enforce_class: bool = Field(
        default=True,
        validation_alias=AliasChoices("enforce_class", "csp_enforce_class"),
        description="Checkbox de compatibilidade S/M/L (R4) do F1.",
    )
    enforce_r1: bool = Field(
        default=True,
        validation_alias=AliasChoices("enforce_r1", "logic_enforce_r1"),
        description="Checkbox da regra R1 (vento > 45 km/h interdita pista exposta) do F1.",
    )
    weather: int = Field(
        default=0, ge=0, le=3,
        validation_alias=AliasChoices("weather", "weather_mode", "codigo_clima"),
    )
    wind_kmh: float | None = Field(
        default=None, ge=0.0, le=200.0, validation_alias=AliasChoices("wind_kmh", "vento_kmh")
    )
    rain: str | None = Field(default=None, validation_alias=AliasChoices("rain", "chuva"))
    visibility_m: float | None = Field(
        default=None, ge=0.0, validation_alias=AliasChoices("visibility_m", "visibilidade_m")
    )
    slot_duration_s: float = Field(
        default=10.0, gt=0.0, le=120.0, description="Duração de um slot lógico em segundos (10 s em 1x)."
    )
    gate_duration_s: float = Field(
        default=26.0, gt=0.0, le=300.0, description="Tempo de ocupação de portão em segundos (26 s em main.gd)."
    )
    max_delay_slots: int = Field(
        default=12, ge=0, le=200, description="Atraso máximo em slots para a janela slot_in[i]."
    )
    timeout_s: float = Field(
        default=1.5, gt=0.05, le=5.0, description="Tempo máximo de resolução CP-SAT (arquitetura: 1.5–2.0 s)."
    )

    @field_validator("weather", mode="before")
    @classmethod
    def _val_weather(cls, v: Any) -> Any:
        return normalizar_weather(v)

    @field_validator("rain", mode="before")
    @classmethod
    def _val_rain(cls, v: Any) -> Any:
        return normalizar_chuva(v)

    @field_validator("available_runways", "blocked_runways")
    @classmethod
    def _val_runways(cls, v: list[str]) -> list[str]:
        return normalizar_pistas(v)

    @field_validator("available_gates", "occupied_gates")
    @classmethod
    def _val_gates(cls, v: list[str]) -> list[str]:
        return list(dict.fromkeys(g.upper() for g in v))


class Assignment(ApiModel):
    """Atribuição CSP `{voo, pista, portao, slot}` descrita em arquitetura.md."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore", protected_namespaces=())

    voo: str = Field(description="ID do voo.")
    pista: str = Field(description="ID da pista no layout ('RWY-09L' ou 'RWY-27R').")
    portao: str = Field(description="ID do portão ('G1' a 'G6').")
    slot: int = Field(ge=0, description="Slot de início (`slot_in[i]`).")
    atraso_slots: int = Field(default=0, ge=0, description="Atraso face ao ETA (slot - eta).")
    prioridade: str = Field(default="Regular", description="Prioridade considerada (pode ter sido elevada por R3).")

    @computed_field(alias="portão")  # type: ignore[prop-decorator]
    @property
    def portao_com_acento(self) -> str:
        """Grafia com acento usada na tabela de `arquitetura.md` (`{voo, pista, portão, slot}`)."""
        return self.portao


class ScheduleResponse(ApiModel):
    assignments: list[Assignment]
    status: ScheduleStatus
    conflicts: list[str] = Field(default_factory=list)
    solve_ms: float = Field(ge=0.0, description="Tempo de cálculo do solver em ms.")
    solver: str = Field(default="ortools-cpsat", description="'ortools-cpsat' ou 'greedy-fallback'.")
    objective_value: float | None = Field(default=None, description="Valor da função objectivo minimizada.")


# ---------------------------------------------------------------------------
# 3. POST /api/evaluate-rules  (P2.6)
# ---------------------------------------------------------------------------


class EvaluateRulesRequest(ApiModel):
    """Estado do aeroporto e voos para inferência Forward Chaining com regras R1–R6."""

    wind_kmh: float = Field(
        default=18.0, ge=0.0, le=200.0,
        validation_alias=AliasChoices("wind_kmh", "vento_kmh", "vento", "wind"),
    )
    weather: int = Field(
        default=0, ge=0, le=3,
        validation_alias=AliasChoices("weather", "weather_mode", "codigo_clima"),
    )
    rain: str | None = Field(default=None, validation_alias=AliasChoices("rain", "chuva"))
    visibility_m: float | None = Field(
        default=None, ge=0.0,
        validation_alias=AliasChoices("visibility_m", "visibilidade_m", "visibilidade"),
    )
    flights: list[Flight] = Field(default_factory=list, validation_alias=AliasChoices("flights", "voos"))
    segment_occupancy: dict[str, int] = Field(
        default_factory=dict,
        validation_alias=AliasChoices("segment_occupancy", "avioes_no_segmento", "edge_occupancy"),
        description="Número de aviões por segmento/aresta (chave 'U-V' ou nome do segmento) para R5.",
    )
    occupied_gates: list[str] = Field(
        default_factory=list, validation_alias=AliasChoices("occupied_gates", "portoes_ocupados")
    )
    ml_delays: dict[str, float] = Field(
        default_factory=dict,
        validation_alias=AliasChoices("ml_delays", "atrasos_ml"),
        description="Atraso previsto por ML (min) por ID de voo (alternativa a `atraso_ml` em cada voo) para R6.",
    )
    use_ml: bool = Field(
        default=False,
        description="Se True, prevê o atraso ML dos voos sem `atraso_ml`/`ml_delays` antes de avaliar R6.",
    )
    enforce_r1: bool = Field(
        default=True,
        validation_alias=AliasChoices("enforce_r1", "logic_enforce_r1"),
        description="Checkbox R1 do F1 (permite demonstrar o efeito de desligar a regra).",
    )
    blocked_runways: list[str] = Field(
        default_factory=list,
        validation_alias=AliasChoices("blocked_runways", "pistas_interditadas", "initial_blocked_runways"),
        description="Pistas já interditas à entrada (manutenção/outras causas); R1 junta as suas.",
    )
    storm_active: bool | None = Field(
        default=None, validation_alias=AliasChoices("storm_active", "tempestade_activa"),
        description="Se True e `weather`/`wind_kmh` não foram explicitados, assume tempestade (clima 3, vento 52).",
    )

    @field_validator("weather", mode="before")
    @classmethod
    def _val_weather(cls, v: Any) -> Any:
        return normalizar_weather(v)

    @field_validator("blocked_runways")
    @classmethod
    def _val_blocked_runways(cls, v: list[str]) -> list[str]:
        return normalizar_pistas(v)

    @field_validator("rain", mode="before")
    @classmethod
    def _val_rain(cls, v: Any) -> Any:
        return normalizar_chuva(v)

    @field_validator("occupied_gates")
    @classmethod
    def _val_occupied_gates(cls, v: list[str]) -> list[str]:
        return list(dict.fromkeys(g.upper() for g in v))

    @field_validator("segment_occupancy")
    @classmethod
    def _val_segment_occupancy(cls, v: dict[str, int]) -> dict[str, int]:
        for k, n in v.items():
            if n < 0:
                raise ValueError(f"Contagem de aviões em {k!r} não pode ser negativa ({n}).")
        return v


class EvaluateRulesResponse(ApiModel):
    facts: dict[str, Any] = Field(description="Factos derivados após o Forward Chaining.")
    triggered_rules: list[str] = Field(description="IDs das regras disparadas, por ordem lógica (ex.: ['R1', 'R2']).")
    blocked_runways: list[str] = Field(default_factory=list, description="Pistas interditadas globalmente (R1).")
    runway_separation: int = Field(default=2, description="Separação mínima activa em slots (2 normal, 3 via R2).")
    penalized_edges: dict[str, float] = Field(default_factory=dict, description="Penalizações extra nas arestas (R5: +50).")
    priority_overrides: dict[str, str] = Field(default_factory=dict, description="Prioridades derivadas por R3 (CRITICA).")
    flight_blocked_runways: dict[str, list[str]] = Field(
        default_factory=dict, description="Pistas bloqueadas por voo devido à classe/comprimento (R4)."
    )
    trigger_csp_reorganization: bool = Field(default=False, description="True se R6 pediu reorganização CSP.")
    flights_to_reorganize: list[str] = Field(default_factory=list, description="Voos que motivaram R6.")
    proof_chain: list[str] = Field(default_factory=list, description="Passos individuais da inferência.")
    explanation: str = Field(description="Cadeia de prova formatada em texto para `f1_proof_label`.")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def runway_separation_slots(self) -> int:
        """Alias descritivo de `runway_separation` (2 normal, 3 via R2)."""
        return self.runway_separation


# ---------------------------------------------------------------------------
# 4. POST /api/predict-delay  (P3.3)
# ---------------------------------------------------------------------------


class PredictDelayRequest(ApiModel):
    """Atributos do voo (features do `voos_historico.csv`) e ocupação actual.

    `extra="ignore"` permite enviar directamente um dicionário de voo do Godot (com `fuel`,
    `eta`, `priority`, `y_off`, ...), que traz campos extra não usados pelo modelo.
    """

    model_config = ConfigDict(
        populate_by_name=True,
        str_strip_whitespace=True,
        extra="ignore",
        protected_namespaces=(),
    )

    hora_dia: int = Field(default=12, ge=0, le=23, validation_alias=AliasChoices("hora_dia", "hour"))
    classe_aeronave: AircraftClass = Field(
        default="M",
        validation_alias=AliasChoices("classe_aeronave", "class", "classe", "aircraft_class"),
    )
    codigo_clima: int = Field(
        default=0, ge=0, le=3,
        validation_alias=AliasChoices("codigo_clima", "weather", "weather_mode"),
    )
    vento_kmh: float | None = Field(
        default=None, ge=0.0, le=120.0,
        validation_alias=AliasChoices("vento_kmh", "wind_kmh", "wind"),
        description="Se omitido, usa o vento médio do clima (18/24/14/52 km/h).",
    )
    ocupacao_pistas: int = Field(
        default=0, ge=0, le=2, validation_alias=AliasChoices("ocupacao_pistas", "runway_occupancy")
    )
    ocupacao_portoes: int = Field(
        default=0, ge=0, le=6, validation_alias=AliasChoices("ocupacao_portoes", "gate_occupancy")
    )
    atraso_voo_anterior: float = Field(
        default=0.0, ge=0.0, le=120.0,
        validation_alias=AliasChoices("atraso_voo_anterior", "previous_delay_min"),
    )
    flight_id: str | None = Field(
        default=None, max_length=32, validation_alias=AliasChoices("flight_id", "id", "voo")
    )

    @field_validator("codigo_clima", mode="before")
    @classmethod
    def _val_codigo_clima(cls, v: Any) -> Any:
        return normalizar_weather(v)


class PredictDelayResponse(ApiModel):
    risco: RiskLevel = Field(description="Classe de risco prevista: Baixo, Medio ou Alto.")
    atraso_estimado_min: float = Field(ge=0.0, description="Atraso estimado em minutos (RandomForestRegressor).")
    probabilidade_atraso: float = Field(
        ge=0.0, le=1.0,
        description="Probabilidade de atraso não trivial (>5 min) = 1 - P(Baixo). Serve para o badge (<30% verde, 30–65% âmbar, >65% vermelho).",
    )
    probabilidades: dict[str, float] = Field(description="Distribuição de probabilidade por classe.")
    fatores_principais: list[str] = Field(description="Os factores que mais pesaram na previsão, em texto legível.")
    modelo_origem: str = Field(
        description="Origem dos modelos usados: 'joblib', 'retrained_csv' ou 'heuristic'."
    )
    flight_id: str | None = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def risco_atraso(self) -> str:
        """Nome da coluna alvo em `voos_historico.csv` (alias conveniente de `risco`)."""
        return self.risco

    @computed_field  # type: ignore[prop-decorator]
    @property
    def atraso_min(self) -> float:
        """Alias de `atraso_estimado_min` alinhado com a coluna do dataset."""
        return self.atraso_estimado_min

    @computed_field  # type: ignore[prop-decorator]
    @property
    def risk(self) -> float:
        """Probabilidade no formato 0–1 usado por `flight['risk']` no `main.gd`."""
        return round(self.probabilidade_atraso, 4)


# ---------------------------------------------------------------------------
# 5. POST /api/mirror/step  (P2.8)
# ---------------------------------------------------------------------------


class MirrorStepRequest(ApiModel):
    tick: int = Field(default=0, ge=0, description="Passo/tick actual da simulação espelhada.")
    seed: int = Field(default=137, ge=0, le=2**31 - 1, description="Seed partilhada de voos com o Godot.")
    weather: int = Field(
        default=0, ge=0, le=3,
        validation_alias=AliasChoices("weather", "weather_mode", "codigo_clima"),
    )
    wind_kmh: float | None = Field(default=None, ge=0.0, le=200.0, validation_alias=AliasChoices("wind_kmh", "vento_kmh"))
    new_flights: list[Flight] = Field(
        default_factory=list,
        validation_alias=AliasChoices("new_flights", "novos_voos", "flights"),
        description="Novos voos que entram neste tick.",
    )
    demo_mode: bool = Field(
        default=False, description="False: Jogador vs IA; True: Modo Demonstração (Agente A vs Agente B)."
    )
    level: int = Field(default=1, ge=1, le=10, validation_alias=AliasChoices("level", "nivel"))
    storm_active: bool | None = Field(
        default=None, validation_alias=AliasChoices("storm_active", "tempestade_activa")
    )
    player_score: int | None = Field(
        default=None, validation_alias=AliasChoices("player_score", "pontuacao_jogador")
    )

    @field_validator("weather", mode="before")
    @classmethod
    def _val_weather(cls, v: Any) -> Any:
        return normalizar_weather(v)


class MirrorAircraftSnapshot(ApiModel):
    """Posição lógica de uma aeronave no aeroporto espelhado (para o botão 'Ver Aeroporto IA')."""

    id: str
    classe: str
    estado: str
    x: float
    z: float
    runway: str | None = None
    gate: str | None = None
    combustivel_min: float = 0.0


class MirrorAgentState(ApiModel):
    score: int
    atraso_medio: float
    seguranca: int
    conflitos: int
    avioes_no_radar: int
    portoes_ocupados: list[str]
    pistas_ocupadas: list[str]
    avioes: list[MirrorAircraftSnapshot]


class MirrorStepResponse(ApiModel):
    tick: int
    seed: int
    ai_score: int = Field(description="Pontuação do aeroporto espelho B -> variável `ai_mirror_score` do Godot.")
    ai_score_label: str = Field(description="Texto pronto para `ai_score_label` ('IA Rival: X' ou 'Agente B: X').")
    agente_a: MirrorAgentState = Field(description="Agente A (Optimizado: CSP + A* + Regras + ML).")
    agente_b: MirrorAgentState = Field(description="Agente B (Básico/Guloso: 1.º portão livre + Greedy/BFS, sem ML).")
    decisions_log: list[str] = Field(description="Log das decisões tomadas neste tick.")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def agent_a_score(self) -> int:
        return self.agente_a.score

    @computed_field  # type: ignore[prop-decorator]
    @property
    def agent_b_score(self) -> int:
        return self.agente_b.score


# ---------------------------------------------------------------------------
# 6. POST /api/adapt-difficulty  (P3.4)
# ---------------------------------------------------------------------------


class AdaptDifficultyRequest(ApiModel):
    pontualidade: float = Field(
        ge=0.0, le=100.0,
        description="Pontualidade do turno entre 0.0 e 1.0 (ou em percentagem de 0 a 100).",
    )
    conflitos: int = Field(ge=0, le=10000, validation_alias=AliasChoices("conflitos", "conflicts"))
    score_delta: float = Field(validation_alias=AliasChoices("score_delta", "delta_score"))
    tempo_reaccao: float | None = Field(
        default=None, ge=0.0, le=600.0,
        validation_alias=AliasChoices("tempo_reaccao", "tempo_reacao", "reaction_time_s"),
        description="Tempo médio de reação do jogador em segundos (opcional).",
    )
    nivel_actual: int = Field(
        default=1, ge=1, le=10, validation_alias=AliasChoices("nivel_actual", "current_level", "nivel")
    )

    @field_validator("pontualidade")
    @classmethod
    def _norm_pontualidade(cls, v: float) -> float:
        # Aceita tanto fracção (0.85) como percentagem (85.0)
        return round(v / 100.0, 4) if v > 1.0 else v


class AdaptDifficultyResponse(ApiModel):
    perfil: DifficultyProfile = Field(description="Iniciante, Intermédio ou Avançado.")
    nivel_seguinte: int = Field(ge=1)
    frequencia_voos_por_min: float = Field(gt=0.0, description="Frequência de chegadas de voos por minuto.")
    intervalo_chegadas_s: float = Field(gt=0.0, description="Intervalo médio entre chegadas em segundos.")
    probabilidade_tempestade: float = Field(ge=0.0, le=1.0)
    combustivel_inicial: float = Field(gt=0.0, description="Combustível inicial médio dos voos (minutos).")
    limite_atraso_tolerado_min: float = Field(ge=0.0, description="Limite de atraso tolerado antes de penalizar (min).")
    voos_turno: int = Field(ge=1, description="Número sugerido de voos para o turno seguinte.")
    justificacao: str = Field(description="Explicação textual do perfil atribuído e dos parâmetros ajustados.")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def profile(self) -> str:
        return self.perfil


# ---------------------------------------------------------------------------
# GET /health  e  GET /api/ml-metrics
# ---------------------------------------------------------------------------


class HealthResponse(ApiModel):
    status: str = Field(description="'ok' quando o servidor e o layout estão operacionais.")
    service: str = "airport-manager-ai"
    version: str = "1.0.0"
    models_loaded: bool = Field(description="True se há modelos de previsão de atraso prontos a usar.")
    joblib_loaded: bool = Field(description="True se os ficheiros .joblib carregaram nativamente nesta versão do sklearn.")
    models: dict[str, Any] = Field(description="Detalhe de carregamento do classificador e do regressor.")
    layout_loaded: bool
    graph_nodes: int
    graph_edges: int
    engines: dict[str, str] = Field(description="Estado dos módulos de motores ('builtin' ou módulo externo encontrado).")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def joblib_compatible(self) -> bool:
        """Alias explícito de `joblib_loaded` (True = `.joblib` nativo lido sem re-treino)."""
        return self.joblib_loaded


class MlMetricsResponse(BaseModel):
    """Pass-through validado de `backend_ai/data/ml_metrics.json` (P3.5)."""

    model_config = ConfigDict(extra="allow", protected_namespaces=())

    dados: dict[str, Any]
    versoes: dict[str, str]
    features: list[str]
    classificacao: dict[str, Any]
    regressao: dict[str, Any]
